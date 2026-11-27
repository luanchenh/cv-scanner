"""Trích xuất thông tin có cấu trúc từ CV tiếng Anh."""

import re
from functools import lru_cache
from typing import TypedDict

import spacy
from spacy.language import Language
from spacy.tokens import Doc

from core.matching.skill_extractor import extract_skills
from core.parser.preprocessor import clean_text

_EMAIL_PATTERN = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.IGNORECASE)
_PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[ .-]?)?(?:\(?\d{2,4}\)?[ .-]?)?"
    r"\d{3}[ .-]?\d{4}(?!\w)"
)
_URL_PATTERN = re.compile(
    r"(?:https?://|www\.)[^\s<>]+|(?:linkedin\.com|github\.com)/[^\s<>]+",
    re.IGNORECASE,
)
_JOB_TITLE_PATTERN = re.compile(
    r"\b(?:software|frontend|front-end|backend|back-end|full-stack|full stack|"
    r"data|machine learning|devops|cloud|qa|quality assurance|product|project|"
    r"business|systems?|security|network|mobile|web)?\s*"
    r"(?:engineer|developer|scientist|analyst|architect|manager|designer|"
    r"consultant|specialist|administrator|intern)\b",
    re.IGNORECASE,
)
_NAME_EXCLUDED_WORDS = {
    "resume",
    "curriculum",
    "vitae",
    "engineer",
    "developer",
    "manager",
    "scientist",
    "analyst",
    "designer",
    "consultant",
    "specialist",
}


class InfoExtractorError(Exception):
    """Lỗi khi không thể trích xuất thông tin CV."""


class CVInfo(TypedDict):
    """Cấu trúc dữ liệu được trả về sau khi phân tích CV."""

    name: str
    email: str
    phone: str
    location: str
    linkedin: str
    github: str
    website: str
    current_title: str
    skills: list[str]
    organizations: list[str]


@lru_cache(maxsize=1)
def load_english_model() -> Language:
    """Tải model NER tiếng Anh một lần và tái sử dụng cho các CV tiếp theo."""
    try:
        return spacy.load("en_core_web_sm")
    except OSError as exc:
        raise InfoExtractorError(
            "Chưa cài model spaCy 'en_core_web_sm'. Hãy chạy: "
            "python -m spacy download en_core_web_sm"
        ) from exc


def _first_match(pattern: re.Pattern[str], text: str) -> str:
    match = pattern.search(text)
    return match.group(0).strip() if match else ""


def _unique_values(values: list[str]) -> list[str]:
    """Loại giá trị trùng nhau nhưng vẫn giữ nguyên thứ tự xuất hiện."""
    seen: set[str] = set()
    result: list[str] = []

    for value in values:
        cleaned_value = " ".join(value.split()).strip(" ,.;:|-")
        key = cleaned_value.casefold()
        if cleaned_value and key not in seen:
            seen.add(key)
            result.append(cleaned_value)

    return result


def extract_email(text: str) -> str:
    """Trích xuất địa chỉ email đầu tiên trong CV."""
    return _first_match(_EMAIL_PATTERN, text)


def extract_phone(text: str) -> str:
    """Trích xuất số điện thoại hợp lệ đầu tiên trong CV."""
    for match in _PHONE_PATTERN.finditer(text):
        phone = " ".join(match.group(0).split()).strip()
        digit_count = sum(character.isdigit() for character in phone)
        year_count = len(re.findall(r"\b(?:19|20)\d{2}\b", phone))

        # Không nhận nhầm khoảng thời gian làm việc, ví dụ 2020 - 2023.
        if 7 <= digit_count <= 15 and year_count < 2:
            return phone
    return ""


def extract_urls(text: str) -> dict[str, str]:
    """Trích xuất LinkedIn, GitHub và website cá nhân từ CV."""
    result = {"linkedin": "", "github": "", "website": ""}

    for raw_url in _URL_PATTERN.findall(text):
        url = raw_url.rstrip(".,;:!?)\"]}")
        normalized_url = url.casefold()

        if "linkedin.com/" in normalized_url and not result["linkedin"]:
            result["linkedin"] = url
        elif "github.com/" in normalized_url and not result["github"]:
            result["github"] = url
        elif not result["website"]:
            result["website"] = url

    return result


def extract_name(text: str, doc: Doc) -> str:
    """Trích xuất tên ứng viên bằng NER và quy tắc dự phòng ở đầu CV."""
    people = [entity.text for entity in doc.ents if entity.label_ == "PERSON"]
    if people:
        return _unique_values(people)[0]

    # Tên ứng viên thường nằm trong những dòng đầu và gồm từ 2 đến 5 từ.
    for line in text.splitlines()[:8]:
        words = line.strip().split()
        lowered_words = {word.casefold().strip(".,") for word in words}
        if (
            2 <= len(words) <= 5
            and all(any(character.isalpha() for character in word) for word in words)
            and not lowered_words.intersection(_NAME_EXCLUDED_WORDS)
            and not any(character in line for character in "@:/")
        ):
            return line.strip()

    return ""


def extract_location(doc: Doc) -> str:
    """Trích xuất địa điểm đầu tiên được model nhận diện."""
    locations = [
        entity.text
        for entity in doc.ents
        if entity.label_ in {"GPE", "LOC"}
    ]
    unique_locations = _unique_values(locations)
    return unique_locations[0] if unique_locations else ""


def extract_organizations(doc: Doc) -> list[str]:
    """Trích xuất danh sách công ty, trường học và tổ chức trong CV."""
    return _unique_values(
        [entity.text for entity in doc.ents if entity.label_ == "ORG"]
    )


def extract_current_title(text: str) -> str:
    """Tìm chức danh gần phần đầu CV bằng tập quy tắc tiếng Anh."""
    non_empty_lines = [line.strip() for line in text.splitlines() if line.strip()]

    for line in non_empty_lines[:12]:
        match = _JOB_TITLE_PATTERN.search(line)
        if match:
            return line if len(line.split()) <= 10 else match.group(0).strip()

    return ""


def extract_cv_info(text: str, *, nlp: Language | None = None) -> CVInfo:
    """Chạy một lần spaCy và tổng hợp các thông tin quan trọng của CV."""
    if not isinstance(text, str):
        raise TypeError("Nội dung CV phải là chuỗi văn bản.")

    cleaned_text = clean_text(text)
    language_model = nlp or load_english_model()
    doc = language_model(cleaned_text)
    urls = extract_urls(cleaned_text)

    return {
        "name": extract_name(cleaned_text, doc),
        "email": extract_email(cleaned_text),
        "phone": extract_phone(cleaned_text),
        "location": extract_location(doc),
        "linkedin": urls["linkedin"],
        "github": urls["github"],
        "website": urls["website"],
        "current_title": extract_current_title(cleaned_text),
        "skills": extract_skills(cleaned_text),
        "organizations": extract_organizations(doc),
    }


__all__ = [
    "CVInfo",
    "InfoExtractorError",
    "extract_current_title",
    "extract_cv_info",
    "extract_email",
    "extract_location",
    "extract_name",
    "extract_organizations",
    "extract_phone",
    "extract_urls",
    "load_english_model",
]
