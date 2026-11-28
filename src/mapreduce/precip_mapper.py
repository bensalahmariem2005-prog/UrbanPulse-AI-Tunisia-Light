#!/usr/bin/env python3
"""Mapper Hadoop Streaming : lit le CSV Open-Meteo, émet 'clé<TAB>précipitation'.

Usage : precip_mapper.py city        -> clé = ville
        precip_mapper.py city_year   -> clé = ville,année
"""
import sys

mode = sys.argv[1] if len(sys.argv) > 1 else "city"

for line in sys.stdin:
    parts = line.rstrip("\n").split(",")
    # Colonnes : location,latitude,longitude,time,precipitation,temperature_2m,...
    if len(parts) != 8 or parts[0] == "location":
        continue  # en-tête ou ligne mal formée
    location, time_str, precip = parts[0], parts[3], parts[4]
    if precip == "":
        continue  # valeur manquante
    try:
        value = float(precip)
    except ValueError:
        continue
    key = f"{location},{time_str[:4]}" if mode == "city_year" else location
    print(f"{key}\t{value}")
