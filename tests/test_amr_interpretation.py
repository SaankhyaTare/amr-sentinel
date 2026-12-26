from amr_sentinel.amr_interpretation import (
    interpret_amr_hits,
    classify_amrfinder_evidence
)


def make_hit(element, method):
    return {
        "Element symbol": element,
        "Method": method,
        "Class": "FOSFOMYCIN",
        "Subclass": "",
        "% Coverage of reference": "100.00",
        "% Identity to reference": "100.00"
    }


def test_known_gene_is_interpreted():

    result = interpret_amr_hits([make_hit("fosA", "EXACTX")])

    assert len(result) == 1
    assert result[0]["gene"] == "fosA"
    assert result[0]["mechanism"] == "Antibiotic inactivation"
    assert result[0]["interpretation_status"] == "ANNOTATED"


def test_mutation_is_interpreted():

    result = interpret_amr_hits([make_hit("gyrA_S83Y", "POINTX")])

    assert result[0]["gene"] == "gyrA"
    assert result[0]["mechanism"] == "Target alteration"


def test_unknown_gene_is_not_guessed():

    result = interpret_amr_hits([make_hit("unknown_gene", "BLASTX")])

    assert result[0]["interpretation_status"] == "UNANNOTATED"
    assert result[0]["mechanism"] == "Unknown or unannotated"


def test_detection_method_is_preserved():

    result = interpret_amr_hits([make_hit("fosA", "EXACTX")])

    assert result[0]["detection_method"] == "EXACTX"


def test_empty_hits_return_empty_list():

    assert interpret_amr_hits([]) == []


def test_organism_scope_is_applicable():

    result = interpret_amr_hits(
        [make_hit("oqxA", "EXACTX")],
        "Klebsiella pneumoniae"
    )

    assert result[0]["organism_applicability"] == "APPLICABLE"


def test_organism_scope_is_out_of_scope():

    result = interpret_amr_hits(
        [make_hit("oqxA", "EXACTX")],
        "Escherichia coli"
    )

    assert result[0]["organism_applicability"] == "OUT_OF_SCOPE"


def test_missing_organism_scope_is_unspecified():

    result = interpret_amr_hits(
        [make_hit("fosB", "EXACTX")],
        "Staphylococcus aureus"
    )

    assert result[0]["organism_applicability"] == "UNSPECIFIED"


def test_exact_match_classification():

    result = classify_amrfinder_evidence("EXACTX")

    assert result["evidence_classification"] == "EXACT_FULL_LENGTH_MATCH"
    assert result["functional_status_assessment"] == "NO_OBVIOUS_DISRUPTION_REPORTED"


def test_allele_match_classification():

    result = classify_amrfinder_evidence("ALLELEX")

    assert result["evidence_classification"] == "EXACT_ALLELE_MATCH"


def test_blast_match_classification():

    result = classify_amrfinder_evidence("BLASTX")

    assert result["evidence_classification"] == "NON_IDENTICAL_SEQUENCE_MATCH"


def test_partial_sequence_classification():

    result = classify_amrfinder_evidence("PARTIALX")

    assert result["evidence_classification"] == "PARTIAL_SEQUENCE"
    assert result["functional_status_assessment"] == "POTENTIALLY_INCOMPLETE"


def test_partial_contig_end_classification():

    result = classify_amrfinder_evidence("PARTIAL_CONTIG_ENDX")

    assert result["evidence_classification"] == "PARTIAL_AT_CONTIG_END"
    assert result["functional_status_assessment"] == "POTENTIALLY_INCOMPLETE_DUE_TO_ASSEMBLY"


def test_internal_stop_classification():

    result = classify_amrfinder_evidence("INTERNAL_STOP")

    assert result["evidence_classification"] == "POSSIBLE_INTERNAL_STOP"
    assert result["functional_status_assessment"] == "POTENTIALLY_DISRUPTED"


def test_frameshift_classification():

    result = classify_amrfinder_evidence("FRAMESHIFT")

    assert result["evidence_classification"] == "POSSIBLE_FRAMESHIFT"
    assert result["functional_status_assessment"] == "POTENTIALLY_DISRUPTED"


def test_point_mutation_classification():

    result = classify_amrfinder_evidence("POINTX")

    assert result["evidence_classification"] == "POINT_MUTATION"
    assert result["functional_status_assessment"] == "NOT_APPLICABLE_TO_GENE_INTEGRITY"


def test_hmm_classification():

    result = classify_amrfinder_evidence("HMM")

    assert result["evidence_classification"] == "HMM_FAMILY_MATCH"


def test_unknown_method_is_not_guessed():

    result = classify_amrfinder_evidence("SOME_FUTURE_METHOD")

    assert result["evidence_classification"] == "UNRECOGNIZED_METHOD"
    assert result["functional_status_assessment"] == "NOT_ASSESSED"


def test_original_amrfinder_evidence_is_preserved():

    hit = make_hit("fosA", "EXACTX")

    result = interpret_amr_hits([hit])

    assert result[0]["amrfinder_evidence"] == hit
    assert result[0]["amrfinder_evidence"]["% Coverage of reference"] == "100.00"


def test_missing_method_is_not_guessed():

    result = classify_amrfinder_evidence(None)

    assert result["evidence_classification"] == "UNKNOWN_METHOD"
    assert result["functional_status_assessment"] == "NOT_ASSESSED"