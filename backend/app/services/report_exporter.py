"""Exportable Career Readiness & Evidence Report generator (ReportLab PDF)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import get_settings


def generate_readiness_pdf(report_payload: dict[str, Any], *, user_id: int) -> Path:
    settings = get_settings()
    out_path = settings.export_path / f"careerbridge_readiness_user_{user_id}.pdf"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="CareerBridge Career Readiness & Evidence Report",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CBTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#14181F"),
        spaceAfter=6,
    )
    h2 = ParagraphStyle(
        "CBH2",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=colors.HexColor("#1E40AF"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body = ParagraphStyle(
        "CBBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1F2937"),
    )
    muted = ParagraphStyle(
        "CBMuted",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#5A6270"),
    )

    story: list[Any] = []
    student = report_payload["student"]
    story.append(Paragraph("CAREERBRIDGE — Career Readiness & Evidence Report", title_style))
    story.append(
        Paragraph(
            f"Candidate: <b>{student['full_name']}</b> ({student['email']}) | "
            f"Target Role: <b>{student.get('target_role_title') or 'Not Set'}</b> | "
            f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}",
            muted,
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<i>Notice: Interview scores and readiness indicators are formative coaching metrics grounded in "
            "submitted artifacts — never hiring rankings or employability decisions. Unsupported claims mean "
            "corroborating artifacts have not been submitted yet, not that the candidate lacks the skill.</i>",
            muted,
        )
    )

    # 1. Evidence Summary
    story.append(Paragraph("1. Resume Claim Verification Summary", h2))
    counts = report_payload["claim_counts"]
    story.append(
        Paragraph(
            f"Total Claims: <b>{counts['total']}</b> | "
            f"Supported: <b>{counts['supported']}</b> | "
            f"Weakly Supported: <b>{counts['weakly_supported']}</b> | "
            f"Unsupported (Unverified): <b>{counts['unsupported']}</b>",
            body,
        )
    )
    story.append(Spacer(1, 6))

    claims = report_payload.get("claims", [])[:20]
    if claims:
        table_data = [["Claim / Skill", "Status", "Source Reference", "Corroboration"]]
        for c in claims:
            table_data.append([
                Paragraph(c["claim_text"][:90], body),
                c["verification_status"].replace("_", " ").title(),
                Paragraph(c["source_reference"][:45], muted),
                Paragraph(c["verification_rationale"][:110], muted),
            ])
        t = Table(table_data, colWidths=[58 * mm, 28 * mm, 32 * mm, 58 * mm], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#14181F")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t)

    # 2. Job Intelligence & Skill Gaps
    story.append(Paragraph("2. Target Job & Skill Gap Analysis", h2))
    jobs = report_payload.get("jobs", [])
    if jobs:
        latest_job = jobs[0]
        story.append(
            Paragraph(
                f"Active Target: <b>{latest_job['job_title']}</b> at <b>{latest_job['employer_name']}</b> | "
                f"Required Evidence Coverage: <b>{latest_job['coverage_pct']}%</b> | "
                f"O*NET Ref: {latest_job.get('matched_onet_soc') or 'N/A'}",
                body,
            )
        )
        if latest_job.get("missing_or_weak"):
            story.append(
                Paragraph(
                    "Priority Gaps: " + ", ".join(latest_job["missing_or_weak"][:10]),
                    muted,
                )
            )
    else:
        story.append(Paragraph("No target job descriptions analyzed yet.", muted))

    # 3. Interview Coaching History
    story.append(Paragraph("3. Interview Studio Coaching Performance", h2))
    attempts = report_payload.get("attempts", [])[:10]
    if attempts:
        att_data = [["Attempt", "Question (Excerpt)", "Score", "Structure / Spec / Rel / Ind / Tech"]]
        for a in attempts:
            dims = f"{a['structure']} / {a['specificity']} / {a['relevance']} / {a['individual_contribution']} / {a['technical_explanation'] or 'N/A'}"
            att_data.append([
                f"#{a['attempt_number']}",
                Paragraph(a["question_text"][:80], body),
                f"{a['composite_coaching_score']}%",
                dims,
            ])
        at = Table(att_data, colWidths=[18 * mm, 76 * mm, 22 * mm, 60 * mm], repeatRows=1)
        at.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(at)
    else:
        story.append(Paragraph("No interview coaching attempts recorded yet.", muted))

    # 4. Mentor Reviews
    story.append(Paragraph("4. Mentor Review & Improvement Plan", h2))
    reviews = report_payload.get("mentor_reviews", [])[:5]
    if reviews:
        for r in reviews:
            story.append(
                Paragraph(
                    f"• <b>[{r['approval_status']}]</b> {r['mentor_comment']} ({r['created_at'][:10]})",
                    body,
                )
            )
    else:
        story.append(Paragraph("No mentor reviews recorded yet.", muted))

    doc.build(story)
    return out_path
