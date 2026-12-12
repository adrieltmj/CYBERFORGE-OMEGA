"""Stage the matching runtime, Studio and generated OMEGA branding."""
import base64
import shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1]
main=root/'android/app/src/main'
for p in (root/'python').glob('*.py'):
    if not p.name.startswith('test_'):shutil.copy2(p,main/'python'/p.name)
assets=main/'assets/studio';assets.mkdir(parents=True,exist_ok=True)
for name in ('index.html','workbench.html','atelier.html','earth.b64'):
    shutil.copy2(root/'studio'/name,assets/name)
drawable=main/'res/drawable-nodpi';drawable.mkdir(parents=True,exist_ok=True)
logo=base64.b64decode((main/'branding/omega_logo.jpg.b64').read_text().strip(),validate=True)
if not logo.startswith(b'\xff\xd8') or not logo.endswith(b'\xff\xd9'):raise ValueError('Invalid logo')
(drawable/'omega_logo.jpg').write_bytes(logo)
native=main/'jniLibs/arm64-v8a';native.mkdir(parents=True,exist_ok=True)
shutil.copy2(root/'target/aarch64-linux-android/release/cyberforge-omega',native/'libomega_cli.so')
