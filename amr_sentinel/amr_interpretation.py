"""
AMR Sentinel - Evidence-aware AMR Interpretation

Interprets AMRFinderPlus findings using:
1. A biological annotation knowledge base.
2. Organism applicability.
3. AMRFinderPlus detection methods.
4. Sequence evidence preservation.

These interpretations do not independently establish
gene functionality or clinical antimicrobial susceptibility.
"""

import json
from pathlib import Path


KNOWLEDGE_BASE_PATH = (
    Path(__file__).resolve().parent.parent
    / "knowledge_base"
    / "amr_annotations.json"
)


EVIDENCE_CLASSIFICATIONS = {
    "EXACTX": (
        "EXACT_FULL_LENGTH_MATCH",
        "An exact full-length match identified using translated nucleotide search.",
        "NO_OBVIOUS_DISRUPTION_REPORTED"
    ),
    "EXACTP": (
        "EXACT_FULL_LENGTH_MATCH",
        "An exact full-length match identified using protein sequence search.",
        "NO_OBVIOUS_DISRUPTION_REPORTED"
    ),
    "ALLELEX": (
        "EXACT_ALLELE_MATCH",
        "An exact match to a named allele identified using translated nucleotide search.",
        "NO_OBVIOUS_DISRUPTION_REPORTED"
    ),
    "ALLELEP": (
        "EXACT_ALLELE_MATCH",
        "An exact match to a named allele identified using protein sequence search.",
        "NO_OBVIOUS_DISRUPTION_REPORTED"
    ),
    "BLASTX": (
        "NON_IDENTICAL_SEQUENCE_MATCH",
        "A sequence match identified using translated nucleotide search.",
        "NO_OBVIOUS_DISRUPTION_REPORTED"
    ),
    "BLASTP": (
        "NON_IDENTICAL_SEQUENCE_MATCH",
        "A sequence match identified using protein search.",
        "NO_OBVIOUS_DISRUPTION_REPORTED"
    ),
    "PARTIALX": (
        "PARTIAL_SEQUENCE",
        "A partial sequence alignment that does not end at a contig boundary.",
        "POTENTIALLY_INCOMPLETE"
    ),
    "PARTIALP": (
        "PARTIAL_SEQUENCE",
        "A partial protein sequence alignment.",
        "POTENTIALLY_INCOMPLETE"
    ),
    "PARTIAL_CONTIG_ENDX": (
        "PARTIAL_AT_CONTIG_END",
        "A partial alignment extending to a contig boundary. Assembly fragmentation may explain the finding.",
        "POTENTIALLY_INCOMPLETE_DUE_TO_ASSEMBLY"
    ),
    "PARTIAL_CONTIG_ENDP": (
        "PARTIAL_AT_CONTIG_END",
        "A partial protein alignment associated with a contig boundary.",
        "POTENTIALLY_INCOMPLETE_DUE_TO_ASSEMBLY"
    ),
    "INTERNAL_STOP": (
        "POSSIBLE_INTERNAL_STOP",
        "A premature stop codon was detected within the translated alignment.",
        "POTENTIALLY_DISRUPTED"
    ),
    "FRAMESHIFT": (
        "POSSIBLE_FRAMESHIFT",
        "A frameshift was detected in the nucleotide sequence alignment.",
        "POTENTIALLY_DISRUPTED"
    ),
    "POINTX": (
        "POINT_MUTATION",
        "A point mutation was identified using translated nucleotide search.",
        "NOT_APPLICABLE_TO_GENE_INTEGRITY"
    ),
    "POINTN": (
        "POINT_MUTATION",
        "A point mutation was identified using nucleotide search.",
        "NOT_APPLICABLE_TO_GENE_INTEGRITY"
    ),
    "POINTP": (
        "POINT_MUTATION",
        "A point mutation was identified using protein sequence search.",
        "NOT_APPLICABLE_TO_GENE_INTEGRITY"
    ),
    "HMM": (
        "HMM_FAMILY_MATCH",
        "A protein matched a curated hidden Markov model above its threshold.",
        "FUNCTIONALITY_REQUIRES_FURTHER_ASSESSMENT"
    )
}


def load_knowledge_base():

    if not KNOWLEDGE_BASE_PATH.exists():
        raise FileNotFoundError(
            f"AMR knowledge base not found: {KNOWLEDGE_BASE_PATH}"
        )

    with open(KNOWLEDGE_BASE_PATH, "r", encoding="utf-8") as file:
        knowledge_base = json.load(file)

    if "annotations" not in knowledge_base:
        raise ValueError(
            "Invalid knowledge base: missing annotations section."
        )

    return knowledge_base


def check_organism_applicability(annotation, organism):

    organism_scope = annotation.get("organism_scope", [])

    if not organism_scope or not organism:
        return "UNSPECIFIED"

    normalized_organism = organism.strip().casefold()

    normalized_scope = [
        name.strip().casefold()
        for name in organism_scope
    ]

    if normalized_organism in normalized_scope:
        return "APPLICABLE"

    return "OUT_OF_SCOPE"


def classify_amrfinder_evidence(method):

    if not method:
        return {
            "evidence_classification": "UNKNOWN_METHOD",
            "evidence_description": "No AMRFinderPlus detection method was provided.",
            "functional_status_assessment": "NOT_ASSESSED"
        }

    evidence = EVIDENCE_CLASSIFICATIONS.get(method)

    if evidence is None:
        return {
            "evidence_classification": "UNRECOGNIZED_METHOD",
            "evidence_description": (
                "This AMRFinderPlus method has not yet been mapped "
                "by AMR Sentinel."
            ),
            "functional_status_assessment": "NOT_ASSESSED"
        }

    classification, description, functional_status = evidence

    return {
        "evidence_classification": classification,
        "evidence_description": description,
        "functional_status_assessment": functional_status
    }


def interpret_amr_hits(hits, organism=None):

    knowledge_base = load_knowledge_base()

    annotations = knowledge_base["annotations"]

    interpretations = []

    for hit in hits:

        element = hit.get("Element symbol", "")
        method = hit.get("Method")

        annotation = annotations.get(element)

        evidence_assessment = classify_amrfinder_evidence(method)

        if annotation:

            applicability = check_organism_applicability(
                annotation,
                organism
            )

            interpretation = {
                **annotation,
                "detected_element": element,
                "detection_method": method,
                "amrfinder_class": hit.get("Class"),
                "amrfinder_subclass": hit.get("Subclass"),
                "knowledge_base_version": knowledge_base["version"],
                "organism_analysed": organism,
                "organism_applicability": applicability,
                "interpretation_status": "ANNOTATED",
                **evidence_assessment,
                "amrfinder_evidence": dict(hit)
            }

        else:

            interpretation = {
                "detected_element": element,
                "mechanism": "Unknown or unannotated",
                "description": (
                    "This finding does not yet have a curated "
                    "biological interpretation in AMR Sentinel."
                ),
                "associated_class": [],
                "detection_method": method,
                "amrfinder_class": hit.get("Class"),
                "amrfinder_subclass": hit.get("Subclass"),
                "knowledge_base_version": knowledge_base["version"],
                "organism_analysed": organism,
                "organism_applicability": "UNSPECIFIED",
                "interpretation_limit": (
                    "Further scientific annotation is required."
                ),
                "interpretation_status": "UNANNOTATED",
                **evidence_assessment,
                "amrfinder_evidence": dict(hit)
            }

        interpretations.append(interpretation)

    return interpretations