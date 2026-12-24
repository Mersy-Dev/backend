from __future__ import annotations

import argparse
import json
import random
import tarfile
import time
import urllib.request
from pathlib import Path
from typing import Iterable
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from app.ml.nli_model import NLIClassifier


CANDIDATES = [
    {
        "name": "facebook/bart-large-mnli",
        "revision": "d7645e127eaf1aefc7862fd59a17a5aa8558b8ce",
        "download_bytes": 1629437147,
        "download_size": "1.52 GiB",
        "parameters": "407344133",
        "license": "MIT",
        "max_length": 1024,
    },
    {
        "name": "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli",
        "revision": "6f5cf0a2b59cabb106aca4c287eed12e357e90eb",
        "download_bytes": 368877646,
        "download_size": "351.79 MiB",
        "parameters": "184424963",
        "license": "MIT",
        "max_length": 512,
    },
    {
        "name": "cross-encoder/nli-deberta-v3-xsmall",
        "revision": "a150876415327c80daeff35ca6f68f5ed8cf5c24",
        "download_bytes": 283353172,
        "download_size": "270.19 MiB",
        "parameters": "70831619",
        "license": "Apache-2.0",
        "max_length": 512,
    },
    {
        "name": "typeform/distilbert-base-uncased-mnli",
        "revision": "cfa538a0fddbbd978fefe8966c1aeff7ad409c90",
        "download_bytes": 267835640,
        "download_size": "255.42 MiB",
        "parameters": "66955779",
        "license": "Unknown",
        "max_length": 512,
    },
]

SCIFACT_URL = (
    "https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz"
)
DATA_DIR = Path(__file__).resolve().parents[1] / "evaluation" / "data"
JUDGEMENTS_PATH = (
    Path(__file__).resolve().parents[1] / "evaluation" / "passage_judgements.json"
)
OUTPUT_PATH = (
    Path(__file__).resolve().parents[1] / "evaluation" / "nli_model_comparison.txt"
)

FIXED_PAIRS = [
    (
        "The Dartmouth Summer Research Project on Artificial Intelligence was organized in 1956.",
        "The Dartmouth Conference took place in 1956.",
    ),
    (
        "The Dartmouth Summer Research Project on Artificial Intelligence was organized in 1965.",
        "The Dartmouth Conference took place in 1956.",
    ),
    (
        "John McCarthy proposed the term artificial intelligence in 1955.",
        'John McCarthy coined the term "artificial intelligence".',
    ),
    (
        "John McCarthy proposed the term artificial intelligence in 1955.",
        "John McCarthy did not coin the term artificial intelligence.",
    ),
    (
        "A study reported a statistically significant association.",
        "A study proved that every treatment is effective.",
    ),
    (
        "One laboratory study observed a short-term effect.",
        "The intervention is universally beneficial for all patients.",
    ),
]


def _download_scifact() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    claims_path = DATA_DIR / "claims_dev.jsonl"
    corpus_path = DATA_DIR / "corpus.jsonl"
    if claims_path.exists() and corpus_path.exists():
        return
    archive_path = DATA_DIR / "data.tar.gz"
    urllib.request.urlretrieve(SCIFACT_URL, archive_path)
    with tarfile.open(archive_path, "r:gz") as archive:
        archive.extractall(DATA_DIR)
    extracted = DATA_DIR / "data"
    if extracted.exists():
        for name in ("claims_dev.jsonl", "corpus.jsonl"):
            source = extracted / name
            if source.exists():
                source.replace(DATA_DIR / name)


def _read_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _scifact_pairs(limit: int = 200, seed: int = 42) -> list[tuple[str, str, str]]:
    claims = _read_jsonl(DATA_DIR / "claims_dev.jsonl")
    corpus = _read_jsonl(DATA_DIR / "corpus.jsonl")
    abstracts = {
        str(doc["doc_id"]): " ".join(doc.get("abstract") or [])
        for doc in corpus
    }

    pairs: list[tuple[str, str, str]] = []
    eligible: list[dict] = []
    for claim in claims:
        evidence = claim.get("evidence") or {}
        if evidence:
            eligible.append(claim)
    random.Random(seed).shuffle(eligible)

    for claim in eligible:
        if len(pairs) >= limit:
            break
        for doc_id, annotations in (claim.get("evidence") or {}).items():
            abstract = abstracts.get(str(doc_id), "").strip()
            if not abstract:
                continue
            labels = {str(annotation.get("label", "")).upper() for annotation in annotations}
            if "SUPPORT" in labels:
                target = "entailment"
            elif "CONTRADICT" in labels:
                target = "contradiction"
            else:
                target = "neutral"
            pairs.append((abstract, str(claim["claim"]), target))
            break
    return pairs


def _judged_pairs() -> list[tuple[str, str, str]]:
    if not JUDGEMENTS_PATH.exists():
        return []
    rows = json.loads(JUDGEMENTS_PATH.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        return []
    mapping = {"s": "entailment", "c": "contradiction", "r": "neutral", "u": "neutral"}
    return [
        (str(row["passage_text"]), str(row["claim"]), mapping[str(row["label"]).lower()])
        for row in rows
        if str(row.get("label", "")).lower() in mapping
        and row.get("passage_text")
        and row.get("claim")
    ]


def _argmax_label(probabilities: dict[str, float]) -> str:
    return max(
        ("entailment", "contradiction", "neutral"),
        key=lambda label: probabilities[label],
    )


def _metrics(
    truths: list[str],
    predictions: list[str],
) -> tuple[dict, list[list[int]], str]:
    labels = ["entailment", "contradiction", "neutral"]
    precision, recall, f1, support = precision_recall_fscore_support(
        truths,
        predictions,
        labels=labels,
        zero_division=0,
    )
    metrics = {
        "accuracy": float(accuracy_score(truths, predictions)),
        "macro_f1": float(f1_score(truths, predictions, labels=labels, average="macro", zero_division=0)),
        "per_class": {
            label: {
                "precision": float(precision[index]),
                "recall": float(recall[index]),
                "f1": float(f1[index]),
                "support": int(support[index]),
            }
            for index, label in enumerate(labels)
        },
    }
    matrix = confusion_matrix(truths, predictions, labels=labels).tolist()
    matrix_text = (
        "confusion_matrix rows=true columns="
        "[entailment,contradiction,neutral]\n"
        + "\n".join(str(row) for row in matrix)
    )
    return metrics, matrix, matrix_text


def _predict(
    classifier: NLIClassifier,
    pairs: Iterable[tuple[str, str]],
) -> tuple[list[dict[str, float]], float, float]:
    pairs_list = list(pairs)
    if not pairs_list:
        return [], 0.0, 0.0

    cold_start = time.perf_counter()
    first = classifier.predict(pairs_list[0][0], pairs_list[0][1])
    cold_seconds = time.perf_counter() - cold_start

    remaining = pairs_list[1:]
    if remaining:
        warm_start = time.perf_counter()
        classifier.predict_batch(remaining)
        warm_seconds = (time.perf_counter() - warm_start) / len(remaining)
    else:
        warm_seconds = cold_seconds

    all_outputs = [first]
    if remaining:
        all_outputs.extend(classifier.predict_batch(remaining))
    return all_outputs, cold_seconds, warm_seconds


def _ensure_models_downloaded(candidate_names: list[str] | None = None) -> None:
    try:
        from huggingface_hub import snapshot_download
    except Exception as exc:
        raise RuntimeError(
            "huggingface_hub is unavailable; install it into the venv before model download."
        ) from exc
    selected = CANDIDATES
    if candidate_names:
        selected_names = set(candidate_names)
        selected = [
            candidate
            for candidate in CANDIDATES
            if candidate["name"] in selected_names
        ]
    for candidate in selected:
        snapshot_download(
            candidate["name"],
            revision=candidate["revision"],
            local_files_only=False,
            allow_patterns=[
                "config.json",
                "tokenizer.json",
                "tokenizer_config.json",
                "special_tokens_map.json",
                "added_tokens.json",
                "spm.model",
                "vocab.json",
                "vocab.txt",
                "merges.txt",
                "*.safetensors",
            ],
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--download-only", action="store_true")
    parser.add_argument("--candidate", action="append")
    args = parser.parse_args()

    _download_scifact()
    if args.download_only:
        _ensure_models_downloaded(args.candidate)
        print("Downloaded SciFact and pinned model revisions.")
        return 0

    scifact_pairs = _scifact_pairs(limit=200, seed=42)
    judged_pairs = _judged_pairs()
    lines: list[str] = []
    lines.append("NLI MODEL COMPARISON")
    lines.append(
        "Dataset licence: claims CC BY 4.0; abstracts ODC-By 1.0."
    )
    lines.append(f"SciFact dev pairs: {len(scifact_pairs)}")
    lines.append(
        "Judged-passage rows: "
        f"{len(judged_pairs)}"
        + (" (skipped; fewer than 10)" if len(judged_pairs) < 10 else "")
    )

    for candidate in CANDIDATES:
        if args.candidate and candidate["name"] not in set(args.candidate):
            continue
        lines.append("")
        lines.append(
            f"MODEL {candidate['name']} revision={candidate['revision']} "
            f"parameters={candidate['parameters']} license={candidate['license']} "
            f"download={candidate['download_size']} max_length={candidate['max_length']}"
        )
        classifier = NLIClassifier(
            candidate["name"],
            candidate["revision"],
            local_files_only=True,
        )

        scifact_outputs, cold_seconds, warm_seconds = _predict(
            classifier,
            [(premise, hypothesis) for premise, hypothesis, _ in scifact_pairs],
        )
        scifact_truths = [target for _premise, _hypothesis, target in scifact_pairs]
        scifact_predictions = [
            _argmax_label(probabilities) for probabilities in scifact_outputs
        ]
        scifact_metrics, scifact_matrix, scifact_matrix_text = _metrics(
            scifact_truths,
            scifact_predictions,
        )
        lines.append(
            f"SciFact accuracy={scifact_metrics['accuracy']:.6f} "
            f"macro_f1={scifact_metrics['macro_f1']:.6f}"
        )
        for label, values in scifact_metrics["per_class"].items():
            lines.append(
                f"SciFact {label}: precision={values['precision']:.6f} "
                f"recall={values['recall']:.6f} f1={values['f1']:.6f} "
                f"support={values['support']}"
            )
        lines.append(scifact_matrix_text)
        lines.append(
            f"timing cold_first={cold_seconds:.3f}s warm_average={warm_seconds:.6f}s "
            "peak_memory=unmeasurable"
        )

        if judged_pairs:
            judged_outputs, _judged_cold, _judged_warm = _predict(
                classifier,
                [(premise, hypothesis) for premise, hypothesis, _ in judged_pairs],
            )
            judged_truths = [target for _premise, _hypothesis, target in judged_pairs]
            judged_predictions = [
                _argmax_label(probabilities) for probabilities in judged_outputs
            ]
            judged_metrics, _judged_matrix, judged_matrix_text = _metrics(
                judged_truths,
                judged_predictions,
            )
            lines.append(
                f"Passages accuracy={judged_metrics['accuracy']:.6f} "
                f"macro_f1={judged_metrics['macro_f1']:.6f}"
            )
            for label, values in judged_metrics["per_class"].items():
                lines.append(
                    f"Passages {label}: precision={values['precision']:.6f} "
                    f"recall={values['recall']:.6f} f1={values['f1']:.6f} "
                    f"support={values['support']}"
                )
            lines.append(judged_matrix_text)

        lines.append("FIXED PAIRS")
        fixed_outputs = classifier.predict_batch(FIXED_PAIRS)
        for pair_index, (premise, hypothesis) in enumerate(FIXED_PAIRS):
            probabilities = fixed_outputs[pair_index]
            lines.append(
                f"Pair {pair_index + 1}: entailment={probabilities['entailment']:.6f} "
                f"contradiction={probabilities['contradiction']:.6f} "
                f"neutral={probabilities['neutral']:.6f}"
            )

    lines.append("")
    lines.append(
        "Tuning observation on a small sample; not an accuracy result for VerifAI."
    )
    text = "\n".join(lines) + "\n"
    OUTPUT_PATH.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
