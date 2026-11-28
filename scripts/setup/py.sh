#!/usr/bin/env bash
# Exécute une commande dans le conteneur Python 3.12 du projet.
# Exemple : ./scripts/setup/py.sh python --version
set -e
cd "$(dirname "$0")/../.."
docker build -q -t urbanpulse-tools -f docker/app/Dockerfile . > /dev/null
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD":/work -w /work urbanpulse-tools "$@"
