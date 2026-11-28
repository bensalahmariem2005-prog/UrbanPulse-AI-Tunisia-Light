#!/usr/bin/env bash
# Crée les répertoires HDFS du projet (à lancer depuis la racine du projet)
for d in raw processed analytics predictions; do
  docker compose exec -T namenode hdfs dfs -mkdir -p /urbanpulse/$d
done
docker compose exec -T namenode hdfs dfs -ls /urbanpulse
