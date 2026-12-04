"""
CurricuLens PDF Processing Service
Handles validation, structural text extraction, and page-level metadata using PyMuPDF (fitz).
"""

import pymupdf
from typing import Dict, Any, List

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB


class PDFProcessingException(Exception):
    """Base exception for PDF processing errors."""
    pass


class InvalidPDFError(PDFProcessingException):
    """Raised when the uploaded file is not a valid PDF."""
    pass


class EmptyPDFError(PDFProcessingException):
    """Raised when the PDF file has 0 bytes or 0 pages."""
    pass


class CorruptedPDFError(PDFProcessingException):
    """Raised when the PDF structure is damaged or unreadable."""
    pass


class PasswordProtectedPDFError(PDFProcessingException):
    """Raised when the PDF document is encrypted or password-protected."""
    pass


class PDFSizeLimitExceededError(PDFProcessingException):
    """Raised when the PDF file exceeds the maximum allowed limit."""
    pass


def extract_pdf_data(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """
    Extracts text and page-by-page metadata from a PDF byte stream.
    Validates magic bytes, checks encryption, catches corruption, and tracks extraction stats.
    """
    if not file_bytes or len(file_bytes) == 0:
        raise EmptyPDFError("The uploaded PDF file is empty (0 bytes).")

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise PDFSizeLimitExceededError(
            f"File size ({len(file_bytes) / (1024 * 1024):.2f} MB) exceeds the maximum allowed limit of 15 MB."
        )

    # Validate PDF magic header
    if not file_bytes.startswith(b"%PDF-"):
        raise InvalidPDFError("The uploaded file does not contain a valid PDF signature.")

    doc = None
    try:
        try:
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        except Exception as e:
            raise CorruptedPDFError(f"Failed to parse PDF document structure: {str(e)}")

        if doc.is_encrypted or doc.needs_pass:
            raise PasswordProtectedPDFError(
                "The PDF is encrypted or password-protected. Please provide an unlocked document."
            )

        total_pages = doc.page_count
        if total_pages == 0:
            raise EmptyPDFError("The PDF document contains 0 pages.")

        pages_data: List[Dict[str, Any]] = []
        full_text_parts: List[str] = []
        total_extracted_characters = 0

        for page_num in range(total_pages):
            page = doc[page_num]
            raw_page_text = page.get_text("text").strip()
            # Normalize soft hyphens and unicode dashes while preserving formatting
            page_text = raw_page_text.replace('\xad', '-').replace('\u00ad', '-')
            char_count = len(page_text)
            total_extracted_characters += char_count

            pages_data.append({
                "page_number": page_num + 1,
                "text": page_text,
                "character_count": char_count,
            })

            if page_text:
                full_text_parts.append(page_text)

        full_text = "\n\n".join(full_text_parts)
        is_scanned = (total_extracted_characters == 0)

        warning_message = None
        if is_scanned:
            warning_message = (
                "No extractable text was found. This document appears to be a scanned image-only PDF. "
                "Optical Character Recognition (OCR) is required to parse its content."
            )

        return {
            "success": True,
            "filename": filename,
            "total_pages": total_pages,
            "extracted_characters": total_extracted_characters,
            "pages": pages_data,
            "full_text": full_text,
            "ocr_required": is_scanned,
            "warning": warning_message,
        }

    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass
