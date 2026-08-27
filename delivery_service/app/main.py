import logging

from fastapi import FastAPI

from app.api.routes import router

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Optional Notification Delivery Service")
app.include_router(router)
