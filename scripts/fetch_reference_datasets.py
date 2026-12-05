"""Fetch and normalize official O*NET 31.0 and ESCO occupational & skills datasets.

All data downloaded by this script is official, publicly licensed occupational
reference data. It is strictly separated from real candidate evidence and
never presented as live job advertisements.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "reference" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "reference"
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

ONET_BASE = "https://www.onetcenter.org/dl_files/database/db_31_0_csv"
ONET_FILES = {
    "occupation_data": f"{ONET_BASE}/occupation_data.csv",
    "software_skills": f"{ONET_BASE}/software_skills.csv",
    "essential_skills": f"{ONET_BASE}/essential_skills.csv",
    "transferable_skills": f"{ONET_BASE}/transferable_skills.csv",
    "knowledge": f"{ONET_BASE}/knowledge.csv",
    "task_statements": f"{ONET_BASE}/task_statements.csv",
}

# Representative technology & analytical search terms for official ESCO API retrieval
ESCO_SEARCH_QUERIES = [
    "software developer",
    "data scientist",
    "machine learning",
    "cloud engineer",
    "web developer",
    "cybersecurity",
    "product manager",
    "database administrator",
    "business analyst",
    "devops",
    "UX designer",
    "systems analyst",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download_onet(client: httpx.Client) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    provenance_entries: list[dict[str, Any]] = []
    parsed: dict[str, list[dict[str, str]]] = {}

    for key, url in ONET_FILES.items():
        print(f"Downloading O*NET 31.0: {url}")
        resp = client.get(url)
        resp.raise_for_status()
        raw_bytes = resp.content
        raw_path = RAW_DIR / f"onet_{key}.csv"
        raw_path.write_bytes(raw_bytes)

        text = raw_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
        parsed[key] = rows

        provenance_entries.append({
            "dataset_id": f"onet_31_0_{key}",
            "name": f"O*NET 31.0 Database — {key.replace('_', ' ').title()}",
            "source_organization": "U.S. Department of Labor / O*NET Center",
            "source_url": url,
            "landing_page": "https://www.onetcenter.org/database.html",
            "license": "CC BY 4.0 (Creative Commons Attribution 4.0 International)",
            "license_url": "https://www.onetcenter.org/license_db.html",
            "collection_date_utc": datetime.now(timezone.utc).isoformat(),
            "record_count": len(rows),
            "sha256": sha256_bytes(raw_bytes),
            "local_raw_file": str(raw_path.relative_to(ROOT_DIR)).replace("\\", "/"),
            "data_classification": "official_occupational_reference",
        })

    # Build consolidated O*NET occupation index
    occupations: dict[str, dict[str, Any]] = {}
    for row in parsed["occupation_data"]:
        soc = (row.get("O*NET-SOC Code") or "").strip()
        if not soc:
            continue
        occupations[soc] = {
            "source": "ONET_31_0",
            "code": soc,
            "title": (row.get("Title") or "").strip(),
            "description": (row.get("Description") or "").strip(),
            "tasks": [],
            "essential_skills": [],
            "transferable_skills": [],
            "software_skills": [],
            "knowledge": [],
        }

    # Attach software / tech tools (limit top 30 unique per occupation for fast indexing, keep hot tech first)
    seen_sw: dict[str, set[str]] = {}
    for row in parsed["software_skills"]:
        soc = (row.get("O*NET-SOC Code") or "").strip()
        if soc not in occupations:
            continue
        example = (row.get("Example") or "").strip()
        commodity = (row.get("Commodity Title") or "").strip()
        hot = (row.get("Hot Technology") or "").strip().upper() == "Y"
        if not example:
            continue
        s = seen_sw.setdefault(soc, set())
        if example.lower() not in s and len(occupations[soc]["software_skills"]) < 35:
            s.add(example.lower())
            occupations[soc]["software_skills"].append({
                "name": example,
                "category": commodity,
                "hot_technology": hot,
            })

    # Essential skills (Importance scale IM >= 3.0)
    seen_es: dict[str, set[str]] = {}
    for row in parsed["essential_skills"]:
        soc = (row.get("O*NET-SOC Code") or "").strip()
        if soc not in occupations:
            continue
        if (row.get("Scale ID") or "").strip() != "IM":
            continue
        try:
            val = float(row.get("Data Value") or 0)
        except ValueError:
            val = 0.0
        name = (row.get("Element Name") or "").strip()
        if name and val >= 2.75:
            s = seen_es.setdefault(soc, set())
            if name.lower() not in s:
                s.add(name.lower())
                occupations[soc]["essential_skills"].append({"name": name, "importance": val})

    # Transferable skills (IM >= 2.75)
    seen_ts: dict[str, set[str]] = {}
    for row in parsed["transferable_skills"]:
        soc = (row.get("O*NET-SOC Code") or "").strip()
        if soc not in occupations:
            continue
        if (row.get("Scale ID") or "").strip() != "IM":
            continue
        try:
            val = float(row.get("Data Value") or 0)
        except ValueError:
            val = 0.0
        name = (row.get("Element Name") or "").strip()
        if name and val >= 2.75:
            s = seen_ts.setdefault(soc, set())
            if name.lower() not in s:
                s.add(name.lower())
                occupations[soc]["transferable_skills"].append({"name": name, "importance": val})

    # Knowledge (IM >= 3.0)
    seen_kn: dict[str, set[str]] = {}
    for row in parsed["knowledge"]:
        soc = (row.get("O*NET-SOC Code") or "").strip()
        if soc not in occupations:
            continue
        if (row.get("Scale ID") or "").strip() != "IM":
            continue
        try:
            val = float(row.get("Data Value") or 0)
        except ValueError:
            val = 0.0
        name = (row.get("Element Name") or "").strip()
        if name and val >= 3.0:
            s = seen_kn.setdefault(soc, set())
            if name.lower() not in s:
                s.add(name.lower())
                occupations[soc]["knowledge"].append({"name": name, "importance": val})

    # Core task statements (top 10 per occupation)
    for row in parsed["task_statements"]:
        soc = (row.get("O*NET-SOC Code") or "").strip()
        if soc not in occupations:
            continue
        task = (row.get("Task") or "").strip()
        if task and len(occupations[soc]["tasks"]) < 10:
            occupations[soc]["tasks"].append(task)

    # Sort skills by importance descending
    for occ in occupations.values():
        occ["essential_skills"].sort(key=lambda x: x["importance"], reverse=True)
        occ["transferable_skills"].sort(key=lambda x: x["importance"], reverse=True)
        occ["knowledge"].sort(key=lambda x: x["importance"], reverse=True)
        occ["software_skills"].sort(key=lambda x: (not x["hot_technology"], x["name"]))

    return occupations, provenance_entries


def fetch_esco(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    print("Querying official ESCO API...")
    occ_by_uri: dict[str, dict[str, Any]] = {}
    raw_responses: list[dict[str, Any]] = []

    for q in ESCO_SEARCH_QUERIES:
        r = client.get(
            "https://ec.europa.eu/esco/api/search",
            params={"text": q, "type": "occupation", "language": "en", "limit": 8},
        )
        r.raise_for_status()
        payload = r.json()
        raw_responses.append({"query": q, "results": payload.get("_embedded", {}).get("results", [])})
        for item in payload.get("_embedded", {}).get("results", []):
            uri = item.get("uri")
            if uri and uri not in occ_by_uri:
                occ_by_uri[uri] = {
                    "source": "ESCO_API",
                    "uri": uri,
                    "code": item.get("code") or uri.split("/")[-1],
                    "title": item.get("title") or "",
                    "preferredLabel": item.get("preferredLabel", {}).get("en", item.get("title", "")),
                    "description": "",
                    "essential_skills": [],
                    "optional_skills": [],
                }

    # Hydrate details (description + essential/optional skills) for up to 35 distinct ESCO occupations
    hydrated: list[dict[str, Any]] = []
    for uri, base in list(occ_by_uri.items())[:35]:
        r = client.get(
            "https://ec.europa.eu/esco/api/resource/occupation",
            params={"uri": uri, "language": "en"},
        )
        if r.status_code != 200:
            continue
        detail = r.json()
        desc = ""
        if isinstance(detail.get("description"), dict):
            desc = detail["description"].get("en", {}).get("literal", "")
        links = detail.get("_links", {})
        essential = [s.get("title", "") for s in links.get("hasEssentialSkill", []) if s.get("title")]
        optional = [s.get("title", "") for s in links.get("hasOptionalSkill", []) if s.get("title")]
        base["description"] = desc
        base["essential_skills"] = essential[:25]
        base["optional_skills"] = optional[:20]
        hydrated.append(base)

    raw_bytes = json.dumps({"searches": raw_responses, "hydrated_occupations": hydrated}, indent=2).encode("utf-8")
    raw_path = RAW_DIR / "esco_occupations_api.json"
    raw_path.write_bytes(raw_bytes)

    provenance = {
        "dataset_id": "esco_api_occupations_skills",
        "name": "ESCO (European Skills, Competences, Qualifications and Occupations) Official API Slice",
        "source_organization": "European Commission — Directorate-General for Employment, Social Affairs and Inclusion",
        "source_url": "https://ec.europa.eu/esco/api/resource/occupation",
        "landing_page": "https://esco.ec.europa.eu/en/use-esco/download",
        "license": "European Commission Reuse Notice / Open Data (Attribution required)",
        "license_url": "https://esco.ec.europa.eu/en/use-esco/use-esco-data",
        "collection_date_utc": datetime.now(timezone.utc).isoformat(),
        "record_count": len(hydrated),
        "unique_skills_count": len({sk for o in hydrated for sk in (o["essential_skills"] + o["optional_skills"])}),
        "sha256": sha256_bytes(raw_bytes),
        "local_raw_file": str(raw_path.relative_to(ROOT_DIR)).replace("\\", "/"),
        "data_classification": "official_occupational_reference",
    }
    return hydrated, provenance


def main() -> None:
    with httpx.Client(timeout=45, follow_redirects=True, headers={"User-Agent": "CareerBridge-ReferenceIngestor/1.0"}) as client:
        onet_occs, onet_prov = download_onet(client)
        esco_occs, esco_prov = fetch_esco(client)

    onet_out = PROCESSED_DIR / "onet_occupations.json"
    onet_bytes = json.dumps(list(onet_occs.values()), indent=2).encode("utf-8")
    onet_out.write_bytes(onet_bytes)

    esco_out = PROCESSED_DIR / "esco_occupations.json"
    esco_bytes = json.dumps(esco_occs, indent=2).encode("utf-8")
    esco_out.write_bytes(esco_bytes)

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "strict_real_data_policy": (
            "All records in this directory are downloaded directly from official public occupational "
            "taxonomies (O*NET 31.0 and European Commission ESCO API). They are strictly reference "
            "taxonomies and must never be presented as live job advertisements or candidate records."
        ),
        "datasets": onet_prov + [esco_prov],
        "processed_outputs": {
            "onet_occupations_file": str(onet_out.relative_to(ROOT_DIR)).replace("\\", "/"),
            "onet_occupations_count": len(onet_occs),
            "esco_occupations_file": str(esco_out.relative_to(ROOT_DIR)).replace("\\", "/"),
            "esco_occupations_count": len(esco_occs),
        },
    }
    (PROCESSED_DIR / "PROVENANCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done! O*NET occupations: {len(onet_occs)}, ESCO occupations: {len(esco_occs)}")


if __name__ == "__main__":
    main()
