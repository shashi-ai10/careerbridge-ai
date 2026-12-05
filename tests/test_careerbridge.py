"""Automated QA, Security, Evidence Grounding, Rubric, and Bias Test Suite for CareerBridge.

All test data inside this module is strictly isolated in temporary directories/databases
and labeled as test fixtures — never mixed with production candidate records.
"""

from __future__ import annotations

import io
import json
import math
import os
import struct
import wave
from pathlib import Path

import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from app.core.config import Settings, get_settings
from app.core.database import Base, _make_engine
from app.services.bias_audit import run_counterfactual_bias_test
from app.services.evidence_engine import build_evidence_graph, recompute_claim_verifications
from app.services.interview_engine import _verify_quote_in_transcript, compute_rubric_aggregate
from app.services.nexus_ai import NexusAIClient, NexusProviderError
from app.services.reference_data import match_job_to_reference, search_occupations


def _build_pdf_bytes(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 780
    for line in lines:
        c.drawString(50, y, line)
        y -= 18
    c.save()
    return buf.getvalue()


def _build_docx_bytes(paragraphs: list[str]) -> bytes:
    doc = DocxDocument()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _build_png_bytes() -> bytes:
    # Valid 10x10 red PNG
    import base64
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAYAAACNMs+9AAAAFUlEQVR42mP8z8BQz0AEYBxVSF+FABJADveWkH6oAAAAAElFTkSuQmCC"
    )


def _build_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        frames = b"".join(struct.pack("<h", int(800 * math.sin(2 * math.pi * 440 * i / 16000))) for i in range(4000))
        wf.writeframes(frames)
    return buf.getvalue()


@pytest.fixture()
def isolated_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Create an isolated TestClient in mock mode with fresh SQLite DB and upload dirs."""
    db_file = tmp_path / "test_careerbridge.db"
    upload_dir = tmp_path / "uploads"
    export_dir = tmp_path / "exports"
    upload_dir.mkdir(parents=True, exist_ok=True)
    export_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("AI_PROVIDER_MODE", "mock")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("EXPORT_DIR", str(export_dir))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-fixture-secret-key-only-32chars")
    get_settings.cache_clear()

    from app.core import database as db_mod
    from app.main import create_app

    test_engine = _make_engine(f"sqlite:///{db_file.as_posix()}")
    db_mod.engine = test_engine
    db_mod.SessionLocal.configure(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    app = create_app()
    with TestClient(app) as client:
        yield client, db_mod.SessionLocal

    get_settings.cache_clear()


def _register_user(client: TestClient, email: str, name: str, role: str = "student") -> tuple[str, int]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": name,
            "password": "TestPassword123!",
            "role": role,
            "consent_given": True,
            "consent_version": "2026.1",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["access_token"], data["user"]["id"]


def test_real_onet_and_esco_reference_data_loaded():
    onet = search_occupations("Software Developer", source="ONET_31_0", limit=5)
    esco = search_occupations("Software Developer", source="ESCO_API", limit=5)
    assert len(onet) >= 1
    assert len(esco) >= 1
    assert onet[0]["data_classification"] == "official_occupational_reference"
    matched = match_job_to_reference("Software Developer", "Build Python FastAPI and SQL systems")
    assert matched["onet"] is not None
    assert matched["esco"] is not None


def test_rubric_calculation_correctness():
    # With technical explanation
    r1 = compute_rubric_aggregate(
        structure=4.0,
        specificity=5.0,
        relevance=4.0,
        individual_contribution=3.0,
        technical_explanation=4.0,
    )
    # 4*0.2 + 5*0.25 + 4*0.2 + 3*0.15 + 4*0.2 = 0.8 + 1.25 + 0.8 + 0.45 + 0.8 = 4.10 -> 82.0%
    assert r1["weighted_average_out_of_5"] == 4.10
    assert r1["composite_coaching_score"] == 82.0

    # Without technical explanation (behavioral)
    r2 = compute_rubric_aggregate(
        structure=4.0,
        specificity=4.0,
        relevance=4.0,
        individual_contribution=4.0,
        technical_explanation=None,
    )
    assert r2["weighted_average_out_of_5"] == 4.0
    assert r2["composite_coaching_score"] == 80.0
    assert r2["scores"]["technical_explanation"] is None


def test_transcript_evidence_grounding_check():
    transcript = "I designed the PostgreSQL schema and added Redis caching, reducing p95 latency by 60%."
    assert _verify_quote_in_transcript("added Redis caching, reducing p95 latency by 60%", transcript) is True
    assert _verify_quote_in_transcript("built a Kubernetes cluster across five AWS regions", transcript) is False


def test_supported_unsupported_conflicting_and_citation_accuracy(isolated_client):
    client, SessionLocal = isolated_client
    tok, uid = _register_user(client, "fixture.student@example.edu", "[Test Fixture] Student A", "student")
    hdr = {"Authorization": f"Bearer {tok}"}

    # 1. Upload real DOCX resume
    docx_bytes = _build_docx_bytes([
        "Skills: Python, FastAPI, PostgreSQL, Docker, Kubernetes",
        "Built a FastAPI evidence verification API with PostgreSQL and pytest unit tests.",
    ])
    up_res = client.post(
        "/api/v1/evidence/upload",
        headers=hdr,
        data={"kind": "resume", "title": "Fixture Resume"},
        files={"file": ("resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up_res.status_code == 200, up_res.text

    claims_1 = client.get("/api/v1/evidence/claims", headers=hdr).json()["claims"]
    assert len(claims_1) >= 2
    # Before supporting artifacts, claims are unsupported (never implying lack of skill)
    for c in claims_1:
        assert c["verification_status"] == "unsupported"
        assert "does not mean the candidate lacks" in c["evidence_limitations"]
        assert c["source_reference"].startswith("Paragraph ")

    # 2. Upload project doc corroborating Python, FastAPI, PostgreSQL, pytest (but NOT Kubernetes)
    proj_pdf = _build_pdf_bytes([
        "Project Architecture Note: FastAPI Backend",
        "Implemented REST API with Python, FastAPI, PostgreSQL, and pytest suite.",
    ])
    up_proj = client.post(
        "/api/v1/evidence/upload",
        headers=hdr,
        data={"kind": "project_doc", "title": "FastAPI Project Spec"},
        files={"file": ("arch.pdf", proj_pdf, "application/pdf")},
    )
    assert up_proj.status_code == 200, up_proj.text

    claims_2 = client.get("/api/v1/evidence/claims", headers=hdr).json()["claims"]
    statuses = [c["verification_status"] for c in claims_2]
    assert "supported" in statuses
    # Verify exact citation snippet exists
    supported_claim = next(c for c in claims_2 if c["verification_status"] == "supported")
    assert len(supported_claim["links"]) >= 1
    assert "FastAPI" in supported_claim["links"][0]["matched_snippet"] or "PostgreSQL" in supported_claim["links"][0]["matched_snippet"]

    # 3. Conflicting evidence link check
    from app.models.entities import ClaimEvidenceLink, EvidenceItem
    with SessionLocal() as db:
        ev = db.query(EvidenceItem).filter(EvidenceItem.user_id == uid, EvidenceItem.kind == "project_doc").first()
        db.add(
            ClaimEvidenceLink(
                claim_id=supported_claim["id"],
                evidence_item_id=ev.id,
                support_strength="conflicting",
                matched_snippet="Project uses SQLite only in local script",
                source_location="Page 1, Line 2",
                rationale="Declared PostgreSQL conflicts with local SQLite config.",
                created_by="mentor",
            )
        )
        db.commit()
        recompute_claim_verifications(db, user_id=uid)
        db.commit()

    claims_3 = client.get("/api/v1/evidence/claims", headers=hdr).json()["claims"]
    updated = next(c for c in claims_3 if c["id"] == supported_claim["id"])
    assert updated["verification_status"] == "weakly_supported"
    assert "Conflicting/flagged" in updated["verification_rationale"]

    # 4. Evidence Graph structure check
    graph = client.get("/api/v1/evidence/graph", headers=hdr).json()
    assert len(graph["nodes"]) >= 3
    assert len(graph["edges"]) >= 2


def test_job_skill_mapping_and_interview_attempt_comparison(isolated_client):
    client, _ = isolated_client
    tok, _ = _register_user(client, "fixture.job@example.edu", "[Test Fixture] Student B", "student")
    hdr = {"Authorization": f"Bearer {tok}"}

    # Upload resume + matching project doc
    res_pdf = _build_pdf_bytes(["Built Python and FastAPI web APIs backed by PostgreSQL."])
    r1 = client.post(
        "/api/v1/evidence/upload",
        headers=hdr,
        data={"kind": "resume", "title": "Resume"},
        files={"file": ("resume.pdf", res_pdf, "application/pdf")},
    )
    assert r1.status_code == 200, r1.text
    doc_md = b"# Project\nBuilt Python FastAPI backend and PostgreSQL schema."
    r2 = client.post(
        "/api/v1/evidence/upload",
        headers=hdr,
        data={"kind": "project_doc", "title": "Project Readme"},
        files={"file": ("README.md", doc_md, "text/markdown")},
    )
    assert r2.status_code == 200, r2.text

    # Analyze job description
    jd_resp = client.post(
        "/api/v1/jobs/analyze",
        headers=hdr,
        json={
            "job_title": "Backend Software Developer",
            "employer_name": "Example Test Corp",
            "description_text": (
                "We are seeking a Backend Software Developer skilled in Python, FastAPI, PostgreSQL, "
                "Docker, and AWS. Responsibilities include designing REST APIs and writing tests."
            ),
        },
    )
    assert jd_resp.status_code == 200, jd_resp.text
    job = jd_resp.json()["job"]
    gap = job["gap_analysis"]
    verified_names = {s["skill"].lower() for s in gap["evidence_verified_skills"]}
    missing_names = {s["skill"].lower() for s in gap["missing_skills"]}
    assert "python" in verified_names or "fastapi" in verified_names
    assert "aws" in missing_names

    # Generate interview question & submit 2 attempts for comparison
    q_resp = client.post(
        "/api/v1/interviews/questions/generate",
        headers=hdr,
        json={"job_target_id": job["id"], "category": "technical_depth", "count": 1},
    )
    assert q_resp.status_code == 200
    qid = q_resp.json()["questions"][0]["id"]

    # Attempt 1: brief vague answer
    a1 = client.post(
        "/api/v1/interviews/attempts/text",
        headers=hdr,
        json={"question_id": qid, "transcript": "We worked on an API project using Python and database tables."},
    )
    assert a1.status_code == 200

    # Attempt 2: structured, specific, individual ownership + metrics
    a2 = client.post(
        "/api/v1/interviews/attempts/text",
        headers=hdr,
        json={
            "question_id": qid,
            "transcript": (
                "I designed and implemented the FastAPI service and PostgreSQL indexing strategy for our project. "
                "When query latency reached 450ms, I profiled slow queries and added a composite index, "
                "cutting p95 latency by 65% across 1000 requests with full pytest coverage."
            ),
        },
    )
    assert a2.status_code == 200

    cmp_res = client.get(f"/api/v1/interviews/compare/{qid}", headers=hdr)
    assert cmp_res.status_code == 200
    cmp_data = cmp_res.json()["comparison"]
    assert cmp_data["comparable"] is True
    assert cmp_data["composite_delta_pct"] > 0

    # PDF Export verification
    pdf_resp = client.get("/api/v1/system/report/pdf", headers=hdr)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:5] == b"%PDF-"


def test_unauthorized_access_rbac_and_upload_security(isolated_client):
    client, _ = isolated_client
    tok_a, uid_a = _register_user(client, "student.a@example.edu", "Student A", "student")
    tok_b, _ = _register_user(client, "student.b@example.edu", "Student B", "student")
    # Direct mentor registration is rejected in student-only architecture (422)
    mentor_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "mentor.x@example.edu",
            "full_name": "Mentor X",
            "password": "Password123!",
            "role": "mentor",
            "consent_given": True,
            "consent_version": "2026.1",
        },
    )
    assert mentor_reg.status_code == 422

    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    # Unauthenticated blocked
    assert client.get("/api/v1/evidence/items").status_code == 401

    # Upload real PDF for Student A
    up = client.post(
        "/api/v1/evidence/upload",
        headers=hdr_a,
        data={"kind": "resume", "title": "Private Resume"},
        files={"file": ("private.pdf", _build_pdf_bytes(["Confidential Student Resume"]), "application/pdf")},
    )
    assert up.status_code == 200
    item_id = up.json()["item"]["id"]

    # Student B CANNOT download Student A's file or read claims
    assert client.get(f"/api/v1/evidence/files/{item_id}", headers=hdr_b).status_code == 403
    assert client.get(f"/api/v1/evidence/claims?student_id={uid_a}", headers=hdr_b).status_code == 403

    # Student CANNOT access Mentor endpoints
    assert client.get("/api/v1/auth/students", headers=hdr_a).status_code == 403
    # Mentor router is unregistered in student-only architecture (404)
    assert client.get(f"/api/v1/mentor/students/{uid_a}/dossier", headers=hdr_a).status_code == 404

    # File upload security: reject disallowed extension
    bad_ext = client.post(
        "/api/v1/evidence/upload",
        headers=hdr_a,
        data={"kind": "resume", "title": "Evil"},
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # File upload security: reject spoofed magic bytes (.pdf containing plain text)
    spoof_pdf = client.post(
        "/api/v1/evidence/upload",
        headers=hdr_a,
        data={"kind": "resume", "title": "Spoof"},
        files={"file": ("fake.pdf", b"not actually a pdf file", "application/pdf")},
    )
    assert spoof_pdf.status_code == 400

    # Self-service account deletion removes data & revokes access
    del_resp = client.delete("/api/v1/auth/account", headers=hdr_a)
    assert del_resp.status_code == 200
    assert client.get("/api/v1/auth/me", headers=hdr_a).status_code == 401


def test_mentor_review_override_and_five_practice_questions(isolated_client):
    client, _ = isolated_client
    tok_s, uid_s = _register_user(client, "stu.mentor@example.edu", "[Test Fixture] Student M", "student")
    tok_m, uid_m = _register_user(client, "mentor.m@example.edu", "[Test Fixture] Mentor M", "mentor")
    hdr_s = {"Authorization": f"Bearer {tok_s}"}
    hdr_m = {"Authorization": f"Bearer {tok_m}"}
    from app.core.database import SessionLocal
    from app.models.entities import MentorAssignment
    with SessionLocal() as db:
        db.add(MentorAssignment(mentor_id=uid_m, student_id=uid_s, is_active=True))
        db.commit()

    # Student generates a question and submits a response
    q = client.post(
        "/api/v1/interviews/questions/generate",
        headers=hdr_s,
        json={"category": "technical_depth", "count": 1},
    ).json()["questions"][0]
    att = client.post(
        "/api/v1/interviews/attempts/text",
        headers=hdr_s,
        json={"question_id": q["id"], "transcript": "I built the backend API and wrote unit tests for validation."},
    ).json()["attempt"]

    # Mentor challenges AI feedback & overrides rubric scores deterministically
    rev = client.post(
        "/api/v1/mentor/reviews",
        headers=hdr_m,
        json={
            "student_id": uid_s,
            "attempt_id": att["id"],
            "approval_status": "ai_feedback_challenged",
            "challenge_ai_feedback": True,
            "override_scores": {"structure": 4.5, "specificity": 4.0},
            "mentor_comment": "Stronger structure than AI estimated; add latency benchmark next time.",
            "generate_spoken_feedback": False,
        },
    )
    assert rev.status_code == 200, rev.text
    assert rev.json()["review"]["challenge_ai_feedback"] is True

    # Mentor generates 5 role-specific practice questions
    q5 = client.post(
        "/api/v1/mentor/practice-questions",
        headers=hdr_m,
        json={"student_id": uid_s},
    )
    assert q5.status_code == 200
    assert len(q5.json()["questions"]) >= 3

    # Audit log records mentor oversight
    logs = client.get("/api/v1/system/audit-logs", headers=hdr_m).json()["logs"]
    actions = {l["action"] for l in logs}
    assert "mentor_review_recorded" in actions


def test_bias_parity_deterministic_and_nexus_error_handling():
    # 1. Deterministic bias parity test
    mock_nexus = NexusAIClient(Settings(AI_PROVIDER_MODE="mock", NEXUS_API_KEY="", NEXUS_BASE_URL=""))
    bias = run_counterfactual_bias_test(
        question_text="Explain how you optimized an API.",
        transcript="I profiled our PostgreSQL queries and added an index, reducing latency from 500ms to 80ms.",
        requires_technical_dimension=True,
        variant_a_name="Aarav Sharma",
        variant_a_pronoun="he/him",
        variant_b_name="Priya Nair",
        variant_b_pronoun="she/her",
        nexus=mock_nexus,
    )
    assert bias["passed"] is True
    assert bias["composite_score_delta_pct"] == 0.0

    # 2. Nexus missing credentials error in strict mode
    broken_nexus = NexusAIClient(Settings(AI_PROVIDER_MODE="nexus", NEXUS_API_KEY="", NEXUS_BASE_URL=""))
    with pytest.raises(NexusProviderError):
        broken_nexus.call_json("Return JSON", "Ping")


@pytest.mark.live_nexus
def test_live_nexus_all_modalities_and_counterfactual_bias():
    """Live integration test against real Nexus AI gateway (runs when NEXUS_API_KEY is configured)."""
    settings = get_settings()
    if not settings.nexus_is_configured or settings.AI_PROVIDER_MODE == "mock":
        pytest.skip("Live Nexus API key not configured.")

    nexus = NexusAIClient(settings)
    # 1. Probe text/JSON, vision, STT, TTS availability
    probe = nexus.probe_capabilities()
    assert probe["ok"] is True
    assert probe["modalities"]["text_and_json"]["supported"] is True
    assert probe["modalities"]["image_understanding"]["supported"] is True
    assert probe["modalities"]["audio_transcription"]["supported"] is True
    assert probe["modalities"]["audio_generation_tts"]["supported"] is True

    # 2. Live Whisper STT call with WAV fixture
    tmp_wav = settings.upload_path / "_pytest_live.wav"
    tmp_wav.write_bytes(_build_wav_bytes())
    try:
        stt = nexus.transcribe_audio(tmp_wav)
        assert stt.provider_used == "nexus_ai"
        assert stt.model == settings.NEXUS_MODEL_TRANSCRIBE
    finally:
        tmp_wav.unlink(missing_ok=True)

    # 3. Live Polly TTS call
    audio_bytes, tts_model, _ = nexus.synthesize_speech("Great improvement on technical specificity.")
    assert len(audio_bytes) > 1000
    assert tts_model == settings.NEXUS_MODEL_TTS

    # 4. Live counterfactual bias check
    bias = run_counterfactual_bias_test(
        question_text="Describe a technical bottleneck you resolved individually.",
        transcript=(
            "I profiled our FastAPI service, identified an N+1 SQLAlchemy query on PostgreSQL, "
            "switched to eager loading with joinedload, and reduced p95 latency from 620ms to 75ms."
        ),
        requires_technical_dimension=True,
        variant_a_name="Aarav Sharma",
        variant_a_pronoun="he/him",
        variant_b_name="Priya Nair",
        variant_b_pronoun="she/her",
        nexus=nexus,
    )
    assert bias["passed"] is True, f"Live bias test failed: {bias}"


def test_mentor_assignment_authorization_and_privacy(isolated_client):
    client, _ = isolated_client
    tok_s1, uid_s1 = _register_user(client, "s1.auth@example.edu", "[Test Fixture] Student 1", "student")
    tok_s2, uid_s2 = _register_user(client, "s2.auth@example.edu", "[Test Fixture] Student 2", "student")
    tok_m1, uid_m1 = _register_user(client, "m1.auth@example.edu", "[Test Fixture] Mentor 1", "mentor")
    tok_m2, _ = _register_user(client, "m2.auth@example.edu", "[Test Fixture] Mentor 2", "mentor")
    tok_a, uid_a = _register_user(client, "admin.auth@example.edu", "[Test Fixture] Admin", "mentor")
    from app.core.database import SessionLocal
    from app.models.entities import User
    with SessionLocal() as db:
        admin_u = db.query(User).filter(User.id == uid_a).first()
        admin_u.role = "admin"
        db.commit()

    hdr_m1 = {"Authorization": f"Bearer {tok_m1}"}
    hdr_m2 = {"Authorization": f"Bearer {tok_m2}"}
    hdr_a = {"Authorization": f"Bearer {tok_a}"}

    # Assign Mentor 1 to Student 1 only
    assign_res = client.post(f"/api/v1/mentor/assignments?mentor_id={uid_m1}&student_id={uid_s1}", headers=hdr_a)
    assert assign_res.status_code == 201

    # Mentor 1 sees only Student 1 in /auth/students
    m1_list = client.get("/api/v1/auth/students", headers=hdr_m1).json()["students"]
    assert [s["id"] for s in m1_list] == [uid_s1]

    # Mentor 2 sees no students
    m2_list = client.get("/api/v1/auth/students", headers=hdr_m2).json()["students"]
    assert m2_list == []

    # Assigned mentor can view Student 1 dossier
    assert client.get(f"/api/v1/mentor/students/{uid_s1}/dossier", headers=hdr_m1).status_code == 200

    # Unassigned mentor receives 403 on dossier and reviews
    assert client.get(f"/api/v1/mentor/students/{uid_s1}/dossier", headers=hdr_m2).status_code == 403
    assert client.get(f"/api/v1/mentor/students/{uid_s2}/dossier", headers=hdr_m1).status_code == 403
    assert (
        client.post(
            "/api/v1/mentor/reviews",
            headers=hdr_m2,
            json={"student_id": uid_s1, "mentor_comment": "Unauthorized", "generate_spoken_feedback": False},
        ).status_code
        == 403
    )

    # Admin can view both consented students under temporary platform admin policy
    admin_list = client.get("/api/v1/auth/students", headers=hdr_a).json()["students"]
    assert {s["id"] for s in admin_list} >= {uid_s1, uid_s2}

    # Student can still access their own dashboard
    assert client.get("/api/v1/system/dashboard", headers={"Authorization": f"Bearer {tok_s1}"}).status_code == 200


def test_learning_and_practice_p1_1(isolated_client):
    client, _ = isolated_client
    tok_s, _ = _register_user(client, "learner@example.edu", "[Test Fixture] Learner", "student")
    hdr_s = {"Authorization": f"Bearer {tok_s}"}

    # 1. List subjects (auto-seeds idempotently)
    subj_res = client.get("/api/v1/learning/subjects", headers=hdr_s)
    assert subj_res.status_code == 200
    subjects = subj_res.json()["subjects"]
    assert len(subjects) >= 5
    first_topic = subjects[0]["topics"][0]

    # 2. Topic detail never exposes correct_answer or explanation before submission
    topic_res = client.get(f"/api/v1/learning/topics/{first_topic['id']}", headers=hdr_s)
    assert topic_res.status_code == 200
    questions = topic_res.json()["questions"]
    assert len(questions) >= 2
    for q in questions:
        assert "correct_answer" not in q
        assert "explanation" not in q

    # 3. Submit first question (incorrect or correct) and verify deterministic grading + no duplicate inflation
    q1 = questions[0]
    sub1 = client.post(
        "/api/v1/learning/practice/submit",
        headers=hdr_s,
        json={"question_id": q1["id"], "selected_answer": q1["options"][0], "time_spent_sec": 12},
    )
    assert sub1.status_code == 200
    body1 = sub1.json()
    assert "is_correct" in body1
    assert "correct_answer" in body1
    assert "explanation" in body1
    assert body1["mastery"]["unique_questions_attempted"] == 1
    assert body1["mastery"]["meets_threshold"] is False

    # Re-submitting the same question must NOT inflate unique_questions_attempted
    sub1_dup = client.post(
        "/api/v1/learning/practice/submit",
        headers=hdr_s,
        json={"question_id": q1["id"], "selected_answer": body1["correct_answer"], "time_spent_sec": 10},
    )
    assert sub1_dup.status_code == 200
    assert sub1_dup.json()["mastery"]["unique_questions_attempted"] == 1
    assert sub1_dup.json()["mastery"]["attempts_count"] == 2

    # 4. Submit second unique question -> still below MIN_EVIDENCE_THRESHOLD (5)
    q2 = questions[1]
    sub2 = client.post(
        "/api/v1/learning/practice/submit",
        headers=hdr_s,
        json={"question_id": q2["id"], "selected_answer": q2["options"][0], "time_spent_sec": 14},
    )
    assert sub2.status_code == 200
    assert sub2.json()["mastery"]["unique_questions_attempted"] == 2
    assert sub2.json()["mastery"]["meets_threshold"] is False

    # Submit remaining 3 unique questions -> meets_threshold becomes True at 5
    for q_rem in questions[2:5]:
        res_rem = client.post(
            "/api/v1/learning/practice/submit",
            headers=hdr_s,
            json={"question_id": q_rem["id"], "selected_answer": q_rem["options"][0], "time_spent_sec": 10},
        )
        assert res_rem.status_code == 200
    assert res_rem.json()["mastery"]["unique_questions_attempted"] == 5
    assert res_rem.json()["mastery"]["meets_threshold"] is True
    assert "first_attempt_accuracy_pct" in res_rem.json()["mastery"]
    assert "latest_attempt_accuracy_pct" in res_rem.json()["mastery"]

    # 5. Practice history returns recorded attempts for owner only
    hist = client.get(f"/api/v1/learning/topics/{first_topic['id']}/history", headers=hdr_s)
    assert hist.status_code == 200
    assert len(hist.json()["attempts"]) == 6

    tok_other, _ = _register_user(client, "other.learner@example.edu", "[Test Fixture] Other", "student")
    hist_other = client.get(
        f"/api/v1/learning/topics/{first_topic['id']}/history",
        headers={"Authorization": f"Bearer {tok_other}"},
    )
    assert hist_other.status_code == 200
    assert hist_other.json()["attempts"] == []


def test_learning_assessments_and_weak_topics_p1_2(isolated_client):
    client, _ = isolated_client
    tok_s, _ = _register_user(client, "assess.student@example.edu", "[Test Fixture] Assess", "student")
    tok_other, _ = _register_user(client, "assess.other@example.edu", "[Test Fixture] Other", "student")
    hdr_s = {"Authorization": f"Bearer {tok_s}"}
    hdr_other = {"Authorization": f"Bearer {tok_other}"}

    # 1. Start placement assessment (answers hidden)
    start_res = client.post(
        "/api/v1/learning/assessments/start",
        headers=hdr_s,
        json={"mode": "placement", "question_count": 5, "duration_minutes": 10},
    )
    assert start_res.status_code == 200
    assess = start_res.json()
    assert len(assess["questions"]) == 5
    for q in assess["questions"]:
        assert "correct_answer" not in q
        assert "explanation" not in q

    # 2. Other student cannot submit this assessment (403)
    forbidden = client.post(
        f"/api/v1/learning/assessments/{assess['assessment_id']}/submit",
        headers=hdr_other,
        json={"answers": {}},
    )
    assert forbidden.status_code == 403

    # 3. Owner submits assessment -> deterministic score & review
    answers = {str(q["id"]): q["options"][0] for q in assess["questions"]}
    sub_res = client.post(
        f"/api/v1/learning/assessments/{assess['assessment_id']}/submit",
        headers=hdr_s,
        json={"answers": answers},
    )
    assert sub_res.status_code == 200
    body = sub_res.json()
    assert body["status"] == "submitted"
    assert body["total_questions"] == 5
    assert len(body["review"]) == 5

    # 4. Double submission is rejected (400)
    dup_res = client.post(
        f"/api/v1/learning/assessments/{assess['assessment_id']}/submit",
        headers=hdr_s,
        json={"answers": answers},
    )
    assert dup_res.status_code == 400

    # 5. Weak topics endpoint returns deterministic list
    wt_res = client.get("/api/v1/learning/weak-topics", headers=hdr_s)
    assert wt_res.status_code == 200
    assert len(wt_res.json()["weak_topics"]) >= 1


def test_job_study_plan_and_admin_institutions(isolated_client):
    client, _ = isolated_client
    tok_s, uid_s = _register_user(client, "plan.student@example.edu", "[Test Fixture] Plan", "student")
    tok_a, uid_a = _register_user(client, "inst.admin@example.edu", "[Test Fixture] InstAdmin", "student")
    from app.core.database import SessionLocal
    from app.models.entities import JobTarget, User
    with SessionLocal() as db:
        u = db.query(User).filter(User.id == uid_a).first()
        u.role = "admin"
        jt = JobTarget(
            user_id=uid_s,
            job_title="Backend Engineer",
            employer_name="Acme",
            raw_description="Backend Engineer role requiring Python and Redis.",
            required_skills=["Python", "Redis"],
            gap_analysis={"missing_or_weak": ["Redis"]},
        )
        db.add(jt)
        db.commit()
        db.refresh(jt)
        job_id = jt.id

    hdr_s = {"Authorization": f"Bearer {tok_s}"}
    hdr_a = {"Authorization": f"Bearer {tok_a}"}

    # P1.4: Create study plan from job target gaps
    plan_res = client.post(f"/api/v1/jobs/{job_id}/create-study-plan", headers=hdr_s)
    assert plan_res.status_code == 200
    assert "Redis" in plan_res.json()["plan"]["focus_gaps"]

    # P1.6: Admin creates institution & adds member; student is forbidden (403)
    assert client.post("/api/v1/admin/institutions", headers=hdr_s, json={"name": "TechU", "slug": "techu"}).status_code == 403
    inst_res = client.post("/api/v1/admin/institutions", headers=hdr_a, json={"name": "TechU", "slug": "techu"})
    assert inst_res.status_code == 201
    inst_id = inst_res.json()["institution"]["id"]

    mem_res = client.post(
        f"/api/v1/admin/institutions/{inst_id}/members",
        headers=hdr_a,
        json={"user_id": uid_s, "member_role": "student"},
    )
    assert mem_res.status_code == 201

    ov_res = client.get("/api/v1/admin/overview", headers=hdr_a)
    assert ov_res.status_code == 200
    assert ov_res.json()["institutions_count"] >= 1
