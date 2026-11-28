#!/usr/bin/env bash
# Copie le Parquet journalier (produit par Spark dans HDFS) vers data/analytics pour l'application
set -e
docker compose exec -T namenode bash -c 'rm -rf /data/analytics/open_meteo_daily && hdfs dfs -get /urbanpulse/analytics/open_meteo_daily /data/analytics/open_meteo_daily && chmod -R a+rwX /data/analytics/open_meteo_daily'
ls data/analytics/open_meteo_daily
