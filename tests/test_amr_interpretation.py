from amr_sentinel.amr_interpretation import interpret_amr_hits


def test_known_gene_is_interpreted():

    hits = [
        {
            "Element symbol": "fosA",
            "Method": "EXACTX",
            "Class": "FOSFOMYCIN",
            "Subclass": ""
        }
    ]

    result = interpret_amr_hits(hits)

    assert len(result) == 1
    assert result[0]["gene"] == "fosA"
    assert result[0]["mechanism"] == "Antibiotic inactivation"
    assert result[0]["interpretation_status"] == "ANNOTATED"


def test_mutation_is_interpreted():

    hits = [
        {
            "Element symbol": "gyrA_S83Y",
            "Method": "POINTX",
            "Class": "QUINOLONE",
            "Subclass": ""
        }
    ]

    result = interpret_amr_hits(hits)

    assert result[0]["gene"] == "gyrA"
    assert result[0]["mechanism"] == "Target alteration"


def test_unknown_gene_is_not_guessed():

    hits = [
        {
            "Element symbol": "unknown_gene",
            "Method": "BLASTX",
            "Class": "UNKNOWN",
            "Subclass": ""
        }
    ]

    result = interpret_amr_hits(hits)

    assert result[0]["interpretation_status"] == "UNANNOTATED"
    assert result[0]["mechanism"] == "Unknown or unannotated"


def test_detection_method_is_preserved():

    hits = [
        {
            "Element symbol": "fosA",
            "Method": "EXACTX",
            "Class": "FOSFOMYCIN",
            "Subclass": ""
        }
    ]

    result = interpret_amr_hits(hits)

    assert result[0]["detection_method"] == "EXACTX"


def test_empty_hits_return_empty_list():

    result = interpret_amr_hits([])

    assert result == []
def test_organism_scope_is_applicable():
    hits = [{
        "Element symbol": "oqxA",
        "Method": "EXACTX",
        "Class": "QUINOLONE",
        "Subclass": ""
    }]

    result = interpret_amr_hits(hits, "Klebsiella pneumoniae")

    assert result[0]["organism_applicability"] == "APPLICABLE"


def test_organism_scope_is_out_of_scope():
    hits = [{
        "Element symbol": "oqxA",
        "Method": "EXACTX",
        "Class": "QUINOLONE",
        "Subclass": ""
    }]

    result = interpret_amr_hits(hits, "Escherichia coli")

    assert result[0]["organism_applicability"] == "OUT_OF_SCOPE"


def test_missing_organism_scope_is_unspecified():
    hits = [{
        "Element symbol": "fosB",
        "Method": "EXACTX",
        "Class": "FOSFOMYCIN",
        "Subclass": ""
    }]

    result = interpret_amr_hits(hits, "Staphylococcus aureus")

    assert result[0]["organism_applicability"] == "UNSPECIFIED"