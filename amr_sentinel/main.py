from amr_sentinel.genome import analyse_genome
from amr_sentinel.qc import analyse_qc
from amr_sentinel.assembly_qc import run_quast
from amr_sentinel.assembly_interpretation import interpret_assembly_quality
from amr_sentinel.organism import identify_organism
from amr_sentinel.amr import run_amrfinder
from amr_sentinel.report import save_report
from amr_sentinel.amr_interpretation import interpret_amr_hits


def main():

    print("===================================")
    print("          AMR SENTINEL")
    print("      Detect | Predict | Track")
    print("===================================")

    file_path = input(
        "\nEnter the path to your nucleotide FASTA file: "
    ).strip()

    protein_file = input(
        "Enter protein FASTA path (press Enter to skip): "
    ).strip()

    gff_file = input(
        "Enter GFF annotation path (press Enter to skip): "
    ).strip()

    annotation_format = None

    if gff_file:
        annotation_format = input(
            "Enter GFF annotation format "
            "(genbank, prokka, bakta, etc.): "
        ).strip() or None

    plus_input = input(
        "Enable AMRFinderPlus --plus mode? (y/N): "
    ).strip().lower()

    plus_mode = plus_input in ("y", "yes")

    threads_input = input(
        "Number of AMRFinderPlus threads (default 4): "
    ).strip()

    try:
        threads = int(threads_input) if threads_input else 4

        if threads < 1:
            raise ValueError("Thread count must be at least 1.")

        # Step 1: Organism identification
        print("\n[1/6] Identifying organism...")

        organism_result = identify_organism(file_path)

        if not organism_result["identified"]:
            print("Organism identification failed.")
            print(organism_result["message"])
            return

        print(f"Organism: {organism_result['organism']}")
        print(f"Strain: {organism_result['strain']}")

        # Step 2: Genome analysis
        print("\n[2/6] Analysing genome...")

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

        # Step 3: Existing lightweight QC
        print("\n[3/6] Running basic quality control...")

        qc_result = analyse_qc(file_path)

        print(f"Total length: {qc_result['total_length']} bp")
        print(f"Contigs: {qc_result['contig_count']}")
        print(f"N50: {qc_result['n50']} bp")
        print(f"QC GC content: {qc_result['gc_content']:.2f}%")

        # Step 4: QUAST assembly assessment
        print("\n[4/6] Running QUAST assembly assessment...")

        try:
            assembly_quality_result = run_quast(
                file_path,
                threads=threads,
            )
        except (OSError, RuntimeError) as error:
            print(f"Assembly quality assessment failed: {error}")
            return

        if assembly_quality_result["status"] == "completed":
            print(
                "QUAST completed. "
                f"Version: {assembly_quality_result['version']}"
            )
            print(
                "QUAST report: "
                f"{assembly_quality_result['report_file']}"
            )
        else:
            print("QUAST skipped:", assembly_quality_result["message"])

        assembly_interpretation = interpret_assembly_quality(assembly_quality_result)
        print(f"Assembly interpretation: {assembly_interpretation['status']}")
        for warning in assembly_interpretation["warnings"]:
            print(f"Review {warning['metric']}: {warning['rationale']}")

        # Step 5: AMR detection and interpretation
        print("\n[5/6] Detecting antimicrobial resistance...")

        amrfinder_organism = organism_result["amrfinder_organism"]

        amr_result = run_amrfinder(
            nucleotide_file=file_path,
            protein_file=protein_file or None,
            gff_file=gff_file or None,
            organism=amrfinder_organism,
            annotation_format=annotation_format,
            plus=plus_mode,
            threads=threads
        )

        print("AMRFinderPlus completed.")
        print(f"Total AMR findings: {amr_result['total_hits']}")
        print(f"Plus mode: {amr_result['plus_mode']}")
        print(f"Threads: {amr_result['threads']}")

        interpretations = interpret_amr_hits(
            amr_result["hits"],
            organism_result["organism"]
        )

        amr_result["interpretations"] = interpretations

        if amr_result["total_hits"] == 0:
            print("No reportable AMR findings detected.")
        else:
            for interpretation in interpretations:
                print("\n-----------------------------------")
                print(f"Finding: {interpretation['detected_element']}")
                print(f"Mechanism: {interpretation['mechanism']}")
                print(f"Description: {interpretation['description']}")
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

        # Step 6: Generate report
        print("\n[6/6] Generating analysis report...")

        report_path = save_report(
            organism_result,
            genome_result,
            qc_result,
            file_path,
            amr_result,
            assembly_quality_result=assembly_quality_result,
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
