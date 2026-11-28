#!/usr/bin/env bash
# Importe le CSV Open-Meteo dans HDFS (/urbanpulse/raw/open_meteo)
set -e
docker compose exec -T namenode hdfs dfs -mkdir -p /urbanpulse/raw/open_meteo
docker compose exec -T namenode bash -c 'hdfs dfs -put -f /data/raw/open_meteo/*.csv /urbanpulse/raw/open_meteo/'
docker compose exec -T namenode hdfs dfs -ls -h /urbanpulse/raw/open_meteo
