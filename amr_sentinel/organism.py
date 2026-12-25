from Bio import SeqIO
from pathlib import Path


# Initial reference genome database
ORGANISM_DATABASE = {
    "NC_000913.3": {
        "organism": "Escherichia coli",
        "strain": "K-12 MG1655",
        "taxid": 511145,
        "kingdom": "Bacteria"
    }
}


def identify_organism(file_path):

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    records = list(SeqIO.parse(file_path, "fasta"))

    if not records:
        raise ValueError("No FASTA records found.")

    identified_organisms = []

    for record in records:

        accession = record.id

        if accession in ORGANISM_DATABASE:

            identified_organisms.append(
                ORGANISM_DATABASE[accession]
            )

    if not identified_organisms:
        return {
            "identified": False,
            "message": "Organism not found in reference database."
        }

    unique_organisms = {
        item["taxid"]: item
        for item in identified_organisms
    }

    if len(unique_organisms) > 1:
        return {
            "identified": False,
            "message": "Multiple organisms detected in FASTA metadata."
        }

    organism = list(unique_organisms.values())[0]

    return {
        "identified": True,
        **organism
    }


if __name__ == "__main__":

    result = identify_organism("data/ecoli_k12.fasta")

    print("\n========== ORGANISM IDENTIFICATION ==========")

    if result["identified"]:

        print(f"Organism: {result['organism']}")
        print(f"Strain: {result['strain']}")
        print(f"Taxonomy ID: {result['taxid']}")
        print(f"Kingdom: {result['kingdom']}")

    else:
        print(result["message"])

    print("=============================================")