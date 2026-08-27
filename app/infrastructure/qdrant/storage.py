from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.schemas.rag import RAGContext, RAGSearchResult


def _positive_int(value, default: int) -> int:
    try:
        return max(int(value), default)
    except (TypeError, ValueError):
        return default


class QdrantStorage:
    def __init__(self, url="http://localhost:6333", collection="docs", dim=3072):
        self.client = QdrantClient(url=url, timeout=30)
        self.collection = collection
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )

    def upsert(self, ids, vectors, payloads):
        if not (len(ids) == len(vectors) == len(payloads)):
            raise ValueError("ids, vectors, and payloads must have equal lengths")
        points = [
            PointStruct(id=ids[i], vector=vectors[i], payload=payloads[i])
            for i in range(len(ids))
        ]
        self.client.upsert(self.collection, points=points)

    def search(self, query_vector, top_k: int = 5):
        if top_k < 1:
            raise ValueError("top_k must be positive")
        results = self.client.query_points(
            collection_name=self.collection,
            query=query_vector,
            with_payload=True,
            limit=top_k,
        ).points
        context = []
        historical_context = []
        sources = set()
        for result in results:
            payload = getattr(result, "payload", None) or {}
            text = payload.get("text", "")
            source = payload.get("source") or payload.get("source_id", "")
            if text:
                section_type = payload.get("section_type", "Unknown")
                legal_status = payload.get("legal_status", "unknown")
                if (
                    legal_status == "unknown"
                    and any(marker in text for marker in ("متن سابق", "متن قبلی", "تاریخچه"))
                ):
                    section_type = "History"
                    legal_status = "historical"
                if section_type not in {"Article", "Note", "History", "Unknown"}:
                    section_type = "Unknown"
                if legal_status not in {"current", "historical", "unknown"}:
                    legal_status = "unknown"
                item = RAGContext(
                    text=text,
                    raw_text=payload.get("raw_text", text),
                    file_name=payload.get("file_name", source or "unknown"),
                    page_number=_positive_int(payload.get("page_number", 1), 1),
                    chunk_index=_positive_int(payload.get("chunk_index", 0), 0),
                    section_type=section_type,
                    article_number=payload.get("article_number"),
                    is_incomplete=bool(payload.get("is_incomplete", False)),
                    ocr_warnings=payload.get("ocr_warnings", []),
                    source_span=payload.get("source_span"),
                    legal_status=payload.get("legal_status", "unknown"),
                    source_id=payload.get("source_id") or source or None,
                    score=getattr(result, "score", None),
                )
                if item.legal_status == "historical" or item.section_type == "History":
                    historical_context.append(item)
                else:
                    context.append(item)
                if source:
                    sources.add(source)
        order_key = lambda item: (item.file_name, item.page_number, item.chunk_index)
        context.sort(key=order_key)
        historical_context.sort(key=order_key)
        return RAGSearchResult(
            context=context,
            historical_context=historical_context,
            sources=sorted(sources),
        )
