import importlib.util
from pathlib import Path


def _load_helper():
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "label_helper.py"
    )
    spec = importlib.util.spec_from_file_location("label_helper", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_apply_labelling_records_selected_dois_and_writes_fake_file(tmp_path):
    helper = _load_helper()
    entries = [{"claim": "Synthetic claim", "relevant_dois": []}]
    candidates = {
        "Synthetic claim": [
            {"title": "One", "doi": "10.1234/one", "passage": "Passage"},
            {"title": "Two", "doi": "10.1234/two", "passage": "Passage"},
        ]
    }
    answers = iter(["1, 2"])
    output = []
    labelled = helper.apply_labelling(
        entries,
        candidates,
        input_fn=lambda _prompt: next(answers),
        output_fn=output.append,
    )
    assert labelled[0]["relevant_dois"] == [
        "10.1234/one",
        "10.1234/two",
    ]

    destination = tmp_path / "labelled.json"
    helper.write_labelled(labelled, destination)
    assert '"10.1234/one"' in destination.read_text(encoding="utf-8")


def test_apply_labelling_blank_skips_and_none_records_no_match():
    helper = _load_helper()
    entries = [
        {"claim": "Blank", "relevant_dois": []},
        {"claim": "None", "relevant_dois": []},
    ]
    candidates = {
        "Blank": [{"title": "One", "doi": "10.1234/one"}],
        "None": [{"title": "Two", "doi": "10.1234/two"}],
    }
    answers = iter(["", "none"])
    labelled = helper.apply_labelling(
        entries,
        candidates,
        input_fn=lambda _prompt: next(answers),
        output_fn=lambda _text: None,
    )
    assert labelled[0]["relevant_dois"] == []
    assert labelled[1]["relevant_dois"] == []
    assert "no relevant" in labelled[1]["notes"].lower()


def test_apply_passage_judgements_uses_human_labels_only(tmp_path):
    helper = _load_helper()
    entries = [{"claim": "Synthetic claim"}]
    candidates = {
        "Synthetic claim": [
            {
                "title": "One",
                "year": 2020,
                "doi": "10.1234/one",
                "passage": "A full passage",
                "origin": "From the abstract",
                "section": None,
                "system_rank": 1,
            }
        ]
    }
    answers = iter(["s"])
    rows = helper.apply_passage_judgements(
        entries,
        candidates,
        input_fn=lambda _prompt: next(answers),
        output_fn=lambda _text: None,
    )
    assert len(rows) == 1
    assert rows[0]["work_identity"] == "10.1234/one"
    assert rows[0]["label"] == "supports"
    assert rows[0]["judged_by"] == "human"


def test_entries_from_text_file_limits_to_ten_checkworthy(tmp_path):
    helper = _load_helper()
    path = tmp_path / "claims.txt"
    path.write_text("Synthetic text.", encoding="utf-8")

    class Claim:
        def __init__(self, text, checkworthy):
            self.claim_text = text
            self.is_checkworthy = checkworthy

    claims = [
        Claim(f"Synthetic claim {index}", True)
        for index in range(12)
    ]
    entries = helper.entries_from_text_file(
        path,
        lambda _text: claims,
    )

    assert len(entries) == 10
    assert entries[0]["claim"] == "Synthetic claim 0"
