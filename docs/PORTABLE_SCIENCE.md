# Scientific Studio portable launch (0.89 candidate)

Use an intact local source checkout. Python 3.12 is the recommended baseline (the existing CI configuration); optional native Rust, NumPy and PyTorch are separate. This is a source launcher, not a built APK, installer or executable.

1. Stop the previous Studio normally. Keep a separate backup of the existing SQLite data before changing versions. Do not delete or overwrite the previous source tree or database. If SQLite uses WAL, use an appropriate SQLite backup procedure rather than copying only the main file while the application is running.
2. Identify the actual previous database path; a relative path depends on the previous working directory. Use its absolute path, including quotes if it contains spaces.
3. From the candidate source root run:

    python python/omega_platform_check.py --strict
    python python/omega_portable.py --db "/absolute/path/to/omega-studio.sqlite3" --check

4. When ready, remove --check to start the existing loopback-only Studio. The default port is 0 (OS selects a free port). Read the printed local URL.
5. For a deliberately new database only, add --create-db. Its parent directory must already exist.

The preflight verifies the presence of four required entrypoint/asset files and the existing omega_reports column names using a read-only SQLite connection. It does not audit all application files, database integrity, migrations, or concurrent file changes. The launch uses an argument list, not a shell. No automatic downloading, installation, update, migration, backup or rollback is implemented. Use the existing database audit separately. The source tree, not a native installer, is the distribution input. Android, Windows, macOS, full server execution and release CI remain unvalidated for this candidate.

Run the isolated preflight tests from the checkout:

    python -m unittest discover -s python -p test_omega_portable.py -v
