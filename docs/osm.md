# OpenStreetMap (Phase 6B)

Source : OSM via OSMnx 2.2.0 / Overpass (licence ODbL, (c) OpenStreetMap contributors).
Zone : 4 gouvernorats du Grand Tunis + marge de 3 km.

## Collecté
- Réseau routier "drive" : 84 187 noeuds, 226 070 arêtes (graphe simplifié), 99,96 % des noeuds
  dans la plus grande composante fortement connexe. GraphML dans data/raw/osm, GeoParquet dans data/processed/geo.
- Santé : 156 éléments (hôpitaux et cliniques), parquet osm_health.

## Non collecté (limites)
- Cours d'eau, plans d'eau, arrêts de transport : échec des requêtes Overpass (connexion coupée, refusée,
  puis délai dépassé), probablement liés à la charge du serveur public. A reprendre avec
  src/ingestion/osm_retry.py (une section à la fois), ou via l'extrait Geofabrik de la Tunisie,
  ou à remplacer par : écoulement calculé depuis le MNT (Phase 6C) et données TRANSTU (Phase 10).

## Remarques
- length_km du graphe additionne des arêtes orientées : ce n'est pas la longueur physique des routes.
- OSM est contributif : la complétude varie (sens uniques, hôpitaux, arrêts).
