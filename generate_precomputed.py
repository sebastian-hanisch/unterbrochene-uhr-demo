"""Rechnet die vorgerechneten Messreihen der Demo und schreibt `precomputed_sweep.json`.

Aufruf:  python -u generate_precomputed.py [nachweis|gegenprobe|schicht|alles] [--prozesse 3]

* nachweis:   je Prüfverteilung 200 Wiederholungen des Prüfverfahrens aus `uuh_pruefung` an den Kranwerten.
* gegenprobe: je Verteilung und Regel 24 Läufe zu je 200 000 gezählten Aufträgen neben dem exakten Wert (Kranwerte).
* schicht:    Schichtende am Gate (beide Regeln, Besetzungsblöcke von 60, 30 und 15 min), je 8 Zufalls-Seeds.

Jeder Teil speichert das Ergebnis der ersten Wiederholung, damit ein Test sie nachrechnet.
"""

import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

import uuh_constants as C
import uuh_exakt as X
import uuh_pruefung as P
import uuh_schicht as G
from uuh_regeln import REGELN

DATEI = Path(__file__).resolve().parent / "precomputed_sweep.json"
VERTEILUNGEN = tuple(C.DAUER_NAMEN)
GEGENPROBE = {"laeufe": 24, "gezaehlt": 200_000, "vorlauf": 20_000, "erster_seed": 60001}
SCHICHT = {"bloecke": [60, 30, 15], "zyklen": {"60": 1500, "30": 3000, "15": 6000}, "seeds": list(range(70001, 70009))}


def _nachweis_teil(auftrag):
    art, i = auftrag
    return art, i, P.urteile_einer_wiederholung(art, C.PRUEF_SEEDS_A[i], C.PRUEF_SEEDS_B[i])


def nachweis(pool):
    auftraege = [(art, i) for art in VERTEILUNGEN for i in range(C.PRUEF_WIEDERHOLUNGEN)]
    summen = {art: {} for art in VERTEILUNGEN}
    erste = {}
    for art, i, urteile in pool.map(_nachweis_teil, auftraege, chunksize=4):
        for schluessel, wert in urteile.items():
            summen[art][schluessel] = summen[art].get(schluessel, 0) + int(wert)
        if i == 0:
            erste[art] = {k: bool(v) for k, v in urteile.items()}
    meta = {"wiederholungen": C.PRUEF_WIEDERHOLUNGEN, "laengen": list(C.PRUEF_LAENGEN), "stapel": C.STAPEL,
            "schranke_se": C.SCHRANKE_SE, "seeds_a": [C.PRUEF_SEEDS_A[0], C.PRUEF_SEEDS_A[-1]],
            "seeds_b": [C.PRUEF_SEEDS_B[0], C.PRUEF_SEEDS_B[-1]]}
    return {"meta": meta, "meldungen": summen, "erste_wiederholung": erste}


def gegenprobe_lauf(art: str, regel: str, seed: int, gezaehlt: int, vorlauf: int) -> float:
    x = P.durchlaufzeiten(art, regel, seed, gezaehlt + vorlauf)[vorlauf:]
    return float(x.sum() / len(x))


def _gegenprobe_teil(auftrag):
    art, regel, k = auftrag
    return art, regel, k, gegenprobe_lauf(art, regel, GEGENPROBE["erster_seed"] + k, GEGENPROBE["gezaehlt"], GEGENPROBE["vorlauf"])


def gegenprobe(pool):
    auftraege = [(art, r, k) for art in VERTEILUNGEN for r in REGELN for k in range(GEGENPROBE["laeufe"])]
    werte = {(art, r): [0.0] * GEGENPROBE["laeufe"] for art in VERTEILUNGEN for r in REGELN}
    for art, regel, k, mittel in pool.map(_gegenprobe_teil, auftraege, chunksize=2):
        werte[(art, regel)][k] = mittel
    a, r_min, last = C.DEFAULT_VERF / 100, C.DEFAULT_REPARATUR, C.DEFAULT_LAST / 100
    zeilen = []
    for (art, regel), w in werte.items():
        z = X.zelle(art, regel, X.ausfallrate(a, r_min), r_min, X.ankunftsrate(last, a))
        m = sum(w) / len(w)
        se = math.sqrt(sum((v - m) ** 2 for v in w) / (len(w) - 1) / len(w))
        zeilen.append({"art": art, "regel": regel, "exakt": z.durchlauf, "mittel": m, "se": se, "abstand": (m - z.durchlauf) / se,
                       "erster_lauf": w[0]})
    return {"meta": GEGENPROBE, "zeilen": zeilen}


def _schicht_teil(auftrag):
    block, seed = auftrag
    return block, seed, G.kennzahlen_gate(seed, block, SCHICHT["zyklen"][str(block)])


def schicht(pool):
    auftraege = [(b, s) for b in SCHICHT["bloecke"] for s in SCHICHT["seeds"]]
    roh = {}
    for block, seed, k in pool.map(_schicht_teil, auftraege):
        roh[(block, seed)] = k
    zeilen = []
    for block in SCHICHT["bloecke"]:
        mittel = {r: {g: sum(roh[(block, s)][r][g] for s in SCHICHT["seeds"]) / len(SCHICHT["seeds"])
                      for g in ("anteil_ueber", "mittel")} for r in G.REGELN_SCHICHT}
        punkte = [100 * (roh[(block, s)]["zurueck"]["anteil_ueber"] - roh[(block, s)]["beenden"]["anteil_ueber"])
                  for s in SCHICHT["seeds"]]
        mehr = [100 * (roh[(block, s)]["zurueck"]["mittel"] / roh[(block, s)]["beenden"]["mittel"] - 1) for s in SCHICHT["seeds"]]
        zeilen.append({"block": block, **{f"{r}_{g}": mittel[r][g] for r in G.REGELN_SCHICHT for g in ("anteil_ueber", "mittel")},
                       "punkte": sum(punkte) / len(punkte), "punkte_min": min(punkte), "punkte_max": max(punkte),
                       "mehr_warten": 100 * (mittel["zurueck"]["mittel"] / mittel["beenden"]["mittel"] - 1),
                       "mehr_warten_min": min(mehr), "mehr_warten_max": max(mehr),
                       "auftraege_je_lauf": roh[(block, SCHICHT["seeds"][0])]["beenden"]["auftraege"],
                       "erster_seed": roh[(block, SCHICHT["seeds"][0])]})
    return {"meta": SCHICHT, "zeilen": zeilen}


TEILE = {"nachweis": nachweis, "gegenprobe": gegenprobe, "schicht": schicht}


def main(argv):
    wahl = argv[0] if argv and not argv[0].startswith("--") else "alles"
    prozesse = int(argv[argv.index("--prozesse") + 1]) if "--prozesse" in argv else 3
    daten = json.loads(DATEI.read_text(encoding="utf-8")) if DATEI.exists() else {}
    with ProcessPoolExecutor(max_workers=prozesse) as pool:
        for name, funktion in TEILE.items():
            if wahl in (name, "alles"):
                start = time.perf_counter()
                daten[name] = funktion(pool)
                print(f"{name}: {time.perf_counter() - start:.0f} s", flush=True)
                DATEI.write_text(json.dumps(daten, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(sys.argv[1:])
