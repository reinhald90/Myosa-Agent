# -*- coding: utf-8 -*-
"""Bangun ulang PDF Sejarah Anime: desain rapi + gambar per judul + Snape."""
import json
import os
from datetime import date

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image as RLImage, KeepTogether, NextPageTemplate,
    PageBreak, PageTemplate, Paragraph, Spacer, Table,
)

from naskah_a import BAB_A
from naskah_b import BAB_B
from peta_judul import JUDUL, file_for, snap_files

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Sejarah_Anime_Rapi.pdf")
BAB = BAB_A + BAB_B

pdfmetrics.registerFont(TTFont("Serif", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"))
pdfmetrics.registerFont(TTFont("SerifBold", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"))
pdfmetrics.registerFont(TTFont("SerifItalic", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"))
pdfmetrics.registerFont(TTFont("Sans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("SansBold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="SerifBold", italic="SerifItalic")

INK = colors.HexColor("#17213A")
ACCENT = colors.HexColor("#C05C75")
BLUE = colors.HexColor("#2F4A78")
PAPER = colors.HexColor("#FCFAF7")
RULE = colors.HexColor("#E2DBD1")
MUTED = colors.HexColor("#626A7B")
SOFT = colors.HexColor("#F3EFF0")

W, H = A4
LM = RM = 18 * mm
TM = 20 * mm
BM = 18 * mm
CW = W - LM - RM


def st(name, **kw):
    base = dict(fontName="Serif", fontSize=10, leading=15, textColor=INK)
    base.update(kw)
    return ParagraphStyle(name, **base)


S = {
    "coverT": st("ct", fontName="SerifBold", fontSize=38, leading=46, alignment=TA_CENTER),
    "coverS": st("cs", fontName="SerifItalic", fontSize=13, leading=20, textColor=ACCENT, alignment=TA_CENTER),
    "coverK": st("ck", fontName="SansBold", fontSize=8.5, leading=12, textColor=MUTED, alignment=TA_CENTER),
    "coverN": st("cn", fontName="Sans", fontSize=8.5, leading=14, textColor=MUTED, alignment=TA_CENTER),
    "h1": st("h1", fontName="SerifBold", fontSize=19, leading=24, spaceAfter=5),
    "h2": st("h2", fontName="SerifBold", fontSize=14, leading=19, textColor=INK, spaceAfter=6),
    "kicker": st("k", fontName="SansBold", fontSize=7.8, leading=10, textColor=ACCENT, spaceAfter=3),
    "body": st("body", fontSize=9.6, leading=14.4, alignment=TA_JUSTIFY, firstLineIndent=15, spaceAfter=6),
    "bodyL": st("bodyL", fontSize=9.6, leading=14.4, alignment=TA_LEFT, spaceAfter=6),
    "epi": st("epi", fontName="SerifItalic", fontSize=9.6, leading=14, textColor=BLUE, alignment=TA_CENTER, spaceAfter=4),
    "side": st("side", fontName="Sans", fontSize=7.8, leading=11.5, textColor=colors.HexColor("#794A5B"), alignment=TA_RIGHT),
    "cap": st("cap", fontName="Sans", fontSize=7, leading=9.5, textColor=MUTED, alignment=TA_CENTER, spaceBefore=3),
    "small": st("sm", fontName="Sans", fontSize=8.4, leading=12.5, textColor=MUTED),
    "label": st("lb", fontName="SansBold", fontSize=8, leading=11, textColor=BLUE, alignment=TA_CENTER),
    "tocH": st("th", fontName="SerifBold", fontSize=21, leading=26, spaceAfter=8),
    "toc": st("toc", fontSize=9.2, leading=13.5),
    "tocHdr": st("thd", fontName="SansBold", fontSize=8.5, leading=11, textColor=INK),
}


def paint(canvas, doc, cover=False):
    canvas.saveState()
    canvas.setFillColor(PAPER)
    canvas.rect(0, 0, W, H, stroke=0, fill=1)
    if cover:
        canvas.setFillColor(INK)
        canvas.rect(0, H - 9 * mm, W, 9 * mm, stroke=0, fill=1)
        canvas.setFillColor(ACCENT)
        canvas.rect(0, 0, W, 6 * mm, stroke=0, fill=1)
        canvas.setStrokeColor(RULE)
        canvas.rect(14 * mm, 16 * mm, W - 28 * mm, H - 34 * mm, stroke=1, fill=0)
    else:
        canvas.setStrokeColor(RULE)
        canvas.line(LM, H - 13 * mm, W - RM, H - 13 * mm)
        canvas.setFont("Sans", 6.8)
        canvas.setFillColor(MUTED)
        canvas.drawString(LM, H - 10.8 * mm, "SEJARAH ANIME  ·  EDISI RAPI BERILUSTRASI")
        canvas.drawRightString(W - RM, H - 10.8 * mm, date.today().strftime("%B %Y"))
        canvas.line(LM, 13 * mm, W - RM, 13 * mm)
        canvas.drawString(LM, 9.5 * mm, "Ilustrasi: Pinterest")
        canvas.drawCentredString(W / 2, 9.5 * mm, "— %d —" % doc.page)
        canvas.drawRightString(W - RM, 9.5 * mm, "Sejarah Anime")
    canvas.restoreState()


def cover(canvas, doc):
    paint(canvas, doc, True)


def inner(canvas, doc):
    paint(canvas, doc, False)


def picture(path, max_w, max_h):
    im = Image.open(path)
    iw, ih = im.size
    sc = min(max_w / iw, max_h / ih)
    return RLImage(path, width=iw * sc, height=ih * sc)


def card(path, title, max_w=42 * mm, max_h=32 * mm):
    """Kartu gambar + label. Lebar mengikuti kolom induk, tidak memakai CW."""
    pic = picture(path, max_w, max_h)
    inner_tbl = Table([[pic], [Paragraph(title, S["label"])]], colWidths=[max_w + 2 * mm],
                      style=[("ALIGN", (0, 0), (-1, -1), "CENTER"),
                             ("TOPPADDING", (0, 0), (-1, -1), 0),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0)])
    return inner_tbl


def note_box(text):
    p = Paragraph(text, S["side"])
    t = Table([[p]], colWidths=[70 * mm], style=[
        ("BACKGROUND", (0, 0), (-1, -1), SOFT),
        ("LINEBEFORE", (0, 0), (0, -1), 2, ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5)])
    return Table([[t]], colWidths=[CW], style=[("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)])


story = []

# --- 1 COVER ---
story.append(NextPageTemplate("cover"))
story.append(Spacer(1, 22 * mm))
story.append(Paragraph("EDISI RAPI · 22 BAB · BERILUSTRASI", S["coverK"]))
story.append(Spacer(1, 5 * mm))
story.append(Paragraph("Sejarah Anime", S["coverT"]))
story.append(Paragraph("Dari Eksperimen Seluloid ke Industri Streaming", S["coverS"]))
story.append(Spacer(1, 8 * mm))
snap = snap_files()
if snap:
    pic = picture(snap[0], 88 * mm, 78 * mm)
else:
    pic = picture(file_for("kira1988film"), 88 * mm, 78 * mm)
story.append(Table([[pic]], colWidths=[CW], style=[("ALIGN", (0, 0), (-1, -1), "CENTER")]))
story.append(Spacer(1, 6 * mm))
story.append(Paragraph("Ilustrasi sampul: Severus Snape · Sumber: Pinterest<br/>Disusun %s" % date.today().strftime("%d %B %Y"), S["coverN"]))
story.append(NextPageTemplate("inner"))
story.append(PageBreak())

# --- 2 PANDUAN PERATAAN ---
story.append(Paragraph("Panduan Tata Letak", S["h2"]))
story.append(Paragraph("Empat gaya perataan dipakai secara konsisten di seluruh dokumen. Contoh di bawah menunjukkan masing-masing secara langsung.", S["small"]))
story.append(Spacer(1, 4 * mm))

demo = [
    ("RATA KIRI", "Teks dimulai tepat di margin kiri dan berakhir bebas di kanan. Dipakai untuk judul dan keterangan.", S["bodyL"], 0),
    ("RATA TENGAH", "Baris seimbang antara kedua margin. Dipakai untuk epigraf dan label gambar.", S["epi"], 1),
    ("RATA KANAN", "Teks menempel di margin kanan. Dipakai untuk catatan pinggir setiap bab.", S["side"], 2),
    ("RATA KANAN-KIRI", "Kedua tepi rata. Dipakai untuk seluruh paragraf isi agar halaman tampil rapi.", S["body"], 3),
]
for label, text, sty, kind in demo:
    demo_tbl = Table([[Paragraph("<b>%s</b> — %s" % (label, text), sty)]], colWidths=[CW])
    demo_tbl.setStyle([("BOX", (0, 0), (-1, -1), 0.6, RULE),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6)])
    story.append(demo_tbl)
    story.append(Spacer(1, 3 * mm))
story.append(PageBreak())

# --- 3 DAFTAR ISI ---
story.append(Paragraph("Daftar Isi", S["tocH"]))
rows = [[Paragraph("No", S["tocHdr"]), Paragraph("Judul Bab", S["tocHdr"]), Paragraph("Hal", S["tocHdr"])]]
for i, b in enumerate(BAB, 1):
    rows.append([Paragraph("%02d" % i, S["toc"]), Paragraph(b["judul"], S["toc"]), Paragraph(str(i + 3), S["toc"])])
rows.append([Paragraph("G", S["toc"]), Paragraph("Galeri Judul Anime (4 halaman)", S["toc"]), Paragraph("26", S["toc"])])
rows.append([Paragraph("S", S["toc"]), Paragraph("Ilustrasi Severus Snape", S["toc"]), Paragraph("30", S["toc"])])
tt = Table(rows, colWidths=[12 * mm, 145 * mm, 15 * mm], hAlign="LEFT")
tt.setStyle([("BACKGROUND", (0, 0), (-1, 0), SOFT),
             ("LINEBELOW", (0, 0), (-1, -1), 0.35, RULE),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("ALIGN", (2, 0), (2, -1), "RIGHT"),
             ("TOPPADDING", (0, 0), (-1, -1), 3),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 3)])
story.append(tt)
story.append(PageBreak())

# --- 4-25 BAB SATU HALAMAN ---
for i, b in enumerate(BAB):
    head = KeepTogether([
        Paragraph(b["kicker"], S["kicker"]),
        Paragraph(b["judul"], S["h1"]),
        Paragraph("“" + b["quote"] + "”", S["epi"]),
    ])
    story.append(head)
    story.append(Spacer(1, 2 * mm))
    for align, text in b["paras"]:
        story.append(Paragraph(text, S["body"] if align == "justify" else S["bodyL"]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(note_box(b["note"]))
    if i < len(BAB) - 1:
        story.append(PageBreak())

# --- 26+ GALERI JUDUL (3 per baris x 3 baris per halaman, rapi) ---
story.append(PageBreak())
per_page = 6
for page_no, start in enumerate(range(0, len(JUDUL), per_page)):
    if page_no > 0:
        story.append(PageBreak())
    story.append(Paragraph("Galeri Judul Anime yang Disebut", S["h2"]))
    story.append(Paragraph("Halaman %d · setiap judul yang muncul di naskah mendapat satu ilustrasi dari Pinterest." % (page_no + 1), S["small"]))
    story.append(Spacer(1, 3 * mm))
    chunk = JUDUL[start:start + per_page]
    cards = []
    for n, (hal, nama, slug) in enumerate(chunk, start=start + 1):
        f = file_for(slug)
        if f:
            cards.append(card(f, "%02d. %s · hlm %d" % (n, nama, hal), 42 * mm, 32 * mm))
    while len(cards) < per_page:
        cards.append("")
    grid = Table([[cards[r * 2 + c] for c in range(2)] for r in range(3)],
                 colWidths=[CW / 2, CW / 2], rowHeights=[42 * mm, 42 * mm, 42 * mm])
    grid.setStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                   ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                   ("LEFTPADDING", (0, 0), (-1, -1), 1),
                   ("RIGHTPADDING", (0, 0), (-1, -1), 1),
                   ("TOPPADDING", (0, 0), (-1, -1), 2),
                   ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                   ("BOX", (0, 0), (-1, -1), 0.4, RULE)])
    story.append(grid)

# --- 27 SNAPE ---
story.append(PageBreak())
story.append(Paragraph("Ilustrasi Tambahan: Severus Snape", S["h2"]))
story.append(Paragraph("Tokoh fiksi dari dunia Harry Potter ini diminta sebagai tambahan desain. Ia tidak termasuk sejarah anime, "
                       "melainkan merupakan elemen visual tambahan sesuai permintaan.", S["body"]))
story.append(Spacer(1, 3 * mm))
for f in snap_files()[:2]:
    story.append(Table([[card(f, "Severus Snape · Pinterest", 95 * mm, 78 * mm)]],
                       colWidths=[CW], style=[("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    story.append(Spacer(1, 3 * mm))
story.append(Paragraph("Catatan: ilustrasi ini tidak berkaitan dengan kronologi anime; disertakan sebagai permintaan desain tambahan.", S["small"]))

doc = Doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=LM, rightMargin=RM,
                            topMargin=TM, bottomMargin=BM, title="Sejarah Anime — Edisi Rapi",
                            author="Myosa", subject="Sejarah anime berilustrasi")
frame = Frame(LM, BM, CW, H - TM - BM, id="f")
doc.addPageTemplates([PageTemplate(id="cover", frames=[frame], onPage=cover),
                      PageTemplate(id="inner", frames=[frame], onPage=inner)])
doc.build(story)
print("PDF:", OUT, "halaman:", doc.page)
