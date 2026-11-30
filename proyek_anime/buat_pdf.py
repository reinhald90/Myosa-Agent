# -*- coding: utf-8 -*-
"""Bangun PDF 'Sejarah Anime' dengan tata letak rata kiri, kanan, dan tengah."""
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
    BaseDocTemplate,
    Frame,
    Image as RLImage,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
)


from naskah_a import BAB_A
from naskah_b import BAB_B

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Sejarah_Anime.pdf")
MAN = json.load(open(os.path.join(HERE, "gambar_manifest.json"), encoding="utf-8"))
BAB = BAB_A + BAB_B

pdfmetrics.registerFont(TTFont("Serif", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"))
pdfmetrics.registerFont(TTFont("SerifBold", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"))
pdfmetrics.registerFont(TTFont("SerifItalic", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"))
pdfmetrics.registerFont(TTFont("Sans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("SansBold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="SerifBold", italic="SerifItalic")

INK = colors.HexColor("#16213A")
ACCENT = colors.HexColor("#B85C7A")
BLUE = colors.HexColor("#2F4A78")
PAPER = colors.HexColor("#FBF9F6")
RULE = colors.HexColor("#DFD8CC")
MUTED = colors.HexColor("#5C6478")

W, H = A4
LM = RM = 20 * mm
TM = 22 * mm
BM = 20 * mm

S = {
    "kicker": ParagraphStyle("k", fontName="SansBold", fontSize=8, leading=11,
                             textColor=ACCENT, alignment=TA_LEFT, spaceAfter=4),
    "h1": ParagraphStyle("h1", fontName="SerifBold", fontSize=20, leading=25,
                         textColor=INK, alignment=TA_LEFT, spaceAfter=6),
    "epi": ParagraphStyle("epi", fontName="SerifItalic", fontSize=10.5, leading=16,
                          textColor=BLUE, alignment=TA_CENTER, spaceBefore=2, spaceAfter=8),
    "body": ParagraphStyle("body", fontName="Serif", fontSize=10, leading=15.4,
                           textColor=INK, alignment=TA_JUSTIFY, spaceAfter=7,
                           firstLineIndent=16),
    "bodyL": ParagraphStyle("bodyL", fontName="Serif", fontSize=10, leading=15.4,
                            textColor=INK, alignment=TA_LEFT, spaceAfter=7),
    "side": ParagraphStyle("side", fontName="Sans", fontSize=8.4, leading=12.6,
                           textColor=colors.HexColor("#7A4A5C"), alignment=TA_RIGHT),
    "cap": ParagraphStyle("cap", fontName="Sans", fontSize=7.8, leading=11,
                          textColor=MUTED, alignment=TA_CENTER, spaceBefore=3),
    "smallL": ParagraphStyle("sl", fontName="Sans", fontSize=8.6, leading=13,
                             textColor=MUTED, alignment=TA_LEFT),
    "demoC": ParagraphStyle("dc", fontName="SerifBold", fontSize=13, leading=19,
                            textColor=BLUE, alignment=TA_CENTER),
    "tocH": ParagraphStyle("tocH", fontName="SerifBold", fontSize=22, leading=27,
                           textColor=INK, spaceAfter=10),
    "toc1": ParagraphStyle("toc1", fontName="Serif", fontSize=9.8, leading=17, textColor=INK),
    "coverT": ParagraphStyle("ct", fontName="SerifBold", fontSize=40, leading=47,
                             textColor=INK, alignment=TA_CENTER),
    "coverS": ParagraphStyle("cs", fontName="SerifItalic", fontSize=13, leading=20,
                             textColor=ACCENT, alignment=TA_CENTER),
    "coverK": ParagraphStyle("ck", fontName="SansBold", fontSize=9, leading=13,
                             textColor=MUTED, alignment=TA_CENTER),
    "coverN": ParagraphStyle("cn", fontName="Sans", fontSize=8.6, leading=14,
                             textColor=MUTED, alignment=TA_CENTER),
}


def bg(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(PAPER)
    canvas.rect(0, 0, W, H, stroke=0, fill=1)
    canvas.restoreState()


def cover_bg(canvas, doc):
    bg(canvas, doc)
    canvas.saveState()
    canvas.setFillColor(INK)
    canvas.rect(0, H - 10 * mm, W, 10 * mm, stroke=0, fill=1)
    canvas.setFillColor(ACCENT)
    canvas.rect(0, 0, W, 7 * mm, stroke=0, fill=1)
    canvas.setStrokeColor(RULE)
    canvas.rect(16 * mm, 18 * mm, W - 32 * mm, H - 36 * mm, stroke=1, fill=0)
    canvas.restoreState()


def inner_bg(canvas, doc):
    bg(canvas, doc)
    canvas.saveState()
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.6)
    canvas.line(LM, H - 15 * mm, W - RM, H - 15 * mm)
    canvas.setFont("Sans", 7.2)
    canvas.setFillColor(MUTED)
    canvas.drawString(LM, H - 12.6 * mm, "SEJARAH ANIME  ·  Dari Eksperimen Seluloid ke Era Streaming")
    canvas.drawRightString(W - RM, H - 12.6 * mm, "Edisi Ilustrasi 2026")
    canvas.line(LM, 15 * mm, W - RM, 15 * mm)
    canvas.drawString(LM, 11 * mm, "Ilustrasi: arsip Pinterest")
    canvas.drawCentredString(W / 2, 11 * mm, "— %d —" % doc.page)
    canvas.drawRightString(W - RM, 11 * mm, "Sejarah Anime")
    canvas.restoreState()


def img(idx, max_w=120 * mm, max_h=70 * mm):
    it = MAN[idx % len(MAN)]
    p = os.path.join(HERE, it["file"])
    im = Image.open(p)
    iw, ih = im.size
    sc = min(max_w / iw, max_h / ih)
    return RLImage(p, width=iw * sc, height=ih * sc)


def figure(idx, max_w=120 * mm, max_h=70 * mm, align="LEFT"):
    cap = "Ilustrasi %02d — %s · Pinterest" % (idx % len(MAN) + 1, (MAN[idx % len(MAN)]["judul"] or "arsip visual")[:78])
    t = Table([[img(idx, max_w, max_h)], [Paragraph(cap, S["cap"])]], colWidths=[max_w + 4])
    t.setStyle([("ALIGN", (0, 0), (-1, -1), align), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0)])
    return t


def sidenote(text):
    p = Paragraph(text, S["side"])
    t = Table([[p]], colWidths=[78 * mm])
    t.setStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3E9EC")),
        ("LINEBEFORE", (0, 0), (0, -1), 2.2, ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
    ])
    return Table([[t]], colWidths=[W - LM - RM], style=[("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                                                       ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                                       ("RIGHTPADDING", (0, 0), (-1, -1), 0)])


class Doc(BaseDocTemplate):
    pass


story = []

# ---------- COVER ----------
story.append(NextPageTemplate("cover"))
story.append(Spacer(1, 30 * mm))
story.append(Paragraph("ARSIP VISUAL · SEJARAH MEDIA", S["coverK"]))
story.append(Spacer(1, 6 * mm))
story.append(Paragraph("Sejarah Anime", S["coverT"]))
story.append(Paragraph("Dari Eksperimen Seluloid 1917<br/>hingga Industri Streaming Global", S["coverS"]))
story.append(Spacer(1, 10 * mm))
story.append(figure(0, 108 * mm, 92 * mm, "CENTER"))
story.append(Spacer(1, 8 * mm))
story.append(Paragraph("22 bab · kronologi lengkap · ilustrasi dari Pinterest<br/>Disusun %s" % date.today().strftime("%d %B %Y"), S["coverN"]))
story.append(NextPageTemplate("inner"))
story.append(PageBreak())

# ---------- PANDUAN TATA LETAK ----------
story.append(Paragraph("Catatan Tata Letak", S["tocH"]))
story.append(Paragraph("Dokumen ini memakai tiga perataan teks yang berbeda. Bagian berikut memperlihatkan ketiganya secara langsung.", S["smallL"]))
story.append(Spacer(1, 6 * mm))

box = Table([[Paragraph("RATA KIRI — teks dimulai dari margin kiri dan berakhir tidak beraturan di kanan. "
                        "Dipakai untuk judul bab, keterangan gambar, dan paragraf pembuka yang ingin terasa tegas.", S["bodyL"])]],
            colWidths=[W - LM - RM])
box.setStyle([("BOX", (0, 0), (-1, -1), 0.8, RULE), ("LEFTPADDING", (0, 0), (-1, -1), 10),
              ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8),
              ("BOTTOMPADDING", (0, 0), (-1, -1), 8)])
story.append(box)
story.append(Spacer(1, 4 * mm))

box2 = Table([[Paragraph("RATA TENGAH — baris diletakkan seimbang di antara dua margin. Dipakai untuk epigraf bab, "
                         "judul besar, dan keterangan gambar agar terasa khidmat.", S["demoC"])]],
             colWidths=[W - LM - RM])
box2.setStyle([("BOX", (0, 0), (-1, -1), 0.8, RULE), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4F6FA")),
               ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)])
story.append(box2)
story.append(Spacer(1, 4 * mm))

box3 = Table([[Paragraph("RATA KANAN — teks menempel pada margin kanan. Dipakai untuk catatan pinggir, "
                         "penanda waktu, dan keterangan tambahan yang ingin terpisah dari alur utama.",
                         S["side"])]], colWidths=[W - LM - RM])
box3.setStyle([("BOX", (0, 0), (-1, -1), 0.8, RULE), ("LEFTPADDING", (0, 0), (-1, -1), 10),
               ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8),
               ("BOTTOMPADDING", (0, 0), (-1, -1), 8)])
story.append(box3)
story.append(Spacer(1, 4 * mm))

box4 = Table([[Paragraph("RATA KANAN-KIRI (justify) — kedua tepi rata, dengan jarak antarkata yang disesuaikan. "
                         "Dipakai untuk isi paragraf utama supaya halaman terlihat rapi dan padat. Perataan ini "
                         "adalah yang paling banyak dipakai dalam buku ini karena memberi kesan formal tanpa "
                         "menghilangkan keterbacaan pada kolom selebar halaman A4.", S["body"])]],
             colWidths=[W - LM - RM])
box4.setStyle([("BOX", (0, 0), (-1, -1), 0.8, RULE), ("LEFTPADDING", (0, 0), (-1, -1), 10),
               ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8),
               ("BOTTOMPADDING", (0, 0), (-1, -1), 8)])
story.append(box4)
story.append(Spacer(1, 6 * mm))
story.append(figure(1, 96 * mm, 62 * mm, "CENTER"))
story.append(PageBreak())

# ---------- DAFTAR ISI ----------
story.append(Paragraph("Daftar Isi", S["tocH"]))
story.append(Paragraph("Kronologi disusun dari akar budaya Jepang hingga industri streaming hari ini.", S["smallL"]))
story.append(Spacer(1, 5 * mm))
rows = [[Paragraph("<b>Bab</b>", S["toc1"]), Paragraph("<b>Judul</b>", S["toc1"]), Paragraph("<b>Hal.</b>", S["toc1"])]]
for i, bab in enumerate(BAB):
    rows.append([
        Paragraph("%02d" % (i + 1), S["toc1"]),
        Paragraph(bab["judul"], S["toc1"]),
        Paragraph(str(i + 4), S["toc1"]),
    ])
tt = Table(rows, colWidths=[14 * mm, 130 * mm, 16 * mm], hAlign="LEFT")
tt.setStyle([
    ("FONTNAME", (0, 0), (-1, -1), "Serif"),
    ("FONTSIZE", (0, 0), (-1, -1), 9.8),
    ("TEXTCOLOR", (0, 0), (-1, -1), INK),
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F0E9EC")),
    ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("ALIGN", (2, 0), (2, -1), "RIGHT"),
    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
])
story.append(tt)
story.append(PageBreak())

# ---------- BAB ----------
for i, bab in enumerate(BAB):
    kick = Paragraph(bab["kicker"], S["kicker"])
    h = Paragraph(bab["judul"], S["h1"])
    h._tocText = "%02d  %s" % (i + 1, bab["judul"])
    head = KeepTogether([kick, h, Paragraph("— " + bab["quote"] + " —", S["epi"])])
    story.append(head)
    story.append(figure(i + 2, 112 * mm, 66 * mm, "LEFT" if i % 2 == 0 else "RIGHT"))
    story.append(Spacer(1, 3 * mm))
    for align, text in bab["paras"]:
        story.append(Paragraph(text, S["body"] if align == "justify" else S["bodyL"]))
    story.append(Spacer(1, 2 * mm))
    story.append(sidenote(bab["note"]))
    if i < len(BAB) - 1:
        story.append(PageBreak())

doc = Doc(OUT, pagesize=A4, leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM,
          title="Sejarah Anime", author="Myosa", subject="Sejarah anime berilustrasi")
frame = Frame(LM, BM, W - LM - RM, H - TM - BM, id="f")
doc.addPageTemplates([
    PageTemplate(id="cover", frames=[frame], onPage=cover_bg),
    PageTemplate(id="inner", frames=[frame], onPage=inner_bg),
])
doc.build(story)
print("PDF:", OUT, "halaman:", doc.page)
