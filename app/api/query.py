from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.rag import RAGAnswerResult
from app.services.answer_service import generate_answer_direct
from app.services.rag_service import embed_and_search
from app.utils.results_writer import save_query_result


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=10)


router = APIRouter()


@router.post("/query", response_model=RAGAnswerResult)
async def query(request: QueryRequest) -> RAGAnswerResult:
    try:
        found = embed_and_search(request.question, request.top_k)
        result = await generate_answer_direct(request.question, found)
    except Exception:
        result = RAGAnswerResult(
            status="retrieval_failed",
            language="fa",
            answer=[],
            sources=[],
            num_contexts=0,
        )
    save_query_result(result)
    return result
