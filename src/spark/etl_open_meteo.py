#!/usr/bin/env python3
"""ETL Spark (local) : CSV brut Open-Meteo (HDFS) -> Parquet nettoyé avec features
-> Parquet analytique journalier.

Règles : doublons (ville, heure) supprimés ; précipitation manquante => ligne
supprimée (jamais remplacée par 0) ; valeurs hors bornes de plausibilité supprimées.
Les heures sont l'heure locale (Africa/Tunis) conservée telle quelle, sans conversion.
"""
from functools import reduce

from pyspark.sql import SparkSession, Window, functions as F
from pyspark.sql.types import DoubleType, StringType, StructField, StructType

HDFS = "hdfs://namenode:9000"
RAW = f"{HDFS}/urbanpulse/raw/open_meteo/open_meteo_hourly_grand_tunis_2016_2025.csv"
PROCESSED = f"{HDFS}/urbanpulse/processed/open_meteo_hourly_features"
ANALYTICS = f"{HDFS}/urbanpulse/analytics/open_meteo_daily"

# Bornes de plausibilité physique (contrôle qualité, pas des seuils officiels)
RANGES = {
    "precipitation": (0.0, 300.0),
    "temperature_2m": (-15.0, 55.0),
    "relative_humidity_2m": (0.0, 100.0),
    "wind_speed_10m": (0.0, 200.0),
}

schema = StructType([
    StructField("location", StringType()),
    StructField("latitude", DoubleType()),
    StructField("longitude", DoubleType()),
    StructField("time", StringType()),
    StructField("precipitation", DoubleType()),
    StructField("temperature_2m", DoubleType()),
    StructField("relative_humidity_2m", DoubleType()),
    StructField("wind_speed_10m", DoubleType()),
])

spark = (
    SparkSession.builder.appName("urbanpulse_etl")
    .config("spark.sql.shuffle.partitions", "8")
    .config("spark.sql.session.timeZone", "UTC")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("WARN")

print("\n===== ETL : LECTURE ET NETTOYAGE =====")
df = spark.read.option("header", True).schema(schema).csv(RAW)
n_raw = df.count()
print(f"Lignes brutes             : {n_raw}")

df = df.withColumn("ts", F.to_timestamp("time", "yyyy-MM-dd'T'HH:mm")).drop("time")
before = df.count()
df = df.filter(F.col("location").isNotNull() & F.col("ts").isNotNull())
print(f"Lignes sans ville/date    : {before - df.count()}")

before = df.count()
df = df.dropDuplicates(["location", "ts"])
print(f"Doublons supprimés        : {before - df.count()}")

before = df.count()
df = df.filter(F.col("precipitation").isNotNull())
print(f"Sans précipitation        : {before - df.count()} (lignes supprimées)")

before = df.count()
conds = [F.col(c).isNull() | F.col(c).between(lo, hi) for c, (lo, hi) in RANGES.items()]
df = df.filter(reduce(lambda a, b: a & b, conds))
print(f"Hors bornes de plausibilité: {before - df.count()}")
df = df.cache()
n_clean = df.count()
print(f"Lignes propres            : {n_clean}")

print("\n===== CONTRÔLE DE CONTINUITÉ HORAIRE (par ville) =====")
chk = df.groupBy("location").agg(
    F.count("*").alias("n"),
    ((F.max(F.unix_timestamp("ts")) - F.min(F.unix_timestamp("ts"))) / 3600 + 1).alias("heures_attendues"),
)
chk.orderBy("location").show(truncate=False)

print("===== FEATURES =====")
w = Window.partitionBy("location").orderBy("ts")


def roll(n):
    return w.rowsBetween(-(n - 1), 0)


rain_flag = F.when(F.col("precipitation") > 0, 1).otherwise(0)
df = (
    df.withColumn("hist_hours", F.row_number().over(w))
    .withColumn("precip_3h", F.round(F.sum("precipitation").over(roll(3)), 1))
    .withColumn("precip_6h", F.round(F.sum("precipitation").over(roll(6)), 1))
    .withColumn("precip_24h", F.round(F.sum("precipitation").over(roll(24)), 1))
    .withColumn("precip_72h", F.round(F.sum("precipitation").over(roll(72)), 1))
    .withColumn("precip_max_24h", F.max("precipitation").over(roll(24)))
    .withColumn("rainy_hours_24h", F.sum(rain_flag).over(roll(24)))
    .withColumn("full_window_72h", F.col("hist_hours") >= 72)
    .withColumn("is_rainy", rain_flag)
    .withColumn("year", F.year("ts"))
    .withColumn("month", F.month("ts"))
    .withColumn("hour", F.hour("ts"))
    .withColumn(
        "season",
        F.when(F.col("month").isin(12, 1, 2), "hiver")
        .when(F.col("month").isin(3, 4, 5), "printemps")
        .when(F.col("month").isin(6, 7, 8), "ete")
        .otherwise("automne"),
    )
)

df.write.mode("overwrite").partitionBy("location").parquet(PROCESSED)
print(f"Parquet horaire écrit : {PROCESSED}")

daily = (
    df.withColumn("date", F.to_date("ts"))
    .groupBy("location", "date")
    .agg(
        F.round(F.sum("precipitation"), 1).alias("precip_day_mm"),
        F.max("precipitation").alias("precip_max_hour_mm"),
        F.sum("is_rainy").alias("rainy_hours"),
        F.round(F.avg("temperature_2m"), 2).alias("temp_mean_c"),
        F.max("temperature_2m").alias("temp_max_c"),
        F.min("temperature_2m").alias("temp_min_c"),
        F.round(F.avg("relative_humidity_2m"), 1).alias("humidity_mean_pct"),
        F.max("wind_speed_10m").alias("wind_max_kmh"),
        F.count("*").alias("hours"),
    )
)
w2 = Window.partitionBy("location").orderBy("date")
daily = (
    daily.withColumn("precip_3d_mm", F.round(F.sum("precip_day_mm").over(w2.rowsBetween(-2, 0)), 1))
    .withColumn("precip_7d_mm", F.round(F.sum("precip_day_mm").over(w2.rowsBetween(-6, 0)), 1))
)
daily.write.mode("overwrite").partitionBy("location").parquet(ANALYTICS)
print(f"Parquet journalier écrit : {ANALYTICS}")

print("\n===== VÉRIFICATION PAR RELECTURE =====")
back = spark.read.parquet(PROCESSED)
back_daily = spark.read.parquet(ANALYTICS)
print(f"Lignes horaires relues  : {back.count()} (attendu {n_clean})")
print(f"Lignes journalières     : {back_daily.count()}")
back.printSchema()

print("===== 8 JOURS LES PLUS PLUVIEUX (réanalyse, à ne pas lire comme une mesure de station) =====")
(back_daily.orderBy(F.desc("precip_day_mm"))
 .select("location", "date", "precip_day_mm", "precip_max_hour_mm", "rainy_hours")
 .show(8, truncate=False))
spark.stop()
