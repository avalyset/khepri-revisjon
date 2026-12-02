"""Reproduces Khepri v1.5's published 2025 carbon intensity from the archived June retrieval.

Usage: python anker_v15.py <khepri-v1.5 checkout> <khepri-data directory>
Reads only the June files. Compares at the published precision (two decimals).
"""
import hashlib
import os
import sys

import numpy
import pandas

ROOT, DATA = sys.argv[1], sys.argv[2]
CI = "47c8a514af291a9eea5634e19e0444b0e5ef3272229b07472d620ee928268bd5"
PUBLISHED = {"NO1": "23.31", "NO2": "23.85", "NO3": "21.46", "NO4": "39.65", "NO5": "24.46",
             "SE1": "20.63", "SE2": "20.11", "SE3": "14.53", "SE4": "17.42"}
with open(os.path.join(ROOT, "src/khepri/ci.py"), "rb") as fh:
    if hashlib.sha256(fh.read()).hexdigest() != CI:
        sys.exit("ci.py is not the pinned v1.5 file")
sys.path.insert(0, os.path.join(ROOT, "src"))
from khepri.ci import compute, load_zone  # noqa: E402

print(f"python {sys.version.split()[0]}, pandas {pandas.__version__}, numpy {numpy.__version__}")
ok = 0
for z, pub in PUBLISHED.items():
    sub = "raw/entsoe-rest" if z.startswith("NO") else "se/raw/entsoe-rest"
    r = compute(load_zone(os.path.join(DATA, sub, f"{z}_generation_2025.csv")))
    same = f"{r['ci']:.2f}" == pub
    ok += same
    print(f"{z} published {pub} reproduced {r['ci']:.2f} ({r['ci']:.4f}) coverage {r['coverage_pct']:.1f} % {'MATCH' if same else 'DIFFERENT'}")
print(f"{ok} of {len(PUBLISHED)} match")
