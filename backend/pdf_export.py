"""
backend/pdf_export.py - Pure-Python PDF 1.4 Per-Student Feedback Sheet Generator for StepCheck.
"""

import textwrap
from typing import Any, Dict, List


def _esc(text: str) -> str:
    safe = str(text).encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class _PDFCanvas:
    def __init__(self):
        self.width = 612
        self.height = 792
        self.margin = 42
        self.pages: List[List[str]] = [[]]
        self.y = self.height - self.margin

    def new_page(self) -> None:
        self.pages.append([])
        self.y = self.height - self.margin

    def ensure_space(self, needed: float) -> None:
        if self.y - needed < self.margin + 18:
            self.new_page()

    def draw_rect(self, x: float, y: float, w: float, h: float, fill_rgb=None, stroke_rgb=None, lw: float = 0.8) -> None:
        cmds = ["q", f"{lw:.2f} w"]
        if fill_rgb is not None:
            cmds.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg")
        if stroke_rgb is not None:
            cmds.append(f"{stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG")
        op = "B" if (fill_rgb and stroke_rgb) else ("f" if fill_rgb else "S")
        cmds.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {op}")
        cmds.append("Q")
        self.pages[-1].append("\n".join(cmds))

    def draw_line(self, x1: float, y1: float, x2: float, y2: float, rgb=(0.06, 0.16, 0.29), lw: float = 1.0) -> None:
        self.pages[-1].append(
            f"q {lw:.2f} w {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} RG {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S Q"
        )

    def draw_text(self, x: float, y: float, text: str, font: str = "F1", size: int = 10, rgb=(0.0, 0.0, 0.0)) -> None:
        cmd = f"BT /{font} {size} Tf {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} rg {x:.2f} {y:.2f} Td ({_esc(text)}) Tj ET"
        self.pages[-1].append(cmd)

    def add_wrapped(
        self,
        text: str,
        x: float,
        font: str = "F1",
        size: int = 9,
        max_chars: int = 92,
        leading: float = 12.0,
        rgb=(0.0, 0.0, 0.0),
    ) -> None:
        for para in str(text).splitlines() or [""]:
            for line in textwrap.wrap(para, width=max_chars) or [""]:
                self.ensure_space(leading)
                self.draw_text(x, self.y, line, font=font, size=size, rgb=rgb)
                self.y -= leading

    def build_bytes(self) -> bytes:
        objects: List[bytes] = [
            b"",
            b"",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
        ]
        page_nums: List[int] = []
        next_num = 6
        for cmds in self.pages:
            stream_bytes = "\n".join(cmds).encode("latin-1", errors="replace")
            p_num, c_num = next_num, next_num + 1
            next_num += 2
            page_nums.append(p_num)
            objects.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.width} {self.height}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> /Contents {c_num} 0 R >>".encode("ascii")
            )
            objects.append(
                f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream"
            )
        kids = " ".join(f"{n} 0 R" for n in page_nums)
        objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
        objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_nums)} >>".encode("ascii")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for idx, obj in enumerate(objects, 1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            out.extend(obj)
            out.extend(b"\nendobj\n")
        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        out.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
        return bytes(out)


def generate_student_feedback_pdf(script: Dict[str, Any], question: Dict[str, Any]) -> bytes:
    """Render a StepCheck per-student step-by-step feedback sheet as PDF bytes."""
    pdf = _PDFCanvas()
    navy = (0.06, 0.16, 0.29)
    black = (0.07, 0.09, 0.13)
    muted = (0.32, 0.36, 0.42)
    light_bg = (0.95, 0.97, 0.99)
    border = (0.78, 0.82, 0.88)

    grading = script.get("grading", {})
    breakdown = grading.get("breakdown", {})
    rubric = grading.get("rubric", {})

    # Banner
    pdf.draw_rect(pdf.margin, pdf.y - 44, pdf.width - 2 * pdf.margin, 50, fill_rgb=navy, stroke_rgb=navy)
    pdf.draw_text(pdf.margin + 14, pdf.y - 16, "StepCheck  |  Evaluator Script Feedback Sheet", font="F2", size=14, rgb=(1, 1, 1))
    pdf.draw_text(
        pdf.margin + 14,
        pdf.y - 33,
        "Discrete Mathematics Exam Script Verification (UNSAT & Rewrite-Rule Engine)",
        font="F1",
        size=9,
        rgb=(0.88, 0.92, 0.98),
    )
    pdf.y -= 64

    # Metadata
    pdf.draw_rect(pdf.margin, pdf.y - 54, pdf.width - 2 * pdf.margin, 54, fill_rgb=light_bg, stroke_rgb=border)
    pdf.draw_text(pdf.margin + 10, pdf.y - 16, f"Student: {script.get('student_name')} ({script.get('student_id')})", font="F2", size=10, rgb=black)
    pdf.draw_text(pdf.margin + 350, pdf.y - 16, f"Script ID: {script.get('id')}", font="F3", size=9, rgb=muted)
    pdf.draw_text(pdf.margin + 10, pdf.y - 31, f"Question: {question.get('title', script.get('question_id'))} [{question.get('type')}]", font="F1", size=9, rgb=black)
    status_lbl = "Confirmed by Evaluator" if script.get("evaluator_confirmed") else "AI Proposed (Pending Confirmation)"
    pdf.draw_text(pdf.margin + 10, pdf.y - 46, f"Status: {status_lbl}   |   ECF Used: {'Yes' if grading.get('ecf_used') else 'No'}", font="F1", size=8, rgb=navy)
    pdf.y -= 72

    # Score Breakdown
    pdf.draw_text(pdf.margin, pdf.y, "1. Marks Breakdown", font="F2", size=12, rgb=navy)
    pdf.y -= 6
    pdf.draw_line(pdf.margin, pdf.y, pdf.width - pdf.margin, pdf.y, rgb=navy)
    pdf.y -= 16

    pdf.draw_text(
        pdf.margin,
        pdf.y,
        f"Total Awarded: {grading.get('total_awarded', 0)} / {grading.get('total_max', 0)}   "
        f"(Steps: {breakdown.get('step_marks', 0)}/{rubric.get('step_marks', 0)}, "
        f"Method: {breakdown.get('method_marks', 0)}/{rubric.get('method_marks', 0)}, "
        f"Final: {breakdown.get('final_answer_marks', 0)}/{rubric.get('final_answer_marks', 0)}, "
        f"Pres: {breakdown.get('presentation_marks', 0)}/{rubric.get('presentation_marks', 0)})",
        font="F2",
        size=9,
        rgb=black,
    )
    pdf.y -= 14
    if breakdown.get("method_reason"):
        pdf.add_wrapped(f"Method: {breakdown.get('method_reason')}", pdf.margin + 6, font="F1", size=8, leading=11, rgb=muted)
    if breakdown.get("final_reason"):
        pdf.add_wrapped(f"Final Answer: {breakdown.get('final_reason')}", pdf.margin + 6, font="F1", size=8, leading=11, rgb=muted)
    if grading.get("evaluator_note"):
        pdf.add_wrapped(f"Evaluator Note: {grading.get('evaluator_note')}", pdf.margin + 6, font="F2", size=8, leading=11, rgb=navy)
    pdf.y -= 8

    # Step-by-Step Timeline
    pdf.ensure_space(40)
    pdf.draw_text(pdf.margin, pdf.y, "2. Step-by-Step Verification Timeline", font="F2", size=12, rgb=navy)
    pdf.y -= 6
    pdf.draw_line(pdf.margin, pdf.y, pdf.width - pdf.margin, pdf.y, rgb=navy)
    pdf.y -= 16

    for st in grading.get("steps", []):
        pdf.ensure_space(56)
        hdr = (
            f"Line {st.get('line_num')}: [{st.get('verdict')}]   "
            f"Marks: {st.get('marks_awarded', 0)} / {st.get('marks_max', 0)}"
        )
        if st.get("overridden"):
            hdr += " (Evaluator Override)"
        pdf.draw_text(pdf.margin, pdf.y, hdr, font="F2", size=9, rgb=navy)
        pdf.y -= 13

        pdf.add_wrapped(f"Formula: {st.get('formula', '')}", pdf.margin + 10, font="F3", size=9, max_chars=84, leading=12, rgb=black)
        laws_line = f"Cited: {st.get('cited_law') or '-'}   |   Detected: {', '.join(st.get('detected_laws') or []) or 'None'}"
        pdf.add_wrapped(laws_line, pdf.margin + 10, font="F1", size=8, leading=11, rgb=muted)
        pdf.add_wrapped(f"Reason: {st.get('reason', '')}", pdf.margin + 10, font="F1", size=8, leading=11, rgb=black)

        if st.get("counterexample"):
            pdf.add_wrapped(
                f"Counterexample: {st.get('counterexample')} (before={st.get('eval_before')}, after={st.get('eval_after')})",
                pdf.margin + 10,
                font="F3",
                size=8,
                max_chars=84,
                leading=11,
                rgb=navy,
            )
        err_cls = st.get("error_classification")
        if err_cls:
            pdf.add_wrapped(
                f"Mistake: {err_cls.get('mistake_label')} | Suggested: {err_cls.get('suggested_correction')}",
                pdf.margin + 10,
                font="F1",
                size=8,
                leading=11,
                rgb=black,
            )
        if st.get("evaluator_comment"):
            pdf.add_wrapped(
                f"Evaluator Comment: {st.get('evaluator_comment')}",
                pdf.margin + 10,
                font="F2",
                size=8,
                leading=11,
                rgb=navy,
            )
        pdf.y -= 6

    return pdf.build_bytes()
