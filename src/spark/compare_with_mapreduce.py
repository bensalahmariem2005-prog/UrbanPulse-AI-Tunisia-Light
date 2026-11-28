#!/usr/bin/env python3
"""Compare les sorties Spark et MapReduce (mêmes colonnes)."""
import sys

import numpy as np
import pandas as pd

COLS = ["key", "count", "mean_mm", "max_mm", "total_mm", "rainy_hours"]
ok = True
for name in ["precip_by_city", "precip_by_city_year"]:
    mr = pd.read_csv(f"data/analytics/mapreduce_{name}.tsv", sep="\t", header=None, names=COLS).set_index("key").sort_index()
    sp = pd.read_csv(f"data/analytics/spark_{name}.tsv", sep="\t", header=None, names=COLS).set_index("key").sort_index()
    same = list(mr.index) == list(sp.index)
    checks = {
        "clés": same,
        "count": same and bool((mr["count"].values == sp["count"].values).all()),
        "rainy_hours": same and bool((mr["rainy_hours"].values == sp["rainy_hours"].values).all()),
        "mean_mm": same and bool(np.allclose(mr["mean_mm"], sp["mean_mm"], atol=1e-3)),
        "max_mm": same and bool(np.allclose(mr["max_mm"], sp["max_mm"], atol=0.05)),
        "total_mm": same and bool(np.allclose(mr["total_mm"], sp["total_mm"], atol=0.05)),
    }
    print(f"\n{name} : {len(mr)} clés MapReduce / {len(sp)} clés Spark")
    for c, r in checks.items():
        print(f"  {c:12s} {'OK' if r else 'ÉCHEC'}")
        ok = ok and r
print("\nRÉSULTAT GLOBAL :", "SPARK = MAPREDUCE" if ok else "ÉCHEC")
sys.exit(0 if ok else 1)
