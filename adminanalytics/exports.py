import csv
from io import BytesIO
from xml.sax.saxutils import escape
from django.http import HttpResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def safe_csv(value):
    # Prevent spreadsheet formula injection, including leading whitespace.
    if isinstance(value,str) and (value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n'))):
        return "'" + value
    return value


def sections(report):
    yield 'Summary', ['Metric','Value'], report['kpis']
    yield 'Booking status', ['Status','Count'], report['booking_status']
    yield 'Support status', ['Status','Count'], report['support_status']
    yield 'Daily trends', ['Date','Bookings','Verified INR'], [(d['day'],d['bookings'],d['amount']) for d in report['daily']]
    yield 'Service performance (top 10)', ['Service','Garage','Bookings','Completed'], [(s['service__name'],s['service__garage__name'],s['total'],s['completed']) for s in report['services']]
    yield 'Garage ratings (top 10)', ['Garage','Average / 5','Reviews'], [(g['booking__service__garage__name'],f"{g['average']:.2f}",g['total']) for g in report['garages']]
    yield 'Verified payment methods', ['Method','Count','INR'], [(m['payment_method'],m['total'],m['amount']) for m in report['methods']]


def csv_report(report,start,end):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="egarage-report-{start}-{end}.csv"'
    response.write('\ufeff')
    writer=csv.writer(response)
    writer.writerow(['eGarage analytics — test payment collections',str(start),str(end)])
    for title, headers, rows in sections(report):
        writer.writerow([])
        writer.writerow([title])
        writer.writerow(headers)
        for row in rows:
            writer.writerow([safe_csv(v) for v in row])
    return response


def pdf_report(report,start,end):
    buffer=BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=A4,rightMargin=36,leftMargin=36,topMargin=42,bottomMargin=42)
    styles=getSampleStyleSheet()
    story=[Paragraph('eGarage | Platform Analytics',styles['Title']),
           Paragraph(f'{start} to {end} (inclusive)',styles['Normal']),
           Paragraph('TEST MODE - verified test collections, not actual business revenue. Account and garage totals are current snapshots; statuses are current states of records created in the range.',styles['Normal']),Spacer(1,12)]
    def cell(value):
        # ReportLab Paragraph treats input as markup; escape all database text.
        return Paragraph(escape(str(value)),styles['BodyText'])
    for title, headers, rows in sections(report):
        story.append(Paragraph(title,styles['Heading2']))
        data=[[cell(v) for v in headers]]+[[cell(v) for v in row] for row in rows]
        if not rows: data.append([cell('No records')]+[cell('')]*(len(headers)-1))
        widths=[doc.width/len(headers)]*len(headers)
        if len(headers)==2: widths=[doc.width*.68,doc.width*.32]
        table=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
        table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#E2E8F0')),
            ('VALIGN',(0,0),(-1,-1),'TOP'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F8FAFC')]),
            ('BOTTOMPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#CBD5E1'))]))
        story.extend([table,Spacer(1,10)])
    def footer(canvas,doc):
        canvas.setFont('Helvetica',9); canvas.setFillColor(colors.HexColor('#475569'))
        canvas.drawString(36,24,'eGarage | Confidential administrator report')
        canvas.drawRightString(A4[0]-36,24,f'Page {doc.page}')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    response=HttpResponse(buffer.getvalue(),content_type='application/pdf')
    response['Content-Disposition']=f'attachment; filename="egarage-report-{start}-{end}.pdf"'
    return response
