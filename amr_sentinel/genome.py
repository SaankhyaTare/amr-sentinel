
from Bio import SeqIO
from pathlib import Path

DNA_ALPHABET = set("ACGTRYSWKMBDHVN")


def analyse_genome(file_path):
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    records = list(SeqIO.parse(file_path, "fasta"))

    if not records:
        raise ValueError("No FASTA records found.")

    results = []

    for record in records:
        sequence = str(record.seq).upper()

        if not sequence:
            raise ValueError(f"Empty sequence: {record.id}")

        invalid = set(sequence) - DNA_ALPHABET

        if invalid:
            raise ValueError(
                f"Invalid characters in {record.id}: {sorted(invalid)}"
            )

        canonical = [base for base in sequence if base in "ATGC"]
        gc_count = sequence.count("G") + sequence.count("C")

        gc_content = (
            gc_count / len(canonical) * 100
            if canonical else None
        )

        results.append({
            "id": record.id,
            "length": len(sequence),
            "gc_content": gc_content,
            "ambiguous_bases": len(sequence) - len(canonical)
        })

    return results


if __name__ == "__main__":
    results = analyse_genome("data/ecoli_k12.fasta")

    for result in results:
        print(f"\nRecord: {result['id']}")
        print(f"Length: {result['length']} bp")
        print(f"GC content: {result['gc_content']:.2f}%")
        print(f"Ambiguous bases: {result['ambiguous_bases']}")
