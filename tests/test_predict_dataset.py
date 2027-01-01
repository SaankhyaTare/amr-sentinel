import json

import pytest

from amr_sentinel.predict import (
    build_normalized_dataset,
    match_ast_to_genomes,
    normalize_bvbrc_amr_record,
    parse_censored_mic,
    validate_observation,
    validate_observations,
)


def _sample_obs(**overrides):
    base = {
        "observation_id": "OBS001",
        "isolate_id": "ISO001",
        "genome_accession": "GCF_000000001.1",
        "organism": "Klebsiella pneumoniae",
        "antibiotic": "meropenem",
        "mic_value": 0.5,
        "mic_operator": "<=",
        "mic_unit": "mg/L",
        "ast_method": "broth microdilution",
        "phenotype": "S",
        "source": "unit_test",
    }
    base.update(overrides)
    return base


def test_parse_censored_mic_preserves_operators():
    assert parse_censored_mic("<=0.5") == ("<=", 0.5)
    assert parse_censored_mic(">64") == (">", 64.0)
    assert parse_censored_mic("==2") == ("=", 2.0)
    assert parse_censored_mic(4) == ("=", 4.0)
    assert parse_censored_mic(None) == (None, None)


def test_parse_censored_mic_rejects_invalid_values():
    for bad in ("0", "-2", "abc", "NaN", True):
        with pytest.raises(ValueError):
            parse_censored_mic(bad)


def test_validate_observation_accepts_valid_and_rejects_missing_fields():
    assert validate_observation(_sample_obs()) == []

    errors = validate_observation(
        _sample_obs(isolate_id="", ast_method="", phenotype="MAYBE")
    )
    assert "missing_or_empty:isolate_id" in errors
    assert "missing_or_empty:ast_method" in errors
    assert "unsupported_phenotype:'MAYBE'" in errors


def test_validate_observation_requires_mic_unit_and_outcome():
    errors = validate_observation(_sample_obs(mic_unit=None))
    assert "missing_or_empty:mic_unit" in errors

    errors = validate_observation(
        _sample_obs(mic_value=None, mic_operator=None, phenotype=None)
    )
    assert "missing_outcome:both_mic_and_phenotype_are_null" in errors


def test_validate_observations_deduplicates_and_flags_conflicts():
    records = [
        _sample_obs(observation_id="OBS1"),
        _sample_obs(observation_id="OBS2"),  # exact duplicate
        _sample_obs(
            observation_id="OBS3",
            isolate_id="ISO002",
            genome_accession="GCF_000000002.1",
            ast_method="broth microdilution",
            phenotype="S",
        ),
        _sample_obs(
            observation_id="OBS4",
            isolate_id="ISO002",
            genome_accession="GCF_000000002.1",
            ast_method="disk diffusion",
            phenotype="R",  # conflicts with OBS3
        ),
    ]
    valid, exclusions = validate_observations(records)
    assert [r["observation_id"] for r in valid] == ["OBS1"]
    reasons = [reason for ex in exclusions for reason in ex["reasons"]]
    assert "duplicate_observation" in reasons
    assert reasons.count("conflicting_ast_measurement") == 2


def test_normalize_bvbrc_amr_record_excludes_computational_rows():
    computational = {
        "genome_id": "573.123",
        "evidence": "Computational Method",
        "antibiotic": "meropenem",
        "resistant_phenotype": "Resistant",
    }
    assert normalize_bvbrc_amr_record(computational, observation_id="OBS1") is None

    lab = {
        "genome_id": "573.123",
        "genome_name": "Klebsiella pneumoniae",
        "evidence": "Laboratory Method",
        "antibiotic": "Meropenem",
        "measurement": "64",
        "measurement_sign": ">",
        "measurement_unit": "mg/L",
        "laboratory_typing_method": "Broth dilution",
        "resistant_phenotype": "Resistant",
        "testing_standard": "CLSI",
    }
    norm = normalize_bvbrc_amr_record(lab, observation_id="OBS2")
    assert norm is not None
    assert norm["mic_operator"] == ">"
    assert norm["mic_value"] == 64.0
    assert norm["phenotype"] == "R"
    assert norm["antibiotic"] == "meropenem"


def test_match_ast_to_genomes_handles_exact_unmatched_and_ambiguous():
    ast = [
        _sample_obs(observation_id="M1", genome_accession="GCF_1"),
        _sample_obs(observation_id="U1", genome_accession="GCF_MISSING", isolate_id="ISO_X"),
        _sample_obs(observation_id="A1", genome_accession="GCF_DUP"),
    ]
    genomes = [
        {"genome_accession": "GCF_1", "isolate_id": "ISO_1"},
        {"genome_accession": "GCF_DUP", "isolate_id": "ISO_DUP_A"},
        {"genome_accession": "GCF_DUP", "isolate_id": "ISO_DUP_B"},
    ]
    result = match_ast_to_genomes(ast, genomes)
    assert [r["observation_id"] for r in result["matched"]] == ["M1"]
    assert [r["observation_id"] for r in result["unmatched"]] == ["U1"]
    assert [r["observation_id"] for r in result["ambiguous"]] == ["A1"]
    assert result["report"]["duplicate_matches"] == 1


def test_build_normalized_dataset_writes_outputs(tmp_path):
    obs = [_sample_obs(observation_id="OBS1", genome_accession="GCF_1")]
    genomes = [{"genome_accession": "GCF_1", "isolate_id": "ISO001"}]

    bundle = build_normalized_dataset(obs, genomes, output_dir=tmp_path)
    assert bundle["matching_report"]["matched_observations"] == 1
    assert (tmp_path / "normalized_observations.json").is_file()
    assert (tmp_path / "exclusion_log.json").is_file()
    assert (tmp_path / "matching_report.json").is_file()

    saved = json.loads((tmp_path / "normalized_observations.json").read_text(encoding="utf-8"))
    assert len(saved) == 1
    assert saved[0]["mic_operator"] == "<="
