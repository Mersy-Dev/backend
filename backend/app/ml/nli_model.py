from __future__ import annotations

import re
import threading
import unicodedata
from typing import Any, Iterable

import torch

MODEL_NAME = "facebook/bart-large-mnli"
MODEL_REVISION = "d7645e127eaf1aefc7862fd59a17a5aa8558b8ce"
MAX_PREMISE_CHARS = 100_000

_model: Any | None = None
_tokenizer: Any | None = None
_load_lock = threading.Lock()
_inference_lock = threading.Lock()


class NLIModelUnavailableError(RuntimeError):
    """Raised when the fixed NLI model cannot be used."""


def _sanitize_text(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("premise and hypothesis must be strings")
    cleaned = "".join(
        " " if unicodedata.category(character) == "Cc" else character
        for character in text
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        raise ValueError("premise and hypothesis must be non-empty")
    return cleaned


def _load_model(model_name: str, revision: str) -> tuple[Any, Any]:
    try:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            revision=revision,
            local_files_only=True,
            trust_remote_code=False,
        )
        model = AutoModelForSequenceClassification.from_pretrained(
            model_name,
            revision=revision,
            local_files_only=True,
            trust_remote_code=False,
        )
        model.to("cpu")
        model.eval()
        return model, tokenizer
    except Exception:
        raise NLIModelUnavailableError(
            "The NLI model is unavailable."
        ) from None


def _get_model(model_name: str, revision: str) -> tuple[Any, Any]:
    global _model, _tokenizer
    if _model is None:
        with _load_lock:
            if _model is None:
                _model, _tokenizer = _load_model(model_name, revision)
    return _model, _tokenizer


def _configured_label_names(model: Any, tokenizer: Any) -> dict[str, int]:
    id2label = getattr(model.config, "id2label", None)
    if not isinstance(id2label, dict) or not id2label:
        raise NLIModelUnavailableError("The NLI model has no id2label mapping.")

    by_normalized_name: dict[str, int] = {}
    for index, label in id2label.items():
        numeric_index = int(index)
        normalized = str(label).strip().lower()
        if normalized.startswith("label_"):
            raise NLIModelUnavailableError(
                "The NLI model label mapping is not usable."
            )
        normalized = re.sub(r"[^a-z]+", "_", normalized).strip("_")
        if normalized in {"entailment", "entails"}:
            normalized = "entailment"
        elif normalized in {"contradiction", "contradicts"}:
            normalized = "contradiction"
        elif normalized in {"neutral", "none", "not_enough_info"}:
            normalized = "neutral"
        else:
            raise NLIModelUnavailableError(
                "The NLI model has an unexpected label."
            )
        by_normalized_name[normalized] = numeric_index

    if set(by_normalized_name) != {"entailment", "contradiction", "neutral"}:
        raise NLIModelUnavailableError(
            "The NLI model must expose all three NLI labels."
        )
    return by_normalized_name


def _model_max_length(model: Any, tokenizer: Any) -> int:
    candidates = [
        getattr(tokenizer, "model_max_length", None),
        getattr(model.config, "max_position_embeddings", None),
    ]
    for candidate in candidates:
        if isinstance(candidate, int) and 32 <= candidate < 1_000_000:
            return candidate
    return 512


def _prepare_pairs(premise: str, hypothesis: str) -> tuple[str, str]:
    premise = _sanitize_text(premise)
    hypothesis = _sanitize_text(hypothesis)
    if len(premise) > MAX_PREMISE_CHARS:
        premise = premise[:MAX_PREMISE_CHARS]
    return premise, hypothesis


def predict(premise: str, hypothesis: str) -> dict[str, float]:
    result = predict_batch([(premise, hypothesis)])
    if not result:
        raise ValueError("NLI input must not be empty")
    return result[0]


def predict_batch(pairs: Iterable[tuple[str, str]]) -> list[dict[str, float]]:
    if not isinstance(pairs, (list, tuple)):
        pairs = list(pairs)
    if not pairs:
        raise ValueError("NLI batch must not be empty")
    if any(not isinstance(pair, tuple) or len(pair) != 2 for pair in pairs):
        raise TypeError("pairs must contain (premise, hypothesis) tuples")

    prepared = [_prepare_pairs(premise, hypothesis) for premise, hypothesis in pairs]
    with _inference_lock:
        model, tokenizer = _get_model(MODEL_NAME, MODEL_REVISION)
        label_names = _configured_label_names(model, tokenizer)
        try:
            max_length = _model_max_length(model, tokenizer)
            encoded = tokenizer(
                [premise for premise, _ in prepared],
                [hypothesis for _, hypothesis in prepared],
                padding=True,
                truncation="only_first",
                max_length=max_length,
                return_tensors="pt",
            )
            encoded = {key: value.to("cpu") for key, value in encoded.items()}
            with torch.no_grad():
                logits = model(**encoded).logits
            probabilities = torch.softmax(logits, dim=-1).detach().cpu()
        except Exception:
            raise NLIModelUnavailableError(
                "NLI inference failed."
            ) from None

    if probabilities.ndim != 2 or probabilities.shape[0] != len(prepared):
        raise NLIModelUnavailableError("The NLI model returned an invalid shape.")

    results: list[dict[str, float]] = []
    for row in probabilities:
        values = {
            name: float(row[index].item())
            for name, index in label_names.items()
        }
        results.append(
            {
                "entailment": values["entailment"],
                "contradiction": values["contradiction"],
                "neutral": values["neutral"],
            }
        )
    return results


class NLIClassifier:
    """A lazily loaded, revision-pinned, offline-only NLI classifier."""

    def __init__(
        self,
        model_name: str = MODEL_NAME,
        revision: str = MODEL_REVISION,
        *,
        local_files_only: bool = True,
    ) -> None:
        if not model_name or not revision:
            raise ValueError("model_name and revision must be non-empty")
        self.model_name = model_name
        self.revision = revision
        self.local_files_only = local_files_only
        self._model: Any | None = None
        self._tokenizer: Any | None = None
        self._load_lock = threading.Lock()
        self._inference_lock = threading.Lock()

    def _load(self) -> tuple[Any, Any]:
        try:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                revision=self.revision,
                local_files_only=self.local_files_only,
                trust_remote_code=False,
            )
            model = AutoModelForSequenceClassification.from_pretrained(
                self.model_name,
                revision=self.revision,
                local_files_only=self.local_files_only,
                trust_remote_code=False,
            )
            model.to("cpu")
            model.eval()
            return model, tokenizer
        except Exception:
            raise NLIModelUnavailableError(
                "The NLI model is unavailable."
            ) from None

    def _get_model(self) -> tuple[Any, Any]:
        if self._model is None:
            with self._load_lock:
                if self._model is None:
                    self._model, self._tokenizer = self._load()
        return self._model, self._tokenizer

    def predict(self, premise: str, hypothesis: str) -> dict[str, float]:
        return self.predict_batch([(premise, hypothesis)])[0]

    def predict_batch(
        self,
        pairs: Iterable[tuple[str, str]],
    ) -> list[dict[str, float]]:
        if not isinstance(pairs, (list, tuple)):
            pairs = list(pairs)
        if not pairs:
            raise ValueError("NLI batch must not be empty")

        prepared = [
            _prepare_pairs(premise, hypothesis)
            for premise, hypothesis in pairs
        ]
        with self._inference_lock:
            model, tokenizer = self._get_model()
            label_names = _configured_label_names(model, tokenizer)
            try:
                encoded = tokenizer(
                    [premise for premise, _ in prepared],
                    [hypothesis for _, hypothesis in prepared],
                    padding=True,
                    truncation="only_first",
                    max_length=_model_max_length(model, tokenizer),
                    return_tensors="pt",
                )
                encoded = {key: value.to("cpu") for key, value in encoded.items()}
                with torch.no_grad():
                    logits = model(**encoded).logits
                probabilities = torch.softmax(logits, dim=-1).detach().cpu()
            except Exception:
                raise NLIModelUnavailableError(
                    "NLI inference failed."
                ) from None

        if probabilities.ndim != 2 or probabilities.shape[0] != len(prepared):
            raise NLIModelUnavailableError(
                "The NLI model returned an invalid shape."
            )

        results: list[dict[str, float]] = []
        for row in probabilities:
            values = {
                name: float(row[index].item())
                for name, index in label_names.items()
            }
            results.append(
                {
                    "entailment": values["entailment"],
                    "contradiction": values["contradiction"],
                    "neutral": values["neutral"],
                }
            )
        return results
