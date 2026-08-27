from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class RAGChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_text: str
    text: str
    file_name: str
    page_number: int = Field(ge=1)
    chunk_index: int = Field(ge=0)
    section_type: Literal["Article", "Note", "History", "Unknown"]
    article_number: str | None = None
    is_incomplete: bool = False
    ocr_warnings: list[str] = Field(default_factory=list)
    source_span: dict[str, int] | None = None
    legal_status: Literal["current", "historical", "unknown"] = "unknown"
    source_id: str | None = None


class RAGChunkAndSrc(BaseModel):
    chunks: list[RAGChunk]
    source_id: str | None = None


class RAGUpsertResult(BaseModel):
    ingested: int = Field(ge=0)
    warnings: list[str] = Field(default_factory=list)


class RAGSearchResult(BaseModel):
    context: list["RAGContext"]
    historical_context: list["RAGContext"] = Field(default_factory=list)
    sources: list[str]


class RAGContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    raw_text: str
    file_name: str
    page_number: int = Field(ge=1)
    chunk_index: int = Field(ge=0)
    section_type: Literal["Article", "Note", "History", "Unknown"]
    article_number: str | None = None
    is_incomplete: bool = False
    ocr_warnings: list[str] = Field(default_factory=list)
    source_span: dict[str, int] | None = None
    legal_status: Literal["current", "historical", "unknown"] = "unknown"
    source_id: str | None = None
    score: float | None = None


class RAGClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    sources: list[str]


class RAGAnswerResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["answered", "insufficient_evidence", "retrieval_failed"]
    language: Literal["fa"] = "fa"
    answer: list[RAGClaim]
    sources: list[str]
    num_contexts: int = Field(ge=0)
