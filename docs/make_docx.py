"""HISOBOT.md -> HISOBOT.docx (python-docx). Ishga tushirish: python docs/make_docx.py"""
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "HISOBOT.md")
OUT = os.path.join(HERE, "HISOBOT.docx")
REPO = "https://github.com/Bbbbbbnot/dars-jadvali-8"
APP = "https://jadval-monolith.onrender.com"
FONT = "Times New Roman"
MONO = "Consolas"
BLUE = RGBColor(0x1F, 0x4E, 0x99)
DIAGRAMS = ["er-diagramma", "cicd-pipeline", "arxitektura-oldin", "arxitektura-keyin"]
DIAGRAM_TITLES = ["Ma’lumotlar bazasi ER-diagrammasi", "CI/CD pipeline sxemasi",
                  "Arxitektura: modernizatsiyadan oldin (monolit)",
                  "Arxitektura: modernizatsiyadan keyin (monolit + to‘qnashuv mikroservisi)"]
CONTENT_W = Cm(16.5)

doc = Document()
fig_no = [0]
tab_no = [0]


# ---------- yordamchi funksiyalar ----------
def set_cell_bg(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def add_hyperlink(par, url, text=None, bold=False):
    part = par.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                          is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    st = OxmlElement("w:rStyle")
    st.set(qn("w:val"), "Hyperlink")
    rpr.append(st)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    rpr.append(color)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rpr.append(u)
    if bold:
        rpr.append(OxmlElement("w:b"))
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = text or url
    t.set(qn("xml:space"), "preserve")
    run.append(t)
    link.append(run)
    par._p.append(link)


INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|https?://[^\s)`*|]+|\*[^*\s][^*]*\*)")


def add_inline(par, text, size=None, bold=False):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            inner = part[2:-2].replace("`", "")
            if re.match(r"https?://", inner):
                add_hyperlink(par, inner.rstrip(".,"), bold=True)
            else:
                r = par.add_run(inner)
                r.bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1])
            r.font.name = MONO
            r.font.size = Pt(9.5)
            r.font.color.rgb = RGBColor(0x8B, 0x1A, 0x1A)
        elif re.match(r"https?://", part):
            url = part.rstrip(".,;")
            add_hyperlink(par, url)
            if len(url) < len(part):
                par.add_run(part[len(url):])
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = par.add_run(part[1:-1].replace("`", ""))
            r.italic = True
        else:
            r = par.add_run(part)
            if bold:
                r.bold = True
        if size:
            for r in par.runs:
                r.font.size = size


def para(text="", style=None, align=None, space_after=6):
    p = doc.add_paragraph(style=style)
    if text:
        add_inline(p, text)
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    return p


def caption(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.italic = True
    r.font.size = Pt(11)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)


def figure(path, title, width=CONTENT_W):
    fig_no[0] += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(path, width=width)
    caption(f"{fig_no[0]}-rasm. {title}")


def code_block(lines):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.cell(0, 0)
    set_cell_bg(c, "F3F4F6")
    c.width = CONTENT_W
    p = c.paragraphs[0]
    for i, line in enumerate(lines):
        r = p.add_run(line)
        r.font.name = MONO
        r.font.size = Pt(9)
        if i < len(lines) - 1:
            r.add_break()
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def table(rows, title=None):
    header, body = rows[0], rows[1:]
    if title:
        tab_no[0] += 1
        p = doc.add_paragraph()
        r = p.add_run(f"{tab_no[0]}-jadval. {title}")
        r.italic = True
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_after = Pt(2)
    t = doc.add_table(rows=len(rows), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j in range(len(header)):
            cell = t.cell(i, j)
            txt = row[j].strip() if j < len(row) else ""
            cell.paragraphs[0].paragraph_format.space_after = Pt(0)
            add_inline(cell.paragraphs[0], txt, size=Pt(10), bold=(i == 0))
            if i == 0:
                set_cell_bg(cell, "DCE6F2")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def split_row(line):
    line = line.strip().strip("|")
    return [c.strip() for c in line.split("|")]


# ---------- stillar ----------
st = doc.styles["Normal"]
st.font.name = FONT
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
st.font.size = Pt(12)
st.paragraph_format.line_spacing = 1.15
for name, size in (("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 13)):
    h = doc.styles[name]
    h.font.name = FONT
    h.element.rPr.rFonts.set(qn("w:asciiTheme"), FONT) if False else None
    rpr = h.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if fonts.get(qn(a)) is not None:
            del fonts.attrib[qn(a)]
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.color.rgb = BLUE
    h.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 10)
    h.paragraph_format.space_after = Pt(6)
    h.paragraph_format.keep_with_next = True

sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21)
sec.left_margin, sec.right_margin = Cm(2.5), Cm(2)
sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)

# ---------- titul varag'i ----------
for line in ("O‘ZBEKISTON RESPUBLIKASI", "OLIY TA’LIM, FAN VA INNOVATSIYALAR VAZIRLIGI"):
    p = para(line, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    p.runs[0].bold = True
for _ in range(5):
    para()
p = para("“Bulutli hisoblash” fanidan", align=WD_ALIGN_PARAGRAPH.CENTER)
p.runs[0].font.size = Pt(14)
p = para("MUSTAQIL TA’LIM HISOBOTI", align=WD_ALIGN_PARAGRAPH.CENTER)
p.runs[0].bold = True
p.runs[0].font.size = Pt(22)
p.runs[0].font.color.rgb = BLUE
p = para("(1–3-mustaqil ishlar)", align=WD_ALIGN_PARAGRAPH.CENTER)
para()
p = para("8-variant: Universitet dars jadvali tizimi", align=WD_ALIGN_PARAGRAPH.CENTER)
p.runs[0].bold = True
p.runs[0].font.size = Pt(16)
para("Asosiy funksiyalar: fanlar, auditoriyalar, o‘qituvchilar, dars jadvali", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
para("Modernizatsiya qilinadigan modul: Jadval to‘qnashuvlarini tekshirish", align=WD_ALIGN_PARAGRAPH.CENTER)
for _ in range(4):
    para()

info = doc.add_table(rows=4, cols=2)
info.alignment = WD_TABLE_ALIGNMENT.RIGHT
vals = [("Bajardi:", "Fayzullayev Beknazar"), ("Tekshirdi:", "Ibrohimova Z. E."),
        ("GitHub:", REPO), ("Bulutdagi ilova:", APP)]
for i, (k, v) in enumerate(vals):
    a, b = info.cell(i, 0), info.cell(i, 1)
    a.width, b.width = Cm(4), Cm(9)
    ra = a.paragraphs[0].add_run(k)
    ra.bold = True
    if v.startswith("http"):
        add_hyperlink(b.paragraphs[0], v)
    else:
        b.paragraphs[0].add_run(v)
for _ in range(6):
    para()
para("Toshkent — 2026", align=WD_ALIGN_PARAGRAPH.CENTER).runs[0].bold = True
doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

# ---------- Markdown tanasini o'girish ----------
md = open(SRC, encoding="utf-8").read().split("\n")
# sarlavha blokini (titulda bor) va eski mundarijani tashlab yuboramiz
start = next(i for i, l in enumerate(md) if l.startswith("## Mundarija"))
md = md[start:]

i = 0
diagram_i = 0
pending_table_title = None
in_screens = False
while i < len(md):
    line = md[i]
    s = line.strip()
    if s == "---" or s == "":
        i += 1
        continue
    if s.startswith("## Mundarija"):
        doc.add_heading("Mundarija", level=1)
        i += 1
        items = []
        while i < len(md) and re.match(r"^\d+\.", md[i].strip()):
            items.append(md[i].strip())
            i += 1
        items = ["1. Monolit ilovani yaratish va bulutga joylashtirish (1-mustaqil ish)",
                 "2. Konteynerlashtirish va CI/CD (2-mustaqil ish)",
                 "3. To‘qnashuvlarni tekshirish modulini mikroservis/serverless ga ajratish (3-mustaqil ish)",
                 "4. Umumiy texnik talablarning bajarilishi",
                 "5. Skrinshotlar",
                 "6. Xulosa",
                 "Manbalar va havolalar"]
        for it in items:
            para(it, space_after=3)
        p = para()
        p.add_run("Loyiha manba kodi: ").bold = True
        add_hyperlink(p, REPO)
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        continue
    if s.startswith("## "):
        title = s[3:]
        in_screens = title.startswith("5.")
        if title.startswith(("2.", "3.")):
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        doc.add_heading(title, level=1)
        i += 1
        continue
    if s.startswith("### "):
        doc.add_heading(s[4:].replace("`", ""), level=2)
        i += 1
        continue
    if s.startswith("```"):
        lang = s[3:].strip()
        j = i + 1
        buf = []
        while not md[j].strip().startswith("```"):
            buf.append(md[j])
            j += 1
        if lang == "mermaid":
            name = DIAGRAMS[diagram_i]
            path = os.path.join(HERE, "diagrams", name + ".png")
            if os.path.exists(path):
                w = CONTENT_W if name != "arxitektura-oldin" else Cm(13)
                figure(path, DIAGRAM_TITLES[diagram_i], width=w)
            else:
                code_block(buf)
            diagram_i += 1
        else:
            code_block(buf)
        i = j + 1
        continue
    if s.startswith("|"):
        rows = []
        while i < len(md) and md[i].strip().startswith("|"):
            r = split_row(md[i])
            if not all(re.fullmatch(r":?-+:?", c or "-") for c in r):
                rows.append(r)
            i += 1
        if in_screens:
            for r in rows:
                for c in r:
                    m = re.match(r"(.*?)!\[\]\((.*?)\)", c)
                    if m:
                        figure(os.path.join(HERE, m.group(2)), m.group(1).strip(), width=Cm(15))
            continue
        table(rows, pending_table_title)
        pending_table_title = None
        continue
    m = re.match(r"^(\s*)([*-]|\d+\.)\s+(.*)", line)
    if m:
        indent = len(m.group(1)) // 2
        numbered = m.group(2)[0].isdigit()
        text = m.group(3)
        # davomi (keyingi chekinishli qator)
        while i + 1 < len(md) and md[i + 1][:1] == " " and not re.match(r"^\s*([*-]|\d+\.)\s", md[i + 1]) \
                and md[i + 1].strip():
            i += 1
            text += " " + md[i].strip()
        style = "List Number" if numbered and indent == 0 else ("List Bullet 2" if indent else "List Bullet")
        if numbered:
            p = para(style=None, space_after=3)
            add_inline(p, f"{m.group(2)} {text}")
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(-0.6)
        else:
            p = para(style=style, space_after=3)
            add_inline(p, text)
        i += 1
        continue
    # oddiy paragraf (bir nechta qatorni birlashtiramiz)
    text = s
    while i + 1 < len(md) and md[i + 1].strip() and not re.match(r"^(\s*([*-]|\d+\.)\s|#|```|\||---)", md[i + 1].strip()):
        i += 1
        text += " " + md[i].strip()
    p = para(space_after=6)
    add_inline(p, text)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    # "**N-o'lchov — ...**" kabi paragraflar keyingi jadvalga sarlavha bo'lib xizmat qiladi
    if text.startswith("**") and text.rstrip().endswith(":**"):
        p.paragraph_format.keep_with_next = True
    i += 1

# ---------- havolalar ----------
doc.add_heading("Manbalar va havolalar", level=1)
links = [
    ("Loyiha repozitoriysi (manba kodi, Dockerfile, CI/CD)", REPO),
    ("GitHub Actions — CI/CD natijalari", REPO + "/actions"),
    ("Docker obrazlari (GitHub Container Registry)", "https://github.com/Bbbbbbnot?tab=packages&repo_name=dars-jadvali-8"),
    ("Bulutdagi ilova (Render.com)", APP),
    ("To‘qnashuv mikroservisi (Render.com)", "https://jadval-conflict-service.onrender.com/health"),
    ("Flask hujjatlari", "https://flask.palletsprojects.com/"),
    ("Docker hujjatlari", "https://docs.docker.com/"),
    ("GitHub Actions hujjatlari", "https://docs.github.com/actions"),
    ("Render.com hujjatlari", "https://render.com/docs"),
    ("AWS Lambda hujjatlari", "https://docs.aws.amazon.com/lambda/"),
]
for n, (t, u) in enumerate(links, 1):
    p = para(f"{n}. {t}: ", space_after=3)
    add_hyperlink(p, u)

# ---------- sahifa raqamlari ----------
footer = sec.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
for tag, txt in (("begin", None), (None, "PAGE"), ("end", None)):
    r = footer.add_run()
    if tag:
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), tag)
        r._r.append(fc)
    else:
        it = OxmlElement("w:instrText")
        it.set(qn("xml:space"), "preserve")
        it.text = txt
        r._r.append(it)
sec.different_first_page_header_footer = True

doc.save(OUT)
print("saqlandi:", OUT, "| rasmlar:", fig_no[0], "| diagrammalar topildi:",
      sum(os.path.exists(os.path.join(HERE, "diagrams", d + ".png")) for d in DIAGRAMS))
