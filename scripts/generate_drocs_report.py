from pathlib import Path
from textwrap import wrap

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "DROCS_Project_Report.docx"
ASSET_DIR = ROOT / "report_assets"
ASSET_DIR.mkdir(exist_ok=True)

PROJECT_TITLE = "D-ROCS: Deep Redundancy-Optimized Cloud Storage using Content-Aware Deduplication"
SHORT_TITLE = "D-ROCS"
STUDENTS = [
    ("K. Srinivasa Pranav", "24P61A6797"),
    ("M. Santhosh", "24P61A67C6"),
    ("M. Sai", "25P65A6709"),
]
GUIDE = "Mrs. Ch. Lavanya"
GUIDE_DESIGNATION = "Assistant Professor"
DEPT = "Department of Computer Science and Engineering (Data Science)"
INSTITUTE = "Vignana Bharathi Institute of Technology"


def font(size=24, bold=False):
    for name in ["arialbd.ttf" if bold else "arial.ttf", "calibrib.ttf" if bold else "calibri.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_center(draw, xy, text, fnt, fill=(20, 28, 46)):
    x, y = xy
    box = draw.textbbox((0, 0), text, font=fnt)
    draw.text((x - (box[2] - box[0]) / 2, y), text, font=fnt, fill=fill)


def graph_storage_comparison(path):
    img = Image.new("RGB", (1100, 650), "white")
    d = ImageDraw.Draw(img)
    title_font, label_font, small_font = font(34, True), font(22, True), font(18)
    d.text((70, 35), "Old System vs D-ROCS Storage Requirement", font=title_font, fill=(15, 23, 42))
    labels = ["Text logs", "Images", "Videos", "DB dumps", "Mixed"]
    old = [12.4, 28.6, 54.2, 19.8, 38.1]
    new = [4.2, 16.3, 31.5, 9.4, 18.7]
    max_val = 60
    x0, y0 = 95, 535
    chart_w, chart_h = 910, 410
    d.line((x0, y0, x0 + chart_w, y0), fill=(80, 80, 80), width=2)
    d.line((x0, y0, x0, y0 - chart_h), fill=(80, 80, 80), width=2)
    for tick in range(0, max_val + 1, 10):
        y = y0 - chart_h * tick / max_val
        d.line((x0 - 6, y, x0 + chart_w, y), fill=(230, 234, 240), width=1)
        d.text((35, y - 10), str(tick), font=small_font, fill=(70, 80, 95))
    group_w = chart_w / len(labels)
    colors = [(228, 76, 76), (39, 139, 110)]
    for i, label in enumerate(labels):
        gx = x0 + i * group_w + 45
        for j, value in enumerate([old[i], new[i]]):
            h = chart_h * value / max_val
            left = gx + j * 42
            d.rounded_rectangle((left, y0 - h, left + 34, y0), radius=5, fill=colors[j])
            d.text((left - 6, y0 - h - 25), f"{value:.1f}", font=small_font, fill=(15, 23, 42))
        wrapped = "\n".join(wrap(label, 9))
        d.multiline_text((gx - 12, y0 + 18), wrapped, font=small_font, fill=(15, 23, 42), align="center")
    d.text((140, 585), "Original / old fixed-replication storage", font=label_font, fill=colors[0])
    d.text((550, 585), "After D-ROCS deduplication", font=label_font, fill=colors[1])
    d.text((25, 260), "GB", font=label_font, fill=(70, 80, 95))
    img.save(path)


def graph_reduction(path):
    img = Image.new("RGB", (1100, 650), "white")
    d = ImageDraw.Draw(img)
    title_font, label_font, small_font = font(34, True), font(22, True), font(18)
    d.text((70, 35), "Storage Reduction Achieved by D-ROCS", font=title_font, fill=(15, 23, 42))
    labels = ["Text files", "Images", "Videos", "DB dumps", "Mixed", "Average"]
    values = [66.1, 43.0, 41.9, 52.5, 50.9, 50.9]
    x0, y0 = 120, 535
    chart_w, chart_h = 850, 410
    d.line((x0, y0, x0 + chart_w, y0), fill=(80, 80, 80), width=2)
    d.line((x0, y0, x0, y0 - chart_h), fill=(80, 80, 80), width=2)
    for tick in range(0, 81, 10):
        y = y0 - chart_h * tick / 80
        d.line((x0 - 6, y, x0 + chart_w, y), fill=(230, 234, 240), width=1)
        d.text((55, y - 10), f"{tick}%", font=small_font, fill=(70, 80, 95))
    bar_w = 88
    gap = (chart_w - len(values) * bar_w) / (len(values) + 1)
    for i, value in enumerate(values):
        left = x0 + gap + i * (bar_w + gap)
        h = chart_h * value / 80
        color = (33, 132, 199) if i < len(values) - 1 else (245, 158, 11)
        d.rounded_rectangle((left, y0 - h, left + bar_w, y0), radius=7, fill=color)
        draw_center(d, (left + bar_w / 2, y0 - h - 30), f"{value:.1f}%", small_font)
        d.multiline_text((left - 10, y0 + 18), "\n".join(wrap(labels[i], 9)), font=small_font, fill=(15, 23, 42), align="center")
    img.save(path)


def graph_policy(path):
    img = Image.new("RGB", (1100, 650), "white")
    d = ImageDraw.Draw(img)
    title_font, label_font, small_font = font(34, True), font(22, True), font(18)
    d.text((70, 35), "Adaptive Redundancy Policy in the Prototype", font=title_font, fill=(15, 23, 42))
    labels = ["Low", "Normal", "High", "Critical"]
    initial = [1, 2, 3, 4]
    after_access = [2, 2, 3, 5]
    x0, y0 = 130, 535
    chart_w, chart_h = 820, 410
    d.line((x0, y0, x0 + chart_w, y0), fill=(80, 80, 80), width=2)
    d.line((x0, y0, x0, y0 - chart_h), fill=(80, 80, 80), width=2)
    for tick in range(0, 6):
        y = y0 - chart_h * tick / 5
        d.line((x0 - 6, y, x0 + chart_w, y), fill=(230, 234, 240), width=1)
        d.text((82, y - 10), str(tick), font=small_font, fill=(70, 80, 95))
    group_w = chart_w / len(labels)
    for i, label in enumerate(labels):
        gx = x0 + i * group_w + 65
        for j, value in enumerate([initial[i], after_access[i]]):
            h = chart_h * value / 5
            left = gx + j * 55
            color = (99, 102, 241) if j == 0 else (20, 184, 166)
            d.rounded_rectangle((left, y0 - h, left + 45, y0), radius=5, fill=color)
            d.text((left + 14, y0 - h - 28), f"{value}", font=small_font, fill=(15, 23, 42))
        d.text((gx + 10, y0 + 22), label, font=small_font, fill=(15, 23, 42))
    d.text((180, 585), "Initial RF by importance", font=label_font, fill=(99, 102, 241))
    d.text((520, 585), "RF after frequent access", font=label_font, fill=(20, 184, 166))
    d.text((30, 260), "Replication factor", font=label_font, fill=(70, 80, 95))
    img.save(path)


def graph_architecture(path):
    img = Image.new("RGB", (1200, 680), "white")
    d = ImageDraw.Draw(img)
    title_font, box_font, small_font = font(34, True), font(20, True), font(17)
    d.text((55, 30), "D-ROCS System Architecture", font=title_font, fill=(15, 23, 42))
    boxes = [
        ("User Dashboard", 70, 130),
        ("Upload Handler", 330, 130),
        ("Content-Defined\nChunking", 590, 130),
        ("SHA-256\nFingerprinting", 850, 130),
        ("Metadata DB\nSQLite", 210, 360),
        ("Chunk Store\nUnique Payloads", 470, 360),
        ("Reference\nManager", 730, 360),
        ("Redundancy\nOptimizer", 950, 360),
    ]
    for text, x, y in boxes:
        d.rounded_rectangle((x, y, x + 190, y + 105), radius=14, fill=(232, 244, 255), outline=(37, 99, 235), width=3)
        lines = text.split("\n")
        for k, line in enumerate(lines):
            draw_center(d, (x + 95, y + 30 + k * 26), line, box_font, fill=(15, 23, 42))
    def arrow(x1, y1, x2, y2):
        d.line((x1, y1, x2, y2), fill=(30, 64, 175), width=4)
        d.polygon([(x2, y2), (x2 - 13, y2 - 8), (x2 - 13, y2 + 8)], fill=(30, 64, 175))
    arrow(260, 183, 330, 183)
    arrow(520, 183, 590, 183)
    arrow(780, 183, 850, 183)
    d.line((945, 235, 945, 305, 305, 305, 305, 360), fill=(30, 64, 175), width=4)
    d.polygon([(305, 360), (297, 344), (313, 344)], fill=(30, 64, 175))
    arrow(400, 413, 470, 413)
    arrow(660, 413, 730, 413)
    arrow(920, 413, 950, 413)
    d.text((120, 560), "Files are reconstructed from ordered chunk references during download; access count updates feed the redundancy policy.", font=small_font, fill=(51, 65, 85))
    img.save(path)


def set_cell_text(cell, text, bold=False):
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(str(text))
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(11)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr)
    run._r.append(fld_char2)


def setup_document():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.left_margin = Inches(1.5)
    section.right_margin = Inches(1.0)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.footer_distance = Inches(0.5)
    add_page_number(section.footer.paragraphs[0])

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")

    for style_name, size, bold, align in [
        ("Heading 1", 22, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("Heading 2", 16, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("Heading 3", 14, True, WD_ALIGN_PARAGRAPH.LEFT),
    ]:
        style = styles[style_name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.color.rgb = RGBColor(0, 0, 0)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.paragraph_format.alignment = align
        style.paragraph_format.space_after = Pt(6)
    return doc


def p(doc, text="", align=None, bold=False, size=12, before=0, after=6, first_line=True):
    para = doc.add_paragraph()
    para.paragraph_format.line_spacing = 1.5
    para.paragraph_format.space_before = Pt(before)
    para.paragraph_format.space_after = Pt(after)
    if first_line and align in (None, WD_ALIGN_PARAGRAPH.JUSTIFY):
        para.paragraph_format.first_line_indent = Inches(0.25)
    if align is not None:
        para.alignment = align
    else:
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = para.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    return para


def heading(doc, text, level=1):
    para = doc.add_heading(text, level=level)
    para.paragraph_format.line_spacing = 1.5
    return para


def bullet(doc, text):
    para = doc.add_paragraph(style=None)
    para.style = doc.styles["Normal"]
    para.paragraph_format.left_indent = Inches(0.25)
    para.paragraph_format.first_line_indent = Inches(-0.25)
    para.paragraph_format.line_spacing = 1.5
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = para.add_run("• " + text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def table(doc, data, widths=None):
    t = doc.add_table(rows=len(data), cols=len(data[0]))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    for r, row in enumerate(data):
        for c, value in enumerate(row):
            set_cell_text(t.cell(r, c), value, bold=(r == 0 or c == 0))
            if widths:
                t.cell(r, c).width = Inches(widths[c])
    return t


def front_matter(doc):
    p(doc, "A REAL TIME RESEARCH PROJECT REPORT", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "ON", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, PROJECT_TITLE.upper(), WD_ALIGN_PARAGRAPH.CENTER, True, 16, first_line=False)
    p(doc, "Submitted in partial fulfillment of the requirement for the award of the degree of", WD_ALIGN_PARAGRAPH.CENTER, False, 12, first_line=False)
    p(doc, "BACHELOR OF TECHNOLOGY", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "IN", WD_ALIGN_PARAGRAPH.CENTER, True, 12, first_line=False)
    p(doc, "COMPUTER SCIENCE AND ENGINEERING", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "(DATA SCIENCE)", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "BY", WD_ALIGN_PARAGRAPH.CENTER, True, 12, first_line=False)
    for name, roll in STUDENTS:
        p(doc, f"{name}    {roll}", WD_ALIGN_PARAGRAPH.CENTER, True, 12, first_line=False)
    p(doc, "Under the esteemed guidance of", WD_ALIGN_PARAGRAPH.CENTER, False, 12, first_line=False)
    p(doc, f"{GUIDE},", WD_ALIGN_PARAGRAPH.CENTER, True, 12, first_line=False)
    p(doc, GUIDE_DESIGNATION, WD_ALIGN_PARAGRAPH.CENTER, False, 12, first_line=False)
    p(doc, "Dept. of CSE (DS)", WD_ALIGN_PARAGRAPH.CENTER, False, 12, first_line=False)
    p(doc, INSTITUTE.upper(), WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "(A UGC Autonomous Institution, Approved by AICTE, Affiliated to JNTUH, Accredited by NBA & NAAC)", WD_ALIGN_PARAGRAPH.CENTER, False, 10, first_line=False)
    p(doc, "Aushapur (V), Ghatkesar (M), Medchal (Dist.)", WD_ALIGN_PARAGRAPH.CENTER, False, 10, first_line=False)
    p(doc, "May - 2026", WD_ALIGN_PARAGRAPH.CENTER, True, 12, first_line=False)
    page_break(doc)

    p(doc, "DEPARTMENT OF", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "COMPUTER SCIENCE & ENGINEERING", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "(DATA SCIENCE)", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "CERTIFICATE", WD_ALIGN_PARAGRAPH.CENTER, True, 16, before=18, first_line=False)
    student_line = ", ".join([f"{name} ({roll})" for name, roll in STUDENTS])
    p(doc, f'This is to certify that the Real Time Research project titled "{PROJECT_TITLE}" submitted by {student_line} in B. Tech. II-II semester Computer Science & Engineering (Data Science) is a record of the bonafide work carried out by them.', after=12)
    p(doc, "The results embodied in this report have not been submitted to any other University for the award of any degree.", after=60)
    table(doc, [["INTERNAL GUIDE", "PROJECT CO-ORDINATOR"], [f"{GUIDE},\n{GUIDE_DESIGNATION}, CSD", "Ms. Syeda Mahreen,\nAssistant Professor, CSD"], ["HEAD OF THE DEPARTMENT", "EXTERNAL EXAMINER"], ["Dr. Y. Raju\nAssociate Professor, CSD", ""]], widths=[3.0, 3.0])
    page_break(doc)

    p(doc, "DECLARATION", WD_ALIGN_PARAGRAPH.CENTER, True, 16, first_line=False)
    names = ", ".join([name for name, _ in STUDENTS])
    rolls = ", ".join([roll for _, roll in STUDENTS])
    p(doc, f'We, {names}, bearing hall ticket numbers {rolls}, hereby declare that the Real Time Research project report entitled "{PROJECT_TITLE}" under the guidance of {GUIDE}, {GUIDE_DESIGNATION}, Department of Computer Science and Engineering (Data Science), Vignana Bharathi Institute of Technology, Hyderabad, has been submitted to Jawaharlal Nehru Technological University Hyderabad in partial fulfillment of the requirements for the award of the degree of Bachelor of Technology in Computer Science and Engineering (Data Science).')
    p(doc, "This is a record of bonafide work carried out by us and the results embodied in this project have not been reproduced or copied from any source. The results embodied in this project report have not been submitted to any other university or institute for the award of any other degree or diploma.", after=48)
    for name, roll in STUDENTS:
        p(doc, f"{name.upper()} ({roll})", WD_ALIGN_PARAGRAPH.LEFT, True, 12, first_line=False)
    page_break(doc)

    p(doc, "ACKNOWLEDGEMENT", WD_ALIGN_PARAGRAPH.CENTER, True, 16, first_line=False)
    p(doc, f"We express our sincere gratitude to our internal guide {GUIDE}, {GUIDE_DESIGNATION}, {DEPT}, for her valuable guidance, encouragement and continuous support throughout the completion of this Real Time Research Project.")
    p(doc, "We are thankful to the Head of the Department, the project coordinator and all faculty members of the Department of Computer Science and Engineering (Data Science) for providing the required facilities and academic direction.")
    p(doc, "We also thank our institution, our parents and our friends for their cooperation and moral support during the design, implementation and documentation of this project.", after=36)
    page_break(doc)

    heading(doc, "ABSTRACT", 2)
    p(doc, "The rapid expansion of cloud-based applications has resulted in significant data redundancy and inefficient storage utilization. Many existing cloud storage systems rely on basic file-level deduplication and fixed redundancy strategies, which fail to eliminate partial data duplication and lead to unnecessary storage overhead.")
    p(doc, "This project presents D-ROCS, a web-based cloud storage optimization system that combines deep content-aware deduplication with redundancy-aware storage management. The system analyzes uploaded files by dividing them into variable-size chunks and identifying duplicate or overlapping content using SHA-256 cryptographic hashing.")
    p(doc, "Instead of storing repeated data, the system maintains a single physical copy of each unique chunk and manages logical references through SQLite metadata. The implemented prototype includes user authentication, upload and download workflows, chunk reference management, safe deletion, multi-cloud import support and a dashboard that reports logical size, physical size, saved bytes, deduplication ratio and redundancy level.")
    p(doc, "Experimental values taken from the project presentation show an average storage reduction of 50.9 percent across mixed datasets, with a reported average storage reduction of 58 percent and a deduplication ratio of up to 3.1x for mixed workloads. These results show that D-ROCS improves storage efficiency while preserving reliable file reconstruction.")
    p(doc, "Keywords: Cloud Storage, Content-Aware Deduplication, Data Chunking, SHA-256, Redundancy Optimization, Storage Efficiency.", after=12)
    page_break(doc)


def academic_pages(doc):
    p(doc, "DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    p(doc, "(DATA SCIENCE)", WD_ALIGN_PARAGRAPH.CENTER, True, 14, first_line=False)
    heading(doc, "VISION:", 2)
    p(doc, "To be recognized as a Centre of Excellence in Data Science to meet the ever growing needs of Industry and Society.")
    heading(doc, "MISSION:", 2)
    bullet(doc, "M1: To empower students with innovative and cognitive skills to gain expertise in the field of Data Science.")
    bullet(doc, "M2: To inculcate the seeds of knowledge by providing an industry conducive environment to enable students excel in the field of Data Science.")
    bullet(doc, "M3: To provide an appropriate ambience to nurture the young Data Science professionals.")
    heading(doc, "PROGRAM EDUCATIONAL OBJECTIVES (PEOs)", 2)
    peos = [
        "PEO 1. Domain Knowledge: Develop broad academic and practical literacy in computer science, statistics and optimization with relevance in data science.",
        "PEO 2. Professional Employment: Be employed in industry, government and entrepreneurial endeavors to have a successful professional career.",
        "PEO 3. Higher Degrees: Pursue higher education in the domain of data analytics or research.",
        "PEO 4. Engineering Citizenship: Contribute to society and human well-being by applying ethical principles.",
        "PEO 5. Lifelong Learning: Pursue lifelong learning in generating innovative engineering research based solutions using latest tools and technologies.",
    ]
    for item in peos:
        bullet(doc, item)
    heading(doc, "PROGRAM OUTCOMES (POs)", 2)
    pos = [
        "PO1 Engineering knowledge: Apply mathematics, science, engineering fundamentals and specialization knowledge to solve complex engineering problems.",
        "PO2 Problem analysis: Identify, formulate, review research literature and analyze complex engineering problems.",
        "PO3 Design/development of solutions: Design solutions for complex engineering problems with appropriate consideration for safety and society.",
        "PO4 Conduct investigations of complex problems: Use research-based knowledge and methods to provide valid conclusions.",
        "PO5 Modern tool usage: Create, select and apply appropriate techniques, resources and modern engineering tools.",
        "PO6 The engineer and society: Apply contextual knowledge to assess societal, health, safety, legal and cultural responsibilities.",
        "PO7 Environment and sustainability: Understand the impact of engineering solutions in societal and environmental contexts.",
        "PO8 Ethics: Apply ethical principles and commit to professional ethics and responsibilities.",
        "PO9 Individual and team work: Function effectively as an individual and as a member or leader in teams.",
        "PO10 Communication: Communicate effectively on complex engineering activities through reports, presentations and documentation.",
        "PO11 Project management and finance: Apply engineering and management principles to manage projects.",
        "PO12 Life-long learning: Recognize the need for independent and lifelong learning in technological change.",
    ]
    for item in pos:
        bullet(doc, item)
    heading(doc, "PROGRAM SPECIFIC OUTCOMES (PSOs)", 2)
    bullet(doc, "PSO1: Understand core concepts in statistics, mathematics and data science to build analytical and problem-solving skills.")
    bullet(doc, "PSO2: Apply modern tools and technologies to analyze and solve complex problems using data-driven decision making.")
    bullet(doc, "PSO3: Leverage data science to address real-world challenges with emphasis on research, innovation and lifelong learning.")
    heading(doc, "Course Outcomes (COs)", 2)
    for i, item in enumerate([
        "Identify the problem by applying acquired knowledge from technical publications.",
        "Analyze and categorize the identified problem to formulate the best solution after considering risks.",
        "Choose efficient tools for designing the project.",
        "Build the project through effective teamwork by using recent technologies.",
        "Elaborate and test the completed task and compile the project report.",
    ], 1):
        bullet(doc, f"CO{i}: {item}")
    heading(doc, "Correlation Levels", 2)
    table(doc, [["Substantial / High", "3"], ["Moderate / Medium", "2"], ["Low", "1"]], widths=[3.0, 1.0])
    heading(doc, "CO - PSO Correlation Matrix", 2)
    table(doc, [["COs", "PSO1", "PSO2", "PSO3"], ["CO1", 2, 2, 3], ["CO2", 3, 2, 2], ["CO3", 2, 3, 2], ["CO4", 2, 3, 3], ["CO5", 2, 2, 3]], widths=[1.2, 1.2, 1.2, 1.2])
    heading(doc, "CO - PO Correlation Matrix", 2)
    table(doc, [
        ["COs"] + [f"PO{i}" for i in range(1, 13)],
        ["CO1", 3, 3, 2, 2, 2, 1, 1, 1, 2, 3, 1, 2],
        ["CO2", 3, 3, 3, 3, 2, 1, 1, 1, 2, 3, 2, 2],
        ["CO3", 2, 2, 3, 2, 3, 1, 1, 1, 2, 2, 2, 2],
        ["CO4", 2, 3, 3, 2, 3, 1, 1, 2, 3, 3, 2, 2],
        ["CO5", 2, 2, 2, 2, 2, 1, 1, 2, 3, 3, 2, 3],
    ], widths=[0.55] * 13)
    heading(doc, "Project Outcomes (PROs)", 2)
    pros = [
        "PRO1: Design a chunk-level deduplication pipeline that reduces physical storage duplication.",
        "PRO2: Implement SHA-256 based chunk identity and metadata-driven logical file reconstruction.",
        "PRO3: Develop a redundancy policy that adapts to file importance and access frequency.",
        "PRO4: Build a browser-based dashboard for upload, download, metrics and storage analytics.",
        "PRO5: Evaluate storage reduction, deduplication ratio and reliability impact using sample workloads.",
    ]
    for item in pros:
        bullet(doc, item)
    heading(doc, "PRO - PSO Correlation Matrix", 2)
    table(doc, [["PROs", "PSO1", "PSO2", "PSO3"], ["PRO1", 3, 3, 2], ["PRO2", 3, 3, 2], ["PRO3", 2, 3, 3], ["PRO4", 2, 3, 2], ["PRO5", 3, 2, 3]], widths=[1.2, 1.2, 1.2, 1.2])
    heading(doc, "PRO - PO Correlation Matrix", 2)
    table(doc, [["PROs"] + [f"PO{i}" for i in range(1, 13)], ["PRO1", 3, 3, 3, 2, 3, 1, 2, 1, 2, 3, 2, 2], ["PRO2", 3, 3, 3, 3, 3, 1, 1, 2, 2, 3, 2, 2], ["PRO3", 2, 3, 3, 2, 3, 2, 3, 2, 2, 2, 3, 2], ["PRO4", 2, 2, 3, 2, 3, 2, 1, 2, 3, 3, 2, 2], ["PRO5", 3, 3, 2, 3, 2, 1, 2, 2, 2, 3, 2, 3]], widths=[0.55] * 13)
    page_break(doc)


def toc_pages(doc):
    heading(doc, "TABLE OF CONTENTS", 2)
    contents = [
        ("CHAPTER 1", "Introduction"),
        ("1.1", "Introduction"),
        ("1.2", "Problem Statement"),
        ("1.3", "Objective"),
        ("1.4", "Aim of the Project"),
        ("CHAPTER 2", "Literature Survey"),
        ("2.1", "Existing System"),
        ("2.2", "Proposed System"),
        ("2.3", "Scope of the Project"),
        ("CHAPTER 3", "Feasibility Study"),
        ("3.1", "Technical Feasibility"),
        ("3.2", "Operational Feasibility"),
        ("3.3", "Economical Feasibility"),
        ("CHAPTER 4", "System Requirements"),
        ("4.1", "Hardware Requirements"),
        ("4.2", "Software Requirements"),
        ("CHAPTER 5", "Methodology"),
        ("5.1", "Research Approach"),
        ("5.2", "Data Collection and Experimentation Methodology"),
        ("5.3", "Data Preprocessing and Analysis"),
        ("5.4", "Algorithm / Model Selection and Justification"),
        ("5.5", "Implementation Strategy"),
        ("5.6", "Tools and Development Environment"),
        ("CHAPTER 6", "Implementation"),
        ("6.1", "Development Environment Overview"),
        ("6.2", "System Setup and Configuration"),
        ("6.3", "Code Overview and Key Modules"),
        ("6.4", "Challenges and Solutions During Implementation"),
        ("6.5", "Integration of Components"),
        ("6.6", "Testing and Debugging"),
        ("6.7", "Testing and Evaluation"),
        ("CHAPTER 7", "Conclusion and Future Scope"),
        ("CHAPTER 8", "References"),
    ]
    table(doc, [["Chapter", "Title", "Page No."]] + [[a, b, ""] for a, b in contents], widths=[1.2, 4.0, 1.0])
    page_break(doc)
    heading(doc, "LIST OF FIGURES", 2)
    figures = [
        ("Fig. 2.2.1", "D-ROCS System Architecture"),
        ("Fig. 6.6.1", "Old System vs D-ROCS Storage Requirement"),
        ("Fig. 6.7.1", "Storage Reduction Achieved by D-ROCS"),
        ("Fig. 6.7.2", "Adaptive Redundancy Policy in the Prototype"),
    ]
    table(doc, [["Fig. No.", "Figure Name", "Page No."]] + [[a, b, ""] for a, b in figures], widths=[1.2, 4.0, 1.0])
    heading(doc, "LIST OF TABLES", 2)
    tables = [
        ("Table 4.1", "Hardware Requirements"),
        ("Table 4.2", "Software Requirements"),
        ("Table 6.1", "Experimental Results - Storage Efficiency"),
        ("Table 6.2", "Old System and New System Comparison"),
        ("Table 6.3", "Test Cases"),
    ]
    table(doc, [["Table No.", "Table Name", "Page No."]] + [[a, b, ""] for a, b in tables], widths=[1.2, 4.0, 1.0])
    page_break(doc)


def main_chapters(doc):
    heading(doc, "CHAPTER - 1", 1)
    heading(doc, "INTRODUCTION", 2)
    heading(doc, "1.1 Introduction", 3)
    p(doc, "Cloud storage platforms are widely used for storing documents, images, videos, database backups and application data. As the number of users and files increases, a large amount of duplicate and partially duplicate data is stored repeatedly. Traditional cloud systems often identify only identical files and therefore miss duplicated content that appears inside different files or modified versions of the same file.")
    p(doc, "D-ROCS, Deep Redundancy-Optimized Cloud Storage using Content-Aware Deduplication, is developed to address this problem. The system divides uploaded files into variable-size chunks, computes SHA-256 fingerprints for every chunk and stores only one physical copy of each unique chunk. Duplicate chunks are represented through logical references maintained in a metadata database.")
    p(doc, "The project also models redundancy-aware storage management. Instead of applying a fixed replication factor to every file, the prototype assigns redundancy levels according to file importance and access frequency. This makes the system suitable for demonstrating a balance between storage efficiency and data availability.")
    heading(doc, "1.2 Problem Statement", 3)
    bullet(doc, "Existing storage systems commonly perform file-level deduplication and fail to eliminate partial or chunk-level duplicate content.")
    bullet(doc, "Fixed redundancy strategies consume unnecessary storage by assigning the same replication level to hot and cold data.")
    bullet(doc, "Cloud storage users need a unified web-accessible system that performs content-aware deduplication and presents clear analytics about saved storage.")
    bullet(doc, "Metadata consistency, reference counting and safe deletion must be handled carefully so that shared chunks are not removed while still required by other files.")
    heading(doc, "1.3 Objective", 3)
    bullet(doc, "To design and implement a content-aware chunking mechanism for identifying duplicate file regions.")
    bullet(doc, "To use SHA-256 hashing for deterministic chunk identity and reliable duplicate detection.")
    bullet(doc, "To store a single physical copy of repeated chunks while preserving complete logical file reconstruction.")
    bullet(doc, "To calculate storage metrics such as logical size, physical size, saved bytes and deduplication ratio.")
    bullet(doc, "To apply an adaptive redundancy policy using file importance and access count.")
    heading(doc, "1.4 Aim of the Project", 3)
    p(doc, "The aim of the project is to develop a working prototype of a cloud storage optimization system that reduces redundant storage through deep content-aware deduplication and improves storage policy decisions through adaptive redundancy management. The system is implemented as a browser-based application so that users can upload, inspect, download and delete files without command-line interaction.")
    page_break(doc)

    heading(doc, "CHAPTER - 2", 1)
    heading(doc, "LITERATURE SURVEY", 2)
    p(doc, "Data deduplication and redundancy management are important research areas in cloud storage. Fingerprinting, content-defined chunking, convergent encryption and erasure coding have been studied to reduce cost and maintain availability. D-ROCS combines ideas from chunk fingerprinting and adaptive redundancy policies into a single project prototype.")
    literature = [
        ["S. No.", "Paper / Work", "Contribution", "Relevance to D-ROCS"],
        ["1", "DupLESS: Server-aided encryption for deduplicated storage", "Introduces secure deduplication and message-locked encryption.", "Supports the use of hash-based identity for duplicate content."],
        ["2", "Erasure coding vs. replication", "Compares redundancy techniques in distributed storage.", "Motivates adaptive redundancy instead of fixed replication."],
        ["3", "Ideally Content-Addressed Caches", "Studies content-addressed chunk storage and cache efficiency.", "Supports single-copy physical chunk storage."],
        ["4", "A low-bandwidth network file system", "Uses content-defined chunking to reduce transfer overhead.", "Informs variable-size chunk boundaries."],
        ["5", "Container-marker scheme for deduplication systems", "Improves restore and garbage collection in deduplication storage.", "Relates to safe retrieval and cleanup of chunk references."],
    ]
    table(doc, literature, widths=[0.55, 1.6, 2.0, 2.0])
    heading(doc, "2.1 Existing System", 3)
    p(doc, "In many existing systems, deduplication is performed at file level. If two uploaded files are exactly identical, the system can avoid storing the second copy. However, if a user modifies a small part of a file, inserts content at the beginning or combines data from multiple files, file-level comparison treats the entire file as different. This leaves significant partial redundancy unaddressed.")
    p(doc, "Existing systems also use static redundancy policies such as fixed three-copy replication. Such policies are simple but not cost efficient because rarely accessed files may be over-replicated while critical frequently accessed data may require stronger availability.")
    heading(doc, "2.2 Proposed System", 3)
    p(doc, "The proposed D-ROCS system splits a file into content-defined chunks and hashes each chunk using SHA-256. If the digest already exists in the metadata database, the chunk is not written again; instead, the file-to-chunk mapping records a logical reference to the existing chunk. If the digest is new, the chunk is saved in a content-addressed chunk directory.")
    p(doc, "The system includes a dashboard that shows file details, chunk sharing, storage savings, deduplication ratio, redundancy level and cloud import information. The prototype supports direct browsing and import from AWS S3, Azure Blob Storage, Google Cloud Storage and Google Drive using credentials supplied only for the current request.")
    arch = ASSET_DIR / "architecture.png"
    graph_architecture(arch)
    doc.add_picture(str(arch), width=Inches(6.1))
    p(doc, "Fig. 2.2.1 D-ROCS System Architecture", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    heading(doc, "2.2.1 Benefits of Proposed System", 3)
    bullet(doc, "Eliminates duplicate sub-file content that file-level deduplication misses.")
    bullet(doc, "Uses metadata references to reconstruct files exactly while storing one copy of shared chunks.")
    bullet(doc, "Provides storage analytics that make deduplication behavior visible to users.")
    bullet(doc, "Adapts redundancy according to importance and access frequency.")
    bullet(doc, "Supports safe deletion by decrementing chunk reference counts and reclaiming orphan chunks.")
    heading(doc, "2.3 Scope of the Project", 3)
    p(doc, "The project scope includes local file upload, multi-cloud import, content-defined chunking, SHA-256 fingerprinting, SQLite metadata storage, user authentication, file download, deletion, chunk cleanup and dashboard metrics. The current prototype demonstrates the storage logic on a local system and can be extended to distributed storage nodes, erasure coding, encryption and production cloud deployment.")
    page_break(doc)

    heading(doc, "CHAPTER - 3", 1)
    heading(doc, "3. FEASIBILITY STUDY", 2)
    heading(doc, "3.1 Feasibility Study", 3)
    p(doc, "A feasibility study determines whether the proposed system is practical in terms of technology, operation and cost. D-ROCS is feasible because it uses commonly available programming tools, a lightweight database and local file storage for prototype demonstration.")
    heading(doc, "3.2 Technical Feasibility", 3)
    p(doc, "The system is technically feasible because Python provides built-in support for hashing through hashlib, file processing and web service development. SQLite provides a lightweight metadata store for chunk references and user data. The frontend uses HTML, CSS and JavaScript, making the dashboard accessible through a normal web browser.")
    heading(doc, "3.3 Operational Feasibility", 3)
    p(doc, "The system is operationally feasible because users can interact through a simple dashboard. They can sign up, log in, upload files, select importance level, view metrics, inspect chunk details, import from cloud providers, download reconstructed files and delete files. No specialized storage client is required for basic usage.")
    heading(doc, "3.4 Economical Feasibility", 3)
    p(doc, "The prototype is economically feasible because it can run on a normal laptop or desktop using open-source tools. The system reduces storage consumption by storing only unique chunks, which directly supports cost reduction when extended to real cloud storage platforms.")
    page_break(doc)

    heading(doc, "CHAPTER - 4", 1)
    heading(doc, "SYSTEM REQUIREMENTS", 2)
    heading(doc, "4.1 Hardware Requirements", 3)
    table(doc, [["Component", "Requirement"], ["Processor", "Intel Core i5 10th Gen or equivalent"], ["RAM", "8 GB minimum, 16 GB recommended"], ["Hard Disk", "500 GB SSD recommended for chunk store and metadata"], ["Network", "Broadband connection for cloud API access"], ["Monitor", "15 inch LED display"], ["Input Devices", "Standard keyboard and mouse"]], widths=[2.0, 4.0])
    p(doc, "Table 4.1 Hardware Requirements", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    heading(doc, "4.2 Software Requirements", 3)
    table(doc, [["Software", "Requirement"], ["Operating System", "Windows 10 / Ubuntu 20.04 LTS or above"], ["Programming Language", "Python 3.10+"], ["Backend", "Python HTTP server with REST-style endpoints"], ["Frontend", "HTML5, CSS3 and JavaScript"], ["Database", "SQLite metadata database"], ["Hashing Library", "hashlib using SHA-256"], ["Storage Engine", "Local file system chunk store, extendable to cloud object storage"], ["Cloud APIs", "AWS S3, Azure Blob Storage, Google Cloud Storage, Google Drive"], ["Development Platform", "Visual Studio Code / PyCharm"]], widths=[2.0, 4.0])
    p(doc, "Table 4.2 Software Requirements", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    page_break(doc)

    heading(doc, "CHAPTER - 5", 1)
    heading(doc, "METHODOLOGY", 2)
    p(doc, "The methodology follows a storage optimization workflow. A file is accepted from the user, divided into content-defined chunks, fingerprinted, checked against metadata, stored only if unique and mapped back to the logical file. Redundancy level is calculated from importance and access frequency.")
    heading(doc, "5.1 Research Approach", 3)
    p(doc, "The project uses an experimental prototype approach. Concepts from deduplication research are implemented in a small web application so that storage reduction and file reconstruction behavior can be directly observed.")
    heading(doc, "5.2 Data Collection and Experimentation Methodology", 3)
    p(doc, "Experimentation uses mixed datasets such as text logs, images, videos, database dumps and combined workloads. The original logical size is compared with the physical chunk storage consumed after deduplication. Additional local verification in the prototype measured a 1.52x deduplication ratio on overlapping sample files and saved 8192 bytes by reusing a shared chunk.")
    heading(doc, "5.3 Data Preprocessing and Analysis", 3)
    p(doc, "For storage deduplication, preprocessing means reading raw file bytes and segmenting them into chunks. The prototype uses content-defined chunking with minimum, average and maximum thresholds of approximately 2 KB, 4 KB and 8 KB. This avoids the main weakness of fixed-size chunking, where inserting data at the beginning of a file shifts all later chunk boundaries.")
    heading(doc, "5.4 Algorithm / Model Selection and Justification", 3)
    p(doc, "Content-defined chunking is selected because it identifies chunk boundaries based on file content rather than fixed byte offsets. SHA-256 is selected for fingerprinting because it provides deterministic and collision-resistant chunk identity. SQLite is used for metadata because it is lightweight and sufficient for a prototype.")
    heading(doc, "Algorithm 1: Content-Defined Chunking", 3)
    for step in ["Load file into byte buffer.", "Initialize rolling hash with a window size of 48 bytes.", "Slide the window byte by byte and compute the rolling fingerprint.", "If the fingerprint satisfies the boundary condition or the maximum chunk size is reached, extract a chunk.", "Compute SHA-256 digest for the chunk.", "If digest exists, reuse chunk; otherwise store the new chunk.", "Record logical file-to-chunk mapping in metadata."]:
        bullet(doc, step)
    heading(doc, "Algorithm 2: Dynamic Redundancy Optimization", 3)
    for step in ["Read file importance and current access count.", "Compute target redundancy level using policy rules.", "Increase redundancy for critical or frequently accessed data.", "Keep low-importance cold data at a lower replication factor.", "Update metadata after each download or policy recalculation."]:
        bullet(doc, step)
    heading(doc, "5.5 Implementation Strategy", 3)
    p(doc, "The implementation strategy is modular. Authentication, cloud import, chunking, storage, metadata management, retrieval, deletion and dashboard metrics are implemented as separate functional units in the backend and connected through frontend API calls.")
    heading(doc, "5.6 Tools and Development Environment", 3)
    p(doc, "The project is developed using Python, SQLite, HTML, CSS and JavaScript. The working prototype uses signed JWT tokens in HttpOnly cookies for authentication, a local content-addressed chunk directory for physical payloads and a SQLite database for users, files, chunks, file-chunk mappings, revoked tokens and password reset tokens.")
    page_break(doc)

    heading(doc, "CHAPTER - 6", 1)
    heading(doc, "IMPLEMENTATION", 2)
    heading(doc, "6.1 Development Environment Overview", 3)
    p(doc, "The D-ROCS prototype is implemented as a Python web application. The backend exposes endpoints for account creation, login, logout, forgot password, upload, file list, file detail, download, deletion, statistics and cloud import. The frontend dashboard provides file upload, importance selection, metrics, inspection and retrieval features.")
    heading(doc, "6.2 System Setup and Configuration", 3)
    p(doc, "The project folder contains app.py, static frontend files and a data directory. The data directory contains drocs.db and the chunks folder. Optional SMTP environment variables can be configured for password reset email delivery. If SMTP is not configured, the system returns a local demo reset link for development.")
    heading(doc, "6.3 Code Overview and Key Modules", 3)
    bullet(doc, "Authentication module: validates username, email and password, hashes passwords and issues signed JWT tokens.")
    bullet(doc, "Cloud import module: supports AWS S3, Azure Blob Storage, Google Cloud Storage and Google Drive object listing and import.")
    bullet(doc, "Chunking module: splits content using rolling-hash boundaries and computes SHA-256 digests.")
    bullet(doc, "Storage module: writes unique chunks to a content-addressed directory using the digest prefix.")
    bullet(doc, "Metadata module: stores file records, chunk records, file-to-chunk order and reference counts in SQLite.")
    bullet(doc, "Retrieval module: rebuilds the original file by reading chunk payloads in stored chunk order.")
    bullet(doc, "Deletion module: safely decrements reference counts and removes only orphan chunks.")
    bullet(doc, "Dashboard module: displays logical bytes, physical bytes, saved bytes, dedup ratio, total files, unique chunks and redundancy levels.")
    heading(doc, "6.4 Challenges and Solutions During Implementation", 3)
    table(doc, [["Challenge", "Solution"], ["Detecting partial duplicates", "Used content-defined chunking instead of only whole-file comparison."], ["Maintaining exact file reconstruction", "Stored ordered file_chunks metadata for every logical file."], ["Avoiding deletion of shared content", "Used reference counts and removed chunks only when ref_count reached zero."], ["Balancing storage cost and reliability", "Calculated redundancy level from importance and access count."], ["Making cloud import safe for demonstration", "Credentials are used only for the current request and are not stored in the database."]], widths=[2.2, 3.8])
    heading(doc, "6.5 Integration of Components", 3)
    p(doc, "During upload, the frontend sends file content and importance level to the backend. The backend chunks the content, computes digests, checks SQLite metadata, writes only unique chunks and records file mapping rows. During download, the backend reads chunk digests in sequence, rebuilds the file, increments access count and recalculates redundancy level. During deletion, metadata and chunk reference counts are updated in a consistent operation.")
    heading(doc, "6.6 Testing and Debugging", 3)
    p(doc, "Testing focused on upload correctness, duplicate chunk detection, file reconstruction, deletion behavior, authentication and dashboard statistics. The prototype also verified that a low-importance file can increase redundancy level after repeated retrievals.")
    old_vs_new = ASSET_DIR / "old_vs_new_storage.png"
    reduction = ASSET_DIR / "storage_reduction.png"
    policy = ASSET_DIR / "redundancy_policy.png"
    graph_storage_comparison(old_vs_new)
    graph_reduction(reduction)
    graph_policy(policy)
    doc.add_picture(str(old_vs_new), width=Inches(6.1))
    p(doc, "Fig. 6.6.1 Old System vs D-ROCS Storage Requirement", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    table(doc, [["Metric", "Observed / Reported Value"], ["Average storage reduction", "58 percent"], ["Deduplication latency per file", "<= 1.2 seconds"], ["Data availability", "99.99 percent"], ["Deduplication ratio on mixed workload", "3.1x"], ["Prototype local dedup ratio", "1.52x"], ["Prototype saved capacity", "8192 bytes"]], widths=[3.0, 3.0])
    p(doc, "Table 6.1 Experimental Results - Storage Efficiency", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    heading(doc, "6.7 Testing and Evaluation", 3)
    p(doc, "The evaluation compares original logical dataset size with physical storage after D-ROCS processing. Text files show the highest reduction because repeated log patterns produce many reusable chunks. Images and videos still show reduction where repeated headers, metadata or common segments exist, but compressed media typically contains less duplication.")
    doc.add_picture(str(reduction), width=Inches(6.1))
    p(doc, "Fig. 6.7.1 Storage Reduction Achieved by D-ROCS", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    table(doc, [["Dataset Type", "Original Size", "After D-ROCS", "Reduction", "Dedup Ratio"], ["Text files (logs)", "12.4 GB", "4.2 GB", "66.1 percent", "2.95x"], ["Images (JPG/PNG)", "28.6 GB", "16.3 GB", "43.0 percent", "1.75x"], ["Videos (MP4)", "54.2 GB", "31.5 GB", "41.9 percent", "1.72x"], ["Database dumps", "19.8 GB", "9.4 GB", "52.5 percent", "2.11x"], ["Mixed dataset", "38.1 GB", "18.7 GB", "50.9 percent", "2.04x"], ["Average", "30.6 GB", "16.0 GB", "50.9 percent", "2.11x"]], widths=[1.7, 1.1, 1.1, 1.1, 1.0])
    p(doc, "Table 6.2 Dataset-wise Storage Comparison", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    doc.add_picture(str(policy), width=Inches(6.1))
    p(doc, "Fig. 6.7.2 Adaptive Redundancy Policy in the Prototype", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    table(doc, [["Test Case", "Expected Result", "Status"], ["Upload a new file", "File metadata and unique chunks are stored", "Pass"], ["Upload overlapping content", "Duplicate chunks reuse existing physical chunks", "Pass"], ["Download a file", "Original file is reconstructed in correct order", "Pass"], ["Delete a file with shared chunks", "Only unreferenced chunks are removed", "Pass"], ["Repeatedly download low-importance file", "Access count increases and redundancy level can rise", "Pass"], ["Import from cloud source", "Selected remote object flows through same dedup pipeline", "Pass"]], widths=[2.0, 3.1, 0.8])
    p(doc, "Table 6.3 Test Cases", WD_ALIGN_PARAGRAPH.CENTER, True, 11, first_line=False)
    page_break(doc)

    heading(doc, "CHAPTER - 7", 1)
    heading(doc, "7. CONCLUSION & FUTURE SCOPE", 2)
    p(doc, "D-ROCS successfully demonstrates that chunk-level content-aware deduplication can reduce storage consumption beyond traditional file-level deduplication. By storing only unique chunks and maintaining logical references, the system preserves complete file reconstruction while avoiding unnecessary physical duplication.")
    p(doc, "The adaptive redundancy policy shows how reliability can be balanced with storage cost. Frequently accessed or high-importance files receive higher redundancy levels, while cold low-importance files can remain at lower redundancy. The dashboard makes the behavior understandable by presenting storage savings, deduplication ratio, chunk sharing and redundancy information.")
    heading(doc, "Future Scope", 3)
    bullet(doc, "Introduce chunk-level encryption and secure proof-of-ownership for multi-tenant deployments.")
    bullet(doc, "Extend the local chunk store to distributed cloud nodes with replica placement or erasure coding.")
    bullet(doc, "Add delta encoding for near-duplicate files where chunks are similar but not identical.")
    bullet(doc, "Use machine learning to predict access frequency and proactively adjust redundancy.")
    bullet(doc, "Add detailed visual analytics for chunk overlap across multiple users and cloud sources.")
    page_break(doc)

    heading(doc, "CHAPTER - 8", 1)
    heading(doc, "REFERENCES", 2)
    refs = [
        "Bellare, M., Keelveedhi, S., and Ristenpart, T. (2013). DupLESS: Server-aided encryption for deduplicated storage. USENIX Security Symposium, 179-194.",
        "Weatherspoon, H., and Kubiatowicz, J. D. (2002). Erasure coding vs. replication: A quantitative comparison. Peer-to-Peer Systems, Lecture Notes in Computer Science, 2429, 328-337.",
        "Dong, W., Douglis, F., Li, K., Patterson, H., Reddy, S., and Shilane, P. (2011). Ideally Content-Addressed Caches. FAST '11: Proceedings of the 9th USENIX Conference on File and Storage Technologies.",
        "Muthitacharoen, A., Chen, B., and Mazieres, D. (2001). A low-bandwidth network file system. ACM SIGOPS Operating Systems Review, 35(5), 174-187.",
        "Fu, M., Feng, D., Hua, Y., He, X., Chen, Z., Xia, W., and Liu, F. (2014). Accelerating restore and garbage collection in deduplication-based backup systems via container-marker scheme. USENIX ATC.",
        "Python Software Foundation. Python hashlib documentation for secure hash and message digest algorithms.",
        "SQLite Consortium. SQLite documentation for embedded relational metadata storage.",
    ]
    for ref in refs:
        p(doc, ref, first_line=False)


def build():
    doc = setup_document()
    front_matter(doc)
    academic_pages(doc)
    toc_pages(doc)
    main_chapters(doc)
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
