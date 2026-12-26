"""
AMR Sentinel - AMR Evidence Interpretation

Loads biological annotations from an external JSON knowledge base
and evaluates their organism applicability.

These annotations do not independently establish clinical susceptibility.
"""

import json
from pathlib import Path


KNOWLEDGE_BASE_PATH = (
    Path(__file__).resolve().parent.parent
    / "knowledge_base"
    / "amr_annotations.json"
)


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

    if not organism_scope:
        return "UNSPECIFIED"

    if not organism:
        return "UNSPECIFIED"

    normalized_organism = organism.strip().casefold()

    normalized_scope = [
        name.strip().casefold()
        for name in organism_scope
    ]

    if normalized_organism in normalized_scope:
        return "APPLICABLE"

    return "OUT_OF_SCOPE"


def interpret_amr_hits(hits, organism=None):

    knowledge_base = load_knowledge_base()

    annotations = knowledge_base["annotations"]

    interpretations = []

    for hit in hits:

        element = hit.get("Element symbol", "")

        annotation = annotations.get(element)

        if annotation:

            applicability = check_organism_applicability(
                annotation,
                organism
            )

            interpretation = {
                **annotation,
                "detected_element": element,
                "detection_method": hit.get("Method"),
                "amrfinder_class": hit.get("Class"),
                "amrfinder_subclass": hit.get("Subclass"),
                "knowledge_base_version": knowledge_base["version"],
                "organism_analysed": organism,
                "organism_applicability": applicability,
                "interpretation_status": "ANNOTATED"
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
                "detection_method": hit.get("Method"),
                "amrfinder_class": hit.get("Class"),
                "amrfinder_subclass": hit.get("Subclass"),
                "knowledge_base_version": knowledge_base["version"],
                "organism_analysed": organism,
                "organism_applicability": "UNSPECIFIED",
                "interpretation_limit": (
                    "Further scientific annotation is required."
                ),
                "interpretation_status": "UNANNOTATED"
            }

        interpretations.append(interpretation)

    return interpretations