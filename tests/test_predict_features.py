import pytest

from amr_sentinel.predict import (
    FEATURE_SCHEMA_VERSION,
    extract_features_from_report,
    normalize_bvbrc_amr_record,
)


def test_bvbrc_real_world_quirks_duplicate_sign_combo_and_disk_diffusion():
    # Real BV-BRC row: measurement_sign='<=' AND measurement='<=1'
    dup_sign = {
        "genome_id": "573.5826",
        "genome_name": "Klebsiella pneumoniae strain W2-13-ERG8",
        "evidence": "Laboratory Method",
        "antibiotic": "gentamicin",
        "measurement_sign": "<=",
        "measurement": "<=1",
        "measurement_unit": "mg/L",
        "laboratory_typing_method": "Broth dilution",
        "resistant_phenotype": "Susceptible",
        "testing_standard": "EUCAST",
    }
    norm_dup = normalize_bvbrc_amr_record(dup_sign, observation_id="R1")
    assert norm_dup["mic_operator"] == "<="
    assert norm_dup["mic_value"] == 1.0
    assert norm_dup["mic_unit"] == "mg/L"

    # Real BV-BRC row: combination drug ratio '>2/38'
    combo = {
        "genome_id": "573.14348",
        "genome_name": "Klebsiella pneumoniae KPN722ec",
        "evidence": "Laboratory Method",
        "antibiotic": "trimethoprim/sulfamethoxazole",
        "measurement_sign": ">",
        "measurement": ">2/38",
        "measurement_unit": "mg/L",
        "laboratory_typing_method": "Broth dilution",
        "resistant_phenotype": "Resistant",
        "testing_standard": "CLSI",
    }
    norm_combo = normalize_bvbrc_amr_record(combo, observation_id="R2")
    assert norm_combo["mic_value"] is None
    assert norm_combo["mic_operator"] == ">"
    assert norm_combo["mic_ratio_raw"] == ">2/38"

    # Real BV-BRC row: disk diffusion in mm (not MIC)
    disk = {
        "genome_id": "573.24257",
        "genome_name": "Klebsiella pneumoniae strain 180",
        "evidence": "Laboratory Method",
        "antibiotic": "tobramycin",
        "measurement_sign": "=",
        "measurement": "21",
        "measurement_unit": "mm",
        "laboratory_typing_method": "Disk diffusion",
        "resistant_phenotype": "Susceptible",
        "testing_standard": "CLSI",
    }
    norm_disk = normalize_bvbrc_amr_record(disk, observation_id="R3")
    assert norm_disk["mic_value"] is None
    assert norm_disk["disk_diffusion_mm"] == 21.0


def test_extract_features_from_report_is_deterministic_and_separates_qc():
    sample_report = {
        "report_version": "1.3",
        "organism": {"organism": "Klebsiella pneumoniae"},
        "provenance": {"amrfinderplus": {"database_version": "2026-10-29.1"}},
        "quality_control": {
            "total_length": 5315120,
            "contig_count": 1,
            "n50": 5315120,
            "gc_content": 57.48,
        },
        "genome_analysis": [{"ambiguous_bases": 0}],
        "amr_detection": {
            "hits": [
                {
                    "Element symbol": "oqxB",
                    "Subtype": "AMR",
                    "Method": "EXACTX",
                },
                {
                    "Element symbol": "gyrA_S83I",
                    "Subtype": "POINT",
                    "Method": "POINTX",
                },
                {
                    "Element symbol": "aph(3'')-Ib",
                    "Subtype": "AMR",
                    "Method": "PARTIALX",
                },
                {
                    "Element symbol": "blaOXA",
                    "Subtype": "AMR",
                    "Method": "INTERNAL_STOP",
                },
            ]
        },
    }

    first = extract_features_from_report(sample_report)
    second = extract_features_from_report(sample_report)
    assert first == second
    assert first["feature_schema_version"] == FEATURE_SCHEMA_VERSION
    assert first["organism"] == "Klebsiella pneumoniae"
    assert list(first["amr_features"].keys()) == [
        "amr_gene::aph(3'')-Ib",
        "amr_gene::blaOXA",
        "amr_gene::oqxB",
        "amr_point::gyrA_S83I",
    ]
    assert first["metadata"]["exact_or_allele_hits"] == 1
    assert first["metadata"]["partial_hits"] == 1
    assert first["metadata"]["internal_stop_hits"] == 1
    assert first["qc_features"]["qc_n50"] == 5315120.0
    assert first["qc_features"]["qc_ambiguous_bases"] == 0.0


def test_extract_features_rejects_non_dict():
    with pytest.raises(ValueError):
        extract_features_from_report(["not", "a", "dict"])  # type: ignore[arg-type]
