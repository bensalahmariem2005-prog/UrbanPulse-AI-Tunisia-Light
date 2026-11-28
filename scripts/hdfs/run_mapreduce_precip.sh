#!/usr/bin/env bash
# Lance 2 jobs Hadoop Streaming (Python) sur le CSV Open-Meteo stocké dans HDFS.
# Les résultats sont écrits dans HDFS et le temps d'exécution est enregistré.
set -euo pipefail
cd "$(dirname "$0")/../.."

IN=/urbanpulse/raw/open_meteo/open_meteo_hourly_grand_tunis_2016_2025.csv
OUT=/urbanpulse/analytics/mapreduce

# Conteneur client éphémère (même image, même configuration HDFS)
CLIENT=(docker run --rm --network urbanpulse-net --env-file docker/hadoop/config
        --memory 1536m -v "$PWD":/work:ro -w /tmp apache/hadoop:3.4.3)

JAR=$("${CLIENT[@]}" bash -c 'find /opt -name "hadoop-streaming-*.jar" | grep -v sources | head -n 1' | tr -d '\r')
if [ -z "$JAR" ]; then echo "ERREUR : JAR Hadoop Streaming introuvable"; exit 1; fi
echo "JAR utilisé : $JAR"

mkdir -p reports data/analytics
[ -f reports/mapreduce_timing.csv ] || echo "job,date,seconds" > reports/mapreduce_timing.csv

run_job() {
  local name=$1 mode=$2
  echo; echo "===== JOB $name (clé = $mode) ====="
  "${CLIENT[@]}" hdfs dfs -rm -r -f "$OUT/$name" > /dev/null 2>&1 || true
  local start end secs
  start=$(date +%s.%N)
  "${CLIENT[@]}" hadoop jar "$JAR" \
    -D mapreduce.job.reduces=1 \
    -files /work/src/mapreduce/precip_mapper.py,/work/src/mapreduce/precip_reducer.py \
    -input "$IN" \
    -output "$OUT/$name" \
    -mapper "python3 precip_mapper.py $mode" \
    -reducer "python3 precip_reducer.py" 2>&1 | tee "reports/mapreduce_$name.txt"
  end=$(date +%s.%N)
  secs=$(awk "BEGIN{printf \"%.1f\", $end-$start}")
  echo "$name,$(date -Iseconds),$secs" >> reports/mapreduce_timing.csv
  echo ">>> Durée du job $name : ${secs} s"
  docker compose exec -T namenode bash -c "hdfs dfs -cat $OUT/$name/part-*" > "data/analytics/mapreduce_$name.tsv"
}

run_job precip_by_city city
run_job precip_by_city_year city_year

echo; echo "===== RÉSULTATS PAR VILLE ====="
cat data/analytics/mapreduce_precip_by_city.tsv
echo; echo "===== FICHIERS HDFS ====="
docker compose exec -T namenode hdfs dfs -ls -R /urbanpulse/analytics/mapreduce
