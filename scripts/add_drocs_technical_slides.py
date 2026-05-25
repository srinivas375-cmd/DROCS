from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


SOURCE = Path(r"C:\Users\MADHURAM\Downloads\DROCS_Presentation.pptx")
OUTPUT = Path(r"C:\Users\MADHURAM\OneDrive\Desktop\RRP project\DROCS_Presentation_Technical_Updated.pptx")

BG = RGBColor(15, 23, 42)
SURFACE = RGBColor(30, 41, 59)
SURFACE_ALT = RGBColor(51, 65, 85)
ACCENT = RGBColor(59, 130, 246)
ACCENT_SOFT = RGBColor(147, 197, 253)
TEXT = RGBColor(248, 250, 252)
MUTED = RGBColor(203, 213, 225)
SUCCESS = RGBColor(16, 185, 129)


def add_bg(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def add_title(slide, title: str, subtitle: str | None = None) -> None:
    title_box = slide.shapes.add_textbox(Inches(0.65), Inches(0.35), Inches(11.2), Inches(0.6))
    frame = title_box.text_frame
    p = frame.paragraphs[0]
    run = p.add_run()
    run.text = title
    run.font.name = "Aptos Display"
    run.font.size = Pt(28)
    run.font.bold = True
    run.font.color.rgb = TEXT

    if subtitle:
        sub_box = slide.shapes.add_textbox(Inches(0.68), Inches(0.95), Inches(10.8), Inches(0.45))
        sub_frame = sub_box.text_frame
        p = sub_frame.paragraphs[0]
        run = p.add_run()
        run.text = subtitle
        run.font.name = "Aptos"
        run.font.size = Pt(11)
        run.font.color.rgb = ACCENT_SOFT
        p.alignment = PP_ALIGN.LEFT


def add_footer(slide, text: str = "D-ROCS | Technical Addendum") -> None:
    line = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, Inches(0.65), Inches(6.9), Inches(11.3), Inches(0.02))
    line.fill.solid()
    line.fill.fore_color.rgb = ACCENT
    line.line.fill.background()

    footer = slide.shapes.add_textbox(Inches(0.7), Inches(7.0), Inches(4.0), Inches(0.25))
    p = footer.text_frame.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.name = "Aptos"
    run.font.size = Pt(9)
    run.font.color.rgb = MUTED


def add_panel(slide, left, top, width, height, title, bullets, accent=False):
    box = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, left, top, width, height)
    box.fill.solid()
    box.fill.fore_color.rgb = SURFACE if not accent else SURFACE_ALT
    box.line.color.rgb = ACCENT_SOFT if accent else SURFACE_ALT
    box.line.width = Pt(1.25)

    title_box = slide.shapes.add_textbox(left + Inches(0.22), top + Inches(0.14), width - Inches(0.4), Inches(0.4))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = title
    run.font.name = "Aptos Display"
    run.font.size = Pt(16)
    run.font.bold = True
    run.font.color.rgb = TEXT

    body = slide.shapes.add_textbox(left + Inches(0.22), top + Inches(0.55), width - Inches(0.35), height - Inches(0.68))
    frame = body.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.TOP
    for index, bullet in enumerate(bullets):
        p = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        p.text = bullet
        p.level = 0
        p.bullet = True
        p.space_after = Pt(6)
        p.line_spacing = 1.15
        if p.runs:
            p.runs[0].font.name = "Aptos"
            p.runs[0].font.size = Pt(12)
            p.runs[0].font.color.rgb = MUTED


def add_callout(slide, left, top, width, height, heading, value, note):
    shape = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = SURFACE_ALT
    shape.line.color.rgb = ACCENT
    shape.line.width = Pt(1.5)

    tb = slide.shapes.add_textbox(left + Inches(0.18), top + Inches(0.14), width - Inches(0.3), height - Inches(0.2))
    tf = tb.text_frame
    tf.clear()

    p1 = tf.paragraphs[0]
    r1 = p1.add_run()
    r1.text = heading
    r1.font.name = "Aptos"
    r1.font.size = Pt(10)
    r1.font.color.rgb = ACCENT_SOFT

    p2 = tf.add_paragraph()
    r2 = p2.add_run()
    r2.text = value
    r2.font.name = "Aptos Display"
    r2.font.size = Pt(22)
    r2.font.bold = True
    r2.font.color.rgb = TEXT

    p3 = tf.add_paragraph()
    r3 = p3.add_run()
    r3.text = note
    r3.font.name = "Aptos"
    r3.font.size = Pt(10)
    r3.font.color.rgb = MUTED


def create_slide_implementation(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    add_bg(slide)
    add_title(slide, "Prototype Implementation", "How the current D-ROCS web application is assembled end-to-end")

    add_panel(
        slide,
        Inches(0.7),
        Inches(1.45),
        Inches(3.55),
        Inches(4.85),
        "Backend Services",
        [
            "Python-based HTTP server exposes upload, download, file listing, and statistics endpoints.",
            "Upload handler parses multipart form data and validates file metadata before storage.",
            "Download path reconstructs the logical file from chunk references and updates access statistics.",
            "All storage operations are guarded with a lock to keep metadata and chunk writes consistent.",
        ],
        accent=True,
    )
    add_panel(
        slide,
        Inches(4.45),
        Inches(1.45),
        Inches(3.0),
        Inches(4.85),
        "Deduplication Core",
        [
            "Content-defined chunking uses a rolling hash with min/avg/max chunk thresholds of 2 KB, 4 KB, and 8 KB.",
            "Every chunk is fingerprinted using SHA-256.",
            "If a digest already exists, only the logical reference count is incremented.",
            "Unique chunks are stored once in a content-addressed chunk directory.",
        ],
    )
    add_panel(
        slide,
        Inches(7.65),
        Inches(1.45),
        Inches(4.0),
        Inches(4.85),
        "User Interface",
        [
            "Browser dashboard provides file upload, importance selection, live metrics, and file retrieval.",
            "Logical size, physical size, saved bytes, dedup ratio, and per-file duplicate chunks are displayed.",
            "The interface makes the project demo-ready without any command-line interaction.",
        ],
    )

    add_callout(slide, Inches(0.8), Inches(6.0), Inches(2.1), Inches(0.7), "Chunk Store", "SHA-256 keyed", "Single physical copy per unique payload")
    add_callout(slide, Inches(3.05), Inches(6.0), Inches(2.1), Inches(0.7), "Metadata", "SQLite", "File-to-chunk map + reference counts")
    add_callout(slide, Inches(5.3), Inches(6.0), Inches(2.1), Inches(0.7), "Policy Engine", "Adaptive RF", "Importance + access count driven")
    add_callout(slide, Inches(7.55), Inches(6.0), Inches(2.1), Inches(0.7), "Access Path", "Rebuild on demand", "Logical chunks streamed in order")
    add_callout(slide, Inches(9.8), Inches(6.0), Inches(2.1), Inches(0.7), "Deployment", "Local prototype", "Extendable to distributed storage")
    add_footer(slide)


def create_slide_schema(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    add_bg(slide)
    add_title(slide, "Metadata and Storage Model", "Core entities used to preserve logical files while eliminating physical duplication")

    db_box = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(1.4), Inches(5.3), Inches(5.5))
    db_box.fill.solid()
    db_box.fill.fore_color.rgb = SURFACE
    db_box.line.color.rgb = ACCENT_SOFT
    db_box.line.width = Pt(1.25)

    schema = slide.shapes.add_textbox(Inches(0.95), Inches(1.7), Inches(4.8), Inches(4.9))
    tf = schema.text_frame
    tf.word_wrap = True

    blocks = [
        ("files", ["id (PK)", "original_name", "total_size", "chunk_count", "importance", "redundancy_level", "access_count", "uploaded_at"]),
        ("chunks", ["digest (PK)", "chunk_size", "ref_count", "created_at"]),
        ("file_chunks", ["file_id (FK)", "chunk_index", "chunk_digest (FK)", "chunk_size"]),
    ]
    for idx, (name, fields) in enumerate(blocks):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = name
        run.font.name = "Consolas"
        run.font.size = Pt(17)
        run.font.bold = True
        run.font.color.rgb = TEXT
        p.space_after = Pt(4)
        for field in fields:
            sub = tf.add_paragraph()
            sub.text = f"• {field}"
            if sub.runs:
                sub.runs[0].font.name = "Consolas"
                sub.runs[0].font.size = Pt(12)
                sub.runs[0].font.color.rgb = MUTED
            sub.space_after = Pt(2)
        if idx < len(blocks) - 1:
            tf.add_paragraph()

    add_panel(
        slide,
        Inches(6.3),
        Inches(1.4),
        Inches(5.35),
        Inches(2.35),
        "Why This Schema Matters",
        [
            "The files table stores user-visible objects and policy state.",
            "The chunks table tracks physical uniqueness and global reuse.",
            "The file_chunks table preserves file order so exact reconstruction is possible.",
        ],
        accent=True,
    )
    add_panel(
        slide,
        Inches(6.3),
        Inches(3.95),
        Inches(5.35),
        Inches(2.95),
        "Physical Layout on Disk",
        [
            "Chunk binaries are stored in nested folders using the first two digest characters as a prefix.",
            "This content-addressed design avoids hot directories and scales better with many chunks.",
            "Metadata and chunk payloads are separated, which simplifies dedup checks, audits, and cleanup.",
        ],
    )
    add_footer(slide)


def create_slide_workflow(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    add_bg(slide)
    add_title(slide, "Upload and Retrieval Workflow", "Operational sequence followed by the D-ROCS prototype during storage and access")

    steps = [
        ("1. Upload", "User selects a file and assigns an importance level from the dashboard."),
        ("2. Chunking", "Backend splits the file into variable-sized chunks using content-defined boundaries."),
        ("3. Fingerprinting", "Each chunk is hashed with SHA-256 to derive a deterministic identity."),
        ("4. Dedup Check", "Digest is looked up in SQLite; duplicate chunks reuse existing physical objects."),
        ("5. Metadata Write", "file_chunks rows preserve chunk order while chunks.ref_count tracks reuse."),
        ("6. Policy Update", "Initial redundancy level is derived from importance and later adjusted by access behavior."),
        ("7. Reconstruction", "On download, chunk payloads are streamed back in sequence to rebuild the original file."),
    ]

    top = 1.45
    for idx, (heading, body) in enumerate(steps):
        y = Inches(top + idx * 0.72)
        pill = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(0.8), y, Inches(10.4), Inches(0.55))
        pill.fill.solid()
        pill.fill.fore_color.rgb = SURFACE if idx % 2 == 0 else SURFACE_ALT
        pill.line.color.rgb = ACCENT_SOFT
        pill.line.width = Pt(0.8)

        text = slide.shapes.add_textbox(Inches(1.02), y + Inches(0.09), Inches(9.95), Inches(0.38))
        tf = text.text_frame
        p = tf.paragraphs[0]
        r1 = p.add_run()
        r1.text = f"{heading}  "
        r1.font.name = "Aptos Display"
        r1.font.size = Pt(14)
        r1.font.bold = True
        r1.font.color.rgb = TEXT
        r2 = p.add_run()
        r2.text = body
        r2.font.name = "Aptos"
        r2.font.size = Pt(12)
        r2.font.color.rgb = MUTED

    add_callout(slide, Inches(0.8), Inches(6.65), Inches(3.4), Inches(0.75), "Observed Prototype Result", "1.52× dedup ratio", "Measured on overlapping sample files during local verification")
    add_callout(slide, Inches(4.45), Inches(6.65), Inches(3.2), Inches(0.75), "Saved Capacity", "8192 bytes", "Space avoided by reusing one shared chunk in the test workload")
    add_callout(slide, Inches(7.85), Inches(6.65), Inches(3.2), Inches(0.75), "Adaptive Redundancy", "RF 1 → RF 2", "A low-importance file increased after five retrievals")
    add_footer(slide)


def create_slide_mapping(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    add_bg(slide)
    add_title(slide, "Project-to-Prototype Mapping", "How the academic objectives translate into concrete modules in the implemented system")

    add_panel(
        slide,
        Inches(0.7),
        Inches(1.45),
        Inches(3.45),
        Inches(2.2),
        "Objective 1",
        [
            "Reduce storage redundancy beyond file-level deduplication.",
            "Implemented through content-defined chunking plus SHA-256 chunk identity.",
        ],
        accent=True,
    )
    add_panel(
        slide,
        Inches(4.35),
        Inches(1.45),
        Inches(3.45),
        Inches(2.2),
        "Objective 2",
        [
            "Maintain a single physical copy of duplicate content.",
            "Implemented through a chunk store with metadata-driven logical references.",
        ],
    )
    add_panel(
        slide,
        Inches(8.0),
        Inches(1.45),
        Inches(3.65),
        Inches(2.2),
        "Objective 3",
        [
            "Adapt redundancy to importance and access frequency.",
            "Implemented through a dynamic redundancy-level policy updated on retrieval.",
        ],
    )
    add_panel(
        slide,
        Inches(0.7),
        Inches(3.95),
        Inches(5.2),
        Inches(2.4),
        "Prototype Modules Delivered",
        [
            "Upload API and multipart parser",
            "Chunking engine and digest computation",
            "Chunk store and metadata database",
            "Statistics dashboard and file download path",
            "Access-count driven redundancy recalculation",
        ],
    )
    add_panel(
        slide,
        Inches(6.15),
        Inches(3.95),
        Inches(5.5),
        Inches(2.4),
        "Scope for Next Phase",
        [
            "Replica placement across multiple storage nodes instead of a single local store",
            "User authentication and multi-tenant isolation",
            "Garbage collection for orphaned chunks after file deletion",
            "Security hardening through chunk encryption and ownership controls",
        ],
    )

    banner = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(6.55), Inches(10.9), Inches(0.48))
    banner.fill.solid()
    banner.fill.fore_color.rgb = SUCCESS
    banner.line.fill.background()
    tb = slide.shapes.add_textbox(Inches(1.1), Inches(6.64), Inches(10.5), Inches(0.25))
    p = tb.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "Result: the presentation now covers both the theoretical D-ROCS model and the working prototype realization."
    r.font.name = "Aptos"
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.color.rgb = RGBColor(3, 7, 18)
    add_footer(slide)


def main() -> None:
    prs = Presentation(str(SOURCE))

    for builder in (
        create_slide_implementation,
        create_slide_schema,
        create_slide_workflow,
        create_slide_mapping,
    ):
        builder(prs)

    prs.save(str(OUTPUT))
    print(OUTPUT)


if __name__ == "__main__":
    main()
