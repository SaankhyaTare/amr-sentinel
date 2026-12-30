import json

import pytest

from amr_sentinel.report import save_report
from amr_sentinel.report_validation import main, validate_report, validate_report_file


@pytest.fixture
def report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "input.txt"
    source.write_text("synthetic input", encoding="utf-8")
    path = save_report({"organism": "example"}, [], {}, source)
    return json.loads(path.read_text(encoding="utf-8"))


def test_generated_report_validates(report):
    assert validate_report(report) == []


def test_legacy_schema_without_interpretation(report):
    report["report_version"] = "1.2"
    report["provenance"]["report_schema_version"] = "1.2"
    del report["assembly_interpretation"]
    assert validate_report(report) == []


@pytest.mark.parametrize("path,value,code", [
    (("report_version",), "9.0", "version"),
    (("generated_at",), "2026-01-01", "timestamp"),
    (("provenance", "report_schema_version"), "1.2", "mismatch"),
    (("provenance", "input_file", "sha256"), "xyz", "checksum"),
    (("provenance", "amrfinderplus", "threads"), True, "value"),
    (("provenance", "amrfinderplus", "threads"), 0, "value"),
    (("provenance", "quast", "status"), [], "type"),
    (("assembly_interpretation", "status"), "unknown", "value"),
    (("genome_analysis",), {}, "type"),
])
def test_invalid_fields_are_identified(report, path, value, code):
    target = report
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    location = "$." + ".".join(path)
    assert any(item["path"] == location and item["code"] == code
               for item in validate_report(report))


def test_missing_fields_and_non_object(report):
    del report["assembly_interpretation"]
    del report["provenance"]["input_file"]
    paths = {item["path"] for item in validate_report(report)}
    assert "$.assembly_interpretation" in paths
    assert "$.provenance.input_file" in paths
    assert validate_report([])[0]["path"] == "$"


def test_cli_exit_codes(report, tmp_path, capsys):
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    assert validate_report_file(path) == []
    assert main([str(path)]) == 0
    assert "valid" in capsys.readouterr().out
    path.write_text("{}", encoding="utf-8")
    assert main([str(path)]) == 1
    assert "missing" in capsys.readouterr().err
    path.write_text("{", encoding="utf-8")
    assert main([str(path)]) == 2
    assert "Could not read" in capsys.readouterr().err
    path.write_text('{"value": NaN}', encoding="utf-8")
    assert main([str(path)]) == 2
    assert main([str(tmp_path / "missing.json")]) == 2
