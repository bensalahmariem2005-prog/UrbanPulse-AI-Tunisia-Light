#!/usr/bin/env python3
"""Limites administratives de la Tunisie (geoBoundaries, version gbOpen) -> Grand Tunis.

Produit :
  data/raw/geo/boundaries/geoBoundaries_TUN_ADM1.geojson, ..._ADM2.geojson (bruts)
  data/processed/geo/adm1_grand_tunis.parquet, adm2_grand_tunis.parquet (GeoParquet)
  data/analytics/geo/adm1_grand_tunis.geojson, adm2_grand_tunis.geojson (léger, pour la carte)
  docs/datasets/geoboundaries_tun_metadata.json

Usage : ./scripts/setup/py.sh python src/ingestion/geo_boundaries.py
"""
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import Point

from open_meteo_collect import LOCATIONS  # points météo de la Phase 3

API = "https://www.geoboundaries.org/api/current/gbOpen/TUN/{level}/"
RAW_DIR = Path("data/raw/geo/boundaries")
PROC_DIR = Path("data/processed/geo")
ANA_DIR = Path("data/analytics/geo")
META_PATH = Path("docs/datasets/geoboundaries_tun_metadata.json")
UTM = "EPSG:32632"  # UTM 32N : projection métrique adaptée au Grand Tunis (surfaces, distances)
TUNISIA_BBOX = (7.5, 30.0, 11.7, 37.7)  # lon min, lat min, lon max, lat max (contrôle de cohérence)

STUDY = {
    "Tunis": ["tunis"],
    "Ariana": ["ariana", "lariana", "aryanah"],
    "Ben Arous": ["ben arous", "bin arus", "benarous"],
    "Manouba": ["manouba", "la manouba", "manubah", "mannouba"],
}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def fetch_level(level):
    resp = requests.get(API.format(level=level), timeout=60)
    resp.raise_for_status()
    meta = resp.json()
    if isinstance(meta, list):
        meta = meta[0]
    url = meta.get("gjDownloadURL")
    if not url:
        raise SystemExit(f"Pas de gjDownloadURL dans la réponse API pour {level} : {list(meta)}")
    geo = requests.get(url, timeout=180)
    geo.raise_for_status()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"geoBoundaries_TUN_{level}.geojson"
    path.write_bytes(geo.content)
    print(f"{level} : {len(geo.content) / 1e6:.1f} Mo téléchargés")
    return meta, path


def repair(gdf):
    bad = ~gdf.geometry.is_valid
    n = int(bad.sum())
    if n:
        gdf.loc[bad, "geometry"] = gdf.loc[bad, "geometry"].make_valid()
    return gdf, n


def select_study(adm1):
    adm1 = adm1.copy()
    adm1["_n"] = adm1["shapeName"].map(norm)
    parts = []
    for canon, aliases in STUDY.items():
        hit = adm1[adm1["_n"].isin([norm(a) for a in aliases])]
        if len(hit) != 1:
            raise SystemExit(
                f"Gouvernorat '{canon}' : {len(hit)} correspondance(s).\n"
                f"Noms disponibles dans ADM1 : {sorted(adm1['shapeName'])}"
            )
        parts.append(hit.assign(gouvernorat=canon))
    out = gpd.GeoDataFrame(pd.concat(parts), crs=adm1.crs).drop(columns="_n")
    keep = [c for c in ["gouvernorat", "shapeName", "shapeID", "geometry"] if c in out.columns]
    return out[keep]


def qc(gdf, label):
    gdf, n_fixed = repair(gdf)
    minx, miny, maxx, maxy = gdf.total_bounds
    inside = (TUNISIA_BBOX[0] <= minx) and (maxx <= TUNISIA_BBOX[2]) and (TUNISIA_BBOX[1] <= miny) and (maxy <= TUNISIA_BBOX[3])
    res = {
        "crs": str(gdf.crs),
        "features": int(len(gdf)),
        "invalid_repaired": n_fixed,
        "empty": int(gdf.geometry.is_empty.sum()),
        "bounds_ok": bool(inside),
    }
    print(f"{label} : {res}")
    return gdf, res


def main():
    for d in (PROC_DIR, ANA_DIR, META_PATH.parent):
        d.mkdir(parents=True, exist_ok=True)

    # ---- ADM1 : gouvernorats ----
    meta1, p1 = fetch_level("ADM1")
    adm1_all = gpd.read_file(p1)
    print(f"ADM1 Tunisie : {len(adm1_all)} entités. Noms : {sorted(adm1_all['shapeName'])}")
    adm1 = select_study(adm1_all)
    adm1, qc1 = qc(adm1, "ADM1 Grand Tunis")
    m = adm1.to_crs(UTM)
    adm1["area_km2"] = (m.area / 1e6).round(2)
    c = m.centroid.to_crs(4326)
    adm1["centroid_lon"] = c.x.round(5)
    adm1["centroid_lat"] = c.y.round(5)
    print(adm1[["gouvernorat", "shapeName", "area_km2"]].to_string(index=False))

    # ---- Points météo (Phase 3) dans leur gouvernorat ? ----
    print("\n===== POINTS MÉTÉO DE LA PHASE 3 vs LIMITES RÉELLES =====")
    checks = []
    for loc in LOCATIONS:
        poly = adm1[adm1["gouvernorat"] == loc["name"]].geometry.iloc[0]
        pt = Point(loc["longitude"], loc["latitude"])
        inside = bool(poly.within(poly) and pt.within(poly))
        pt_m = gpd.GeoSeries([pt], crs=4326).to_crs(UTM)
        cen_m = gpd.GeoSeries([poly], crs=4326).to_crs(UTM).centroid
        dist = float(pt_m.distance(cen_m.iloc[0]).iloc[0] / 1000)
        checks.append({"ville": loc["name"], "dans_son_gouvernorat": inside, "distance_au_centroide_km": round(dist, 1)})
        print(f"{loc['name']:10s} dans son gouvernorat : {inside} ; distance au centroïde : {dist:.1f} km")

    # ---- ADM2 : niveau inférieur (délégations) ----
    qc2 = None
    meta2 = None
    adm2 = None
    try:
        meta2, p2 = fetch_level("ADM2")
        adm2_all = gpd.read_file(p2)
        zone = adm1.geometry.union_all()
        rp = gpd.GeoDataFrame(adm2_all[["shapeName"]].copy(), geometry=adm2_all.geometry.representative_point(), crs=adm2_all.crs)
        sel = adm2_all[rp.geometry.within(zone)].copy()
        rp_sel = gpd.GeoDataFrame(geometry=sel.geometry.representative_point(), crs=sel.crs)
        parent = gpd.sjoin(rp_sel, adm1[["gouvernorat", "geometry"]], predicate="within", how="left")
        sel["gouvernorat"] = parent["gouvernorat"].values
        keep = [c for c in ["gouvernorat", "shapeName", "shapeID", "geometry"] if c in sel.columns]
        adm2 = sel[keep]
        adm2, qc2 = qc(adm2, "ADM2 Grand Tunis")
        ratio = adm2.to_crs(UTM).area.sum() / adm1.to_crs(UTM).area.sum()
        qc2["area_ratio_adm2_over_adm1"] = round(float(ratio), 3)
        qc2["per_governorate"] = adm2["gouvernorat"].value_counts().to_dict()
        print(f"ADM2 : {len(adm2)} entités sur {len(adm2_all)} en Tunisie ; rapport de surfaces ADM2/ADM1 = {ratio:.3f}")
        print(qc2["per_governorate"])
    except Exception as exc:  # ADM2 facultatif à ce stade
        print(f"ADM2 indisponible ou erreur : {exc}")

    # ---- Écriture ----
    adm1.to_parquet(PROC_DIR / "adm1_grand_tunis.parquet")
    adm1.assign(geometry=adm1.geometry.simplify(0.0001, preserve_topology=True)).to_file(ANA_DIR / "adm1_grand_tunis.geojson", driver="GeoJSON")
    if adm2 is not None:
        adm2.to_parquet(PROC_DIR / "adm2_grand_tunis.parquet")
        adm2.assign(geometry=adm2.geometry.simplify(0.0001, preserve_topology=True)).to_file(ANA_DIR / "adm2_grand_tunis.geojson", driver="GeoJSON")

    def pick(meta):
        keys = ["boundaryName", "boundaryISO", "boundaryYearRepresented", "boundarySource",
                "boundaryLicense", "licenseDetail", "licenseSource", "buildDate", "gjDownloadURL"]
        return {k: meta.get(k) for k in keys} if meta else None

    metadata = {
        "dataset": "geoboundaries_tun_grand_tunis",
        "description": "Limites administratives (gouvernorats et niveau inférieur) du Grand Tunis.",
        "source": "geoBoundaries (gbOpen), William & Mary geoLab",
        "api": API,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "adm1": pick(meta1),
        "adm2": pick(meta2),
        "study_area": list(STUDY),
        "crs_storage": "EPSG:4326",
        "crs_metric": UTM,
        "quality_checks": {"adm1": qc1, "adm2": qc2, "weather_points_vs_governorates": checks},
        "notes": [
            "GeoJSON de l'analytique simplifié à 0,0001 degré (~10 m) pour l'affichage ; calculs sur les GeoParquet.",
            "Attribution requise : voir le champ de licence ci-dessus (valeur fournie par l'API).",
        ],
    }
    META_PATH.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nMétadonnées : {META_PATH}")


if __name__ == "__main__":
    main()
