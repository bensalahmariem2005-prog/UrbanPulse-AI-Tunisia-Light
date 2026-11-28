#!/usr/bin/env python3
"""Même tâche que le job MapReduce : statistiques de précipitations par ville
et par ville-année. Sortie : clé<TAB>nb_obs<TAB>moyenne<TAB>max<TAB>total<TAB>heures_pluvieuses."""
from pyspark.sql import SparkSession, functions as F

HDFS = "hdfs://namenode:9000"
RAW = f"{HDFS}/urbanpulse/raw/open_meteo/open_meteo_hourly_grand_tunis_2016_2025.csv"
OUT = f"{HDFS}/urbanpulse/analytics/spark"

spark = (
    SparkSession.builder.appName("precip_stats")
    .config("spark.sql.shuffle.partitions", "8")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("WARN")

df = (
    spark.read.option("header", True).csv(RAW)
    .select(
        "location",
        F.substring("time", 1, 4).alias("year"),
        F.col("precipitation").cast("double").alias("p"),
    )
    .filter(F.col("p").isNotNull())
)


def stats(key_col):
    return (
        df.groupBy(key_col.alias("key"))
        .agg(
            F.count("*").alias("count"),
            F.round(F.avg("p"), 4).alias("mean_mm"),
            F.max("p").alias("max_mm"),
            F.round(F.sum("p"), 2).alias("total_mm"),
            F.sum(F.when(F.col("p") > 0, 1).otherwise(0)).alias("rainy_hours"),
        )
        .coalesce(1)
        .sortWithinPartitions("key")
    )


for name, key in [
    ("precip_by_city", F.col("location")),
    ("precip_by_city_year", F.concat_ws(",", F.col("location"), F.col("year"))),
]:
    stats(key).write.mode("overwrite").option("sep", "\t").csv(f"{OUT}/{name}")
    print(f"Écrit : {OUT}/{name}")

spark.stop()
