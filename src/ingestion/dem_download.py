#!/usr/bin/env python3
"""Télécharge les dalles Copernicus DEM GLO-30 (AWS Open Data) couvrant le Grand Tunis + 3 km."""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import requests

BUCKET = "https://copernicus-dem-30m.s3.amazonaws.com"
RAW = Path("data/raw/dem")
META = Path("docs/datasets/copernicus_dem_metadata.json")
HEADERS = {"User-Agent": "UrbanPulse-AI-Tunisia-student-project/0.1"}


def tile_name(lat0, lon0):
    ns = "N" if lat0 >= 0 else "S"
    ew = "E" if lon0 >= 0 else "W"
    return f"Copernicus_DSM_COG_10_{ns}{abs(lat0):02d}_00_{ew}{abs(lon0):03d}_00_DEM"


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    META.parent.mkdir(parents=True, exist_ok=True)
    adm1 = gpd.read_parquet("data/processed/geo/adm1_grand_tunis.parquet")
    minx, miny, maxx, maxy = adm1.to_crs(32632).buffer(3000).to_crs(4326).total_bounds
    print(f"Zone (lon {minx:.3f} à {maxx:.3f} ; lat {miny:.3f} à {maxy:.3f})")
    wanted = [
        tile_name(la, lo)
        for la in range(math.floor(miny), math.floor(maxy) + 1)
        for lo in range(math.floor(minx), math.floor(maxx) + 1)
    ]
    print("Dalles nécessaires :", wanted)

    tile_list = None
    r = requests.get(f"{BUCKET}/tileList.txt", headers=HEADERS, timeout=60)
    if r.status_code == 200:
        tile_list = r.text
    else:
        print(f"tileList.txt indisponible (HTTP {r.status_code}) : test direct de chaque dalle")

    results = []
    for name in wanted:
        url = f"{BUCKET}/{name}/{name}.tif"
        in_list = None if tile_list is None else (name in tile_list)
        dest = RAW / f"{name}.tif"
        if in_list is False:
            print(f"ABSENTE de tileList.txt : {name}")
            results.append({"tile": name, "status": "absente de tileList.txt"})
            continue
        if dest.exists() and dest.stat().st_size > 0:
            print(f"Déjà téléchargée : {dest.name}")
        else:
            with requests.get(url, headers=HEADERS, stream=True, timeout=120) as resp:
                if resp.status_code != 200:
                    print(f"ERREUR HTTP {resp.status_code} : {url}")
                    results.append({"tile": name, "status": f"HTTP {resp.status_code}"})
                    continue
                expected = int(resp.headers.get("Content-Length", 0))
                with open(dest, "wb") as f:
                    for chunk in resp.iter_content(1 << 20):
                        f.write(chunk)
            if expected and dest.stat().st_size != expected:
                print(f"TAILLE INCOHÉRENTE : {dest.name}")
                results.append({"tile": name, "status": "taille incohérente"})
                continue
        magic = dest.read_bytes()[:4]
        is_tiff = magic in (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+")
        print(f"OK {dest.name} : {dest.stat().st_size / 1e6:.1f} Mo, en-tête TIFF valide : {is_tiff}")
        results.append({"tile": name, "status": "ok" if is_tiff else "fichier non TIFF",
                        "size_mb": round(dest.stat().st_size / 1e6, 1), "url": url})

    META.write_text(json.dumps({
        "dataset": "copernicus_dem_glo30_grand_tunis",
        "source": "Copernicus DEM GLO-30 Public, AWS Open Data (Sinergise)",
        "bucket": BUCKET,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "license": "Gratuit pour le grand public selon les conditions Copernicus (voir registre AWS)",
        "citation": "Copernicus Digital Elevation Model (DEM) was accessed on DATE from https://registry.opendata.aws/copernicus-dem",
        "zone_bounds_lonlat": [float(minx), float(miny), float(maxx), float(maxy)],
        "tiles": results,
        "notes": ["Modèle numérique de SURFACE (bâtiments et végétation inclus)", "Altitudes relatives au géoïde EGM2008"],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = sum(1 for r in results if r["status"] == "ok")
    print(f"\n{ok}/{len(wanted)} dalles valides. Métadonnées : {META}")


if __name__ == "__main__":
    main()
