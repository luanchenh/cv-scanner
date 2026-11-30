"""Gọi Google Gemini API để nhận xét mức độ phù hợp và góp ý cải thiện CV."""

from __future__ import annotations

import json
import os
from typing import TypedDict

from dotenv import load_dotenv
from pydantic import BaseModel, Field

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
_FALLBACK_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
)
_MAX_TEXT_CHARS = 20_000

_SYSTEM_INSTRUCTION = (
    "Bạn là chuyên gia rà soát hồ sơ tuyển dụng (CV) khách quan, thực tế.\n"
    "Nhiệm vụ của bạn là đối chiếu nội dung CV với mô tả công việc (JD) và kết quả so khớp "
    "kỹ năng để đưa ra nhận xét và góp ý chỉnh sửa CV thiết thực.\n\n"
    "Quy tắc bắt buộc:\n"
    "1. Viết hoàn toàn bằng tiếng Việt tự nhiên, súc tích, rõ ràng; giữ nguyên thuật ngữ "
    "chuyên môn tiếng Anh khi cần thiết.\n"
    "2. Chỉ dựa trên thông tin thực tế có trong CV và JD được cung cấp. Tuyệt đối không "
    "bịa đặt kinh nghiệm, dự án, số liệu hay kỹ năng.\n"
    '3. Phân biệt rõ "chưa đề cập / chưa tìm thấy bằng chứng trong CV" với việc khẳng định '
    "ứng viên không có năng lực đó.\n"
    "4. Không đưa ra quyết định tuyển dụng hay loại hồ sơ tự động; không nhận xét về đặc điểm "
    "cá nhân nhạy cảm (tuổi tác, giới tính, ngoại hình, tình trạng hôn nhân...).\n"
    "5. Phần góp ý cải thiện CV phải cụ thể, có tính hành động (cách bổ sung từ khóa kỹ năng "
    "thật sự có, cách lượng hóa kết quả dự án/kinh nghiệm, cách làm rõ vai trò liên quan tới JD)."
)


class AIReviewError(RuntimeError):
    """Lỗi cấu hình hoặc gọi API nhận xét CV bằng AI."""


class AIReviewResult(TypedDict):
    """Cấu trúc kết quả nhận xét và góp ý CV từ AI."""

    summary: str
    strengths: list[str]
    gaps: list[str]
    suggestions: list[str]


class _AIReviewSchema(BaseModel):
    summary: str = Field(
        description="Nhận xét tổng quan ngắn gọn (2-3 câu) về mức độ khớp giữa CV và JD."
    )
    strengths: list[str] = Field(
        description=(
            "Danh sách 2-4 điểm mạnh hoặc kinh nghiệm/kỹ năng phù hợp có bằng chứng trong CV."
        )
    )
    gaps: list[str] = Field(
        description=(
            "Danh sách 2-4 yêu cầu trong JD chưa tìm thấy bằng chứng hoặc trình bày còn mờ nhạt."
        )
    )
    suggestions: list[str] = Field(
        description=(
            "Danh sách 3-5 góp ý cụ thể để chỉnh sửa, bổ sung và cải thiện CV sát với JD hơn."
        )
    )


def _format_score_line(scores: dict[str, float | None]) -> str:
    parts = []
    for label, key in (
        ("Điểm tổng", "overall_score"),
        ("Kỹ năng", "skill_score"),
        ("Kinh nghiệm", "experience_score"),
        ("Dự án", "project_score"),
    ):
        val = scores.get(key)
        parts.append(f"{label}: {'Chưa đủ dữ liệu' if val is None else f'{val:.2f}/100'}")
    return " | ".join(parts)


def _build_prompt(
    cv_text: str,
    job_text: str,
    scores: dict[str, float | None],
    match_result: dict[str, list[str]],
) -> str:
    req_matched = set(match_result.get("matched_required", []))
    req_missing = [s for s in match_result.get("required_skills", []) if s not in req_matched]

    pref_matched = set(match_result.get("matched_preferred", []))
    pref_missing = [s for s in match_result.get("preferred_skills", []) if s not in pref_matched]

    matched_list = ", ".join(sorted(req_matched | pref_matched)) or "Không có"
    missing_req_str = ", ".join(req_missing) or "Không có"
    missing_pref_str = ", ".join(pref_missing) or "Không có"

    return (
        "Hãy phân tích mức độ phù hợp của CV với JD dưới đây và đưa ra góp ý cải thiện CV.\n\n"
        f"=== TÓM TẮT ĐỐI CHIẾU HỆ THỐNG ===\n"
        f"- {_format_score_line(scores)}\n"
        f"- Kỹ năng khớp trong CV: {matched_list}\n"
        f"- Kỹ năng bắt buộc chưa tìm thấy trong CV: {missing_req_str}\n"
        f"- Kỹ năng ưu tiên chưa tìm thấy trong CV: {missing_pref_str}\n\n"
        f"=== MÔ TẢ CÔNG VIỆC (JD) ===\n"
        f"{job_text[:_MAX_TEXT_CHARS]}\n\n"
        f"=== NỘI DUNG CV ===\n"
        f"{cv_text[:_MAX_TEXT_CHARS]}"
    )


def _clean_items(items: list[str]) -> list[str]:
    cleaned: list[str] = []
    for item in items:
        text = item.strip().lstrip("-•* ").strip()
        if text:
            cleaned.append(text)
    return cleaned


def _should_try_fallback(exc: Exception) -> bool:
    lowered = str(exc).lower()
    if "api_key_invalid" in lowered or "api key not valid" in lowered or "401" in lowered:
        return False
    if "403" in lowered or "permission_denied" in lowered:
        return False
    return any(
        token in lowered
        for token in (
            "404",
            "not_found",
            "not found",
            "429",
            "resource_exhausted",
            "503",
            "unavailable",
        )
    )


def _translate_api_error(exc: Exception) -> str:
    message = str(exc)
    lowered = message.lower()
    if "api_key_invalid" in lowered or "api key not valid" in lowered or "401" in lowered:
        return "GEMINI_API_KEY không hợp lệ. Vui lòng kiểm tra lại khóa API trong file .env."
    if "403" in lowered or "permission_denied" in lowered:
        return "Khóa GEMINI_API_KEY không có quyền truy cập model đã chọn."
    if "503" in lowered or "unavailable" in lowered or "high demand" in lowered:
        return "Máy chủ Gemini đang quá tải tạm thời. Vui lòng bấm thử lại sau vài giây."
    if "429" in lowered or "resource_exhausted" in lowered or "quota" in lowered:
        return "Đã vượt giới hạn lượt gọi Gemini API (quota/rate limit). Vui lòng thử lại sau."
    if "not found" in lowered or "404" in lowered:
        return (
            "Model Gemini được cấu hình không khả dụng cho tài khoản này. "
            "Hãy kiểm tra GEMINI_MODEL."
        )
    return "Không thể nhận phản hồi từ Gemini API. Vui lòng kiểm tra kết nối mạng và thử lại."


def review_cv_with_ai(
    cv_text: str,
    job_text: str,
    scores: dict[str, float | None],
    match_result: dict[str, list[str]],
    *,
    api_key: str | None = None,
    model_name: str | None = None,
) -> AIReviewResult:
    """Gửi CV, JD và kết quả đối chiếu tới Gemini API để lấy nhận xét và góp ý."""
    load_dotenv(override=True)

    resolved_key = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    if not resolved_key:
        raise AIReviewError(
            "Chưa cấu hình GEMINI_API_KEY. Hãy thêm khóa API vào file .env rồi thử lại."
        )

    resolved_model = (model_name or os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise AIReviewError(
            "Chưa cài đặt thư viện google-genai. Hãy chạy: pip install -r requirements.txt"
        ) from exc

    prompt = _build_prompt(cv_text, job_text, scores, match_result)
    candidate_models = list(dict.fromkeys([resolved_model, *_FALLBACK_MODELS]))

    client = genai.Client(
        api_key=resolved_key,
        http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1)),
    )
    config = types.GenerateContentConfig(
        system_instruction=_SYSTEM_INSTRUCTION,
        response_mime_type="application/json",
        response_schema=_AIReviewSchema,
        temperature=0.3,
    )

    response = None
    last_exc: Exception | None = None
    for candidate in candidate_models:
        try:
            response = client.models.generate_content(
                model=candidate,
                contents=prompt,
                config=config,
            )
            break
        except Exception as exc:
            last_exc = exc
            if not _should_try_fallback(exc):
                break

    if response is None:
        assert last_exc is not None
        raise AIReviewError(_translate_api_error(last_exc)) from last_exc

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise AIReviewError("Gemini API trả về phản hồi rỗng. Vui lòng thử lại.")

    try:
        parsed = _AIReviewSchema.model_validate(json.loads(raw_text))
    except (ValueError, TypeError) as exc:
        raise AIReviewError(
            "Phản hồi từ AI không đúng định dạng mong đợi. Vui lòng thử lại."
        ) from exc

    summary = parsed.summary.strip()
    strengths = _clean_items(parsed.strengths)
    gaps = _clean_items(parsed.gaps)
    suggestions = _clean_items(parsed.suggestions)

    if not summary and not suggestions:
        raise AIReviewError("AI chưa tạo được nội dung nhận xét hợp lệ. Vui lòng thử lại.")

    return {
        "summary": summary,
        "strengths": strengths,
        "gaps": gaps,
        "suggestions": suggestions,
    }
