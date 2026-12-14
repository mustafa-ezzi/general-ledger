from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _money(value):
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return str(value or "0")


def _qty(value):
    try:
        text = f"{float(value):,.3f}".rstrip("0").rstrip(".")
        return text or "0"
    except (TypeError, ValueError):
        return str(value or "0")


def build_invoice_pdf(*, kind, invoice, lines):
    """Build a simple invoice PDF matching the on-screen bill fields."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BillTitle",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=4,
    )
    muted = ParagraphStyle("Muted", parent=styles["Normal"], textColor=colors.HexColor("#5e6a78"), fontSize=9)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14)

    is_purchase = kind == "purchase"
    label = "Purchase Invoice" if is_purchase else "Invoice"
    party_label = "Supplier" if is_purchase else "Billed to"

    story = [
        Paragraph("Mufaddal General Order Suppliers", title_style),
        Paragraph("Inventory &amp; Invoicing", muted),
        Spacer(1, 8),
        Paragraph(label, styles["Heading2"]),
        Paragraph(f"<b>{invoice.number}</b> · {invoice.date}", body),
        Spacer(1, 10),
        Paragraph(party_label, muted),
        Paragraph(f"<b>{invoice.party.name}</b>", body),
    ]
    if invoice.party.phone:
        story.append(Paragraph(invoice.party.phone, body))
    if invoice.party.address:
        story.append(Paragraph(invoice.party.address.replace("\n", "<br/>"), body))
    if getattr(invoice, "warehouse", None) and invoice.warehouse_id:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"Warehouse: {invoice.warehouse.name}", body))

    story.append(Spacer(1, 12))

    header = ["#", "Description", "Qty", "Rate", "Amount"]
    data = [header]
    for index, line in enumerate(lines, start=1):
        desc = line.product_name
        if line.line_type == "service":
            desc = f"{desc} (Service)"
        elif line.sku:
            desc = f"{desc}\n{line.sku}"
        data.append(
            [
                str(index),
                desc,
                f"{_qty(line.quantity)} {line.unit or ''}".strip(),
                _money(line.rate),
                _money(line.amount),
            ]
        )

    table = Table(data, colWidths=[18 * mm, 80 * mm, 28 * mm, 28 * mm, 28 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a2420")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#e3e7ee")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fb")]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 12))

    totals = []
    if float(invoice.discount_amount or 0) > 0:
        totals.append(["Subtotal", _money(invoice.subtotal)])
        totals.append([f"Discount ({_qty(invoice.discount_percent)}%)", f"-{_money(invoice.discount_amount)}"])
    totals.append(["Total", _money(invoice.total)])
    totals_table = Table(totals, colWidths=[40 * mm, 30 * mm], hAlign="RIGHT")
    totals_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#1a2420")),
            ]
        )
    )
    story.append(totals_table)

    if invoice.notes:
        story.append(Spacer(1, 14))
        story.append(Paragraph("Notes", muted))
        story.append(Paragraph(invoice.notes.replace("\n", "<br/>"), body))

    story.append(Spacer(1, 16))
    story.append(Paragraph("Thank you for your business.", muted))

    doc.build(story)
    return buffer.getvalue()
