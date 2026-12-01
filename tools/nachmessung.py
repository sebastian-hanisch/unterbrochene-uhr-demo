"""Nachmessung mit dem Zufallsgenerator der Demo: Presets, 200 neue Zufalls-Seeds, Simulation neben den exakten Werten, das Raster aller
Reglerstände und die Rechenzeiten. Schreibt `tools/nachmessung.json`.

Aufruf:  python -u tools/nachmessung.py [presets|seeds|simulation|raster|zeiten|alles] [--prozesse 3]

Die Seeds 2000 bis 2199 und die Zellen der Simulation sind hier festgeschrieben, bevor gemessen wird.
"""

import json
import math
import os
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

import numpy as np  # noqa: E402

import generate_precomputed as GP  # noqa: E402
import uuh_constants as C  # noqa: E402
import uuh_evaluation as E  # noqa: E402
from uuh_regeln import FORTSETZEN, GLEICH, NEU, REGELN  # noqa: E402

DATEI = Path(__file__).resolve().parent / "nachmessung.json"
SEEDS_200 = tuple(range(2000, 2200))
SIM = {"laeufe": 24, "gezaehlt": 200_000, "vorlauf": 20_000, "erster_seed": 80001}
# (Verteilung, Reparatur in min, Verfügbarkeit in %, Last in %): die Zellen der Presets, die nicht schon in der Gegenprobe stehen
SIM_ZELLEN = (("exp", 1.0, 90, 80), ("exp", 60.0, 90, 80), ("exp", C.DEFAULT_REPARATUR, 90, 95), ("exp", 2.0, 90, 50),
              ("erlang", 1.0, 90, 80), ("uni", 1.0, 80, 50), ("exp", C.DEFAULT_REPARATUR, 80, 80), ("exp", C.DEFAULT_REPARATUR, 99, 80))


def kriterium(name: str, a: "E.Analyse") -> dict:
    """Die Abnahmekriterien der Presets, je Preset exakt und im gezeigten Lauf. Rückgabe: {'exakt': bool, 'lauf': bool, 'werte': {...}}."""
    z, lauf = a.zellen, a.lauf
    t = {r: z[r].durchlauf for r in REGELN}
    mehr_lauf = 100 * (lauf[GLEICH]["durchlauf"] / lauf[FORTSETZEN]["durchlauf"] - 1)
    folgen = E.folgen_vergleich(a.ergebnisse)
    werte = {"durchlauf_lauf": {r: lauf[r]["durchlauf"] for r in REGELN}, "gleich_mehr_lauf": mehr_lauf,
             "verschieden": {f"{p}-{q}": d for (p, q), d in folgen.items()},
             "bestand_gleich": list(lauf[GLEICH]["bestand"]), "gesamt": a.settings.auftraege + a.settings.vorlauf}
    if name == "Kranwerte: drei Regeln, zwei Ergebnisse":
        exakt = abs(t[NEU] - t[FORTSETZEN]) < 1e-9 and round(t[FORTSETZEN], 2) == 13.78 and 33.5 < 100 * (t[GLEICH] / t[NEU] - 1) < 34.5
        return {"exakt": exakt, "lauf": mehr_lauf >= 15, "werte": werte}
    if name == "Feste Dauer: neu ist gleich":
        exakt = [round(t[r], 2) for r in REGELN] == [9.33, 10.64, 10.64]
        return {"exakt": exakt, "lauf": folgen[(NEU, GLEICH)] == 0, "werte": werte}
    if name == "Gleichverteilt: alle drei verschieden":
        exakt = [round(t[r], 2) for r in REGELN] == [9.70, 10.93, 11.19] and t[FORTSETZEN] < t[NEU] < t[GLEICH]
        return {"exakt": exakt, "lauf": all(d > 0 for d in folgen.values()), "werte": werte}
    if name == "Viele kurze Ausfälle: gleiche Dauer überlastet":
        exakt = (round(t[FORTSETZEN], 2) == 11.51 and z[GLEICH].status == "ueberlastet"
                 and round(100 * z[GLEICH].auslastung, 1) == 102.9)
        h1, h2 = lauf[GLEICH]["bestand"]
        return {"exakt": exakt, "lauf": h2 >= 2 * h1, "werte": werte}
    if name == "Wenige lange Ausfälle: Abstand unter 6 %":
        exakt = ([round(t[FORTSETZEN], 2), round(t[GLEICH], 2)] == [35.11, 36.75]
                 and E.abstand_prozent(t.values()) < 6)
        return {"exakt": exakt, "lauf": None, "werte": werte}
    if name == "Fast volle Last (95 %)":
        exakt = [round(t[FORTSETZEN], 2), round(t[GLEICH], 2)] == [57.11, 193.80]
        return {"exakt": exakt, "lauf": lauf[GLEICH]["durchlauf"] > lauf[FORTSETZEN]["durchlauf"], "werte": werte}
    raise ValueError(f"kein Kriterium für {name}")


def presets(pool=None) -> dict:
    heraus = {}
    for name in C.PRESETS:
        s = E.settings_aus_preset(name)
        a = E.analyse(s)
        k = kriterium(name, a)
        k["exakte_werte"] = {r: [a.zellen[r].status, a.zellen[r].durchlauf if a.zellen[r].status == "ok" else None,
                                 a.zellen[r].auslastung] for r in REGELN}
        heraus[name] = k
    return heraus


def _seed_teil(auftrag):
    name, seed = auftrag
    s = E.Settings(**dict(C.PRESETS[name], seed=seed))
    k = kriterium(name, E.analyse(s))
    h1, h2 = k["werte"]["bestand_gleich"]
    lauf = k["werte"]["durchlauf_lauf"]
    return name, seed, k["lauf"], k["werte"]["gleich_mehr_lauf"], h2 / h1, lauf


def seeds(pool) -> dict:
    heraus = {}
    for name in C.PRESETS:
        teile = list(pool.map(_seed_teil, [(name, s) for s in SEEDS_200], chunksize=5))
        mehr = [t[3] for t in teile]
        faktor = [t[4] for t in teile]
        eintrag = {"erfuellt": None if teile[0][2] is None else sum(bool(t[2]) for t in teile), "von": len(teile),
                   "gleich_mehr": [min(mehr), float(np.median(mehr)), max(mehr)],
                   "gleich_negativ": sum(m < 0 for m in mehr),
                   "bestand_faktor": [min(faktor), float(np.median(faktor)), max(faktor)],
                   "bestand_ab_2": sum(f >= 2 for f in faktor),
                   "spanne": {r: [min(t[5][r] for t in teile), max(t[5][r] for t in teile)] for r in REGELN}}
        heraus[name] = eintrag
    return heraus


def _sim_teil(auftrag):
    i, regel, k = auftrag
    art, r_min, a, last = SIM_ZELLEN[i]
    x = GP.P.durchlaufzeiten(art, regel, SIM["erster_seed"] + k, SIM["gezaehlt"] + SIM["vorlauf"], a / 100, r_min,
                             last / 100)[SIM["vorlauf"]:]
    return i, regel, k, float(x.sum() / len(x))


def simulation(pool) -> dict:
    auftraege, zellen = [], {}
    for i, (art, r_min, a, last) in enumerate(SIM_ZELLEN):
        s = E.Settings(art, r_min, a, last)
        for regel, z in E.exakte_zellen(s).items():
            if z.status == "ok" and z.standardfehler_sinnvoll:
                zellen[(i, regel)] = z.durchlauf
                auftraege += [(i, regel, k) for k in range(SIM["laeufe"])]
    werte = {k: [0.0] * SIM["laeufe"] for k in zellen}
    for i, regel, k, m in pool.map(_sim_teil, auftraege, chunksize=2):
        werte[(i, regel)][k] = m
    zeilen = []
    for (i, regel), w in werte.items():
        art, r_min, a, last = SIM_ZELLEN[i]
        m = sum(w) / len(w)
        se = math.sqrt(sum((v - m) ** 2 for v in w) / (len(w) - 1) / len(w))
        zeilen.append({"art": art, "reparatur": r_min, "verfuegbarkeit": a, "last": last, "regel": regel, "exakt": zellen[(i, regel)],
                       "mittel": m, "se": se, "abstand": (m - zellen[(i, regel)]) / se, "erster_lauf": w[0]})
    return {"meta": SIM, "zeilen": zeilen}


def raster(pool=None) -> dict:
    """Alle Reglerstände (Verteilung, Reparatur, Verfügbarkeit, Last) mal drei Regeln: Status und Momentordnung; dazu die Frage, ob bei
    fester Verfügbarkeit und Last kurze Ausfälle besser sind."""
    zahl = {"zellen": 0, "ok": 0, "ueberlastet": 0, "unendlich": 0, "ok_ohne_e4": 0, "ok_ohne_e3": 0}
    ohne_e4 = []
    monoton = {r: {art: [0, 0] for art in C.DAUER_NAMEN} for r in REGELN}          # [steigt durchgehend, geprüft]
    vorn = {r: {art: 0 for art in C.DAUER_NAMEN} for r in REGELN}                  # kleinster Wert bei der kürzesten Reparatur
    groesste_auslastung_fort = 0.0
    for art in C.DAUER_NAMEN:
        for a in range(C.VERF_MIN, C.VERF_MAX + 1):
            for last in range(C.LAST_MIN, C.LAST_MAX + 1):
                reihen = {r: [] for r in REGELN}
                for r_min in C.REPARATUREN:
                    s = E.Settings(art, r_min, a, last)
                    for regel, z in E.exakte_zellen(s).items():
                        zahl["zellen"] += 1
                        zahl[z.status] += 1
                        if z.status == "ok" and z.momente < 4:
                            zahl["ok_ohne_e4"] += 1
                            ohne_e4.append((art, regel, r_min, a, last, z.momente))
                        if z.status == "ok" and z.momente < 3:
                            zahl["ok_ohne_e3"] += 1
                        if regel == FORTSETZEN:
                            groesste_auslastung_fort = max(groesste_auslastung_fort, z.auslastung)
                        reihen[regel].append(z.durchlauf if z.status == "ok" else math.inf)
                for regel, w in reihen.items():
                    steigt = all(x < y or math.isinf(y) and math.isinf(x) for x, y in zip(w, w[1:])) and math.isfinite(w[0])
                    monoton[regel][art][0] += int(steigt)
                    monoton[regel][art][1] += 1
                    vorn[regel][art] += int(math.isfinite(w[0]) and w[0] == min(w))
    beispiel = [o for o in ohne_e4]
    return {"zahl": zahl, "ohne_e4_arten": sorted({(o[0], o[1]) for o in beispiel}),
            "ohne_e4_reparaturen": sorted({o[2] for o in beispiel}),
            "ohne_e4_verfuegbarkeit": [min(o[3] for o in beispiel), max(o[3] for o in beispiel)] if beispiel else None,
            "ohne_e4_last": [min(o[4] for o in beispiel), max(o[4] for o in beispiel)] if beispiel else None,
            "monoton": monoton, "kleinster_wert_bei_kuerzester": vorn,
            "groesste_auslastung_fortsetzen": groesste_auslastung_fort}


def zeiten(pool=None) -> dict:
    heraus = {"rechner": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}"}

    def stoppe(name, f, wiederholungen=3):
        werte = []
        for _ in range(wiederholungen):
            t = time.perf_counter()
            f()
            werte.append(time.perf_counter() - t)
        heraus[name] = round(min(werte), 3)

    standard = E.Settings()
    schlimm = E.Settings("exp", 1.0, 80, 95, 50000, 35)
    schlimm_erlang = E.Settings("erlang", 1.0, 80, 95, 50000, 35)
    for name, s in (("standard", standard), ("schlimm_exp", schlimm), ("schlimm_erlang", schlimm_erlang)):
        stoppe(f"analyse_{name}", lambda s=s: E.analyse(s))
        stoppe(f"streifen_{name}", lambda s=s: E.zeitstreifen(s))
        stoppe(f"gegenprobe_{name}", lambda s=s: E.gegenprobe_lauf(E.analyse(s)), 1)
        stoppe(f"einzellaeufe_{name}", lambda s=s: E.einzellaeufe(s), 1)
        stoppe(f"lognormal_{name}", lambda s=s: (E.lognormal_durchschnitte(s), E.lognormal_kappen(s)), 1)
        stoppe(f"kurven_{name}", lambda s=s: (E.kurve_last(s), E.kurve_reparatur(s, punkte=E.raster_reparatur())), 1)
        stoppe(f"uhr_{name}", lambda s=s: (E.uhr_exakt(s), E.uhr_lauf(s, "kalender"), E.zwei_stationen_tabelle(s)), 1)
    return heraus


TEILE = {"presets": presets, "seeds": seeds, "simulation": simulation, "raster": raster, "zeiten": zeiten}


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
