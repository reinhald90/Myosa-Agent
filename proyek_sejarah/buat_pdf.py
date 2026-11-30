# -*- coding: utf-8 -*-
"""Buat PDF 'Sejarah Dunia' 18 halaman dengan gambar dari Pinterest."""
import json
import os
from datetime import date

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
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
    TableStyle,
)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Sejarah_Dunia_18_Halaman.pdf")
MANIFEST = json.load(open(os.path.join(HERE, "gambar_manifest_opt.json"), encoding="utf-8"))

# Font
pdfmetrics.registerFont(TTFont("Serif", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"))
pdfmetrics.registerFont(TTFont("SerifBold", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"))
pdfmetrics.registerFont(TTFont("SerifItalic", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"))
pdfmetrics.registerFont(TTFont("Sans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("SansBold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="SerifBold", italic="SerifItalic")

INK = colors.HexColor("#1F2A44")
ACCENT = colors.HexColor("#A8623B")
GOLD = colors.HexColor("#C8A45C")
PAPER = colors.HexColor("#FAF7F0")
FAINT = colors.HexColor("#E5DECF")

ss = getSampleStyleSheet()
S = {
    "cover_kicker": ParagraphStyle("ck", fontName="SansBold", fontSize=11, leading=16,
                                   textColor=GOLD, alignment=TA_CENTER, spaceAfter=10),
    "cover_title": ParagraphStyle("ct", fontName="SerifBold", fontSize=36, leading=43,
                                  textColor=INK, alignment=TA_CENTER, spaceAfter=8),
    "cover_sub": ParagraphStyle("cs", fontName="SerifItalic", fontSize=15, leading=22,
                                textColor=ACCENT, alignment=TA_CENTER, spaceAfter=18),
    "cover_note": ParagraphStyle("cn", fontName="Sans", fontSize=9.5, leading=15,
                                 textColor=colors.HexColor("#5E6675"), alignment=TA_CENTER),
    "toc": ParagraphStyle("toc", fontName="Serif", fontSize=11, leading=17, textColor=INK),
    "h1": ParagraphStyle("h1", fontName="SerifBold", fontSize=23, leading=28, textColor=INK,
                         spaceBefore=4, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="SerifBold", fontSize=12, leading=17, textColor=ACCENT,
                         spaceBefore=10, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Serif", fontSize=10.3, leading=16.2, textColor=INK,
                           alignment=TA_JUSTIFY, firstLineIndent=18, spaceAfter=7),
    "lead": ParagraphStyle("lead", fontName="SerifItalic", fontSize=11.4, leading=18,
                           textColor=colors.HexColor("#4A5368"), alignment=TA_LEFT, spaceAfter=10),
    "quote": ParagraphStyle("q", fontName="SerifItalic", fontSize=10.2, leading=15.5,
                            textColor=colors.HexColor("#6B5237"), leftIndent=12, rightIndent=12,
                            spaceBefore=6, spaceAfter=8),
    "cap": ParagraphStyle("cap", fontName="Sans", fontSize=8, leading=11.5,
                          textColor=colors.HexColor("#6B7280"), alignment=TA_CENTER, spaceBefore=4),
    "small": ParagraphStyle("sm", fontName="Sans", fontSize=8.5, leading=13,
                            textColor=colors.HexColor("#6B7280"), alignment=TA_CENTER),
}

# Rincian halaman: 1 cover + 1 daftar isi + 14 bab + 1 glosarium + 1 penutup = 18 halaman.
BAB = [
    ("Pembukaan: Mengapa Sejarah Dunia Penting",
     ["Sejarah bukan sekadar kumpulan tanggal, melainkan jejak keputusan manusia yang masih membentuk hidup kita hari ini.",
      "Dengan melihat pola panjang peradaban, kita belajar bahwa perubahan besar hampir selalu lahir dari pertemuan antara ide, teknologi, dan kebutuhan sosial.",
      "Buku ringkas ini menyusun perjalanan itu dari jejak awal manusia hingga dunia yang saling terhubung."],
     "Bayangkan sejarah sebagai peta yang tidak pernah selesai digambar; setiap generasi menambahkan jalannya sendiri."),
    ("Awal Mula: Dari Batu ke Pertanian",
     ["Perjalanan manusia dimulai dengan alat batu, api, dan kemampuan bercerita yang mengikat kelompok kecil bersama.",
      "Revolusi pertanian sekitar 10.000 tahun lalu mengubah manusia dari pemburu-pengumpul menjadi petani menetap.",
      "Kelebihan pangan memunculkan desa, spesialisasi kerja, dan akhirnya struktur sosial yang lebih kompleks."],
     "Ketika satu komunitas mulai menanam, ia juga mulai merencanakan masa depan."),
    ("Mesopotamia: Tempat Tulisan Lahir",
     ["Di lembah Sungai Tigris dan Efrat, orang Sumeria membangun kota-kota seperti Uruk dan Ur sekitar 3500 SM.",
      "Sistem irigasi menuntut pencatatan, dan dari kebutuhan itulah aksara pakunya lahir.",
      "Kode Hammurabi kemudian menunjukkan bahwa hukum tertulis dapat menata kehidupan bersama di luar kekuasaan perorangan."],
     "Tulisan awalnya bukan untuk sastra, melainkan untuk menghitung gandum dan utang."),
    ("Mesir: Piramida dan Negara yang Abadi",
     ["Sungai Nil memberi Mesir ritme tahunan berupa banjir yang subur, sehingga negara dapat merencanakan pangan dan tenaga kerja.",
      "Piramida Giza menjadi bukti kemampuan mobilisasi sumber daya selama berabad-abad.",
      "Firaon memegang peran ganda sebagai penguasa dan simbol religious, sementara catatan hieroglif menjaga memori negara."],
     "Sebuah piramida adalah gunung buatan yang dibangun supaya seorang raja tidak pernah benar-benar hilang."),
    ("Yunani: Polis, Filsafat, dan Demokrasi",
     ["Yunani kuno terdiri dari kota-negara merdeka yang disebut polis, masing-masing dengan adat dan pemerintahannya.",
      "Athena menguji demokrasi langsung, sementara Sparta mencontohkan disiplin militer yang terpusat.",
      "Socrates, Plato, dan Aristoteles meletakkan dasar pertanyaan tentang kebenaran, keadilan, dan pemerintahan yang baik."],
     "Demokrasi tidak lahir sebagai sistem final, melainkan sebagai eksperimen terbuka yang terus diperbaiki."),
    ("Roma: Dari Republik ke Kekaisaran",
     ["Roma bermula sebagai kota kecil di Italia tengah, lalu berkembang menjadi republik yang menguasai Laut Tengah.",
      "Jalan, akueduk, dan legiun menyatukan wilayah luas sehingga perdagangan dan hukum dapat mengalir.",
      "Setelah Octavian menjadi Augustus, republik berubah menjadi kekaisaran yang bertahan berabad-abad di Barat dan lebih lama lagi di Timur."],
     "Roma tidak hanya menaklukkan wilayah; ia juga mengekspor cara membangun kota dan memerintah."),
    ("Asia Selatan dan Timur: Peradaban yang Berdampingan",
     ["Sambil Yunani dan Roma berkembang, India menyusun sistem kasta, agama Buddha, dan kemudian kerajaan Gupta yang gemilang.",
      "Di Tiongkok, dinasti Qin menyatukan wilayah melalui birokrasi, sedangkan dinasti Han membuka Jalan Sutra.",
      "Jepang dan Korea menyerap pengaruh Tiongkok sambil membentuk tradisi lokal yang khas."],
     "Sejarah dunia bukan satu garis tunggal, melainkan banyak sungai yang sesekali bertemu."),
    ("Abad Pertengahan: Kastil, Gereja, dan Feodalisme",
     ["Setelah runtuhnya Roma Barat, kekuasaan terbagi ke tuan-tuan feodal yang menguasai tanah dan petani.",
      "Gereja menjadi lembaga paling stabil di Eropa, menjaga pendidikan sekaligus memengaruhi politik.",
      "Perang Salib membuka jalur perdagangan baru dan memperkenalkan Eropa pada ilmu serta barang dari Timur."],
     "Kastil bukan sekadar tempat tinggal, melainkan janji perlindungan sekaligus alat kontrol atas wilayah."),
    ("Islam dan Jaringan Ilmu Dunia",
     ["Abad ke-7 menyaksikan lahirnya Islam di Arab, yang kemudian menyebar melalui perdagangan, dakwah, dan kekuasaan.",
      "Kota seperti Bagdad, Kairo, dan Cordova menjadi pusat penerjemahan karya Yunani dan India.",
      "Ilmuwan Muslim mengembangkan aljabar, optik, dan metode observasi yang kelak memberi makan Renaissance Eropa."],
     "Ilmu pengetahuan sering berpindah bukan lewat peperangan, melainkan lewat pedagang dan kitab yang diterjemahkan."),
    ("Renaissance: Manusia Kembali ke Tengah",
     ["Abad ke-14 sampai ke-17 menyaksikan kebangkitan seni dan pemikiran di Italia yang dipicu kekayaan kota dagang.",
      "Leonardo da Vinci, Michelangelo, dan Raphael memadukan observasi alam dengan teknik perspektif.",
      "Humanisme menggeser perhatian dari skolastik menuju potensi manusia, bahasa, dan pengalaman langsung."],
     "Renaissance mengajarkan bahwa melihat dengan saksama adalah bentuk keberanian intelektual."),
    ("Revolusi Industri: Mesin Mengubah Waktu",
     ["Mesin uap, tenun mekanis, dan tambang batu bara mengubah Eropa menjadi wilayah pabrik dan kota padat.",
      "Produksi massal menurunkan harga barang, tetapi juga memunculkan tenaga kerja anak, urbanisasi cepat, dan kesenjangan baru.",
      "Revolusi ini menyebar ke seluruh dunia dan menentukan ulang hubungan antara modal, tenaga kerja, dan negara."],
     "Sejak mesin berdenyut, ukuran kemajuan mulai dihitung dalam jam kerja dan ton produksi."),
    ("Revolusi Politik dan Lahirnya Negara Modern",
     ["Revolusi Amerika dan Prancis mengangkat gagasan hak, wakil rakyat, dan kedaulatan yang berasal dari rakyat.",
      "Abad ke-19 melihat nasionalisme, reformasi, dan pergerakan buruh yang menuntut bagian dari hasil industrialisasi.",
      "Sistem negara-bangun menjadi kerangka politik utama dunia modern, dengan birokrasi, pajak, dan warga negara."],
     "Kedaulatan rakyat berubah dari ide radikal menjadi bahasa resmi pemerintahan."),
    ("Imperialisme, Perang, dan Dunia yang Saling Terikat",
     ["Perebutan koloni menyebarkan pengaruh Eropa ke Afrika, Asia, dan Amerika, sering kali disertai kekerasan dan ekstraksi sumber daya.",
      "Perang Dunia I dan II menghancurkan keyakinan bahwa kemajuan teknologi selalu membawa damai.",
      "Liga Bangsa dan kemudian Perserikatan Bangsa-Bangsa lahir dari harapan agar konflik bisa dicegah lewat kerja sama."],
     "Dunia menjadi kecil bukan hanya karena kapal dan kabel, tetapi karena penderitaan satu benua ikut dirasakan benua lain."),
    ("Era Kontemporer: Informasi, Globalisasi, dan Masa Depan",
     ["Pasca-1945, teknologi komunikasi mempercepat pertukaran budaya, modal, dan gagasan lintas batas.",
      "Kesadaran akan hak sipil, lingkungan, dan kesetaraan mengubah tuntutan generations baru terhadap negara dan pasar.",
      "Sejarah hari ini ditulis serentak oleh arsip digital, suara lokal, dan keputusan kolektif yang masih berlangsung."],
     "Masa depan bukan milik yang paling kuat saja, melainkan milik yang mampu belajar dari jejaknya."),
]

GLOSARIUM = [
    ("Polis", "Kota-negara Yunani kuno yang mandiri secara politik dan militer."),
    ("Feodalisme", "Sistem yang memusatkan kepemilikan tanah pada tuan feodal dan mengikat petani ke wilayahnya."),
    ("Humanisme", "Pemikiran Renaissance yang menempatkan manusia, bahasa, dan pengalaman langsung sebagai pusat kajian."),
    ("Imperialisme", "Kebijakan memperluas kekuasaan suatu negara atas wilayah atau bangsa lain."),
    ("Revolusi", "Perubahan besar dan cepat dalam struktur politik, ekonomi, atau sosial."),
    ("Globalisasi", "Proses saling terhubungnya ekonomi, budaya, dan informasi antarnegara."),
]


def cover_page(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(PAPER)
    canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    canvas.setFillColor(INK)
    canvas.rect(0, A4[1] - 12 * mm, A4[0], 12 * mm, stroke=0, fill=1)
    canvas.setFillColor(ACCENT)
    canvas.rect(0, 0, A4[0], 8 * mm, stroke=0, fill=1)
    canvas.setStrokeColor(FAINT)
    canvas.setLineWidth(1)
    canvas.rect(18 * mm, 20 * mm, A4[0] - 36 * mm, A4[1] - 40 * mm, stroke=1, fill=0)
    canvas.restoreState()


def inner_page(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(PAPER)
    canvas.rect(0, 0, w, h, stroke=0, fill=1)
    canvas.setFillColor(INK)
    canvas.setFont("Sans", 7.5)
    canvas.drawString(20 * mm, h - 14 * mm, "SEJARAH DUNIA  •  Perjalanan Peradaban Manusia")
    canvas.drawRightString(w - 20 * mm, h - 14 * mm, "Edisi Ringkas 2026")
    canvas.setStrokeColor(FAINT)
    canvas.line(20 * mm, h - 16 * mm, w - 20 * mm, h - 16 * mm)
    canvas.line(20 * mm, 16 * mm, w - 20 * mm, 16 * mm)
    canvas.setFont("Sans", 8)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawString(20 * mm, 11 * mm, "Disusun dari sumber gambar Pinterest")
    canvas.drawCentredString(w / 2, 11 * mm, "Halaman %d" % doc.page)
    canvas.drawRightString(w - 20 * mm, 11 * mm, "18 halaman")
    canvas.restoreState()


def make_image(path, max_w=138 * mm, max_h=76 * mm):
    im = Image.open(path)
    iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    return RLImage(path, width=iw * scale, height=ih * scale)


def sejarah_image(idx):
    item = MANIFEST[idx]
    img = make_image(os.path.join(HERE, item["file"]))
    caption = "Ilustrasi: %s — sumber Pinterest (%s)" % (item["judul"] or "arsip visual", item["pin"])
    return KeepTogether([img, Paragraph(caption[:190], S["cap"])])


story = []

# 1 — Cover
story.append(Spacer(1, 22 * mm))
story.append(Paragraph("ARSIP PERADABAN · EDISI BERILUSTRASI", S["cover_kicker"]))
story.append(Paragraph("Sejarah Dunia", S["cover_title"]))
story.append(Paragraph("Perjalanan Peradaban Manusia dari Batu ke Informasi", S["cover_sub"]))
story.append(Spacer(1, 4 * mm))
story.append(make_image(os.path.join(HERE, MANIFEST[17]["file"]), 100 * mm, 82 * mm))
story.append(Spacer(1, 6 * mm))
story.append(Paragraph(
    "Delapan belas halaman ringkasan sejarah dunia, disusun kronologis dengan ilustrasi "
    "yang diambil dari Pinterest. Diterbitkan pada %s." % date.today().strftime("%d %B %Y"),
    S["cover_note"]))
story.append(NextPageTemplate("inner"))
story.append(PageBreak())

# 2 — Daftar isi
story.append(Paragraph("Daftar Isi", S["h1"]))
story.append(Paragraph("Susunan bab mengikuti urutan waktu, dari jejak awal manusia hingga era kontemporer.", S["lead"]))
toc_rows = []
for i, (title, _par, _q) in enumerate(BAB, start=1):
    toc_rows.append([Paragraph("%02d" % i, S["toc"]), Paragraph(title, S["toc"]), Paragraph(str(i + 2), S["toc"])])
toc_rows.append([Paragraph("G", S["toc"]), Paragraph("Glosarium", S["toc"]), Paragraph("17", S["toc"])])
toc_rows.append([Paragraph("P", S["toc"]), Paragraph("Penutup", S["toc"]), Paragraph("18", S["toc"])])
t = Table(toc_rows, colWidths=[12 * mm, 116 * mm, 20 * mm], hAlign="LEFT")
t.setStyle(TableStyle([
    ("FONTNAME", (0, 0), (-1, -1), "Serif"),
    ("FONTSIZE", (0, 0), (-1, -1), 10),
    ("TEXTCOLOR", (0, 0), (-1, -1), INK),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("LINEBELOW", (0, 0), (-1, -1), 0.4, FAINT),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ("TOPPADDING", (0, 0), (-1, -1), 5),
    ("ALIGN", (2, 0), (2, -1), "RIGHT"),
]))
story.append(t)
story.append(PageBreak())

# 3–17 — 15 bab, satu halaman setiap bab
for i, (title, paras, quote) in enumerate(BAB):
    idx = i % len(MANIFEST)
    parts = [Paragraph("BAB %02d" % (i + 1), S["small"]),
             Paragraph(title, S["h1"]),
             sejarah_image(idx)]
    for p in paras:
        parts.append(Paragraph(p, S["body"]))
    parts.append(Paragraph("“" + quote + "”", S["quote"]))
    story.append(KeepTogether(parts[:3]))
    story.extend(parts[3:])
    story.append(PageBreak())

# 17 — Glosarium
story.append(Paragraph("Glosarium", S["h1"]))
story.append(Paragraph("Istilah yang sering muncul dalam perjalanan sejarah dunia.", S["lead"]))
grows = [[Paragraph("<b>Istilah</b>", S["h2"]), Paragraph("<b>Arti singkat</b>", S["h2"])]]
for k, v in GLOSARIUM:
    grows.append([Paragraph(k, S["body"]), Paragraph(v, S["body"])])
gt = Table(grows, colWidths=[38 * mm, 110 * mm], hAlign="LEFT")
gt.setStyle(TableStyle([
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("LINEBELOW", (0, 0), (-1, -1), 0.4, FAINT),
    ("TOPPADDING", (0, 0), (-1, -1), 6),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
]))
story.append(gt)
story.append(Spacer(1, 8 * mm))
story.append(sejarah_image(16))
story.append(PageBreak())

# 18 — Penutup
story.append(Paragraph("Penutup", S["h1"]))
story.append(Paragraph(
    "Sejarah dunia adalah rangkaian percobaan manusia untuk hidup bersama dalam skala yang terus membesar. "
    "Dari alat batu hingga jaringan digital, setiap tahapan meninggalkan dua warisan sekaligus: "
    "kemampuan untuk menciptakan dan tanggung jawab untuk merawat.", S["body"]))
story.append(Paragraph(
    "Membaca sejarah dengan jujur berarti mengakui kejayaan sekaligus luka. Piramida, katedral, pabrik, "
    "dan arsip digital semuanya adalah hasil pilihan manusia. Pilihan itulah yang masih kita warisi hari ini.", S["body"]))
story.append(Paragraph(
    "Semoga ringkasan delapan belas halaman ini menjadi pintu masuk, bukan titik akhir. "
    "Perjalanan berikutnya ditulis oleh keputusan-keputusan kecil yang kita ambil setiap hari.", S["body"]))
story.append(Spacer(1, 6 * mm))
story.append(sejarah_image(15))
story.append(Spacer(1, 10 * mm))
note = Table([[Paragraph("Sumber ilustrasi: hasil pencarian Pinterest pada %s. Naskah disusun ulang sebagai ringkasan edukatif." % date.today().strftime("%d %B %Y"), S["small"])]], colWidths=[148 * mm])
note.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, FAINT), ("BACKGROUND", (0, 0), (-1, -1), PAPER), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
story.append(note)


class Doc(BaseDocTemplate):
    pass


doc = Doc(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
          topMargin=22 * mm, bottomMargin=20 * mm, title="Sejarah Dunia",
          author="Myosa", subject="Ringkasan sejarah dunia berilustrasi")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
doc.addPageTemplates([
    PageTemplate(id="cover", frames=[frame], onPage=cover_page),
    PageTemplate(id="inner", frames=[frame], onPage=inner_page),
])
doc.build(story)
print("PDF dibuat:", OUT)
