# Real Dataset Provenance & Licensing Report

All reference datasets bundled with CareerBridge were retrieved directly from official public occupational standards on `2026-12-01` via [`scripts/fetch_reference_datasets.py`](../scripts/fetch_reference_datasets.py) and indexed in [`data/reference/PROVENANCE_MANIFEST.json`](../data/reference/PROVENANCE_MANIFEST.json).

> **Strict Real-Data Policy**: Official O*NET and ESCO datasets are strictly occupational reference taxonomies. They are never presented as live employer job postings, candidate resumes, or real-world project evidence. No synthetic candidate accounts or fake job ads are seeded into production.

## 1. Official Occupational Reference Datasets

| Dataset | Source Organization | Source URL | License | Collection Date (UTC) | Record Count | SHA-256 |
|---|---|---|---|---|---|---|
| O*NET 31.0 — Occupation Data | U.S. Dept. of Labor / O*NET Center | `https://www.onetcenter.org/dl_files/database/db_31_0_csv/occupation_data.csv` | CC BY 4.0 | `2026-12-01T14:49:21Z` | `1,016` | `a09eae1d6609686e44e05b7290993a1c8b523d8ca224bc0eedc194c855c3ee02` |
| O*NET 31.0 — Software Skills | U.S. Dept. of Labor / O*NET Center | `https://www.onetcenter.org/dl_files/database/db_31_0_csv/software_skills.csv` | CC BY 4.0 | `2026-12-01T14:49:29Z` | `31,821` | `6aabb96b464288db849580e6510530efff3f80e25dde2bb23f1fc36bb526b016` |
| O*NET 31.0 — Essential Skills | U.S. Dept. of Labor / O*NET Center | `https://www.onetcenter.org/dl_files/database/db_31_0_csv/essential_skills.csv` | CC BY 4.0 | `2026-12-01T14:49:34Z` | `18,200` | `68c4d31d8c55077238395dca40cc4e6d32e6a608b5474bb8264b1f98ae415bd7` |
| O*NET 31.0 — Transferable Skills | U.S. Dept. of Labor / O*NET Center | `https://www.onetcenter.org/dl_files/database/db_31_0_csv/transferable_skills.csv` | CC BY 4.0 | `2026-12-01T14:49:47Z` | `45,500` | `f17d0419e818a3bf2f55076510c76c4aef01cc8f5aee2670d2f44f6f44ac60f7` |
| O*NET 31.0 — Knowledge | U.S. Dept. of Labor / O*NET Center | `https://www.onetcenter.org/dl_files/database/db_31_0_csv/knowledge.csv` | CC BY 4.0 | `2026-12-01T14:50:04Z` | `60,060` | `88092e17d16096cdebe292fee4389deb460edda24ae8b4637212c69c71562f55` |
| O*NET 31.0 — Task Statements | U.S. Dept. of Labor / O*NET Center | `https://www.onetcenter.org/dl_files/database/db_31_0_csv/task_statements.csv` | CC BY 4.0 | `2026-12-01T14:50:12Z` | `18,838` | `4568e14d8db6f05551ad37e056e909b13ebae4a26bcb5ff915bb5f281d582c57` |
| ESCO Official API Slice | European Commission (DG EMPL) | `https://ec.europa.eu/esco/api/resource/occupation` | EC Reuse Notice / Open Data | `2026-12-01T14:51:03Z` | `35` occupations (`738` unique skills) | `e3ac6df173f7bd826c5eedafa89ac8ea1b7dcff787af3d2fc0e3be21ff6bd84c` |

## 2. Candidate, Job & Test Data Separation

- **Candidate Resumes, Artifacts, GitHub Repositories, & Recordings**: Provided directly by consenting users through authenticated upload endpoints (`/api/v1/evidence/upload`, `/api/v1/evidence/github`, `/api/v1/interviews/attempts/audio`).
- **Employer Job Descriptions**: Provided directly by users as real job text or fetched with explicit URL + UTC retrieval timestamp (`/api/v1/jobs/analyze`).
- **Automated Test Fixtures**: Isolated strictly inside temporary pytest directories (`tests/test_careerbridge.py`) and labeled `[Test Fixture]`; never seeded into the production SQLite/PostgreSQL database.
