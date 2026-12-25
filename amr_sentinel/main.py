from pathlib import Path
import subprocess

from amr_sentinel.genome import analyse_genome
from amr_sentinel.qc import analyse_qc
from amr_sentinel.organism import identify_organism
from amr_sentinel.amr import run_amrfinder
from amr_sentinel.report import save_report


def main():

    print("===================================")
    print("          AMR SENTINEL")
    print("      Detect | Predict | Track")
    print("===================================")

    file_path = input("\nEnter the path to your FASTA file: ").strip()

    file_path = Path(file_path)

    if not file_path.exists():
        print("\nERROR: File not found.")
        return

    try:

        # Step 1: Identify organism
        print("\n[1/5] Identifying organism...")

        organism_result = identify_organism(file_path)

        if not organism_result["identified"]:
            print("Organism identification failed.")
            print(organism_result["message"])
            return

        print(f"Organism: {organism_result['organism']}")
        print(f"Strain: {organism_result['strain']}")

        # Step 2: Analyse genome
        print("\n[2/5] Analysing genome...")

        genome_result = analyse_genome(file_path)

        for record in genome_result:
            print(f"Genome length: {record['length']} bp")
            print(f"GC content: {record['gc_content']:.2f}%")
            print(f"Ambiguous bases: {record['ambiguous_bases']}")

        # Step 3: Quality control
        print("\n[3/5] Running quality control...")

        qc_result = analyse_qc(file_path)

        print(f"Total length: {qc_result['total_length']} bp")
        print(f"Contigs: {qc_result['contig_count']}")
        print(f"N50: {qc_result['n50']} bp")
        print(f"QC GC content: {qc_result['gc_content']:.2f}%")

        # Step 4: AMR detection
        print("\n[4/5] Detecting antimicrobial resistance...")

        amrfinder_organism = organism_result["amrfinder_organism"]

        amr_result = run_amrfinder(
            file_path,
            amrfinder_organism
        )

        print(f"AMRFinderPlus completed.")
        print(f"Total AMR findings: {amr_result['total_hits']}")

        if amr_result["total_hits"] == 0:
            print("No reportable AMR findings detected.")

        else:
            for hit in amr_result["hits"]:
                print(
                    f"{hit['Element symbol']} | "
                    f"{hit['Class']} | "
                    f"{hit['Method']}"
                )

        # Step 5: Generate report
        print("\n[5/5] Generating analysis report...")

        report_path = save_report(
            organism_result,
            genome_result,
            qc_result,
            file_path,
            amr_result
        )

        print(f"Report saved to: {report_path}")

        print("\n===================================")
        print("       ANALYSIS COMPLETED")
        print("===================================")

    except (ValueError, OSError, RuntimeError,
            subprocess.CalledProcessError) as error:

        print(f"\nERROR: {error}")


if __name__ == "__main__":
    main()