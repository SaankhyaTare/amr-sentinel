from amr_sentinel.genome import analyse_genome
from amr_sentinel.qc import analyse_qc
from amr_sentinel.organism import identify_organism
from amr_sentinel.amr import run_amrfinder
from amr_sentinel.report import save_report
from amr_sentinel.amr_interpretation import interpret_amr_hits


def main():

    print("===================================")
    print("          AMR SENTINEL")
    print("      Detect | Predict | Track")
    print("===================================")

    file_path = input("\nEnter the path to your FASTA file: ").strip()

    try:

        # Step 1: Organism identification
        print("\n[1/5] Identifying organism...")

        organism_result = identify_organism(file_path)

        if not organism_result["identified"]:
            print("Organism identification failed.")
            print(organism_result["message"])
            return

        print(f"Organism: {organism_result['organism']}")
        print(f"Strain: {organism_result['strain']}")

        # Step 2: Genome analysis
        print("\n[2/5] Analysing genome...")

        genome_result = analyse_genome(file_path)

        total_length = sum(
            record["length"] for record in genome_result
        )

        total_ambiguous = sum(
            record["ambiguous_bases"] for record in genome_result
        )

        if total_length == 0:
            print("Genome analysis failed: empty genome.")
            return

        total_gc = sum(
            record["gc_content"] * record["length"]
            for record in genome_result
        ) / total_length

        print(f"Genome length: {total_length} bp")
        print(f"GC content: {total_gc:.2f}%")
        print(f"Ambiguous bases: {total_ambiguous}")

        # Step 3: Quality control
        print("\n[3/5] Running quality control...")

        qc_result = analyse_qc(file_path)

        print(f"Total length: {qc_result['total_length']} bp")
        print(f"Contigs: {qc_result['contig_count']}")
        print(f"N50: {qc_result['n50']} bp")
        print(f"QC GC content: {qc_result['gc_content']:.2f}%")

        # Step 4: AMR detection and interpretation
        print("\n[4/5] Detecting antimicrobial resistance...")

        amrfinder_organism = organism_result["amrfinder_organism"]

        amr_result = run_amrfinder(
            file_path,
            amrfinder_organism
        )

        print("AMRFinderPlus completed.")
        print(f"Total AMR findings: {amr_result['total_hits']}")

        # Interpret AMR findings using the organism context
        interpretations = interpret_amr_hits(
            amr_result["hits"],
            organism_result["organism"]
        )

        # Store interpretations in the AMR result
        amr_result["interpretations"] = interpretations

        if amr_result["total_hits"] == 0:

            print("No reportable AMR findings detected.")

        else:

            for interpretation in interpretations:

                print("\n-----------------------------------")

                print(
                    f"Finding: "
                    f"{interpretation['detected_element']}"
                )

                print(
                    f"Mechanism: "
                    f"{interpretation['mechanism']}"
                )

                print(
                    f"Description: "
                    f"{interpretation['description']}"
                )

                print(
                    f"Detection method: "
                    f"{interpretation['detection_method']}"
                )

                print(
                    f"Interpretation status: "
                    f"{interpretation['interpretation_status']}"
                )

                print(
                    f"Limitations: "
                    f"{interpretation['interpretation_limit']}"
                )

        # Step 5: Generate analysis report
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

    except FileNotFoundError as error:

        print(f"\nFile error: {error}")

    except RuntimeError as error:

        print(f"\nExecution error: {error}")

    except ValueError as error:

        print(f"\nData error: {error}")


if __name__ == "__main__":
    main()