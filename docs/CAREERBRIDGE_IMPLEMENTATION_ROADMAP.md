# CareerBridge — Step-by-Step Implementation Roadmap

**Project:** `C:\Users\shash\Downloads\Careerbridge-ai`

---

## Phase 1: Stabilize Core AI & Functional Verification (P0 — Recommended First Phase)
- **Features**: Restore live Nexus AI inference (text, vision, Whisper, TTS) and verify all existing endpoints.
- **Reuse**: Existing `backend/app/services/nexus_ai.py`, `tests/test_careerbridge.py`.
- **Backend / Config Changes**: Rotate/update `NEXUS_API_KEY` (or upstream provider keys on `https://nexusapi.navigatelabs.ai`).
- **Testing Requirements**: Run `PYTHONPATH=backend pytest -q` and confirm all tests pass without hanging.
- **Definition of Done**: `POST /api/system/nexus/probe` returns `200 OK` and `pytest` passes 100%.

## Phase 2: End-to-End Student Journey Verification (P0)
- **Features**: Verify Resume Upload → Claim Extraction → GitHub/Doc Corroboration → Job Gap Analysis → Interview Studio → PDF Export.
- **Reuse**: `EvidencePage.tsx`, `JobsPage.tsx`, `InterviewPage.tsx`, `DashboardPage.tsx`.
- **Testing Requirements**: Automated browser verification across desktop & mobile viewports with zero console/network errors.
- **Definition of Done**: Every student workflow persists to SQLite/PostgreSQL and renders real data.

## Phase 3: Adaptive Follow-Up Interviews & Learning Resources (P1)
- **Features**: Multi-turn follow-up questions in `InterviewPage.tsx` grounded in the candidate's previous answer; curated learning assignments tied to `missing_or_weak` job skills.
- **Backend / DB Changes**: Add `parent_attempt_id` to `InterviewAttempt` and a `learning_resources` mapping in `job_intelligence.py`.
- **Definition of Done**: Students can complete a 2–3 turn adaptive interview and view rubric comparison across turns.

## Phase 4: Institutional Placement Reporting (P2)
- **Features**: Cohort-level readiness summary for `admin` role (aggregated, non-ranking, privacy-preserving).
- **Definition of Done**: Admins can export anonymized cohort readiness metrics without exposing individual coaching scores as hiring rankings.
