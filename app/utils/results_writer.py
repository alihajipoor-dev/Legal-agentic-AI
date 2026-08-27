import json
import logging
from pathlib import Path

from app.schemas.rag import RAGAnswerResult


RESULTS_PATH = Path(__file__).resolve().parents[2] / "results.txt"
logger = logging.getLogger(__name__)


def save_query_result(result: RAGAnswerResult) -> None:
    serialized = json.dumps(
        result.model_dump(),
        ensure_ascii=False,
        indent=2,
    )
    try:
        RESULTS_PATH.write_text(serialized + "\n", encoding="utf-8")
    except OSError:
        logger.warning("Could not save query result to %s", RESULTS_PATH)
