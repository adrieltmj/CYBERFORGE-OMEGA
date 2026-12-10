"""Native integration tests are optional locally and required on GitHub CI."""
import os
from pathlib import Path


def require_rust_cli(test):
    suffix = '.exe' if os.name == 'nt' else ''
    path = Path(__file__).resolve().parents[1] / 'target' / 'release' / ('cyberforge-omega' + suffix)
    if path.is_file():
        return
    message = 'Rust CLI absent; compile with cargo build --release'
    if os.environ.get('GITHUB_ACTIONS') == 'true' or os.environ.get('OMEGA_REQUIRE_RUST') == '1':
        test.fail(message)
    test.skipTest(message)
