"""Admin & Institution Management endpoints (P1.6)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.models.entities import Institution, InstitutionMembership, MentorAssignment, User

router = APIRouter(prefix="/admin", tags=["Admin & Institutions"])


class InstitutionCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    slug: str = Field(..., min_length=2, max_length=100, pattern="^[a-z0-9-]+$")
    domain: str | None = Field(default=None, max_length=160)


class MembershipCreateRequest(BaseModel):
    user_id: int
    member_role: str = Field(default="student", pattern="^(student|mentor|institution_admin)$")


@router.post("/institutions", status_code=201)
def create_institution(
    payload: InstitutionCreateRequest,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(Institution).filter(Institution.slug == payload.slug).first():
        raise HTTPException(status_code=409, detail="Institution slug already exists.")
    inst = Institution(name=payload.name.strip(), slug=payload.slug.strip(), domain=payload.domain)
    db.add(inst)
    db.commit()
    db.refresh(inst)
    return {"institution": {"id": inst.id, "name": inst.name, "slug": inst.slug, "domain": inst.domain}}


@router.get("/institutions")
def list_institutions(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(Institution).order_by(Institution.created_at.desc()).all()
    return {
        "institutions": [
            {"id": i.id, "name": i.name, "slug": i.slug, "domain": i.domain, "is_active": i.is_active}
            for i in rows
        ]
    }


@router.post("/institutions/{institution_id}/members", status_code=201)
def add_institution_member(
    institution_id: int,
    payload: MembershipCreateRequest,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    user = db.query(User).filter(User.id == payload.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    existing = (
        db.query(InstitutionMembership)
        .filter(InstitutionMembership.institution_id == institution_id, InstitutionMembership.user_id == payload.user_id)
        .first()
    )
    if existing:
        existing.member_role = payload.member_role
        existing.status = "active"
        db.commit()
        return {"membership": {"id": existing.id, "institution_id": institution_id, "user_id": payload.user_id, "member_role": existing.member_role}}

    mem = InstitutionMembership(
        institution_id=institution_id,
        user_id=payload.user_id,
        member_role=payload.member_role,
        status="active",
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return {"membership": {"id": mem.id, "institution_id": institution_id, "user_id": payload.user_id, "member_role": mem.member_role}}


@router.get("/overview")
def admin_overview(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return {
        "institutions_count": db.query(Institution).count(),
        "students_count": db.query(User).filter(User.role == "student").count(),
        "mentors_count": db.query(User).filter(User.role == "mentor").count(),
        "active_assignments_count": db.query(MentorAssignment).filter(MentorAssignment.is_active.is_(True)).count(),
    }
