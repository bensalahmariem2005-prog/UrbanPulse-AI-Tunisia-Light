#!/usr/bin/env python3
"""Collecte OpenStreetMap (OSMnx / Overpass) pour le Grand Tunis :
réseau routier (graphe), hôpitaux/cliniques, cours d'eau et plans d'eau, arrêts de transport.

Zone : 4 gouvernorats + marge de 3 km (les objets portent inside_zone).
Usage : ./scripts/setup/py.sh python src/ingestion/osm_collect.py
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import networkx as nx
import osmnx as ox
import pandas as pd

BUFFER_M = 3000
UTM = "EPSG:32632"
RAW_DIR = Path("data/raw/osm")
PROC_DIR = Path("data/processed/geo")
ANA_DIR = Path("data/analytics/geo")
META_PATH = Path("docs/datasets/osm_grand_tunis_metadata.json")

for d in (RAW_DIR, PROC_DIR, ANA_DIR, META_PATH.parent):
    d.mkdir(parents=True, exist_ok=True)

ox.settings.use_cache = True
ox.settings.cache_folder = str(RAW_DIR / "cache")
ox.settings.log_console = True
ox.settings.requests_timeout = 300


def flat(v):
    if isinstance(v, (list, tuple, set)):
        return ";".join(map(str, v))
    if v is None or (isinstance(v, float) and v != v):
        return None
    return str(v)


def to_points(g):
    g = g.copy()
    g["geom_type_orig"] = g.geometry.geom_type
    g["geometry"] = g.geometry.apply(lambda x: x if x.geom_type == "Point" else x.representative_point())
    return g


def clean_features(g, wanted, adm_union):
    g = g.reset_index()
    idcols = list(g.columns[:2])
    keep = idcols + [c for c in wanted if c in g.columns] + ["geometry"]
    g = g[keep].copy()
    for c in g.columns:
        if c != "geometry":
            g[c] = g[c].map(flat)
    g["inside_zone"] = g.geometry.within(adm_union)
    return g, idcols


def qc(g, idcols):
    return {
        "features": int(len(g)),
        "invalid": int((~g.geometry.is_valid).sum()),
        "empty": int(g.geometry.is_empty.sum()),
        "duplicate_ids": int(g.duplicated(subset=idcols).sum()),
        "inside_zone": int(g["inside_zone"].sum()),
    }


def main():
    adm1 = gpd.read_parquet(PROC_DIR / "adm1_grand_tunis.parquet")
    adm_union = adm1.geometry.union_all()
    zone = (
        gpd.GeoSeries([adm_union], crs=4326).to_crs(UTM).buffer(BUFFER_M).to_crs(4326).simplify(0.0005).iloc[0]
    )
    meta = {
        "dataset": "osm_grand_tunis",
        "source": "OpenStreetMap via OSMnx / Overpass API",
        "osmnx_version": ox.__version__,
        "overpass_url": ox.settings.overpass_url,
        "license": "Open Database License 1.0 (ODbL) - (c) OpenStreetMap contributors - https://www.openstreetmap.org/copyright",
        "collected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "zone": f"4 gouvernorats du Grand Tunis + marge de {BUFFER_M} m (polygone simplifié à 0,0005 degré)",
        "notes": [
            "Données bénévoles : complétude variable, en particulier pour les arrêts de transport et certaines cliniques.",
            "Overpass reflète l'état d'OSM au moment de la collecte (pas un instantané daté).",
        ],
    }

    # ---------------- Réseau routier ----------------
    print("\n===== RÉSEAU ROUTIER (network_type=drive) =====")
    G = ox.graph_from_polygon(zone, network_type="drive", simplify=True, retain_all=False)
    ox.save_graphml(G, RAW_DIR / "graph_drive_grand_tunis.graphml")
    nodes, edges = ox.graph_to_gdfs(G)
    nodes = nodes.reset_index()
    edges = edges.reset_index()
    for df_, skip in ((nodes, {"osmid", "x", "y", "street_count", "geometry"}), (edges, {"u", "v", "key", "length", "geometry"})):
        for c in df_.columns:
            if c not in skip:
                df_[c] = df_[c].map(flat)
    keep_e = [c for c in ["u", "v", "key", "osmid", "name", "ref", "highway", "oneway", "lanes", "maxspeed",
                          "bridge", "tunnel", "junction", "access", "length", "geometry"] if c in edges.columns]
    keep_n = [c for c in ["osmid", "x", "y", "street_count", "highway", "geometry"] if c in nodes.columns]
    edges[keep_e].to_parquet(PROC_DIR / "osm_roads_edges.parquet")
    nodes[keep_n].to_parquet(PROC_DIR / "osm_roads_nodes.parquet")

    scc = max(nx.strongly_connected_components(G), key=len)
    bridge = edges["bridge"].notna() & (edges["bridge"] != "no") if "bridge" in edges else pd.Series(False, index=edges.index)
    tunnel = edges["tunnel"].notna() & (edges["tunnel"] != "no") if "tunnel" in edges else pd.Series(False, index=edges.index)
    road_stats = {
        "nodes": int(G.number_of_nodes()),
        "edges": int(G.number_of_edges()),
        "length_km": round(float(edges["length"].sum()) / 1000, 1),
        "largest_strongly_connected_nodes": int(len(scc)),
        "share_in_largest_scc_pct": round(100 * len(scc) / G.number_of_nodes(), 1),
        "edges_bridge": int(bridge.sum()),
        "edges_tunnel": int(tunnel.sum()),
        "oneway_share_pct": round(100 * float((edges["oneway"] == "True").mean()), 1) if "oneway" in edges else None,
        "top_highway_types": edges["highway"].value_counts().head(8).to_dict(),
    }
    print(json.dumps(road_stats, ensure_ascii=False, indent=2))
    meta["roads"] = road_stats

    # ---------------- Santé ----------------
    print("\n===== ÉTABLISSEMENTS DE SANTÉ =====")
    health_stats = None
    try:
        h = ox.features_from_polygon(zone, {"amenity": ["hospital", "clinic"], "healthcare": ["hospital", "clinic"]})
        h = to_points(h)
        h, idc = clean_features(
            h, ["name", "name:fr", "name:ar", "amenity", "healthcare", "emergency", "beds", "operator", "operator:type", "geom_type_orig"],
            adm_union,
        )
        h["has_emergency_tag"] = h["emergency"].eq("yes") if "emergency" in h else False
        h.to_parquet(PROC_DIR / "osm_health.parquet")
        h[["name", "amenity", "healthcare", "inside_zone", "geometry"]].to_file(ANA_DIR / "osm_health.geojson", driver="GeoJSON")
        health_stats = qc(h, idc)
        health_stats["by_amenity"] = h["amenity"].value_counts(dropna=False).to_dict() if "amenity" in h else {}
        health_stats["with_name"] = int(h["name"].notna().sum()) if "name" in h else 0
        health_stats["with_emergency_yes"] = int(h["has_emergency_tag"].sum())
        print(json.dumps(health_stats, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(f"ERREUR santé : {exc}")
    meta["health"] = health_stats

    # ---------------- Eau ----------------
    print("\n===== COURS D'EAU ET PLANS D'EAU =====")
    water_stats = {}
    try:
        w = ox.features_from_polygon(zone, {"waterway": ["river", "stream", "canal", "drain"]})
        w = w[w.geometry.geom_type.isin(["LineString", "MultiLineString"])]
        w, idc = clean_features(w, ["name", "waterway", "intermittent", "tunnel", "culvert", "width"], adm_union)
        w.to_parquet(PROC_DIR / "osm_waterways.parquet")
        water_stats["waterways"] = qc(w, idc)
        water_stats["waterways"]["by_type"] = w["waterway"].value_counts().to_dict()
        print("Cours d'eau :", water_stats["waterways"])
    except Exception as exc:
        print(f"ERREUR cours d'eau : {exc}")
    try:
        b = ox.features_from_polygon(zone, {"natural": "water"})
        b = b[b.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
        b, idc = clean_features(b, ["name", "natural", "water", "salt", "intermittent"], adm_union)
        b.to_parquet(PROC_DIR / "osm_waterbodies.parquet")
        water_stats["waterbodies"] = qc(b, idc)
        print("Plans d'eau :", water_stats["waterbodies"])
    except Exception as exc:
        print(f"ERREUR plans d'eau : {exc}")
    meta["water"] = water_stats

    # ---------------- Transports ----------------
    print("\n===== ARRÊTS ET STATIONS DE TRANSPORT =====")
    transport_stats = None
    try:
        t = ox.features_from_polygon(zone, {
            "highway": "bus_stop",
            "public_transport": ["platform", "stop_position", "station"],
            "railway": ["station", "tram_stop", "halt", "subway_entrance"],
            "amenity": "bus_station",
        })
        t = to_points(t)
        t, idc = clean_features(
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
        t.to_parquet(PROC_DIR / "osm_transport_stops.parquet")
        t[["name", "kind", "inside_zone", "geometry"]].to_file(ANA_DIR / "osm_transport_stops.geojson", driver="GeoJSON")
        transport_stats = qc(t, idc)
        transport_stats["by_kind"] = t["kind"].value_counts().to_dict()
        transport_stats["with_name"] = int(t["name"].notna().sum()) if "name" in t else 0
        print(json.dumps(transport_stats, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(f"ERREUR transports : {exc}")
    meta["transport_stops"] = transport_stats

    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\nMétadonnées : {META_PATH}")


if __name__ == "__main__":
    main()
