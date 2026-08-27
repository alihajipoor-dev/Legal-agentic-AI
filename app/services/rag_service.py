import uuid

from app.infrastructure.openai.embeddings import embed_texts
from app.infrastructure.qdrant.storage import QdrantStorage
from app.rag.document_loader import load_and_chunk_pdf
from app.schemas.rag import RAGChunkAndSrc, RAGSearchResult, RAGUpsertResult


def load_chunks(pdf_path: str, source_id: str | None = None) -> RAGChunkAndSrc:
    resolved_source_id = source_id or pdf_path
    chunks = [
        chunk.model_copy(update={"source_id": resolved_source_id})
        for chunk in load_and_chunk_pdf(pdf_path)
    ]
    return RAGChunkAndSrc(
        chunks=chunks,
        source_id=resolved_source_id,
    )


def embed_and_upsert(chunks_and_src: RAGChunkAndSrc) -> RAGUpsertResult:
    warnings = sorted(
        {
            f"page_{chunk.page_number}:{warning}"
            for chunk in chunks_and_src.chunks
            for warning in chunk.ocr_warnings
        }
    )
    chunks = [chunk for chunk in chunks_and_src.chunks if chunk.text]
    source_id = chunks_and_src.source_id
    if not chunks:
        return RAGUpsertResult(ingested=0, warnings=warnings)
    vectors = embed_texts([chunk.text for chunk in chunks])
    ids = [
        str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source_id}:{i}"))
        for i in range(len(chunks))
    ]
    payloads = [
        {
            "source": source_id,
            "text": chunk.text,
            "raw_text": chunk.raw_text,
            "file_name": chunk.file_name,
            "page_number": chunk.page_number,
            "chunk_index": chunk.chunk_index,
            "section_type": chunk.section_type,
            "article_number": chunk.article_number,
            "is_incomplete": chunk.is_incomplete,
            "ocr_warnings": chunk.ocr_warnings,
            "source_span": chunk.source_span,
            "legal_status": chunk.legal_status,
            "source_id": source_id,
        }
        for chunk in chunks
    ]
    QdrantStorage().upsert(ids, vectors, payloads)
    return RAGUpsertResult(ingested=len(chunks), warnings=warnings)


def embed_and_search(question: str, top_k: int = 5) -> RAGSearchResult:
    query_vector = embed_texts([question])[0]
    found = QdrantStorage().search(query_vector, top_k)
    return RAGSearchResult.model_validate(found)
