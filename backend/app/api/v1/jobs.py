"""Job Intelligence, Skill Gap Analysis, and O*NET / ESCO Reference Endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.security import assert_student_access, get_current_user
from app.models.entities import JobTarget, User
from app.schemas.api import JobAnalyzeRequest
from app.services.job_intelligence import analyze_job_and_gaps
from app.services.nexus_ai import NexusAIClient, NexusProviderError
from app.services.reference_data import get_occupation_detail, search_occupations

router = APIRouter(prefix="/jobs", tags=["Job Intelligence & Reference Data"])


@router.post("/analyze")
def analyze_job(
    payload: JobAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    nexus = NexusAIClient()
    try:
        job = analyze_job_and_gaps(
            db,
            user_id=current_user.id,
            job_title=payload.job_title,
            employer_name=payload.employer_name,
            source_url=payload.source_url,
            description_text=payload.description_text,
            nexus=nexus,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except NexusProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Nexus AI error: {exc}") from exc

    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="job_analyzed",
        resource_type="job_target",
        resource_id=job.id,
        details={"job_title": job.job_title, "source_url": job.source_url},
    )
    db.commit()
    db.refresh(job)
    return {"job": _serialize_job(job)}


@router.get("")
def list_jobs(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)

    jobs = (
        db.query(JobTarget)
        .filter(JobTarget.user_id == target_id)
        .order_by(JobTarget.created_at.desc())
        .all()
    )
    return {"jobs": [_serialize_job(j) for j in jobs]}


@router.delete("/{job_id}")
def delete_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(JobTarget).filter(JobTarget.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job target not found.")
    assert_student_access(current_user, job.user_id)
    db.delete(job)
    db.commit()
    return {"ok": True}


@router.get("/reference/search")
def search_reference_taxonomies(
    q: str = "",
    source: str | None = None,
    limit: int = 20,
    _user: User = Depends(get_current_user),
):
    """Search official O*NET 31.0 and ESCO reference occupations (strictly labeled as reference data)."""
    return {
        "classification": "official_occupational_reference",
        "disclaimer": "Official O*NET 31.0 and ESCO occupational standards — not live employer job advertisements.",
        "results": search_occupations(q, source=source, limit=min(50, max(1, limit))),
    }


@router.get("/reference/detail")
def get_reference_detail(
    code: str,
    _user: User = Depends(get_current_user),
):
    detail = get_occupation_detail(code)
    if not detail:
        raise HTTPException(status_code=404, detail="Reference occupation code/URI not found.")
    return {"classification": "official_occupational_reference", "occupation": detail}


def _serialize_job(j: JobTarget) -> dict:
    return {
        "id": j.id,
        "job_title": j.job_title,
        "employer_name": j.employer_name,
        "source_url": j.source_url,
        "retrieved_at": j.retrieved_at.isoformat(),
        "raw_description": j.raw_description,
        "responsibilities": j.responsibilities,
        "required_skills": j.required_skills,
        "preferred_skills": j.preferred_skills,
        "matched_onet_soc": j.matched_onet_soc,
        "matched_onet_title": j.matched_onet_title,
        "matched_esco_uri": j.matched_esco_uri,
        "matched_esco_title": j.matched_esco_title,
        "gap_analysis": j.gap_analysis,
        "ai_provider_used": j.ai_provider_used,
        "ai_model_used": j.ai_model_used,
        "created_at": j.created_at.isoformat(),
    }


@router.post("/{job_id}/create-study-plan")
def create_study_plan_from_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Convert missing or weak skills from a job target into a structured ImprovementPlan."""
    from app.models.entities import ImprovementPlan

    job = db.query(JobTarget).filter(JobTarget.id == job_id, JobTarget.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job target not found.")

    gaps = list((job.gap_analysis or {}).get("missing_or_weak") or job.required_skills or [])
    if not gaps:
        raise HTTPException(status_code=400, detail="No missing or weak skills found for this job target.")

    actions = [
        {"task": f"Practice & gather evidence for: {skill}", "status": "pending"}
        for skill in gaps[:8]
    ]
    plan = ImprovementPlan(
        student_id=current_user.id,
        author_id=current_user.id,
        author_role="student",
        title=f"Skill-Gap Study Plan: {job.job_title}",
        focus_gaps=gaps[:8],
        action_items=actions,
        observed_vs_estimated_notes={"source": "job_target", "job_target_id": job.id},
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return {"plan": {"id": plan.id, "title": plan.title, "focus_gaps": plan.focus_gaps, "action_items": plan.action_items}}
