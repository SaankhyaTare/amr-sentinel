"""Validate the structure and provenance of AMR Sentinel JSON reports."""

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path


SUPPORTED_VERSIONS = frozenset({"1.2", "1.3"})
_SHA256 = re.compile(r"[0-9a-fA-F]{64}")


def validate_report(report):
    """Return a list of issues with path, code and message fields.

    Validation covers the report envelope and metadata. Finding contents are
    outside the scope of this validator. An empty list means no issues found.
    """
    issues = []

    def issue(path, code, message):
        issues.append({"path": path, "code": code, "message": message})

    def field(obj, key, expected, path):
        location = f"{path}.{key}"
        if key not in obj:
            issue(location, "missing", "Required field is missing.")
            return None
        value = obj[key]
        if not isinstance(value, expected):
            issue(location, "type", f"Expected {expected.__name__}.")
            return None
        if expected is str and not value.strip():
            issue(location, "empty", "Expected a nonempty string.")
            return None
        return value

    def utc_timestamp(value, path):
        if value is None:
            return
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            valid = parsed.utcoffset() == timedelta(0)
        except ValueError:
            valid = False
        if not valid:
            issue(path, "timestamp", "Expected an ISO 8601 UTC timestamp.")

    def nullable_field(obj, key, expected, path):
        if key in obj and obj[key] is None:
            return None
        return field(obj, key, expected, path)

    if not isinstance(report, dict):
        issue("$", "type", "Expected a JSON object.")
        return issues

    program = field(report, "program", str, "$")
    if program is not None and program != "AMR Sentinel":
        issue("$.program", "value", "Unrecognized program.")
    version = field(report, "report_version", str, "$")
    if version is not None and version not in SUPPORTED_VERSIONS:
        issue("$.report_version", "version", "Unsupported report schema version.")
    timestamp = field(report, "generated_at", str, "$")
    utc_timestamp(timestamp, "$.generated_at")

    for key, expected in (
        ("organism", dict), ("genome_analysis", list),
        ("quality_control", dict), ("assembly_quality", dict),
        ("amr_detection", dict),
    ):
        field(report, key, expected, "$")

    provenance = field(report, "provenance", dict, "$")
    if provenance is not None:
        path = "$.provenance"
        field(provenance, "amr_sentinel_version", str, path)
        schema = field(provenance, "report_schema_version", str, path)
        if schema is not None and version is not None and schema != version:
            issue(f"{path}.report_schema_version", "mismatch",
                  "Must match report_version.")
        analyzed = field(provenance, "analysis_timestamp_utc", str, path)
        utc_timestamp(analyzed, f"{path}.analysis_timestamp_utc")

        source = field(provenance, "input_file", dict, path)
        if source is not None:
            field(source, "path", str, f"{path}.input_file")
            checksum = field(source, "sha256", str, f"{path}.input_file")
            if checksum is not None and not _SHA256.fullmatch(checksum):
                issue(f"{path}.input_file.sha256", "checksum",
                      "Expected a 64-character hexadecimal SHA-256 digest.")

        finder = field(provenance, "amrfinderplus", dict, path)
        if finder is not None:
            finder_path = f"{path}.amrfinderplus"
            for key in ("software_version", "database_version", "annotation_format"):
                nullable_field(finder, key, str, finder_path)
            field(finder, "input_files", dict, finder_path)
            field(finder, "plus_mode", bool, finder_path)
            threads = field(finder, "threads", int, finder_path)
            if threads is not None and (isinstance(threads, bool) or threads < 1):
                issue(f"{finder_path}.threads", "value", "Expected a positive integer.")
        quast = field(provenance, "quast", dict, path)
        if quast is not None:
            nullable_field(quast, "version", str, f"{path}.quast")
            field(quast, "status", str, f"{path}.quast")
        knowledge = field(provenance, "knowledge_base", dict, path)
        if knowledge is not None:
            field(knowledge, "name", str, f"{path}.knowledge_base")
            field(knowledge, "version", str, f"{path}.knowledge_base")

    if version == "1.3":
        interpretation = field(report, "assembly_interpretation", dict, "$")
        if interpretation is not None:
            path = "$.assembly_interpretation"
            status = field(interpretation, "status", str, path)
            if status is not None and status not in {"completed", "partial", "unavailable"}:
                issue(f"{path}.status", "value", "Unrecognized interpretation status.")
            for key, expected in (
                ("metrics", dict), ("thresholds", dict), ("warnings", list),
                ("metric_issues", dict), ("limitations", list),
            ):
                field(interpretation, key, expected, path)
    return issues


def validate_report_file(path):
    """Read a JSON file and return its validation issues.

    File access and JSON parsing errors are raised to the caller.
    """
    def reject_constant(value):
        raise ValueError(f"Invalid JSON number: {value}")

    with Path(path).open(encoding="utf-8") as handle:
        return validate_report(json.load(handle, parse_constant=reject_constant))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="JSON report to validate")
    args = parser.parse_args(argv)
    try:
        issues = validate_report_file(args.report)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"Could not read JSON report: {error}", file=sys.stderr)
        return 2
    if issues:
        for item in issues:
            print(f"{item['path']} [{item['code']}] {item['message']}", file=sys.stderr)
        return 1
    print("Report structure is valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
