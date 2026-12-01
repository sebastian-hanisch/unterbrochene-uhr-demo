"""Zwei Rechenwege für den Kran mit Ausfällen.

1. **Ereignisliste** (`simuliere`): je Ereignisart ein Handler. Vorrangregel: (Zeit, Rang, laufende Nummer) mit Rang 0 Fertig, 1 Ausfall,
   2 Reparaturende, 3 Ankunft. Ist die Restarbeit gleich der Zeit bis zum Ausfall, wird der Auftrag deshalb fertig, und der Ausfall
   trifft den nächsten Auftrag in dem Augenblick, in dem er beginnt. Sie schreibt auf Wunsch die Zeitstreifen mit.
2. **Störungsweise Rechnung** (`rechne_stoerungsweise`, nur Ausfalluhr nach Arbeitszeit): ohne Ereignisliste; erst die Zeit jedes Auftrags
   von seinem ersten Beginn bis zum Ende (nur an den Ausfällen wird einzeln gerechnet), dann die Lindley-Rekursion. Für die vielen Läufe
   der Demo; dass beide Wege Auftrag für Auftrag dasselbe liefern, prüfen die Tests.

Alle Zeiten in ganzen Ticks. Eine Station, Warteschlange der Reihe nach, ein ausgefallener Kran behält seinen Auftrag.
"""

from bisect import bisect_right
from collections import deque
from dataclasses import dataclass, field
from itertools import accumulate

import numpy as np

from uuh_regeln import ARBEITET, ARBEITSZEIT, FORTSETZEN, FREI, GLEICH, NEU, REGELN, REPARIERT, restarbeit_nach_ausfall, uhr_laeuft

RANG_FERTIG, RANG_AUSFALL, RANG_REPARATUR, RANG_ANKUNFT = 0, 1, 2, 3


@dataclass
class Ergebnis:
    """Je Auftrag erster Beginn, Ende, Zahl der Versuche (1 + Zahl der Ausfälle an diesem Auftrag) und verlorene Arbeit in Ticks."""

    beginn: np.ndarray
    ende: np.ndarray
    versuche: np.ndarray
    verloren: np.ndarray
    ausfaelle: int
    segmente: list = field(default_factory=list)      # nur mit protokoll: dicts von, bis, art, auftrag, versuch, ausfall


@dataclass
class Kran:
    bis_ausfall: int
    zustand: str = FREI
    auftrag: int = -1
    dauer: int = 0
    rest: int = 0
    versuch: int = 0
    jetzt: int = 0
    reparatur_ende: int = 0
    ausfaelle: int = 0
    teil_von: int = 0


class _Lauf:
    """Eingaben und Ergebnisfelder eines Laufs der Ereignisliste."""

    def __init__(self, ankunft, dauer, arbeitszeit, reparatur, neue_dauer, regel, art, protokoll):
        self.ankunft, self.dauer = list(map(int, ankunft)), list(map(int, dauer))
        n = len(self.ankunft)
        self.n, self.arbeitszeit, self.reparatur, self.neue_dauer = n, arbeitszeit, reparatur, neue_dauer
        self.regel, self.art, self.protokoll = regel, art, protokoll
        self.beginn, self.ende = [-1] * n, [-1] * n
        self.versuche, self.verloren = [0] * n, [0] * n
        self.schlange = deque()
        self.naechster = 0                              # nächster Auftrag, der noch nicht angekommen ist
        self.fertig = 0
        self.segmente = []


def _teil_ende(lauf: _Lauf, kran: Kran, verloren: bool):
    """Schließt den laufenden Arbeitsabschnitt für den Zeitstreifen ab. Bei verlorener Arbeit werden auch frühere Abschnitte desselben
    Versuchs als verloren markiert."""
    if not lauf.protokoll:
        return
    if kran.jetzt > kran.teil_von:
        lauf.segmente.append({"von": kran.teil_von, "bis": kran.jetzt, "art": "arbeit", "auftrag": kran.auftrag, "versuch": kran.versuch,
                              "ausfall": None})
    if verloren:
        for s in reversed(lauf.segmente):
            if s["art"] == "reparatur":
                continue
            if s["auftrag"] != kran.auftrag or s["versuch"] != kran.versuch:
                break
            s["art"] = "verloren"


def beginne_naechsten(lauf: _Lauf, kran: Kran):
    """Ist der Kran frei und wartet jemand, beginnt der vorderste Auftrag mit seiner ersten Dauer."""
    if kran.zustand != FREI or not lauf.schlange:
        return
    j = lauf.schlange.popleft()
    kran.zustand, kran.auftrag, kran.versuch = ARBEITET, j, 1
    kran.dauer = kran.rest = lauf.dauer[j]
    kran.teil_von = kran.jetzt
    lauf.beginn[j] = kran.jetzt
    lauf.versuche[j] = 1


def bei_ankunft(lauf: _Lauf, kran: Kran):
    """Der nächste Auftrag kommt an und stellt sich hinten an."""
    lauf.schlange.append(lauf.naechster)
    lauf.naechster += 1
    beginne_naechsten(lauf, kran)


def bei_fertig(lauf: _Lauf, kran: Kran):
    """Die Restarbeit ist 0: Der Auftrag geht, der Kran nimmt den nächsten."""
    _teil_ende(lauf, kran, False)
    lauf.ende[kran.auftrag] = kran.jetzt
    lauf.fertig += 1
    kran.zustand, kran.auftrag = FREI, -1
    beginne_naechsten(lauf, kran)


def bei_ausfall(lauf: _Lauf, kran: Kran):
    """Der Kran fällt aus. Arbeitet er, legt die Regel fest, was mit dem Auftrag geschieht; die Reparatur beginnt sofort."""
    k = kran.ausfaelle
    reparatur = lauf.reparatur[k]
    kran.ausfaelle = k + 1
    kran.bis_ausfall = lauf.arbeitszeit[k + 1]
    j = kran.auftrag
    if j >= 0:
        geleistet = kran.dauer - kran.rest
        dauer, rest, verloren = restarbeit_nach_ausfall(lauf.regel, kran.dauer, kran.rest,
                                                        lambda: lauf.neue_dauer(j, kran.versuch + 1))
        _teil_ende(lauf, kran, lauf.regel != FORTSETZEN and geleistet > 0)
        kran.dauer, kran.rest = dauer, rest
        kran.versuch += 1
        lauf.versuche[j] += 1
        lauf.verloren[j] += verloren
    if lauf.protokoll:
        lauf.segmente.append({"von": kran.jetzt, "bis": kran.jetzt + reparatur, "art": "reparatur", "auftrag": j, "versuch": kran.versuch,
                              "ausfall": k + 1})
    kran.zustand = REPARIERT
    kran.reparatur_ende = kran.jetzt + reparatur


def bei_reparaturende(lauf: _Lauf, kran: Kran):
    """Der Kran läuft wieder. Hat er einen Auftrag, arbeitet er an diesem weiter, sonst nimmt er den nächsten wartenden."""
    if kran.auftrag >= 0:
        kran.zustand = ARBEITET
        kran.teil_von = kran.jetzt
    else:
        kran.zustand = FREI
        beginne_naechsten(lauf, kran)


HANDLER = {RANG_FERTIG: bei_fertig, RANG_AUSFALL: bei_ausfall, RANG_REPARATUR: bei_reparaturende, RANG_ANKUNFT: bei_ankunft}


def naechstes_ereignis(lauf: _Lauf, kran: Kran):
    """Das nächste Ereignis als (Zeit, Rang, laufende Nummer): kleinste Zeit, bei gleicher Zeit der kleinere Rang."""
    kandidaten = []
    if lauf.naechster < lauf.n:
        kandidaten.append((lauf.ankunft[lauf.naechster], RANG_ANKUNFT, lauf.naechster))
    if kran.zustand == ARBEITET:
        kandidaten.append((kran.jetzt + kran.rest, RANG_FERTIG, kran.auftrag))
    if kran.zustand == REPARIERT:
        kandidaten.append((kran.reparatur_ende, RANG_REPARATUR, kran.ausfaelle))
    if uhr_laeuft(lauf.art, kran.zustand):
        kandidaten.append((kran.jetzt + kran.bis_ausfall, RANG_AUSFALL, kran.ausfaelle))
    return min(kandidaten)


def vorruecken(lauf: _Lauf, kran: Kran, zeit: int):
    """Stellt die Uhr auf `zeit` und zieht die vergangene Zeit von Restarbeit und Ausfalluhr ab, soweit diese laufen."""
    vergangen = zeit - kran.jetzt
    if kran.zustand == ARBEITET:
        kran.rest -= vergangen
    if uhr_laeuft(lauf.art, kran.zustand):
        kran.bis_ausfall -= vergangen
    kran.jetzt = zeit


def simuliere(ankunft, dauer, arbeitszeit, reparatur, regel: str, neue_dauer=None, art: str = ARBEITSZEIT,
              protokoll: bool = False) -> Ergebnis:
    """Ereignisliste, bis alle Aufträge fertig sind. `arbeitszeit[n]` und `reparatur[n]` (n ab 0) sind Folgen in Ticks,
    `neue_dauer(auftrag, versuch)` liefert die neu gezogene Dauer (nur für die Regel „neu“)."""
    if regel not in REGELN:
        raise ValueError(f"unbekannte Regel: {regel}")
    lauf = _Lauf(ankunft, dauer, arbeitszeit, reparatur, neue_dauer, regel, art, protokoll)
    kran = Kran(bis_ausfall=arbeitszeit[0])
    while lauf.fertig < lauf.n:
        zeit, rang, _ = naechstes_ereignis(lauf, kran)
        vorruecken(lauf, kran, zeit)
        HANDLER[rang](lauf, kran)
    return Ergebnis(np.array(lauf.beginn, dtype=np.int64), np.array(lauf.ende, dtype=np.int64),
                    np.array(lauf.versuche, dtype=np.int64), np.array(lauf.verloren, dtype=np.int64), kran.ausfaelle, lauf.segmente)


# ---------------------------------------------------------------------- störungsweise Rechnung (Ausfalluhr nach Arbeitszeit)


def lindley(ankunft: np.ndarray, belegung: np.ndarray):
    """Eine Station der Reihe nach: Beginn = max(Ankunft, Ende davor), Ende = Beginn + Belegung. Ganzzahlig und ohne Schleife."""
    summe = np.cumsum(belegung)
    ende = summe + np.maximum.accumulate(ankunft - (summe - belegung))
    return ende - belegung, ende


def belegung_fortsetzen(dauer: np.ndarray, arbeitszeit, reparatur):
    """Fortsetzen: Der n-te Ausfall liegt bei der aufsummierten Arbeitszeit; er trifft den Auftrag, dessen Arbeitsabschnitt [vorher, nachher)
    diese Stelle enthält, und verlängert dessen Belegung um die n-te Reparatur. Rückgabe (Belegung, Versuche, verlorene Arbeit, Ausfälle)."""
    arbeit = np.cumsum(dauer)
    gesamt = int(arbeit[-1])
    anzahl = 1024
    while True:
        folge = arbeitszeit.erste(anzahl) if hasattr(arbeitszeit, "erste") else np.array(arbeitszeit, dtype=np.int64)
        stellen = np.cumsum(folge)
        if stellen[-1] >= gesamt or not hasattr(arbeitszeit, "erste"):
            break
        anzahl *= 2
    stellen = stellen[stellen < gesamt]
    m = len(stellen)
    getroffen = np.searchsorted(arbeit, stellen, side="right")
    reps = reparatur.erste(m) if hasattr(reparatur, "erste") else np.array(reparatur[:m], dtype=np.int64)
    zusatz = np.zeros(len(dauer), dtype=np.int64)
    np.add.at(zusatz, getroffen, reps)
    versuche = 1 + np.bincount(getroffen, minlength=len(dauer)).astype(np.int64)
    return dauer + zusatz, versuche, np.zeros(len(dauer), dtype=np.int64), m


def belegung_neubeginn(dauer: np.ndarray, arbeitszeit, reparatur, regel: str, neue_dauer):
    """Neu ziehen und gleiche Dauer: Von Ausfall zu Ausfall. Aufträge, die in die verbleibende Arbeitszeit passen, brauchen genau ihre
    Dauer (gefunden mit einer Binärsuche in der aufsummierten Dauer); nur am getroffenen Auftrag wird Versuch für Versuch gerechnet."""
    if regel not in (NEU, GLEICH):
        raise ValueError(f"nur für Regeln mit Neubeginn: {regel}")
    erste = dauer.tolist()
    n = len(erste)
    summe = list(accumulate(erste))
    belegung, versuche, verloren = list(erste), [1] * n, [0] * n
    k = 0                      # Nummer des nächsten Ausfalls
    uhr = arbeitszeit[0]       # Arbeitszeit bis zu ihm
    i = 0                      # nächster Auftrag, der frisch beginnt
    while i < n:
        davor = summe[i - 1] if i else 0
        j = bisect_right(summe, davor + uhr, lo=i)      # erster Auftrag, der nicht mehr ganz passt
        if j >= n:
            break
        geleistet = uhr - ((summe[j - 1] if j else 0) - davor)
        d = erste[j]
        extra = verlust = 0
        v = 1
        while True:
            extra += geleistet + reparatur[k]
            verlust += geleistet
            k += 1
            uhr = arbeitszeit[k]
            v += 1
            if regel == NEU:
                d = neue_dauer(j, v)
            if d <= uhr:                                # passt (bei Gleichheit wird der Auftrag fertig)
                uhr -= d
                break
            geleistet = uhr
        belegung[j], versuche[j], verloren[j] = extra + d, v, verlust
        i = j + 1
    return (np.array(belegung, dtype=np.int64), np.array(versuche, dtype=np.int64), np.array(verloren, dtype=np.int64), k)


def rechne_stoerungsweise(ankunft: np.ndarray, dauer: np.ndarray, arbeitszeit, reparatur, regel: str, neue_dauer=None) -> Ergebnis:
    """Beginn, Ende, Versuche und verlorene Arbeit je Auftrag ohne Ereignisliste (nur Ausfalluhr nach Arbeitszeit)."""
    ankunft, dauer = np.asarray(ankunft, dtype=np.int64), np.asarray(dauer, dtype=np.int64)
    if regel == FORTSETZEN:
        belegung, versuche, verloren, ausfaelle = belegung_fortsetzen(dauer, arbeitszeit, reparatur)
    else:
        belegung, versuche, verloren, ausfaelle = belegung_neubeginn(dauer, arbeitszeit, reparatur, regel, neue_dauer)
    beginn, ende = lindley(ankunft, belegung)
    return Ergebnis(beginn, ende, versuche, verloren, ausfaelle)
