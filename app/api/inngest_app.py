from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import inngest.fast_api
from pathlib import Path

from app.inngest.functions import (
    inngest_client,
    rag_inngest_pdf,
    rag_query_pdf_ai,
)
from app.api.query import router as query_router

app = FastAPI()
inngest.fast_api.serve(app, inngest_client, [rag_inngest_pdf, rag_query_pdf_ai])
app.include_router(query_router, prefix="/api")
app.mount(
    "/",
    StaticFiles(
        directory=Path(__file__).resolve().parents[2] / "frontend",
        html=True,
    ),
    name="frontend",
)
