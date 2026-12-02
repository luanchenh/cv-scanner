"""Reusable Streamlit file-upload components."""

from pathlib import Path

import streamlit as st
from streamlit.typing import UploadedFile

ALLOWED_CV_EXTENSIONS = ("pdf", "docx")
DEFAULT_MAX_UPLOAD_SIZE_MB = 10


def render_cv_uploader(
    *,
    key: str = "cv_uploader",
    max_size_mb: int = DEFAULT_MAX_UPLOAD_SIZE_MB,
) -> list[UploadedFile]:

    if max_size_mb <= 0:
        raise ValueError("max_size_mb must be greater than zero.")

    uploaded_files = st.file_uploader(
        f"Tải một hoặc nhiều CV · PDF hoặc DOCX · tối đa {max_size_mb} MB mỗi file",
        type=list(ALLOWED_CV_EXTENSIONS),
        accept_multiple_files=True,
        key=key,
        max_upload_size=max_size_mb,
    )

    max_size_bytes = max_size_mb * 1024**2
    valid_files = []
    for uploaded_file in uploaded_files:
        extension = Path(uploaded_file.name).suffix.lower().lstrip(".")
        if extension not in ALLOWED_CV_EXTENSIONS:
            st.error(f"{uploaded_file.name} · Định dạng không hợp lệ.")
        elif uploaded_file.size == 0:
            st.error(f"{uploaded_file.name} · File rỗng.")
        elif uploaded_file.size > max_size_bytes:
            st.error(f"{uploaded_file.name} · File vượt quá giới hạn {max_size_mb} MB.")
        else:
            valid_files.append(uploaded_file)

    return valid_files


__all__ = [
    "ALLOWED_CV_EXTENSIONS",
    "DEFAULT_MAX_UPLOAD_SIZE_MB",
    "render_cv_uploader",
]
