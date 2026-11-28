# MapReduce (Hadoop Streaming, Python)

Entrée : /urbanpulse/raw/open_meteo/open_meteo_hourly_grand_tunis_2016_2025.csv
Sorties : /urbanpulse/analytics/mapreduce/precip_by_city et precip_by_city_year

Fichiers : src/mapreduce/precip_mapper.py, precip_reducer.py, verify_with_pandas.py
Exécution : ./scripts/hdfs/run_mapreduce_precip.sh
Vérification : ./scripts/setup/py.sh python src/mapreduce/verify_with_pandas.py

Sortie par clé : nb_obs, moyenne_mm, max_mm, total_mm, heures_pluvieuses (> 0 mm).
Validation : résultats identiques à un calcul pandas indépendant.

Limites : 1 DataNode, mode local de MapReduce (pas de YARN, pas de cluster).
Le temps mesuré inclut le démarrage du conteneur et de la JVM.
Ce montage démontre le modèle map/shuffle/reduce sur HDFS, pas le passage à l'échelle.
