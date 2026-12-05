"""Official O*NET 31.0 and ESCO reference taxonomy loader & matcher."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import get_settings

TOKEN_RE = re.compile(r"[a-z0-9+#.]+")


def _tokens(text: str) -> set[str]:
    return {t for t in TOKEN_RE.findall(text.lower()) if len(t) > 1}


@lru_cache(maxsize=1)
def load_reference_catalog() -> dict[str, Any]:
    ref_dir = get_settings().reference_path
    onet_path = ref_dir / "onet_occupations.json"
    esco_path = ref_dir / "esco_occupations.json"
    manifest_path = ref_dir / "PROVENANCE_MANIFEST.json"

    onet = json.loads(onet_path.read_text(encoding="utf-8")) if onet_path.exists() else []
    esco = json.loads(esco_path.read_text(encoding="utf-8")) if esco_path.exists() else []
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}

    return {
        "onet": onet,
        "esco": esco,
        "manifest": manifest,
    }


def search_occupations(query: str = "", source: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
    cat = load_reference_catalog()
    q_tokens = _tokens(query)
    results: list[tuple[float, dict[str, Any]]] = []

    if source in (None, "ONET", "ONET_31_0"):
        for occ in cat["onet"]:
            title = occ.get("title", "")
            desc = occ.get("description", "")
            if not q_tokens:
                # Prioritize software/tech/analytical occupations in default empty browse
                if occ.get("code", "").startswith(("15-", "11-302", "17-206", "17-207", "27-102")):
                    results.append((1.0, {
                        "source": "ONET_31_0",
                        "code": occ["code"],
                        "title": title,
                        "description": desc,
                        "top_skills": [s["name"] for s in occ.get("software_skills", [])[:8]]
                        + [s["name"] for s in occ.get("essential_skills", [])[:4]],
                        "data_classification": "official_occupational_reference",
                    }))
            else:
                title_t = _tokens(title)
                desc_t = _tokens(desc)
                overlap = len(q_tokens & title_t) * 3.0 + len(q_tokens & desc_t) * 0.5
                if query.lower().strip() in title.lower():
                    overlap += 5.0
                if overlap > 0:
                    results.append((overlap, {
                        "source": "ONET_31_0",
                        "code": occ["code"],
                        "title": title,
                        "description": desc,
                        "top_skills": [s["name"] for s in occ.get("software_skills", [])[:8]]
                        + [s["name"] for s in occ.get("essential_skills", [])[:4]],
                        "data_classification": "official_occupational_reference",
                    }))

    if source in (None, "ESCO", "ESCO_API"):
        for occ in cat["esco"]:
            title = occ.get("preferredLabel") or occ.get("title", "")
            desc = occ.get("description", "")
            if not q_tokens:
                results.append((0.9, {
                    "source": "ESCO_API",
                    "code": occ.get("uri"),
                    "title": title,
                    "description": desc,
                    "top_skills": occ.get("essential_skills", [])[:8],
                    "data_classification": "official_occupational_reference",
                }))
            else:
                title_t = _tokens(title)
                desc_t = _tokens(desc)
                overlap = len(q_tokens & title_t) * 3.0 + len(q_tokens & desc_t) * 0.5
                if query.lower().strip() in title.lower():
                    overlap += 5.0
                if overlap > 0:
                    results.append((overlap, {
                        "source": "ESCO_API",
                        "code": occ.get("uri"),
                        "title": title,
                        "description": desc,
                        "top_skills": occ.get("essential_skills", [])[:8],
                        "data_classification": "official_occupational_reference",
                    }))

    results.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in results[:limit]]


def get_occupation_detail(code_or_uri: str) -> dict[str, Any] | None:
    cat = load_reference_catalog()
    for occ in cat["onet"]:
        if occ.get("code") == code_or_uri:
            return occ
    for occ in cat["esco"]:
        if occ.get("uri") == code_or_uri or occ.get("code") == code_or_uri:
            return occ
    return None


def match_job_to_reference(job_title: str, description_text: str = "") -> dict[str, Any]:
    """Match a real job posting title/text to nearest O*NET 31.0 and ESCO reference occupations."""
    combined_query = f"{job_title} {description_text[:400]}"
    onet_matches = search_occupations(job_title, source="ONET_31_0", limit=1) or search_occupations(
        combined_query, source="ONET_31_0", limit=1
    )
    esco_matches = search_occupations(job_title, source="ESCO_API", limit=1) or search_occupations(
        combined_query, source="ESCO_API", limit=1
    )

    onet_detail = get_occupation_detail(onet_matches[0]["code"]) if onet_matches else None
    esco_detail = get_occupation_detail(esco_matches[0]["code"]) if esco_matches else None

    return {
        "onet": {
            "code": onet_detail["code"],
            "title": onet_detail["title"],
            "description": onet_detail.get("description", ""),
            "software_skills": onet_detail.get("software_skills", [])[:15],
            "essential_skills": onet_detail.get("essential_skills", [])[:8],
            "knowledge": onet_detail.get("knowledge", [])[:8],
            "tasks": onet_detail.get("tasks", [])[:6],
        }
        if onet_detail
        else None,
        "esco": {
            "uri": esco_detail["uri"],
            "title": esco_detail.get("preferredLabel") or esco_detail.get("title"),
            "description": esco_detail.get("description", ""),
            "essential_skills": esco_detail.get("essential_skills", [])[:15],
            "optional_skills": esco_detail.get("optional_skills", [])[:10],
        }
        if esco_detail
        else None,
    }
