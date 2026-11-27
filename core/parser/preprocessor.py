"""Các hàm làm sạch văn bản được trích xuất từ PDF và DOCX."""

import re
import unicodedata

# Những ký tự khoảng trắng thường xuất hiện khi sao chép hoặc đọc tài liệu.
_SPECIAL_SPACES = str.maketrans(
    {
        "\u00a0": " ",  # Khoảng trắng không ngắt dòng.
        "\u2007": " ",  # Khoảng trắng có độ rộng bằng chữ số.
        "\u202f": " ",  # Khoảng trắng không ngắt dòng dạng hẹp.
    }
)

# Các ký tự vô hình không mang nội dung nhưng có thể làm sai kết quả tìm kiếm.
_INVISIBLE_CHARACTERS = re.compile(
    "[\u00ad\u200b\u200c\u200d\u2060\ufeff]"
)

# Chuẩn hóa những kiểu bullet phổ biến về cùng một ký hiệu.
_BULLET_LINE = re.compile(r"(?m)^(?P<indent>[ \t]*)[•●▪◦‣⁃][ \t]*")
_HORIZONTAL_WHITESPACE = re.compile(r"[ \t]+")
_EXCESSIVE_BLANK_LINES = re.compile(r"\n{3,}")


def _validate_text(text: str) -> None:
    """Kiểm tra dữ liệu đầu vào trước khi thực hiện làm sạch."""
    if not isinstance(text, str):
        raise TypeError("Dữ liệu cần làm sạch phải là chuỗi văn bản.")


def normalize_unicode(text: str) -> str:
    """Chuẩn hóa Unicode về NFC để các ký tự có dấu có cùng biểu diễn."""
    _validate_text(text)
    return unicodedata.normalize("NFC", text)


def normalize_line_breaks(text: str) -> str:
    """Đưa tất cả kiểu xuống dòng của Windows/macOS về ký tự ``\n``."""
    _validate_text(text)
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")


def remove_invisible_characters(text: str) -> str:
    """Loại ký tự vô hình và điều khiển không cần thiết khỏi văn bản."""
    _validate_text(text)
    text = text.translate(_SPECIAL_SPACES)
    text = _INVISIBLE_CHARACTERS.sub("", text)

    # Giữ lại tab và xuống dòng vì chúng thể hiện cấu trúc của tài liệu.
    return "".join(
        character
        for character in text
        if character in {"\n", "\t"} or unicodedata.category(character) != "Cc"
    )


def normalize_bullets(text: str) -> str:
    """Chuyển các bullet phổ biến ở đầu dòng thành dấu gạch ngang."""
    _validate_text(text)
    return _BULLET_LINE.sub(r"\g<indent>- ", text)


def normalize_whitespace(text: str) -> str:
    """Rút gọn khoảng trắng, xóa khoảng trắng thừa và dòng trống dư thừa."""
    _validate_text(text)

    cleaned_lines = [
        _HORIZONTAL_WHITESPACE.sub(" ", line).strip()
        for line in text.split("\n")
    ]
    text = "\n".join(cleaned_lines)

    # Chỉ giữ tối đa một dòng trống giữa hai khối nội dung.
    return _EXCESSIVE_BLANK_LINES.sub("\n\n", text).strip()


def clean_text(text: str) -> str:
    """Chạy toàn bộ quy trình làm sạch văn bản PDF/DOCX theo đúng thứ tự."""
    _validate_text(text)

    text = normalize_unicode(text)
    text = normalize_line_breaks(text)
    text = remove_invisible_characters(text)
    text = normalize_bullets(text)
    return normalize_whitespace(text)


__all__ = [
    "clean_text",
    "normalize_bullets",
    "normalize_line_breaks",
    "normalize_unicode",
    "normalize_whitespace",
    "remove_invisible_characters",
]
