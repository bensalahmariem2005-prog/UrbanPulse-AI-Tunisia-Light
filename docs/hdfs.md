# HDFS : commandes de référence

Image : apache/hadoop:3.4.3 (1 NameNode + 1 DataNode, réplication 1).
Les permissions HDFS sont désactivées (usage local pédagogique uniquement).

## Premier démarrage (une seule fois)
    docker compose run --rm namenode hdfs namenode -format -nonInteractive

## Usage courant
    docker compose up -d                 # démarrer
    docker compose ps                    # état des conteneurs
    ./scripts/hdfs/init_dirs.sh          # créer /urbanpulse/{raw,processed,analytics,predictions}
    docker compose exec namenode hdfs dfs -put -f /data/raw/FICHIER /urbanpulse/raw/
    docker compose exec namenode hdfs dfs -ls /urbanpulse/raw
    docker compose exec namenode hdfs dfs -cat /urbanpulse/raw/FICHIER
    docker compose exec namenode hdfs dfsadmin -report
    docker compose stop                  # arrêt propre, données conservées

Interface NameNode : http://localhost:9870

ATTENTION : ne jamais lancer `docker compose down -v` (efface les données HDFS)
et ne jamais refaire le formatage sur un HDFS contenant des données.
