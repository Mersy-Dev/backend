import hashlib
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import ModuleType

import numpy as np
import pytest

from app.config import settings
from app.ml import embedding_model
from app.ml.embedding_model import EmbeddingUnavailableError


def _hash_vector(text: str, dimensions: int = 32) -> np.ndarray:
    vector = np.zeros(dimensions, dtype=np.float32)
    for token in re.findall(r"\w+", text.casefold()):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        vector[index] += 1.0 if digest[4] & 1 else -1.0
    return vector


class FakeEmbedder:
    max_seq_length = 8

    def __init__(self) -> None:
        self.batches: list[list[str]] = []
        self.batch_sizes: list[int] = []

    def encode(
        self,
        texts,
        *,
        batch_size,
        convert_to_numpy,
        normalize_embeddings,
        show_progress_bar,
    ):
        self.batches.append(list(texts))
        self.batch_sizes.append(batch_size)
        return np.stack([_hash_vector(text) for text in texts])


@pytest.fixture
def fake_model(monkeypatch):
    model = FakeEmbedder()
    load_count = []
    monkeypatch.setattr(embedding_model, "_model", None)
    monkeypatch.setattr(embedding_model, "_MODEL_LOCK", threading.Lock())
    monkeypatch.setattr(
        embedding_model, "_load_model", lambda: load_count.append(True) or model
    )
    monkeypatch.setattr(settings, "embedding_batch_size", 2)
    return model, load_count


def test_embedding_loader_is_lazy_and_empty_input_does_not_load_model(
    fake_model,
):
    model, load_count = fake_model

    empty = embedding_model.embed([])
    result = embedding_model.embed(["first text"])

    assert empty.shape == (0, 0)
    assert empty.dtype == np.float32
    assert load_count == [True]
    assert result.dtype == np.float32
    assert model.batches == [["first text"]]


def test_loader_uses_fixed_model_revision_without_remote_code(monkeypatch):
    calls = []

    class FakeSentenceTransformer:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))

    fake_package = ModuleType("sentence_transformers")
    fake_package.SentenceTransformer = FakeSentenceTransformer
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_package)
    monkeypatch.setattr(settings, "embedding_model_path", "")

    embedding_model._load_model()

    assert calls == [
        (
            embedding_model.MODEL_NAME,
            {
                "revision": embedding_model.MODEL_REVISION,
                "trust_remote_code": False,
                "device": "cpu",
            },
        )
    ]


def test_loader_uses_configured_offline_path_without_remote_code(monkeypatch):
    calls = []

    class FakeSentenceTransformer:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))

    fake_package = ModuleType("sentence_transformers")
    fake_package.SentenceTransformer = FakeSentenceTransformer
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_package)
    monkeypatch.setattr(
        settings,
        "embedding_model_path",
        "C:\\models\\synthetic-embedding-model",
    )

    embedding_model._load_model()

    assert calls == [
        (
            "C:\\models\\synthetic-embedding-model",
            {
                "trust_remote_code": False,
                "device": "cpu",
                "local_files_only": True,
            },
        )
    ]


def test_embedding_batches_sanitizes_controls_and_normalizes_rows(
    fake_model,
):
    model, _load_count = fake_model
    texts = ["one\x00 two", "three\nfour", "five", "six", "seven"]

    result = embedding_model.embed(texts)

    assert model.batches == [["one two", "three four", "five", "six", "seven"]]
    assert model.batch_sizes == [2]
    assert result.shape == (5, 32)
    assert result.dtype == np.float32
    assert np.allclose(np.linalg.norm(result, axis=1), 1.0)


def test_embedding_loader_is_thread_safe(fake_model, monkeypatch):
    model, _load_count = fake_model
    load_count = []
    load_lock = threading.Lock()

    def load_model():
        with load_lock:
            load_count.append(True)
        time.sleep(0.01)
        return model

    monkeypatch.setattr(embedding_model, "_load_model", load_model)
    with ThreadPoolExecutor(max_workers=8) as executor:
        outputs = list(
            executor.map(
                lambda _index: embedding_model.embed(["same"]),
                range(16),
            )
        )

    assert len(load_count) == 1
    assert all(np.array_equal(outputs[0], output) for output in outputs[1:])


def test_embedding_encoding_is_serialized_across_threads(fake_model):
    model, _load_count = fake_model
    active_encodes = 0
    maximum_active_encodes = 0
    state_lock = threading.Lock()
    original_encode = model.encode

    def tracked_encode(*args, **kwargs):
        nonlocal active_encodes, maximum_active_encodes
        with state_lock:
            active_encodes += 1
            maximum_active_encodes = max(
                maximum_active_encodes, active_encodes
            )
        try:
            time.sleep(0.01)
            return original_encode(*args, **kwargs)
        finally:
            with state_lock:
                active_encodes -= 1

    model.encode = tracked_encode
    with ThreadPoolExecutor(max_workers=8) as executor:
        list(
            executor.map(
                lambda index: embedding_model.embed([f"text {index}"]),
                range(16),
            )
        )

    assert maximum_active_encodes == 1


def test_warm_up_uses_the_embedding_pipeline(fake_model):
    model, load_count = fake_model

    embedding_model.warm_up_embedding_model()

    assert load_count == [True]
    assert model.batches == [["VerifAI embedding warm-up"]]


def test_model_loading_and_encoding_failures_have_safe_typed_errors(
    fake_model, monkeypatch, caplog
):
    _model, _load_count = fake_model
    secret_text = "private claim text"
    monkeypatch.setattr(
        embedding_model,
        "_load_model",
        lambda: (_ for _ in ()).throw(OSError("local secret path")),
    )

    with pytest.raises(EmbeddingUnavailableError) as error:
        embedding_model.embed([secret_text])

    assert "unavailable" in str(error.value)
    assert "local secret path" not in str(error.value)
    assert secret_text not in str(error.value)
    assert secret_text not in caplog.text


def test_encoding_failure_is_wrapped_without_exposing_model_error(
    fake_model, monkeypatch
):
    _model, _load_count = fake_model

    class BrokenEmbedder:
        def encode(self, *_args, **_kwargs):
            raise RuntimeError("sensitive model detail")

    monkeypatch.setattr(embedding_model, "_model", BrokenEmbedder())

    with pytest.raises(EmbeddingUnavailableError) as error:
        embedding_model.embed(["synthetic input"])

    assert "sensitive model detail" not in str(error.value)
