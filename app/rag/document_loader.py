import re
import unicodedata
from pathlib import Path

from llama_index.core.node_parser import SentenceSplitter
from llama_index.readers.file import PDFReader

from app.schemas.rag import RAGChunk


_ARTICLE_PATTERN = re.compile(
    r"(?:ماده|ماد[ۀةه]|article)\s*([0-9۰-۹٠-٩]+)",
    re.IGNORECASE,
)
_ARTICLE_MARKER_PATTERN = re.compile(r"(?:ماده|ماد[ۀةه]|article)", re.IGNORECASE)
_PERSIAN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹")
_TERMINAL_CHARS = ".!?؟؛۔"


def split_sentences(text: str) -> list[str]:
    """Split on common sentence endings without requiring NLTK data files."""
    return [part for part in re.split(r"(?<=[.!?؟؛۔])\s+", text) if part]


splitter = SentenceSplitter(
    chunk_size=600,
    chunk_overlap=100,
    chunking_tokenizer_fn=split_sentences,
)


def normalize_legal_text(text: str) -> str:
    """Apply only lossless Unicode and glyph normalization."""
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.translate(_PERSIAN_DIGITS)
    normalized = normalized.replace("ي", "ی").replace("ى", "ی").replace("ك", "ک")
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    return normalized.strip()


def classify_section(text: str) -> tuple[str, str | None, str, list[str]]:
    warnings: list[str] = []
    historical_markers = ("متن سابق", "متن قبلی", "تاریخچه", "نسخه سابق", "history")
    if any(marker.lower() in text.lower() for marker in historical_markers):
        section_type = "History"
        legal_status = "historical"
    elif re.search(r"(تبصره|note)", text, re.IGNORECASE):
        section_type = "Note"
        legal_status = "current"
    elif _ARTICLE_MARKER_PATTERN.search(text):
        section_type = "Article"
        legal_status = "current"
    else:
        section_type = "Unknown"
        legal_status = "unknown"

    match = _ARTICLE_PATTERN.search(text)
    article_number = match.group(1).translate(_PERSIAN_DIGITS) if match else None
    if _ARTICLE_MARKER_PATTERN.search(text) and article_number is None:
        warnings.append("article_number_ambiguous")
    return section_type, article_number, legal_status, warnings


def detect_ocr_warnings(raw_text: str, text: str) -> list[str]:
    warnings: list[str] = []
    if "\ufffd" in raw_text:
        warnings.append("replacement_character")
    if re.search(r"(.)\1{4,}", raw_text):
        warnings.append("repeated_character_sequence")
    visible = [char for char in raw_text if not char.isspace()]
    if visible and sum(char.isalnum() for char in visible) / len(visible) < 0.35:
        warnings.append("low_alphanumeric_ratio")
    if raw_text != text:
        warnings.append("normalized_glyphs_or_whitespace")
    return warnings


def detect_incomplete(text: str, is_last_chunk_on_page: bool, page_text: str) -> bool:
    stripped = text.rstrip()
    if not stripped:
        return True
    if stripped.endswith((",", "،", ":", "؛", "(", "[", "{")):
        return True
    if not is_last_chunk_on_page:
        return not stripped.endswith(tuple(_TERMINAL_CHARS))
    return bool(page_text.rstrip()) and not page_text.rstrip().endswith(tuple(_TERMINAL_CHARS))


def _page_number(metadata: dict, fallback: int) -> int:
    value = metadata.get("page_number", metadata.get("page_label", fallback))
    try:
        return max(int(value), 1)
    except (TypeError, ValueError):
        return fallback


def load_and_chunk_pdf(path: str) -> list[RAGChunk]:
    docs = PDFReader().load_data(file=path)
    file_name = Path(path).name
    chunks: list[RAGChunk] = []
    global_index = 0
    ordered_docs = sorted(
        enumerate(docs, start=1),
        key=lambda item: _page_number(
            getattr(item[1], "metadata", {}) or {},
            item[0],
        ),
    )
    for fallback_page, document in ordered_docs:
        raw_page_text = getattr(document, "text", None) or ""
        metadata = getattr(document, "metadata", {}) or {}
        page_number = _page_number(metadata, fallback_page)
        page_file_name = str(metadata.get("file_name") or file_name)
        raw_parts = splitter.split_text(raw_page_text)
        if not raw_parts:
            chunks.append(
                RAGChunk(
                    raw_text=raw_page_text,
                    text="",
                    file_name=page_file_name,
                    page_number=page_number,
                    chunk_index=global_index,
                    section_type="Unknown",
                    is_incomplete=True,
                    ocr_warnings=["empty_extraction"],
                    legal_status="unknown",
                )
            )
            global_index += 1
            continue
        search_start = 0
        for page_chunk_index, raw_chunk in enumerate(raw_parts):
            cleaned = normalize_legal_text(raw_chunk)
            section_type, article_number, legal_status, classification_warnings = (
                classify_section(cleaned)
            )
            warnings = detect_ocr_warnings(raw_chunk, cleaned)
            warnings.extend(classification_warnings)
            start = raw_page_text.find(raw_chunk, search_start)
            if start >= 0:
                search_start = start + 1
            source_span = (
                {"start": start, "end": start + len(raw_chunk)}
                if start >= 0
                else None
            )
            if source_span is None:
                warnings.append("source_span_unavailable")
            chunks.append(
                RAGChunk(
                    raw_text=raw_chunk,
                    text=cleaned,
                    file_name=page_file_name,
                    page_number=page_number,
                    chunk_index=global_index,
                    section_type=section_type,
                    article_number=article_number,
                    is_incomplete=detect_incomplete(
                        cleaned,
                        page_chunk_index == len(raw_parts) - 1,
                        raw_page_text,
                    ),
                    ocr_warnings=sorted(set(warnings)),
                    source_span=source_span,
                    legal_status=legal_status,
                )
            )
            global_index += 1
    return chunks
