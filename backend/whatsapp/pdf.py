from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#1a2a4a")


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
    """Build invoice PDF with the Muffaddal letterhead."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    doc_type = ParagraphStyle(
        "DocType",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=NAVY,
        alignment=1,
        spaceAfter=4,
    )
    trade = ParagraphStyle(
        "Trade",
        parent=styles["Normal"],
        fontName="Helvetica-BoldOblique",
        fontSize=26,
        textColor=NAVY,
        alignment=1,
        spaceBefore=2,
        spaceAfter=2,
    )
    line = ParagraphStyle(
        "Line",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=NAVY,
        alignment=1,
        spaceAfter=4,
    )
    contact = ParagraphStyle(
        "Contact",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=NAVY,
        alignment=1,
        spaceAfter=10,
    )
    products = ParagraphStyle(
        "Products",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=NAVY,
        alignment=1,
        spaceAfter=3,
    )
    footer = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=NAVY,
        alignment=1,
    )
    muted = ParagraphStyle("Muted", parent=styles["Normal"], textColor=colors.HexColor("#5e6a78"), fontSize=9)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14)

    is_purchase = kind == "purchase"
    label = "PURCHASE INVOICE" if is_purchase else "BILL/CASH MEMO"
    party_label = "Supplier" if is_purchase else "Billed to"

    letterhead = Table(
        [
            [
                Paragraph("<b>MS</b>", ParagraphStyle("MS", fontName="Helvetica-Bold", fontSize=11, textColor=colors.white, alignment=1)),
                [
                    Paragraph(label, doc_type),
                    Paragraph("MUFFADDAL", trade),
                    Paragraph("═══ GENERAL ORDER SUPPLIERS ═══", line),
                    Paragraph(
                        "Construction Material: Iron Bar, Angle Sheets, Pipes Fixture, General Hardware Items",
                        products,
                    ),
                    Paragraph("Boultan Market, Karachi.", contact),
                ],
            ]
        ],
        colWidths=[20 * mm, 158 * mm],
    )
    letterhead.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("LEFTPADDING", (0, 0), (0, 0), 6),
                ("RIGHTPADDING", (0, 0), (0, 0), 6),
                ("TOPPADDING", (0, 0), (0, 0), 10),
                ("BOTTOMPADDING", (0, 0), (0, 0), 10),
                ("LEFTPADDING", (1, 0), (1, 0), 8),
                ("BOX", (0, 0), (-1, -1), 0, colors.white),
            ]
        )
    )

    story = [
        letterhead,
        Spacer(1, 6),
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
    for index, line_row in enumerate(lines, start=1):
        desc = line_row.product_name
        if line_row.line_type == "service":
            desc = f"{desc} (Service)"
        elif line_row.sku:
            desc = f"{desc}\n{line_row.sku}"
        data.append(
            [
                str(index),
                desc,
                f"{_qty(line_row.quantity)} {line_row.unit or ''}".strip(),
                _money(line_row.rate),
                _money(line_row.amount),
            ]
        )

    table = Table(data, colWidths=[18 * mm, 80 * mm, 28 * mm, 28 * mm, 28 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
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
                ("LINEABOVE", (0, -1), (-1, -1), 1, NAVY),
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
    story.append(Spacer(1, 10))
    footer_table = Table(
        [[
            Paragraph("<b>Cell:</b> 03349275509", footer),
            Paragraph("<b>WhatsApp:</b> 03009275509", footer),
            Paragraph("<b>Email:</b> abbujuzer@gmail.com", footer),
        ]],
        colWidths=[58 * mm, 58 * mm, 62 * mm],
    )
    footer_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 1.2, NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(footer_table)

    doc.build(story)
    return buffer.getvalue()
