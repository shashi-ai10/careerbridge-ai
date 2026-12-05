# CareerBridge — System Architecture

## 1. Architectural Overview

CareerBridge is built on a clean separation between **deterministic verification & scoring**, **exclusive Nexus AI interpretation**, **real occupational reference taxonomies (O*NET 31.0 & ESCO)**, and **access-controlled candidate evidence storage**.

```text
React + TypeScript + Tailwind + Recharts (frontend/)
        │  REST / JSON + Bearer JWT (zero secrets in browser)
        ▼
FastAPI Backend (/api/v1)
 ├── core/config.py        # Pydantic Settings (.env, capability-routed Nexus config)
 ├── core/database.py      # SQLAlchemy 2.0 ORM (SQLite dev / PostgreSQL ready)
 ├── core/security.py      # Argon2id password hashing, JWT, RBAC, magic-byte upload checks
 ├── core/audit.py         # Immutable structured audit log
 ├── services/nexus_ai.py  # Exclusive Nexus AI provider (text/JSON, vision, Whisper STT, Polly TTS)
 ├── services/document_parser.py   # pdfplumber & python-docx line/page citation extractor
 ├── services/github_inspector.py  # Public GitHub REST API inspector (tree, commits, manifests, README)
 ├── services/evidence_engine.py   # Deterministic claim linker + SVG Evidence Graph builder
 ├── services/reference_data.py    # O*NET 31.0 (1,016 occupations) & ESCO API (35 hydrated occupations)
 ├── services/job_intelligence.py  # Real URL / JD parser + deterministic skill gap mapper
 ├── services/interview_engine.py  # Question generator, transcript-grounded 5-dim rubric, attempt comparison
 ├── services/bias_audit.py        # Counterfactual name/pronoun bias verification engine
 └── services/report_exporter.py   # ReportLab PDF Career Readiness & Evidence Report
```

## 2. Core Design Invariants

1. **Verify What Candidates Demonstrate**:
   - Resume claims extracted by Nexus AI preserve exact `[Page X, Line Y]` or `[Paragraph N]` citations.
   - Claims are classified deterministically (`supported`, `weakly_supported`, `unsupported`) against non-resume corroborating artifacts (`github_repo`, `project_doc`, `screenshot`, `interview_statement`).
   - An `unsupported` status strictly means no corroborating artifact has been submitted yet—it never implies the candidate lacks the skill.

2. **Deterministic Mathematical & Governance Boundary**:
   - Rubric weights (`Structure 20%`, `Specificity 25%`, `Relevance 20%`, `Individual Contribution 15%`, `Technical Explanation 20%`—re-normalized cleanly when technical explanation is not applicable), weighted percentages, and attempt-over-attempt deltas are computed deterministically in `interview_engine.py`.
   - Job skill gap classification (`evidence_verified`, `weakly_supported`, `claimed_unverified`, `missing`) is computed deterministically in `job_intelligence.py`.
   - AI never invents evidence, never scores protected characteristics (accent, vocal tone, gender, identity), and never produces hiring decisions.

3. **Security, RBAC & Privacy**:
   - Passwords hashed with Argon2id; sessions authenticated via HS256 JWT.
   - Candidate files are stored outside web roots inside `data/uploads/user_{id}/` after extension allow-list, size bounds, path traversal defense, and magic-byte signature verification.
   - File download endpoints (`/api/v1/evidence/files/{id}`, `/api/v1/interviews/attempts/{id}/audio`, `/api/v1/mentor/reviews/{id}/audio`) enforce strict ownership or authorized mentor checks.
   - Candidates can withdraw consent (`POST /api/v1/auth/consent/withdraw`) or permanently delete their account and all stored files (`DELETE /api/v1/auth/account`).
