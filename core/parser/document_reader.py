"""Đọc nội dung PDF và Microsoft Word thông qua đường dẫn file."""

from os import PathLike
from pathlib import Path
from typing import TypeAlias
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml.etree import XMLSyntaxError
from pypdf import PdfReader
from pypdf.errors import DependencyError, PyPdfError

FilePath: TypeAlias = str | PathLike[str]


class DocumentReaderError(Exception):
    """Lỗi chung khi tài liệu không thể mở hoặc phân tích."""


class PDFReaderError(DocumentReaderError):
    """Lỗi khi file PDF không thể mở hoặc phân tích."""


class PDFPasswordError(PDFReaderError):
    """Lỗi khi không thể giải mã file PDF được bảo vệ bằng mật khẩu."""


class DOCXReaderError(DocumentReaderError):
    """Lỗi khi file DOCX không thể mở hoặc phân tích."""


def _validate_file_path(file_path: FilePath, expected_suffix: str) -> Path:
    """Kiểm tra đường dẫn tồn tại và có đúng phần mở rộng mong đợi."""
    path = Path(file_path)
    if path.suffix.lower() != expected_suffix:
        raise DocumentReaderError(
            f"Định dạng file không hợp lệ. Yêu cầu file {expected_suffix}, "
            f"nhưng nhận được: {path.name}"
        )
    if not path.is_file():
        raise DocumentReaderError(f"File không tồn tại: {path}")
    return path


def _create_pdf_reader(path: Path, password: str | None) -> PdfReader:
    """Khởi tạo PDF reader và giải mã tài liệu khi cần."""
    try:
        reader = PdfReader(path, strict=False)
    except (PyPdfError, OSError, ValueError) as exc:
        raise PDFReaderError("File rỗng, bị hỏng hoặc không phải là file PDF hợp lệ.") from exc

    if not reader.is_encrypted:
        return reader

    # Chuỗi rỗng cho phép mở các PDF được mã hóa nhưng không đặt mật khẩu.
    try:
        decryption_result = reader.decrypt(password or "")
    except (DependencyError, PyPdfError, ValueError) as exc:
        raise PDFPasswordError("Không thể giải mã file PDF bằng mật khẩu đã cung cấp.") from exc

    if int(decryption_result) == 0:
        message = "File PDF này được bảo vệ bằng mật khẩu."
        if password is not None:
            message = "Mật khẩu PDF đã cung cấp không chính xác."
        raise PDFPasswordError(message)

    return reader


def read_pdf_pages(file_path: FilePath, password: str | None = None) -> list[str]:
    """Trích xuất văn bản của từng trang PDF thành một danh sách."""
    try:
        path = _validate_file_path(file_path, ".pdf")
    except DocumentReaderError as exc:
        raise PDFReaderError(str(exc)) from exc

    reader = _create_pdf_reader(path, password)
    pages: list[str] = []

    for page_number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except (PyPdfError, OSError, ValueError) as exc:
            raise PDFReaderError(
                f"Không thể trích xuất văn bản từ trang PDF số {page_number}."
            ) from exc
        pages.append(text.strip())

    return pages


def read_pdf(file_path: FilePath, password: str | None = None) -> str:
    """Đọc toàn bộ văn bản PDF và nối các trang bằng một dòng trống."""
    return "\n\n".join(read_pdf_pages(file_path, password=password)).strip()


def _table_to_text(table: Table) -> str:
    """Chuyển bảng Word thành văn bản, phân cách các ô bằng tab."""
    rows: list[str] = []
    for row in table.rows:
        cells = [" ".join(cell.text.split()) for cell in row.cells]
        if any(cells):
            rows.append("\t".join(cells).rstrip())
    return "\n".join(rows)


def read_docx(file_path: FilePath) -> str:
    """Đọc đoạn văn và bảng trong DOCX theo đúng thứ tự xuất hiện."""
    try:
        path = _validate_file_path(file_path, ".docx")
    except DocumentReaderError as exc:
        raise DOCXReaderError(str(exc)) from exc

    try:
        document = Document(path)
        blocks: list[str] = []

        # iter_inner_content giữ nguyên thứ tự xen kẽ giữa đoạn văn và bảng.
        for item in document.iter_inner_content():
            if isinstance(item, Paragraph):
                text = item.text.strip()
            elif isinstance(item, Table):
                text = _table_to_text(item)
            else:
                continue

            if text:
                blocks.append(text)

        return "\n\n".join(blocks).strip()
    except (BadZipFile, KeyError, OSError, PackageNotFoundError, ValueError, XMLSyntaxError) as exc:
        raise DOCXReaderError("File bị hỏng hoặc không phải là tài liệu DOCX hợp lệ.") from exc


def read_document(file_path: FilePath, password: str | None = None) -> str:
    """Chọn cách đọc tài liệu dựa trên phần mở rộng của đường dẫn."""
    extension = Path(file_path).suffix.lower()

    if extension == ".pdf":
        return read_pdf(file_path, password=password)
    if extension == ".docx":
        return read_docx(file_path)

    raise DocumentReaderError(
        f"Định dạng file không được hỗ trợ: {extension or '(không có phần mở rộng)'}"
    )


__all__ = [
    "DOCXReaderError",
    "DocumentReaderError",
    "FilePath",
    "PDFPasswordError",
    "PDFReaderError",
    "read_document",
    "read_docx",
    "read_pdf",
    "read_pdf_pages",
]
