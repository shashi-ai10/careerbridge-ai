"""Resume claim extraction, evidence verification, and Evidence Graph builder.

Deterministic verification rules & safeguards:
- Every extracted claim keeps its exact source reference and snippet.
- Classification ('supported', 'weakly_supported', 'unsupported') is determined
  strictly from submitted non-resume corroborating evidence (GitHub repos,
  project documents, screenshots, or interview statements).
- 'unsupported' NEVER implies the candidate lacks the skill; it strictly means
  no corroborating artifact has been submitted yet.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import (
    ClaimEvidenceLink,
    EvidenceItem,
    InterviewAttempt,
    ResumeClaim,
    User,
)
from app.services.nexus_ai import NexusAIClient, NexusProviderError

WORD_RE = re.compile(r"[a-z0-9+#.]{2,}")
STOPWORDS = {
    "with", "from", "that", "this", "using", "used", "built", "developed", "created",
    "worked", "team", "project", "system", "application", "software", "data", "and",
    "the", "for", "into", "over", "under", "based", "skills", "experience", "resume",
    "year", "years", "page", "line", "paragraph",
}

EVIDENCE_LIMITATION_DEFAULT = (
    "Not yet corroborated in submitted supporting evidence. "
    "Absence of submitted evidence does not mean the candidate lacks this skill."
)


def _norm_tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for raw in WORD_RE.findall(text.lower()):
        cleaned = raw.strip(".")
        if len(cleaned) >= 2 and cleaned not in STOPWORDS:
            tokens.add(cleaned)
    return tokens


def extract_claims_from_resume(
    db: Session,
    *,
    user: User,
    resume_evidence: EvidenceItem,
    nexus: NexusAIClient,
) -> dict[str, Any]:
    """Use Nexus AI to extract structured claims grounded in exact resume line references."""
    raw_text = (resume_evidence.extracted_text or "").strip()
    if not raw_text:
        return {"claims_created": 0, "warning": "Resume had no extractable text."}

    system_prompt = (
        "You are an objective resume claim extraction engine. Extract ONLY claims explicitly present "
        "in the supplied resume text. Every line in the input begins with a bracketed reference such as "
        "[Page 1, Line 4] or [Paragraph 3].\n"
        "Return strict JSON with key 'claims' (array of objects). Each claim object MUST have:\n"
        "- claim_type: one of 'skill', 'project', 'experience', 'credential'\n"
        "- claim_text: concise verbatim or tightly grounded statement of the claim\n"
        "- normalized_skill: canonical skill/technology name (or short topic label)\n"
        "- source_section: e.g. 'Skills', 'Projects', 'Experience', 'Education'\n"
        "- source_reference: exact bracketed reference from the text (e.g. 'Page 1, Line 5')\n"
        "- source_snippet: exact verbatim snippet from that line\n"
        "Never invent claims, metrics, employers, or skills not in the input."
    )
    user_prompt = f"Resume filename: {resume_evidence.original_filename or resume_evidence.title}\n\n{raw_text[:24000]}"

    provider_used = "nexus_ai"
    model_used = nexus.settings.NEXUS_MODEL_TEXT
    extracted_list: list[dict[str, Any]] = []

    if nexus.settings.AI_PROVIDER_MODE == "mock":
        provider_used = "mock_local"
        model_used = "mock-deterministic-v1"
        extracted_list = _deterministic_fallback_claims(raw_text)
    else:
        env = nexus.call_json(system_prompt, user_prompt, max_tokens=3200)
        provider_used = env.provider_used
        model_used = env.model
        extracted_list = env.data.get("claims") or []

    resume_evidence.ai_provider_used = provider_used
    resume_evidence.ai_model_used = model_used

    # Replace previous auto-extracted claims tied to this exact resume item (preserve student-corrected if any)
    db.query(ResumeClaim).filter(
        ResumeClaim.user_id == user.id,
        ResumeClaim.source_evidence_id == resume_evidence.id,
        ResumeClaim.student_corrected.is_(False),
    ).delete(synchronize_session=False)

    created: list[ResumeClaim] = []
    for item in extracted_list[:40]:
        claim_text = str(item.get("claim_text") or "").strip()
        if not claim_text:
            continue
        claim_type = str(item.get("claim_type") or "skill").lower()
        if claim_type not in ("skill", "project", "experience", "credential"):
            claim_type = "skill"
        claim = ResumeClaim(
            user_id=user.id,
            source_evidence_id=resume_evidence.id,
            claim_type=claim_type,
            claim_text=claim_text,
            normalized_skill=(str(item.get("normalized_skill") or "").strip() or None),
            source_section=str(item.get("source_section") or "Resume")[:120],
            source_reference=str(item.get("source_reference") or "Uploaded Resume")[:240],
            source_snippet=str(item.get("source_snippet") or claim_text)[:600],
            verification_status="unsupported",
            verification_rationale="Pending verification against supporting evidence.",
            evidence_limitations=EVIDENCE_LIMITATION_DEFAULT,
        )
        db.add(claim)
        created.append(claim)

    db.flush()
    recompute_claim_verifications(db, user_id=user.id)
    return {
        "claims_created": len(created),
        "provider_used": provider_used,
        "model_used": model_used,
    }


def _deterministic_fallback_claims(numbered_text: str) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for line in numbered_text.splitlines():
        if not line.strip():
            continue
        ref = "Document"
        body = line.strip()
        m = re.match(r"^\[([^\]]+)\]\s*(.+)$", body)
        if m:
            ref, body = m.group(1), m.group(2)
        if len(body) >= 12:
            claims.append({
                "claim_type": "experience" if len(body) > 45 else "skill",
                "claim_text": body[:240],
                "normalized_skill": body.split(",")[0][:60],
                "source_section": "Resume",
                "source_reference": ref,
                "source_snippet": body[:240],
            })
        if len(claims) >= 15:
            break
    return claims


def _find_best_snippet(text: str, query_tokens: set[str]) -> tuple[str, str]:
    best_line = ""
    best_score = 0
    best_loc = "Submitted Artifact"
    for idx, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        lt = _norm_tokens(line)
        overlap = len(lt & query_tokens)
        if overlap > best_score:
            best_score = overlap
            best_line = line[:320]
            m = re.match(r"^\[([^\]]+)\]", line)
            best_loc = m.group(1) if m else f"Line {idx}"
    return best_line, best_loc


def recompute_claim_verifications(db: Session, *, user_id: int) -> dict[str, int]:
    """Deterministically link and classify every claim against submitted corroborating evidence."""
    claims = db.query(ResumeClaim).filter(ResumeClaim.user_id == user_id).all()
    supporting_items = (
        db.query(EvidenceItem)
        .filter(
            EvidenceItem.user_id == user_id,
            EvidenceItem.kind.in_(["github_repo", "project_doc", "screenshot", "interview_statement"]),
            EvidenceItem.processing_status == "ready",
        )
        .all()
    )
    interview_attempts = (
        db.query(InterviewAttempt)
        .filter(InterviewAttempt.user_id == user_id, InterviewAttempt.transcript != "")
        .all()
    )

    counts = {"supported": 0, "weakly_supported": 0, "unsupported": 0}

    for claim in claims:
        # Preserve manually attached student/mentor links
        db.query(ClaimEvidenceLink).filter(
            ClaimEvidenceLink.claim_id == claim.id,
            ClaimEvidenceLink.created_by == "deterministic_nexus",
        ).delete(synchronize_session=False)

        claim_tokens = _norm_tokens(f"{claim.claim_text} {claim.normalized_skill or ''}")
        skill_token = (claim.normalized_skill or "").strip().lower()

        best_strength = "none"
        rationales: list[str] = []
        max_score = 0.0

        for item in supporting_items:
            corpus_parts = [item.title or "", item.extracted_text or ""]
            meta = item.structured_metadata or {}
            if item.kind == "github_repo":
                corpus_parts.append(" ".join((meta.get("languages") or {}).keys()))
                corpus_parts.append(" ".join(meta.get("file_paths") or []))
            elif item.kind == "screenshot":
                corpus_parts.append(" ".join(meta.get("visible_technologies") or []))
                corpus_parts.append(" ".join(meta.get("evidence_observations") or []))

            corpus = "\n".join(corpus_parts)
            corpus_lower = corpus.lower()
            corpus_tokens = _norm_tokens(corpus)

            overlap = claim_tokens & corpus_tokens
            exact_skill_hit = bool(skill_token and len(skill_token) >= 2 and skill_token in corpus_lower)

            # Determine match quality
            overlap_ratio = len(overlap) / max(1, min(len(claim_tokens), 6))
            if exact_skill_hit and (len(overlap) >= 2 or item.kind in ("github_repo", "screenshot")):
                strength = "direct"
                score = max(0.85, min(0.98, 0.65 + overlap_ratio * 0.3))
            elif len(overlap) >= 3 or (exact_skill_hit and len(overlap) >= 1):
                strength = "direct" if overlap_ratio >= 0.50 else "partial"
                score = min(0.9, 0.45 + overlap_ratio * 0.4)
            elif len(overlap) >= 2 or exact_skill_hit:
                strength = "partial"
                score = 0.5
            else:
                continue

            snippet, loc = _find_best_snippet(corpus, claim_tokens | ({skill_token} if skill_token else set()))
            if not snippet:
                snippet = f"Matched tokens in {item.kind}: {', '.join(sorted(overlap)[:6])}"
            rationale = (
                f"Matched {len(overlap)} key term(s) ({', '.join(sorted(overlap)[:5])}) "
                f"in {item.kind.replace('_', ' ')} '{item.title}'."
            )

            link = ClaimEvidenceLink(
                claim_id=claim.id,
                evidence_item_id=item.id,
                support_strength=strength,
                matched_snippet=snippet,
                source_location=loc,
                rationale=rationale,
                created_by="deterministic_nexus",
            )
            db.add(link)
            rationales.append(rationale)
            max_score = max(max_score, score)
            if strength == "direct":
                best_strength = "direct"
            elif best_strength == "none":
                best_strength = "partial"

        # Check manual links (student/mentor attached)
        manual_links = (
            db.query(ClaimEvidenceLink)
            .filter(
                ClaimEvidenceLink.claim_id == claim.id,
                ClaimEvidenceLink.created_by != "deterministic_nexus",
            )
            .all()
        )
        for ml in manual_links:
            if ml.support_strength == "conflicting":
                best_strength = "partial"
                rationales.append(f"Conflicting/flagged evidence note: {ml.rationale}")
            elif ml.support_strength == "direct":
                best_strength = "direct"
                max_score = max(max_score, 0.9)
                rationales.append(f"Linked evidence ({ml.created_by}): {ml.rationale}")
            else:
                if best_strength == "none":
                    best_strength = "partial"
                max_score = max(max_score, 0.55)
                rationales.append(f"Linked evidence ({ml.created_by}): {ml.rationale}")

        # Check interview transcripts for verbal corroboration (counts as partial unless paired with artifact)
        for att in interview_attempts:
            att_tokens = _norm_tokens(att.transcript)
            overlap = claim_tokens & att_tokens
            if len(overlap) >= 3 or (skill_token and skill_token in att.transcript.lower()):
                if best_strength == "none":
                    best_strength = "partial"
                    max_score = max(max_score, 0.45)
                rationales.append(
                    f"Referenced in Interview Attempt #{att.attempt_number} ({', '.join(sorted(overlap)[:4])}); "
                    "verbal explanation alone is partial evidence without code/artifact."
                )

        if best_strength == "direct":
            claim.verification_status = "supported"
            claim.confidence = round(max_score or 0.85, 2)
            claim.verification_rationale = " ".join(rationales[:3])
            claim.evidence_limitations = (
                "Supported by submitted artifacts; automated matching verifies artifact presence, not production scale."
            )
        elif best_strength == "partial":
            claim.verification_status = "weakly_supported"
            claim.confidence = round(max_score or 0.5, 2)
            claim.verification_rationale = " ".join(rationales[:3])
            claim.evidence_limitations = (
                "Only indirect, partial, or verbal corroboration found. Attach specific code files, PRs, or screenshots to strengthen."
            )
        else:
            claim.verification_status = "unsupported"
            claim.confidence = 0.0
            claim.verification_rationale = (
                "No submitted GitHub repo, project document, screenshot, or interview statement corroborates this claim yet."
            )
            claim.evidence_limitations = EVIDENCE_LIMITATION_DEFAULT

        counts[claim.verification_status] += 1

    db.flush()
    return counts


def build_evidence_graph(db: Session, *, user_id: int) -> dict[str, Any]:
    """Construct an interactive node-edge Evidence Graph for visualization."""
    claims = db.query(ResumeClaim).filter(ResumeClaim.user_id == user_id).all()
    items = db.query(EvidenceItem).filter(EvidenceItem.user_id == user_id).all()
    links = (
        db.query(ClaimEvidenceLink)
        .join(ResumeClaim, ClaimEvidenceLink.claim_id == ResumeClaim.id)
        .filter(ResumeClaim.user_id == user_id)
        .all()
    )
    attempts = db.query(InterviewAttempt).filter(InterviewAttempt.user_id == user_id).all()

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for c in claims:
        nodes.append({
            "id": f"claim:{c.id}",
            "entity_id": c.id,
            "kind": "claim",
            "subkind": c.claim_type,
            "label": (c.normalized_skill or c.claim_text)[:48],
            "full_text": c.claim_text,
            "status": c.verification_status,
            "source_reference": c.source_reference,
            "source_snippet": c.source_snippet,
        })

    for ev in items:
        nodes.append({
            "id": f"evidence:{ev.id}",
            "entity_id": ev.id,
            "kind": "evidence",
            "subkind": ev.kind,
            "label": ev.title[:48],
            "full_text": ev.extracted_text[:400],
            "status": ev.processing_status,
            "source_url": ev.source_url,
            "limitations": ev.limitations,
        })
        # Connect resume source to claims extracted from it
        if ev.kind == "resume":
            for c in claims:
                if c.source_evidence_id == ev.id:
                    edges.append({
                        "id": f"src:{ev.id}->{c.id}",
                        "source": f"evidence:{ev.id}",
                        "target": f"claim:{c.id}",
                        "relationship": "extracted_from",
                        "strength": "source",
                        "snippet": c.source_snippet,
                    })

    for lnk in links:
        edges.append({
            "id": f"lnk:{lnk.id}",
            "source": f"claim:{lnk.claim_id}",
            "target": f"evidence:{lnk.evidence_item_id}",
            "relationship": "corroborated_by",
            "strength": lnk.support_strength,
            "snippet": lnk.matched_snippet,
            "location": lnk.source_location,
            "rationale": lnk.rationale,
        })

    for att in attempts:
        nodes.append({
            "id": f"interview:{att.id}",
            "entity_id": att.id,
            "kind": "interview",
            "subkind": att.answer_mode,
            "label": f"Interview Attempt #{att.attempt_number}",
            "full_text": att.transcript[:350],
            "status": f"{att.composite_coaching_score:.0f}%",
        })
        att_tokens = _norm_tokens(att.transcript)
        for c in claims:
            c_tokens = _norm_tokens(f"{c.claim_text} {c.normalized_skill or ''}")
            if len(att_tokens & c_tokens) >= 2:
                edges.append({
                    "id": f"iv:{att.id}->{c.id}",
                    "source": f"interview:{att.id}",
                    "target": f"claim:{c.id}",
                    "relationship": "discussed_in",
                    "strength": "verbal",
                    "snippet": att.transcript[:180],
                })

    return {"nodes": nodes, "edges": edges}
