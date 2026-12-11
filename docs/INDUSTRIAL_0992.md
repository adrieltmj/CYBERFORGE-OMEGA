# OMEGA 0.99.2 — targeted defect correction

Base dc2340344856a59a2fdcd038fa67947d613755e4. Serialize local process telemetry clock-pair sampling and
baseline updates across concurrent requests; ignore nonfinite clock
samples. Refuse report histories beyond configured retention instead
of silently omitting excess rows. Validate stored report payload byte
limits and strict JSON (duplicate keys, nonfinite values including
overflowed exponents) in history and backup verification. Maintain most
recent retained position for repeated report hashes in visualization.
Document nine previously omitted literal routes, including local
maintenance and read-only status routes; no new endpoint or authorization
change. Architecture audit now flags undocumented literal routes.
Six regression tests authored, not executed. Static changes only; this
is not a complete audit of the numerical engines or runtime. 104
operations retained. Candidate 0.99.2. Compilation deferred.
Next: robustness and security of local scientific services.
