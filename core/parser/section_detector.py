"""Tách các mục của CV Harvard và JD từ văn bản đã làm sạch."""

import re

_MARKDOWN_HEADING = re.compile(r"^#{1,6}[ \t]+")
_BOLD_HEADING = re.compile(r"^\*\*(.+?)\*\*(?=\s*[:：]|\s*$)")
_HEADING_SEPARATOR = re.compile(r"[:：]")


def _heading_lookup(groups: dict[str, tuple[str, ...]]) -> dict[str, str]:
    return {heading: section for section, headings in groups.items() for heading in headings}


_CV_HEADINGS = _heading_lookup(
    {
        "summary": (
            "summary", "professional summary", "career summary", "profile",
            "professional profile", "objective", "career objective", "tóm tắt",
            "mục tiêu nghề nghiệp",
        ),
        "experience": (
            "experience", "work experience", "professional experience", "relevant experience",
            "employment history", "work history", "internship experience", "internships",
            "kinh nghiệm", "kinh nghiệm làm việc", "kinh nghiệm thực tập",
        ),
        "projects": (
            "projects", "selected projects", "personal projects", "academic projects",
            "technical projects", "relevant projects", "dự án", "dự án cá nhân", "dự án tiêu biểu",
        ),
        "education": ("education", "academic background", "học vấn", "trình độ học vấn"),
        "skills": (
            "skills", "technical skills", "skills and interests", "skills & interests",
            "kỹ năng", "kỹ năng chuyên môn",
        ),
        "certifications": ("certifications", "certificates", "licenses", "chứng chỉ"),
        "activities": (
            "activities", "leadership", "leadership and activities", "leadership & activities",
            "extracurricular activities", "hoạt động", "hoạt động ngoại khóa",
        ),
        "volunteering": ("volunteering", "volunteer experience", "volunteer work", "tình nguyện"),
        "awards": ("awards", "honors", "honors and awards", "honors & awards", "giải thưởng"),
        "publications": ("publications", "research publications", "công bố khoa học"),
        "languages": ("languages", "language skills", "ngoại ngữ"),
        "interests": ("interests", "hobbies", "sở thích"),
        "additional_information": ("additional information", "thông tin bổ sung"),
        "references": ("references", "người tham chiếu"),
    }
)

_JD_HEADINGS = _heading_lookup(
    {
        "summary": (
            "job description", "job summary", "role overview", "about the role", "about us",
            "about the company", "company overview", "mô tả công việc", "giới thiệu công ty",
            "tổng quan công việc",
        ),
        "responsibilities": (
            "responsibilities", "key responsibilities", "job responsibilities",
            "your responsibilities", "main responsibilities", "duties", "duties and responsibilities",
            "what you will do",
            "what you'll do", "what you’ll do",
            "trách nhiệm", "trách nhiệm công việc", "nhiệm vụ", "nhiệm vụ chính", "công việc chính",
        ),
        "requirements": (
            "requirements", "job requirements", "qualifications", "required qualifications",
            "minimum qualifications", "must have", "must-have", "yêu cầu", "yêu cầu công việc",
            "yêu cầu bắt buộc",
        ),
        "preferred": (
            "preferred qualifications", "preferred skills", "nice to have", "nice-to-have",
            "ưu tiên", "yêu cầu ưu tiên", "điểm cộng",
        ),
        "benefits": (
            "benefits", "compensation and benefits", "perks", "what we offer", "quyền lợi",
            "phúc lợi",
        ),
        "application": (
            "how to apply", "application process", "cách ứng tuyển", "cách thức ứng tuyển",
        ),
    }
)


def _detect_sections(text: str, headings: dict[str, str]) -> dict[str, str]:
    if not isinstance(text, str):
        raise TypeError("Nội dung cần tách mục phải là chuỗi văn bản.")

    sections: dict[str, list[str]] = {}
    current_lines: list[str] | None = None
    for line in text.splitlines():
        candidate = _MARKDOWN_HEADING.sub("", line.strip())
        candidate = _BOLD_HEADING.sub(r"\1", candidate)
        heading, *inline_content = _HEADING_SEPARATOR.split(candidate, maxsplit=1)
        section = headings.get(" ".join(heading.casefold().split()))
        if section is None:
            if current_lines is not None:
                current_lines.append(line)
            continue

        current_lines = sections.setdefault(section, [])
        if current_lines and current_lines[-1].strip():
            current_lines.append("")
        if inline_content and inline_content[0].strip():
            current_lines.append(inline_content[0].strip())

    return {section: "\n".join(lines).strip() for section, lines in sections.items()}


def detect_sections(text: str) -> dict[str, str]:
    """Trả về các mục CV tìm thấy, giữ ngắt dòng trong nội dung mỗi mục."""
    return _detect_sections(text, _CV_HEADINGS)


def detect_jd_sections(text: str) -> dict[str, str]:
    """Trả về các mục JD tìm thấy, gồm phần trách nhiệm nếu có tiêu đề phù hợp."""
    return _detect_sections(text, _JD_HEADINGS)
