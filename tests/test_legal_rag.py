import unittest
import json
import asyncio
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from app.infrastructure.qdrant.storage import QdrantStorage
from app.rag import document_loader
from app.rag.document_loader import (
    classify_section,
    detect_incomplete,
    normalize_legal_text,
)
from app.schemas.rag import RAGChunk, RAGChunkAndSrc, RAGContext, RAGSearchResult
from app.schemas.rag import RAGAnswerResult
from app.utils import results_writer
from app.api.query import QueryRequest


class LegalTextHelperTests(unittest.TestCase):
    def test_conservative_persian_arabic_normalization_preserves_digits(self):
        value = normalize_legal_text("كی ١٢\u200cماده\r\n")
        self.assertEqual(value, "کی ۱۲\u200cماده")

    def test_article_number_requires_explicit_number(self):
        section, article_number, _, warnings = classify_section("ماده متن ناقص")
        self.assertEqual(section, "Article")
        self.assertIsNone(article_number)
        self.assertIn("article_number_ambiguous", warnings)

    def test_historical_text_is_separated(self):
        section, article_number, legal_status, _ = classify_section("متن سابق ماده ۵")
        self.assertEqual(section, "History")
        self.assertEqual(article_number, "۵")
        self.assertEqual(legal_status, "historical")

    def test_incomplete_chunk_is_marked(self):
        self.assertTrue(detect_incomplete("این عبارت،", False, "این عبارت،"))
        self.assertFalse(detect_incomplete("این عبارت.", True, "این عبارت."))

    def test_empty_extraction_is_explicitly_marked(self):
        class FakeReader:
            def load_data(self, file):
                return [
                    SimpleNamespace(
                        text="",
                        metadata={"file_name": "scan.pdf", "page_label": "1"},
                    )
                ]

        class FakeSplitter:
            def split_text(self, text):
                return []

        with patch.object(document_loader, "PDFReader", FakeReader):
            with patch.object(document_loader, "splitter", FakeSplitter()):
                chunks = document_loader.load_and_chunk_pdf("/tmp/scan.pdf")

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].ocr_warnings, ["empty_extraction"])
        self.assertTrue(chunks[0].is_incomplete)


class DocumentMetadataTests(unittest.TestCase):
    def test_page_order_and_metadata_are_preserved(self):
        class FakeReader:
            def load_data(self, file):
                return [
                    SimpleNamespace(
                        text="ماده ۲. متن صفحه دوم.",
                        metadata={"file_name": "law.pdf", "page_label": "2"},
                    ),
                    SimpleNamespace(
                        text="ماده ۱. متن صفحه اول.",
                        metadata={"file_name": "law.pdf", "page_label": "1"},
                    ),
                ]

        class FakeSplitter:
            def split_text(self, text):
                return [text]

        with patch.object(document_loader, "PDFReader", FakeReader):
            with patch.object(document_loader, "splitter", FakeSplitter()):
                chunks = document_loader.load_and_chunk_pdf("/tmp/law.pdf")

        self.assertEqual([chunk.page_number for chunk in chunks], [1, 2])
        self.assertEqual(chunks[0].raw_text, "ماده ۱. متن صفحه اول.")
        self.assertEqual(chunks[0].text, "ماده ۱. متن صفحه اول.")
        self.assertEqual(chunks[0].file_name, "law.pdf")
        self.assertEqual(chunks[0].article_number, "۱")
        self.assertEqual(chunks[0].source_span, {"start": 0, "end": len(chunks[0].raw_text)})


class RetrievalMetadataTests(unittest.TestCase):
    def test_upsert_payload_contains_provenance_and_ocr_metadata(self):
        captured = {}

        class FakeStorage:
            def upsert(self, ids, vectors, payloads):
                captured["ids"] = ids
                captured["vectors"] = vectors
                captured["payloads"] = payloads

        chunk = RAGChunk(
            raw_text="ماده ۱،",
            text="ماده ۱،",
            file_name="law.pdf",
            page_number=3,
            chunk_index=7,
            section_type="Article",
            article_number="۱",
            is_incomplete=True,
            ocr_warnings=["normalized_glyphs_or_whitespace"],
            source_span={"start": 10, "end": 18},
            legal_status="current",
            source_id="law",
        )
        with patch("app.services.rag_service.embed_texts", return_value=[[0.1, 0.2]]):
            with patch("app.services.rag_service.QdrantStorage", return_value=FakeStorage()):
                from app.services.rag_service import embed_and_upsert

                result = embed_and_upsert(
                    RAGChunkAndSrc(chunks=[chunk], source_id="law")
                )

        self.assertEqual(result.ingested, 1)
        self.assertEqual(result.warnings, ["page_3:normalized_glyphs_or_whitespace"])
        payload = captured["payloads"][0]
        self.assertEqual(payload["file_name"], "law.pdf")
        self.assertEqual(payload["page_number"], 3)
        self.assertEqual(payload["chunk_index"], 7)
        self.assertEqual(payload["article_number"], "۱")
        self.assertTrue(payload["is_incomplete"])
        self.assertEqual(payload["ocr_warnings"], ["normalized_glyphs_or_whitespace"])
        self.assertEqual(payload["source_span"], {"start": 10, "end": 18})

    def test_qdrant_payloads_are_sorted_in_document_order_and_history_is_separate(self):
        points = [
            SimpleNamespace(
                score=0.99,
                payload={
                    "text": "صفحه دوم",
                    "raw_text": "صفحه دوم",
                    "file_name": "law.pdf",
                    "page_number": 2,
                    "chunk_index": 1,
                    "section_type": "Article",
                    "legal_status": "current",
                    "source": "law",
                },
            ),
            SimpleNamespace(
                score=0.95,
                payload={
                    "text": "متن سابق",
                    "raw_text": "متن سابق",
                    "file_name": "law.pdf",
                    "page_number": 1,
                    "chunk_index": 0,
                    "section_type": "History",
                    "source": "law",
                },
            ),
            SimpleNamespace(
                score=0.90,
                payload={
                    "text": "صفحه اول",
                    "raw_text": "صفحه اول",
                    "file_name": "law.pdf",
                    "page_number": 1,
                    "chunk_index": 0,
                    "section_type": "Article",
                    "legal_status": "current",
                    "source": "law",
                },
            ),
        ]

        class FakeClient:
            def collection_exists(self, collection):
                return True

            def query_points(self, **kwargs):
                return SimpleNamespace(points=points)

        with patch("app.infrastructure.qdrant.storage.QdrantClient", return_value=FakeClient()):
            result = QdrantStorage().search([0.1], 3)

        self.assertIsInstance(result, RAGSearchResult)
        self.assertEqual([item.text for item in result.context], ["صفحه اول", "صفحه دوم"])
        self.assertEqual([item.text for item in result.historical_context], ["متن سابق"])
        self.assertEqual(result.context[0].page_number, 1)
        self.assertEqual(result.context[1].page_number, 2)
        self.assertEqual(result.sources, ["law"])


class ResultsWriterTests(unittest.TestCase):
    def test_query_result_is_saved_as_readable_utf8_json(self):
        result = RAGAnswerResult(
            status="answered",
            language="fa",
            answer=[],
            sources=["law"],
            num_contexts=1,
        )
        target = Path("/tmp/legal-rag-results.txt")
        with patch.object(results_writer, "RESULTS_PATH", target):
            results_writer.save_query_result(result)
        content = target.read_text(encoding="utf-8")
        self.assertIn('"status": "answered"', content)
        self.assertEqual(json.loads(content)["language"], "fa")
        target.unlink(missing_ok=True)

    def test_direct_query_route_returns_structured_result(self):
        expected = RAGAnswerResult(
            status="insufficient_evidence",
            language="fa",
            answer=[],
            sources=[],
            num_contexts=0,
        )
        with patch("app.api.query.embed_and_search", return_value=RAGSearchResult(context=[], sources=[])):
            with patch("app.api.query.generate_answer_direct", return_value=expected):
                with patch("app.api.query.save_query_result"):
                    from app.api.query import query

                    result = asyncio.run(
                        query(QueryRequest(question="سؤال آزمایشی", top_k=5))
                    )
        self.assertEqual(result.status, "insufficient_evidence")
        self.assertEqual(result.language, "fa")


if __name__ == "__main__":
    unittest.main()
