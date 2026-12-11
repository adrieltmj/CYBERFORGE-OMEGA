# ATHENA 0.96.2 — typed interchange

Adds typed_table_import and typed_table_export, supplied text only.
CSV requires explicit schema, exact header, comma or semicolon, strict
numeric and boolean parsing, null marker backslash-N, reversible text
escaping. Formula-like headers rejected on export; formula-like text
prefixed with a backslash, not a universal spreadsheet safety guarantee.
JSON embeds the canonical version-1 table digest and rejects duplicate keys,
nonfinite constants and tampered content. Source/export SHA-256 and byte
counts, maximum 32768 UTF-8 source bytes plus existing table budgets.
Legacy numeric CSV unchanged. No external reads/writes, XLSX, Parquet or
database persistence. Six tests authored; not executed. 91 registered
operations, 7 ATHENA. Studio candidate 0.96.2; compilation deferred.
