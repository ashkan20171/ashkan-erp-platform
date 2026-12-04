"""Professional PDF/CSV reporting helpers for AshkanERP Phase 27."""
from pathlib import Path
import csv
from datetime import datetime

class ReportExportService:
    def export_csv(self, path, headers, rows):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer=csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)
        return path

    def export_pdf(self, path, title, headers, rows, rtl=True):
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_RIGHT, TA_CENTER
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        path=Path(path); path.parent.mkdir(parents=True, exist_ok=True)
        font_name="Helvetica"
        candidates=[
            Path("C:/Windows/Fonts/tahoma.ttf"),
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("C:/Windows/Fonts/segoeui.ttf"),
        ]
        for candidate in candidates:
            if candidate.exists():
                try:
                    pdfmetrics.registerFont(TTFont("AshkanFont", str(candidate)))
                    font_name="AshkanFont"; break
                except Exception:
                    pass

        doc=SimpleDocTemplate(str(path), pagesize=landscape(A4),
                              rightMargin=24,leftMargin=24,topMargin=24,bottomMargin=24)
        styles=getSampleStyleSheet()
        title_style=ParagraphStyle("AshkanTitle", parent=styles["Title"], fontName=font_name,
                                    fontSize=18, alignment=TA_RIGHT if rtl else TA_CENTER,
                                    leading=24, spaceAfter=14)
        body_style=ParagraphStyle("AshkanBody", parent=styles["BodyText"], fontName=font_name,
                                  fontSize=8, alignment=TA_RIGHT if rtl else TA_CENTER,
                                  leading=11)
        data=[[Paragraph(str(h), body_style) for h in headers]]
        data += [[Paragraph(str(c), body_style) for c in row] for row in rows]
        table=Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#6d5dfc")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#d9deea")),
            ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f6f7fb")]),
            ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
            ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
        ]))
        story=[Paragraph(title,title_style), Paragraph(
            "AshkanERP • " + datetime.now().strftime("%Y-%m-%d %H:%M"), body_style), Spacer(1,8), table]
        doc.build(story)
        return path
