#!/usr/bin/env python3
"""Copernicus DEM : fusion des dalles, découpe sur le Grand Tunis, altitude, pente,
statistiques par gouvernorat et par délégation.

Sorties :
  data/processed/geo/dem_grand_tunis.tif, slope_grand_tunis.tif
  data/processed/geo/dem_stats_adm1.parquet, dem_stats_adm2.parquet
  docs/datasets/dem_processing_metadata.json
Seuils de "zone basse" (5 m et 10 m) : EXPLORATOIRES, choisis pour décrire la zone, pas des seuils officiels.
"""
import json
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from rasterio.merge import merge

RAW = Path("data/raw/dem")
PROC = Path("data/processed/geo")
META_IN = Path("docs/datasets/copernicus_dem_metadata.json")
META_OUT = Path("docs/datasets/dem_processing_metadata.json")
LOW = (5, 10)  # mètres, exploratoire
NODATA = -9999.0


def zonal(gdf, label_cols, z, slope, transform):
    rows = []
    for _, r in gdf.iterrows():
        m = geometry_mask([r.geometry], out_shape=z.shape, transform=transform, invert=True)
        e = z[m]
        e = e[~np.isnan(e)]
        s = slope[m]
        s = s[~np.isnan(s)]
        row = {c: r[c] for c in label_cols}
        row["cells"] = int(m.sum())
        row["cells_valid"] = int(len(e))
        if len(e):
            row.update({
                "elev_mean_m": round(float(e.mean()), 1), "elev_min_m": round(float(e.min()), 1),
                "elev_max_m": round(float(e.max()), 1), "elev_std_m": round(float(e.std()), 1),
                "slope_mean_deg": round(float(s.mean()), 2), "slope_p90_deg": round(float(np.percentile(s, 90)), 2),
                **{f"share_le{t}m_pct": round(100 * float((e <= t).mean()), 1) for t in LOW},
            })
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    meta = json.loads(META_IN.read_text(encoding="utf-8"))
    bounds = tuple(meta["zone_bounds_lonlat"])
    tiles = sorted(RAW.glob("*.tif"))
    if not tiles:
        raise SystemExit("Aucune dalle dans data/raw/dem : lancez d'abord dem_download.py")
    print(f"{len(tiles)} dalles : {[t.name for t in tiles]}")

    with ExitStack() as stack:
        srcs = [stack.enter_context(rasterio.open(p)) for p in tiles]
        crs = srcs[0].crs
        arr, transform = merge(srcs, bounds=bounds, nodata=NODATA, dtype="float32")
    z = np.where(arr[0] != NODATA, arr[0], np.nan).astype("float32")
    print(f"Grille : {z.shape[1]} x {z.shape[0]} cellules, CRS {crs}, cellules sans donnée : {100 * np.isnan(z).mean():.2f} %")

    phi = np.radians((bounds[1] + bounds[3]) / 2)
    m_lat = 111132.92 - 559.82 * np.cos(2 * phi) + 1.175 * np.cos(4 * phi)
    m_lon = 111412.84 * np.cos(phi) - 93.5 * np.cos(3 * phi)
    dx, dy = abs(transform.a) * m_lon, abs(transform.e) * m_lat
    print(f"Taille d'une cellule : {dx:.1f} m (est-ouest) x {dy:.1f} m (nord-sud)")
    dzdy, dzdx = np.gradient(z, dy, dx)
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy))).astype("float32")

    profile = dict(driver="GTiff", height=z.shape[0], width=z.shape[1], count=1, dtype="float32",
                   crs=crs, transform=transform, nodata=np.nan, compress="deflate", tiled=True)
    PROC.mkdir(parents=True, exist_ok=True)
    for name, a in (("dem_grand_tunis.tif", z), ("slope_grand_tunis.tif", slope)):
        with rasterio.open(PROC / name, "w", **profile) as dst:
            dst.write(a, 1)
        print(f"Écrit : {PROC / name} ({(PROC / name).stat().st_size / 1e6:.1f} Mo)")

    out = {}
    for lvl, cols in (("adm1", ["gouvernorat"]), ("adm2", ["gouvernorat", "shapeName"])):
        g = gpd.read_parquet(PROC / f"{lvl}_grand_tunis.parquet")
        if g.crs != crs:
            g = g.to_crs(crs)
        df = zonal(g, cols, z, slope, transform)
        df.to_parquet(PROC / f"dem_stats_{lvl}.parquet")
        out[lvl] = df
        print(f"Écrit : dem_stats_{lvl}.parquet ({len(df)} lignes)")

    cols = ["gouvernorat", "elev_mean_m", "elev_min_m", "elev_max_m", "slope_mean_deg", "share_le5m_pct", "share_le10m_pct"]
    print("\n===== PAR GOUVERNORAT =====")
    print(out["adm1"][cols].to_string(index=False))
    print("\n===== 8 DELEGATIONS LES PLUS BASSES (altitude moyenne) =====")
    print(out["adm2"].sort_values("elev_mean_m").head(8)[["gouvernorat", "shapeName", "elev_mean_m", "slope_mean_deg", "share_le5m_pct", "share_le10m_pct"]].to_string(index=False))

    glob = {"elev_min_m": float(np.nanmin(z)), "elev_max_m": float(np.nanmax(z)), "elev_mean_m": float(np.nanmean(z)),
            "slope_max_deg": float(np.nanmax(slope)), "nodata_pct": float(100 * np.isnan(z).mean())}
    print("\nGlobal :", {k: round(v, 2) for k, v in glob.items()})
    META_OUT.write_text(json.dumps({
        "dataset": "dem_processing_grand_tunis",
        "processed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input": "Copernicus DEM GLO-30 (voir copernicus_dem_metadata.json)",
        "grid": {"width": int(z.shape[1]), "height": int(z.shape[0]), "cell_m": [round(dx, 1), round(dy, 1)]},
        "global_stats": glob,
        "method": "pente = arctan de la norme du gradient (numpy.gradient), cellules métriques calculées avec les formules WGS84 à la latitude centrale",
        "low_area_thresholds_m": list(LOW),
        "notes": ["Seuils de zone basse exploratoires, pas officiels", "Modèle de SURFACE : bâtiments et végétation inclus, pente urbaine approximative",
                  "Altitudes relatives à EGM2008"],
    }, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
