"""Resume & Evidence Intelligence endpoints (upload, GitHub inspection, claims, Evidence Graph)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.security import (
    ALLOWED_UPLOAD_CATEGORIES,
    assert_student_access,
    get_current_user,
    validate_and_save_upload,
)
from app.models.entities import (
    BackgroundJob,
    ClaimEvidenceLink,
    EvidenceItem,
    ResumeClaim,
    User,
)
from app.schemas.api import ClaimCorrectionRequest, GitHubInspectRequest
from app.services.document_parser import extract_document_with_references
from app.services.evidence_engine import (
    build_evidence_graph,
    extract_claims_from_resume,
    recompute_claim_verifications,
)
from app.services.github_inspector import inspect_public_github_repo
from app.services.nexus_ai import NexusAIClient, NexusProviderError

router = APIRouter(prefix="/evidence", tags=["Resume & Evidence Intelligence"])


def _process_uploaded_evidence_sync(db: Session, *, item: EvidenceItem, user: User) -> dict:
    settings = get_settings()
    nexus = NexusAIClient(settings)
    abs_path = (settings.upload_path / (item.stored_rel_path or "")).resolve()

    if item.kind in ("resume", "project_doc"):
        parsed = extract_document_with_references(abs_path)
        item.extracted_text = parsed["text"]
        item.structured_metadata = {
            "segments_count": len(parsed["segments"]),
            "page_count": parsed["page_count"],
            "segments_preview": parsed["segments"][:30],
        }
        item.limitations = parsed["limitations"]
        item.processing_status = "ready"
        db.flush()

        if item.kind == "resume" and item.extracted_text:
            res = extract_claims_from_resume(db, user=user, resume_evidence=item, nexus=nexus)
            return res
        else:
            counts = recompute_claim_verifications(db, user_id=user.id)
            return {"verification_counts": counts}

    if item.kind == "screenshot":
        if nexus.settings.AI_PROVIDER_MODE == "mock":
            obs = {
                "summary": f"Screenshot uploaded ({item.original_filename}); mock mode cannot inspect pixels.",
                "visible_technologies": [],
                "visible_artifacts": [item.original_filename],
                "evidence_observations": ["Stored image artifact awaiting live vision inspection."],
                "limitations": "AI_PROVIDER_MODE=mock active.",
            }
            item.ai_provider_used = "mock_local"
            item.ai_model_used = "mock-deterministic-v1"
        else:
            env = nexus.analyze_image(
                abs_path,
                f"Inspect this candidate project screenshot/diagram titled '{item.title}'. "
                "Identify visible technologies, UI/architecture components, and concrete evidence.",
            )
            obs = env.data
            item.ai_provider_used = env.provider_used
            item.ai_model_used = env.model

        item.structured_metadata = obs
        item.extracted_text = "\n".join([
            obs.get("summary") or "",
            "Visible technologies: " + ", ".join(obs.get("visible_technologies") or []),
            "Observations: " + "; ".join(obs.get("evidence_observations") or []),
        ]).strip()
        item.limitations = obs.get("limitations") or "Screenshot shows visual state only; underlying source code should also be linked."
        item.processing_status = "ready"
        db.flush()
        counts = recompute_claim_verifications(db, user_id=user.id)
        return {"vision_summary": obs.get("summary"), "verification_counts": counts}

    item.processing_status = "ready"
    return {}


def _run_background_evidence_job(job_id: str, item_id: int, user_id: int) -> None:
    db = SessionLocal()
    try:
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        item = db.query(EvidenceItem).filter(EvidenceItem.id == item_id).first()
        user = db.query(User).filter(User.id == user_id).first()
        if not job or not item or not user:
            return
        job.status = "running"
        db.commit()
        summary = _process_uploaded_evidence_sync(db, item=item, user=user)
        job.status = "completed"
        job.result_summary = summary
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        item = db.query(EvidenceItem).filter(EvidenceItem.id == item_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            job.completed_at = datetime.now(timezone.utc)
        if item:
            item.processing_status = "failed"
            item.limitations = f"Processing failed: {exc}"
        db.commit()
    finally:
        db.close()


@router.post("/upload")
async def upload_evidence(
    background_tasks: BackgroundTasks,
    kind: str = Form(...),
    title: str = Form(""),
    async_mode: bool = Form(False),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.consent_given:
        raise HTTPException(status_code=403, detail="Active user consent is required to upload files.")

    cat_map = {
        "resume": ALLOWED_UPLOAD_CATEGORIES["resume"],
        "project_doc": ALLOWED_UPLOAD_CATEGORIES["document"],
        "screenshot": ALLOWED_UPLOAD_CATEGORIES["image"],
    }
    if kind not in cat_map:
        raise HTTPException(status_code=400, detail="Invalid kind. Must be resume, project_doc, or screenshot.")

    try:
        saved = await validate_and_save_upload(file, owner_id=current_user.id, allowed_exts=cat_map[kind])

        item = EvidenceItem(
            user_id=current_user.id,
            kind=kind,
            title=(title.strip() or saved["original_filename"])[:255],
            stored_rel_path=saved["stored_rel_path"],
            original_filename=saved["original_filename"],
            mime_type=saved["mime_type"],
            file_size_bytes=saved["size_bytes"],
            sha256=saved["sha256"],
            processing_status="pending" if async_mode else "processing",
        )
        db.add(item)
        db.flush()
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Upload initialization failed: {type(exc).__name__}: {exc}") from exc

    from app.services.supabase_storage import SupabaseStorageError, is_supabase_storage_configured, upload_bytes
    if is_supabase_storage_configured():
        settings = get_settings()
        abs_file = (settings.upload_path / saved["stored_rel_path"]).resolve()
        if abs_file.exists():
            try:
                upload_bytes(saved["stored_rel_path"], abs_file.read_bytes(), saved["mime_type"])
            except SupabaseStorageError as exc:
                db.rollback()
                raise HTTPException(status_code=502, detail=f"Storage upload failed: {exc}") from exc

    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="evidence_uploaded",
        resource_type="evidence_item",
        resource_id=item.id,
        details={"kind": kind, "filename": saved["original_filename"], "sha256": saved["sha256"]},
    )

    if async_mode or saved["size_bytes"] > 2_000_000:
        job_id = uuid.uuid4().hex
        job = BackgroundJob(id=job_id, user_id=current_user.id, job_type="evidence_analysis", status="queued")
        db.add(job)
        db.commit()
        background_tasks.add_task(_run_background_evidence_job, job_id, item.id, current_user.id)
        return {"item_id": item.id, "status": "queued", "background_job_id": job_id}

    try:
        summary = _process_uploaded_evidence_sync(db, item=item, user=current_user)
        db.commit()
    except NexusProviderError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=f"Nexus AI error: {exc}") from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=f"Document processing failed: {exc}") from exc

    db.refresh(item)
    return {
        "item": {
            "id": item.id,
            "kind": item.kind,
            "title": item.title,
            "original_filename": item.original_filename,
            "processing_status": item.processing_status,
            "limitations": item.limitations,
            "ai_provider_used": item.ai_provider_used,
            "ai_model_used": item.ai_model_used,
        },
        "summary": summary,
    }


@router.post("/github")
def inspect_github_repository(
    payload: GitHubInspectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.consent_given:
        raise HTTPException(status_code=403, detail="Active consent required.")

    try:
        result = inspect_public_github_repo(payload.repo_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not result.get("accessible"):
        raise HTTPException(
            status_code=422,
            detail=f"{result.get('error')} {result.get('limitations')}",
        )

    item = EvidenceItem(
        user_id=current_user.id,
        kind="github_repo",
        title=(payload.title or f"{result['owner']}/{result['repo']}")[:255],
        source_url=result["canonical_url"],
        extracted_text=result["extracted_text"],
        structured_metadata={
            "owner": result["owner"],
            "repo": result["repo"],
            "description": result["description"],
            "default_branch": result["default_branch"],
            "stars": result["stars"],
            "forks": result["forks"],
            "languages": result["languages"],
            "file_paths": result["file_paths"][:80],
            "commits": result["commits"],
            "license": result["license"],
        },
        limitations=result["limitations"],
        processing_status="ready",
    )
    db.add(item)
    db.flush()

    from app.services.supabase_storage import SupabaseStorageError, is_supabase_storage_configured, upload_bytes
    if is_supabase_storage_configured():
        settings = get_settings()
        abs_file = (settings.upload_path / saved["stored_rel_path"]).resolve()
        if abs_file.exists():
            try:
                upload_bytes(saved["stored_rel_path"], abs_file.read_bytes(), saved["mime_type"])
            except SupabaseStorageError as exc:
                db.rollback()
                raise HTTPException(status_code=502, detail=f"Storage upload failed: {exc}") from exc

    counts = recompute_claim_verifications(db, user_id=current_user.id)
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="github_repo_inspected",
        resource_type="evidence_item",
        resource_id=item.id,
        details={"repo_url": result["canonical_url"], "files_indexed": len(result["file_paths"])},
    )
    db.commit()
    db.refresh(item)
    return {
        "item": {
            "id": item.id,
            "kind": item.kind,
            "title": item.title,
            "source_url": item.source_url,
            "structured_metadata": item.structured_metadata,
            "limitations": item.limitations,
        },
        "verification_counts": counts,
    }


@router.get("/items")
def list_evidence_items(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)

    items = (
        db.query(EvidenceItem)
        .filter(EvidenceItem.user_id == target_id)
        .order_by(EvidenceItem.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": it.id,
                "kind": it.kind,
                "title": it.title,
                "source_url": it.source_url,
                "original_filename": it.original_filename,
                "mime_type": it.mime_type,
                "file_size_bytes": it.file_size_bytes,
                "sha256": it.sha256,
                "extracted_text_preview": it.extracted_text[:600],
                "structured_metadata": it.structured_metadata,
                "limitations": it.limitations,
                "processing_status": it.processing_status,
                "ai_provider_used": it.ai_provider_used,
                "ai_model_used": it.ai_model_used,
                "created_at": it.created_at.isoformat(),
            }
            for it in items
        ]
    }


@router.get("/files/{item_id}")
def download_evidence_file(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Access-controlled file retrieval; blocks unauthorized users with HTTP 403."""
    item = db.query(EvidenceItem).filter(EvidenceItem.id == item_id).first()
    if not item or not item.stored_rel_path:
        raise HTTPException(status_code=404, detail="Evidence file not found.")
    assert_student_access(current_user, item.user_id)

    settings = get_settings()
    file_path = (settings.upload_path / item.stored_rel_path).resolve()
    if settings.upload_path.resolve() not in file_path.parents or not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored file missing from disk.")

    return FileResponse(
        path=str(file_path),
        media_type=item.mime_type or "application/octet-stream",
        filename=item.original_filename or file_path.name,
    )


@router.delete("/items/{item_id}")
def delete_evidence_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(EvidenceItem).filter(EvidenceItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    assert_student_access(current_user, item.user_id)

    settings = get_settings()
    if item.stored_rel_path:
        p = (settings.upload_path / item.stored_rel_path).resolve()
        if settings.upload_path.resolve() in p.parents:
            p.unlink(missing_ok=True)

    owner_id = item.user_id
    db.delete(item)
    db.flush()
    recompute_claim_verifications(db, user_id=owner_id)
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="evidence_deleted",
        resource_type="evidence_item",
        resource_id=item_id,
    )
    db.commit()
    return {"ok": True}


@router.get("/claims")
def list_claims(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)

    claims = (
        db.query(ResumeClaim)
        .filter(ResumeClaim.user_id == target_id)
        .order_by(ResumeClaim.id.asc())
        .all()
    )
    return {
        "claims": [
            {
                "id": c.id,
                "claim_type": c.claim_type,
                "claim_text": c.claim_text,
                "normalized_skill": c.normalized_skill,
                "source_section": c.source_section,
                "source_reference": c.source_reference,
                "source_snippet": c.source_snippet,
                "verification_status": c.verification_status,
                "verification_rationale": c.verification_rationale,
                "evidence_limitations": c.evidence_limitations,
                "student_corrected": c.student_corrected,
                "student_note": c.student_note,
                "confidence": c.confidence,
                "links": [
                    {
                        "id": lnk.id,
                        "evidence_item_id": lnk.evidence_item_id,
                        "evidence_title": lnk.evidence_item.title if lnk.evidence_item else "",
                        "evidence_kind": lnk.evidence_item.kind if lnk.evidence_item else "",
                        "support_strength": lnk.support_strength,
                        "matched_snippet": lnk.matched_snippet,
                        "source_location": lnk.source_location,
                        "rationale": lnk.rationale,
                        "created_by": lnk.created_by,
                    }
                    for lnk in c.evidence_links
                ],
            }
            for c in claims
        ]
    }


@router.patch("/claims/{claim_id}")
def correct_or_link_claim(
    claim_id: int,
    payload: ClaimCorrectionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = db.query(ResumeClaim).filter(ResumeClaim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")
    assert_student_access(current_user, claim.user_id)

    if payload.claim_text is not None:
        claim.claim_text = payload.claim_text.strip()
        claim.student_corrected = True
    if payload.normalized_skill is not None:
        claim.normalized_skill = payload.normalized_skill.strip() or None
        claim.student_corrected = True
    if payload.source_section is not None:
        claim.source_section = payload.source_section.strip()
    if payload.student_note is not None:
        claim.student_note = payload.student_note.strip()
        claim.student_corrected = True

    if payload.attach_evidence_id is not None:
        ev = db.query(EvidenceItem).filter(EvidenceItem.id == payload.attach_evidence_id).first()
        if not ev or ev.user_id != claim.user_id:
            raise HTTPException(status_code=404, detail="Target evidence artifact not found for this candidate.")
        db.add(
            ClaimEvidenceLink(
                claim_id=claim.id,
                evidence_item_id=ev.id,
                support_strength="direct",
                matched_snippet=(payload.attach_snippet or ev.extracted_text[:240] or ev.title),
                source_location="Candidate-linked evidence",
                rationale=payload.attach_rationale or f"Linked by {current_user.role} to support claim.",
                created_by=current_user.role,
            )
        )

    db.flush()
    counts = recompute_claim_verifications(db, user_id=claim.user_id)
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="claim_corrected_or_linked",
        resource_type="resume_claim",
        resource_id=claim.id,
    )
    db.commit()
    return {"ok": True, "verification_status": claim.verification_status, "verification_counts": counts}


@router.post("/reverify")
def reverify_claims(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    counts = recompute_claim_verifications(db, user_id=current_user.id)
    db.commit()
    return {"ok": True, "verification_counts": counts}


@router.get("/graph")
def get_evidence_graph(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_id = student_id if student_id is not None else current_user.id
    assert_student_access(current_user, target_id)
    return build_evidence_graph(db, user_id=target_id)


@router.get("/jobs/{job_id}")
def get_background_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Background job not found.")
    assert_student_access(current_user, job.user_id)
    return {
        "id": job.id,
        "job_type": job.job_type,
        "status": job.status,
        "result_summary": job.result_summary,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat(),
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }
