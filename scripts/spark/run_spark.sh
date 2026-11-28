#!/usr/bin/env bash
# Usage : ./scripts/spark/run_spark.sh <fichier.py> <nom_du_job>
# Lance un script PySpark en mode local[2] dans un conteneur éphémère (2 Go max).
set -euo pipefail
cd "$(dirname "$0")/../.."
SCRIPT=$1
NAME=$2
mkdir -p reports data/analytics
[ -f reports/spark_timing.csv ] || echo "job,date,seconds" > reports/spark_timing.csv

start=$(date +%s.%N)
docker run --rm --network urbanpulse-net --memory 2g \
  -v "$PWD":/work:ro -w /tmp -e SPARK_LOCAL_DIRS=/tmp \
  spark:4.0.2-python3 /opt/spark/bin/spark-submit \
  --master "local[2]" --driver-memory 1g --conf spark.ui.enabled=false \
  "/work/$SCRIPT" 2>&1 | tee "reports/spark_$NAME.txt"
end=$(date +%s.%N)
secs=$(awk "BEGIN{printf \"%.1f\", $end-$start}")
echo "$NAME,$(date -Iseconds),$secs" >> reports/spark_timing.csv
echo ">>> Durée du job $NAME : ${secs} s"
