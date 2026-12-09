"""
PDF Export Service for Department Q&A Documents.
Generates a formatted PDF with cover page, headers/footers, page numbers,
and full Unicode/Amharic support when a TTF font is available.
"""
import io
import os
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from fpdf import FPDF


_BUNDLED_ETHIOPIC_FONT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "assets", "fonts", "NotoSansEthiopic.ttf")
)

_FONT_CANDIDATES = [
    _BUNDLED_ETHIOPIC_FONT,
    "/usr/share/fonts/truetype/noto/NotoSansEthiopic-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf",
    "/usr/share/fonts/truetype/ubuntu/UbuntuSans[wdth,wght].ttf",
]


def _find_unicode_font() -> Optional[str]:
    for path in _FONT_CANDIDATES:
        if os.path.isfile(path):
            return path
    return None


class EmmausPDF(FPDF):
    def __init__(self, department_name: str, font_family: str):
        super().__init__()
        self.department_name = department_name
        self.font_family_name = font_family
        self.set_auto_page_break(auto=True, margin=20)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font(self.font_family_name, size=9)
        self.set_text_color(110, 110, 110)
        self.cell(0, 8, f"Emmaus Q&A — {self.department_name}", align="L")
        self.ln(10)
        self.set_draw_color(220, 220, 220)
        self.line(15, 18, 195, 18)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-15)
        self.set_font(self.font_family_name, size=9)
        self.set_text_color(120, 120, 120)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def generate_qa_pdf(
    department_name: str,
    entries: List[Dict[str, Any]],
) -> bytes:
    """
    Generate a PDF document containing the cover page and Q&A entries.
    """
    font_path = _find_unicode_font()
    font_family = "EmmausUnicode" if font_path else "Helvetica"

    pdf = EmmausPDF(department_name=department_name, font_family=font_family)
    if font_path:
        pdf.add_font(font_family, "", font_path)
        pdf.add_font(font_family, "B", font_path)

    # Cover Page
    pdf.set_margins(20, 20, 20)
    pdf.add_page()
    pdf.ln(40)
    pdf.set_font(font_family, size=24)
    pdf.set_text_color(30, 58, 138)
    pdf.set_x(20)
    pdf.multi_cell(170, 12, "EMMAUS", align="C")
    pdf.ln(4)
    pdf.set_font(font_family, size=14)
    pdf.set_text_color(75, 85, 99)
    pdf.set_x(20)
    pdf.multi_cell(170, 8, "Question & Answer Archive", align="C")
    pdf.ln(20)

    pdf.set_font(font_family, size=16)
    pdf.set_text_color(17, 24, 39)
    pdf.set_x(20)
    pdf.multi_cell(170, 10, f"Department: {department_name}", align="C")
    pdf.ln(8)

    export_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pdf.set_font(font_family, size=11)
    pdf.set_text_color(107, 114, 128)
    pdf.set_x(20)
    pdf.multi_cell(170, 7, f"Exported: {export_date}", align="C")
    pdf.set_x(20)
    pdf.multi_cell(170, 7, f"Total Questions: {len(entries)}", align="C")

    # Content Pages
    for idx, item in enumerate(entries, start=1):
        pdf.set_margins(15, 22, 15)
        pdf.add_page()

        ticket = item.get("ticket_number", f"Q-{idx}")
        dept = item.get("department_name", department_name)
        submitted_at = item.get("submitted_at", "—")
        q_text = item.get("question_text", "")
        a_text = item.get("answer_text") or "No answer recorded yet."
        expert_name = item.get("expert_name") or "—"
        answered_at = item.get("answered_at") or "—"

        pdf.set_font(font_family, size=13)
        pdf.set_text_color(30, 58, 138)
        pdf.set_x(15)
        pdf.multi_cell(180, 8, f"{idx}. [{ticket}] {dept}")
        pdf.set_font(font_family, size=9)
        pdf.set_text_color(107, 114, 128)
        pdf.set_x(15)
        pdf.multi_cell(180, 6, f"Submitted: {submitted_at}  |  Expert: {expert_name}  |  Answered: {answered_at}")
        pdf.ln(4)

        pdf.set_font(font_family, size=11)
        pdf.set_text_color(17, 24, 39)
        pdf.set_x(15)
        pdf.multi_cell(180, 6, "Question:")
        pdf.ln(1)
        pdf.set_font(font_family, size=10)
        pdf.set_text_color(31, 41, 55)
        pdf.set_x(15)
        pdf.multi_cell(180, 6, q_text)
        pdf.ln(6)

        pdf.set_font(font_family, size=11)
        pdf.set_text_color(17, 24, 39)
        pdf.set_x(15)
        pdf.multi_cell(180, 6, "Answer:")
        pdf.ln(1)
        pdf.set_font(font_family, size=10)
        pdf.set_text_color(31, 41, 55)
        pdf.set_x(15)
        pdf.multi_cell(180, 6, a_text)

    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()
