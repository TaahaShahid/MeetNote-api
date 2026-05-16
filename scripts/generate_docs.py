import os
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


ROOT = Path(__file__).resolve().parents[1]
MD_PATH = ROOT / "HOW_IT_WORKS.md"
OUT_DIR = ROOT / "docs"
OUT_DOCX = OUT_DIR / "HOW_IT_WORKS.docx"


def add_cover_page(doc: Document, title: str, subtitle: str | None = None):
    section = doc.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)

    title_para = doc.add_paragraph()
    title_run = title_para.add_run(title)
    title_run.font.size = Pt(28)
    title_run.bold = True
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    if subtitle:
        sub_para = doc.add_paragraph()
        sub_run = sub_para.add_run(subtitle)
        sub_run.font.size = Pt(12)
        sub_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    date_para = doc.add_paragraph()
    date_run = date_para.add_run(datetime.now().strftime("%B %d, %Y"))
    date_run.font.size = Pt(11)
    date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_page_break()


def add_markdown_line(doc: Document, line: str, bullet_state: dict):
    line = line.rstrip("\n").rstrip()
    if not line:
        doc.add_paragraph("")
        return

    # Headings
    if line.startswith("# "):
        doc.add_heading(line[2:].strip(), level=1)
        return
    if line.startswith("## "):
        doc.add_heading(line[3:].strip(), level=2)
        return
    if line.startswith("### "):
        doc.add_heading(line[4:].strip(), level=3)
        return

    # Bullets and numbered items
    if line.lstrip().startswith("- ") or line.lstrip().startswith("* "):
        text = line.lstrip()[2:].strip()
        para = doc.add_paragraph(text, style="List Bullet")
        return
    if line.lstrip()[:2].isdigit() and line.lstrip()[2:].lstrip().startswith(")"):
        # Very simple detection like "1) text" or "2) text"
        # Fallback to paragraph
        text = line.split(")", 1)[-1].strip()
        para = doc.add_paragraph(text, style="List Number")
        return

    # Code fences: show as preformatted
    if line.startswith("```"):
        bullet_state["in_code"] = not bullet_state.get("in_code", False)
        return
    if bullet_state.get("in_code"):
        para = doc.add_paragraph()
        run = para.add_run(line)
        run.font.name = "Consolas"
        run.font.size = Pt(10)
        return

    # Default paragraph
    doc.add_paragraph(line)


def build_docx_from_md(md_path: Path, out_path: Path):
    if not md_path.exists():
        raise FileNotFoundError(f"Markdown not found: {md_path}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with md_path.open("r", encoding="utf-8") as f:
        lines = f.readlines()

    doc = Document()
    add_cover_page(doc, title="Multilingual Audio Backend — How It Works", subtitle="Whisper ASR + mT5 NLP pipeline")

    bullet_state = {"in_code": False}
    for line in lines:
        add_markdown_line(doc, line, bullet_state)

    doc.save(out_path)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    build_docx_from_md(MD_PATH, OUT_DOCX)
