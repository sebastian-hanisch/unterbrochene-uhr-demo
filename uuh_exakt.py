"""Werte ohne Simulation: Momente der Fertigstellungsdauer je Regel, ihre Existenzgrenzen, Pollaczek-Khinchine und Markov-Ketten.

Modell: Dauer S, Ausfälle nach exponentiell verteilter Arbeitszeit (Rate `b` je Arbeitsminute), Reparatur exponentiell mit Mittel `r`
Minuten, Aufträge kommen als Poisson-Strom mit Rate `lam` je Minute. Die Fertigstellungsdauer C ist die Zeit vom ersten Beginn eines
Auftrags bis zu seinem Ende. Alle Zeiten in Minuten.

Alle Momente lassen sich durch T(j, t) = E[S^j e^(tS)] ausdrücken:

* fortsetzen: C = S + Summe der Reparaturen, ihre Zahl ist gegeben S Poisson-verteilt mit Mittel bS.
* neu ziehen: Fehlversuche mit Erfolgswahrscheinlichkeit p = E[e^(-bS)], dann ein gelingender Versuch.
* gleiche Dauer: gegeben S = s ist E[C | s] = (e^(bs) - 1)(1/b + r). Über S gemittelt braucht E[C^k] deshalb E[e^(kbS)] < unendlich.
"""

import math
from dataclasses import dataclass

import numpy as np

from uuh_regeln import FORTSETZEN, GLEICH, NEU

T0 = 2.0                     # mittlere Dauer in Minuten
UNENDLICH = math.inf

# Gamma-Verteilungen: Form und Rate (exponentiell: Form 1; Erlang-4: Form 4, je Teil 0,5 min).
_GAMMA = {"exp": (1, 1.0 / T0), "erlang": (4, 4.0 / T0)}
_UNI = (1.0, 3.0)
_LOG_VAR = math.log(1.25)
_LOG_MITTEL = math.log(T0) - 0.5 * _LOG_VAR
_LOG_STREUUNG = math.sqrt(_LOG_VAR)

_KNOTEN, _GEWICHTE = np.polynomial.legendre.leggauss(64)
_Z = np.linspace(-14.0, 14.0, 28001)


def schwelle(art: str) -> float:
    """Die Zahl, unterhalb derer E[e^(tS)] endlich ist: unendlich bei beschränkter Dauer, die Rate bei Gamma, 0 bei lognormal."""
    if art in ("fest", "uni"):
        return UNENDLICH
    if art in _GAMMA:
        return _GAMMA[art][1]
    if art == "logn":
        return 0.0
    raise ValueError(f"unbekannte Verteilung: {art}")


def transformiert(art: str, j: int, t: float) -> float:
    """T(j, t) = E[S^j e^(tS)]; unendlich, wenn das Integral nicht existiert."""
    if t > 0 and t >= schwelle(art):
        return UNENDLICH
    if art == "fest":
        return T0 ** j * math.exp(t * T0)
    if art == "uni":
        a, e = _UNI
        s = 0.5 * (a + e) + 0.5 * (e - a) * _KNOTEN
        return float(0.5 * np.sum(_GEWICHTE * s ** j * np.exp(t * s)))
    if art in _GAMMA:
        form, rate = _GAMMA[art]
        wert = rate ** form / (rate - t) ** (form + j)
        for i in range(j):
            wert *= form + i
        return wert
    if art == "logn":
        s = np.exp(_LOG_MITTEL + _LOG_STREUUNG * _Z)
        dichte = np.exp(-0.5 * _Z ** 2) / math.sqrt(2.0 * math.pi)
        return float(np.sum(s ** j * np.exp(t * s) * dichte) * (_Z[1] - _Z[0]))
    raise ValueError(f"unbekannte Verteilung: {art}")


def momente_fortsetzen(art: str, b: float, r: float):
    """(E[C], E[C^2]) beim Fortsetzen: Gegeben S hat die Summe der Reparaturen Mittel bSr und Varianz bS * 2r^2."""
    es, es2 = transformiert(art, 1, 0.0), transformiert(art, 2, 0.0)
    strecke = 1.0 + b * r
    return es * strecke, es2 * strecke ** 2 + es * b * 2.0 * r ** 2


def momente_neu_ziehen(art: str, b: float, r: float):
    """(E[C], E[C^2]) beim Neuziehen: geometrisch viele Fehlversuche (je abgebrochene Arbeit plus Reparatur), dann ein gelingender."""
    p = transformiert(art, 0, -b)                                   # P(ein Versuch gelingt)
    q = 1.0 - p
    se1, se2 = transformiert(art, 1, -b), transformiert(art, 2, -b)  # E[S e^(-bS)], E[S^2 e^(-bS)]
    u1 = q / b - se1                                                # E[U; U < S] mit U ~ Exp(b)
    u2 = 2.0 * q / b ** 2 - se2 - 2.0 * se1 / b                     # E[U^2; U < S]
    # Ein Fehlversuch: X = U + R, gegeben U < S
    x1 = u1 / q + r
    x2 = u2 / q + 2.0 * r * u1 / q + 2.0 * r ** 2
    y1, y2 = se1 / p, se2 / p                                       # gelingender Versuch: S, gegeben S <= U
    anzahl, anzahl2 = q / p, q / p ** 2                             # Mittel und Varianz der geometrischen Zahl der Fehlversuche
    mittel = anzahl * x1 + y1
    varianz = anzahl * (x2 - x1 ** 2) + anzahl2 * x1 ** 2 + (y2 - y1 ** 2)
    return mittel, varianz + mittel ** 2


def momente_gleiche_dauer(art: str, b: float, r: float):
    """(E[C], E[C^2]) bei gleicher Dauer; unendlich, wo E[e^(bS)] bzw. E[e^(2bS)] nicht existiert."""
    k = 1.0 / b + r
    t1 = transformiert(art, 0, b)
    if math.isinf(t1):
        return UNENDLICH, UNENDLICH
    m1 = (t1 - 1.0) * k
    t2 = transformiert(art, 0, 2.0 * b)
    if math.isinf(t2):
        return m1, UNENDLICH
    m2 = (2.0 * (t1 - 1.0) * (1.0 / b ** 2 + r / b + r ** 2)
          + 2.0 * k ** 2 * (t2 - 2.0 * t1 + 1.0)
          - 2.0 * k * transformiert(art, 1, b))
    return m1, m2


MOMENTE = {FORTSETZEN: momente_fortsetzen, NEU: momente_neu_ziehen, GLEICH: momente_gleiche_dauer}


def momentordnung(art: str, regel: str, b: float) -> float:
    """Höchste Ordnung k, bis zu der E[C^k] endlich ist (unendlich: alle). Nur bei gleicher Dauer ist sie begrenzt: E[C^k] braucht
    E[e^(kbS)] < unendlich. Beim Fortsetzen und Neuziehen hat C alle Momente, weil S in allen fünf Verteilungen alle Momente hat."""
    if regel != GLEICH:
        return UNENDLICH
    t = schwelle(art)
    if math.isinf(t):
        return UNENDLICH
    k = 0
    while (k + 1) * b < t * (1.0 - 1e-12):
        k += 1
    return k


@dataclass(frozen=True)
class Zelle:
    """Exakter Wert einer Regel. status: 'ok', 'ueberlastet' (Auslastung >= 100 %) oder 'unendlich' (kein endliches Mittel).
    `momente` ist die Momentordnung von C."""

    status: str
    auslastung: float              # lam * E[C]
    warten: float                  # mittlere Wartezeit bis zum ersten Beginn
    durchlauf: float               # mittlere Durchlaufzeit (Warten plus Fertigstellungsdauer)
    ec: float
    ec2: float
    momente: float = UNENDLICH

    @property
    def standardfehler_sinnvoll(self) -> bool:
        """Das Mittel eines langen Laufs hat nur dann die übliche Streuung der Größenordnung 1/Wurzel(n), wenn E[C^4] endlich ist."""
        return self.status == "ok" and self.momente >= 4


def durchlauf_pk(lam: float, m1: float, m2: float, momente: float = UNENDLICH) -> Zelle:
    """Pollaczek-Khinchine mit der Fertigstellungsdauer: Wartezeit lam E[C^2] / (2 (1 - lam E[C])), nur für lam E[C] < 1."""
    rho = lam * m1
    if math.isinf(m1):
        return Zelle("unendlich", UNENDLICH, UNENDLICH, UNENDLICH, m1, m2, momente)
    if rho >= 1.0 - 1e-12:
        return Zelle("ueberlastet", rho, UNENDLICH, UNENDLICH, m1, m2, momente)
    if math.isinf(m2):
        return Zelle("unendlich", rho, UNENDLICH, UNENDLICH, m1, m2, momente)
    warten = lam * m2 / (2.0 * (1.0 - rho))
    return Zelle("ok", rho, warten, warten + m1, m1, m2, momente)


def zelle(art: str, regel: str, b: float, r: float, lam: float) -> Zelle:
    m1, m2 = MOMENTE[regel](art, b, r)
    return durchlauf_pk(lam, m1, m2, momentordnung(art, regel, b))


def ausfallrate(verfuegbarkeit: float, reparatur: float) -> float:
    """Ausfälle je Minute Arbeit: Mit mittlerer Arbeitszeit 1/b und Reparatur r ist die Verfügbarkeit 1 / (1 + b r)."""
    return (1.0 / verfuegbarkeit - 1.0) / reparatur


def ankunftsrate(last: float, verfuegbarkeit: float) -> float:
    """Aufträge je Minute; `last` ist die Auslastung bezogen auf die Leistung beim Fortsetzen (verfuegbarkeit / 2 min je Minute)."""
    return last * verfuegbarkeit / T0


def warten_abkuerzung(art: str, verfuegbarkeit: float, lam: float) -> Zelle:
    """Die Abkürzung: keine Ausfälle, dafür jede Dauer durch die Verfügbarkeit geteilt (M/G/1 mit S / A)."""
    es, es2 = transformiert(art, 1, 0.0), transformiert(art, 2, 0.0)
    return durchlauf_pk(lam, es / verfuegbarkeit, es2 / verfuegbarkeit ** 2)


# ---------------------------------------------------------------------- Ausfalluhr nach Kalenderzeit (exponentielle Dauer, Fortsetzen)


def zusatz_kalenderuhr(b: float, r: float) -> float:
    """Um so viel Minuten ist die mittlere Durchlaufzeit mit Kalenderuhr länger als mit Arbeitszeituhr, bei gleichem b und r:
    b r^2 / (1 + b r) = r (1 - A). Folgt aus M/G/1 mit besonderer erster Bedienung: Wer einen leeren Kran trifft, findet ihn mit
    Wahrscheinlichkeit b / (lam + b + 1/r) in Reparatur."""
    return b * r ** 2 / (1.0 + b * r)


def kette_kalenderuhr(lam: float, rate: float, b: float, r: float, kalender: bool) -> float:
    """Mittlere Durchlaufzeit bei exponentieller Dauer (Rate `rate`) und Fortsetzen aus der Markov-Kette über (Zahl im System,
    Kran läuft oder wird repariert), gelöst matrixgeometrisch. Mit `kalender` fällt auch der leere Kran aus."""
    g = 1.0 / r
    hoch = lam * np.eye(2)                                         # Phase 0 = läuft, 1 = Reparatur
    runter = np.array([[rate, 0.0], [0.0, 0.0]])
    lokal = np.array([[-(lam + rate + b), b], [g, -(lam + g)]])
    leer_b = b if kalender else 0.0
    rand = np.array([[-(lam + leer_b), leer_b], [g, -(lam + g)]])
    inv = np.linalg.inv(lokal)
    rm = np.zeros((2, 2))
    for _ in range(1_000_000):
        neu = -(hoch + rm @ rm @ runter) @ inv
        fertig = np.max(np.abs(neu - rm)) < 1e-15
        rm = neu
        if fertig:
            break
    eins = np.eye(2)
    rest = np.linalg.inv(eins - rm)
    block = np.block([[rand, hoch], [runter, lokal + rm @ runter]])
    norm = np.concatenate([np.ones(2), rest @ np.ones(2)])
    system = np.vstack([block.T, norm])
    ziel = np.zeros(len(norm) + 1)
    ziel[-1] = 1.0
    verteilung = np.linalg.lstsq(system, ziel, rcond=None)[0]
    anzahl = verteilung[2:] @ rest @ rest @ np.ones(2)
    return float(anzahl / lam)


def zustaende_zwei_stationen(plaetze: int) -> list:
    """Zustände (Aufträge hinter Station 1, Station 1 läuft, Station 2 läuft)."""
    return [(n, u1, u2) for n in range(plaetze + 1) for u1 in (0, 1) for u2 in (0, 1)]


def kette_zwei_stationen(dauer: float, b: float, r: float, plaetze: int, kalender: bool) -> float:
    """Durchsatz je Stunde zweier Stationen hintereinander, exponentielle Dauer, Fortsetzen. Station 1 hat immer Arbeit und arbeitet nur,
    solange hinter ihr ein Platz frei ist; die `plaetze` zählen den Platz an Station 2 mit."""
    if plaetze < 1:
        raise ValueError("mindestens ein Platz")
    mu, g = 1.0 / dauer, 1.0 / r
    zustaende = zustaende_zwei_stationen(plaetze)
    nummer = {z: i for i, z in enumerate(zustaende)}
    q = np.zeros((len(zustaende), len(zustaende)))
    for (n, u1, u2), i in nummer.items():
        arbeitet1, arbeitet2 = bool(u1) and n < plaetze, bool(u2) and n > 0
        wege = []
        if arbeitet1:
            wege.append(((n + 1, u1, u2), mu))
        if arbeitet2:
            wege.append(((n - 1, u1, u2), mu))
        if u1 and (kalender or arbeitet1):
            wege.append(((n, 0, u2), b))
        if u2 and (kalender or arbeitet2):
            wege.append(((n, u1, 0), b))
        if not u1:
            wege.append(((n, 1, u2), g))
        if not u2:
            wege.append(((n, u1, 1), g))
        for ziel, ratenwert in wege:
            q[i, nummer[ziel]] += ratenwert
            q[i, i] -= ratenwert
    # Gleichgewicht auf den vom Start (beide laufen, nichts dazwischen) erreichbaren Zuständen
    gesehen, offen = set(), [nummer[(0, 1, 1)]]
    while offen:
        i = offen.pop()
        if i in gesehen:
            continue
        gesehen.add(i)
        offen.extend(int(j) for j in np.nonzero(q[i] > 0)[0])
    behalten = sorted(gesehen)
    system = np.vstack([q[np.ix_(behalten, behalten)].T, np.ones(len(behalten))])
    ziel = np.zeros(len(behalten) + 1)
    ziel[-1] = 1.0
    verteilung = np.linalg.lstsq(system, ziel, rcond=None)[0]
    fluss = sum(mu * p for p, i in zip(verteilung, behalten) if zustaende[i][2] and zustaende[i][0] > 0)
    return float(fluss * 60.0)


# ---------------------------------------------------------------------- lognormale Dauer mit Kappgrenze


def _log_teilerwartung(j: int, t: float, kappe: float, punkte: int = 200_001) -> float:
    """ln E[S^j e^(tS); S <= kappe] für lognormales S, im Logarithmus summiert (Trapezregel in der Normalvariablen)."""
    z_ende = (math.log(kappe) - _LOG_MITTEL) / _LOG_STREUUNG
    z = np.linspace(-14.0, z_ende, punkte)
    s = np.exp(_LOG_MITTEL + _LOG_STREUUNG * z)
    logf = t * s + j * np.log(s) - 0.5 * z ** 2 - 0.5 * math.log(2.0 * math.pi)
    logf[0] -= math.log(2.0)
    logf[-1] -= math.log(2.0)
    spitze = float(np.max(logf))
    return spitze + math.log(float(np.sum(np.exp(logf - spitze)))) + math.log(z[1] - z[0])


def lognormal_log10_ueber(kappe: float) -> float:
    """Zehnerlogarithmus von P(S > kappe) für die lognormale Dauer."""
    z = (math.log(kappe) - _LOG_MITTEL) / _LOG_STREUUNG
    return math.log10(0.5 * math.erfc(z / math.sqrt(2.0)))


def lognormal_gekappt(b: float, r: float, lam: float, kappe: float) -> dict:
    """Gleiche Dauer, wenn die Dauer höchstens `kappe` Minuten ist (lognormal, bedingt auf S <= kappe). Das ist ein ANDERES Modell als
    die unbeschränkte Verteilung: Dort ist E[C] unendlich, hier ist alles endlich und hängt an der Kappgrenze."""
    masse = 1.0 - 10.0 ** lognormal_log10_ueber(kappe)
    log_masse = math.log(masse)
    log_e1 = _log_teilerwartung(0, b, kappe) - log_masse           # ln E[e^(bS) | S <= kappe]
    log_e2 = _log_teilerwartung(0, 2.0 * b, kappe) - log_masse
    log_se = _log_teilerwartung(1, b, kappe) - log_masse
    k = 1.0 / b + r
    grenze = 600.0                                                  # darüber passt e^x nicht mehr sicher in eine Gleitkommazahl
    e1 = math.exp(log_e1) if log_e1 < grenze else UNENDLICH
    ec = (e1 - 1.0) * k
    if log_e2 < grenze and log_e1 < grenze:
        e2 = math.exp(log_e2)
        ec2 = (2.0 * (e1 - 1.0) * (1.0 / b ** 2 + r / b + r ** 2) + 2.0 * k ** 2 * (e2 - 2.0 * e1 + 1.0)
               - 2.0 * k * math.exp(log_se))
    else:
        ec2 = UNENDLICH                                             # zu groß für eine Gleitkommazahl, nicht unendlich
    z = durchlauf_pk(lam, ec, ec2)
    return {"kappe": float(kappe), "log10_ueber": lognormal_log10_ueber(kappe), "ln_e_ebs": log_e1, "ec": ec, "zelle": z,
            "zu_gross": not math.isfinite(ec2)}
