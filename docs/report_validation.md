# Report validation

The validator checks the JSON report envelope, selected metadata and provenance.
It supports report schemas 1.2 and 1.3. Schema 1.3 requires the aggregate
assembly interpretation section. Schema 1.2 does not.

Run it from the repository root.

~~~bash
python -m amr_sentinel.report_validation path/to/report.json
~~~

Exit code 0 indicates a valid structure, 1 indicates validation issues, and
2 indicates an unreadable or malformed JSON file. Issues include a field path,
code and explanation.

The Python API exposes `validate_report` for parsed objects and
`validate_report_file` for files. Both return a list of issues. File access
and JSON parsing errors from the file API are raised to the caller.

Validation does not establish scientific accuracy, verify the input file
checksum against disk, or assess individual findings. Unknown fields are
permitted for forward-compatible metadata. Unsupported schema versions are
reported explicitly.

The file validator and viewer reject duplicate JSON keys, non-finite numbers and excessive nesting. These checks protect parsing and do not validate scientific content.
