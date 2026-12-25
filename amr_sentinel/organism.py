from pathlib import Path
from Bio import SeqIO

from amr_sentinel.organism_database import ORGANISM_DATABASE


def extract_accession(record_id):

    # Handle standard RefSeq headers such as ref|NC_000913.3|
    if "|" in record_id:

        parts = record_id.split("|")

        for part in parts:
            if part in ORGANISM_DATABASE:
                return part

    # Handle simple headers such as NC_000913.3
    if record_id in ORGANISM_DATABASE:
        return record_id

    return None


def identify_organism(file_path):

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    records = list(SeqIO.parse(file_path, "fasta"))

    if not records:
        raise ValueError("FASTA file is empty or invalid.")

    identified_organisms = []

    for record in records:

        accession = extract_accession(record.id)

        if accession is None:
            return {
                "identified": False,
                "message": f"Unknown accession: {record.id}"
            }

        organism = ORGANISM_DATABASE[accession]

        identified_organisms.append(organism)

    unique_taxids = {
        organism["taxid"] for organism in identified_organisms
    }

    if len(unique_taxids) > 1:
        return {
            "identified": False,
            "message": "Multiple organisms detected in FASTA file."
        }

    return {
        "identified": True,
        **identified_organisms[0]
    }


if __name__ == "__main__":

    result = identify_organism("data/ecoli_k12.fasta")

    print("\nOrganism Identification")
    print("-----------------------")

    for key, value in result.items():
        print(f"{key}: {value}")