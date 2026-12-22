import logging
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from .config import settings
from .db import Base, engine
from .limiter import limiter
from .routers import auth, verification
from .services.claim_extraction import warm_up_model
from .services.pipeline import recover_interrupted_sessions
from .ml.embedding_model import EmbeddingUnavailableError, warm_up_embedding_model

logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)  # replace with Alembic migrations before deployment


def _warm_embedding_in_background() -> None:
    started_at = time.perf_counter()
    try:
        warm_up_embedding_model()
    except EmbeddingUnavailableError as error:
        logger.warning(
            "Embedding model startup warm-up failed (%s)",
            type(error).__name__,
        )
    else:
        logger.info(
            "Embedding model startup warm-up completed in %.3f seconds",
            time.perf_counter() - started_at,
        )


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        warm_up_model()
    except Exception:
        logger.exception("spaCy model warm-up failed; extraction will fail per submission")
    if settings.embedding_warmup_on_startup:
        threading.Thread(
            target=_warm_embedding_in_background,
            name="verifai-embedding-warmup",
            daemon=True,
        ).start()
    recover_interrupted_sessions()
    yield


app = FastAPI(title="VerifAI API", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


app.include_router(auth.router)
app.include_router(verification.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
