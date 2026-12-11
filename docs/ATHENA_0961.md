# ATHENA 0.96.1 — typed data architecture

Base: 89975fbec60e0db6c978f92389e1f3a216c5a0a6.

Adds table_create and table_profile, with restore_table as an internal
validation boundary. Typed table schema 1: explicit column names, integer
(safe JSON/JavaScript range), bounded float, boolean, text, nullable flag.
0–128 rows, 1–16 columns, 256 UTF-8 bytes per text cell, 24576 canonical
table bytes. No implicit text-to-number conversion; integer inputs are
normalized to Float64 only in declared float columns. Case-insensitive
unique NFC column names, finite values, strict row widths, signed float
zero normalization. Ordered columns and rows included in SHA-256 digest.
Verified profile returns missing, distinct and duplicate counts and
numeric/boolean summaries; empty and all-null numeric summaries are null.
Hash is integrity, not authenticity or provenance. No persistence, file
access, external fetch, arbitrary code or automatic schema inference.
Legacy numeric CSV operation unchanged. Six authored tests, not executed.
89 total registered operations, 5 ATHENA; 4 and 4 admission credits.
Studio candidate 0.96.1; compilation deferred. Next: typed import/export.
