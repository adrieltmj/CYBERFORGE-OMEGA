# OMEGA ELASTIC COMPUTING / SELF-TUNING

No machine has unlimited compute. This increment separates total campaign length from per-operation safety limits. It is a local, resumable, disk-backed batch engine, not infinite memory, unrestricted execution or cloud provisioning.

## Elastic CPU policy

The adaptive workstation profile can request up to 16 processes (previously four), capped by effective CPU count minus a reserved core and conservative available RAM allowance. The existing manual scheduler still defaults to a four-worker cap. The automatic batch credit cap can rise to 128, while the existing plan budget and 16-operation maximum remain unchanged. Less powerful devices retain lower profiles. The CPU governor does not change clocks, precision or scientific input values.

For an eligible exact repeated plan in the same profile and worker configuration, the first two successful measured invocations are serial, the next two are parallel trials, and subsequent requests use parallel only when its median is below 85% of the serial median. Up to 64 keys and five timings per route remain in session memory. No automatic repetitions or startup stress benchmark. Learning is not persistent across restarts, not a trained model, and not proof of speedup. The last selected route and learning summary are available in the existing autotune API.

## Long campaigns

Use one JSON array of normal OMEGA plan blocks per line in a UTF-8 JSONL file. Workbench can export the current plan as one campaign record. Additional plans can be prepared separately. The CLI reads bounded records without holding the whole campaign in memory:

```sh
python python/omega_elastic.py run campaign.jsonl campaign.sqlite3 --plans 256 --seconds 300
python python/omega_elastic.py status campaign.sqlite3
python python/omega_elastic.py run campaign.jsonl campaign.sqlite3 --plans 256 --seconds 300
python python/omega_elastic.py export campaign.sqlite3 results.jsonl
```

The same source bytes and checkpoint must be used to resume. Each completed plan, input SHA-256, report hash and byte offset commit together. Failed scientific operations can be recorded in a valid report; infrastructure failure does not advance the checkpoint. Input is prevalidated by streaming and the committed prefix is rechecked at resume, so startup cost grows with campaign length. Input must remain unchanged and must be owned/trusted by the operator. The time budget is checked between plans; source validation and a running plan are not forcibly interrupted. There is no global application-level plan-count ceiling for a campaign, but disk, SQLite, available memory, time, OS restrictions and the existing bounded scientific operations constrain it.

The campaign pauses between plans on critical available memory, reported CPU/SoC temperature >=82 C, reported battery <=10%, or less than 64 MiB free disk. These are conservative checks, not hard system-wide quotas. No network listener or arbitrary file-access API was added. No auto-start or unattended service. GPU remains explicit.

## Validation

Tests are prepared for resume, source integrity, pressure, corruption, export, route learning and elastic admission. Tests and compilation are not yet executed. No unlimited hardware performance, measured speedup or real-device thermal protection is claimed. The last validated package precedes these changes.
