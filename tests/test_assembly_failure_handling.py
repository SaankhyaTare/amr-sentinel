import importlib
import json
import subprocess

import pytest

from amr_sentinel import assembly_qc
from amr_sentinel.report import save_report


@pytest.mark.parametrize("returncode,expected", [
    (1, "QUAST failed with exit code 1"),
    (0, "report.tsv was not found"),
])
def test_quast_execution_failure_is_explicit(tmp_path, monkeypatch, returncode, expected):
    source = tmp_path / "input.txt"
    source.write_text("synthetic input", encoding="utf-8")
    monkeypatch.setattr(assembly_qc, "_find_quast_command", lambda: "mock-quast")
    monkeypatch.setattr(assembly_qc, "_get_quast_version", lambda _: "test")
    monkeypatch.setattr(
        assembly_qc.subprocess, "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], returncode, stdout="", stderr="simulated failure"
        ),
    )
    with pytest.raises(RuntimeError, match=expected):
        assembly_qc.run_quast(source, output_root=tmp_path / "output")


def test_cli_stops_with_clear_message_when_quast_fails(monkeypatch, capsys):
    cli = importlib.import_module("amr_sentinel.main")
    answers = iter(["input", "", "", "n", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr(cli, "identify_organism", lambda _: {
        "identified": True, "organism": "example", "strain": "example",
    })
    monkeypatch.setattr(cli, "analyse_genome", lambda _: [
        {"length": 10, "gc_content": 50, "ambiguous_bases": 0}
    ])
    monkeypatch.setattr(cli, "analyse_qc", lambda _: {
        "total_length": 10, "contig_count": 1, "n50": 10, "gc_content": 50,
    })

    def fail_quast(*args, **kwargs):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(cli, "run_quast", fail_quast)
    monkeypatch.setattr(cli, "run_amrfinder", lambda **kwargs: pytest.fail("continued"))
    monkeypatch.setattr(cli, "save_report", lambda *args, **kwargs: pytest.fail("saved"))
    cli.main()
    assert "Assembly quality assessment failed: simulated failure" in capsys.readouterr().out


def test_report_preserves_explicit_failed_status(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "input.txt"
    source.write_text("synthetic input", encoding="utf-8")
    failed = {"status": "failed", "message": "simulated failure", "metrics": {}}
    path = save_report({"organism": "example"}, [], {}, source,
                       assembly_quality_result=failed)
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["assembly_quality"] == failed
    assert report["provenance"]["quast"]["status"] == "failed"
    assert report["assembly_interpretation"]["status"] == "unavailable"
