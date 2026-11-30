"""Điểm khởi chạy giao diện Streamlit của CV Scanner."""

import re
import shutil
import tempfile
from pathlib import Path

import streamlit as st
from streamlit.typing import UploadedFile

from core.ai import AIReviewError, review_cv_with_ai
from core.matching import SkillExtractorError
from core.matching.scoring import calculate_overall_score, calculate_score
from core.matching.semantic_matcher import SemanticMatchingError, match_semantic
from core.matching.skill_matcher import match_skills
from core.parser import (
    DocumentReaderError,
    PDFPasswordError,
    clean_text,
    read_document,
)
from core.report import ReportGenerationError, generate_report_pdf
from ui import render_cv_uploader
from ui.job_description import render_job_description
from ui.result import render_ai_review, render_score_summary, render_skill_requirements

st.set_page_config(
    page_title="CV Scanner",
    page_icon="📄",
    layout="wide",
)


_STYLESHEET = Path(__file__).resolve().parent / "ui" / "styles.css"
# Mốc thử nghiệm hiệu chỉnh bằng các cặp CV–JD giả lập với model E5 hiện tại.
_SIMILARITY_LOW = 0.78
_SIMILARITY_HIGH = 0.84
_ANALYSIS_KEY = "analysis_result"


def _save_uploaded_file(uploaded_file: UploadedFile) -> Path:
    """Lưu file người dùng tải lên thành file tạm và trả về đường dẫn."""
    suffix = Path(uploaded_file.name).suffix.lower()

    # Đưa con trỏ về đầu file để luôn sao chép đầy đủ nội dung.
    uploaded_file.seek(0)

    # delete=False giúp parser có thể mở lại file bằng đường dẫn trên Windows.
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        shutil.copyfileobj(uploaded_file, temp_file)
        return Path(temp_file.name)


def _analyze(cv_text: str, job_text: str) -> dict | None:
    try:
        with st.spinner("Đang so khớp kỹ năng..."):
            match_result = match_skills(cv_text, job_text)
    except SkillExtractorError as exc:
        st.error(f"Không thể so khớp kỹ năng: {exc}")
        return None

    skill_score = (
        calculate_score(match_result)["final_score"]
        if match_result["required_skills"] or match_result["preferred_skills"]
        else None
    )

    try:
        with st.spinner("Đang đối chiếu kinh nghiệm và dự án..."):
            semantic_result = match_semantic(cv_text, job_text)
    except SemanticMatchingError as exc:
        st.warning(f"{exc} Bạn vẫn có thể xem kết quả so khớp kỹ năng.")
        semantic_result = {"experience_similarity": None, "project_similarity": None}

    scores = calculate_overall_score(
        skill_score, semantic_result, low=_SIMILARITY_LOW, high=_SIMILARITY_HIGH
    )
    return {"match_result": match_result, "scores": scores}


def _report_job_title(job_text: str) -> str:
    """Lấy dòng đầu tiên của JD làm tên vị trí trong báo cáo."""
    for line in job_text.splitlines():
        title = line.strip()
        if title:
            return title[:120]
    return "Không xác định"


def _report_filename(cv_filename: str) -> str:
    """Tạo tên file PDF an toàn từ tên CV đã tải lên."""
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(cv_filename).stem).strip("-._")
    return f"bao-cao-{stem or 'cv'}.pdf"


def _get_secret_api_key() -> str | None:
    """Đọc GEMINI_API_KEY từ Streamlit secrets nếu có cấu hình."""
    try:
        value = st.secrets.get("GEMINI_API_KEY")
    except Exception:
        return None
    return str(value).strip() if value else None


def _render_analysis(analysis: dict) -> None:
    render_score_summary(analysis["scores"])
    render_skill_requirements(analysis["match_result"])

    ai_review = analysis.get("ai_review")
    if ai_review is None:
        review_trigger = st.empty()
        if review_trigger.button(
            "Nhận xét & góp ý CV",
            key="generate_ai_review",
            help="Gọi Google Gemini API để nhận xét mức độ phù hợp và gợi ý cải thiện CV.",
        ):
            try:
                with st.spinner("Đang tạo nhận xét và góp ý từ AI..."):
                    ai_review = review_cv_with_ai(
                        analysis["cv_text"],
                        analysis["job_text"],
                        analysis["scores"],
                        analysis["match_result"],
                        api_key=_get_secret_api_key(),
                    )
            except AIReviewError as exc:
                st.warning(str(exc))
            else:
                analysis["ai_review"] = ai_review
                analysis.pop("pdf_bytes", None)
                review_trigger.empty()

    if ai_review is not None:
        render_ai_review(ai_review)

    pdf_bytes = analysis.get("pdf_bytes")
    if pdf_bytes is None:
        try:
            pdf_bytes = generate_report_pdf(
                cv_filename=analysis["cv_filename"],
                job_title=analysis["job_title"],
                scores=analysis["scores"],
                match_result=analysis["match_result"],
                ai_review=analysis.get("ai_review"),
            )
        except ReportGenerationError as exc:
            st.warning(f"Không thể tạo báo cáo PDF: {exc}")
            return
        analysis["pdf_bytes"] = pdf_bytes

    st.download_button(
        "Xuất báo cáo PDF",
        data=pdf_bytes,
        file_name=_report_filename(analysis["cv_filename"]),
        mime="application/pdf",
        help="Tải báo cáo gồm điểm tổng và trạng thái từng yêu cầu kỹ năng.",
    )


def _read_cv(uploaded_file: UploadedFile) -> str | None:
    extension = Path(uploaded_file.name).suffix.lower()
    password: str | None = None
    if extension == ".pdf":
        password = st.text_input(
            "Mật khẩu PDF (nếu có)",
            type="password",
            help="Để trống nếu PDF không được bảo vệ bằng mật khẩu.",
        )

    try:
        with st.spinner("Đang đọc nội dung CV..."):
            temp_path = _save_uploaded_file(uploaded_file)
            try:
                # Từ đây trở đi parser chỉ làm việc với đường dẫn file.
                extracted_text = clean_text(read_document(temp_path, password=password or None))
            finally:
                # Luôn xóa file tạm, kể cả khi việc đọc tài liệu phát sinh lỗi.
                temp_path.unlink(missing_ok=True)
    except PDFPasswordError as exc:
        st.warning(str(exc))
    except (DocumentReaderError, OSError) as exc:
        st.error(f"Không thể đọc CV: {exc}")
    else:
        if extracted_text:
            return extracted_text
        st.warning("Không tìm thấy văn bản trong file. PDF có thể là bản scan và cần OCR.")
    return None


def main() -> None:
    st.html(_STYLESHEET)
    st.html("""
        <header class="workspace-header">
          <p>CV Scanner</p>
          <h1 class="workspace-title">So khớp CV với JD</h1>
        </header>
        """)
    with st.container(key="jd_panel"):
        st.html('<h2 class="workspace-heading">Mô tả công việc đang dùng</h2>')
        job_text = clean_text(render_job_description())

    with st.container(key="matching_workspace"):
        cv_column, analysis_column = st.columns([0.55, 0.45], gap="medium")
        with cv_column, st.container(key="cv_panel"):
            st.html('<h2 class="workspace-heading">Hồ sơ ứng viên</h2>')
            uploaded_file = render_cv_uploader()
            cv_text = _read_cv(uploaded_file) if uploaded_file is not None else None
            if cv_text is None:
                st.caption("Chưa đọc CV")
            else:
                st.success("Đã đọc CV")

        with analysis_column, st.container(key="analysis_panel"):
            st.html('<h2 class="workspace-heading">Kết quả phân tích</h2>')
            submitted = st.button(
                "Phân tích CV",
                type="primary",
                disabled=cv_text is None,
            )
            if submitted:
                # Luôn xóa kết quả cũ để tránh hiển thị dữ liệu không còn khớp.
                st.session_state.pop(_ANALYSIS_KEY, None)

                if not job_text:
                    st.warning("Hãy nhập hoặc chọn mô tả công việc trước khi phân tích.")
                elif cv_text is not None:
                    analysis = _analyze(cv_text, job_text)
                    if analysis is not None:
                        analysis.update(
                            cv_text=cv_text,
                            job_text=job_text,
                            cv_filename=uploaded_file.name,
                            job_title=_report_job_title(job_text),
                        )
                        st.session_state[_ANALYSIS_KEY] = analysis

            analysis = st.session_state.get(_ANALYSIS_KEY)
            if (
                analysis is not None
                and analysis["cv_text"] == cv_text
                and analysis["job_text"] == job_text
            ):
                _render_analysis(analysis)
            elif analysis is not None:
                st.info("CV hoặc mô tả công việc đã thay đổi. Hãy phân tích lại.")
            elif not submitted:
                if not job_text:
                    st.caption("Nhập hoặc chọn mô tả công việc để bắt đầu.")
                elif cv_text is None:
                    st.caption("Tải CV có văn bản đọc được để tiếp tục.")
                else:
                    st.caption("CV và JD đã sẵn sàng để phân tích.")


if __name__ == "__main__":
    main()
