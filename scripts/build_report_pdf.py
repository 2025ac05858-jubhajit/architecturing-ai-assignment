"""Generate reports/architecture_pipeline_report.pdf from the Markdown source."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "reports" / "architecture_pipeline_report.md"
PDF_PATH = ROOT / "reports" / "architecture_pipeline_report.pdf"


class ReportPDF(FPDF):
    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(90, 90, 90)
        self.cell(0, 8, "Architecting AI Systems - Assignment I | L&D Pipeline Report", align="L", new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(0, 0, 0)
        self.ln(2)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(90, 90, 90)
        self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="C")
        self.set_text_color(0, 0, 0)


def _clean(text: str) -> str:
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u2192": "->",
        "\u2264": "<=",
        "\u00d7": "x",
        "\u00a0": " ",
        "**": "",
        "`": "",
        "*": "",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def build() -> Path:
    md = MD_PATH.read_text(encoding="utf-8")
    pdf = ReportPDF()
    pdf.alias_nb_pages()
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    usable = pdf.epw

    def write_body(text: str, size: int = 10, style: str = "", lh: float = 5.2) -> None:
        cleaned = _clean(text)
        pdf.set_font("Helvetica", style, size)
        url_match = re.search(r"https://[^\s]+", cleaned)
        if url_match:
            url = url_match.group(0).rstrip(").,")
            prefix = cleaned[: url_match.start()]
            if prefix.strip():
                pdf.multi_cell(usable, lh, prefix.rstrip(), new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 70, 160)
            pdf.set_font("Helvetica", "U", size)
            pdf.multi_cell(usable, lh, url, new_x="LMARGIN", new_y="NEXT", link=url)
            pdf.set_text_color(0, 0, 0)
            pdf.set_font("Helvetica", style, size)
            return
        pdf.multi_cell(usable, lh, cleaned, new_x="LMARGIN", new_y="NEXT")

    in_code = False
    skip_mermaid = False
    table_buf: list[str] = []

    def flush_table() -> None:
        nonlocal table_buf
        if not table_buf:
            return
        pdf.set_font("Helvetica", "", 8)
        for i, row in enumerate(table_buf):
            if i == 1 and set(row.replace("|", "").strip()) <= set("-: "):
                continue
            pdf.multi_cell(usable, 4.2, _clean(row), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1.5)
        table_buf = []

    def embed_image(rel: str, caption: str) -> None:
        candidates = [
            ROOT / rel,
            MD_PATH.parent / rel,
            ROOT / "reports" / rel,
        ]
        path = next((p for p in candidates if p.exists()), None)
        if path is None:
            write_body(f"[Missing figure: {rel}]", size=9, style="I")
            return
        from PIL import Image

        with Image.open(path) as img:
            iw, ih = img.size
        aspect = ih / float(iw)
        width = usable
        height = width * aspect
        max_h = pdf.eph * 0.78
        if height > max_h:
            height = max_h
            width = height / aspect
        if pdf.get_y() + height > pdf.h - pdf.b_margin:
            pdf.add_page()
        x = pdf.l_margin + (usable - width) / 2
        pdf.image(str(path), x=x, w=width, h=height)
        pdf.ln(1)
        if caption:
            write_body(caption, size=8.5, style="I", lh=4.5)
        pdf.ln(2)

    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            lang = line.strip("`").strip().lower()
            if skip_mermaid:
                skip_mermaid = False
                in_code = False
                continue
            if lang.startswith("mermaid"):
                skip_mermaid = True
                in_code = True
                continue
            in_code = not in_code
            continue
        if skip_mermaid:
            continue
        if in_code:
            write_body(line, size=8, style="", lh=4.0)
            continue
        img = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
        if img:
            if table_buf:
                flush_table()
            embed_image(img.group(2).strip(), img.group(1).strip())
            continue
        if line.startswith("|"):
            table_buf.append(line)
            continue
        if table_buf:
            flush_table()
        if not line.strip() or line.strip() == "---":
            pdf.ln(2)
            continue
        if line.startswith("# "):
            write_body(line[2:], size=16, style="B", lh=8)
        elif line.startswith("## "):
            pdf.ln(3)
            write_body(line[3:], size=13, style="B", lh=7)
        elif line.startswith("### "):
            write_body(line[4:], size=11, style="B", lh=6)
        elif line.startswith("- "):
            write_body("- " + line[2:], size=10, lh=5.0)
        elif re.match(r"^\d+\.\s", line):
            write_body(line, size=10, lh=5.0)
        else:
            write_body(line, size=10, lh=5.2)
    flush_table()
    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(PDF_PATH))
    return PDF_PATH


if __name__ == "__main__":
    path = build()
    print(f"Wrote {path} ({path.stat().st_size} bytes)")
