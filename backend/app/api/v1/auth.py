"""Authentication, profile, consent, RBAC, and data-deletion endpoints."""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.models.entities import MentorAssignment, StudentProfile, User
from app.schemas.api import (
    AuthResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserSummary,
)

router = APIRouter(prefix="/auth", tags=["Authentication & Privacy"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if not payload.consent_given:
        raise HTTPException(
            status_code=400,
            detail="Explicit user consent is required before uploading or processing career data.",
        )

    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    now = datetime.now(timezone.utc)
    user = User(
        email=payload.email.lower().strip(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        consent_given=True,
        consent_version=payload.consent_version,
        consent_given_at=now,
    )
    db.add(user)
    db.flush()

    if user.role == "student":
        db.add(StudentProfile(user_id=user.id))
        db.flush()

    record_audit(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="user_registered",
        resource_type="user",
        resource_id=user.id,
        details={"consent_version": payload.consent_version},
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email, user.role)
    return AuthResponse(access_token=token, user=UserSummary.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")

    record_audit(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="user_logged_in",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()

    token = create_access_token(user.id, user.email, user.role)
    return AuthResponse(access_token=token, user=UserSummary.model_validate(user))


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    return {
        "user": UserSummary.model_validate(current_user).model_dump(),
        "profile": {
            "headline": profile.headline if profile else "",
            "career_goals": profile.career_goals if profile else "",
            "target_role_title": profile.target_role_title if profile else "",
            "target_onet_soc": profile.target_onet_soc if profile else None,
            "target_esco_uri": profile.target_esco_uri if profile else None,
            "education_summary": profile.education_summary if profile else "",
            "graduation_year": profile.graduation_year if profile else None,
            "preferred_locations": profile.preferred_locations if profile else [],
        },
    }


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        profile = StudentProfile(user_id=current_user.id)
        db.add(profile)

    profile.headline = payload.headline.strip()
    profile.career_goals = payload.career_goals.strip()
    profile.target_role_title = payload.target_role_title.strip()
    profile.target_onet_soc = payload.target_onet_soc
    profile.target_esco_uri = payload.target_esco_uri
    profile.education_summary = payload.education_summary.strip()
    profile.graduation_year = payload.graduation_year
    profile.preferred_locations = payload.preferred_locations

    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="profile_updated",
        resource_type="student_profile",
        resource_id=current_user.id,
        details={"target_role_title": profile.target_role_title},
    )
    db.commit()
    return {"ok": True, "target_role_title": profile.target_role_title}


@router.post("/consent/withdraw")
def withdraw_consent(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    current_user.consent_given = False
    current_user.consent_withdrawn_at = datetime.now(timezone.utc)
    record_audit(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="consent_withdrawn",
        resource_type="user",
        resource_id=current_user.id,
    )
    db.commit()
    return {"ok": True, "consent_given": False}


@router.delete("/account")
def delete_my_account_and_data(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Permanent self-service data deletion: removes DB records and stored candidate files."""
    settings = get_settings()
    uid = current_user.id
    role = current_user.role

    user_upload_dir = (settings.upload_path / f"user_{uid}").resolve()
    if user_upload_dir.exists() and settings.upload_path.resolve() in user_upload_dir.parents:
        shutil.rmtree(user_upload_dir, ignore_errors=True)

    pdf_export = settings.export_path / f"careerbridge_readiness_user_{uid}.pdf"
    pdf_export.unlink(missing_ok=True)

    db.delete(current_user)
    record_audit(
        db,
        actor_id=None,
        actor_role=role,
        action="user_account_and_data_deleted",
        resource_type="user",
        resource_id=uid,
    )
    db.commit()
    return {"ok": True, "deleted_user_id": uid}


@router.get("/students")
def list_consented_students(
    mentor_user: User = Depends(require_roles("mentor", "admin")),
    db: Session = Depends(get_db),
):
    """Mentors can view only explicitly assigned consented students; admins view all consented students."""
    query = db.query(User).filter(
        User.role == "student",
        User.is_active.is_(True),
        User.consent_given.is_(True),
    )
    if mentor_user.role == "mentor":
        assigned_ids = (
            db.query(MentorAssignment.student_id)
            .filter(MentorAssignment.mentor_id == mentor_user.id, MentorAssignment.is_active.is_(True))
        )
        query = query.filter(User.id.in_(assigned_ids))
    students = query.order_by(User.created_at.desc()).all()
    out = []
    for s in students:
        prof = s.profile
        out.append({
            "id": s.id,
            "full_name": s.full_name,
            "email": s.email,
            "is_test_fixture": s.is_test_fixture,
            "target_role_title": prof.target_role_title if prof else "",
            "claims_count": len(s.claims),
            "evidence_count": len(s.evidence_items),
            "attempts_count": len(s.interview_attempts),
        })
    return {"students": out}
