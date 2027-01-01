# Assembly quality interpretation

The standalone `interpret_assembly_quality` function summarizes aggregate
QUAST metrics. It does not evaluate individual findings or assign an assembly
a clinical reliability score.

```python
from amr_sentinel.assembly_interpretation import interpret_assembly_quality

quast_result = {
    "status": "completed",
    "metrics": {
        "# contigs": "120",
        "# N's per 100 kbp": "4.5",
        "N50": "80000",
    },
}

# Example thresholds only. Choose and document values for each study.
summary = interpret_assembly_quality(
    quast_result,
    thresholds={"contig_count": 100, "ns_per_100kbp": 5},
)
```

No thresholds are applied by default. A review warning is emitted when an
observed value is strictly greater than its configured threshold. N50 is
reported as context without an automatic cutoff. The example thresholds are
illustrative and have no universal scientific validity.

The result contains `status`, `metrics`, `thresholds`, `warnings`,
`metric_issues` and `limitations`. Status is `completed` when all supported
metrics are available, `partial` when some are available, and `unavailable`
when none are available or QUAST did not complete. Invalid configuration
raises `ValueError`. Missing and malformed metrics are recorded as issues.

The CLI reports the interpretation status and writes the aggregate summary
to the `assembly_interpretation` field in report schema 1.3. No thresholds
are enabled by the CLI. API callers may pass `assembly_thresholds` to
`save_report` to enable documented study-specific review triggers.
