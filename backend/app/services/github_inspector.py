"""Public GitHub repository evidence inspector using official GitHub REST API.

Never fabricates repository contents, commits, or files. When a repository is
private, nonexistent, or rate-limited, records the exact HTTP status and limitation.
"""

from __future__ import annotations

import base64
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings

GITHUB_REPO_RE = re.compile(r"^/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")
KEY_MANIFEST_FILES = {
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "Dockerfile",
    "docker-compose.yml",
}


def parse_github_owner_repo(repo_url: str) -> tuple[str, str]:
    parsed = urlparse(repo_url.strip())
    if parsed.scheme not in ("http", "https") or parsed.netloc.lower() not in ("github.com", "www.github.com"):
        raise ValueError("URL must point to a public https://github.com/<owner>/<repo> repository.")
    match = GITHUB_REPO_RE.match(parsed.path)
    if not match:
        raise ValueError("Invalid GitHub repository URL format. Expected https://github.com/<owner>/<repo>.")
    return match.group(1), match.group(2)


def inspect_public_github_repo(repo_url: str) -> dict[str, Any]:
    settings = get_settings()
    owner, repo = parse_github_owner_repo(repo_url)
    canonical_url = f"https://github.com/{owner}/{repo}"

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "CareerBridge-EvidenceInspector/1.0",
    }
    if settings.GITHUB_TOKEN.strip():
        headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN.strip()}"

    with httpx.Client(timeout=20, follow_redirects=True, headers=headers) as client:
        repo_resp = client.get(f"https://api.github.com/repos/{owner}/{repo}")
        if repo_resp.status_code == 404:
            return {
                "accessible": False,
                "canonical_url": canonical_url,
                "owner": owner,
                "repo": repo,
                "error": "Repository not found or is private (GitHub HTTP 404).",
                "limitations": "Private or inaccessible repositories cannot be inspected without public access.",
            }
        if repo_resp.status_code == 403:
            return {
                "accessible": False,
                "canonical_url": canonical_url,
                "owner": owner,
                "repo": repo,
                "error": "GitHub API rate limit or access restriction (HTTP 403).",
                "limitations": "Configure GITHUB_TOKEN or upload project files/screenshots directly.",
            }
        if repo_resp.status_code >= 400:
            return {
                "accessible": False,
                "canonical_url": canonical_url,
                "owner": owner,
                "repo": repo,
                "error": f"GitHub API returned HTTP {repo_resp.status_code}.",
                "limitations": "Could not inspect remote repository.",
            }

        meta = repo_resp.json()
        default_branch = meta.get("default_branch") or "main"

        # Languages
        langs_resp = client.get(f"https://api.github.com/repos/{owner}/{repo}/languages")
        languages = langs_resp.json() if langs_resp.status_code == 200 else {}

        # README
        readme_text = ""
        readme_resp = client.get(f"https://api.github.com/repos/{owner}/{repo}/readme")
        if readme_resp.status_code == 200:
            rj = readme_resp.json()
            if rj.get("encoding") == "base64" and rj.get("content"):
                readme_text = base64.b64decode(rj["content"]).decode("utf-8", errors="replace")[:8000]

        # Tree paths
        file_paths: list[str] = []
        tree_resp = client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/{default_branch}",
            params={"recursive": "1"},
        )
        if tree_resp.status_code == 200:
            tree_items = tree_resp.json().get("tree", [])
            file_paths = [t["path"] for t in tree_items if t.get("type") == "blob"][:250]

        # Recent commits
        commits: list[dict[str, str]] = []
        commits_resp = client.get(
            f"https://api.github.com/repos/{owner}/{repo}/commits",
            params={"per_page": 10},
        )
        if commits_resp.status_code == 200:
            for c in commits_resp.json():
                commit_info = c.get("commit", {})
                author_info = commit_info.get("author", {})
                commits.append({
                    "sha": (c.get("sha") or "")[:7],
                    "message": (commit_info.get("message") or "").splitlines()[0][:180],
                    "author": author_info.get("name") or "",
                    "date": author_info.get("date") or "",
                })

        # Fetch key manifest files present in tree (up to 4)
        manifests: dict[str, str] = {}
        for p in file_paths:
            name = p.split("/")[-1]
            if name in KEY_MANIFEST_FILES and len(manifests) < 4:
                f_resp = client.get(f"https://api.github.com/repos/{owner}/{repo}/contents/{p}")
                if f_resp.status_code == 200:
                    fj = f_resp.json()
                    if fj.get("encoding") == "base64" and fj.get("content"):
                        manifests[p] = base64.b64decode(fj["content"]).decode("utf-8", errors="replace")[:3000]

    extracted_summary_parts = [
        f"GitHub Repository: {canonical_url}",
        f"Description: {meta.get('description') or 'None'}",
        f"Default Branch: {default_branch} | Stars: {meta.get('stargazers_count', 0)} | Forks: {meta.get('forks_count', 0)}",
        f"Languages (bytes): {', '.join(f'{k} ({v})' for k, v in languages.items()) or 'None detected'}",
        f"Top File Paths ({len(file_paths)} indexed): {', '.join(file_paths[:40])}",
        "Recent Commits:\n" + "\n".join(f"- [{c['sha']}] {c['message']} ({c['author']})" for c in commits),
    ]
    if manifests:
        for mp, mc in manifests.items():
            extracted_summary_parts.append(f"--- Manifest File: {mp} ---\n{mc}")
    if readme_text:
        extracted_summary_parts.append(f"--- README.md ---\n{readme_text}")

    return {
        "accessible": True,
        "canonical_url": canonical_url,
        "owner": owner,
        "repo": repo,
        "description": meta.get("description") or "",
        "default_branch": default_branch,
        "stars": meta.get("stargazers_count", 0),
        "forks": meta.get("forks_count", 0),
        "pushed_at": meta.get("pushed_at"),
        "license": (meta.get("license") or {}).get("spdx_id"),
        "languages": languages,
        "file_paths": file_paths,
        "commits": commits,
        "manifests": manifests,
        "readme_excerpt": readme_text[:3000],
        "extracted_text": "\n\n".join(extracted_summary_parts),
        "limitations": (
            "Inspection covers public metadata, file tree, manifests, README, and recent commit messages; "
            "deep runtime behavior or private branches are not executed."
        ),
    }
