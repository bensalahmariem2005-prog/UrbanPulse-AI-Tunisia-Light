#!/usr/bin/env python3
"""Reducer Hadoop Streaming : entrée triée par clé, sortie
clé<TAB>nb_obs<TAB>moyenne_mm<TAB>max_mm<TAB>total_mm<TAB>heures_pluvieuses
(heure pluvieuse = précipitation > 0 mm)."""
import sys


def emit(key, n, total, vmax, rainy):
    print(f"{key}\t{n}\t{total / n:.4f}\t{vmax:.1f}\t{total:.2f}\t{rainy}")


current = None
n = 0
total = 0.0
vmax = 0.0
rainy = 0

for line in sys.stdin:
    key, _, val = line.rstrip("\n").partition("\t")
    try:
        v = float(val)
    except ValueError:
        continue
    if key != current:
        if current is not None:
            emit(current, n, total, vmax, rainy)
        current, n, total, vmax, rainy = key, 0, 0.0, v, 0
    n += 1
    total += v
    vmax = max(vmax, v)
    if v > 0:
        rainy += 1

if current is not None:
    emit(current, n, total, vmax, rainy)
