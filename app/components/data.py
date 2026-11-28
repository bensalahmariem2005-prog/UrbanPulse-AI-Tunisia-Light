"""Chargement des vraies données du projet (aucune donnée inventée)."""
import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW_CSV = DATA / "raw" / "open_meteo" / "open_meteo_hourly_grand_tunis_2016_2025.csv"
DAILY_DIR = DATA / "analytics" / "open_meteo_daily"
GEO = DATA / "analytics" / "geo"
DOCS = ROOT / "docs" / "datasets"
REPORTS = ROOT / "reports"

CITIES = ["Tunis", "Ariana", "Ben Arous", "Manouba"]
MONTHS_FR = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MONTHS_LONG = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def fr_date(ts):
    ts = pd.Timestamp(ts)
    return f"{ts.day} {MONTHS_LONG[ts.month - 1]} {ts.year}"


def fr_int(n):
    return f"{int(n):,}".replace(",", " ")


@st.cache_data(show_spinner="Chargement des précipitations…")
def load_daily():
    if DAILY_DIR.exists() and any(DAILY_DIR.rglob("*.parquet")):
        df = pd.read_parquet(DAILY_DIR)
        source = "Parquet journalier produit par Spark (exporté depuis HDFS)"
    elif RAW_CSV.exists():
        raw = pd.read_csv(RAW_CSV)
        raw["date"] = raw["time"].str[:10]
        raw["rainy"] = (raw["precipitation"] > 0).astype(int)
        df = raw.groupby(["location", "date"], as_index=False).agg(
            precip_day_mm=("precipitation", "sum"),
            precip_max_hour_mm=("precipitation", "max"),
            rainy_hours=("rainy", "sum"),
            temp_mean_c=("temperature_2m", "mean"),
        )
        source = "CSV brut (recalcul pandas)"
    else:
        return None, "aucune donnée"
    df["location"] = df["location"].astype(str)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["location", "date"]).reset_index(drop=True)
    g = df.groupby("location")["precip_day_mm"]
    df["precip_3d_mm"] = g.transform(lambda s: s.rolling(3, min_periods=1).sum())
    df["precip_7d_mm"] = g.transform(lambda s: s.rolling(7, min_periods=1).sum())
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    return df, source


@st.cache_data
def load_geojson(name):
    p = GEO / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


@st.cache_data
def load_meta(name):
    p = DOCS / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@st.cache_data
def load_bounds():
    p = GEO / "adm1_grand_tunis.geojson"
    if not p.exists():
        return None
    minx, miny, maxx, maxy = gpd.read_file(p).total_bounds
    return [[float(miny), float(minx)], [float(maxy), float(maxx)]]


@st.cache_data
def load_health():
    p = GEO / "osm_health.geojson"
    if not p.exists():
        return None
    g = gpd.read_file(p)
    kind = g["amenity"] if "amenity" in g.columns else pd.Series([None] * len(g), index=g.index)
    if "healthcare" in g.columns:
        kind = kind.fillna(g["healthcare"])
    g["kind"] = kind.fillna("autre")
    adm1 = gpd.read_file(GEO / "adm1_grand_tunis.geojson")[["gouvernorat", "geometry"]]
    j = gpd.sjoin(g, adm1, how="left", predicate="within")
    j = j[~j.index.duplicated()].drop(columns="index_right")
    j["gouvernorat"] = j["gouvernorat"].fillna("Hors gouvernorats")
    return j


@st.cache_data
def load_roads(include_secondary):
    d = load_geojson("roads_main.geojson")
    if d is None:
        return None
    keep = {"trunk", "primary"} | ({"secondary"} if include_secondary else set())
    return {"type": "FeatureCollection", "features": [f for f in d["features"] if f["properties"].get("highway") in keep]}


@st.cache_data
def load_timings():
    frames = []
    for moteur, fname in (("Hadoop MapReduce", "mapreduce_timing.csv"), ("Spark local[2]", "spark_timing.csv")):
        p = REPORTS / fname
        if p.exists():
            t = pd.read_csv(p)
            t["moteur"] = moteur
            frames.append(t)
    if not frames:
        return None
    t = pd.concat(frames, ignore_index=True).sort_values("date")
    return t.groupby(["moteur", "job"], as_index=False).tail(1).reset_index(drop=True)
