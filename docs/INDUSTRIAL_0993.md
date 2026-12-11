# OMEGA 0.99.3 — defensive local HTTP admission

Base d800e34878850cdff569eb856c9b22f5d7a53aa7. Keep the existing sequential loopback HTTP server.
Require exactly one expected Host, at most one Origin and one
Sec-Fetch-Site header; POST requires exact same origin. Fetch
metadata, when present, must indicate same-origin or none. Require
one exact application/json content type and one bounded ASCII decimal
Content-Length; reject transfer/content encodings and expectations.
Decode UTF-8 only, reject duplicate keys, nonfinite constants and
overflowed floating values, integers over 1024 digits, unpaired
Unicode surrogates, JSON depth over 48 and node budget over 65536
(including keys). Preserve existing 65536-byte request cap. Read
timeouts return HTTP 408 when possible and close the connection.
No new routes, no arbitrary execution, no remote access, no change
to the scientific report wire schema. Six regression tests authored,
not executed. No claims of process isolation, authentication against
other local users, hard wall-clock deadlines, complete DoS resistance,
or security certification. The socket timeout is an idle read limit,
not an absolute request deadline. Compilation remains deferred.
Candidate 0.99.3. Next: mathematical validation.
