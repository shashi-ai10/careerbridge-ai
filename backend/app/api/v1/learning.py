"""Learning & Practice endpoints (P1.1: subjects, lessons, deterministic MCQ grading, mastery)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    AssessmentSession,
    LearningSubject,
    LearningTopic,
    PracticeAttempt,
    QuestionBankItem,
    TopicMastery,
    User,
)
from app.services.learning_seed import seed_learning_content
from app.services.nexus_ai import NexusAIClient, NexusProviderError

router = APIRouter(prefix="/learning", tags=["Learning & Practice"])

MIN_EVIDENCE_THRESHOLD = 5


class PracticeSubmitRequest(BaseModel):
    question_id: int
    selected_answer: str = Field(..., min_length=1, max_length=255)
    time_spent_sec: int = Field(default=0, ge=0, le=3600)


def _recompute_topic_mastery(db: Session, user_id: int, topic_id: int) -> TopicMastery:
    """Deterministic mastery calculation using unique questions to prevent duplicate-submission inflation."""
    attempts = (
        db.query(PracticeAttempt)
        .filter(PracticeAttempt.user_id == user_id, PracticeAttempt.topic_id == topic_id)
        .order_by(PracticeAttempt.created_at.asc())
        .all()
    )
    first_by_question: dict[int, bool] = {}
    latest_by_question: dict[int, bool] = {}
    for a in attempts:
        if a.question_id not in first_by_question:
            first_by_question[a.question_id] = a.is_correct
        latest_by_question[a.question_id] = a.is_correct

    unique_attempted = len(latest_by_question)
    unique_correct = sum(1 for ok in latest_by_question.values() if ok)
    first_correct = sum(1 for ok in first_by_question.values() if ok)
    first_acc = round((first_correct / unique_attempted) * 100.0, 1) if unique_attempted > 0 else 0.0
    latest_acc = round((unique_correct / unique_attempted) * 100.0, 1) if unique_attempted > 0 else 0.0
    meets_threshold = unique_attempted >= MIN_EVIDENCE_THRESHOLD

    mastery = (
        db.query(TopicMastery)
        .filter(TopicMastery.user_id == user_id, TopicMastery.topic_id == topic_id)
        .first()
    )
    now = datetime.now(timezone.utc)
    if not mastery:
        mastery = TopicMastery(
            user_id=user_id,
            topic_id=topic_id,
            attempts_count=len(attempts),
            unique_questions_attempted=unique_attempted,
            unique_questions_correct=unique_correct,
            first_attempt_accuracy_pct=first_acc,
            latest_attempt_accuracy_pct=latest_acc,
            mastery_pct=latest_acc,
            meets_threshold=meets_threshold,
            last_practiced_at=now,
        )
        db.add(mastery)
    else:
        mastery.attempts_count = len(attempts)
        mastery.unique_questions_attempted = unique_attempted
        mastery.unique_questions_correct = unique_correct
        mastery.first_attempt_accuracy_pct = first_acc
        mastery.latest_attempt_accuracy_pct = latest_acc
        mastery.mastery_pct = latest_acc
        mastery.meets_threshold = meets_threshold
        mastery.last_practiced_at = now
    db.flush()
    return mastery


@router.get("/subjects")
def list_subjects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.query(LearningSubject).count() == 0:
        seed_learning_content(db)

    subjects = db.query(LearningSubject).order_by(LearningSubject.order_index.asc()).all()
    mastery_rows = db.query(TopicMastery).filter(TopicMastery.user_id == current_user.id).all()
    mastery_map = {m.topic_id: m for m in mastery_rows}

    out = []
    for subj in subjects:
        topics = (
            db.query(LearningTopic)
            .filter(LearningTopic.subject_id == subj.id)
            .order_by(LearningTopic.order_index.asc())
            .all()
        )
        topic_list = []
        for t in topics:
            m = mastery_map.get(t.id)
            approved_q_count = (
                db.query(QuestionBankItem)
                .filter(
                    QuestionBankItem.topic_id == t.id,
                    QuestionBankItem.is_approved.is_(True),
                    QuestionBankItem.is_active.is_(True),
                )
                .count()
            )
            topic_list.append({
                "id": t.id,
                "slug": t.slug,
                "title": t.title,
                "difficulty": t.difficulty,
                "approved_questions_count": approved_q_count,
                "mastery": {
                    "attempts_count": m.attempts_count if m else 0,
                    "unique_questions_attempted": m.unique_questions_attempted if m else 0,
                    "unique_questions_correct": m.unique_questions_correct if m else 0,
                    "mastery_pct": m.mastery_pct if m else 0.0,
                    "meets_threshold": m.meets_threshold if m else False,
                },
            })
        out.append({
            "id": subj.id,
            "slug": subj.slug,
            "title": subj.title,
            "category": subj.category,
            "description": subj.description,
            "topics": topic_list,
        })
    return {"subjects": out}


@router.get("/topics/{topic_id}")
def get_topic_detail(
    topic_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(LearningTopic).filter(LearningTopic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")

    questions = (
        db.query(QuestionBankItem)
        .filter(
            QuestionBankItem.topic_id == topic.id,
            QuestionBankItem.is_approved.is_(True),
            QuestionBankItem.is_active.is_(True),
        )
        .order_by(QuestionBankItem.id.asc())
        .all()
    )
    mastery = (
        db.query(TopicMastery)
        .filter(TopicMastery.user_id == current_user.id, TopicMastery.topic_id == topic.id)
        .first()
    )
    return {
        "topic": {
            "id": topic.id,
            "slug": topic.slug,
            "title": topic.title,
            "difficulty": topic.difficulty,
            "learning_objectives": topic.learning_objectives,
            "lesson_markdown": topic.lesson_markdown,
        },
        # Never expose correct_answer or explanation before submission
        "questions": [
            {
                "id": q.id,
                "question_type": q.question_type,
                "difficulty": q.difficulty,
                "prompt": q.prompt,
                "options": q.options,
            }
            for q in questions
        ],
        "mastery": {
            "attempts_count": mastery.attempts_count if mastery else 0,
            "unique_questions_attempted": mastery.unique_questions_attempted if mastery else 0,
            "unique_questions_correct": mastery.unique_questions_correct if mastery else 0,
            "mastery_pct": mastery.mastery_pct if mastery else 0.0,
            "meets_threshold": mastery.meets_threshold if mastery else False,
        },
    }


@router.post("/practice/submit")
def submit_practice_answer(
    payload: PracticeSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    question = (
        db.query(QuestionBankItem)
        .filter(
            QuestionBankItem.id == payload.question_id,
            QuestionBankItem.is_approved.is_(True),
            QuestionBankItem.is_active.is_(True),
        )
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Approved question not found.")

    is_correct = payload.selected_answer.strip() == question.correct_answer.strip()
    attempt = PracticeAttempt(
        user_id=current_user.id,
        topic_id=question.topic_id,
        question_id=question.id,
        selected_answer=payload.selected_answer.strip(),
        is_correct=is_correct,
        time_spent_sec=payload.time_spent_sec,
    )
    db.add(attempt)
    db.flush()

    mastery = _recompute_topic_mastery(db, current_user.id, question.topic_id)
    db.commit()

    return {
        "attempt_id": attempt.id,
        "question_id": question.id,
        "is_correct": is_correct,
        "correct_answer": question.correct_answer,
        "explanation": question.explanation,
        "mastery": {
            "attempts_count": mastery.attempts_count,
            "unique_questions_attempted": mastery.unique_questions_attempted,
            "unique_questions_correct": mastery.unique_questions_correct,
            "first_attempt_accuracy_pct": mastery.first_attempt_accuracy_pct,
            "latest_attempt_accuracy_pct": mastery.latest_attempt_accuracy_pct,
            "mastery_pct": mastery.mastery_pct,
            "meets_threshold": mastery.meets_threshold,
            "min_evidence_threshold": MIN_EVIDENCE_THRESHOLD,
        },
    }


@router.get("/topics/{topic_id}/history")
def get_topic_practice_history(
    topic_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempts = (
        db.query(PracticeAttempt)
        .filter(PracticeAttempt.user_id == current_user.id, PracticeAttempt.topic_id == topic_id)
        .order_by(PracticeAttempt.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "attempts": [
            {
                "id": a.id,
                "question_id": a.question_id,
                "selected_answer": a.selected_answer,
                "is_correct": a.is_correct,
                "time_spent_sec": a.time_spent_sec,
                "created_at": a.created_at.isoformat(),
            }
            for a in attempts
        ]
    }


class AssessmentStartRequest(BaseModel):
    mode: str = Field(default="topic", pattern="^(topic|placement)$")
    topic_id: int | None = None
    question_count: int = Field(default=5, ge=2, le=20)
    duration_minutes: int = Field(default=10, ge=1, le=60)


class AssessmentSubmitRequest(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


class AIExplainRequest(BaseModel):
    topic_id: int
    question_id: int | None = None
    user_question: str = Field(default="Explain the core concept and common pitfalls concisely.", max_length=500)


@router.post("/assessments/start")
def start_assessment(
    payload: AssessmentStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.query(LearningSubject).count() == 0:
        seed_learning_content(db)

    q_query = db.query(QuestionBankItem).filter(
        QuestionBankItem.is_approved.is_(True),
        QuestionBankItem.is_active.is_(True),
    )
    if payload.mode == "topic":
        if payload.topic_id is None:
            raise HTTPException(status_code=400, detail="topic_id is required for topic assessments.")
        q_query = q_query.filter(QuestionBankItem.topic_id == payload.topic_id)

    questions = q_query.order_by(QuestionBankItem.id.asc()).limit(payload.question_count).all()
    if not questions:
        raise HTTPException(status_code=404, detail="No approved questions available for this assessment.")

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=payload.duration_minutes)
    session = AssessmentSession(
        user_id=current_user.id,
        mode=payload.mode,
        topic_id=payload.topic_id if payload.mode == "topic" else None,
        question_ids=[q.id for q in questions],
        duration_minutes=payload.duration_minutes,
        started_at=now,
        expires_at=expires_at,
        status="in_progress",
        total_questions=len(questions),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return {
        "assessment_id": session.id,
        "mode": session.mode,
        "duration_minutes": session.duration_minutes,
        "started_at": session.started_at.isoformat(),
        "expires_at": session.expires_at.isoformat(),
        "questions": [
            {
                "id": q.id,
                "topic_id": q.topic_id,
                "difficulty": q.difficulty,
                "prompt": q.prompt,
                "options": q.options,
            }
            for q in questions
        ],
    }


@router.post("/assessments/{assessment_id}/submit")
def submit_assessment(
    assessment_id: int,
    payload: AssessmentSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.query(AssessmentSession).filter(AssessmentSession.id == assessment_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Assessment session not found.")
    if session.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not own this assessment session.")
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail=f"Assessment is already {session.status}.")

    now = datetime.now(timezone.utc)
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if now > expires_at:
        session.status = "expired"
        db.commit()
        raise HTTPException(status_code=400, detail="Assessment time has expired.")

    questions = db.query(QuestionBankItem).filter(QuestionBankItem.id.in_(session.question_ids)).all()
    q_map = {q.id: q for q in questions}

    correct_count = 0
    topic_stats: dict[int, list[bool]] = {}
    review = []
    for qid in session.question_ids:
        q = q_map.get(qid)
        if not q:
            continue
        selected = (payload.answers.get(str(qid)) or "").strip()
        is_correct = selected == q.correct_answer.strip()
        if is_correct:
            correct_count += 1
        topic_stats.setdefault(q.topic_id, []).append(is_correct)
        review.append({
            "question_id": q.id,
            "prompt": q.prompt,
            "selected_answer": selected,
            "correct_answer": q.correct_answer,
            "is_correct": is_correct,
            "explanation": q.explanation,
        })

    total = len(session.question_ids)
    score_pct = round((correct_count / total) * 100.0, 1) if total > 0 else 0.0
    weak_topic_ids = [
        tid for tid, results in topic_stats.items() if (sum(1 for r in results if r) / len(results)) < 0.6
    ]

    session.answers = payload.answers
    session.correct_count = correct_count
    session.score_pct = score_pct
    session.weak_topic_ids = weak_topic_ids
    session.submitted_at = now
    session.status = "submitted"
    db.commit()

    return {
        "assessment_id": session.id,
        "status": session.status,
        "score_pct": score_pct,
        "correct_count": correct_count,
        "total_questions": total,
        "weak_topic_ids": weak_topic_ids,
        "review": review,
    }


@router.get("/weak-topics")
def get_weak_topics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.query(LearningSubject).count() == 0:
        seed_learning_content(db)

    topics = db.query(LearningTopic).order_by(LearningTopic.id.asc()).all()
    mastery_rows = db.query(TopicMastery).filter(TopicMastery.user_id == current_user.id).all()
    m_map = {m.topic_id: m for m in mastery_rows}

    weak = []
    for t in topics:
        m = m_map.get(t.id)
        latest_acc = m.latest_attempt_accuracy_pct if m else 0.0
        unique_att = m.unique_questions_attempted if m else 0
        meets = m.meets_threshold if m else False
        if not meets or latest_acc < 70.0:
            weak.append({
                "topic_id": t.id,
                "title": t.title,
                "difficulty": t.difficulty,
                "latest_attempt_accuracy_pct": latest_acc,
                "unique_questions_attempted": unique_att,
                "meets_threshold": meets,
                "reason": "Below 5-question evidence threshold" if not meets else "Accuracy below 70%",
            })
    return {"weak_topics": weak}


@router.post("/ai/explain")
def ai_explain_topic(
    payload: AIExplainRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(LearningTopic).filter(LearningTopic.id == payload.topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")

    context_parts = [f"Topic: {topic.title}", f"Lesson summary: {topic.lesson_markdown[:800]}"]
    if payload.question_id is not None:
        q = db.query(QuestionBankItem).filter(
            QuestionBankItem.id == payload.question_id,
            QuestionBankItem.topic_id == topic.id,
            QuestionBankItem.is_approved.is_(True),
        ).first()
        if q:
            context_parts.append(f"Question prompt (give a hint without revealing the exact answer): {q.prompt}")

    try:
        client = NexusAIClient()
        env = client.call_json(
            system_prompt=(
                "You are a concise, accurate CareerBridge study tutor. "
                "Return ONLY valid JSON: {\"explanation\": \"...\"}. "
                "Explain concepts clearly. Never fabricate scores or reveal exact MCQ answers when asked for a hint."
            ),
            user_prompt="\n\n".join(context_parts) + f"\n\nStudent request: {payload.user_question}",
            max_tokens=300,
        )
        explanation_text = env.data.get("explanation") if isinstance(env.data, dict) else str(env.data)
        return {"explanation": explanation_text or "No explanation returned.", "model_used": env.model}
    except NexusProviderError as exc:
        raise HTTPException(status_code=503, detail=f"Nexus AI explanation unavailable: {exc}") from exc
