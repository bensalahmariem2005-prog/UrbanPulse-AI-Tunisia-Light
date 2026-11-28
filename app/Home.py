"""UrbanPulse AI Tunisia - Light Edition : mini-page (données réelles uniquement)."""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st

st.set_page_config(page_title="UrbanPulse AI Tunisia", page_icon="🌆", layout="wide", initial_sidebar_state="expanded")

from components import charts, data, maps, ui  # noqa: E402

ui.inject_css()
df, source = data.load_daily()

ui.hero(
    "Comprendre la ville avant l'orage",
    "Plateforme universitaire Big Data, Cloud et IA pour analyser les pluies, le réseau routier et l'accès aux soins "
    "dans le Grand Tunis : Tunis, Ariana, Ben Arous et Manouba.",
    [("Données réelles", "ok"), ("Réanalyses Open-Meteo 2016-2025", "info"), ("Projet universitaire", "warn")],
)

if df is None:
    ui.notice("warn", "Aucune donnée de précipitations trouvée.", "Lancez ./scripts/hdfs/export_for_app.sh ou la collecte Open-Meteo.")
    st.stop()

with st.sidebar:
    ui.sidebar_brand()
    ui.sidebar_title("Filtres")
    cities = st.multiselect("Villes", data.CITIES, default=data.CITIES)
    y0, y1 = int(df["year"].min()), int(df["year"].max())
    years = st.slider("Années", y0, y1, (y0, y1))
    st.caption(f"Source des précipitations : {source}")
    ui.sidebar_footer()

if not cities:
    st.warning("Sélectionnez au moins une ville dans le menu latéral.")
    st.stop()

sub = df[df["location"].isin(cities) & df["year"].between(*years)]
tab1, tab2, tab3, tab4 = st.tabs(["Vue d'ensemble", "Précipitations", "Carte", "Pipeline Big Data"])

# ---------------------------------------------------------------- Vue d'ensemble
with tab1:
    health = data.load_health()
    roads_meta = data.load_meta("osm_grand_tunis_metadata.json").get("roads", {})
    adm2 = data.load_geojson("adm2_grand_tunis.geojson")
    peak = df.loc[df["precip_day_mm"].idxmax()]
    ui.section("Indicateurs clés", "Calculés à partir des fichiers du projet, sans valeur saisie à la main.")
    ui.kpi_grid([
        {"icon": "clock", "label": "Période analysée", "value": f"{y0}–{y1}", "sub": f"{data.fr_int(df['date'].nunique())} jours · {df['location'].nunique()} villes", "tone": "cyan"},
        {"icon": "rain", "label": "Jour le plus pluvieux", "value": f"{peak['precip_day_mm']:.1f} mm", "sub": f"{peak['location']} · {data.fr_date(peak['date'])} (réanalyse)", "tone": "blue"},
        {"icon": "hospital", "label": "Établissements de santé (OSM)", "value": data.fr_int(len(health)) if health is not None else "—", "sub": "hôpitaux et cliniques cartographiés", "tone": "teal"},
        {"icon": "road", "label": "Intersections routières", "value": data.fr_int(roads_meta["nodes"]) if "nodes" in roads_meta else "—", "sub": f"{data.fr_int(roads_meta['edges'])} tronçons orientés" if "edges" in roads_meta else "", "tone": "violet"},
        {"icon": "map", "label": "Délégations", "value": str(len(adm2["features"])) if adm2 else "—", "sub": "4 gouvernorats · limites de 2017", "tone": "cyan"},
        {"icon": "shield", "label": "Calculs vérifiés", "value": "3 méthodes", "sub": "MapReduce, Spark et pandas concordent", "tone": "blue"},
    ])

    ui.section("Cumul de pluie sur la période", "Total des précipitations par ville (filtres du menu latéral appliqués).")
    items = []
    for c in cities:
        cdf = sub[sub["location"] == c]
        n_years = max(1, cdf["year"].nunique())
        total = cdf["precip_day_mm"].sum()
        items.append({"icon": "rain", "label": c, "value": f"{total:,.0f} mm".replace(",", " "),
                      "sub": f"≈ {total / n_years:.0f} mm/an · {data.fr_int(cdf['rainy_hours'].sum())} h pluvieuses",
                      "tone": {"Tunis": "cyan", "Ariana": "blue", "Ben Arous": "violet", "Manouba": "teal"}.get(c, "cyan")})
    ui.kpi_grid(items)

    ui.section("Avancement du projet", "Le Grand Tunis d'abord, extension aux autres régions plus tard.")
    ui.steps([
        ("PHASE 0", "Environnement", "done"), ("PHASE 1", "Git et structure", "done"), ("PHASE 2", "HDFS", "done"),
        ("PHASE 3", "Météo réelle", "done"), ("PHASE 4", "MapReduce", "done"), ("PHASE 5", "Spark et ETL", "done"),
        ("PHASE 6", "Données géospatiales", "active"), ("PHASE 7", "Risque d'inondation (IA)", "todo"),
        ("PHASE 8", "Réseau routier", "todo"), ("PHASE 9", "Simulation en cascade", "todo"),
        ("PHASE 10", "Santé et transports", "todo"), ("PHASE 11-12", "Interface complète", "todo"),
        ("PHASE 13", "Tests et benchmark", "todo"), ("PHASE 14", "Cloud", "todo"), ("PHASE 15", "Rapport", "todo"),
    ])
    ui.notice("warn", "Ce que cette page ne montre pas encore :", "aucune estimation de risque d'inondation, aucune simulation, aucun itinéraire. "
              "Ces modules arrivent aux phases 7 à 10. Les valeurs de pluie sont des réanalyses d'environ 9 km, pas des mesures de stations.")
    ui.notice("info", "Statut :", "projet pédagogique. Les résultats estimés ou simulés ne constituent jamais un système officiel d'alerte ou de secours.")

# ---------------------------------------------------------------- Précipitations
with tab2:
    ui.section("Vue d'ensemble des précipitations", "Cumuls annuels et saisonnalité pour les villes sélectionnées.")
    c1, c2 = st.columns(2)
    with c1:
        ui.plot(charts.annual_bars(sub))
    with c2:
        ui.plot(charts.monthly_climatology(sub))

    ui.section("Explorateur journalier", "Choisissez une ville et une période : la fenêtre s'ouvre par défaut autour du jour le plus pluvieux.")
    city = st.selectbox("Ville", cities, key="city_detail")
    cdf = sub[sub["location"] == city]
    pk = cdf.loc[cdf["precip_day_mm"].idxmax(), "date"]
    dmin, dmax = cdf["date"].min().date(), cdf["date"].max().date()
    default = (max(dmin, (pk - timedelta(days=45)).date()), min(dmax, (pk + timedelta(days=45)).date()))
    window = st.slider("Période affichée", min_value=dmin, max_value=dmax, value=default, format="DD/MM/YYYY",
                       key=f"win_{city}_{years[0]}_{years[1]}")
    w = cdf[(cdf["date"].dt.date >= window[0]) & (cdf["date"].dt.date <= window[1])]
    ui.plot(charts.daily_explorer(w, city))
    ui.plot(charts.heatmap(cdf, city))

    ui.section("Les 10 jours les plus pluvieux", "Épisodes de forte pluie dans les réanalyses. Ce ne sont pas des inondations confirmées.")
    top = sub.nlargest(10, "precip_day_mm")
    ui.table(
        ["#", "Ville", "Date", "Pluie du jour (mm)", "Max horaire (mm/h)", "Heures pluvieuses"],
        [(i + 1, r["location"], data.fr_date(r["date"]), f"{r['precip_day_mm']:.1f}", f"{r['precip_max_hour_mm']:.1f}", int(r["rainy_hours"]))
         for i, (_, r) in enumerate(top.iterrows())],
        right=(3, 4, 5),
    )

# ---------------------------------------------------------------- Carte
with tab3:
    ui.section("Carte du Grand Tunis", "Limites administratives, établissements de santé et axes routiers principaux.")
    t1, t2, t3, t4 = st.columns(4)
    show_adm2 = t1.toggle("Délégations", value=False)
    show_health = t2.toggle("Établissements de santé", value=True)
    show_roads = t3.toggle("Axes routiers", value=True)
    show_sec = t4.toggle("+ routes secondaires", value=False)
    left, right = st.columns([3, 1])
    with left:
        fmap = maps.build_map(show_adm2, show_health, show_roads, show_sec)
        from streamlit_folium import st_folium
        try:
            st_folium(fmap, height=640, use_container_width=True, returned_objects=[], key="map_main", center=[36.77, 10.05], zoom=10)
        except TypeError:
            st_folium(fmap, height=640, width=1000, returned_objects=[], key="map_main")
    with right:
        ui.legend(
            dots=[("#f8fafc", "Établissement de santé"), ("#22d3ee", "Gouvernorat"), ("#a78bfa", "Délégation")],
            bars=[("#f1f5f9", "Autoroute / voie rapide (trunk)"), ("#7dd3fc", "Route principale (primary)"), ("#64748b", "Route secondaire")],
        )
        health = data.load_health()
        if health is not None:
            ui.section("Santé par gouvernorat")
            counts = health.groupby("gouvernorat").size().sort_values(ascending=False)
            ui.table(["Gouvernorat", "Nombre"], [(k, int(v)) for k, v in counts.items()], right=(1,))
        ui.notice("info", "Complétude :", "OpenStreetMap est alimenté par des bénévoles. Ces chiffres sont ce qui est cartographié, pas un recensement officiel.")

# ---------------------------------------------------------------- Pipeline Big Data
with tab4:
    ui.section("Données du projet", "Source, licence et couche de stockage de chaque jeu de données.")
    ui.table(
        ["Jeu de données", "Source", "Licence", "Couche", "Volume"],
        [
            ("Précipitations horaires", "Open-Meteo (réanalyses)", "CC BY 4.0", "raw → HDFS", "350 688 lignes"),
            ("Précipitations journalières", "Calcul Spark", "CC BY 4.0", "analytics → HDFS", f"{data.fr_int(len(df))} lignes"),
            ("Limites administratives", "geoBoundaries / OSM", "ODbL 1.0", "processed → HDFS", "4 gouvernorats, 48 délégations"),
            ("Réseau routier", "OpenStreetMap (OSMnx)", "ODbL 1.0", "raw + processed → HDFS", "GraphML 92,6 Mo"),
            ("Établissements de santé", "OpenStreetMap (OSMnx)", "ODbL 1.0", "processed → HDFS", "156 éléments"),
        ],
    )
    ui.section("MapReduce et Spark", "Même tâche (statistiques de pluie par ville et par ville-année), résultats identiques.")
    t = data.load_timings()
    if t is not None:
        ui.plot(charts.timings_bar(t))
    ui.notice("warn", "Lecture prudente :", "une seule mesure par tâche, avec le démarrage du conteneur et de la JVM inclus. "
              "Ces durées ne permettent pas de conclure qu'un moteur est meilleur ; le benchmark répété viendra en phase 13.")
    ui.notice("info", "Ce que l'architecture démontre :", "stockage HDFS, modèle map/shuffle/reduce, pipeline Spark et formats Parquet. "
              "Elle tourne en mode local avec un seul DataNode : ce n'est pas un cluster distribué à grande échelle.")
