import pytest

from amr_sentinel.assembly_interpretation import interpret_assembly_quality


def completed(**metrics):
    return {"status": "completed", "metrics": metrics}


def test_metrics_without_default_thresholds():
    result = interpret_assembly_quality(completed(**{
        "# contigs": "200",
        "# N's per 100 kbp": "12.5",
        "N50": "4000",
    }))
    assert result["status"] == "completed"
    assert result["metrics"] == {
        "contig_count": 200, "ns_per_100kbp": 12.5, "n50": 4000
    }
    assert result["warnings"] == []
    assert result["thresholds"] == {}


def test_thresholds_are_strictly_greater_than():
    result = interpret_assembly_quality(
        completed(**{"# contigs": "10", "# N's per 100 kbp": "2.1", "N50": "50"}),
        thresholds={"contig_count": 10, "ns_per_100kbp": 2},
    )
    assert len(result["warnings"]) == 1
    warning = result["warnings"][0]
    assert warning["metric"] == "ns_per_100kbp"
    assert warning["observed"] == 2.1
    assert warning["threshold"] == 2
    assert warning["severity"] == "review"
    assert warning["rationale"]


def test_contig_alias_and_warning():
    result = interpret_assembly_quality(
        completed(**{"# contigs (>= 0 bp)": "11", "N50": "5"}),
        thresholds={"contig_count": 10},
    )
    assert result["status"] == "partial"
    assert result["metrics"]["contig_count"] == 11
    assert result["warnings"][0]["metric"] == "contig_count"
    assert "ns_per_100kbp" in result["metric_issues"]


@pytest.mark.parametrize("quast", [
    None, [], {}, {"status": "not_available", "metrics": {}},
    {"status": "completed", "metrics": None},
])
def test_unavailable_results(quast):
    result = interpret_assembly_quality(quast)
    assert result["status"] == "unavailable"
    assert result["warnings"] == []
    assert "quast" in result["metric_issues"]


@pytest.mark.parametrize("value", [
    None, True, "", "NaN", "inf", "-1", "1.5", [],
])
def test_malformed_count_is_reported(value):
    result = interpret_assembly_quality(completed(**{"# contigs": value}))
    assert result["status"] == "unavailable"
    assert "contig_count" in result["metric_issues"]


def test_rate_out_of_range():
    result = interpret_assembly_quality(completed(**{
        "# N's per 100 kbp": "100001", "N50": "0",
    }))
    assert result["status"] == "partial"
    assert "ns_per_100kbp" in result["metric_issues"]
    assert result["metrics"]["n50"] == 0


@pytest.mark.parametrize("thresholds", [
    [], {"n50": 10}, {"contig_count": -1}, {"contig_count": 1.5},
    {"ns_per_100kbp": float("nan")}, {"ns_per_100kbp": 100001},
])
def test_invalid_configuration_is_rejected(thresholds):
    with pytest.raises(ValueError):
        interpret_assembly_quality(None, thresholds=thresholds)
