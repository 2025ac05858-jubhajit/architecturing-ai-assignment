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
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(usable, lh, _clean(text), new_x="LMARGIN", new_y="NEXT")

    in_code = False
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

    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            write_body(line, size=8, style="", lh=4.0)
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
