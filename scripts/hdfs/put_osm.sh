#!/usr/bin/env bash
# Importe le graphe routier brut dans HDFS raw/osm et les GeoParquet dans processed/geo
set -e
docker compose exec -T namenode hdfs dfs -mkdir -p /urbanpulse/raw/osm
docker compose exec -T namenode bash -c 'hdfs dfs -put -f /data/raw/osm/*.graphml /urbanpulse/raw/osm/'
./scripts/hdfs/put_geo.sh
docker compose exec -T namenode hdfs dfs -ls -h /urbanpulse/raw/osm
