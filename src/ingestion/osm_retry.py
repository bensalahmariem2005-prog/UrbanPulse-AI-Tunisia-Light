#!/usr/bin/env python3
"""Reprise ciblée de sections OSM (1 requête par section, zone = 4 gouvernorats sans marge).
Usage : ./scripts/setup/py.sh python src/ingestion/osm_retry.py waterbodies [waterways] [transport] [health]
"""
import json
import sys
import time

import geopandas as gpd
import osmnx as ox

import osm_collect as oc  # réutilise la configuration et les fonctions de collecte

ox.settings.overpass_rate_limit = False  # évite la pause de 60 s sur la page d'état
ox.settings.max_query_area_size = 1e10  # une seule requête par section
ox.settings.requests_timeout = 300

adm_union = gpd.read_parquet(oc.PROC_DIR / "adm1_grand_tunis.parquet").geometry.union_all()
zone = adm_union.simplify(0.0005)


def with_retry(fn, tries=3, wait=90):
    for i in range(1, tries + 1):
        try:
            return fn()
        except Exception as exc:
            print(f"  essai {i}/{tries} échoué : {str(exc)[:200]}")
            if i == tries:
                raise
            time.sleep(wait)


def sec_waterways():
    w = ox.features_from_polygon(zone, {"waterway": ["river", "stream", "canal", "drain"]})
    w = w[w.geometry.geom_type.isin(["LineString", "MultiLineString"])]
    w, idc = oc.clean_features(w, ["name", "waterway", "intermittent", "tunnel", "culvert", "width"], adm_union)
    w.to_parquet(oc.PROC_DIR / "osm_waterways.parquet")
    st = oc.qc(w, idc)
    st["by_type"] = w["waterway"].value_counts().to_dict()
    return "water.waterways", st


def sec_waterbodies():
    b = ox.features_from_polygon(zone, {"natural": "water"})
    b = b[b.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
    b, idc = oc.clean_features(b, ["name", "natural", "water", "salt", "intermittent"], adm_union)
    b.to_parquet(oc.PROC_DIR / "osm_waterbodies.parquet")
    return "water.waterbodies", oc.qc(b, idc)


def sec_health():
    h = ox.features_from_polygon(zone, {"amenity": ["hospital", "clinic"], "healthcare": ["hospital", "clinic"]})
    h = oc.to_points(h)
    h, idc = oc.clean_features(
        h, ["name", "name:fr", "name:ar", "amenity", "healthcare", "emergency", "beds", "operator", "operator:type", "geom_type_orig"],
        adm_union,
    )
    h["has_emergency_tag"] = h["emergency"].eq("yes") if "emergency" in h else False
    h.to_parquet(oc.PROC_DIR / "osm_health.parquet")
    h[["name", "amenity", "healthcare", "inside_zone", "geometry"]].to_file(oc.ANA_DIR / "osm_health.geojson", driver="GeoJSON")
    st = oc.qc(h, idc)
    st["by_amenity"] = h["amenity"].value_counts(dropna=False).to_dict() if "amenity" in h else {}
    st["with_name"] = int(h["name"].notna().sum()) if "name" in h else 0
    st["with_emergency_yes"] = int(h["has_emergency_tag"].sum())
    return "health", st


def sec_transport():
    t = ox.features_from_polygon(zone, {
        "highway": "bus_stop",
        "public_transport": ["platform", "stop_position", "station"],
        "railway": ["station", "tram_stop", "halt", "subway_entrance"],
        "amenity": "bus_station",
    })
    t = oc.to_points(t)
    t, idc = oc.clean_features(
        t, ["name", "highway", "public_transport", "railway", "amenity", "operator", "network", "geom_type_orig"], adm_union
    )

    def kind(r):
        if r.get("highway") == "bus_stop":
            return "bus_stop"
        if r.get("railway"):
            return f"railway:{r['railway']}"
        if r.get("amenity") == "bus_station":
            return "bus_station"
        if r.get("public_transport"):
            return f"pt:{r['public_transport']}"
        return "autre"

    t["kind"] = t.apply(kind, axis=1)
    t.to_parquet(oc.PROC_DIR / "osm_transport_stops.parquet")
    t[["name", "kind", "inside_zone", "geometry"]].to_file(oc.ANA_DIR / "osm_transport_stops.geojson", driver="GeoJSON")
    st = oc.qc(t, idc)
    st["by_kind"] = t["kind"].value_counts().to_dict()
    st["with_name"] = int(t["name"].notna().sum()) if "name" in t else 0
    return "transport_stops", st


SECTIONS = {"waterways": sec_waterways, "waterbodies": sec_waterbodies, "health": sec_health, "transport": sec_transport}


def meta_set(dotted, value):
    meta = json.loads(oc.META_PATH.read_text(encoding="utf-8")) if oc.META_PATH.exists() else {}
    node = meta
    keys = dotted.split(".")
    for k in keys[:-1]:
        if not isinstance(node.get(k), dict):
            node[k] = {}
        node = node[k]
    node[keys[-1]] = value
    meta.setdefault("retry_notes", []).append(f"{dotted} repris via osm_retry.py (zone sans marge, 1 requête)")
    oc.META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


if __name__ == "__main__":
    wanted = sys.argv[1:]
    if not wanted or any(w not in SECTIONS for w in wanted):
        sys.exit(f"Usage : osm_retry.py {' '.join(SECTIONS)}")
    for name in wanted:
        print(f"\n===== REPRISE : {name} =====")
        try:
            key, st = with_retry(SECTIONS[name])
            print(json.dumps(st, ensure_ascii=False, indent=2))
            meta_set(key, st)
        except Exception as exc:
            print(f"ERREUR {name} : {str(exc)[:300]}")
