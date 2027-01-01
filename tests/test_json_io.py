import pytest

from amr_sentinel.json_io import MAX_JSON_DEPTH, loads_strict
from amr_sentinel.report_validation import main, validate_report_file


def test_valid_json_preserves_values():
    assert loads_strict('{"a": [1, 2.5, null], "b": true}') == {
        "a": [1, 2.5, None], "b": True,
    }


@pytest.mark.parametrize("raw", [
    '{"a": 1, "a": 2}',
    '{"outer": {"a": 1, "a": 2}}',
    '{"a": NaN}', '{"a": Infinity}', '{"a": -Infinity}',
    '{"a": 1e999}',
])
def test_ambiguous_or_nonfinite_json_is_rejected(raw):
    with pytest.raises(ValueError):
        loads_strict(raw)


def test_excessive_nesting_is_reported_as_value_error():
    with pytest.raises(ValueError):
        loads_strict("[" * 3000 + "0" + "]" * 3000)


def test_nesting_limit_boundary():
    loads_strict("[" * MAX_JSON_DEPTH + "0" + "]" * MAX_JSON_DEPTH)
    with pytest.raises(ValueError, match="nesting"):
        loads_strict("[" * (MAX_JSON_DEPTH + 1) + "0" + "]" * (MAX_JSON_DEPTH + 1))


def test_brackets_in_strings_do_not_count_as_nesting():
    import json

    value = '"\\' + "[" * (MAX_JSON_DEPTH + 1)
    assert loads_strict(json.dumps(value)) == value


def test_report_file_and_cli_reject_duplicate_keys(tmp_path, capsys):
    path = tmp_path / "report.json"
    path.write_text('{"report_version": "1.2", "report_version": "1.3"}',
                    encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        validate_report_file(path)
    assert main([str(path)]) == 2
    assert "Duplicate" in capsys.readouterr().err
