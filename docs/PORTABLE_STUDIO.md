# OMEGA Studio — portable distribution

Extract the ZIP into a private writable folder. Keep every file together. Python 3.10+ is required; the core runs without pip packages or Rust compilation. Optional PyTorch/CUDA are separate. Verify the ZIP SHA-256 against the expected digest published with the build; the included per-file manifest detects accidental changes, not malicious replacement of the archive and manifest. Packages are not signed.

Windows: double-click start-omega.cmd or run python launch.py.
Linux/macOS: run sh start-omega.sh.
Android ARM64 (API 26+ target): use an up-to-date Termux, pkg install python, extract the distribution under the private Termux home and run sh start-omega.sh --no-browser. Open the printed loopback URL in Chrome. Do not run from shared storage. This is not an APK. For real-device qualification steps, see the repository's docs/OMEGA_FINAL_CORRECTIONS.md.

The launcher verifies the manifest, checks the platform, selects a free local port (8765–8774 by default), and opens the browser when supported. Use --no-browser to open the printed URL manually and --verify-only for a standalone integrity check. The database is in the user's data directory, outside the extracted package. Stop the server before backing it up or replacing the distribution; copy the database to a safe location. New releases can be extracted beside the old one, preserving the database. There is no automatic download, self-update, migration guarantee or signed installer. Never expose the local server to the network.

The desktop archive is validated by extracting it to an independent temporary directory, executing the bundled Rust kernel and exercising the actual Python API. Android is cross-compiled and its archive integrity checked, but runtime requires a real Android device. The studio includes a focused scientific atelier at /atelier. Launch with --atelier to open it directly. The Exchanges view offers explicit recipe previews, project bundle export/import, and CSV previews; JSON is copied manually. The package and smoke tooling now check archive membership, paths, expanded size and per-file hashes before extraction. This is content integrity, not a signature.

## Release identity
This distribution is OMEGA 1.0.0-rc.1 (Industrial Edition candidate). `python launch.py --version` prints the verified package version. The Rust CLI supports `--version`; the UI reads `/api/status`. The report format remains 0.47.0 intentionally so historical checksums and report references stay intact. Install into a separate directory, stop the previous server first, and back up the shared data directory before switching. Do not edit the verified package files in place.
