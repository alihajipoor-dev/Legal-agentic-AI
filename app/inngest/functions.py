import logging
import os

import inngest
from dotenv import load_dotenv

from app.services.answer_service import generate_answer
from app.services.rag_service import embed_and_search, embed_and_upsert, load_chunks
from app.schemas.rag import RAGAnswerResult, RAGChunkAndSrc, RAGSearchResult, RAGUpsertResult
from app.utils.results_writer import save_query_result

load_dotenv()

inngest_client = inngest.Inngest(
    app_id="rag-app",
    logger=logging.getLogger("uvicorn"),
    is_production=False,
    serializer=inngest.PydanticSerializer(),
)


@inngest_client.create_function(
    fn_id="rag_inngest_pdf",
    trigger=inngest.TriggerEvent(event="rag/inngest_pdf"),
)
async def rag_inngest_pdf(ctx: inngest.Context):
    pdf_path = ctx.event.data["pdf_path"]
    source_id = ctx.event.data.get("source_id", pdf_path)
    chunks_and_src = await ctx.step.run(
        "load-and-chunk",
        lambda: load_chunks(pdf_path, source_id),
        output_type=RAGChunkAndSrc,
    )
    ingested = await ctx.step.run(
        "embed-and-upsert",
        lambda: embed_and_upsert(chunks_and_src),
        output_type=RAGUpsertResult,
    )
    return ingested.model_dump()


@inngest_client.create_function(
    fn_id="RAG : Query PDF",
    trigger=inngest.TriggerEvent(event="rag/query_pdf_ai"),
)
async def rag_query_pdf_ai(ctx: inngest.Context) -> RAGAnswerResult:
    question = ctx.event.data["question"]
    top_k = int(ctx.event.data.get("top_k", 5))
    if top_k < 1:
        raise ValueError("top_k must be positive")
    try:
        found = await ctx.step.run(
            "embed-and-search",
            lambda: embed_and_search(question, top_k),
            output_type=RAGSearchResult,
        )
    except Exception:
        result = RAGAnswerResult(
            status="retrieval_failed",
            language="fa",
            answer=[],
            sources=[],
            num_contexts=0,
        )
        save_query_result(result)
        return result.model_dump()
    result = await generate_answer(ctx, question, found)
    save_query_result(result)
    return result.model_dump()
