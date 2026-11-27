"""So khớp nội dung các mục CV với trách nhiệm trong JD."""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

from core.parser.section_detector import detect_jd_sections, detect_sections

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer


class SemanticMatchingError(RuntimeError):
    """Lỗi tải hoặc chạy model so khớp ngữ nghĩa."""


@lru_cache(maxsize=1)
def _load_model() -> SentenceTransformer:
    """Tải model một lần và tái sử dụng cho các CV tiếp theo."""
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer("intfloat/multilingual-e5-small")
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        raise SemanticMatchingError("Không thể tải model so khớp ngữ nghĩa.") from exc


def compare_sections(
    cv_section: str | None,
    jd_section: str | None,
) -> float | None:
    cv_text = (cv_section or "").strip()
    jd_text = (jd_section or "").strip()

    if not cv_text or not jd_text:
        return None

    model = _load_model()

    try:
        jd_vector, cv_vector = model.encode(
            [f"query: {jd_text}", f"passage: {cv_text}"],
            normalize_embeddings=True,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise SemanticMatchingError("Không thể chạy model so khớp ngữ nghĩa.") from exc

    return float(jd_vector @ cv_vector)  # Cosine similarity


def match_semantic(
    cv_text: str,
    jd_text: str,
) -> dict[str, float | None]:
    """Nhận văn bản CV và JD đã qua tiền xử lý."""
    cv_sections = detect_sections(cv_text)
    jd_sections = detect_jd_sections(jd_text)

    responsibilities = jd_sections.get("responsibilities")

    return {
        "experience_similarity": compare_sections(cv_sections.get("experience"), responsibilities),
        "project_similarity": compare_sections(cv_sections.get("projects"), responsibilities),
    }
