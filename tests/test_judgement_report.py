import importlib.util
from pathlib import Path


def _load_module():
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "judgement_report.py"
    )
    spec = importlib.util.spec_from_file_location("judgement_report", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_summarize_judgements_top_hits_and_counts(tmp_path):
    module = _load_module()
    rows = [
        {
            "claim": "Claim",
            "system_rank": 1,
            "label": "supports",
        },
        {
            "claim": "Claim",
            "system_rank": 4,
            "label": "related",
        },
        {
            "claim": "Claim",
            "system_rank": 2,
            "label": "contradicts",
        },
    ]
    summary = module.summarize_judgements(rows)
    assert summary["overall"] == {
        "top_1": True,
        "top_3": True,
        "top_5": True,
    }
    assert summary["counts"] == {
        "supports": 1,
        "contradicts": 1,
        "related": 1,
    }


def test_report_file_fake_input(tmp_path, capsys):
    module = _load_module()
    path = tmp_path / "judgements.json"
    path.write_text(
        '[{"claim":"C","system_rank":3,"label":"supports"}]',
        encoding="utf-8",
    )
    assert module.main(["--file", str(path)]) == 0
    output = capsys.readouterr().out
    assert "top1=false" in output
    assert "top3=true" in output
    assert "Tuning observation on a small hand-labelled set; not an accuracy result." in output
