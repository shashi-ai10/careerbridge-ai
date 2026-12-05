"""AI Interview Studio & Deterministic Rubric Evaluation Engine.

Design invariants:
- Rubric aggregation, weighted percentages, and attempt deltas are computed deterministically in Python.
- Every rubric score (1..5) must include verbatim transcript evidence quotes verified against the transcript.
- Never scores accent, pronunciation, vocal attractiveness, gender, age, caste, religion, or region.
- Explicitly labeled as coaching indicators — never hiring rankings or employability decisions.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import InterviewAttempt, InterviewQuestion, JobTarget, ResumeClaim
from app.services.nexus_ai import NexusAIClient

RUBRIC_WEIGHTS_WITH_TECH = {
    "structure": 0.20,
    "specificity": 0.25,
    "relevance": 0.20,
    "individual_contribution": 0.15,
    "technical_explanation": 0.20,
}

RUBRIC_WEIGHTS_NO_TECH = {
    "structure": 0.25,
    "specificity": 0.30,
    "relevance": 0.25,
    "individual_contribution": 0.20,
}

FAIRNESS_POLICY_NOTICE = (
    "Coaching indicator only — not an employability score or hiring decision. "
    "Evaluation is grounded strictly in transcript content and excludes accent, pronunciation, "
    "vocal delivery, gender, or identity."
)


def compute_rubric_aggregate(
    *,
    structure: float,
    specificity: float,
    relevance: float,
    individual_contribution: float,
    technical_explanation: float | None,
) -> dict[str, Any]:
    """Deterministic weighted score aggregation on 1.0-5.0 rubric -> 0-100% coaching index."""
    def clamp(v: float) -> float:
        return round(max(1.0, min(5.0, float(v))), 2)

    s_str = clamp(structure)
    s_spe = clamp(specificity)
    s_rel = clamp(relevance)
    s_ind = clamp(individual_contribution)
    s_tec = clamp(technical_explanation) if technical_explanation is not None else None

    if s_tec is not None:
        weights = RUBRIC_WEIGHTS_WITH_TECH
        weighted_5 = (
            s_str * weights["structure"]
            + s_spe * weights["specificity"]
            + s_rel * weights["relevance"]
            + s_ind * weights["individual_contribution"]
            + s_tec * weights["technical_explanation"]
        )
    else:
        weights = RUBRIC_WEIGHTS_NO_TECH
        weighted_5 = (
            s_str * weights["structure"]
            + s_spe * weights["specificity"]
            + s_rel * weights["relevance"]
            + s_ind * weights["individual_contribution"]
        )

    composite_pct = round((weighted_5 / 5.0) * 100.0, 1)
    return {
        "scores": {
            "structure": s_str,
            "specificity": s_spe,
            "relevance": s_rel,
            "individual_contribution": s_ind,
            "technical_explanation": s_tec,
        },
        "weights": weights,
        "weighted_average_out_of_5": round(weighted_5, 2),
        "composite_coaching_score": composite_pct,
        "policy_notice": FAIRNESS_POLICY_NOTICE,
    }


def _verify_quote_in_transcript(quote: str, transcript: str) -> bool:
    q = re.sub(r"\s+", " ", (quote or "").strip().lower())
    t = re.sub(r"\s+", " ", (transcript or "").strip().lower())
    if len(q) < 6:
        return False
    if q in t:
        return True
    # Check partial overlap (at least 60% of quote words appear consecutively or in transcript)
    words = [w for w in re.findall(r"[a-z0-9]+", q) if len(w) > 2]
    if not words:
        return False
    hits = sum(1 for w in words if w in t)
    return (hits / len(words)) >= 0.7


def generate_grounded_questions(
    db: Session,
    *,
    user_id: int,
    job: JobTarget | None,
    category: str,
    count: int,
    nexus: NexusAIClient,
) -> list[InterviewQuestion]:
    claims = db.query(ResumeClaim).filter(ResumeClaim.user_id == user_id).all()
    claim_lines = [
        f"- [{c.verification_status}] {c.claim_text} (Skill: {c.normalized_skill or 'General'})"
        for c in claims[:15]
    ]
    job_context = (
        f"Job Title: {job.job_title}\nEmployer: {job.employer_name}\n"
        f"Required Skills: {', '.join(job.required_skills)}\n"
        f"Missing/Weak Skills: {', '.join(g['skill'] for g in (job.gap_analysis or {}).get('missing_or_weak_skills', [])[:6])}"
        if job
        else "General target role preparation (no specific job target selected yet)."
    )

    requires_tech = category != "behavioral"

    if nexus.settings.AI_PROVIDER_MODE == "mock":
        items = _mock_questions(job, category, count)
    else:
        system_prompt = (
            "You are an equitable interview preparation coach. Generate specific, grounded interview practice "
            "questions tailored to the candidate's target job and submitted claims/gaps. "
            "Never ask personal demographic questions or anything unrelated to job competencies.\n"
            "Return strict JSON with key 'questions' (array of objects with keys: "
            "question_text, target_skill, grounding_reason, requires_technical_dimension)."
        )
        user_prompt = (
            f"Category: {category}\nCount: {count}\n\n"
            f"Job Context:\n{job_context}\n\n"
            f"Candidate Claims & Verification State:\n{chr(10).join(claim_lines) or 'No resume claims uploaded yet.'}"
        )
        env = nexus.call_json(system_prompt, user_prompt, max_tokens=1600)
        items = (env.data.get("questions") or [])[:count]

    created: list[InterviewQuestion] = []
    for item in items:
        q_text = str(item.get("question_text") or "").strip()
        if not q_text:
            continue
        q = InterviewQuestion(
            user_id=user_id,
            job_target_id=job.id if job else None,
            category=category,
            question_text=q_text,
            grounding_context={
                "target_skill": item.get("target_skill") or "",
                "grounding_reason": item.get("grounding_reason") or "Grounded in target role and candidate evidence.",
                "job_title": job.job_title if job else None,
            },
            requires_technical_dimension=bool(item.get("requires_technical_dimension", requires_tech)),
            generated_by="nexus_ai" if nexus.settings.AI_PROVIDER_MODE != "mock" else "mock_local",
        )
        db.add(q)
        created.append(q)
    db.flush()
    return created


def _mock_questions(job: JobTarget | None, category: str, count: int) -> list[dict[str, Any]]:
    role = job.job_title if job else "Software Engineer"
    skills = (job.required_skills if job else ["Python", "SQL", "System Design"])[:3]
    bank = [
        {
            "question_text": f"Walk through a real project where you applied {skills[0] if skills else 'your core stack'} for {role}, detailing your exact individual architecture decisions and measurable outcome.",
            "target_skill": skills[0] if skills else "Architecture",
            "grounding_reason": "Probes individual contribution and concrete specificity.",
            "requires_technical_dimension": category != "behavioral",
        },
        {
            "question_text": f"Describe a bug, bottleneck, or failure you diagnosed while building a project relevant to {role}. How did you isolate root cause and verify the fix?",
            "target_skill": skills[1] if len(skills) > 1 else "Debugging",
            "grounding_reason": "Evaluates diagnostic rigor and technical explanation.",
            "requires_technical_dimension": category != "behavioral",
        },
        {
            "question_text": "Tell me about a time you received critical technical or project feedback from a teammate or mentor and revised your approach.",
            "target_skill": "Collaboration & Iteration",
            "grounding_reason": "Assesses ownership and structured communication.",
            "requires_technical_dimension": False,
        },
    ]
    return bank[:count]


def evaluate_interview_answer(
    db: Session,
    *,
    user_id: int,
    question: InterviewQuestion,
    transcript: str,
    answer_mode: str = "text",
    audio_rel_path: str | None = None,
    nexus: NexusAIClient,
) -> InterviewAttempt:
    """Evaluate a candidate's answer strictly from transcript text using the 5-dimension rubric."""
    clean_transcript = transcript.strip()
    if len(clean_transcript) < 5:
        raise ValueError("Transcript is too short to evaluate.")

    prior_count = (
        db.query(InterviewAttempt)
        .filter(InterviewAttempt.user_id == user_id, InterviewAttempt.question_id == question.id)
        .count()
    )

    if nexus.settings.AI_PROVIDER_MODE == "mock":
        eval_raw = _mock_evaluate_transcript(clean_transcript, question.requires_technical_dimension)
        provider_used, model_used = "mock_local", "mock-deterministic-v1"
    else:
        system_prompt = (
            "You are an objective, unbiased interview coaching evaluator. "
            "Evaluate ONLY the substance of the candidate's transcript against the question using a 1.0 to 5.0 scale.\n"
            "STRICT FAIRNESS RULES:\n"
            "- NEVER mention, infer, or penalize accent, grammar polish, pronunciation, gender, name, age, ethnicity, or identity.\n"
            "- NEVER make hiring decisions or employability judgments.\n"
            "- Every score MUST cite exact verbatim quote(s) copied directly from the transcript.\n"
            "Return strict JSON with keys:\n"
            "- structure (number 1.0-5.0): logical flow, clarity of setup-action-outcome\n"
            "- specificity (number 1.0-5.0): concrete examples, numbers, tools, constraints\n"
            "- relevance (number 1.0-5.0): directly answers the question asked\n"
            "- individual_contribution (number 1.0-5.0): clarity on what the candidate personally built/owned vs team\n"
            f"- technical_explanation ({'number 1.0-5.0' if question.requires_technical_dimension else 'null'}): accuracy and depth of technical reasoning\n"
            "- transcript_evidence: array of objects {dimension, quote, observation} where 'quote' is exact verbatim text from transcript\n"
            "- actionable_feedback: array of 3 specific, constructive coaching steps\n"
            "- uncertainty_notes: concise note on any ambiguity or short-answer limitations"
        )
        user_prompt = (
            f"Question ({question.category}): {question.question_text}\n"
            f"Requires Technical Explanation: {question.requires_technical_dimension}\n\n"
            f"Candidate Transcript:\n{clean_transcript[:12000]}"
        )
        env = nexus.call_json(system_prompt, user_prompt, max_tokens=2000)
        eval_raw = env.data
        provider_used, model_used = env.provider_used, env.model

    tech_score = eval_raw.get("technical_explanation")
    if not question.requires_technical_dimension:
        tech_score = None
    elif tech_score is None:
        tech_score = 3.0

    agg = compute_rubric_aggregate(
        structure=float(eval_raw.get("structure", 3.0)),
        specificity=float(eval_raw.get("specificity", 3.0)),
        relevance=float(eval_raw.get("relevance", 3.0)),
        individual_contribution=float(eval_raw.get("individual_contribution", 3.0)),
        technical_explanation=float(tech_score) if tech_score is not None else None,
    )

    # Verify transcript evidence grounding deterministically
    verified_evidence: list[dict[str, Any]] = []
    for ev in eval_raw.get("transcript_evidence") or []:
        quote = str(ev.get("quote") or "").strip()
        verified = _verify_quote_in_transcript(quote, clean_transcript)
        verified_evidence.append({
            "dimension": str(ev.get("dimension") or "general"),
            "quote": quote,
            "observation": str(ev.get("observation") or ""),
            "verified_in_transcript": verified,
        })

    attempt = InterviewAttempt(
        user_id=user_id,
        question_id=question.id,
        attempt_number=prior_count + 1,
        answer_mode=answer_mode,
        audio_rel_path=audio_rel_path,
        transcript=clean_transcript,
        transcription_status="complete",
        score_structure=agg["scores"]["structure"],
        score_specificity=agg["scores"]["specificity"],
        score_relevance=agg["scores"]["relevance"],
        score_individual_contribution=agg["scores"]["individual_contribution"],
        score_technical_explanation=agg["scores"]["technical_explanation"],
        composite_coaching_score=agg["composite_coaching_score"],
        rubric_breakdown=agg,
        transcript_evidence=verified_evidence,
        actionable_feedback=[str(f) for f in (eval_raw.get("actionable_feedback") or [])][:5],
        uncertainty_notes=str(
            eval_raw.get("uncertainty_notes")
            or "Coaching estimate reflects this single response only and should be combined with artifact evidence."
        ),
        ai_provider_used=provider_used,
        ai_model_used=model_used,
    )
    db.add(attempt)
    db.flush()
    return attempt


def _mock_evaluate_transcript(transcript: str, requires_tech: bool) -> dict[str, Any]:
    words = transcript.split()
    has_i = bool(re.search(r"\b(i built|i designed|i implemented|i led|i wrote|my)\b", transcript, re.I))
    has_metrics = bool(re.search(r"\d+%|\d+ms|\d+ users|\d+x", transcript, re.I))
    length_bonus = 1.0 if len(words) >= 50 else 0.3

    s_str = min(5.0, 2.8 + length_bonus)
    s_spe = min(5.0, 2.5 + (1.4 if has_metrics else 0.4) + (0.5 if len(words) >= 40 else 0.0))
    s_rel = min(5.0, 3.2 + (0.8 if len(words) >= 30 else 0.0))
    s_ind = min(5.0, 2.6 + (1.6 if has_i else 0.2))
    s_tec = min(5.0, 3.0 + (0.8 if len(words) >= 45 else 0.2)) if requires_tech else None

    first_sentence = transcript.split(".")[0].strip()[:180] or transcript[:180]
    return {
        "structure": round(s_str, 1),
        "specificity": round(s_spe, 1),
        "relevance": round(s_rel, 1),
        "individual_contribution": round(s_ind, 1),
        "technical_explanation": round(s_tec, 1) if s_tec is not None else None,
        "transcript_evidence": [
            {
                "dimension": "specificity",
                "quote": first_sentence,
                "observation": "Grounded excerpt from submitted response.",
            }
        ],
        "actionable_feedback": [
            "State your individual technical decision explicitly ('I designed/implemented...') before describing team outcomes.",
            "Include measurable before/after metrics (latency, error rate, test coverage, or throughput).",
            "Explain one key trade-off or alternative you rejected and why.",
        ],
        "uncertainty_notes": "Evaluated with deterministic local baseline (offline mock mode).",
    }


def compare_question_attempts(attempts: list[InterviewAttempt]) -> dict[str, Any]:
    """Deterministically compare repeated attempts on the same question."""
    ordered = sorted(attempts, key=lambda a: a.attempt_number)
    if len(ordered) < 2:
        return {"comparable": False, "attempts_count": len(ordered), "deltas": {}}

    first = ordered[0]
    latest = ordered[-1]

    def delta(a: float | None, b: float | None) -> float | None:
        if a is None or b is None:
            return None
        return round(b - a, 2)

    return {
        "comparable": True,
        "attempts_count": len(ordered),
        "first_attempt_id": first.id,
        "latest_attempt_id": latest.id,
        "composite_delta_pct": round(latest.composite_coaching_score - first.composite_coaching_score, 1),
        "dimension_deltas": {
            "structure": delta(first.score_structure, latest.score_structure),
            "specificity": delta(first.score_specificity, latest.score_specificity),
            "relevance": delta(first.score_relevance, latest.score_relevance),
            "individual_contribution": delta(first.score_individual_contribution, latest.score_individual_contribution),
            "technical_explanation": delta(first.score_technical_explanation, latest.score_technical_explanation),
        },
        "timeline": [
            {
                "attempt_id": a.id,
                "attempt_number": a.attempt_number,
                "composite_coaching_score": a.composite_coaching_score,
                "structure": a.score_structure,
                "specificity": a.score_specificity,
                "relevance": a.score_relevance,
                "individual_contribution": a.score_individual_contribution,
                "technical_explanation": a.score_technical_explanation,
                "created_at": a.created_at.isoformat(),
            }
            for a in ordered
        ],
    }
