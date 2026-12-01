"""Gemeinsame Fixtures: die Mini-Instanzen, an denen jede Einheit von Hand geprüft wird. Zeiten in Ticks (hier ohne Einheit).

M1 (ein Auftrag, Dauer 6; Arbeitszeiten bis zum Ausfall 4, 3, 10; Reparatur 2; neu gezogene Dauern 5, 2):
  Fortsetzen:    Ausfall bei 4 (Rest 2), repariert bei 6, die nächste Arbeitszeit 3 reicht für den Rest: fertig bei 8.
  Neu ziehen:    Ausfall bei 4, neue Dauer 5; ab 6, Arbeitszeit 3 reicht nicht: Ausfall bei 9, neue Dauer 2; ab 11: fertig bei 13.
  Gleiche Dauer: Ausfall bei 4, ab 6 wieder 6; Ausfall bei 9; ab 11, Arbeitszeit 10 reicht: fertig bei 17.
M2 (Vorrang; zwei Aufträge der Dauer 4, beide bei 0; erste Arbeitszeit 4, Reparatur 3):
  Restarbeit und Zeit bis zum Ausfall enden zugleich bei 4: Auftrag 1 wird fertig, Auftrag 2 beginnt bei 4 und fällt sofort aus.
  Nach der Reparatur bei 7 arbeitet er 4: fertig bei 11. Beim Fortsetzen und bei den Neubeginn-Regeln ohne verlorene Arbeit.
M3 (Ausfalluhr; Ankunft 10, Dauer 2; Arbeitszeiten 3, 6; Reparatur 2):
  Arbeitszeituhr: erst ab 10 läuft die Uhr, 3 reicht für 2: fertig bei 12.
  Kalenderuhr: Ausfall bei 3 (leer), repariert bei 5, nächster Ausfall 6 später bei 11; der Auftrag ab 10 hat dann 1 geleistet,
  Reparatur bis 13, Rest 1: fertig bei 14.
"""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

NIE = 10 ** 12     # eine Arbeitszeit, die in den Mini-Instanzen nie endet

M1 = {"ankunft": [0], "dauer": [6], "arbeitszeit": [4, 3, 10, NIE], "reparatur": [2, 2, 2, 2], "neu": {(0, 2): 5, (0, 3): 2}}
M2 = {"ankunft": [0, 0], "dauer": [4, 4], "arbeitszeit": [4, NIE, NIE], "reparatur": [3, 3], "neu": {(1, 2): 4}}
M3 = {"ankunft": [10], "dauer": [2], "arbeitszeit": [3, 6, NIE, NIE], "reparatur": [2, 2, 2], "neu": {(0, 2): 2}}


def neu_aus_tabelle(tabelle):
    return lambda auftrag, versuch: tabelle[(auftrag, versuch)]


@pytest.fixture
def m1():
    return M1


@pytest.fixture
def m2():
    return M2


@pytest.fixture
def m3():
    return M3


class Folge:
    """Wachsende Zufallsfolge für die winzigen Zufallsinstanzen der Tests (nur Tests, numpy-Zufall)."""

    def __init__(self, rng, grenze_unten, grenze_oben):
        self.rng, self.lo, self.hi, self.werte = rng, grenze_unten, grenze_oben, []

    def __getitem__(self, k):
        while len(self.werte) <= k:
            self.werte.append(int(self.rng.integers(self.lo, self.hi)))
        return self.werte[k]

    def erste(self, n):
        if n:
            self[n - 1]
        return np.array(self.werte[:n], dtype=np.int64)


def zufallsinstanz(seed: int):
    """Kleine Instanz mit vielen Gleichständen: kurze Zeiten, Ankünfte oft zugleich. Rückgabe wie eine Mini-Instanz."""
    rng = np.random.default_rng(seed)
    n = int(rng.integers(1, 14))
    ankunft = np.cumsum(rng.integers(0, 6, n)).tolist()
    groesste_dauer = int(rng.integers(2, 7))
    dauer = rng.integers(1, groesste_dauer + 1, n).tolist()
    uhr_max = int(rng.integers(max(3, groesste_dauer), 14))
    arbeitszeit = Folge(np.random.default_rng([seed, 1]), 1, uhr_max + 4)
    reparatur = Folge(np.random.default_rng([seed, 2]), 1, 6)
    zwischenspeicher = {}

    def neu(auftrag, versuch):
        if (auftrag, versuch) not in zwischenspeicher:
            zwischenspeicher[(auftrag, versuch)] = int(np.random.default_rng([seed, 3, auftrag, versuch]).integers(1, groesste_dauer + 1))
        return zwischenspeicher[(auftrag, versuch)]

    return ankunft, dauer, arbeitszeit, reparatur, neu
