from __future__ import annotations

import re
import threading
import unicodedata
from typing import Any

import numpy as np

from ..config import settings

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
_MODEL_LOCK = threading.Lock()
_ENCODE_LOCK = threading.Lock()
_WARMUP_LOCK = threading.Lock()
_model: Any | None = None


class EmbeddingUnavailableError(RuntimeError):
    """Raised when the fixed sentence-embedding model cannot be used."""


def _load_model() -> Any:
    from sentence_transformers import SentenceTransformer

    local_path = settings.embedding_model_path.strip()
    if local_path:
        model = SentenceTransformer(
            local_path,
            trust_remote_code=False,
            device="cpu",
            local_files_only=True,
        )
    else:
        model = SentenceTransformer(
            MODEL_NAME,
            revision=MODEL_REVISION,
            trust_remote_code=False,
            device="cpu",
        )
    model.max_seq_length = 128
    return model


def _get_model() -> Any:
    global _model
    if _model is None:
        with _MODEL_LOCK:
            if _model is None:
                try:
                    _model = _load_model()
                except Exception:
                    raise EmbeddingUnavailableError(
                        "The embedding model is unavailable."
                    ) from None
    return _model


def _sanitize_text(text: str) -> str:
    decoded = text.encode("utf-8", errors="replace").decode("utf-8")
    cleaned = "".join(
        " " if unicodedata.category(character) == "Cc" else character
        for character in decoded
    )
    return re.sub(r"\s+", " ", cleaned).strip()


def embed(texts: list[str]) -> np.ndarray:
    """Encode text in batches; SentenceTransformer truncates at max_seq_length."""
    if not texts:
        return np.empty((0, 0), dtype=np.float32)
    if any(not isinstance(text, str) for text in texts):
        raise TypeError("texts must contain only strings")

    batch_size = settings.embedding_batch_size
    if type(batch_size) is not int or batch_size < 1:
        raise ValueError("embedding_batch_size must be a positive integer")
    clean_texts = [_sanitize_text(text) for text in texts]

    try:
        model = _get_model()
        with _ENCODE_LOCK:
            encoded = model.encode(
                clean_texts,
                batch_size=batch_size,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        vectors = np.asarray(encoded, dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape[0] != len(clean_texts):
            raise ValueError("The embedding model returned an invalid shape")

        result = np.array(vectors, dtype=np.float32, copy=True)
        norms = np.linalg.norm(result, axis=1, keepdims=True)
        np.divide(result, norms, out=result, where=norms > 0)
        return result
    except EmbeddingUnavailableError:
        raise
    except Exception:
        raise EmbeddingUnavailableError(
            "The embedding model is unavailable."
        ) from None


def warm_up_embedding_model() -> None:
    with _WARMUP_LOCK:
        if _model is None:
            embed(["VerifAI embedding warm-up"])
