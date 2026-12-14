"""Render the saved workspace analysis as a paginated, selectable PDF."""
from io import BytesIO
import re
from xml.sax.saxutils import escape


def render_pdf(payload):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    report, label = payload.get("report"), payload.get("label")
    if not isinstance(report, dict) or not isinstance(label, str) or len(label) > 80:
        raise ValueError("Choose a saved analysis.")
    rows, sources = report.get("items", []), report.get("evidence", [])
    if any(not isinstance(items, list) or len(items) > 2500 or
           any(not isinstance(item, dict) or len(item) > 16 for item in items)
           for items in (rows, sources)):
        raise ValueError("The report contains too many records.")
    navy, blue, gray = map(colors.HexColor, ("#09172F", "#164BCC", "#465773"))
    title = ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=23, leading=28,
                           textColor=navy, spaceAfter=9)
    heading = ParagraphStyle("Heading", fontName="Helvetica-Bold", fontSize=13, leading=17,
                             textColor=blue, spaceBefore=13, spaceAfter=5, keepWithNext=True)
    body = ParagraphStyle("Body", alignment=TA_LEFT, fontName="Helvetica", fontSize=10.5,
                          leading=15, textColor=navy, spaceAfter=6, splitLongWords=True)
    small = ParagraphStyle("Small", parent=body, fontSize=9, leading=13, textColor=gray)

    def paragraph(value, style=body):
        # Report data is literal text, including angle brackets and creative copy.
        text = str(value if value is not None else "").replace("₹", "INR ")
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
        return Paragraph(escape(text).replace("\n", "<br/>"), style)

    currency = report.get("currency", "USD")
    budget = f'{currency} {report.get("budget", "")}'
    allocated = f'{currency} {report.get("allocated", "")}'
    remaining = f'{currency} {report.get("remaining", "")}'
    summary = Table([[paragraph("Scenario budget", small), paragraph("Allocated", small),
                      paragraph("Unallocated", small)],
                     [paragraph(budget), paragraph(allocated), paragraph(remaining)]],
                    colWidths=[160, 160, 160])
    summary.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#EAF0FB")),
                                  ("LEFTPADDING",(0,0),(-1,-1),12)]))
    story = [paragraph(label, small), paragraph(report.get("campaign"), title),
             paragraph("Evidence through " + str(report.get("cutoff", "")), small),
             summary, Spacer(1, 7), paragraph(report.get("requirement"), small),
             paragraph("Recommendation and analysis", heading),
             paragraph(report.get("recommendation")), paragraph("Supporting results", heading)]
    for row in rows:
        parts = [f"{key.replace('_',' ').capitalize()}  {value}" for key, value in row.items()
                 if value is not None and value != ""]
        story.append(paragraph("\n".join(parts)))
        story.append(Spacer(1, 5))
    if not rows:
        story.append(paragraph("No results of this type in the saved analysis."))
    story.append(paragraph("Evidence sources", heading))
    story.extend(paragraph(f'{ref.get("source_id", "")}  {ref.get("detail", "")}', small) for ref in sources)
    if not sources:
        story.append(paragraph("No source references recorded.", small))

    def page(canvas, document):
        width, height = A4
        canvas.setFillColor(navy)
        canvas.rect(0, height-43, width, 43, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawString(47, height-27, "AdGrove")
        canvas.setFillColor(gray)
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(width-47, 27, f"Page {document.page}")

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=62, bottomMargin=43,
                            leftMargin=47, rightMargin=47, title="AdGrove campaign report")
    doc.build(story, onFirstPage=page, onLaterPages=page)
    return buffer.getvalue()
