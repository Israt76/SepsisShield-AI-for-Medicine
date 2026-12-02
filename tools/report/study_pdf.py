"""Typeset the aggregate study report (optional dependency: reportlab==4.4.6)."""
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]
NAVY = colors.HexColor("#17364A")
TEAL = colors.HexColor("#006D70")


def paragraph(s, size=10, bold=False):
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s).replace("`", "")
    return Paragraph(escape(s), ParagraphStyle("study", fontName="Helvetica-Bold" if bold else "Helvetica",
                     fontSize=size, leading=size*1.35, textColor=NAVY, alignment=TA_LEFT, spaceAfter=7))


def table(lines, widths):
    data = []
    for i, line in enumerate(lines):
        if i == 1:
            continue
        cells = line.strip("|").split("|")
        data.append([paragraph(s.strip(), 8, i==0) for s in cells])
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#D8ECEB")),
                           ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F4F8F8")]),
                           ("VALIGN",(0,0),(-1,-1),"TOP"), ("TOPPADDING",(0,0),(-1,-1),6)]))
    return t


def main():
    blocks = (ROOT/"docs/validation_study.md").read_text(encoding="utf-8").strip().split("\n\n")
    story = []
    for block in blocks:
        if block.startswith("# "):
            story.append(paragraph(block[2:], 23, True))
        elif block.startswith("## "):
            if block in ("## Pre-specified decisions", "## External transfer"):
                story.append(PageBreak())
            story.append(paragraph(block[3:],15,True))
        elif block.startswith("|"):
            widths = [47,90,359] if "Hypothesis" in block.splitlines()[0] else [71,39,40,49,69,93,75,60]
            story += [table(block.splitlines(), widths),Spacer(1,11)]
        else:
            story.append(paragraph(block))
        if block.startswith("Four score baselines"):
            img = Image(str(ROOT/"results/study/final/figures/primary_forest.png"))
            img.drawHeight *= 400 / img.drawWidth
            img.drawWidth = 400
            story.append(img)
    def footer(canvas, doc):
        canvas.setFillColor(TEAL)
        canvas.setFont("Helvetica",8)
        canvas.drawString(54,28,"SEPSISSHIELD   /   AI FOR MEDICINE 2026")
        canvas.drawRightString(558,28,str(doc.page))
    doc = SimpleDocTemplate(str(ROOT/"docs/validation_study.pdf"), pagesize=letter, leftMargin=52,
                            rightMargin=52, topMargin=43,bottomMargin=46,title="SepsisShield validation study",
                            author="Israt Jahan Aunika")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)


if __name__ == "__main__":
    main()
