import csv
import io
from xml.sax.saxutils import escape
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.domain.money import format_naira


def _row(t) -> list[str]:
    sign = "+" if t.type == "salary_in" else "-"
    return [t.reference, t.created_at.strftime("%Y-%m-%d %H:%M"), t.type.replace("_", " "), t.description, t.status, f"{sign}{t.amount_kobo / 100:,.2f}"]


def statement_csv(txns) -> bytes:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Reference", "Date", "Type", "Description", "Status", "Amount (NGN)"])
    for t in txns:
        w.writerow(_row(t))
    return out.getvalue().encode()


def statement_pdf(user_name: str, period: str, txns) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), title="PaySplit statement")
    styles = getSampleStyleSheet()
    money_in = sum(t.amount_kobo for t in txns if t.type == "salary_in" and t.status == "successful")
    money_out = sum(t.amount_kobo for t in txns if t.type != "salary_in" and t.status == "successful")
    data = [["Reference", "Date", "Type", "Description", "Status", "Amount (NGN)"]] + [_row(t) for t in txns]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b1b2b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f7fb")])]))
    doc.build([Paragraph("PaySplit account statement", styles["Title"]), Paragraph(f"{escape(user_name)} | {escape(period)}", styles["Normal"]),
               Paragraph(f"Salary received: {format_naira(money_in)} | Sent and allocated: {format_naira(money_out)}", styles["Normal"]),
               Spacer(1, 12), table])
    return buf.getvalue()


def receipt_pdf(txn, source: str, destination: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Receipt {txn.reference}")
    styles = getSampleStyleSheet()
    rows = [["Reference", txn.reference], ["Type", txn.type.replace("_", " ").title()], ["Amount", format_naira(txn.amount_kobo)],
            ["Status", txn.status.title()], ["Date", (txn.completed_at or txn.created_at).strftime("%Y-%m-%d %H:%M UTC")],
            ["From", source], ["To", destination], ["Provider reference", txn.provider_reference or "-"]]
    t = Table(rows, colWidths=[140, 320])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey), ("FONTSIZE", (0, 0), (-1, -1), 10)]))
    doc.build([Paragraph("PaySplit transaction receipt", styles["Title"]), Spacer(1, 12), t])
    return buf.getvalue()
