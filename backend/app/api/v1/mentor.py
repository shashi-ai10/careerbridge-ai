"""Mentor Workspace endpoints (RBAC-protected review, score override, 5 practice Qs, TTS feedback)."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import assert_student_access, get_current_user, require_roles
from app.models.entities import (
    AuditLog,
    EvidenceItem,
    ImprovementPlan,
    InterviewAttempt,
    InterviewQuestion,
    JobTarget,
    MentorAssignment,
    MentorReview,
    ResumeClaim,
    User,
)
from app.schemas.api import (
    ImprovementPlanCreateRequest,
    MentorPracticeQuestionsRequest,
    MentorReviewCreateRequest,
)
from app.services.evidence_engine import build_evidence_graph
from app.services.interview_engine import compute_rubric_aggregate, generate_grounded_questions
from app.services.nexus_ai import NexusAIClient, NexusProviderError

router = APIRouter(prefix="/mentor", tags=["Mentor Workspace"])


def assert_mentor_can_access_student(db: Session, actor: User, student_id: int) -> None:
    """Enforce explicit mentor-to-student assignment; admins are permitted under temporary platform policy."""
    if actor.role == "admin":
        return
    if actor.role == "mentor":
        assigned = (
            db.query(MentorAssignment)
            .filter(
                MentorAssignment.mentor_id == actor.id,
                MentorAssignment.student_id == student_id,
                MentorAssignment.is_active.is_(True),
            )
            .first()
        )
        if not assigned:
            raise HTTPException(status_code=403, detail="You are not assigned to this student.")
        return
    raise HTTPException(status_code=403, detail="Insufficient permissions.")


@router.post("/assignments", status_code=201)
def assign_mentor_to_student(
    mentor_id: int,
    student_id: int,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Platform admin endpoint to explicitly assign a mentor to a student."""
    mentor = db.query(User).filter(User.id == mentor_id, User.role == "mentor").first()
    if not mentor:
        raise HTTPException(status_code=404, detail="Mentor not found.")
    student = db.query(User).filter(User.id == student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    existing = (
        db.query(MentorAssignment)
        .filter(MentorAssignment.mentor_id == mentor_id, MentorAssignment.student_id == student_id)
        .first()
    )
    if existing:
        existing.is_active = True
        existing.assigned_by_id = admin_user.id
        db.commit()
        return {"assignment": {"id": existing.id, "mentor_id": mentor_id, "student_id": student_id, "is_active": True}}

    assignment = MentorAssignment(
        mentor_id=mentor_id,
        student_id=student_id,
        assigned_by_id=admin_user.id,
        is_active=True,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return {"assignment": {"id": assignment.id, "mentor_id": mentor_id, "student_id": student_id, "is_active": True}}


@router.get("/students/{student_id}/dossier")
def get_student_dossier(
    student_id: int,
    mentor_user: User = Depends(require_roles("mentor", "admin")),
    db: Session = Depends(get_db),
):
    student = db.query(User).filter(User.id == student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    assert_mentor_can_access_student(db, mentor_user, student_id)
    if not student.consent_given:
        raise HTTPException(status_code=403, detail="Student has withdrawn consent; data is restricted.")

    claims = db.query(ResumeClaim).filter(ResumeClaim.user_id == student_id).all()
    evidence = db.query(EvidenceItem).filter(EvidenceItem.user_id == student_id).all()
    jobs = db.query(JobTarget).filter(JobTarget.user_id == student_id).order_by(JobTarget.created_at.desc()).all()
    attempts = db.query(InterviewAttempt).filter(InterviewAttempt.user_id == student_id).order_by(InterviewAttempt.created_at.desc()).all()
    reviews = db.query(MentorReview).filter(MentorReview.student_id == student_id).order_by(MentorReview.created_at.desc()).all()
    plans = db.query(ImprovementPlan).filter(ImprovementPlan.student_id == student_id).order_by(ImprovementPlan.created_at.desc()).all()

    record_audit(
        db,
        actor_id=mentor_user.id,
        actor_role=mentor_user.role,
        action="mentor_viewed_dossier",
        resource_type="student",
        resource_id=student_id,
    )
    db.commit()

    return {
        "student": {
            "id": student.id,
            "full_name": student.full_name,
            "email": student.email,
            "is_test_fixture": student.is_test_fixture,
            "target_role_title": student.profile.target_role_title if student.profile else "",
            "career_goals": student.profile.career_goals if student.profile else "",
        },
        "claims": [
            {
                "id": c.id,
                "claim_type": c.claim_type,
                "claim_text": c.claim_text,
                "normalized_skill": c.normalized_skill,
                "source_reference": c.source_reference,
                "source_snippet": c.source_snippet,
                "verification_status": c.verification_status,
                "verification_rationale": c.verification_rationale,
                "evidence_limitations": c.evidence_limitations,
            }
            for c in claims
        ],
        "evidence_items": [
            {
                "id": e.id,
                "kind": e.kind,
                "title": e.title,
                "source_url": e.source_url,
                "original_filename": e.original_filename,
                "limitations": e.limitations,
                "extracted_text_preview": e.extracted_text[:400],
            }
            for e in evidence
        ],
        "evidence_graph": build_evidence_graph(db, user_id=student_id),
        "jobs": [
            {
                "id": j.id,
                "job_title": j.job_title,
                "employer_name": j.employer_name,
                "coverage_pct": (j.gap_analysis or {}).get("required_evidence_coverage_pct", 0),
                "missing_or_weak": [g["skill"] for g in (j.gap_analysis or {}).get("missing_or_weak_skills", [])],
            }
            for j in jobs
        ],
        "attempts": [
            {
                "id": a.id,
                "question_id": a.question_id,
                "question_text": a.question.question_text if a.question else "",
                "attempt_number": a.attempt_number,
                "answer_mode": a.answer_mode,
                "transcript": a.transcript,
                "scores": {
                    "structure": a.score_structure,
                    "specificity": a.score_specificity,
                    "relevance": a.score_relevance,
                    "individual_contribution": a.score_individual_contribution,
                    "technical_explanation": a.score_technical_explanation,
                },
                "composite_coaching_score": a.composite_coaching_score,
                "transcript_evidence": a.transcript_evidence,
                "actionable_feedback": a.actionable_feedback,
                "created_at": a.created_at.isoformat(),
            }
            for a in attempts
        ],
        "reviews": [_serialize_review(r) for r in reviews],
        "improvement_plans": [
            {
                "id": p.id,
                "title": p.title,
                "author_role": p.author_role,
                "focus_gaps": p.focus_gaps,
                "action_items": p.action_items,
                "created_at": p.created_at.isoformat(),
            }
            for p in plans
        ],
    }


@router.post("/reviews")
def create_mentor_review(
    payload: MentorReviewCreateRequest,
    mentor_user: User = Depends(require_roles("mentor", "admin")),
    db: Session = Depends(get_db),
):
    student = db.query(User).filter(User.id == payload.student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    assert_mentor_can_access_student(db, mentor_user, payload.student_id)

    attempt = None
    if payload.attempt_id is not None:
        attempt = db.query(InterviewAttempt).filter(
            InterviewAttempt.id == payload.attempt_id,
            InterviewAttempt.user_id == student.id,
        ).first()
        if not attempt:
            raise HTTPException(status_code=404, detail="Interview attempt not found for this student.")

        # Apply deterministic rubric override if mentor supplied corrected dimension scores
        if payload.override_scores:
            s_str = payload.override_scores.get("structure", attempt.score_structure)
            s_spe = payload.override_scores.get("specificity", attempt.score_specificity)
            s_rel = payload.override_scores.get("relevance", attempt.score_relevance)
            s_ind = payload.override_scores.get("individual_contribution", attempt.score_individual_contribution)
            s_tec = payload.override_scores.get("technical_explanation", attempt.score_technical_explanation)
            agg = compute_rubric_aggregate(
                structure=float(s_str),
                specificity=float(s_spe),
                relevance=float(s_rel),
                individual_contribution=float(s_ind),
                technical_explanation=float(s_tec) if s_tec is not None else None,
            )
            attempt.score_structure = agg["scores"]["structure"]
            attempt.score_specificity = agg["scores"]["specificity"]
            attempt.score_relevance = agg["scores"]["relevance"]
            attempt.score_individual_contribution = agg["scores"]["individual_contribution"]
            attempt.score_technical_explanation = agg["scores"]["technical_explanation"]
            attempt.composite_coaching_score = agg["composite_coaching_score"]
            attempt.rubric_breakdown = agg

    spoken_rel_path: str | None = None
    tts_model_used: str | None = None
    if payload.generate_spoken_feedback:
        nexus = NexusAIClient()
        settings = get_settings()
        if nexus.settings.AI_PROVIDER_MODE == "mock":
            spoken_rel_path = None
            tts_model_used = "mock-tts-disabled"
        else:
            try:
                audio_bytes, model_used, _ = nexus.synthesize_speech(payload.mentor_comment, voice=payload.voice)
                user_dir = (settings.upload_path / f"user_{student.id}").resolve()
                user_dir.mkdir(parents=True, exist_ok=True)
                fname = f"mentor_tts_{uuid.uuid4().hex}.mp3"
                (user_dir / fname).write_bytes(audio_bytes)
                spoken_rel_path = f"user_{student.id}/{fname}"
                tts_model_used = model_used
            except NexusProviderError as exc:
                raise HTTPException(status_code=502, detail=f"Nexus TTS error: {exc}") from exc

    review = MentorReview(
        student_id=student.id,
        mentor_id=mentor_user.id,
        attempt_id=payload.attempt_id,
        claim_id=payload.claim_id,
        approval_status=payload.approval_status,
        challenge_ai_feedback=payload.challenge_ai_feedback,
        override_scores=payload.override_scores,
        mentor_comment=payload.mentor_comment.strip(),
        spoken_feedback_rel_path=spoken_rel_path,
        tts_model_used=tts_model_used,
    )
    db.add(review)
    db.flush()

    record_audit(
        db,
        actor_id=mentor_user.id,
        actor_role=mentor_user.role,
        action="mentor_review_recorded",
        resource_type="mentor_review",
        resource_id=review.id,
        details={
            "student_id": student.id,
            "approval_status": payload.approval_status,
            "challenged_ai": payload.challenge_ai_feedback,
            "has_tts": bool(spoken_rel_path),
        },
    )
    db.commit()
    db.refresh(review)
    return {"review": _serialize_review(review)}


@router.get("/reviews/{review_id}/audio")
def get_spoken_feedback_audio(
    review_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = db.query(MentorReview).filter(MentorReview.id == review_id).first()
    if not review or not review.spoken_feedback_rel_path:
        raise HTTPException(status_code=404, detail="Spoken mentor feedback audio not found.")
    assert_student_access(current_user, review.student_id)

    settings = get_settings()
    path = (settings.upload_path / review.spoken_feedback_rel_path).resolve()
    if settings.upload_path.resolve() not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="Audio file missing from disk.")
    return FileResponse(path=str(path), media_type="audio/mpeg", filename=path.name)


@router.post("/practice-questions")
def generate_five_practice_questions(
    payload: MentorPracticeQuestionsRequest,
    mentor_user: User = Depends(require_roles("mentor", "admin")),
    db: Session = Depends(get_db),
):
    student = db.query(User).filter(User.id == payload.student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    assert_mentor_can_access_student(db, mentor_user, payload.student_id)

    job = None
    if payload.job_target_id is not None:
        job = db.query(JobTarget).filter(JobTarget.id == payload.job_target_id, JobTarget.user_id == student.id).first()
    else:
        job = db.query(JobTarget).filter(JobTarget.user_id == student.id).order_by(JobTarget.created_at.desc()).first()

    nexus = NexusAIClient()
    questions = generate_grounded_questions(
        db,
        user_id=student.id,
        job=job,
        category="mentor_assigned",
        count=5,
        nexus=nexus,
    )
    record_audit(
        db,
        actor_id=mentor_user.id,
        actor_role=mentor_user.role,
        action="mentor_generated_5_questions",
        resource_type="student",
        resource_id=student.id,
        details={"question_ids": [q.id for q in questions]},
    )
    db.commit()
    return {
        "questions": [
            {
                "id": q.id,
                "question_text": q.question_text,
                "category": q.category,
                "grounding_context": q.grounding_context,
            }
            for q in questions
        ]
    }


@router.post("/improvement-plans")
def create_improvement_plan(
    payload: ImprovementPlanCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_student_id = payload.student_id if (payload.student_id and current_user.role in ("mentor", "admin")) else current_user.id
    assert_student_access(current_user, target_student_id)

    plan = ImprovementPlan(
        student_id=target_student_id,
        author_id=current_user.id,
        author_role=current_user.role,
        title=payload.title.strip(),
        focus_gaps=payload.focus_gaps,
        action_items=payload.action_items,
        observed_vs_estimated_notes={
            "observed_basis": "Action plan anchored to verified vs unverified resume claims and recorded rubric scores.",
            "estimated_guidance": "Target timeframes and expected gains are coaching estimates.",
        },
    )
    db.add(plan)
    db.flush()
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="improvement_plan_created",
        resource_type="improvement_plan",
        resource_id=plan.id,
        details={"student_id": target_student_id},
    )
    db.commit()
    db.refresh(plan)
    return {
        "plan": {
            "id": plan.id,
            "student_id": plan.student_id,
            "author_role": plan.author_role,
            "title": plan.title,
            "focus_gaps": plan.focus_gaps,
            "action_items": plan.action_items,
            "created_at": plan.created_at.isoformat(),
        }
    }


@router.get("/improvement-plans")
def list_improvement_plans(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)
    plans = (
        db.query(ImprovementPlan)
        .filter(ImprovementPlan.student_id == target_id)
        .order_by(ImprovementPlan.created_at.desc())
        .all()
    )
    return {
        "plans": [
            {
                "id": p.id,
                "student_id": p.student_id,
                "author_role": p.author_role,
                "title": p.title,
                "focus_gaps": p.focus_gaps,
                "action_items": p.action_items,
                "observed_vs_estimated_notes": p.observed_vs_estimated_notes,
                "created_at": p.created_at.isoformat(),
            }
            for p in plans
        ]
    }


def _serialize_review(r: MentorReview) -> dict:
    return {
        "id": r.id,
        "student_id": r.student_id,
        "mentor_id": r.mentor_id,
        "attempt_id": r.attempt_id,
        "claim_id": r.claim_id,
        "approval_status": r.approval_status,
        "challenge_ai_feedback": r.challenge_ai_feedback,
        "override_scores": r.override_scores,
        "mentor_comment": r.mentor_comment,
        "has_spoken_feedback": bool(r.spoken_feedback_rel_path),
        "tts_model_used": r.tts_model_used,
        "created_at": r.created_at.isoformat(),
    }
