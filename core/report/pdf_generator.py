"""Sinh báo cáo PDF từ kết quả so khớp CV với mô tả công việc."""

from __future__ import annotations

from datetime import datetime
from html import escape
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.matching.scoring import EXPERIENCE_WEIGHT, PROJECT_WEIGHT, SKILL_WEIGHT

if TYPE_CHECKING:
    from core.ai import AIReviewResult

_FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
_FONT_REGULAR = "BeVietnamPro"
_FONT_BOLD = "BeVietnamPro-Bold"
_FONTS_REGISTERED = False

_TEXT = colors.HexColor("#17212F")
_MUTED = colors.HexColor("#5F6B7A")
_BORDER = colors.HexColor("#E1E5EA")
_CANVAS = colors.HexColor("#F7F8FA")
_SURFACE = colors.HexColor("#FFFFFF")
_ACCENT = colors.HexColor("#2457C5")
_ACCENT_SUBTLE = colors.HexColor("#EDF3FF")
_SUCCESS = colors.HexColor("#166534")
_WARNING = colors.HexColor("#92400E")


class ReportGenerationError(RuntimeError):
    """Lỗi khi không thể tạo báo cáo PDF."""


def _register_fonts() -> None:
    """Đăng ký font Unicode hỗ trợ đầy đủ dấu tiếng Việt."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return

    regular_path = _FONT_DIR / "BeVietnamPro-Regular.ttf"
    bold_path = _FONT_DIR / "BeVietnamPro-Bold.ttf"
    if not regular_path.is_file() or not bold_path.is_file():
        raise ReportGenerationError(
            "Không tìm thấy font Be Vietnam Pro trong thư mục assets/fonts."
        )

    try:
        pdfmetrics.registerFont(TTFont(_FONT_REGULAR, str(regular_path)))
        pdfmetrics.registerFont(TTFont(_FONT_BOLD, str(bold_path)))
    except Exception as exc:  # reportlab phát sinh nhiều loại lỗi khi đọc font.
        raise ReportGenerationError("Không thể nạp font cho báo cáo PDF.") from exc

    _FONTS_REGISTERED = True


def _build_styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle(
        "Body",
        fontName=_FONT_REGULAR,
        fontSize=9.5,
        leading=14,
        textColor=_TEXT,
    )
    return {
        "eyebrow": ParagraphStyle(
            "Eyebrow",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=9,
            leading=12,
            textColor=_ACCENT,
            spaceAfter=4,
        ),
        "title": ParagraphStyle(
            "Title",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=20,
            leading=26,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            parent=base,
            fontSize=10.5,
            leading=15,
            textColor=_MUTED,
        ),
        "section": ParagraphStyle(
            "Section",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=12.5,
            leading=17,
            spaceAfter=2,
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base,
            fontSize=8.5,
            leading=12,
            textColor=_MUTED,
        ),
        "note": ParagraphStyle(
            "Note",
            parent=base,
            fontSize=8.5,
            leading=13,
            textColor=_MUTED,
            spaceAfter=3,
        ),
        "score_label": ParagraphStyle(
            "ScoreLabel",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=9,
            leading=12,
            textColor=_MUTED,
        ),
        "score_value": ParagraphStyle(
            "ScoreValue",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=30,
            leading=34,
            textColor=_TEXT,
        ),
        "score_missing": ParagraphStyle(
            "ScoreMissing",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=12,
            leading=17,
            textColor=_MUTED,
        ),
        "cell": ParagraphStyle("Cell", parent=base, fontSize=8.8, leading=12.5),
        "cell_bold": ParagraphStyle(
            "CellBold", parent=base, fontName=_FONT_BOLD, fontSize=8.8, leading=12.5
        ),
        "table_header": ParagraphStyle(
            "TableHeader",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=8.5,
            leading=12,
            textColor=_TEXT,
        ),
        "group": ParagraphStyle(
            "Group",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=8.5,
            leading=12,
            textColor=_MUTED,
        ),
        "found": ParagraphStyle(
            "Found",
            parent=base,
            fontSize=8.5,
            leading=12.5,
            textColor=_SUCCESS,
        ),
        "missing": ParagraphStyle(
            "Missing",
            parent=base,
            fontSize=8.5,
            leading=12.5,
            textColor=_WARNING,
        ),
        "breakdown_label": ParagraphStyle(
            "BreakdownLabel", parent=base, fontSize=8.8, leading=13, textColor=_MUTED
        ),
        "breakdown_value": ParagraphStyle(
            "BreakdownValue",
            parent=base,
            fontName=_FONT_BOLD,
            fontSize=8.8,
            leading=13,
            alignment=2,
        ),
    }


def _format_score(score: float | None) -> str:
    if score is None:
        return "Chưa đủ dữ liệu"
    return f"{score:.2f}/100"


def _format_short_score(score: float | None) -> str:
    if score is None:
        return "—"
    return f"{score:.2f}"


def _score_bar(score: float, width: float) -> Drawing:
    """Vẽ thanh tiến trình mảnh cho điểm tổng."""
    height = 5
    drawing = Drawing(width, height)
    drawing.add(Rect(0, 0, width, height, fillColor=_ACCENT_SUBTLE, strokeColor=None))
    filled = width * min(max(score, 0.0), 100.0) / 100
    if filled > 0:
        drawing.add(Rect(0, 0, filled, height, fillColor=_ACCENT, strokeColor=None))
    return drawing


def _score_card(
    scores: dict[str, float | None],
    styles: dict[str, ParagraphStyle],
    width: float,
) -> Table:
    overall = scores["overall_score"]

    left: list = [
        Paragraph("ĐIỂM TỔNG", styles["score_label"]),
        Spacer(1, 4),
        Paragraph(
            "Chưa đủ dữ liệu" if overall is None else f"{overall:g}<font size=13>/100</font>",
            styles["score_value"] if overall is not None else styles["score_missing"],
        ),
    ]
    if overall is not None:
        left.extend([Spacer(1, 5), _score_bar(overall, 52 * mm)])
    left.extend(
        [
            Spacer(1, 5),
            Paragraph(
                (
                    "Thang điểm 0–100"
                    if overall is not None
                    else "Cần đủ điểm kỹ năng, kinh nghiệm và dự án"
                ),
                styles["small"],
            ),
        ]
    )

    breakdown_rows = []
    for label, key, weight in (
        ("Kỹ năng", "skill_score", SKILL_WEIGHT),
        ("Kinh nghiệm", "experience_score", EXPERIENCE_WEIGHT),
        ("Dự án", "project_score", PROJECT_WEIGHT),
    ):
        breakdown_rows.append(
            [
                Paragraph(f"{label} · {weight:.0%}", styles["breakdown_label"]),
                Paragraph(_format_score(scores[key]), styles["breakdown_value"]),
            ]
        )

    card_padding = 14
    right_width = width * 0.5
    breakdown_width = right_width - 2 * card_padding * mm
    breakdown = Table(
        breakdown_rows,
        colWidths=[breakdown_width * 0.58, breakdown_width * 0.42],
        hAlign="RIGHT",
    )
    breakdown.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LINEBELOW", (0, 0), (-1, -2), 0.4, _BORDER),
            ]
        )
    )

    card = Table(
        [[left, breakdown]],
        colWidths=[width - right_width, right_width],
        hAlign="LEFT",
    )
    card.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _CANVAS),
                ("BOX", (0, 0), (-1, -1), 0.6, _BORDER),
                ("ROUNDEDCORNERS", [6, 6, 6, 6]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), card_padding),
                ("RIGHTPADDING", (0, 0), (-1, -1), card_padding),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    return card


def _requirements_table(
    match_result: dict[str, list[str]],
    styles: dict[str, ParagraphStyle],
    width: float,
) -> Table | None:
    groups = []
    for label, group_key in (
        ("Bắt buộc", "required"),
        ("Ưu tiên", "preferred"),
        ("Khác", "other"),
    ):
        skills = match_result[f"{group_key}_skills"]
        if skills:
            groups.append((label, group_key, skills))

    if not groups:
        return None

    rows: list[list] = [
        [
            Paragraph("Kỹ năng trong JD", styles["table_header"]),
            Paragraph("Trạng thái", styles["table_header"]),
        ]
    ]
    commands: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), _ACCENT_SUBTLE),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, _BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]

    row_index = 1
    for label, group_key, skills in groups:
        matched = set(match_result[f"matched_{group_key}"])
        rows.append(
            [
                Paragraph(f"{label} · Khớp {len(matched)}/{len(skills)}", styles["group"]),
                "",
            ]
        )
        commands.extend(
            [
                ("SPAN", (0, row_index), (-1, row_index)),
                ("BACKGROUND", (0, row_index), (-1, row_index), _CANVAS),
                ("TOPPADDING", (0, row_index), (-1, row_index), 4),
                ("BOTTOMPADDING", (0, row_index), (-1, row_index), 4),
            ]
        )
        row_index += 1

        for skill in skills:
            if skill in matched:
                status = Paragraph("Tìm thấy trong CV", styles["found"])
            else:
                status = Paragraph("Chưa tìm thấy", styles["missing"])
            rows.append([Paragraph(escape(skill), styles["cell"]), status])
            commands.append(("LINEBELOW", (0, row_index), (-1, row_index), 0.4, _BORDER))
            row_index += 1

    table = Table(
        rows,
        colWidths=[width * 0.6, width * 0.4],
        repeatRows=1,
        hAlign="LEFT",
    )
    table.setStyle(TableStyle(commands))
    return table


def _section(
    title: str,
    styles: dict[str, ParagraphStyle],
) -> list:
    return [
        CondPageBreak(45 * mm),
        Spacer(1, 16),
        Paragraph(title, styles["section"]),
        Spacer(1, 2),
        HRFlowable(width="100%", thickness=0.6, color=_BORDER, spaceBefore=0, spaceAfter=7),
    ]


def _ai_review_flowables(
    ai_review: AIReviewResult,
    styles: dict[str, ParagraphStyle],
) -> list:
    bullet_style = ParagraphStyle(
        "AIBullet",
        parent=styles["cell"],
        leftIndent=10,
        firstLineIndent=-7,
        spaceAfter=3,
    )
    subheading_style = ParagraphStyle(
        "AISubheading",
        parent=styles["cell_bold"],
        spaceBefore=6,
        spaceAfter=3,
    )

    flowables: list = []
    if ai_review["summary"]:
        flowables.append(Paragraph(escape(ai_review["summary"]), styles["cell"]))

    for heading, field in (
        ("Điểm phù hợp nổi bật", "strengths"),
        ("Điểm cần bổ sung hoặc làm rõ", "gaps"),
        ("Góp ý chỉnh sửa CV", "suggestions"),
    ):
        items = ai_review[field]
        if not items:
            continue
        flowables.append(Paragraph(heading, subheading_style))
        for item in items:
            flowables.append(Paragraph(f"• {escape(item)}", bullet_style))

    flowables.extend(
        [
            Spacer(1, 4),
            Paragraph(
                "Nhận xét từ AI được sinh tự động dựa trên văn bản CV và JD, "
                "chỉ mang tính tham khảo.",
                styles["small"],
            ),
        ]
    )
    return flowables


def _draw_footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setStrokeColor(_BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(doc.leftMargin, 14 * mm, A4[0] - doc.rightMargin, 14 * mm)
    canvas.setFont(_FONT_REGULAR, 7.5)
    canvas.setFillColor(_MUTED)
    canvas.drawString(doc.leftMargin, 10 * mm, "CV Scanner · Báo cáo phân tích CV")
    canvas.drawRightString(A4[0] - doc.rightMargin, 10 * mm, f"Trang {doc.page}")
    canvas.restoreState()


def generate_report_pdf(
    *,
    cv_filename: str,
    job_title: str,
    scores: dict[str, float | None],
    match_result: dict[str, list[str]],
    ai_review: AIReviewResult | None = None,
    generated_at: datetime | None = None,
) -> bytes:
    """Tạo báo cáo PDF và trả về nội dung file dưới dạng bytes."""
    _register_fonts()
    styles = _build_styles()

    generated_at = generated_at or datetime.now()
    job_title = (job_title or "").strip() or "Không xác định"
    cv_filename = (cv_filename or "").strip() or "Không xác định"

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title="Báo cáo phân tích CV",
        author="CV Scanner",
        subject="So khớp CV với mô tả công việc",
    )
    width = doc.width

    story: list = [
        Paragraph("CV SCANNER", styles["eyebrow"]),
        Paragraph("Báo cáo phân tích CV", styles["title"]),
        Paragraph("So khớp hồ sơ ứng viên với mô tả công việc", styles["subtitle"]),
        Spacer(1, 14),
    ]

    metadata = Table(
        [
            [
                Paragraph("Hồ sơ", styles["cell_bold"]),
                Paragraph(escape(cv_filename), styles["cell"]),
                Paragraph("Vị trí", styles["cell_bold"]),
                Paragraph(escape(job_title), styles["cell"]),
            ],
            [
                Paragraph("Thời gian tạo", styles["cell_bold"]),
                Paragraph(generated_at.strftime("%d/%m/%Y %H:%M"), styles["cell"]),
                Paragraph("Phạm vi", styles["cell_bold"]),
                Paragraph("Mức độ khớp CV–JD", styles["cell"]),
            ],
        ],
        colWidths=[24 * mm, width * 0.36, 24 * mm, width - 48 * mm - width * 0.36],
        hAlign="LEFT",
    )
    metadata.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(metadata)

    story.extend(_section("Tổng quan điểm", styles))
    story.append(_score_card(scores, styles, width))

    total_required = len(match_result["required_skills"])
    total_preferred = len(match_result["preferred_skills"])
    total_other = len(match_result["other_skills"])
    total_skills = total_required + total_preferred + total_other
    matched = (
        len(match_result["matched_required"])
        + len(match_result["matched_preferred"])
        + len(match_result["matched_other"])
    )
    if total_skills:
        story.extend(
            [
                Spacer(1, 8),
                Paragraph(
                    f"Đã nhận diện <b>{len(match_result['cv_skills'])}</b> kỹ năng trong CV; "
                    f"tìm thấy <b>{matched}/{total_skills}</b> yêu cầu kỹ năng của JD.",
                    styles["small"],
                ),
            ]
        )

    story.extend(_section("Yêu cầu kỹ năng", styles))
    requirements = _requirements_table(match_result, styles, width)
    if requirements is None:
        story.append(
            Paragraph("Chưa nhận diện được kỹ năng nào trong mô tả công việc.", styles["note"])
        )
    else:
        story.append(requirements)

    extra_skills = match_result["extra_skills"]
    if extra_skills:
        story.extend(_section("Kỹ năng khác trong CV", styles))
        story.append(
            Paragraph(
                ", ".join(escape(skill) for skill in extra_skills),
                styles["cell"],
            )
        )

    if ai_review is not None:
        story.extend(_section("Nhận xét và góp ý cải thiện CV (AI)", styles))
        story.extend(_ai_review_flowables(ai_review, styles))

    story.extend(_section("Cách tính điểm và lưu ý", styles))
    story.append(
        Paragraph(
            f"Điểm tổng = {SKILL_WEIGHT:.0%} kỹ năng + {EXPERIENCE_WEIGHT:.0%} kinh nghiệm "
            f"+ {PROJECT_WEIGHT:.0%} dự án. Điểm kỹ năng dựa trên tỷ lệ kỹ năng bắt buộc và "
            "ưu tiên xuất hiện trong CV. Điểm kinh nghiệm và dự án dựa trên độ tương đồng "
            "ngữ nghĩa giữa các mục tương ứng trong CV với phần trách nhiệm của JD.",
            styles["note"],
        )
    )
    story.append(
        Paragraph(
            "Điểm tổng chỉ được tính khi cả ba thành phần đều có đủ dữ liệu. "
            "“Chưa tìm thấy” nghĩa là chưa nhận diện được trong văn bản CV, "
            "không đồng nghĩa ứng viên không có kỹ năng đó.",
            styles["note"],
        )
    )
    story.append(
        Paragraph(
            "Kết quả được tạo tự động và phản ánh mức độ khớp CV–JD, không phải đánh giá "
            "chất lượng ứng viên hay xác suất tuyển dụng. Người tuyển dụng cần xác minh lại "
            "thông tin trước khi ra quyết định.",
            styles["note"],
        )
    )

    try:
        doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    except Exception as exc:
        raise ReportGenerationError("Không thể tạo báo cáo PDF.") from exc

    return buffer.getvalue()
