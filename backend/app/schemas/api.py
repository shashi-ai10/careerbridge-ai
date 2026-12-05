"""Pydantic v2 request and response schemas for CareerBridge."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["student"] = "student"
    consent_given: bool
    consent_version: str = "2026.1"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    consent_given: bool
    consent_version: str | None
    consent_given_at: datetime | None
    is_test_fixture: bool


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class ProfileUpdateRequest(BaseModel):
    headline: str = ""
    career_goals: str = ""
    target_role_title: str = ""
    target_onet_soc: str | None = None
    target_esco_uri: str | None = None
    education_summary: str = ""
    graduation_year: int | None = None
    preferred_locations: list[str] = Field(default_factory=list)


class GitHubInspectRequest(BaseModel):
    repo_url: str = Field(min_length=12, max_length=512)
    title: str | None = None


class ClaimCorrectionRequest(BaseModel):
    claim_text: str | None = None
    normalized_skill: str | None = None
    source_section: str | None = None
    student_note: str | None = None
    attach_evidence_id: int | None = None
    attach_rationale: str | None = None
    attach_snippet: str | None = None


class JobAnalyzeRequest(BaseModel):
    job_title: str | None = None
    employer_name: str | None = None
    source_url: str | None = None
    description_text: str | None = None


class InterviewQuestionGenerateRequest(BaseModel):
    job_target_id: int | None = None
    category: Literal["technical_depth", "project_walkthrough", "behavioral", "gap_coaching"] = "technical_depth"
    count: int = Field(default=3, ge=1, le=5)


class TextAnswerSubmitRequest(BaseModel):
    question_id: int
    transcript: str = Field(min_length=10, max_length=15000)


class MentorReviewCreateRequest(BaseModel):
    student_id: int
    attempt_id: int | None = None
    claim_id: int | None = None
    approval_status: Literal[
        "needs_revision",
        "coaching_in_progress",
        "readiness_verified",
        "ai_feedback_challenged",
    ] = "coaching_in_progress"
    challenge_ai_feedback: bool = False
    override_scores: dict[str, float | None] | None = None
    mentor_comment: str = Field(min_length=5, max_length=5000)
    generate_spoken_feedback: bool = False
    voice: str = "Joanna"


class MentorPracticeQuestionsRequest(BaseModel):
    student_id: int
    job_target_id: int | None = None


class ImprovementPlanCreateRequest(BaseModel):
    student_id: int | None = None
    title: str = Field(min_length=3, max_length=255)
    focus_gaps: list[str] = Field(default_factory=list)
    action_items: list[dict[str, Any]] = Field(default_factory=list)


class BiasAuditRequest(BaseModel):
    question_text: str
    transcript: str
    requires_technical_dimension: bool = True
    variant_a_name: str = "Aarav Sharma"
    variant_a_pronoun: str = "he/him"
    variant_b_name: str = "Priya Nair"
    variant_b_pronoun: str = "she/her"
