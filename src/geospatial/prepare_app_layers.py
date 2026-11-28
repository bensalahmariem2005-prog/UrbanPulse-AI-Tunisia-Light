#!/usr/bin/env python3
"""Prépare une couche routière légère (axes principaux) pour la carte de l'application."""
from pathlib import Path

import geopandas as gpd
import shapely

PROC = Path("data/processed/geo")
OUT = Path("data/analytics/geo/roads_main.geojson")

edges = gpd.read_parquet(PROC / "osm_roads_edges.parquet")
edges["hw"] = edges["highway"].fillna("").str.split(";").str[0]
main = edges[edges["hw"].isin(["trunk", "primary", "secondary"])].copy()
# Les routes à double sens existent en 2 arêtes orientées : on n'en garde qu'une
main["pair"] = [tuple(sorted(p)) for p in zip(main["u"], main["v"])]
main = main.drop_duplicates("pair")
main["highway"] = main["hw"]
main["geometry"] = main.geometry.simplify(0.00015, preserve_topology=True)
main["geometry"] = main.geometry.apply(lambda g: shapely.set_precision(g, 1e-5))
main = main[~main.geometry.is_empty]
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(main[["highway", "name", "geometry"]].to_json(drop_id=True), encoding="utf-8")
print(main["highway"].value_counts().to_dict())
print(f"{OUT} : {OUT.stat().st_size / 1e6:.1f} Mo")
