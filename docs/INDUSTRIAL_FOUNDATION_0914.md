# Industrial foundation 0.91.4 — local scientific configuration

Base: 253719c6feaa10532de326c6ac7adafd7bf64b8f.

Introduces immutable StudioConfig, explicit UTF-8 JSON file loading (8192 bytes maximum), rejection of duplicate/unknown fields and strict value validation before server creation. No automatic config discovery, environment-based overrides, network configuration or database migration. Existing loopback-only bind and admission ceiling remain unchanged.

Profiles are fixed admission-credit defaults, not measured hardware performance or physical memory limits:

| Profile | Default plan credits |
|---|---:|
| mobile | 32 |
| balanced | 64 |
| standard | 128 |

Precedence for each explicit field: CLI > configuration file > default. An explicit plan_budget overrides the chosen profile's default. Both supplied field sets must be valid, even if a CLI field replaces a file field. Default behavior without flags is unchanged (8765, no alternate port search, omega-studio.sqlite3, 128 credits). Relative paths remain relative to the current working directory. A supplied database path may create a new database during ordinary launch, as before; use the portable preflight when preserving existing data.

Example configuration: {"profile":"mobile","port":0,"next_port":false,"db":"omega-studio.sqlite3"}.

Preview: python python/omega_control.py --config config.json --check-config

Launch: python python/omega_control.py --profile mobile --port 0

The preview prints local effective configuration without opening the database or starting a server. Configuration applies to structured plan credit admission, not all legacy calculation endpoints, operating-system resources or automatic thread tuning. No new dependencies, no report format change. Eight tests authored covering defaults, profiles, precedence, invalid options, immutable settings, file parsing, preview and invalid CLI startup. No compilation or test execution or CI dispatch per user instruction. Static review and exact GitHub file readback only. Next: 0.91.5 scientific resource management.
