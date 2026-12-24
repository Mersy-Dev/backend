import threading

import pytest
import torch

from app.ml import nli_model


class FakeConfig:
    id2label = {
        0: "CONTRADICTION",
        1: "NEUTRAL",
        2: "ENTAILMENT",
    }
    max_position_embeddings = 32


class FakeTokenizer:
    model_max_length = 32

    def __init__(self) -> None:
        self.calls = []

    def __call__(
        self,
        premises,
        hypotheses,
        *,
        padding,
        truncation,
        max_length,
        return_tensors,
    ):
        self.calls.append(
            {
                "premises": list(premises),
                "hypotheses": list(hypotheses),
                "padding": padding,
                "truncation": truncation,
                "max_length": max_length,
                "return_tensors": return_tensors,
            }
        )
        batch_size = len(premises)
        return {
            "input_ids": torch.zeros((batch_size, 4), dtype=torch.long),
        }


class FakeModel:
    config = FakeConfig()

    def to(self, device):
        assert device == "cpu"
        return self

    def eval(self):
        return self

    def __call__(self, **_kwargs):
        batch_size = _kwargs["input_ids"].shape[0]
        logits = torch.stack(
            [
                torch.tensor([0.1, 0.2, 0.7], dtype=torch.float32)
                if index % 2 == 0
                else torch.tensor([0.6, 0.3, 0.1], dtype=torch.float32)
                for index in range(batch_size)
            ]
        )
        return type("Output", (), {"logits": logits})()


@pytest.fixture
def fake_nli(monkeypatch):
    model = FakeModel()
    tokenizer = FakeTokenizer()
    monkeypatch.setattr(nli_model, "_model", None)
    monkeypatch.setattr(nli_model, "_tokenizer", None)
    monkeypatch.setattr(nli_model, "_load_lock", threading.Lock())
    monkeypatch.setattr(nli_model, "_inference_lock", threading.Lock())
    monkeypatch.setattr(
        nli_model,
        "_load_model",
        lambda _name, _revision: (model, tokenizer),
    )
    return model, tokenizer


def test_fake_model_maps_labels_by_id2label(fake_nli):
    _model, _tokenizer = fake_nli

    result = nli_model.predict("A premise.", "A hypothesis.")

    assert set(result) == {"entailment", "contradiction", "neutral"}
    assert result["entailment"] > result["contradiction"]
    assert pytest.approx(sum(result.values()), rel=1e-6) == 1.0


def test_truncation_is_only_first_and_preserves_hypothesis(fake_nli):
    _model, tokenizer = fake_nli

    nli_model.predict("premise " * 1000, "keep this hypothesis")

    call = tokenizer.calls[-1]
    assert call["truncation"] == "only_first"
    assert call["hypotheses"] == ["keep this hypothesis"]


def test_predict_batch_returns_one_probability_map_per_pair(fake_nli):
    _model, _tokenizer = fake_nli

    results = nli_model.predict_batch(
        [("premise one", "hypothesis one"), ("premise two", "hypothesis two")]
    )

    assert len(results) == 2
    assert all(set(result) == {"entailment", "contradiction", "neutral"} for result in results)


def test_empty_input_and_empty_text_are_rejected(fake_nli):
    with pytest.raises(ValueError):
        nli_model.predict_batch([])
    with pytest.raises(ValueError):
        nli_model.predict("", "hypothesis")
    with pytest.raises(ValueError):
        nli_model.predict("premise", "")
