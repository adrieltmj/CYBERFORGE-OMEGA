# ATLAS 0.97.1 — scientific dispatch architecture

Base: 3ca1927eb60890995c8165f4308bd171c9d17710.

Adds atlas_job_manifest, pure admission planning for a bounded scientific
job. Reuses the fixed operation registry, plan validation, signature
binding, report reservation and credits. Scope CORE, TITAN, NEWTON,
PROMETHEUS, COSMOS, ATHENA, ORACLE only; no recursive ATLAS dispatch.
Maximum 16 stages, 128 admission credits, 16 KiB canonical plan bytes,
8 declared workers. Manifest includes protocol v1, canonical plan digest,
operation requirements and intra-job dependencies. Worker declarations
carry explicit operation sets, credit and byte limits and protocol version;
each receives deterministic eligibility and rejection reasons. Manifest
identity independent of worker list. Whole job remains on one eligible
worker in this contract; no stage assignment or external dependency
transfer. No remote connections, actual worker registration, execution,
authentication, measured hardware capabilities or scheduling. Existing
persistent local queue unchanged. Six tests authored, not executed.
99 registered operations, one ATLAS plan operation. 8 admission credits
for the manifest itself. Studio candidate 0.97.1; compilation deferred.
Next: deterministic scientific job scheduling.
