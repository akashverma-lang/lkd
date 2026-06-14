"""FastAPI app: CORS + routes. Run with `uvicorn main:app --reload`."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes_history import router as history_router
from api.routes_models import router as models_router
from api.routes_search import router as search_router
from config import get_settings
from db.session import init_db

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="LinkedIn Reader Agent", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",")],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(search_router)
app.include_router(models_router)
app.include_router(history_router)


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}
