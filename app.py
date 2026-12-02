"""Điểm khởi chạy giao diện Streamlit của CV Scanner."""

import re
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
_ANALYSIS_KEY = "batch_analysis"


def _analyze(cv_text: str, job_text: str) -> dict:
    match_result = match_skills(cv_text, job_text)
    skill_score = (
        calculate_score(match_result)["final_score"]
        if match_result["required_skills"] or match_result["preferred_skills"]
        else None
    )

    warning = None
    try:
        semantic_result = match_semantic(cv_text, job_text)
    except SemanticMatchingError as exc:
        warning = f"{exc} Bạn vẫn có thể xem kết quả so khớp kỹ năng."
        semantic_result = {"experience_similarity": None, "project_similarity": None}

    scores = calculate_overall_score(
        skill_score, semantic_result, low=_SIMILARITY_LOW, high=_SIMILARITY_HIGH
    )
    return {"match_result": match_result, "scores": scores, "warning": warning}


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
    file_id = analysis["file_id"]
    if analysis["warning"]:
        st.warning(analysis["warning"])
    render_score_summary(analysis["scores"])
    render_skill_requirements(analysis["match_result"])

    ai_review = analysis.get("ai_review")
    if ai_review is None:
        review_trigger = st.empty()
        if review_trigger.button(
            "Nhận xét & góp ý CV",
            key=f"generate_ai_review_{file_id}",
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
        key=f"download_report_{file_id}",
        data=pdf_bytes,
        file_name=_report_filename(analysis["cv_filename"]),
        mime="application/pdf",
        help="Tải báo cáo gồm điểm tổng và trạng thái từng yêu cầu kỹ năng.",
    )


def _read_cv(uploaded_file: UploadedFile, password: str | None) -> str:
    suffix = Path(uploaded_file.name).suffix.lower()
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir) / f"cv{suffix}"
        temp_path.write_bytes(uploaded_file.getbuffer())
        cv_text = clean_text(read_document(temp_path, password=password or None))

    if not cv_text:
        raise DocumentReaderError("Không tìm thấy văn bản trong file. PDF scan có thể cần OCR.")
    return cv_text


def _mark_analysis_stale() -> None:
    batch = st.session_state.get(_ANALYSIS_KEY)
    if batch is not None:
        batch["stale"] = True


def _render_pdf_passwords(uploaded_files: list[UploadedFile]) -> dict[str, str]:
    pdf_files = [
        (index, file)
        for index, file in enumerate(uploaded_files, start=1)
        if Path(file.name).suffix.lower() == ".pdf"
    ]
    passwords = {}
    if pdf_files:
        with st.expander("Mật khẩu PDF (nếu có)"):
            for index, uploaded_file in pdf_files:
                passwords[uploaded_file.file_id] = st.text_input(
                    f"{index}. {uploaded_file.name}",
                    type="password",
                    key=f"pdf_password_{uploaded_file.file_id}",
                    on_change=_mark_analysis_stale,
                )
    return passwords


def _analyze_batch(
    uploaded_files: list[UploadedFile], passwords: dict[str, str], job_text: str
) -> tuple[list[dict], list[str]]:
    results = []
    errors = []
    job_title = _report_job_title(job_text)
    progress = st.progress(0)
    try:
        for index, uploaded_file in enumerate(uploaded_files, start=1):
            filename = uploaded_file.name
            progress.progress(
                (index - 1) / len(uploaded_files),
                text=f"Đang xử lý {index}/{len(uploaded_files)} · {filename}",
            )
            try:
                cv_text = _read_cv(uploaded_file, passwords.get(uploaded_file.file_id))
                analysis = _analyze(cv_text, job_text)
            except (DocumentReaderError, OSError, SkillExtractorError) as exc:
                errors.append(f"{index}. {filename} · {exc}")
                continue
            analysis.update(
                file_id=uploaded_file.file_id,
                cv_text=cv_text,
                job_text=job_text,
                cv_filename=filename,
                job_title=job_title,
                upload_index=index,
            )
            results.append(analysis)
    finally:
        progress.empty()
    return results, errors


def _result_label(analysis: dict) -> str:
    score = analysis["scores"]["overall_score"]
    score_label = "Chưa có điểm tổng" if score is None else f"{score:g}/100"
    return f'{analysis["upload_index"]}. {analysis["cv_filename"]} · {score_label}'


def _render_batch(batch: dict) -> None:
    results = batch["results"]
    st.caption(f'Đã phân tích {len(results)}/{len(batch["file_ids"])} CV.')
    for error in batch["errors"]:
        st.warning(error)
    if not results:
        return

    selected = st.selectbox(
        "CV đang xem",
        options=range(len(results)),
        format_func=lambda index: _result_label(results[index]),
        key="selected_cv_result",
    )
    _render_analysis(results[selected])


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
            uploaded_files = render_cv_uploader()
            passwords = _render_pdf_passwords(uploaded_files)

        file_ids = tuple(file.file_id for file in uploaded_files)

        with analysis_column, st.container(key="analysis_panel"):
            st.html('<h2 class="workspace-heading">Kết quả phân tích</h2>')
            submitted = st.button(
                "Phân tích CV",
                type="primary",
                disabled=not uploaded_files,
            )
            if submitted:
                st.session_state.pop(_ANALYSIS_KEY, None)

                if not job_text:
                    st.warning("Hãy nhập hoặc chọn mô tả công việc trước khi phân tích.")
                elif uploaded_files:
                    results, errors = _analyze_batch(uploaded_files, passwords, job_text)
                    st.session_state[_ANALYSIS_KEY] = {
                        "file_ids": file_ids,
                        "job_text": job_text,
                        "results": results,
                        "errors": errors,
                        "stale": False,
                    }
                    st.session_state.pop("selected_cv_result", None)

            batch = st.session_state.get(_ANALYSIS_KEY)
            if batch is not None:
                if batch["stale"] or batch["file_ids"] != file_ids or batch["job_text"] != job_text:
                    st.info("CV, mật khẩu PDF hoặc mô tả công việc đã thay đổi. Hãy phân tích lại.")
                else:
                    _render_batch(batch)
            elif not submitted:
                if not job_text:
                    st.caption("Nhập hoặc chọn mô tả công việc để bắt đầu.")
                elif not uploaded_files:
                    st.caption("Tải ít nhất một CV để tiếp tục.")
                else:
                    st.caption("CV và JD đã sẵn sàng để phân tích.")


if __name__ == "__main__":
    main()
