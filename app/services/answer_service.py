import json
import os
import re

from openai import AsyncOpenAI
from inngest.experimental import ai

from app.schemas.rag import RAGAnswerResult, RAGSearchResult


def _no_answer(found: RAGSearchResult) -> RAGAnswerResult:
    return RAGAnswerResult(
        status="insufficient_evidence",
        language="fa",
        answer=[],
        sources=found.sources,
        num_contexts=len(found.context) + len(found.historical_context),
    )


def build_prompt(question: str, found: RAGSearchResult) -> str:
    current_block = "\n\n".join(
        _format_context(index, chunk, "CURRENT")
        for index, chunk in enumerate(found.context)
    )
    historical_block = "\n\n".join(
        _format_context(index, chunk, "HISTORICAL")
        for index, chunk in enumerate(found.historical_context)
    )
    context_block = current_block or "(no current-law context retrieved)"
    if historical_block:
        context_block += (
            "\n\nHISTORICAL_CONTEXT (not current authority; use only when "
            "the question explicitly asks for former text):\n"
            + historical_block
        )
    return (
        "Return only one valid JSON object matching this schema: "
        '{"status":"answered|insufficient_evidence","language":"fa",'
        '"answer":[{"text":"string","sources":["string"]}],'
        '"sources":["string"],"num_contexts":0}. '
        "Use only the supplied context. If the context does not support an answer, "
        'return status "insufficient_evidence" and an empty answer array. '
        'Set language to "fa" and write every human-readable answer text in Persian. '
        "Do not invent or correct article numbers, dates, citations, or legal text. "
        "Only mention an article number when it is explicitly present in the metadata "
        "or text of a supplied context item. Treat incomplete chunks or OCR-warning "
        "chunks as non-authoritative and disclose that limitation in Persian. "
        "Every answer item's sources value must contain only supplied source IDs. "
        "Do not return markdown, commentary, or any text outside the JSON object.\n\n"
        f"SUPPLIED_CONTEXT:\n{context_block}\n\n"
        f"QUESTION:\n{question}"
    )


def _format_context(index, chunk, category: str) -> str:
    warnings = ",".join(chunk.ocr_warnings) or "none"
    article = chunk.article_number or "unknown"
    return (
        f"[{category}_CONTEXT_{index}] file={chunk.file_name}; "
        f"page={chunk.page_number}; chunk={chunk.chunk_index}; "
        f"article={article}; incomplete={str(chunk.is_incomplete).lower()}; "
        f"ocr_warnings={warnings}\n{chunk.text}"
    )


def _mentioned_article_numbers(text: str) -> set[str]:
    matches = re.findall(r"(?:ماده|ماد[ۀةه]|article)\s*([0-9۰-۹٠-٩]+)", text, re.I)
    return {value.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹")) for value in matches}


async def generate_answer(ctx, question: str, found: RAGSearchResult) -> RAGAnswerResult:
    if not found.context and not found.historical_context:
        return _no_answer(found)

    result = await ctx.step.ai.infer(
        "llm-asnwer",
        adapter=_inngest_adapter(),
        body={
            **_request_body(question, found),
        },
    )
    return _parse_provider_result(result, found)


def _inngest_adapter():
    return ai.openai.Adapter(
        auth_key=os.getenv("OPENAI_API_KEY"),
        base_url="https://api.gapapi.com/v1",
        model="gpt-4o",
    )


def _request_body(question: str, found: RAGSearchResult) -> dict:
    return {
        "max_tokens": 1024,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": "Output only the requested JSON object.",
            },
            {"role": "user", "content": build_prompt(question, found)},
        ],
    }


def _parse_provider_result(result: dict, found: RAGSearchResult) -> RAGAnswerResult:
    try:
        content = result["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            return _no_answer(found)
        parsed = json.loads(content)
        answer = RAGAnswerResult.model_validate(parsed)
        if answer.language != "fa":
            return _no_answer(found)
        if answer.status == "answered" and not answer.answer:
            return _no_answer(found)
        if any(not claim.sources for claim in answer.answer):
            return _no_answer(found)
        if any(
            not re.search(r"[\u0600-\u06FF]", claim.text)
            for claim in answer.answer
        ):
            return _no_answer(found)
        allowed_sources = set(found.sources)
        allowed_articles = {
            item.article_number
            for item in [*found.context, *found.historical_context]
            if item.article_number
        }
        if any(
            number not in allowed_articles
            for claim in answer.answer
            for number in _mentioned_article_numbers(claim.text)
        ):
            return _no_answer(found)
        if any(
            source not in allowed_sources
            for claim in answer.answer
            for source in claim.sources
        ):
            return _no_answer(found)
        if answer.num_contexts != len(found.context) + len(found.historical_context):
            return _no_answer(found)
        return answer
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
        return _no_answer(found)


async def generate_answer_direct(
    question: str,
    found: RAGSearchResult,
) -> RAGAnswerResult:
    if not found.context and not found.historical_context:
        return _no_answer(found)
    client = AsyncOpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url="https://api.gapapi.com/v1",
    )
    response = await client.chat.completions.create(
        model="gpt-4o",
        **_request_body(question, found),
    )
    content = response.choices[0].message.content
    return _parse_provider_result(
        {"choices": [{"message": {"content": content}}]},
        found,
    )
