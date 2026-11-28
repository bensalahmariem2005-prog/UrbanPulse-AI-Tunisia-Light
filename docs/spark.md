# Spark (local) et pipeline ETL

Image : spark:4.0.2-python3 (Spark 4.0.2, Java 17, Python 3.10). Mode local[2], driver 1 Go,
conteneur limité à 2 Go. Ce n'est pas un cluster Spark.

Scripts : src/spark/etl_open_meteo.py, precip_stats.py, compare_with_mapreduce.py
Exécution :
    ./scripts/spark/run_spark.sh src/spark/etl_open_meteo.py etl_open_meteo
    ./scripts/spark/run_precip_stats.sh
    ./scripts/setup/py.sh python src/spark/compare_with_mapreduce.py

Entrée : /urbanpulse/raw/open_meteo/*.csv
Sorties :
- /urbanpulse/processed/open_meteo_hourly_features (Parquet, partitionné par location)
- /urbanpulse/analytics/open_meteo_daily (Parquet journalier, partitionné par location)
- /urbanpulse/analytics/spark/precip_by_city(_year) (TSV, comparé à MapReduce)

Règles de nettoyage : doublons (ville, heure) supprimés ; précipitation manquante => ligne
supprimée (jamais remplacée par 0) ; valeurs hors bornes de plausibilité supprimées.
Features : cumuls de précipitations 3 h, 6 h, 24 h, 72 h, maximum sur 24 h, heures pluvieuses
sur 24 h, saison, année, mois, heure. full_window_72h = faux pour les 71 premières heures.
Hypothèse : séries horaires continues (contrôle de continuité intégré, validé).

Résultats mesurés : Spark = MapReduce sur les 44 clés. Temps : 1 seule mesure, à répéter (Phase 13).
Limites : réanalyses ~9 km, coordonnées approximatives, temps incluant le démarrage JVM/conteneur.
