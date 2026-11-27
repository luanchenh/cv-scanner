"""Nhận diện kỹ năng dùng chung cho cả CV và Job Description."""

import json
from functools import lru_cache
from pathlib import Path

import spacy
from spacy.language import Language
from spacy.matcher import PhraseMatcher
from spacy.util import filter_spans

BASE_DIR = Path(__file__).resolve().parents[2]
SKILL_PATH = BASE_DIR / "data" / "skills.json"


class SkillExtractorError(Exception):
    """Lỗi khi không thể tải hoặc khởi tạo bộ nhận diện kỹ năng."""


def load_skill_database() -> list[dict]:
    """Đọc danh sách kỹ năng từ file JSON."""
    try:
        with SKILL_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise SkillExtractorError("Không thể đọc cơ sở dữ liệu kỹ năng.") from exc

    skills = data.get("skills")
    if not isinstance(skills, list):
        raise SkillExtractorError("Cơ sở dữ liệu kỹ năng không đúng định dạng.")

    return skills


@lru_cache(maxsize=1)
def _build_matcher() -> tuple[Language, PhraseMatcher, PhraseMatcher, tuple[str, ...]]:
    """Khởi tạo PhraseMatcher một lần và tái sử dụng cho các lần trích xuất."""
    nlp = spacy.blank("en")
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    case_sensitive_matcher = PhraseMatcher(nlp.vocab, attr="ORTH")
    skill_names: list[str] = []

    for skill in load_skill_database():
        name = skill.get("name")
        if not isinstance(name, str) or not name.strip():
            continue

        aliases = skill.get("aliases", [])
        terms = [name]
        if isinstance(aliases, list):
            terms.extend(
                alias
                for alias in aliases
                if isinstance(alias, str) and alias.strip()
            )

        case_sensitive_terms = skill.get("case_sensitive_terms", [])
        if not isinstance(case_sensitive_terms, list):
            raise SkillExtractorError("Danh sách bí danh phân biệt hoa thường không hợp lệ.")
        if any(not isinstance(term, str) or not term.strip() for term in case_sensitive_terms):
            raise SkillExtractorError("Bí danh phân biệt hoa thường không hợp lệ.")

        # Mỗi kỹ năng dùng một match_id riêng để ánh xạ alias về tên chuẩn.
        label = f"SKILL_{len(skill_names)}"
        exact_spellings = {term.casefold() for term in case_sensitive_terms}
        patterns = [
            nlp.make_doc(term)
            for term in dict.fromkeys(terms)
            if term.casefold() not in exact_spellings
        ]
        if patterns:
            matcher.add(label, patterns)
        if case_sensitive_terms:
            case_sensitive_matcher.add(label, [nlp.make_doc(term) for term in case_sensitive_terms])
        skill_names.append(name)

    return nlp, matcher, case_sensitive_matcher, tuple(skill_names)


def extract_skills(text: str) -> list[str]:
    """Trích xuất tên kỹ năng chuẩn từ CV hoặc JD bằng PhraseMatcher."""
    if not isinstance(text, str):
        raise TypeError("Nội dung cần trích xuất kỹ năng phải là chuỗi văn bản.")
    if not text.strip():
        return []

    nlp, matcher, case_sensitive_matcher, skill_names = _build_matcher()
    doc = nlp.make_doc(text)

    # Ưu tiên cụm dài hơn khi các kỹ năng khớp trên cùng vùng văn bản.
    spans = matcher(doc, as_spans=True) if len(matcher) else []
    if len(case_sensitive_matcher):
        spans.extend(case_sensitive_matcher(doc, as_spans=True))
    matched_spans = filter_spans(spans)
    matched_indexes = {int(span.label_.removeprefix("SKILL_")) for span in matched_spans}

    # Trả về theo thứ tự trong skills.json để kết quả luôn ổn định.
    return [
        skill_name
        for index, skill_name in enumerate(skill_names)
        if index in matched_indexes
    ]


__all__ = [
    "SkillExtractorError",
    "extract_skills",
    "load_skill_database",
]
