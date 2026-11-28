#!/usr/bin/env python3
"""Compare les résultats MapReduce avec un calcul pandas indépendant."""
import sys

import numpy as np
import pandas as pd

CSV = "data/raw/open_meteo/open_meteo_hourly_grand_tunis_2016_2025.csv"
COLS = ["key", "count", "mean_mm", "max_mm", "total_mm", "rainy_hours"]

df = pd.read_csv(CSV)
df["year"] = df["time"].str[:4]
df["rainy"] = (df["precipitation"] > 0).astype(int)
keys = {
    "precip_by_city": df["location"],
    "precip_by_city_year": df["location"] + "," + df["year"],
}

ok = True
for name, key in keys.items():
    mr = pd.read_csv(f"data/analytics/mapreduce_{name}.tsv", sep="\t", header=None, names=COLS)
    mr = mr.set_index("key").sort_index()
    g = df.groupby(key)
    ref = pd.DataFrame({
        "count": g["precipitation"].count(),
        "mean_mm": g["precipitation"].mean(),
        "max_mm": g["precipitation"].max(),
        "total_mm": g["precipitation"].sum(),
        "rainy_hours": g["rainy"].sum(),
    }).sort_index()
    same_keys = list(mr.index) == list(ref.index)
    checks = {
        "clés": same_keys,
        "count": same_keys and bool((mr["count"].values == ref["count"].values).all()),
        "rainy_hours": same_keys and bool((mr["rainy_hours"].values == ref["rainy_hours"].values).all()),
        "mean_mm": same_keys and bool(np.allclose(mr["mean_mm"], ref["mean_mm"], atol=1e-3)),
        "max_mm": same_keys and bool(np.allclose(mr["max_mm"], ref["max_mm"], atol=0.05)),
        "total_mm": same_keys and bool(np.allclose(mr["total_mm"], ref["total_mm"], atol=0.05)),
    }
    print(f"\n{name} : {len(mr)} clés MapReduce / {len(ref)} clés pandas")
    for c, r in checks.items():
        print(f"  {c:12s} {'OK' if r else 'ÉCHEC'}")
        ok = ok and r

print("\nRÉSULTAT GLOBAL :", "VALIDÉ" if ok else "ÉCHEC")
sys.exit(0 if ok else 1)
