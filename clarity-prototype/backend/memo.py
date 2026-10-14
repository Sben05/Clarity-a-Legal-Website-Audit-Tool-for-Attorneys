"""Formal, evidence-based draft summary in Markdown and typeset PDF."""
from collections import Counter
from datetime import datetime
from html import escape
from io import BytesIO
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph
from .storage import data_dir

_CONTRAST = re.compile(r"\bnot\b[^.!?\n]{0,180}\bbut\b", re.I)


def clean(value):
    return str(value or "").replace("\u2014", " - ").replace("\u2013", "-").strip()


def narrative(value, fallback):
    value = clean(value)
    return fallback if not value or _CONTRAST.search(value) else value


def quoted(value):
    # Keep the source wording identifiable without silently changing quoted punctuation.
    return str(value or "").replace("\u2014", "[dash]").replace("\u2013", "[dash]").strip()


def record_date(value):
    try:
        date = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        offset = date.utcoffset()
        zone = " UTC" if offset is not None and offset.total_seconds() == 0 else date.strftime(" %z") if offset is not None else ""
        return date.strftime("%d %B %Y, %H:%M") + zone
    except (ValueError, TypeError):
        return clean(value) or "Not recorded"


def content(review):
    """One document structure, shared by PDF and text exports."""
    findings = review.get("findings") or []
    sources = review.get("sources") or []
    source_labels = {s.get("id"): f"S-{i:03d}" for i, s in enumerate(sources, 1)}
    text_findings = [f for f in findings if f.get("source_kind") != "technical"]
    tracking_findings = [f for f in findings if f.get("source_kind") == "technical"]
    tracking = review.get("tracking") or {}
    agents = review.get("agents") or []
    items = []

    def heading(title): items.append(("heading", title))
    def para(text):
        items.append(("paragraph", clean(text)))
    def line(text): items.append(("line", clean(text)))

    heading("1. Executive summary")
    para(f"This report summarizes website statements and recorded browser observations for {clean(review.get('company_name')) or 'the identified website'}. It identifies potential issues and supporting evidence for attorney review.")
    high = [f for f in findings if f.get("severity") in ("High", "Critical")]
    para(f"Findings: {len(findings)}. High or Critical: {len(high)}. Captured sources: {len(sources)}. Website statement findings: {len(text_findings)}. Tracking-related findings: {len(tracking_findings)}.")
    for f in high[:3]:
        line("Priority review: " + narrative(f.get("title"), "Review the identified source statement.") + ". Source: " + clean(f.get("source_url")))
    if review.get("sample"):
        para("FICTIONAL SAMPLE. The business, website statements, and observations in this demonstration are invented for testing.")

    heading("2. Scope and method")
    para(f"Only captured sources listed in Appendix A were included. The analysis setting recorded for this review is {clean(review.get('analysis_mode')) or 'not recorded'}.")
    para("Clarity captures selected website pages and records potential issues in the extracted text. Findings retain quotations and source references. Completed browser tests add external-request and cookie observations under the tested conditions.")
    if agents:
        assessed = sum(a.get("blocks_assessed", 0) or 0 for a in agents)
        failed = sum(a.get("blocks_failed", 0) or 0 for a in agents)
        skipped = sum(a.get("blocks_over_cap", 0) or 0 for a in agents)
        para(f"Across {len(agents)} topic checks, the recorded totals are {assessed} passage assessments, {skipped} passages excluded by processing limits, and {failed} failed assessments. A passage may be counted under multiple topics.")
    else:
        para("No per-topic AI coverage totals are recorded. The analysis setting and individual source records define the available scope.")
    para("Legal authorities have not been independently verified. Severity labels indicate automated review priority. Findings require assessment against the full factual record and applicable law.")

    heading("3. Website statement findings")
    counts = Counter(clean(f.get("severity")) or "Unspecified" for f in text_findings)
    summary = "; ".join(f"{k}: {v}" for k, v in counts.items()) or "none recorded"
    para(f"Website statement findings recorded: {len(text_findings)}. Recorded priorities are {summary}. Appendix B sets out the quoted material and source reference for each finding.")
    for i, f in enumerate(text_findings, 1):
        title = narrative(f.get("title"), f"Review item concerning {clean(f.get('category')) or 'website statements'}")
        para(f"Finding T-{i:03d}: {title}. Recorded category: {clean(f.get('category')) or 'unspecified'}. Priority: {clean(f.get('severity')) or 'unspecified'}. Source: {source_labels.get(f.get('source_id'), 'See cited URL')}. Attorney assessment required.")
        questions = [clean(q) for q in f.get("questions", []) if q and not _CONTRAST.search(clean(q))]
        if questions:
            line("Issue for verification: " + questions[0])

    heading("4. Tracking observations")
    recipients = tracking.get("recipients") or []
    if tracking:
        conditions = sorted({state for page in tracking.get("pages", []) for state in page.get("states", [])})
        labels = {"before choice": "before consent choice", "accept": "after acceptance", "reject": "after rejection", "gpc": "Global Privacy Control", "typing": "test typing"}
        para(f"Tracking totals are as follows. Tested pages: {len(tracking.get('pages') or [])}. External companies: {len(recipients)}. Recorded conditions: {', '.join(labels.get(c, clean(c)) for c in conditions) or 'not specified'}.")
        for i, recipient in enumerate(recipients, 1):
            disclosure = recipient.get("disclosure") or {}
            status = {"named": "A matching company disclosure was found in the captured policy.", "not named": "No matching company disclosure was found in the captured policy.", "no notice captured": "No policy was captured for comparison."}.get(disclosure.get("status"), "The disclosure comparison is unclassified.")
            states = ", ".join(labels.get(s, clean(s)) for s in (recipient.get("states") or {})) or "not specified"
            para(f"Observation R-{i:03d}: {clean(recipient.get('company')) or 'Unclassified company'}. Recorded category: {clean(recipient.get('category')) or 'unclassified'}. Conditions: {states}. {status}")
            if disclosure.get("quote"):
                items.append(("quote", quoted(disclosure["quote"])))
                line("Policy source: " + clean(disclosure.get("source_url")))
        if not recipients:
            para("No external companies were recorded in the completed browser observations.")
    else:
        para("No completed tracking observation record is available. The record supports no conclusion about untested browser behavior.")
    if tracking_findings:
        para(f"The review also records {len(tracking_findings)} tracking-related findings. These require assessment with the request metadata and captured policy text.")
        for i, f in enumerate(tracking_findings, 1):
            para(f"Tracking finding B-{i:03d}: {narrative(f.get('title'), 'Tracking review item')}. Priority: {clean(f.get('severity')) or 'unspecified'}. Source: {clean(f.get('source_url')) or 'not recorded'}.")
            if f.get("quote"): items.append(("quote", quoted(f["quote"])))

    heading("5. Recommended follow-up")
    para("Review each finding in the context of the saved source. Obtain supporting records for material product, treatment, privacy, and subscription statements. Confirm company practices where they affect the assessment.")
    para("For tracking observations, confirm each recipient and request purpose with the website operator. Compare the completed test conditions with the relevant consent settings and privacy disclosures. Counsel should determine the applicable legal requirements and any action required.")

    heading("6. Limitations")
    para("The recorded scope is limited to captured sources and completed tests. Logged-in content, server-side activity, and untested mobile or regional behavior fall outside that scope. Some request types are blocked during browser testing.")
    para("Browser request metadata establishes the recorded observation only. The record does not establish a recipient's subsequent use of data. An absence of findings provides no assurance of compliance. Automated extraction and analysis may omit or misclassify material.")
    notes = list(dict.fromkeys(str(w) for w in [*(review.get("warnings") or []), *(tracking.get("not_assessed") or [])]))
    para("No privilege designation has been applied. Counsel should determine the appropriate designation and distribution for the report.")
    for note in notes:
        para("Recorded limitation: " + narrative(note, "Consult the review record for the full processing limitation."))
    para("Legal authorities require independent verification. Retain the source captures and record any additional facts or legal analysis before sharing a finalized report.")

    heading("Appendix A. Source register")
    if not sources: line("No source records are available.")
    for i, source in enumerate(sources, 1):
        items.append(("subheading", f"S-{i:03d}. {clean(source.get('title')) or 'Captured source'}"))
        line("Source: " + clean(source.get("url")))
        line("Capture date: " + record_date(source.get("extracted_at")))
        line(f"Recorded method: {clean(source.get('method')) or 'not recorded'}. Type: {clean(source.get('kind')) or 'not recorded'}.")

    heading("Appendix B. Quoted website material")
    line("Quoted words are reproduced from the captured record. The notation [dash] represents a dash in the source. Original punctuation remains available in the saved source.")
    if not text_findings: line("No website statement findings are recorded.")
    for i, f in enumerate(text_findings, 1):
        items.append(("subheading", f"T-{i:03d}. {narrative(f.get('title'), 'Website statement review item')}"))
        items.append(("quote", quoted(f.get("quote")) or "No quotation was recorded."))
        line("Source: " + clean(f.get("source_url")))
        line("Source reference: " + source_labels.get(f.get("source_id"), "Not linked to a captured source identifier"))
    return items


def markdown(review):
    lines = ["# WEBSITE REVIEW REPORT", "", "DRAFT FOR ATTORNEY REVIEW", "", f"Subject: {clean(review.get('company_name'))}", f"Website: {clean(review.get('url'))}", f"Record date: {record_date(review.get('created_at'))}", f"Reference: {clean(review.get('id'))}", ""]
    for kind, value in content(review):
        prefix = "## " if kind == "heading" else "### " if kind == "subheading" else "> " if kind == "quote" else ""
        lines.extend([prefix + value, ""])
    return "\n".join(lines)


def section_title(value):
    numerals = {"1": "I", "2": "II", "3": "III", "4": "IV", "5": "V", "6": "VI"}
    match = re.match(r"^(\d)\. (.*)", value)
    return f"{numerals.get(match[1], match[1])}. {match[2].upper()}" if match else value.upper()


def pdf(review):
    buffer = BytesIO()
    ink = colors.black
    styles = {
        "title": ParagraphStyle("Title", fontName="Times-Roman", fontSize=14, leading=24, alignment=TA_CENTER, textColor=ink),
        "draft": ParagraphStyle("Draft", fontName="Times-Roman", fontSize=9, leading=24, alignment=TA_CENTER, textColor=ink),
        "heading": ParagraphStyle("Section", fontName="Times-Roman", fontSize=12, leading=24, alignment=TA_CENTER, textColor=ink, spaceBefore=24, spaceAfter=24, keepWithNext=True),
        "subheading": ParagraphStyle("Exhibit", fontName="Times-Bold", fontSize=12, leading=24, textColor=ink, spaceBefore=24, keepWithNext=True),
        "paragraph": ParagraphStyle("Numbered", fontName="Times-Roman", fontSize=12, leading=24, firstLineIndent=24, alignment=TA_JUSTIFY, textColor=ink, spaceAfter=24, splitLongWords=True, allowWidows=False, allowOrphans=False),
        "line": ParagraphStyle("Record", fontName="Times-Roman", fontSize=11, leading=24, textColor=ink, splitLongWords=True),
        "quote": ParagraphStyle("Quote", fontName="Times-Italic", fontSize=12, leading=24, leftIndent=24, rightIndent=12, textColor=ink, spaceBefore=24, spaceAfter=24, splitLongWords=True),
    }
    doc = SimpleDocTemplate(buffer, pagesize=(612, 792), rightMargin=54, leftMargin=76, topMargin=48, bottomMargin=60,
                             title=f"Website review report: {clean(review.get('company_name'))}", author="Clarity")
    story = [Paragraph("<u>WEBSITE REVIEW REPORT</u>", styles["title"]), Paragraph("DRAFT FOR ATTORNEY REVIEW", styles["draft"])]
    for label, value in [("Subject", review.get("company_name") or "Website review"), ("Website", review.get("url") or "Fictional demonstration"), ("Record date", record_date(review.get("created_at"))), ("Reference", review.get("id"))]:
        story.append(Paragraph(escape(f"{label}: {clean(value)}"), styles["line"]))
    number = 0
    for kind, value in content(review):
        if kind == "heading": value = section_title(value)
        text = escape(value).replace("\n", "<br/>")
        if kind == "paragraph":
            number += 1
            text = f"{number}.&nbsp;&nbsp;&nbsp;&nbsp;" + text
        story.append(Paragraph(text, styles[kind]))

    def furniture(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.black)
        canvas.setFillColor(colors.black)
        canvas.setLineWidth(.8)
        canvas.line(69, 746, 69, 60)
        canvas.setLineWidth(.35)
        canvas.line(72, 746, 72, 60)
        canvas.setLineWidth(.6)
        canvas.line(570, 746, 570, 60)
        canvas.setFont("Times-Roman", 10)
        for line in range(1, 29):
            canvas.drawRightString(60, 726 - (line - 1) * 24, str(line))
        canvas.setFont("Times-Roman", 9)
        canvas.drawCentredString(306, 28, f"Page {document.page}")
        canvas.setFont("Times-Roman", 7)
        canvas.drawString(80, 45, "DRAFT FOR ATTORNEY REVIEW")
        canvas.restoreState()

    doc.build(story, onFirstPage=furniture, onLaterPages=furniture)
    output = buffer.getvalue()
    directory = data_dir() / "reports"
    directory.mkdir(exist_ok=True)
    (directory / f"{review['id']}.pdf").write_bytes(output)
    return output
