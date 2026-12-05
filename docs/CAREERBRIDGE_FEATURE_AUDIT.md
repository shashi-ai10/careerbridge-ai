# CareerBridge — Complete Feature Audit Report

**Project:** `C:\Users\shash\Downloads\Careerbridge-ai`  
**Audit Date:** 2026-12-03

---

## Step 1: Product Overview
- **What CareerBridge Does:** An evidence-based career readiness and interview preparation platform that links resume claims to verifiable artifacts (GitHub repositories, project documents, screenshots), maps skill gaps against real job descriptions and O*NET 31.0 / ESCO occupational standards, and evaluates practice interviews on a 5-dimension substance rubric.
- **Intended Users:** University students/candidates, career mentors/placement reviewers, and institutional administrators.
- **Core Modules:**
  - Frontend (`frontend/src/pages/`): `AuthPage`, `DashboardPage`, `EvidencePage`, `JobsPage`, `InterviewPage`, `PerformancePage`, `MentorPage`, `TrustPage`.
  - Backend (`backend/app/services/`): `nexus_ai.py`, `document_parser.py`, `evidence_engine.py`, `github_inspector.py`, `job_intelligence.py`, `interview_engine.py`, `bias_audit.py`, `reference_data.py`, `report_exporter.py`.
  - Database (`backend/app/models/entities.py`): SQLAlchemy models for users, evidence items, resume claims, job targets, interview questions/attempts, and mentor reviews/improvement plans.

---

## Step 2: Existing Features & Classification

| Feature | Frontend | Backend | Nexus AI | Status | Evidence & Notes |
|---|---|---|---|---|---|
| **Authentication & RBAC** | `AuthPage.tsx`, `auth.tsx` | `/auth/register`, `/auth/login`, `/auth/me`, `/auth/profile` | None | **FULLY WORKING** | Verified live registration & login on port `8001` with JWT & role routing (`student`, `mentor`, `admin`). |
| **Student Readiness Dashboard** | `DashboardPage.tsx` | `/system/dashboard`, `/jobs/reference/search` | None | **FULLY WORKING** | Displays real claim counts, artifact counts, 8-step onboarding progress, and O*NET/ESCO profile linking. |
| **Resume & Evidence Lab** | `EvidencePage.tsx`, `EvidenceGraphCanvas.tsx` | `/evidence/upload`, `/evidence/github`, `/evidence/items`, `/evidence/claims`, `/evidence/graph` | Claim extraction & vision analysis | **PARTIALLY WORKING** | File upload, GitHub tree inspection, and graph rendering work; live AI extraction currently fails when Nexus gateway upstream keys return `401`. |
| **Job Intelligence & Skill Gaps** | `JobsPage.tsx` | `/jobs/analyze`, `/jobs/reference/*`, `/jobs` | Skill extraction & gap mapping | **PARTIALLY WORKING** | O*NET 31.0 / ESCO search works deterministically; AI job-description parsing depends on live Nexus AI keys. |
| **AI Interview Studio** | `InterviewPage.tsx` | `/interviews/questions/generate`, `/interviews/attempts/text`, `/interviews/attempts/audio` | Question gen, Whisper transcription, 5-dim rubric | **PARTIALLY WORKING** | Browser MediaRecorder & text submission UI work; Whisper/LLM evaluation requires valid Nexus upstream keys. |
| **Performance & Improvement Centre** | `PerformancePage.tsx` | `/interviews/performance`, `/mentor/improvement-plans` | None (deterministic metrics) | **FULLY WORKING** | Computes deterministic averages, deltas, and Recharts radar/line charts from recorded attempts. |
| **Mentor Workspace** | `MentorPage.tsx` | `/auth/students`, `/mentor/students/{id}/dossier`, `/mentor/reviews`, `/mentor/improvement-plans` | Optional TTS spoken feedback | **PARTIALLY WORKING** | Student dossier, score overrides, and improvement plans work; TTS audio depends on Nexus TTS key. |
| **Trust, Bias & Privacy Controls** | `TrustPage.tsx` | `/system/provenance`, `/system/nexus/probe`, `/system/bias-audit`, `/auth/consent/withdraw`, `/auth/account` | Bias audit & probe | **PARTIALLY WORKING** | Consent withdrawal, account deletion, and provenance work; live probe & bias audit depend on Nexus AI keys. |
| **PDF Readiness Report** | `AppShell.tsx`, `DashboardPage.tsx` | `/system/report/pdf` | None | **FULLY WORKING** | Generates downloadable PDF from persisted user evidence and interview data. |

---

## Step 3: Student Journey
1. **Registration & Consent** (`AuthPage.tsx`) → Works.
2. **Profile & Target Role Setup** (`DashboardPage.tsx`) → Works with O*NET 31.0 / ESCO search.
3. **Resume & Artifact Upload** (`EvidencePage.tsx`) → Upload works; AI claim extraction blocked if Nexus upstream keys return `401`.
4. **Job Gap Analysis** (`JobsPage.tsx`) → Reference lookup works; AI parsing blocked if Nexus upstream keys return `401`.
5. **Interview Practice & Evaluation** (`InterviewPage.tsx`) → UI & recording work; AI scoring blocked if Nexus upstream keys return `401`.
6. **Performance Tracking** (`PerformancePage.tsx`) → Works deterministically once attempts exist.

---

## Step 4: Mentor & Admin Journey
- Mentors/Admins are routed to `/mentor` (`MentorPage.tsx`) via `ProtectedRoute` in `App.tsx`.
- Can list students (`/auth/students`), inspect full evidence dossiers, challenge AI feedback, override `structure` / `specificity` rubric scores, create improvement plans, and generate spoken feedback.

---

## Step 5: AI Functionality Audit (`nexus_ai.py`)
- **Gateway**: `https://nexusapi.navigatelabs.ai` (`/v1/chat/completions`, `/v1/audio/transcriptions`, `/v1/audio/speech`).
- **Configured Models**: `gpt-6-luna` (text), `claude-haiku-5-5` (fallback), `gpt-5.6-luna` (vision).
- **Current Blocker**: Read-only audit confirmed `/models` returns `200 OK` (17 models), but inference on `gpt-6-luna` and `claude-haiku-5-5` returns `HTTP 401` due to expired/invalid upstream provider keys on the Nexus gateway.

---

## Step 6: Database & API Audit
- **Models** (`backend/app/models/entities.py`): Users, EvidenceItems, ResumeClaims, JobTargets, InterviewQuestions, InterviewAttempts, MentorReviews, ImprovementPlans.
- **Security & Privacy**: JWT bearer auth, role-based route guards, self-service consent withdrawal (`/auth/consent/withdraw`), and full account + file deletion (`/auth/account`).
- **Gamification Check**: Confirmed **zero** XP, level, badge, streak, or leaderboard tables/endpoints/components exist in `Careerbridge-ai`.

---

## Step 7: Missing & Weak Features
1. **Broken/Blocked AI Inference**: Upstream Nexus API keys need rotation so `pytest` and live AI features succeed.
2. **Adaptive Follow-Up Interviews**: Current `InterviewPage.tsx` evaluates single-turn answers; multi-turn adaptive follow-ups are not yet implemented.
3. **Institutional Placement Analytics**: No cohort-level placement/readiness aggregation view for university admins.

---

## Step 8 & 9: Recommended Feature Set & Prioritization
- **P0 (Essential)**:
  - Restore valid Nexus AI upstream credentials & pass full `pytest` suite.
  - End-to-end verification of Resume → Evidence → Job Gap → Interview → PDF Report.
- **P1 (Important Improvements)**:
  - Multi-turn adaptive interview follow-up questions.
  - Structured learning resource recommendations linked to missing job skills.
- **P2 (Future)**:
  - Institutional cohort readiness dashboard for placement officers.
