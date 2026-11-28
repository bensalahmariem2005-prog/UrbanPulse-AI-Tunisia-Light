#!/usr/bin/env bash
# Lance precip_stats.py puis récupère les sorties HDFS en TSV local.
set -euo pipefail
cd "$(dirname "$0")/.."/..
./scripts/spark/run_spark.sh src/spark/precip_stats.py precip_stats
for n in precip_by_city precip_by_city_year; do
  docker compose exec -T namenode bash -c "hdfs dfs -cat /urbanpulse/analytics/spark/$n/part-*" > "data/analytics/spark_$n.tsv"
done
echo; echo "===== RÉSULTATS SPARK PAR VILLE ====="
cat data/analytics/spark_precip_by_city.tsv
