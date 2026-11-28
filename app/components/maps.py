"""Carte Folium : gouvernorats, délégations, établissements de santé, axes routiers."""
import html

import folium
import pandas as pd

from . import data

ROAD_STYLE = {"trunk": ("#f1f5f9", 2.6), "primary": ("#7dd3fc", 1.9), "secondary": ("#64748b", 1.1)}
KIND_FR = {"hospital": "Hôpital", "clinic": "Clinique"}
DARK_TILES_CSS = "<style>.leaflet-tile-pane { filter: invert(1) hue-rotate(180deg) brightness(.92) contrast(.88) saturate(.6); }</style>"


def _tooltip(geojson, fields, aliases):
    props = geojson["features"][0]["properties"] if geojson and geojson.get("features") else {}
    pairs = [(f, a) for f, a in zip(fields, aliases) if f in props]
    if not pairs:
        return None
    return folium.GeoJsonTooltip(fields=[p[0] for p in pairs], aliases=[p[1] for p in pairs], sticky=False)


def build_map(show_adm2, show_health, show_roads, show_secondary):
    kw = dict(location=[36.77, 10.05], zoom_start=10, control_scale=True, prefer_canvas=True)
    m = folium.Map(tiles="OpenStreetMap", **kw)
    m.get_root().header.add_child(folium.Element(DARK_TILES_CSS))

    adm1 = data.load_geojson("adm1_grand_tunis.geojson")
    if adm1:
        folium.GeoJson(
            adm1, name="Gouvernorats",
            style_function=lambda f: {"fillColor": "#22d3ee", "color": "#22d3ee", "weight": 2, "fillOpacity": 0.06},
            highlight_function=lambda f: {"weight": 3, "fillOpacity": 0.18},
            tooltip=_tooltip(adm1, ["gouvernorat", "area_km2"], ["Gouvernorat", "Surface (km²)"]),
        ).add_to(m)

    adm2 = data.load_geojson("adm2_grand_tunis.geojson")
    if show_adm2 and adm2:
        folium.GeoJson(
            adm2, name="Délégations (limites 2017)",
            style_function=lambda f: {"fillColor": "#a78bfa", "color": "#a78bfa", "weight": 1, "fillOpacity": 0.04},
            highlight_function=lambda f: {"weight": 2, "fillOpacity": 0.2},
            tooltip=_tooltip(adm2, ["shapeName", "gouvernorat"], ["Délégation", "Gouvernorat"]),
        ).add_to(m)

    if show_roads:
        roads = data.load_roads(show_secondary)
        if roads:
            folium.GeoJson(
                roads, name="Axes routiers (OSM)",
                style_function=lambda f: {
                    "color": ROAD_STYLE.get(f["properties"].get("highway"), ("#64748b", 1))[0],
                    "weight": ROAD_STYLE.get(f["properties"].get("highway"), ("#64748b", 1))[1],
                    "opacity": 0.85,
                },
                tooltip=_tooltip(roads, ["highway"], ["Type de route"]),
            ).add_to(m)

    health = data.load_health()
    if show_health and health is not None:
        fg = folium.FeatureGroup(name="Établissements de santé (OSM)")
        for _, r in health.iterrows():
            name = r.get("name")
            name = html.escape(str(name)) if pd.notna(name) else "Établissement sans nom (OSM)"
            kind = KIND_FR.get(r.get("kind"), str(r.get("kind")))
            folium.CircleMarker(
                location=[r.geometry.y, r.geometry.x], radius=5, color="#22d3ee", weight=1.5,
                fill=True, fill_color="#f8fafc", fill_opacity=0.95,
                tooltip=f"{name} · {kind}",
            ).add_to(fg)
        fg.add_to(m)

    folium.LayerControl(collapsed=True).add_to(m)
    return m
