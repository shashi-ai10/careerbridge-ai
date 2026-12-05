"""SQLAlchemy ORM models for CareerBridge."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="student")  # student | mentor | admin
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_test_fixture: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    consent_given_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    profile: Mapped["StudentProfile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    evidence_items: Mapped[list["EvidenceItem"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    claims: Mapped[list["ResumeClaim"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    job_targets: Mapped[list["JobTarget"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    interview_questions: Mapped[list["InterviewQuestion"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    interview_attempts: Mapped[list["InterviewAttempt"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    improvement_plans: Mapped[list["ImprovementPlan"]] = relationship(
        back_populates="student", foreign_keys="ImprovementPlan.student_id", cascade="all, delete-orphan"
    )


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    headline: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    career_goals: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_role_title: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    target_onet_soc: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_esco_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    education_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    preferred_locations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="profile")


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # resume | project_doc | screenshot | github_repo | interview_statement
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    stored_rel_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)

    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    structured_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    processing_status: Mapped[str] = mapped_column(String(32), default="ready", nullable=False)  # pending | processing | ready | failed
    ai_provider_used: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ai_model_used: Mapped[str | None] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="evidence_items")
    claim_links: Mapped[list["ClaimEvidenceLink"]] = relationship(
        back_populates="evidence_item", cascade="all, delete-orphan"
    )


class ResumeClaim(Base):
    __tablename__ = "resume_claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_evidence_id: Mapped[int | None] = mapped_column(
        ForeignKey("evidence_items.id", ondelete="SET NULL"), nullable=True
    )
    claim_type: Mapped[str] = mapped_column(String(32), nullable=False)  # skill | project | experience | credential
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_skill: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_section: Mapped[str] = mapped_column(String(128), default="Resume", nullable=False)
    source_reference: Mapped[str] = mapped_column(String(255), default="", nullable=False)  # e.g., "Page 1, Line 12"
    source_snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)

    verification_status: Mapped[str] = mapped_column(
        String(32), default="unsupported", nullable=False
    )  # supported | weakly_supported | unsupported
    verification_rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence_limitations: Mapped[str] = mapped_column(
        Text,
        default="Lack of submitted evidence does not indicate the candidate lacks this skill.",
        nullable=False,
    )
    student_corrected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    student_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="claims")
    evidence_links: Mapped[list["ClaimEvidenceLink"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )


class ClaimEvidenceLink(Base):
    __tablename__ = "claim_evidence_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("resume_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_item_id: Mapped[int] = mapped_column(
        ForeignKey("evidence_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    support_strength: Mapped[str] = mapped_column(String(32), default="direct", nullable=False)  # direct | partial | conflicting
    matched_snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_location: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[str] = mapped_column(String(32), default="deterministic_nexus", nullable=False)  # deterministic_nexus | student | mentor
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    claim: Mapped["ResumeClaim"] = relationship(back_populates="evidence_links")
    evidence_item: Mapped["EvidenceItem"] = relationship(back_populates="claim_links")


class JobTarget(Base):
    __tablename__ = "job_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_title: Mapped[str] = mapped_column(String(255), nullable=False)
    employer_name: Mapped[str] = mapped_column(String(255), default="Employer Not Specified", nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    raw_description: Mapped[str] = mapped_column(Text, nullable=False)

    responsibilities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    matched_onet_soc: Mapped[str | None] = mapped_column(String(32), nullable=True)
    matched_onet_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    matched_esco_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    matched_esco_title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    gap_analysis: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ai_provider_used: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ai_model_used: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="job_targets")


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_target_id: Mapped[int | None] = mapped_column(ForeignKey("job_targets.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # technical_depth | project_walkthrough | behavioral | gap_coaching | mentor_assigned
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    grounding_context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    requires_technical_dimension: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    generated_by: Mapped[str] = mapped_column(String(64), default="nexus_ai", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="interview_questions")
    attempts: Mapped[list["InterviewAttempt"]] = relationship(back_populates="question")


class InterviewAttempt(Base):
    __tablename__ = "interview_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("interview_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_attempt_id: Mapped[int | None] = mapped_column(ForeignKey("interview_attempts.id", ondelete="SET NULL"), nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    answer_mode: Mapped[str] = mapped_column(String(16), default="text", nullable=False)  # text | audio
    audio_rel_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    transcript: Mapped[str] = mapped_column(Text, default="", nullable=False)
    transcription_status: Mapped[str] = mapped_column(String(32), default="complete", nullable=False)  # pending | complete | failed

    # Transparent 5-dimension rubric (1.0 - 5.0 each; technical_explanation null if not applicable)
    score_structure: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    score_specificity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    score_relevance: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    score_individual_contribution: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    score_technical_explanation: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Deterministic aggregate coaching score (0 - 100); explicitly not a hiring score
    composite_coaching_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rubric_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    transcript_evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    actionable_feedback: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    uncertainty_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    ai_provider_used: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ai_model_used: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="interview_attempts")
    question: Mapped["InterviewQuestion"] = relationship(back_populates="attempts")
    mentor_reviews: Mapped[list["MentorReview"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )


class MentorReview(Base):
    __tablename__ = "mentor_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    mentor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    attempt_id: Mapped[int | None] = mapped_column(ForeignKey("interview_attempts.id", ondelete="CASCADE"), nullable=True)
    claim_id: Mapped[int | None] = mapped_column(ForeignKey("resume_claims.id", ondelete="CASCADE"), nullable=True)

    approval_status: Mapped[str] = mapped_column(
        String(32), default="coaching_in_progress", nullable=False
    )  # needs_revision | coaching_in_progress | readiness_verified | ai_feedback_challenged
    challenge_ai_feedback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    override_scores: Mapped[dict[str, float | None] | None] = mapped_column(JSON, nullable=True)
    mentor_comment: Mapped[str] = mapped_column(Text, nullable=False)
    spoken_feedback_rel_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    tts_model_used: Mapped[str | None] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    attempt: Mapped["InterviewAttempt | None"] = relationship(back_populates="mentor_reviews")


class ImprovementPlan(Base):
    __tablename__ = "improvement_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    author_role: Mapped[str] = mapped_column(String(32), default="student", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    focus_gaps: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    action_items: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    observed_vs_estimated_notes: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    student: Mapped["User"] = relationship(back_populates="improvement_plans", foreign_keys=[student_id])


class BackgroundJob(Base):
    __tablename__ = "background_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)  # evidence_analysis | audio_transcription | github_inspection
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)  # queued | running | completed | failed
    result_summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MentorAssignment(Base):
    __tablename__ = "mentor_assignments"
    __table_args__ = (UniqueConstraint("mentor_id", "student_id", name="uq_mentor_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    mentor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class LearningSubject(Base):
    __tablename__ = "learning_subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # programming | cs | aptitude | aiml | sql
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class LearningTopic(Base):
    __tablename__ = "learning_topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("learning_subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="foundational", nullable=False)
    learning_objectives: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    lesson_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class QuestionBankItem(Base):
    __tablename__ = "question_bank"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("learning_topics.id", ondelete="CASCADE"), nullable=False, index=True)
    question_type: Mapped[str] = mapped_column(String(32), default="mcq", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="foundational", nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    correct_answer: Mapped[str] = mapped_column(String(255), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="curated", nullable=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PracticeAttempt(Base):
    __tablename__ = "practice_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("learning_topics.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("question_bank.id", ondelete="CASCADE"), nullable=False, index=True)
    selected_answer: Mapped[str] = mapped_column(String(255), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    time_spent_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TopicMastery(Base):
    __tablename__ = "topic_mastery"
    __table_args__ = (UniqueConstraint("user_id", "topic_id", name="uq_user_topic_mastery"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("learning_topics.id", ondelete="CASCADE"), nullable=False, index=True)
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unique_questions_attempted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unique_questions_correct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    first_attempt_accuracy_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    latest_attempt_accuracy_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    mastery_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    meets_threshold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_practiced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AssessmentSession(Base):
    __tablename__ = "assessment_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    mode: Mapped[str] = mapped_column(String(32), default="topic", nullable=False)  # topic | placement
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("learning_topics.id", ondelete="SET NULL"), nullable=True)
    question_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False)  # in_progress | submitted | expired
    answers: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    score_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    weak_topic_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)


class Institution(Base):
    __tablename__ = "institutions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    domain: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class InstitutionMembership(Base):
    __tablename__ = "institution_memberships"
    __table_args__ = (UniqueConstraint("institution_id", "user_id", name="uq_institution_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    member_role: Mapped[str] = mapped_column(String(32), default="student", nullable=False)  # student | mentor | institution_admin
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active | suspended | graduated
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_target_id: Mapped[int | None] = mapped_column(ForeignKey("job_targets.id", ondelete="SET NULL"), nullable=True)
    interview_type: Mapped[str] = mapped_column(String(32), default="mixed", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="intermediate", nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False)  # in_progress | completed
    transcript_history: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    evaluation_report: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
