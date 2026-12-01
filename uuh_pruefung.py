"""Welcher Test findet welche Verwechslung? Ein Prüfverfahren, wie man es mit zwei Simulationsläufen machen kann.

Je Lauf werden die Durchlaufzeiten der gezählten Aufträge in 20 Stapel geteilt (Stapelmittel). Ein Unterschied gilt als
nachgewiesen, wenn der Abstand der beiden Mittel größer ist als zwei Standardfehler:

* ungepaart: die beiden Läufe haben unabhängige Aufträge und Ausfälle; der Standardfehler kommt aus beiden Läufen getrennt.
* gepaart: beide Läufe haben dieselben Aufträge und Ausfälle (gleicher Zufalls-Seed); der Standardfehler kommt aus den
  Unterschieden der Stapelmittel.

Dass das Prüfverfahren selbst auch falsch meldet, misst die Kontrolle: dieselbe Regel gegen sich selbst mit unabhängigen Läufen.
"""

import math

import numpy as np

import uuh_constants as C
import uuh_exakt as X
import uuh_simulation as S
import uuh_zufall as Z
from uuh_regeln import REGELN


def stapelmittel(x: np.ndarray, k: int = C.STAPEL) -> np.ndarray:
    """k gleich lange Stapel in Auftragsreihenfolge (ein Rest am Ende fällt weg), je Stapel das Mittel."""
    m = len(x) // k
    if m < 1:
        raise ValueError("weniger Werte als Stapel")
    return np.asarray(x[: m * k], dtype=np.float64).reshape(k, m).mean(axis=1)


def trennt_ungepaart(a: np.ndarray, b: np.ndarray, schranke: float = C.SCHRANKE_SE) -> bool:
    """a, b: Stapelmittel zweier unabhängiger Läufe."""
    se = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return bool(abs(a.mean() - b.mean()) > schranke * se)


def trennt_gepaart(a: np.ndarray, b: np.ndarray, schranke: float = C.SCHRANKE_SE) -> bool:
    """a, b: Stapelmittel zweier Läufe mit denselben Aufträgen; geprüft wird das Mittel der Unterschiede."""
    d = a - b
    se = d.std(ddof=1) / math.sqrt(len(d))
    return bool(abs(d.mean()) > schranke * se)


def durchlaufzeiten(art: str, regel: str, seed: int, n_gesamt: int, verfuegbarkeit: float = C.DEFAULT_VERF / 100,
                    reparatur: float = C.DEFAULT_REPARATUR, last: float = C.DEFAULT_LAST / 100) -> np.ndarray:
    """Durchlaufzeit je Auftrag in Minuten für die ersten n_gesamt Aufträge (Kranwerte, wenn nichts anderes angegeben ist)."""
    b = X.ausfallrate(verfuegbarkeit, reparatur)
    auf = Z.Auftraege(art, X.ankunftsrate(last, verfuegbarkeit), n_gesamt, seed)
    arbeit, rep = Z.uhren_des_krans(seed, b, reparatur)
    e = S.rechne_stoerungsweise(auf.ankunft, auf.dauer, arbeit, rep, regel, auf.neue_dauer)
    return (e.ende - auf.ankunft) / Z.TICKS_JE_MINUTE


def ausschnitt_gezaehlt(x: np.ndarray, n: int) -> np.ndarray:
    """Die n gezählten Werte eines Laufs der Länge n: nach n // 10 Aufträgen Vorlauf."""
    return x[n // C.VORLAUF_ANTEIL: n // C.VORLAUF_ANTEIL + n]


def stapel_eines_seeds(art: str, seed: int, laengen=C.PRUEF_LAENGEN) -> dict:
    """{(regel, n): Stapelmittel}. Kürzere Läufe sind der Anfang des längsten Laufs mit demselben Zufalls-Seed."""
    groesste = max(laengen)
    gesamt = groesste + groesste // C.VORLAUF_ANTEIL
    heraus = {}
    for regel in REGELN:
        x = durchlaufzeiten(art, regel, seed, gesamt)
        for n in laengen:
            heraus[(regel, n)] = stapelmittel(ausschnitt_gezaehlt(x, n))
    return heraus


def urteile_einer_wiederholung(art: str, seed_a: int, seed_b: int, laengen=C.PRUEF_LAENGEN) -> dict:
    """Alle Prüfurteile einer Wiederholung: {Schlüssel: True, wenn ein Unterschied gemeldet wird}.
    Gepaart: beide Regeln mit seed_a. Ungepaart: die erste Regel mit seed_a, die zweite mit seed_b. Kontrolle: dieselbe Regel
    mit seed_a gegen seed_b."""
    a, b = stapel_eines_seeds(art, seed_a, laengen), stapel_eines_seeds(art, seed_b, laengen)
    urteile = {}
    for n in laengen:
        for p, q in C.PRUEF_PAARE:
            urteile[f"{p}-{q}|{n}|gepaart"] = trennt_gepaart(a[(p, n)], a[(q, n)])
            urteile[f"{p}-{q}|{n}|ungepaart"] = trennt_ungepaart(a[(p, n)], b[(q, n)])
        for regel in REGELN:
            urteile[f"kontrolle-{regel}|{n}"] = trennt_ungepaart(a[(regel, n)], b[(regel, n)])
    return urteile
