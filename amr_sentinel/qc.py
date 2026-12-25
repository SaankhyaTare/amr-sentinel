
from Bio import SeqIO
from pathlib import Path

DNA_ALPHABET = set("ACGTRYSWKMBDHVN")


def analyse_qc(file_path):
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    records = list(SeqIO.parse(file_path, "fasta"))

    if not records:
        raise ValueError("No FASTA records found.")

    sequences = []

    for record in records:
        sequence = str(record.seq).upper()

        if not sequence:
            raise ValueError(f"Empty sequence: {record.id}")

        invalid = set(sequence) - DNA_ALPHABET

        if invalid:
            raise ValueError(
                f"Invalid characters in {record.id}: {sorted(invalid)}"
            )

        sequences.append(sequence)

    # Combine sequence statistics
    total_length = sum(len(seq) for seq in sequences)

    counts = {
        base: sum(seq.count(base) for seq in sequences)
        for base in "ATGCN"
    }

    canonical_bases = sum(counts[base] for base in "ATGC")
    gc_count = counts["G"] + counts["C"]

    gc_content = (
        gc_count / canonical_bases * 100
        if canonical_bases else None
    )

    ambiguous_bases = total_length - canonical_bases

    # Calculate N50
    contig_lengths = sorted(
        [len(seq) for seq in sequences],
        reverse=True
    )

    half_length = total_length / 2
    cumulative_length = 0
    n50 = 0

    for length in contig_lengths:
        cumulative_length += length

        if cumulative_length >= half_length:
            n50 = length
            break

    return {
        "total_length": total_length,
        "contig_count": len(records),
        "A": counts["A"],
        "T": counts["T"],
        "G": counts["G"],
        "C": counts["C"],
        "N": counts["N"],
        "gc_content": gc_content,
        "ambiguous_bases": ambiguous_bases,
        "n50": n50
    }


if __name__ == "__main__":
    report = analyse_qc("data/ecoli_k12.fasta")

    print("\n========== AMR SENTINEL QC ==========")
    print(f"Total length: {report['total_length']:,} bp")
    print(f"Contig count: {report['contig_count']}")
    print(f"A: {report['A']:,}")
    print(f"T: {report['T']:,}")
    print(f"G: {report['G']:,}")
    print(f"C: {report['C']:,}")
    print(f"N: {report['N']:,}")

    if report["gc_content"] is not None:
        print(f"GC content: {report['gc_content']:.2f}%")
    else:
        print("GC content: unavailable")

    print(f"Ambiguous bases: {report['ambiguous_bases']:,}")
    print(f"N50: {report['n50']:,} bp")
    print("====================================")
