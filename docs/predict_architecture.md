# PREDICT architecture audit

## Current state

AMR Sentinel 0.1.0 provides a Python research prototype with input handling,
quality summaries, external-tool result handling and structured reporting.
The local viewer reads existing reports and displays aggregate metadata.
Report schemas 1.2 and 1.3 are supported by the structural validator.

PREDICT has no implemented model, training pipeline, inference API or
validated performance results. TRACK is also planned. Existing report
comparisons do not establish transmission or clinical susceptibility.

## Compatibility boundaries

The reporting code preserves existing DETECT fields. The viewer validates
reports locally and retains only selected summaries in its workspace. Existing
schemas remain readable. The current structural checks do not establish
scientific validity or verify a checksum against the source file.

Any future scientific capability requires independent review of its intended
use, evidence, risks and validation before it can be described as available.
No prediction integration or model artifacts are included in this audit.
