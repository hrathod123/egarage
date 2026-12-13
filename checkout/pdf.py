"""Generate an academic test invoice from stored snapshots, in memory."""
from io import BytesIO
from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def build_invoice_pdf(invoice, payment):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20*mm, rightMargin=20*mm,
                            topMargin=20*mm, bottomMargin=20*mm,
                            title='eGarage Test Invoice')
    styles = getSampleStyleSheet()
    navy = colors.HexColor('#14243c')
    orange = colors.HexColor('#c2410c')
    muted = colors.HexColor('#475569')
    heading = ParagraphStyle('InvoiceTitle', parent=styles['Title'], fontSize=24, textColor=navy, alignment=0)
    label = ParagraphStyle('InvoiceLabel', parent=styles['Normal'], fontSize=10, textColor=muted, leading=14)
    body = ParagraphStyle('InvoiceBody', parent=styles['Normal'], fontSize=11, leading=15, splitLongWords=True)
    def p(value):
        return Paragraph(escape(str(value)), body)
    items = [Paragraph('eGarage', heading), Spacer(1, 3*mm),
             Paragraph('TEST MODE | DIGITAL SERVICE INVOICE', label), Spacer(1, 5*mm)]
    data = [
        [Paragraph('Invoice reference', label), p(invoice.invoice_number)],
        [Paragraph('Issued', label), p(invoice.issued_at.astimezone(ZoneInfo('Asia/Kolkata')).strftime('%d %b %Y, %H:%M %Z'))],
        [Paragraph('Booking reference', label), p(invoice.booking.reference)],
        [Paragraph('Customer', label), p(invoice.customer_name)],
        [Paragraph('Garage', label), p(invoice.garage_name)],
        [Paragraph('Payment ID', label), p(payment.razorpay_payment_id)],
        [Paragraph('Payment method', label), p(payment.get_payment_method_display())],
        [Paragraph('Payment status', label), p('Verified / Captured (test)')],
    ]
    info = Table(data, colWidths=[45*mm, 125*mm], hAlign='LEFT')
    info.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'), ('BOTTOMPADDING',(0,0),(-1,-1),8), ('LINEBELOW',(0,0),(-1,-1),0.3,colors.HexColor('#e2e8f0'))]))
    items.extend([info, Spacer(1,8*mm)])
    service = Table([[p('Service'), p('Amount (INR)')], [p(invoice.service_name), p(f'{invoice.total_amount:,.2f}')]], colWidths=[125*mm,45*mm], hAlign='LEFT')
    service.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#f1f5f9')), ('VALIGN',(0,0),(-1,-1),'TOP'), ('TOPPADDING',(0,0),(-1,-1),10), ('BOTTOMPADDING',(0,0),(-1,-1),10), ('LINEBELOW',(0,1),(-1,1),0.5,colors.HexColor('#cbd5e1'))]))
    total = ParagraphStyle('InvoiceTotal', parent=body, fontName='Helvetica-Bold', textColor=orange, fontSize=16, leading=20, alignment=2)
    items.extend([service, Spacer(1,6*mm), Paragraph(f'Total: INR {invoice.total_amount:,.2f}', total), Spacer(1,9*mm),
                  Paragraph('Academic test transaction. No real money was transferred. This document is not a GST tax invoice.', label)])
    doc.build(items)
    return buffer.getvalue()
