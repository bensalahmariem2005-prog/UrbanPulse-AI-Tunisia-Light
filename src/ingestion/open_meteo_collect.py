#!/usr/bin/env python3
"""Collecte des variables météo horaires (Open-Meteo, Historical Weather API)
pour les 4 gouvernorats du Grand Tunis.

Produit :
  - data/raw/open_meteo/open_meteo_hourly_grand_tunis_2016_2025.csv (non versionné)
  - docs/datasets/open_meteo_hourly_metadata.json (versionné)

Usage (depuis la racine du projet) :
  ./scripts/setup/py.sh python src/ingestion/open_meteo_collect.py
"""
import calendar
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

API_URL = "https://archive-api.open-meteo.com/v1/archive"
START_YEAR = 2016
END_YEAR = 2025
HOURLY = ["precipitation", "temperature_2m", "relative_humidity_2m", "wind_speed_10m"]
TIMEZONE = "Africa/Tunis"

# Coordonnées approximatives des villes chefs-lieux (à remplacer par les
# limites administratives réelles en Phase 6).
LOCATIONS = [
    {"name": "Tunis", "latitude": 36.8065, "longitude": 10.1815},
    {"name": "Ariana", "latitude": 36.8665, "longitude": 10.1647},
    {"name": "Ben Arous", "latitude": 36.7531, "longitude": 10.2189},
    {"name": "Manouba", "latitude": 36.8101, "longitude": 10.0863},
]

# Bornes de plausibilité physique (contrôle qualité, pas des seuils officiels).
RANGES = {
    "precipitation": (0, 300),
    "temperature_2m": (-15, 55),
    "relative_humidity_2m": (0, 100),
    "wind_speed_10m": (0, 200),
}

OUT_DIR = Path("data/raw/open_meteo")
META_DIR = Path("docs/datasets")
CSV_PATH = OUT_DIR / f"open_meteo_hourly_grand_tunis_{START_YEAR}_{END_YEAR}.csv"
META_PATH = META_DIR / "open_meteo_hourly_metadata.json"


def fetch_year(loc, year):
    params = {
        "latitude": loc["latitude"],
        "longitude": loc["longitude"],
        "start_date": f"{year}-01-01",
        "end_date": f"{year}-12-31",
        "hourly": ",".join(HOURLY),
        "timezone": TIMEZONE,
    }
    for attempt in range(1, 6):
        try:
            resp = requests.get(API_URL, params=params, timeout=90)
        except requests.RequestException as exc:
            print(f"  Erreur réseau : {exc} (essai {attempt}/5)")
            time.sleep(5 * attempt)
            continue
        if resp.status_code == 200:
            return resp.json()
        print(f"  HTTP {resp.status_code} : {resp.text[:150]} (essai {attempt}/5)")
        time.sleep(15 * attempt)
    raise RuntimeError(f"Échec de la collecte pour {loc['name']} {year}")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    META_DIR.mkdir(parents=True, exist_ok=True)
    years = list(range(START_YEAR, END_YEAR + 1))

    seen = set()
    duplicates = 0
    n_rows = 0
    elevations = {}
    stats = {v: {"missing": 0, "out_of_range": 0, "min": None, "max": None} for v in HOURLY}

    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["location", "latitude", "longitude", "time"] + HOURLY)
        for loc in LOCATIONS:
            for year in years:
                print(f"Collecte {loc['name']} {year}...")
                data = fetch_year(loc, year)
                elevations[loc["name"]] = data.get("elevation")
                hourly = data["hourly"]
                for i, t in enumerate(hourly["time"]):
                    key = (loc["name"], t)
                    if key in seen:
                        duplicates += 1
                        continue
                    seen.add(key)
                    values = [hourly[v][i] for v in HOURLY]
                    for v, x in zip(HOURLY, values):
                        s = stats[v]
                        if x is None:
                            s["missing"] += 1
                            continue
                        lo, hi = RANGES[v]
                        if not lo <= x <= hi:
                            s["out_of_range"] += 1
                        s["min"] = x if s["min"] is None else min(s["min"], x)
                        s["max"] = x if s["max"] is None else max(s["max"], x)
                    writer.writerow(
                        [loc["name"], loc["latitude"], loc["longitude"], t]
                        + ["" if x is None else x for x in values]
                    )
                    n_rows += 1
                time.sleep(1)

    expected = len(LOCATIONS) * sum(366 if calendar.isleap(y) else 365 for y in years) * 24
    metadata = {
        "dataset": "open_meteo_hourly_grand_tunis",
        "description": "Variables météo horaires pour 4 villes du Grand Tunis (réanalyses, pas des mesures de stations).",
        "source": "Open-Meteo Historical Weather API",
        "source_url": API_URL,
        "documentation": "https://open-meteo.com/en/docs/historical-weather-api",
        "license": "CC BY 4.0 - Weather data by Open-Meteo.com (usage gratuit non commercial)",
        "terms": "https://open-meteo.com/en/terms",
        "collected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "period": f"{START_YEAR}-01-01 / {END_YEAR}-12-31",
        "timezone": TIMEZONE,
        "locations": LOCATIONS,
        "grid_elevation_m": elevations,
        "notes": [
            "Coordonnées = villes chefs-lieux approximatives, pas des limites administratives.",
            "precipitation = somme (mm) de l'heure précédente.",
            "Valeurs manquantes écrites comme champs vides dans le CSV.",
        ],
        "schema": {
            "location": "texte, nom de la ville",
            "latitude": "degrés décimaux",
            "longitude": "degrés décimaux",
            "time": "ISO 8601 heure locale (Africa/Tunis)",
            "precipitation": "mm (somme de l'heure précédente)",
            "temperature_2m": "°C",
            "relative_humidity_2m": "%",
            "wind_speed_10m": "km/h",
        },
        "quality_checks": {
            "rows": n_rows,
            "rows_expected": expected,
            "duplicates_removed": duplicates,
            "csv_size_bytes": CSV_PATH.stat().st_size,
            "per_variable": stats,
        },
    }
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    print("\n===== RÉSUMÉ =====")
    print(f"Lignes écrites : {n_rows} (attendues : {expected})")
    print(f"Doublons ignorés : {duplicates}")
    for v, s in stats.items():
        print(f"{v:22s} manquantes={s['missing']} hors bornes={s['out_of_range']} min={s['min']} max={s['max']}")
    print(f"CSV : {CSV_PATH}")
    print(f"Métadonnées : {META_PATH}")
    if n_rows != expected:
        print("ATTENTION : nombre de lignes différent de l'attendu, vérifiez les messages ci-dessus.")


if __name__ == "__main__":
    main()
