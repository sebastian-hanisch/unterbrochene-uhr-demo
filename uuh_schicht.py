"""Schichtende am Gate: Was geschieht mit einer laufenden Abfertigung, wenn die Besetzung sinkt? Nur für den Absatz in „Wo die Annahmen enden“.

Annahmen: Besetzungsblöcke gleicher Länge im Wechsel, 1,5 Ankünfte je Minute bei 6 Spuren (75 % Last) und 0,6 Ankünfte je Minute bei 3 Spuren
(60 % Last), Abfertigung exponentiell mit Mittel 3 min, eine gemeinsame Schlange der Reihe nach.

* beenden: Sinkt die Besetzung, werden laufende Abfertigungen zu Ende geführt; neue beginnen erst wieder, wenn weniger Spuren belegt sind als besetzt.
* zurueck: Die zuletzt begonnenen überzähligen Abfertigungen werden unterbrochen, kommen vorn in die Schlange und werden später fortgesetzt.

Gezählt wird die Wartezeit samt Unterbrechung (Durchlaufzeit minus Abfertigungsdauer). Der erste Zyklus aus 12 Blöcken zählt nicht.
Zeiten in ganzen Ticks von 1 ms.
"""

import heapq
from collections import deque

import numpy as np

import uuh_zufall as Z

REGELN_SCHICHT = ("beenden", "zurueck")
RATEN = (1.5, 0.6)              # Ankünfte je Minute in den beiden Blockarten
SPUREN = (6, 3)
ABFERTIGUNG_MIN = 3.0
GRENZE_MIN = 10.0
BLOECKE_JE_ZYKLUS = 12


def ankuenfte(seed: int, block_min: float, zyklen: int) -> np.ndarray:
    """Poisson-Ankünfte mit blockweise konstanter Rate durch Zeittransformation; Ergebnis in Ticks."""
    horizont = zyklen * BLOECKE_JE_ZYKLUS * block_min
    erwartet = horizont * (RATEN[0] + RATEN[1]) / 2.0
    n = int(erwartet + 8 * erwartet ** 0.5 + 100)
    bedarf = np.cumsum(Z.standard_exponential(Z.gleichverteilt(Z.strom_zustand(seed, Z.SCHICHT_ANKUNFT), n)))
    bloecke = zyklen * BLOECKE_JE_ZYKLUS
    raten = np.array([RATEN[k % 2] for k in range(bloecke)])
    summe = np.concatenate([[0.0], np.cumsum(raten * block_min)])            # erwartete Ankünfte bis zum Blockanfang
    innen = bedarf[bedarf < summe[-1]]
    k = np.searchsorted(summe, innen, side="right") - 1
    return Z.ticks_aufgerundet(k * block_min + (innen - summe[k]) / raten[k])


def simuliere_gate(ankunft, dauer, block: int, regel: str, spuren=SPUREN):
    """Ereignisse in der Reihenfolge (Zeit, Rang: Ende 0, Schichtwechsel 1, Ankunft 2). Rückgabe: Ende je Auftrag in Ticks."""
    if regel not in REGELN_SCHICHT:
        raise ValueError(f"unbekannte Regel: {regel}")
    n = len(ankunft)
    ende = [-1] * n
    rest = list(dauer)
    schlange = deque()
    laufend = {}                       # Auftrag -> (Beginn dieses Abschnitts, Marke)
    abschluesse = []                   # Heap (Zeit, Auftrag, Marke); veraltete Einträge werden übersprungen
    marke = [0] * n
    naechste, fertig, wechsel, besetzt = 0, 0, block, spuren[0]
    art = 0
    while fertig < n:
        while abschluesse and marke[abschluesse[0][1]] != abschluesse[0][2]:
            heapq.heappop(abschluesse)
        kandidaten = [(wechsel, 1)]
        if abschluesse:
            kandidaten.append((abschluesse[0][0], 0))
        if naechste < n:
            kandidaten.append((ankunft[naechste], 2))
        zeit, rang = min(kandidaten)
        if rang == 0:
            _, j, _ = heapq.heappop(abschluesse)
            del laufend[j]
            ende[j] = zeit
            fertig += 1
        elif rang == 1:
            art = 1 - art
            besetzt = spuren[art]
            wechsel += block
            if regel == "zurueck" and len(laufend) > besetzt:
                juengste = sorted(laufend, key=lambda j: (laufend[j][0], j), reverse=True)[: len(laufend) - besetzt]
                for j in sorted(juengste, reverse=True):
                    beginn, _ = laufend.pop(j)
                    marke[j] += 1
                    rest[j] -= zeit - beginn
                    schlange.appendleft(j)
        else:
            schlange.append(naechste)
            naechste += 1
        while schlange and len(laufend) < besetzt:
            j = schlange.popleft()
            marke[j] += 1
            laufend[j] = (zeit, marke[j])
            heapq.heappush(abschluesse, (zeit + rest[j], j, marke[j]))
    return np.array(ende, dtype=np.int64)


def kennzahlen_gate(seed: int, block_min: int, zyklen: int) -> dict:
    """Anteil der Wartezeiten über 10 min und mittlere Wartezeit je Regel, dieselben Aufträge."""
    an = ankuenfte(seed, block_min, zyklen)
    n = len(an)
    dauer = Z.ticks_aufgerundet(ABFERTIGUNG_MIN * Z.standard_exponential(Z.gleichverteilt(Z.strom_zustand(seed, Z.SCHICHT_DAUER), n)))
    block = int(block_min * Z.TICKS_JE_MINUTE)
    gezaehlt = an > BLOECKE_JE_ZYKLUS * block
    heraus = {}
    for regel in REGELN_SCHICHT:
        ende = simuliere_gate(an.tolist(), dauer.tolist(), block, regel)
        warten = (ende - an - dauer)[gezaehlt] / Z.TICKS_JE_MINUTE
        heraus[regel] = {"anteil_ueber": float(np.count_nonzero(warten > GRENZE_MIN) / len(warten)),
                         "mittel": float(warten.sum() / len(warten)), "auftraege": int(len(warten))}
    return heraus
