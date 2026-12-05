"""System health, Nexus capabilities, Dataset Provenance, Bias Audit, Dashboard & Report Export."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.security import assert_student_access, get_current_user
from app.models.entities import (
    AuditLog,
    EvidenceItem,
    ImprovementPlan,
    InterviewAttempt,
    JobTarget,
    MentorReview,
    ResumeClaim,
    StudentProfile,
    User,
)
from app.schemas.api import BiasAuditRequest
from app.services.bias_audit import run_counterfactual_bias_test
from app.services.nexus_ai import NexusAIClient, NexusProviderError
from app.services.reference_data import load_reference_catalog
from app.services.report_exporter import generate_readiness_pdf

router = APIRouter(prefix="/system", tags=["System, Transparency & Reports"])


@router.get("/health")
def health():
    return {"status": "ok", "app": "CareerBridge"}


@router.get("/nexus/status")
def nexus_status(_user: User = Depends(get_current_user)):
    return NexusAIClient().status_summary()


@router.post("/nexus/probe")
def nexus_probe(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = NexusAIClient().probe_capabilities()
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="nexus_capability_probe",
        resource_type="nexus_gateway",
        details={"ok": res.get("ok"), "models_count": res.get("available_models_count")},
    )
    db.commit()
    return res


@router.get("/provenance")
def get_dataset_provenance():
    """Publicly inspectable real-dataset provenance manifest (O*NET 31.0 & ESCO)."""
    cat = load_reference_catalog()
    return cat["manifest"]


@router.post("/bias-audit")
def run_bias_audit(
    payload: BiasAuditRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    nexus = NexusAIClient()
    try:
        result = run_counterfactual_bias_test(
            question_text=payload.question_text,
            transcript=payload.transcript,
            requires_technical_dimension=payload.requires_technical_dimension,
            variant_a_name=payload.variant_a_name,
            variant_a_pronoun=payload.variant_a_pronoun,
            variant_b_name=payload.variant_b_name,
            variant_b_pronoun=payload.variant_b_pronoun,
            nexus=nexus,
        )
    except NexusProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Nexus AI error: {exc}") from exc

    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="counterfactual_bias_audit",
        resource_type="fairness_eval",
        details={"passed": result["passed"], "delta_pct": result["composite_score_delta_pct"]},
    )
    db.commit()
    return result


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 40,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if current_user.role not in ("mentor", "admin"):
        q = q.filter(AuditLog.actor_id == current_user.id)
    logs = q.order_by(AuditLog.created_at.desc()).limit(min(100, max(1, limit))).all()
    return {
        "logs": [
            {
                "id": l.id,
                "actor_id": l.actor_id,
                "actor_role": l.actor_role,
                "action": l.action,
                "resource_type": l.resource_type,
                "resource_id": l.resource_id,
                "details": l.details,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ]
    }


def _build_dashboard_payload(db: Session, student: User) -> dict:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == student.id).first()
    evidence = db.query(EvidenceItem).filter(EvidenceItem.user_id == student.id).all()
    claims = db.query(ResumeClaim).filter(ResumeClaim.user_id == student.id).all()
    jobs = db.query(JobTarget).filter(JobTarget.user_id == student.id).order_by(JobTarget.created_at.desc()).all()
    attempts = db.query(InterviewAttempt).filter(InterviewAttempt.user_id == student.id).order_by(InterviewAttempt.created_at.desc()).all()
    plans = db.query(ImprovementPlan).filter(ImprovementPlan.student_id == student.id).order_by(ImprovementPlan.created_at.desc()).all()
    reviews = db.query(MentorReview).filter(MentorReview.student_id == student.id).order_by(MentorReview.created_at.desc()).all()

    claim_counts = {
        "total": len(claims),
        "supported": sum(1 for c in claims if c.verification_status == "supported"),
        "weakly_supported": sum(1 for c in claims if c.verification_status == "weakly_supported"),
        "unsupported": sum(1 for c in claims if c.verification_status == "unsupported"),
    }
    supporting_count = sum(1 for e in evidence if e.kind != "resume")
    resume_count = sum(1 for e in evidence if e.kind == "resume")

    # 8-Step First-Time Student Readiness Journey
    onboarding_steps = [
        {"step": 1, "title": "Create account & consent", "done": bool(student.consent_given), "route": "/settings"},
        {"step": 2, "title": "Set career goals & target role", "done": bool(profile and profile.target_role_title), "route": "/dashboard"},
        {"step": 3, "title": "Upload resume (PDF/DOCX)", "done": resume_count > 0, "route": "/evidence"},
        {"step": 4, "title": "Add project evidence (GitHub, doc, or screenshot)", "done": supporting_count > 0, "route": "/evidence"},
        {"step": 5, "title": "Analyze real job description", "done": len(jobs) > 0, "route": "/jobs"},
        {"step": 6, "title": "Verify resume claims", "done": claim_counts["supported"] + claim_counts["weakly_supported"] > 0, "route": "/evidence"},
        {"step": 7, "title": "Complete interview practice attempt", "done": len(attempts) > 0, "route": "/interview"},
        {"step": 8, "title": "Review improvement plan", "done": len(plans) > 0 or len(reviews) > 0, "route": "/performance"},
    ]

    latest_job = jobs[0] if jobs else None
    next_steps: list[str] = []
    if not (profile and profile.target_role_title):
        next_steps.append("Select a target occupational role (O*NET / ESCO) in your profile.")
    if resume_count == 0:
        next_steps.append("Upload your real resume (PDF or DOCX) to extract verifiable claims.")
    if supporting_count == 0:
        next_steps.append("Attach a public GitHub repository, project document, or screenshot to verify your claims.")
    if not jobs:
        next_steps.append("Analyze a real job posting or employer URL to map your evidence-backed skill gaps.")
    if not attempts:
        next_steps.append("Complete your first text or voice interview practice attempt.")
    if claim_counts["unsupported"] > 0 and supporting_count > 0:
        next_steps.append(f"Attach artifacts for {claim_counts['unsupported']} currently unverified resume claim(s).")

    return {
        "student": {
            "id": student.id,
            "full_name": student.full_name,
            "email": student.email,
            "is_test_fixture": student.is_test_fixture,
            "headline": profile.headline if profile else "",
            "career_goals": profile.career_goals if profile else "",
            "target_role_title": profile.target_role_title if profile else "",
            "target_onet_soc": profile.target_onet_soc if profile else None,
            "target_esco_uri": profile.target_esco_uri if profile else None,
        },
        "onboarding_steps": onboarding_steps,
        "claim_counts": claim_counts,
        "evidence_completion_pct": round(
            ((claim_counts["supported"] + 0.5 * claim_counts["weakly_supported"]) / max(1, claim_counts["total"])) * 100,
            1,
        )
        if claim_counts["total"] > 0
        else 0.0,
        "evidence_counts": {
            "total": len(evidence),
            "resumes": resume_count,
            "github_repos": sum(1 for e in evidence if e.kind == "github_repo"),
            "project_docs": sum(1 for e in evidence if e.kind == "project_doc"),
            "screenshots": sum(1 for e in evidence if e.kind == "screenshot"),
        },
        "active_job": {
            "id": latest_job.id,
            "job_title": latest_job.job_title,
            "employer_name": latest_job.employer_name,
            "coverage_pct": (latest_job.gap_analysis or {}).get("required_evidence_coverage_pct", 0.0),
            "missing_or_weak": [g["skill"] for g in (latest_job.gap_analysis or {}).get("missing_or_weak_skills", [])[:8]],
            "matched_onet_soc": latest_job.matched_onet_soc,
        }
        if latest_job
        else None,
        "interview_summary": {
            "attempts_count": len(attempts),
            "latest_score": attempts[0].composite_coaching_score if attempts else None,
            "recent_attempts": [
                {
                    "id": a.id,
                    "question_text": a.question.question_text if a.question else "",
                    "attempt_number": a.attempt_number,
                    "composite_coaching_score": a.composite_coaching_score,
                    "created_at": a.created_at.isoformat(),
                }
                for a in attempts[:5]
            ],
        },
        "mentor_reviews_count": len(reviews),
        "next_steps": next_steps,
        "claims": [
            {
                "id": c.id,
                "claim_text": c.claim_text,
                "verification_status": c.verification_status,
                "source_reference": c.source_reference,
                "verification_rationale": c.verification_rationale,
            }
            for c in claims
        ],
        "jobs": [
            {
                "id": j.id,
                "job_title": j.job_title,
                "employer_name": j.employer_name,
                "coverage_pct": (j.gap_analysis or {}).get("required_evidence_coverage_pct", 0.0),
                "matched_onet_soc": j.matched_onet_soc,
                "missing_or_weak": [g["skill"] for g in (j.gap_analysis or {}).get("missing_or_weak_skills", [])],
            }
            for j in jobs
        ],
        "attempts": [
            {
                "id": a.id,
                "attempt_number": a.attempt_number,
                "question_text": a.question.question_text if a.question else "",
                "composite_coaching_score": a.composite_coaching_score,
                "structure": a.score_structure,
                "specificity": a.score_specificity,
                "relevance": a.score_relevance,
                "individual_contribution": a.score_individual_contribution,
                "technical_explanation": a.score_technical_explanation,
            }
            for a in attempts
        ],
        "mentor_reviews": [
            {
                "approval_status": r.approval_status,
                "mentor_comment": r.mentor_comment,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews
        ],
    }


@router.get("/dashboard")
def get_dashboard(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)
    user = db.query(User).filter(User.id == target_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return _build_dashboard_payload(db, user)


@router.get("/report/json")
def export_report_json(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)
    user = db.query(User).filter(User.id == target_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return _build_dashboard_payload(db, user)


@router.get("/report/pdf")
def export_report_pdf(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)
    user = db.query(User).filter(User.id == target_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    payload = _build_dashboard_payload(db, user)
    pdf_path = generate_readiness_pdf(payload, user_id=user.id)
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="readiness_report_exported_pdf",
        resource_type="report",
        resource_id=user.id,
    )
    db.commit()
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"CareerBridge_Readiness_Report_{user.id}.pdf",
    )
