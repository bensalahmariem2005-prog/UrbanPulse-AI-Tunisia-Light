#!/usr/bin/env bash
echo "===== 1. SYSTEME ====="
grep -E '^(PRETTY_NAME|VERSION)=' /etc/os-release
uname -r
echo
echo "===== 2. RESSOURCES (vues par WSL) ====="
echo "Coeurs CPU : $(nproc)"
free -h
echo
echo "Espace disque (dossier personnel) :"
df -h ~ | tail -n 2
echo
echo "===== 3. OUTILS ====="
echo -n "Git            : "; git --version 2>&1
echo -n "Python systeme : "; python3 --version 2>&1
echo -n "Docker         : "; docker --version 2>&1
echo -n "Docker Compose : "; docker compose version 2>&1
echo
echo "===== 4. DOCKER (ressources allouees) ====="
docker info 2>&1 | grep -E "Server Version|Operating System|CPUs|Total Memory|Docker Root Dir|Cgroup Version" || echo "Docker ne repond pas : verifiez que Docker Desktop est lance."
echo
echo "===== 5. TEST DOCKER ====="
docker run --rm hello-world 2>&1 | head -n 5
echo
echo "===== 6. ESPACE DOCKER ====="
docker system df 2>&1
echo
echo "===== 7. PORTS DEJA UTILISES ====="
for p in 9870 9000 8501 4040 8088; do
  if ss -ltn 2>/dev/null | grep -q ":$p "; then echo "Port $p : OCCUPE"; else echo "Port $p : libre"; fi
done
