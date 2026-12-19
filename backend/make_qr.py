"""Make a QR code picture for a building.

Usage (from the project root):
    python -m backend.make_qr 1 http://localhost:5173
    python -m backend.make_qr <building id> <address where the site is hosted>

The QR opens  <address>/scan?b=<building id>.  Needs:  python -m pip install qrcode[pil]
Print it and stick it at the building entrance.
"""
import sys
from pathlib import Path

import qrcode

if len(sys.argv) != 3:
    sys.exit(__doc__)
building_id, base = sys.argv[1], sys.argv[2].rstrip("/")
if not building_id.isdigit():
    sys.exit("Building id must be a number")
url = f"{base}/scan?b={building_id}"
out = Path(__file__).resolve().parents[1] / "qr_codes"
out.mkdir(exist_ok=True)
path = out / f"building_{building_id}.png"
qrcode.make(url).save(path)
print("Saved", path)
print("It opens:", url)
