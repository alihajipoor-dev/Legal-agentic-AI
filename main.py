from app.api.inngest_app import app
from app.inngest.functions import (
    inngest_client,
    rag_inngest_pdf,
    rag_query_pdf_ai,
)

__all__ = ["app", "inngest_client", "rag_inngest_pdf", "rag_query_pdf_ai"]


def main() -> None:
    import uvicorn

    uvicorn.run("app.api.inngest_app:app")
