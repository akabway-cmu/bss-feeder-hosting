"""Run every step in order: demand check, station check, hosting capacity, figures."""

import runpy
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))

for step in ["demand", "station", "hosting", "figures"]:
    print(f"\n=== {step}.py ===", flush=True)
    runpy.run_path(str(SRC / f"{step}.py"), run_name="__main__")
