"""Job Intelligence, URL retrieval, O*NET/ESCO enrichment, and deterministic Skill Gap mapping."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.models.entities import JobTarget, ResumeClaim
from app.services.nexus_ai import NexusAIClient
from app.services.reference_data import match_job_to_reference

SKILL_NORM_RE = re.compile(r"[^a-z0-9+#. ]+")


def _normalize_skill(s: str) -> str:
    return SKILL_NORM_RE.sub("", s.lower()).strip()


def fetch_job_posting_from_url(url: str) -> dict[str, Any]:
    """Fetch real employer job posting page; never fabricates unreachable pages."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Invalid job URL. Provide a full http(s):// employer career URL.")

    with httpx.Client(
        timeout=20,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 (compatible; CareerBridge-JobFetcher/1.0)"},
    ) as client:
        resp = client.get(url.strip())

    if resp.status_code >= 400:
        raise ValueError(
            f"Could not retrieve job page (HTTP {resp.status_code}). "
            "Some career portals block automated requests; paste the job description text directly."
        )

    soup = BeautifulSoup(resp.text, "lxml")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    text = re.sub(r"\n{3,}", "\n\n", soup.get_text("\n", strip=True))
    if len(text) < 120:
        raise ValueError(
            "Retrieved page contained minimal readable text (likely client-side JavaScript rendered or login-gated). "
            "Please paste the job description text directly."
        )
    return {
        "source_url": str(resp.url),
        "page_title": title[:200],
        "text": text[:20000],
        "retrieved_at": datetime.now(timezone.utc),
    }


def analyze_job_and_gaps(
    db: Session,
    *,
    user_id: int,
    job_title: str | None,
    employer_name: str | None,
    source_url: str | None,
    description_text: str | None,
    nexus: NexusAIClient,
) -> JobTarget:
    retrieved_at = datetime.now(timezone.utc)
    final_text = (description_text or "").strip()
    fetched_title = ""

    if source_url and not final_text:
        fetched = fetch_job_posting_from_url(source_url)
        final_text = fetched["text"]
        fetched_title = fetched["page_title"]
        source_url = fetched["source_url"]
        retrieved_at = fetched["retrieved_at"]

    if len(final_text) < 40:
        raise ValueError("Provide a real job description (at least 40 characters) or a publicly readable job URL.")

    system_prompt = (
        "You are a precise job requirement extraction engine. Parse ONLY what is stated in the job posting. "
        "Return strict JSON with keys:\n"
        "- job_title (string)\n"
        "- employer_name (string, or 'Employer Not Specified' if absent)\n"
        "- responsibilities (array of 4-10 concise responsibility strings)\n"
        "- required_skills (array of specific technical/domain skill strings)\n"
        "- preferred_skills (array of nice-to-have skill strings)\n"
        "Never invent requirements not grounded in the supplied text."
    )
    user_prompt = f"Hint Title: {job_title or fetched_title or 'Unknown'}\nHint Employer: {employer_name or 'Unknown'}\n\nJob Posting Text:\n{final_text[:18000]}"

    if nexus.settings.AI_PROVIDER_MODE == "mock":
        parsed = _mock_parse_jd(final_text, job_title or fetched_title or "Software Engineer", employer_name)
        provider_used, model_used = "mock_local", "mock-deterministic-v1"
    else:
        env = nexus.call_json(system_prompt, user_prompt, max_tokens=2200)
        parsed = env.data
        provider_used, model_used = env.provider_used, env.model

    resolved_title = (job_title or parsed.get("job_title") or fetched_title or "Target Role").strip()[:255]
    resolved_employer = (employer_name or parsed.get("employer_name") or "Employer Not Specified").strip()[:255]
    responsibilities = [str(r).strip() for r in (parsed.get("responsibilities") or []) if str(r).strip()][:12]
    required_skills = [str(s).strip() for s in (parsed.get("required_skills") or []) if str(s).strip()][:25]
    preferred_skills = [str(s).strip() for s in (parsed.get("preferred_skills") or []) if str(s).strip()][:20]

    # Match to real O*NET 31.0 and ESCO official occupational taxonomies
    ref_match = match_job_to_reference(resolved_title, final_text)

    # Deterministic mapping against candidate's evidence-backed claims
    claims = db.query(ResumeClaim).filter(ResumeClaim.user_id == user_id).all()
    gap_analysis = compute_deterministic_skill_gaps(
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        claims=claims,
        reference_match=ref_match,
    )

    # Enrich actionable project/learning suggestions via Nexus AI based ONLY on identified gaps
    gap_skills = [g["skill"] for g in gap_analysis["missing_or_weak_skills"][:8]]
    if gap_skills:
        suggestions = _generate_gap_recommendations(
            resolved_title, gap_skills, nexus=nexus
        )
        gap_analysis["recommendations"] = suggestions
    else:
        gap_analysis["recommendations"] = {
            "projects": [],
            "learning_activities": [],
            "interview_prep": ["Practice articulating trade-offs and measurable outcomes for your verified projects."],
        }

    job = JobTarget(
        user_id=user_id,
        job_title=resolved_title,
        employer_name=resolved_employer,
        source_url=source_url,
        retrieved_at=retrieved_at,
        raw_description=final_text,
        responsibilities=responsibilities,
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        matched_onet_soc=(ref_match["onet"]["code"] if ref_match.get("onet") else None),
        matched_onet_title=(ref_match["onet"]["title"] if ref_match.get("onet") else None),
        matched_esco_uri=(ref_match["esco"]["uri"] if ref_match.get("esco") else None),
        matched_esco_title=(ref_match["esco"]["title"] if ref_match.get("esco") else None),
        gap_analysis=gap_analysis,
        ai_provider_used=provider_used,
        ai_model_used=model_used,
    )
    db.add(job)
    db.flush()
    return job


def _mock_parse_jd(text: str, title: str, employer: str | None) -> dict[str, Any]:
    lines = [l.strip("-• \t") for l in text.splitlines() if len(l.strip()) > 10]
    common_skills = [
        "Python", "FastAPI", "React", "TypeScript", "SQL", "PostgreSQL", "Docker",
        "Git", "REST API", "Testing", "Pytest", "Tailwind", "Linux", "AWS", "CI/CD",
    ]
    found = [sk for sk in common_skills if sk.lower() in text.lower()]
    return {
        "job_title": title,
        "employer_name": employer or "Employer Not Specified",
        "responsibilities": lines[:6],
        "required_skills": found[:8] or ["Python", "SQL", "Git"],
        "preferred_skills": found[8:12],
    }


def compute_deterministic_skill_gaps(
    *,
    required_skills: list[str],
    preferred_skills: list[str],
    claims: list[ResumeClaim],
    reference_match: dict[str, Any],
) -> dict[str, Any]:
    """Deterministically evaluate every job requirement against candidate evidence."""
    supported_skills: list[dict[str, Any]] = []
    weakly_supported_skills: list[dict[str, Any]] = []
    claimed_unverified_skills: list[dict[str, Any]] = []
    missing_skills: list[dict[str, Any]] = []

    def classify_skill(skill: str, priority: str) -> None:
        ns = _normalize_skill(skill)
        tokens = {t for t in ns.split() if len(t) > 1}
        matched_claims: list[ResumeClaim] = []
        for c in claims:
            c_text = _normalize_skill(f"{c.normalized_skill or ''} {c.claim_text}")
            c_tokens = {t for t in c_text.split() if len(t) > 1}
            if ns and (ns in c_text or (tokens and tokens.issubset(c_tokens))):
                matched_claims.append(c)

        if not matched_claims:
            missing_skills.append({
                "skill": skill,
                "priority": priority,
                "status": "missing",
                "explanation": f"No resume claim or supporting artifact currently references '{skill}'.",
            })
            return

        statuses = {c.verification_status for c in matched_claims}
        claim_ids = [c.id for c in matched_claims]
        if "supported" in statuses:
            supported_skills.append({
                "skill": skill,
                "priority": priority,
                "status": "evidence_verified",
                "claim_ids": claim_ids,
                "explanation": f"Verified by submitted evidence linked to {len(claim_ids)} claim(s).",
            })
        elif "weakly_supported" in statuses:
            weakly_supported_skills.append({
                "skill": skill,
                "priority": priority,
                "status": "weakly_supported",
                "claim_ids": claim_ids,
                "explanation": f"Claimed for '{skill}', but corroborating artifacts are only partial or verbal.",
            })
        else:
            claimed_unverified_skills.append({
                "skill": skill,
                "priority": priority,
                "status": "claimed_unverified",
                "claim_ids": claim_ids,
                "explanation": (
                    f"Claimed on resume, but no supporting project file, GitHub repo, or screenshot verifies '{skill}' yet. "
                    "Lack of submitted evidence does not mean the candidate lacks this skill."
                ),
            })

    for sk in required_skills:
        classify_skill(sk, "required")
    for sk in preferred_skills:
        classify_skill(sk, "preferred")

    total_req = max(1, len(required_skills))
    req_verified = sum(1 for s in supported_skills if s["priority"] == "required")
    req_partial = sum(1 for s in weakly_supported_skills if s["priority"] == "required")
    readiness_coverage_pct = round(((req_verified + 0.5 * req_partial) / total_req) * 100, 1)

    return {
        "evidence_verified_skills": supported_skills,
        "weakly_supported_skills": weakly_supported_skills,
        "claimed_unverified_skills": claimed_unverified_skills,
        "missing_skills": missing_skills,
        "missing_or_weak_skills": weakly_supported_skills + claimed_unverified_skills + missing_skills,
        "required_evidence_coverage_pct": readiness_coverage_pct,
        "reference_alignment": reference_match,
    }


def _generate_gap_recommendations(
    job_title: str,
    gap_skills: list[str],
    *,
    nexus: NexusAIClient,
) -> dict[str, Any]:
    if nexus.settings.AI_PROVIDER_MODE == "mock":
        return {
            "projects": [f"Build a small verifiable project demonstrating {sk} with README and tests." for sk in gap_skills[:3]],
            "learning_activities": [f"Document architectural trade-offs and unit tests for {sk}." for sk in gap_skills[:3]],
            "interview_prep": [f"Prepare a 2-minute STAR walkthrough showing how you applied or learned {sk}." for sk in gap_skills[:3]],
        }
    try:
        env = nexus.call_json(
            "You are a career readiness coach. Suggest practical, realistic ways a student can build and verify "
            "missing or unverified skills. Return strict JSON with keys: "
            "projects (array of 3 concise verifiable project ideas), "
            "learning_activities (array of 3 focused activities), "
            "interview_prep (array of 3 interview prep actions).",
            f"Target Job: {job_title}\nMissing or unverified skills: {', '.join(gap_skills)}",
            max_tokens=1000,
        )
        return env.data
    except Exception:
        return {
            "projects": [f"Build and publish a scoped repository demonstrating {sk}." for sk in gap_skills[:3]],
            "learning_activities": [f"Complete a hands-on module with documented tests for {sk}." for sk in gap_skills[:3]],
            "interview_prep": [f"Practice explaining trade-offs involving {sk}." for sk in gap_skills[:3]],
        }
