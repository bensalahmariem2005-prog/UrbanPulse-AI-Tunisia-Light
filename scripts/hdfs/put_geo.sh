#!/usr/bin/env bash
# Importe les GeoParquet (limites administratives) dans HDFS /urbanpulse/processed/geo
set -e
docker compose exec -T namenode hdfs dfs -mkdir -p /urbanpulse/processed/geo
docker compose exec -T namenode bash -c 'hdfs dfs -put -f /data/processed/geo/*.parquet /urbanpulse/processed/geo/'
docker compose exec -T namenode hdfs dfs -ls -h /urbanpulse/processed/geo
