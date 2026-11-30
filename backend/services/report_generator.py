from io import BytesIO
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def create_report(result: dict) -> bytes:
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=letter, rightMargin=0.65 * inch, leftMargin=0.65 * inch, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Brand", parent=styles["Title"], textColor=colors.HexColor("#0c7c70"), alignment=TA_CENTER, fontSize=22, spaceAfter=6))
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=9, leading=13))
    story = [Paragraph("ResumeAI", styles["Brand"]), Paragraph("Resume &amp; role relevance report", styles["Heading2"])]
    candidate = result["candidate"]
    story.append(Paragraph(f"<b>Candidate:</b> {_escape(candidate['name'])} &nbsp;&nbsp; <b>Role:</b> {_escape(result['job']['title'])}", styles["BodyText"]))
    story.append(Paragraph(f"<b>Match score:</b> {result['match_score']} / 100", styles["Heading2"]))
    story.append(Paragraph(f"<b>Matching mode:</b> {_escape(result.get('matching_method', 'TF-IDF cosine similarity'))}", styles["Small"]))
    story.append(Paragraph(_escape(result["score_explanation"]), styles["Small"]))
    scores = result.get("similarity_scores", {})
    components = []
    if scores.get("tfidf") is not None:
        components.append(f"TF-IDF: {scores['tfidf']}%")
    if scores.get("semantic") is not None:
        components.append(f"Semantic: {scores['semantic']}%")
    if scores.get("hybrid") is not None:
        components.append(f"Hybrid: {scores['hybrid']}%")
    if components:
        story.append(Paragraph(f"<b>Score components:</b> {_escape(' · '.join(components))}", styles["Small"]))
    if scores.get("fallback_reason"):
        story.append(Paragraph(f"<b>Fallback:</b> {_escape(scores['fallback_reason'])}", styles["Small"]))
    required_skill_count = result["skills"].get("required_skill_count", 0)
    required_coverage = result["skills"].get("required_coverage")
    if required_skill_count and required_coverage is not None:
        coverage_text = f"{required_coverage}% ({required_skill_count} explicit required skills)"
    elif required_skill_count:
        coverage_text = f"Not available ({required_skill_count} explicit required skills)"
    else:
        coverage_text = "Not calculated (no explicit required skills identified)"
    story.append(Paragraph(
        f"<b>Required skill coverage:</b> {_escape(coverage_text)}",
        styles["Small"],
    ))
    extraction = result.get("extraction", {})
    story.append(Paragraph(
        f"<b>Resume text extraction:</b> {_escape(extraction.get('method', 'native_text'))}"
        + (f" ({extraction.get('ocr_pages', 0)} page(s) OCR-processed)" if extraction.get("ocr_pages") else ""),
        styles["Small"],
    ))
    story.append(Spacer(1, 12))

    for title, items in [
        ("Contact details", [candidate.get("email"), candidate.get("phone")]),
        ("Matched required skills", result["skills"]["matched_required"]),
        ("Missing required skills", result["skills"]["missing_required"]),
        ("Matched preferred skills", result["skills"]["matched_preferred"]),
        ("Missing preferred skills (optional)", result["skills"]["missing_preferred"]),
        ("Matched skills with unspecified job requirement status", result["skills"]["matched_unspecified"]),
        ("Skills with unspecified status not detected in resume", result["skills"]["missing_unspecified"]),
        ("Keyword analysis — found", result["keywords"]["found"]),
        ("Keyword analysis — missing", result["keywords"]["missing"]),
        ("Matched required keywords", result["keywords"].get("matched_required", result["skills"]["matched_required"])),
        ("Missing required keywords", result["keywords"].get("missing_required", result["skills"]["missing_required"])),
        ("Missing preferred keywords", result["keywords"].get("missing_preferred", result["skills"]["missing_preferred"])),
        ("Resume strengths", result["strengths"]),
    ]:
        story.append(Paragraph(title, styles["Heading3"]))
        rendered = [str(item) for item in items if item] or ["None detected"]
        story.append(Paragraph(_escape(" • ".join(rendered)), styles["Small"]))
    if result.get("section_contributions"):
        story.append(Paragraph("Section-level textual relevance (TF-IDF)", styles["Heading3"]))
        for item in result["section_contributions"]:
            story.append(Paragraph(
                f"<b>{_escape(item['section'].title())}:</b> {item['tfidf_similarity']}%",
                styles["Small"],
            ))
        story.append(Paragraph(
            _escape(result.get("section_contribution_explanation", "")),
            styles["Small"],
        ))
    story.append(Paragraph("Improvement suggestions", styles["Heading3"]))
    for item in result["improvements"]:
        story.append(Paragraph(f"<b>{_escape(item['title'])}</b><br/>{_escape(item['why'])}<br/>{_escape(item['action'])}", styles["Small"]))
        if item.get("before"):
            story.append(Paragraph(f"<b>Before (resume text):</b> {_escape(item['before'])}", styles["Small"]))
        if item.get("draft"):
            story.append(Paragraph(_escape(item["draft"]), styles["Small"]))
        story.append(Spacer(1, 6))
    story.append(Spacer(1, 8))
    story.append(Paragraph("This report is an aid for reviewing textual relevance. It is not an ATS score or a hiring prediction. Suggested wording is a draft; verify accuracy and never claim skills or results you do not have.", styles["Small"]))
    document.build(story)
    return output.getvalue()


def _escape(value: str) -> str:
    return re.sub(r"([&<>])", lambda match: {"&": "&amp;", "<": "&lt;", ">": "&gt;"}[match.group(1)], str(value))
