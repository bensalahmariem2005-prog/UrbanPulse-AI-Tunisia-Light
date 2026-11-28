#!/usr/bin/env bash
# Lance l'application Streamlit dans le conteneur Python 3.12 du projet.
set -e
cd "$(dirname "$0")/../.."
docker build -q -t urbanpulse-tools -f docker/app/Dockerfile . > /dev/null
echo "UrbanPulse AI : http://localhost:8501   (Ctrl+C pour arrêter)"
docker run --rm --name up-app --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -p 127.0.0.1:8501:8501 --memory 2g -v "$PWD":/work -w /work urbanpulse-tools \
  streamlit run app/Home.py --server.address 0.0.0.0 --server.port 8501
