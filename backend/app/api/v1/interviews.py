"""AI Interview Studio, Audio Transcription, Attempt Comparison, and Performance Centre endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    ALLOWED_UPLOAD_CATEGORIES,
    assert_student_access,
    get_current_user,
    validate_and_save_upload,
)
from app.models.entities import (
    ImprovementPlan,
    InterviewAttempt,
    InterviewQuestion,
    JobTarget,
    User,
)
from app.schemas.api import InterviewQuestionGenerateRequest, TextAnswerSubmitRequest
from app.services.evidence_engine import recompute_claim_verifications
from app.services.interview_engine import (
    FAIRNESS_POLICY_NOTICE,
    compare_question_attempts,
    evaluate_interview_answer,
    generate_grounded_questions,
)
from app.services.nexus_ai import NexusAIClient, NexusProviderError

router = APIRouter(prefix="/interviews", tags=["AI Interview Studio & Performance"])


@router.post("/questions/generate")
def generate_questions(
    payload: InterviewQuestionGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = None
    if payload.job_target_id is not None:
        job = db.query(JobTarget).filter(JobTarget.id == payload.job_target_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Target job not found.")
        assert_student_access(current_user, job.user_id)

    nexus = NexusAIClient()
    try:
        questions = generate_grounded_questions(
            db,
            user_id=current_user.id,
            job=job,
            category=payload.category,
            count=payload.count,
            nexus=nexus,
        )
    except NexusProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Nexus AI error: {exc}") from exc

    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="interview_questions_generated",
        resource_type="interview_question",
        details={"count": len(questions), "category": payload.category, "job_target_id": payload.job_target_id},
    )
    db.commit()
    return {"questions": [_serialize_question(q) for q in questions]}


@router.get("/questions")
def list_questions(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)

    qs = (
        db.query(InterviewQuestion)
        .filter(InterviewQuestion.user_id == target_id)
        .order_by(InterviewQuestion.created_at.desc())
        .all()
    )
    return {"questions": [_serialize_question(q) for q in qs]}


@router.post("/attempts/text")
def submit_text_attempt(
    payload: TextAnswerSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(InterviewQuestion).filter(InterviewQuestion.id == payload.question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Interview question not found.")
    assert_student_access(current_user, q.user_id)

    nexus = NexusAIClient()
    try:
        attempt = evaluate_interview_answer(
            db,
            user_id=q.user_id,
            question=q,
            transcript=payload.transcript,
            answer_mode="text",
            nexus=nexus,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except NexusProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Nexus AI error: {exc}") from exc

    recompute_claim_verifications(db, user_id=q.user_id)
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="interview_attempt_submitted",
        resource_type="interview_attempt",
        resource_id=attempt.id,
        details={"mode": "text", "composite_coaching_score": attempt.composite_coaching_score},
    )
    db.commit()
    db.refresh(attempt)
    return {"attempt": _serialize_attempt(attempt)}


@router.post("/attempts/audio")
async def submit_audio_attempt(
    question_id: int = Form(...),
    fallback_transcript: str = Form(""),
    audio_file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload browser-recorded audio, transcribe via Nexus whisper-1, and evaluate."""
    if not current_user.consent_given:
        raise HTTPException(status_code=403, detail="Active consent required for audio upload.")

    q = db.query(InterviewQuestion).filter(InterviewQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Interview question not found.")
    assert_student_access(current_user, q.user_id)

    saved = await validate_and_save_upload(
        audio_file,
        owner_id=q.user_id,
        allowed_exts=ALLOWED_UPLOAD_CATEGORIES["audio"],
    )
    audio_path = Path(saved["abs_path"])
    nexus = NexusAIClient()

    if nexus.settings.AI_PROVIDER_MODE == "mock":
        transcript_text = fallback_transcript.strip() or (
            "In my project I designed the API layer, implemented validation, and wrote pytest unit tests."
        )
        stt_meta = {"model": "mock-stt", "duration": None}
    else:
        try:
            stt_env = nexus.transcribe_audio(audio_path)
            transcript_text = (stt_env.data.get("text") or "").strip()
            stt_meta = {"model": stt_env.model, "duration": stt_env.data.get("duration")}
        except NexusProviderError as exc:
            raise HTTPException(status_code=502, detail=f"Nexus audio transcription failed: {exc}") from exc

    if len(transcript_text) < 5:
        raise HTTPException(
            status_code=422,
            detail="Audio transcription returned empty or silent speech. Please record a clear spoken answer or type your response.",
        )

    try:
        attempt = evaluate_interview_answer(
            db,
            user_id=q.user_id,
            question=q,
            transcript=transcript_text,
            answer_mode="audio",
            audio_rel_path=saved["stored_rel_path"],
            nexus=nexus,
        )
    except NexusProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Nexus evaluation failed: {exc}") from exc

    recompute_claim_verifications(db, user_id=q.user_id)
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="interview_audio_attempt_submitted",
        resource_type="interview_attempt",
        resource_id=attempt.id,
        details={"stt_model": stt_meta["model"], "composite_coaching_score": attempt.composite_coaching_score},
    )
    db.commit()
    db.refresh(attempt)
    return {"attempt": _serialize_attempt(attempt), "transcription": stt_meta}


@router.get("/attempts")
def list_attempts(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)

    attempts = (
        db.query(InterviewAttempt)
        .filter(InterviewAttempt.user_id == target_id)
        .order_by(InterviewAttempt.created_at.desc())
        .all()
    )
    return {"attempts": [_serialize_attempt(a) for a in attempts], "policy_notice": FAIRNESS_POLICY_NOTICE}


@router.get("/attempts/{attempt_id}/audio")
def get_attempt_audio(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = db.query(InterviewAttempt).filter(InterviewAttempt.id == attempt_id).first()
    if not attempt or not attempt.audio_rel_path:
        raise HTTPException(status_code=404, detail="Audio recording not found.")
    assert_student_access(current_user, attempt.user_id)

    settings = get_settings()
    path = (settings.upload_path / attempt.audio_rel_path).resolve()
    if settings.upload_path.resolve() not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="Audio file missing on disk.")
    return FileResponse(path=str(path), filename=path.name)


@router.get("/compare/{question_id}")
def compare_attempts_for_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(InterviewQuestion).filter(InterviewQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")
    assert_student_access(current_user, q.user_id)

    attempts = (
        db.query(InterviewAttempt)
        .filter(InterviewAttempt.question_id == question_id, InterviewAttempt.user_id == q.user_id)
        .all()
    )
    return {
        "question": _serialize_question(q),
        "comparison": compare_question_attempts(attempts),
        "attempts": [_serialize_attempt(a) for a in sorted(attempts, key=lambda x: x.attempt_number)],
    }


@router.get("/performance")
def get_performance_centre(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Performance & Improvement Centre distinguishing observed deltas from AI estimates."""
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)

    attempts = (
        db.query(InterviewAttempt)
        .filter(InterviewAttempt.user_id == target_id)
        .order_by(InterviewAttempt.created_at.asc())
        .all()
    )
    jobs = db.query(JobTarget).filter(JobTarget.user_id == target_id).order_by(JobTarget.created_at.desc()).all()
    plans = (
        db.query(ImprovementPlan)
        .filter(ImprovementPlan.student_id == target_id)
        .order_by(ImprovementPlan.created_at.desc())
        .all()
    )

    if not attempts:
        return {
            "attempts_count": 0,
            "observed_metrics": {
                "average_composite_score": None,
                "score_delta_first_to_latest": None,
                "dimension_averages": {},
                "recurring_weak_dimensions": [],
                "timeline": [],
            },
            "model_estimates": {
                "disclaimer": "No attempts recorded yet; complete at least one practice question to compute observed rubric metrics.",
                "recommended_next_focus": [],
            },
            "improvement_plans": [_serialize_plan(p) for p in plans],
            "gap_recommended_questions": _build_gap_prompt_suggestions(jobs),
        }

    dims = {
        "structure": [a.score_structure for a in attempts],
        "specificity": [a.score_specificity for a in attempts],
        "relevance": [a.score_relevance for a in attempts],
        "individual_contribution": [a.score_individual_contribution for a in attempts],
        "technical_explanation": [
            a.score_technical_explanation for a in attempts if a.score_technical_explanation is not None
        ],
    }
    dim_avgs = {
        k: (round(sum(vals) / len(vals), 2) if vals else None)
        for k, vals in dims.items()
    }
    recurring_weak = [
        {"dimension": k, "average_out_of_5": v}
        for k, v in sorted(dim_avgs.items(), key=lambda x: x[1] if x[1] is not None else 99)
        if v is not None and v < 3.6
    ]

    first_score = attempts[0].composite_coaching_score
    latest_score = attempts[-1].composite_coaching_score
    delta = round(latest_score - first_score, 1) if len(attempts) >= 2 else None

    return {
        "attempts_count": len(attempts),
        "observed_metrics": {
            "classification": "Deterministic Observed Metrics (Computed from Rubric Scores)",
            "average_composite_score": round(sum(a.composite_coaching_score for a in attempts) / len(attempts), 1),
            "latest_composite_score": latest_score,
            "score_delta_first_to_latest": delta,
            "dimension_averages": dim_avgs,
            "recurring_weak_dimensions": recurring_weak,
            "timeline": [
                {
                    "attempt_id": a.id,
                    "label": f"Attempt {idx + 1}",
                    "composite_coaching_score": a.composite_coaching_score,
                    "structure": a.score_structure,
                    "specificity": a.score_specificity,
                    "relevance": a.score_relevance,
                    "individual_contribution": a.score_individual_contribution,
                    "technical_explanation": a.score_technical_explanation,
                    "created_at": a.created_at.isoformat(),
                }
                for idx, a in enumerate(attempts)
            ],
        },
        "model_estimates": {
            "classification": "AI Coaching Guidance (Subjective Model Estimates — Not Observed Guarantees)",
            "disclaimer": FAIRNESS_POLICY_NOTICE,
            "recommended_next_focus": (
                [f"Raise '{w['dimension'].replace('_', ' ')}' (currently {w['average_out_of_5']}/5.0) using concrete project examples." for w in recurring_weak]
                or ["Maintain strong rubric balance and re-attempt technical gap questions for consistency."]
            ),
        },
        "improvement_plans": [_serialize_plan(p) for p in plans],
        "gap_recommended_questions": _build_gap_prompt_suggestions(jobs),
    }


def _build_gap_prompt_suggestions(jobs: list[JobTarget]) -> list[dict]:
    if not jobs:
        return []
    latest = jobs[0]
    gaps = (latest.gap_analysis or {}).get("missing_or_weak_skills", [])[:5]
    return [
        {
            "skill": g["skill"],
            "status": g["status"],
            "suggested_prompt": f"What verifiable project or architectural decision best demonstrates your readiness in {g['skill']} for {latest.job_title}?",
        }
        for g in gaps
    ]


def _serialize_question(q: InterviewQuestion) -> dict:
    return {
        "id": q.id,
        "job_target_id": q.job_target_id,
        "category": q.category,
        "question_text": q.question_text,
        "grounding_context": q.grounding_context,
        "requires_technical_dimension": q.requires_technical_dimension,
        "generated_by": q.generated_by,
        "attempts_count": len(q.attempts),
        "created_at": q.created_at.isoformat(),
    }


def _serialize_attempt(a: InterviewAttempt) -> dict:
    return {
        "id": a.id,
        "question_id": a.question_id,
        "question_text": a.question.question_text if a.question else "",
        "question_category": a.question.category if a.question else "",
        "attempt_number": a.attempt_number,
        "answer_mode": a.answer_mode,
        "has_audio": bool(a.audio_rel_path),
        "transcript": a.transcript,
        "scores": {
            "structure": a.score_structure,
            "specificity": a.score_specificity,
            "relevance": a.score_relevance,
            "individual_contribution": a.score_individual_contribution,
            "technical_explanation": a.score_technical_explanation,
        },
        "composite_coaching_score": a.composite_coaching_score,
        "rubric_breakdown": a.rubric_breakdown,
        "transcript_evidence": a.transcript_evidence,
        "actionable_feedback": a.actionable_feedback,
        "uncertainty_notes": a.uncertainty_notes,
        "ai_provider_used": a.ai_provider_used,
        "ai_model_used": a.ai_model_used,
        "mentor_reviews": [
            {
                "id": mr.id,
                "approval_status": mr.approval_status,
                "challenge_ai_feedback": mr.challenge_ai_feedback,
                "override_scores": mr.override_scores,
                "mentor_comment": mr.mentor_comment,
                "has_spoken_feedback": bool(mr.spoken_feedback_rel_path),
                "tts_model_used": mr.tts_model_used,
                "created_at": mr.created_at.isoformat(),
            }
            for mr in a.mentor_reviews
        ],
        "created_at": a.created_at.isoformat(),
    }


def _serialize_plan(p: ImprovementPlan) -> dict:
    return {
        "id": p.id,
        "student_id": p.student_id,
        "author_role": p.author_role,
        "title": p.title,
        "focus_gaps": p.focus_gaps,
        "action_items": p.action_items,
        "observed_vs_estimated_notes": p.observed_vs_estimated_notes,
        "created_at": p.created_at.isoformat(),
    }


@router.post("/attempts/{attempt_id}/follow-up")
def generate_adaptive_follow_up(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a multi-turn adaptive follow-up question grounded in the candidate's previous answer."""
    attempt = db.query(InterviewAttempt).filter(InterviewAttempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="Interview attempt not found.")
    if attempt.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not own this interview attempt.")

    parent_q = db.query(InterviewQuestion).filter(InterviewQuestion.id == attempt.question_id).first()
    try:
        client = NexusAIClient()
        env = client.call_json(
            system_prompt=(
                "You are a technical & behavioral interviewer. Given the original question and the candidate's answer, "
                "generate ONE probing follow-up question that tests depth, trade-offs, or individual contribution. "
                "Return ONLY valid JSON: {\"question_text\": \"...\", \"rationale\": \"...\"}."
            ),
            user_prompt=(
                f"Original question: {parent_q.question_text if parent_q else ''}\n"
                f"Candidate answer: {attempt.transcript[:1200]}"
            ),
            max_tokens=220,
        )
        q_text = (env.data.get("question_text") if isinstance(env.data, dict) else None) or (
            "Can you walk through a concrete trade-off or failure case in the approach you just described?"
        )
        rationale = (env.data.get("rationale") if isinstance(env.data, dict) else None) or "Adaptive follow-up probing depth."
    except NexusProviderError as exc:
        raise HTTPException(status_code=503, detail=f"Nexus AI follow-up unavailable: {exc}") from exc

    follow_q = InterviewQuestion(
        user_id=current_user.id,
        job_target_id=parent_q.job_target_id if parent_q else None,
        category=parent_q.category if parent_q else "technical_depth",
        question_text=q_text,
    )
    db.add(follow_q)
    db.commit()
    db.refresh(follow_q)
    return {
        "question": {
            "id": follow_q.id,
            "category": follow_q.category,
            "question_text": follow_q.question_text,
            "grounding_rationale": follow_q.grounding_rationale,
            "parent_attempt_id": attempt.id,
        }
    }


class InterviewSessionStartRequest(BaseModel):
    job_target_id: int | None = None
    interview_type: str = Field(default="mixed", pattern="^(technical|project_based|behavioral|hr|mixed)$")
    difficulty: str = Field(default="intermediate", pattern="^(beginner|intermediate|advanced)$")
    duration_minutes: int = Field(default=15, ge=5, le=60)


class InterviewSessionRespondRequest(BaseModel):
    transcript: str = Field(..., min_length=5, max_length=6000)


@router.post("/sessions/start")
def start_interview_session(
    payload: InterviewSessionStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import EvidenceItem, InterviewSession, ResumeClaim

    claims = db.query(ResumeClaim).filter(ResumeClaim.user_id == current_user.id).limit(8).all()
    evidence = db.query(EvidenceItem).filter(EvidenceItem.user_id == current_user.id).limit(6).all()
    job = None
    if payload.job_target_id:
        job = db.query(JobTarget).filter(JobTarget.id == payload.job_target_id, JobTarget.user_id == current_user.id).first()

    context_summary = {
        "target_role": job.job_title if job else (current_user.profile.target_role_title if current_user.profile else "Software Engineer"),
        "required_skills": job.required_skills[:8] if job else [],
        "resume_claims": [c.claim_text for c in claims],
        "evidence_titles": [e.title for e in evidence],
    }

    q_text = (
        "Hello! Welcome to your interview. I'm your AI interviewer today. "
        "Before we begin, could you please introduce yourself and walk me through your background?"
    )
    rationale = "Natural self-introduction opening grounded in candidate profile."

    q = InterviewQuestion(
        user_id=current_user.id,
        job_target_id=job.id if job else None,
        category=payload.interview_type,
        question_text=q_text,
    )
    db.add(q)
    db.flush()

    sess = InterviewSession(
        user_id=current_user.id,
        job_target_id=job.id if job else None,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        duration_minutes=payload.duration_minutes,
        status="in_progress",
        transcript_history=[{"role": "interviewer", "content": q_text, "question_id": q.id}],
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)

    return {
        "session_id": sess.id,
        "status": sess.status,
        "interview_type": sess.interview_type,
        "difficulty": sess.difficulty,
        "duration_minutes": sess.duration_minutes,
        "current_question": {"id": q.id, "question_text": q.question_text, "rationale": rationale},
        "transcript_history": sess.transcript_history,
    }


@router.post("/sessions/{session_id}/respond")
def respond_interview_session(
    session_id: int,
    payload: InterviewSessionRespondRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import InterviewSession

    sess = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    if sess.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not own this interview session.")
    if sess.status != "in_progress":
        raise HTTPException(status_code=400, detail="Interview session is already completed.")

    history = list(sess.transcript_history or [])
    last_q_entry = next((h for h in reversed(history) if h.get("role") == "interviewer"), {})
    history.append({"role": "candidate", "content": payload.transcript.strip()})

    max_questions = 4 if sess.duration_minutes <= 10 else (6 if sess.duration_minutes <= 20 else 8)
    interviewer_turns = sum(1 for h in history if h.get("role") == "interviewer")
    if interviewer_turns >= max_questions:
        sess.transcript_history = history
        db.commit()
        return {
            "session_id": sess.id,
            "status": "ready_to_end",
            "brief_feedback": "All planned interview stages completed. Click End Interview to generate your full report.",
            "current_question": None,
            "progress": {"current": interviewer_turns, "total": max_questions},
            "transcript_history": sess.transcript_history,
        }

    stages = [
        "Background & Experience",
        "Resume & Project Deep-Dive",
        "Job-Specific Technical Depth",
        "Behavioral & Scenario",
        "Closing & Reflection",
    ]
    next_stage = stages[min(interviewer_turns - 1, len(stages) - 1)]
    allow_follow_up = not bool(last_q_entry.get("is_follow_up"))

    try:
        client = NexusAIClient()
        env = client.call_json(
            system_prompt=(
                "You are an adaptive AI interviewer. Evaluate the candidate's latest answer briefly. "
                f"{'You may ask ONE probing follow-up if the answer is vague, or move to ' + next_stage if allow_follow_up else 'Move directly to ' + next_stage}. "
                "Return ONLY valid JSON: {\"brief_feedback\": \"...\", \"next_question\": \"...\", \"is_follow_up\": false}."
            ),
            user_prompt=(
                f"Interview type: {sess.interview_type}, Difficulty: {sess.difficulty}, Stage: {next_stage}\n"
                f"Last question: {last_q_entry.get('content', '')}\n"
                f"Candidate answer: {payload.transcript.strip()[:1500]}"
            ),
            max_tokens=280,
        )
        raw_q = env.data.get("next_question") if isinstance(env.data, dict) else None
        raw_fb = env.data.get("brief_feedback") if isinstance(env.data, dict) else None
        next_q_text = (
            raw_q if isinstance(raw_q, str) and raw_q.strip()
            else (raw_q.get("question_text") or raw_q.get("text") if isinstance(raw_q, dict) else None)
            or "Can you elaborate on the specific trade-offs or metrics from that work?"
        )
        brief_fb = (
            raw_fb if isinstance(raw_fb, str) and raw_fb.strip()
            else (raw_fb.get("summary") or raw_fb.get("text") if isinstance(raw_fb, dict) else None)
            or "Recorded."
        )
        is_fu = bool(env.data.get("is_follow_up")) if (isinstance(env.data, dict) and allow_follow_up) else False
    except NexusProviderError as exc:
        raise HTTPException(status_code=503, detail=f"Nexus AI interviewer unavailable: {exc}") from exc

    next_q = InterviewQuestion(
        user_id=current_user.id,
        job_target_id=sess.job_target_id,
        category=sess.interview_type,
        question_text=next_q_text,
    )
    db.add(next_q)
    db.flush()

    history.append({"role": "interviewer", "content": next_q_text, "question_id": next_q.id, "brief_feedback": brief_fb, "is_follow_up": is_fu})
    sess.transcript_history = history
    db.commit()

    return {
        "session_id": sess.id,
        "status": sess.status,
        "brief_feedback": brief_fb,
        "current_question": {"id": next_q.id, "question_text": next_q.question_text},
        "progress": {"current": interviewer_turns + 1, "total": max_questions},
        "transcript_history": sess.transcript_history,
    }


@router.post("/sessions/{session_id}/end")
def end_interview_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from datetime import datetime, timezone
    from app.models.entities import InterviewSession, ResumeClaim

    sess = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    if sess.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not own this interview session.")

    sess.status = "completed"
    sess.ended_at = datetime.now(timezone.utc)
    history = list(sess.transcript_history or [])
    candidate_turns = [h["content"] for h in history if h.get("role") == "candidate"]
    claims = [c.claim_text for c in db.query(ResumeClaim).filter(ResumeClaim.user_id == current_user.id).limit(8).all()]

    report: dict[str, Any] = {
        "turns_completed": len(candidate_turns),
        "interview_type": sess.interview_type,
        "difficulty": sess.difficulty,
        "overall_score": 0,
        "question_evaluations": [],
        "improvement_plan": [],
        "summary": "Session completed.",
    }

    if candidate_turns:
        try:
            env = NexusAIClient().call_json(
                system_prompt=(
                    "You are an expert interview evaluator. Analyze the full interview transcript and candidate's real resume claims. "
                    "Never fabricate projects or experience. Return ONLY valid JSON with keys: "
                    "overall_score (0-100 int), technical_knowledge (0-100), communication (0-100), clarity (0-100), "
                    "problem_solving (0-100), relevance_to_jd (0-100), answer_completeness (0-100), "
                    "question_evaluations (list of {question, candidate_answer, evaluation, what_could_be_improved, suggested_improved_answer, why_better}), "
                    "strongest_answers (list of strings), weakest_answers (list of strings), missing_concepts (list of strings), "
                    "improvement_plan (list of strings), summary (string)."
                ),
                user_prompt=f"Resume claims: {claims}\nTranscript: {history}",
                max_tokens=1400,
            )
            if isinstance(env.data, dict):
                report.update(env.data)
        except NexusProviderError:
            report["summary"] = "Session completed (AI detailed report unavailable; transcript preserved)."

    sess.evaluation_report = report
    db.commit()
    return {"session_id": sess.id, "status": sess.status, "evaluation_report": report}


@router.get("/sessions")
def list_interview_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import InterviewSession

    rows = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.started_at.desc())
        .limit(20)
        .all()
    )
    return {
        "sessions": [
            {
                "id": s.id,
                "interview_type": s.interview_type,
                "difficulty": s.difficulty,
                "status": s.status,
                "started_at": s.started_at.isoformat(),
                "evaluation_report": s.evaluation_report,
            }
            for s in rows
        ]
    }


class InterviewSpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


@router.post("/sessions/{session_id}/speak")
def speak_interview_question(
    session_id: int,
    payload: InterviewSpeakRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Synthesize AI interviewer question speech using polly-standard."""
    from fastapi.responses import Response
    from app.models.entities import InterviewSession

    sess = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    if sess.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not own this interview session.")

    try:
        audio_bytes, _ext, _latency = NexusAIClient().synthesize_speech(payload.text)
        return Response(content=audio_bytes, media_type="audio/mpeg")
    except NexusProviderError as exc:
        raise HTTPException(status_code=503, detail=f"TTS unavailable: {exc}") from exc
