# OMEGA 0.98.9 — portable scientific experiment bundles

Base: 5348f41510a35d306a568c914e7c9ddf16643050. /exports provides explicit selection of an experiment,
revision prefix and up to four retained report digests. Atomic read
transaction over project history and retained report rows. Only reports
whose canonical plans equal the selected revision are included. No
automatic inclusion of other reports. Canonical JSON envelope with
outer SHA-256, each revision digest and predecessor, each manifest
and report digest, export-time studio/Python version metadata.
Maximum 48000 UTF-8 bytes and existing 65536-byte wrapped request
limit; oversized bundles fail rather than silently truncate. No ZIP
or arbitrary file extraction. Browser keeps canonical JSON as text to
avoid numeric conversion in downloaded files. Verify via local API or
python python/omega_studio_exports.py path/to/bundle.json. Verification
uses the installed scientific registry/schema and does not run solvers,
import state or prove authenticity, completeness of omitted history,
numerical repeatability, original runtime identity or reproducibility.
Sensitive inputs may be included; export requires explicit selection
and confirmation. Five tests authored, not executed. 104 operations
retained. Candidate 0.98.9. Compilation deferred. Next: studio QA.
