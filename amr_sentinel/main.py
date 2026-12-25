from pathlib import Path

from amr_sentinel.genome import analyse_genome
from amr_sentinel.qc import analyse_qc
from amr_sentinel.organism import identify_organism
from amr_sentinel.report import save_report


def main():

    print("===================================")
    print("          AMR SENTINEL")
    print("      Detect | Predict | Track")
    print("===================================")

    # Ask the user for a genome file
    file_path = input("\nEnter the path to your FASTA file: ").strip()

    file_path = Path(file_path)

    if not file_path.exists():
        print("\nERROR: File not found.")
        return

    try:

        # Step 1: Identify organism
        print("\n[1/4] Identifying organism...")

        organism_result = identify_organism(file_path)

        if not organism_result["identified"]:
            print("Organism identification failed.")
            print(organism_result["message"])
            return

        print(f"Organism: {organism_result['organism']}")
        print(f"Strain: {organism_result['strain']}")

        # Step 2: Analyse genome
        print("\n[2/4] Analysing genome...")

        genome_result = analyse_genome(file_path)

        for record in genome_result:
            print(f"Genome length: {record['length']} bp")
            print(f"GC content: {record['gc_content']:.2f}%")
            print(f"Ambiguous bases: {record['ambiguous_bases']}")

        # Step 3: Quality control
        print("\n[3/4] Running quality control...")

        qc_result = analyse_qc(file_path)

        print(f"Total length: {qc_result['total_length']} bp")
        print(f"Contigs: {qc_result['contig_count']}")
        print(f"N50: {qc_result['n50']} bp")
        print(f"QC GC content: {qc_result['gc_content']:.2f}%")

        # Step 4: Generate analysis report
        print("\n[4/4] Generating analysis report...")

        report_path = save_report(
            organism_result,
            genome_result,
            qc_result,
            file_path
        )

        print(f"Report saved to: {report_path}")

        print("\n===================================")
        print("       ANALYSIS COMPLETED")
        print("===================================")

    except (ValueError, OSError) as error:
        print(f"\nERROR: {error}")


if __name__ == "__main__":
    main()