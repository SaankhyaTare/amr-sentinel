import json

import pytest

from amr_sentinel.report import save_report


@pytest.mark.parametrize("quast,thresholds,status,warning_count", [
    ({"status": "completed", "metrics": {
        "# contigs": "12", "# N's per 100 kbp": "2", "N50": "100"
    }}, {"contig_count": 10}, "completed", 1),
    ({"status": "completed", "metrics": {
        "# contigs": "12", "N50": "100"
    }}, None, "partial", 0),
    ({"status": "not_available", "metrics": {}}, None, "unavailable", 0),
    (None, None, "unavailable", 0),
])
def test_report_includes_aggregate_interpretation(
    tmp_path, monkeypatch, quast, thresholds, status, warning_count
):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "input.txt"
    source.write_text("synthetic input", encoding="utf-8")
    path = save_report(
        {"organism": "example"}, [], {}, source,
        assembly_quality_result=quast, assembly_thresholds=thresholds,
    )
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["report_version"] == "1.3"
    assert report["provenance"]["report_schema_version"] == "1.3"
    assert report["assembly_quality"] == (quast or {})
    interpretation = report["assembly_interpretation"]
    assert interpretation["status"] == status
    assert len(interpretation["warnings"]) == warning_count
    assert interpretation["thresholds"] == (thresholds or {})


def test_cli_reports_aggregate_status_and_forwards_quast(monkeypatch, capsys):
    import importlib

    cli = importlib.import_module("amr_sentinel.main")
    answers = iter(["input", "", "", "n", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr(cli, "identify_organism", lambda _: {
        "identified": True, "organism": "example", "strain": "example",
        "amrfinder_organism": "example",
    })
    monkeypatch.setattr(cli, "analyse_genome", lambda _: [
        {"length": 10, "gc_content": 50, "ambiguous_bases": 0}
    ])
    monkeypatch.setattr(cli, "analyse_qc", lambda _: {
        "total_length": 10, "contig_count": 1, "n50": 10, "gc_content": 50,
    })
    quast = {"status": "not_available", "message": "not installed", "metrics": {}}
    monkeypatch.setattr(cli, "run_quast", lambda *args, **kwargs: quast)
    monkeypatch.setattr(cli, "run_amrfinder", lambda **kwargs: {
        "total_hits": 0, "plus_mode": False, "threads": 4, "hits": [],
    })
    monkeypatch.setattr(cli, "interpret_amr_hits", lambda *args: [])
    saved = {}

    def fake_save(*args, **kwargs):
        saved.update(kwargs)
        return "example.json"

    monkeypatch.setattr(cli, "save_report", fake_save)
    cli.main()
    assert saved["assembly_quality_result"] == quast
    assert "Assembly interpretation: unavailable" in capsys.readouterr().out
