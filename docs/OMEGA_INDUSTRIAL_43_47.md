# Industrial milestones 43–47 / 60 — portable scientific interoperability

Cumulative from 38–42; provisional industrial register.

| Milestone | Implemented increment |
|---|---|
| 43 OMEGA EXTENSION ECOSYSTEM | Versioned declarative recipe creation and preview, registered operations only, fingerprint and budget validation |
| 44 PROFESSIONAL SCIENTIFIC PROJECTS | Export standalone project trees and preview/import transactionally with new IDs, explicit confirmation, no overwrite |
| 45 ADVANCED DATA EXCHANGE | CSV preview with explicit delimiter, header and text/numeric mode; bounded rectangular datasets and fingerprints |
| 46 UNIVERSAL PLATFORM ADAPTATION | Portable launcher requires packaged atelier and supports --atelier direct entry; read-only runtime platform diagnostics |
| 47 INTELLIGENT SYSTEM INTEGRATION | Seven new local JSON API routes, catalogue advertisement and shared integration contract for schemas, limits and current capabilities |

Recipe previews do not execute solvers, install extensions or load external code. Bundles contain project/folder/experiment/dataset/note nodes only; report/model references must be excluded by the user before export. Limit 32 nodes and 48,000 canonical body bytes; imports reset revisions and generate new IDs. CSV preview preserves strings by default, and numerical mode converts to FP64, not exact arithmetic. No automatic project insertion or CSV formula execution. SHA-256 checks content consistency, not authorship. Existing HTTP body limit 64 KiB applies and can further restrict large requests. New functionality is exposed via API, not yet integrated into the graphical atelier. Platform checks are descriptive, not proof of native runtime operation. New launcher expects the updated portable package. Five regression cases prepared; no compilation, tests or benchmarks executed. Final validation remains milestone 60.
