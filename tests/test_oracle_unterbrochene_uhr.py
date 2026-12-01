"""Orakel: die Größen gegen ihre Definition aus den Annahmen, auf anderen Rechenwegen.

1. Ein Simulator, der die Annahmen Tick für Tick nachspielt (ohne Ereignisliste, ohne die Regelfunktion der Demo), gegen beide Rechenwege
   der Demo, beide Ausfalluhren und die Zeitstreifen.
2. Momente der Fertigstellungsdauer aus der Laplace-Transformierten, die direkt aus „entweder gelingt der Versuch oder er endet mit
   Ausfall und Reparatur und alles beginnt neu“ folgt, abgeleitet auf einem Kreis in der komplexen Ebene, gemittelt mit scipy.
3. Pollaczek-Chintschin gegen eine eigene Warteschlangen-Simulation (numpy-Zufall, Zeiten in Minuten).
4. Kalenderuhr und zwei Stationen gegen eigene Simulationen; Kappgrenzen gegen scipy-Integrale.
"""

import math

import numpy as np
import pytest

import uuh_evaluation as E
import uuh_exakt as X
import uuh_simulation as S
from conftest import zufallsinstanz
from uuh_regeln import REGELN

scipy_integrate = pytest.importorskip("scipy.integrate")
stats = pytest.importorskip("scipy.stats")
optimize = pytest.importorskip("scipy.optimize")

# ---------------------------------------------------------------------- 1. Tick für Tick


def tickweise(ankunft, dauer, arbeitszeit, reparatur, neu, regel, uhr):
    """Jede Zeiteinheit einzeln. Bei jedem Tick: erst alles, was in diesem Augenblick passiert (immer das erste Zutreffende in der
    Reihenfolge fertig, Ausfall, Reparaturende, Ankunft, bis nichts mehr zutrifft), dann vergeht eine Zeiteinheit."""
    n = len(ankunft)
    beginn, ende, versuche, verloren = [None] * n, [None] * n, [0] * n, [0] * n
    arbeit_je_auftrag = [[] for _ in range(n)]          # je Auftrag geleistete Ticks je Versuch
    schlange, kommt = [], 0
    auftrag, soll, geleistet = None, 0, 0               # aktueller Auftrag, Länge des Versuchs, im Versuch geleistet
    bis_ausfall, ausfaelle, reparatur_rest = arbeitszeit[0], 0, 0
    jetzt = 0

    def nimm():
        nonlocal auftrag, soll, geleistet
        if auftrag is None and reparatur_rest == 0 and schlange:
            auftrag = schlange.pop(0)
            soll, geleistet = dauer[auftrag], 0
            beginn[auftrag], versuche[auftrag] = jetzt, 1
            arbeit_je_auftrag[auftrag].append(0)

    in_reparatur = False
    while any(e is None for e in ende):
        while True:
            if auftrag is not None and not in_reparatur and geleistet == soll:
                ende[auftrag] = jetzt
                auftrag = None
                nimm()
            elif not in_reparatur and bis_ausfall == 0 and (auftrag is not None or uhr == "kalender"):
                reparatur_rest = reparatur[ausfaelle]
                ausfaelle += 1
                bis_ausfall = arbeitszeit[ausfaelle]
                in_reparatur = True
                if auftrag is not None:
                    versuche[auftrag] += 1
                    arbeit_je_auftrag[auftrag].append(0)
                    if regel != "fortsetzen":
                        verloren[auftrag] += geleistet
                        geleistet = 0
                        if regel == "neu":
                            soll = neu(auftrag, versuche[auftrag])
            elif in_reparatur and reparatur_rest == 0:
                in_reparatur = False
                nimm()
            elif kommt < n and ankunft[kommt] == jetzt:
                schlange.append(kommt)
                kommt += 1
                if not in_reparatur:
                    nimm()
            else:
                break
        if all(e is not None for e in ende):
            break
        jetzt += 1
        if in_reparatur:
            reparatur_rest -= 1
        elif auftrag is not None:
            geleistet += 1
            arbeit_je_auftrag[auftrag][-1] += 1
            bis_ausfall -= 1
        elif uhr == "kalender":
            bis_ausfall -= 1
    return beginn, ende, versuche, verloren, ausfaelle, arbeit_je_auftrag


def test_tickweise_orakel_an_der_handrechnung():
    # M1: Dauer 6, Arbeitszeiten 4, 3, 10, Reparatur 2, neue Dauern 5, 2
    for regel, ende in (("fortsetzen", 8), ("neu", 13), ("gleich", 17)):
        r = tickweise([0], [6], [4, 3, 10, 99], [2, 2, 2], lambda j, v: {2: 5, 3: 2}[v], regel, "arbeit")
        assert r[1] == [ende]
    assert tickweise([10], [2], [3, 6, 99], [2, 2], None, "fortsetzen", "kalender")[1] == [14]


@pytest.mark.parametrize("uhr", ["arbeit", "kalender"])
@pytest.mark.parametrize("regel", REGELN)
def test_ereignisliste_gleich_dem_tickweisen_simulator(uhr, regel):
    for seed in range(250):
        ankunft, dauer, arbeit, rep, neu = zufallsinstanz(1000 + seed)
        soll = tickweise(ankunft, dauer, arbeit, rep, neu, regel, uhr)
        ist = S.simuliere(ankunft, dauer, arbeit, rep, regel, neu, uhr, protokoll=True)
        assert ist.beginn.tolist() == soll[0] and ist.ende.tolist() == soll[1], seed
        assert ist.versuche.tolist() == soll[2] and ist.verloren.tolist() == soll[3], seed
        if uhr == "arbeit":
            assert ist.ausfaelle == soll[4], seed
            schnell = S.rechne_stoerungsweise(ankunft, dauer, arbeit, rep, regel, neu)
            assert schnell.ende.tolist() == soll[1] and schnell.verloren.tolist() == soll[3], seed
        # Zeitstreifen: je Auftrag zählt als verlorene Arbeit genau die verworfene, und die gültige Arbeit ist der Rest
        for j in range(len(ankunft)):
            teile = [t for t in ist.segmente if t["auftrag"] == j and t["art"] != "reparatur"]
            weg = sum(t["bis"] - t["von"] for t in teile if t["art"] == "verloren")
            gilt = sum(t["bis"] - t["von"] for t in teile if t["art"] == "arbeit")
            assert weg == soll[3][j], (seed, j)
            assert gilt == sum(soll[5][j]) - soll[3][j], (seed, j)


def test_das_orakel_lehnt_eine_vertauschte_vorrangregel_ab():
    """Gegenprobe: Wer bei Gleichstand erst ausfallen lässt, bekommt bei M2 ein anderes Ende. Das Orakel ist also empfindlich dafür."""
    falsch_ende = [7, 11]          # Ausfall vor Fertig bei 4: Auftrag 1 geht erst nach der Reparatur bei 7
    r = tickweise([0, 0], [4, 4], [4, 99, 99], [3, 3], lambda j, v: 4, "fortsetzen", "arbeit")
    assert r[1] == [4, 11] and r[1] != falsch_ende


# ---------------------------------------------------------------------- 2. Momente aus der Laplace-Transformierten

DICHTEN = {"exp": stats.expon(scale=2.0), "uni": stats.uniform(loc=1.0, scale=2.0), "erlang": stats.gamma(a=4, scale=0.5),
           "logn": stats.lognorm(s=math.sqrt(math.log(1.25)), scale=math.exp(math.log(2.0) - 0.5 * math.log(1.25)))}


def ableitungen_bei_null(f, radius, ordnung=2, punkte=64):
    """f'(0), ..., f^(ordnung)(0) einer in |w| <= radius analytischen Funktion über die Cauchy-Formel auf einem Kreis."""
    winkel = 2 * np.pi * np.arange(punkte) / punkte
    werte = np.array([f(radius * np.exp(1j * t)) for t in winkel])
    return [float((math.factorial(k) * np.mean(werte * np.exp(-1j * k * winkel)) / radius ** k).real) for k in range(1, ordnung + 1)]


def lt_gegeben(w, s, b, r, regel):
    """E[exp(-w C) | S = s]. Fortsetzen: S plus eine Poisson-Zahl von Reparaturen. Gleiche Dauer: Der Versuch gelingt mit
    Wahrscheinlichkeit exp(-bs), sonst Ausfallzeit U < s, Reparatur und von vorn."""
    lr = 1.0 / (1.0 + r * w)
    if regel == "fortsetzen":
        return np.exp(-s * (w + b * (1.0 - lr)))
    gelingt = np.exp(-(b + w) * s)
    return gelingt / (1.0 - b * (1.0 - np.exp(-(b + w) * s)) / (b + w) * lr)


def radius_gleiche_dauer(s, b, r):
    """Halber Abstand zur nächsten Singularität: erste negative Nullstelle des Nenners, höchstens 1/r."""
    def nenner(w):
        return 1.0 - b * -np.expm1(-(b + w) * s) / (b + w) / (1.0 + r * w)

    links = -min(b, 1.0 / r) * (1 - 1e-9)
    if nenner(links) >= 0:
        return 0.5 * -links
    return 0.5 * -optimize.brentq(nenner, links, 0.0, xtol=1e-16)


def momente_orakel_fest(s, b, r, regel):
    radius = 0.5 / r if regel == "fortsetzen" else radius_gleiche_dauer(s, b, r)
    d1, d2 = ableitungen_bei_null(lambda w: lt_gegeben(w, s, b, r, regel), radius)
    return -d1, d2


KLEINSTE_RATE = (1 / 0.99 - 1) / 60          # Verfügbarkeit 99 %, Reparatur 60 min: die kleinste Ausfallrate der Regler


@pytest.mark.parametrize("b,r", [(1 / 60, 20 / 3), (1 / 9, 1.0), (0.25, 1.0), (1 / 540, 60.0), (KLEINSTE_RATE, 60.0)])
@pytest.mark.parametrize("regel", ["fortsetzen", "gleich"])
def test_momente_bei_fester_dauer(b, r, regel):
    ist = X.zelle("fest", regel, b, r, 0.1)
    m1, m2 = momente_orakel_fest(2.0, b, r, regel)
    assert ist.ec == pytest.approx(m1, rel=1e-8) and ist.ec2 == pytest.approx(m2, rel=1e-6)
    if regel == "gleich":                                              # fest: Neuziehen ist dasselbe, andere Formel
        neu = X.zelle("fest", "neu", b, r, 0.1)
        assert neu.ec == pytest.approx(m1, rel=1e-7) and neu.ec2 == pytest.approx(m2, rel=1e-5)


def gemittelt(art, g, oben=None):
    d = DICHTEN[art]
    lo, hi = d.support()
    hi = min(hi, d.isf(1e-17)) if oben is None else oben
    wert, _ = scipy_integrate.quad(lambda s: g(s) * d.pdf(s), max(lo, 1e-9), hi, limit=400, epsabs=1e-12, epsrel=1e-11)
    return wert


@pytest.mark.parametrize("art", ["exp", "uni", "erlang"])
@pytest.mark.parametrize("b,r", [(1 / 60, 20 / 3), (1 / 18, 2.0), (1 / 540, 60.0)])
def test_momente_gleiche_dauer_und_fortsetzen_ueber_die_verteilung(art, b, r):
    oben = {"exp": 120.0 if 2 * b < 0.1 else 160.0, "uni": None, "erlang": None}[art]
    for regel in ("fortsetzen", "gleich"):
        ist = X.zelle(art, regel, b, r, 0.1)
        for ordnung in (0, 1):
            soll = gemittelt(art, lambda s: momente_orakel_fest(s, b, r, regel)[ordnung], oben)
            assert (ist.ec, ist.ec2)[ordnung] == pytest.approx(soll, rel=2e-5), (regel, ordnung)


@pytest.mark.parametrize("art", ["fest", "exp", "uni", "erlang", "logn"])
@pytest.mark.parametrize("b,r", [(1 / 60, 20 / 3), (0.25, 1.0), (1 / 540, 60.0)])
def test_momente_neu_ziehen_aus_der_laplace_transformierten(art, b, r):
    """L(w) = A(w) / (1 - B(w) E[e^(-wR)]) mit A(w) = E[e^(-(w+b)S)] (ein Versuch gelingt) und B(w) = E[Integral b e^(-(b+w)u) bis S]."""
    def a(w):
        if art == "fest":
            return np.exp(-(w + b) * 2.0)
        d = DICHTEN[art]
        lo, hi = d.support()
        hi = min(hi, d.isf(1e-17))
        teile = [scipy_integrate.quad(lambda s: (f(np.exp(-(w + b) * s))) * d.pdf(s), max(lo, 1e-9), hi, limit=400, epsabs=1e-14,
                                      epsrel=1e-13)[0] for f in (np.real, np.imag)]
        return teile[0] + 1j * teile[1]

    def lt(w):
        aw = a(w)
        return aw / (1.0 - b * (1.0 - aw) / (b + w) / (1.0 + r * w))

    # Radius: klein gegen 1/r, b und die Erfolgswahrscheinlichkeit je Versuch
    p = a(0).real
    radius = 0.2 * min(1.0 / r, b, p * b / (1.0 + b * r))
    d1, d2 = ableitungen_bei_null(lt, radius, punkte=24)
    ist = X.zelle(art, "neu", b, r, 0.1)
    assert ist.ec == pytest.approx(-d1, rel=1e-6) and ist.ec2 == pytest.approx(d2, rel=1e-4)


def test_wachstum_der_momente_bei_fester_dauer_wie_exp_k_b_s():
    """Daraus folgt die Existenzgrenze: E[C^k | S = s] wächst wie exp(k b s), über S gemittelt braucht es E[exp(k b S)] < unendlich."""
    b, r = 0.25, 1.0
    verhaeltnisse = []
    for s in (36.0, 44.0):                    # Korrekturglieder fallen wie s * exp(-b s)
        radius = radius_gleiche_dauer(s, b, r)
        d = ableitungen_bei_null(lambda w: lt_gegeben(w, s, b, r, "gleich"), radius, ordnung=4, punkte=128)
        verhaeltnisse.append([abs(d[k - 1]) / math.exp(k * b * s) for k in (1, 2, 3, 4)])
    for frueh, spaet in zip(*verhaeltnisse):
        assert spaet == pytest.approx(frueh, rel=0.02)


# ---------------------------------------------------------------------- 3. Pollaczek-Chintschin gegen eigene Simulation


def warteschlange(art, regel, b, r, lam, n, seed):
    """Eine Station, Aufträge nacheinander; Ausfälle nach Arbeitszeit. Eigener Code mit numpy-Zufall, Zeiten in Minuten."""
    rng = np.random.default_rng(seed)
    ziehe = {"exp": lambda k: rng.exponential(2.0, k), "fest": lambda k: np.full(k, 2.0), "uni": lambda k: rng.uniform(1.0, 3.0, k),
             "erlang": lambda k: rng.gamma(4, 0.5, k)}[art]
    ankunft = np.cumsum(rng.exponential(1.0 / lam, n)).tolist()
    dauern = ziehe(n).tolist()
    frisch, uhren, reps = [], [], []
    uhr = rng.exponential(1.0 / b)
    frei = summe = 0.0
    for i in range(n):
        s = dauern[i]
        rest, belegt = s, 0.0
        while uhr < rest:
            if not reps:
                reps = rng.exponential(r, 4096).tolist()
                uhren = rng.exponential(1.0 / b, 4096).tolist()
            belegt += uhr + reps.pop()
            if regel == "fortsetzen":
                rest -= uhr
            elif regel == "gleich":
                rest = s
            else:
                if not frisch:
                    frisch = ziehe(4096).tolist()
                s = rest = frisch.pop()
            uhr = uhren.pop()
        uhr -= rest
        belegt += rest
        ende = max(ankunft[i], frei) + belegt
        frei = ende
        if i >= n // 10:
            summe += ende - ankunft[i]
    return summe / (n - n // 10)


KRAN = (1 / 60, 20 / 3, 0.36)


@pytest.mark.parametrize("art", ["exp", "fest", "uni", "erlang"])
def test_pollaczek_chintschin_gegen_eigene_simulation(art):
    b, r, lam = KRAN
    for regel in REGELN:
        laeufe = [warteschlange(art, regel, b, r, lam, 60_000, [7, i]) for i in range(6)]
        assert np.mean(laeufe) == pytest.approx(X.zelle(art, regel, b, r, lam).durchlauf, rel=0.04), regel


def test_gegenkontrolle_die_falsche_regel_faellt_auf():
    """Die Simulation der gleichen Dauer liegt weit neben der Formel des Fortsetzens: Die Prüfung oben ist nicht blind."""
    b, r, lam = KRAN
    laeufe = [warteschlange("exp", "gleich", b, r, lam, 60_000, [7, i]) for i in range(6)]
    assert np.mean(laeufe) > 1.2 * X.zelle("exp", "fortsetzen", b, r, lam).durchlauf


# ---------------------------------------------------------------------- 4. Kalenderuhr, zwei Stationen, Kappgrenzen


def kalender_simulation(b, r, lam, n, seed):
    """Exponentielle Dauer, Fortsetzen, Ausfalluhr nach Kalenderzeit: Der Kran fällt auch im Leerlauf aus."""
    rng = np.random.default_rng(seed)
    ankunft = np.cumsum(rng.exponential(1.0 / lam, n)).tolist()
    dauern = rng.exponential(2.0, n).tolist()
    naechster = rng.exponential(1.0 / b)
    frei = summe = arbeit = 0.0
    for i in range(n):
        start = max(ankunft[i], frei)
        while naechster <= start:                       # Ausfälle bis zum Beginn: Reparatur kann den Beginn verschieben
            wieder = naechster + rng.exponential(r)
            start = max(start, wieder)
            naechster = wieder + rng.exponential(1.0 / b)
        jetzt, rest = start, dauern[i]
        while naechster < jetzt + rest:
            rest -= naechster - jetzt
            jetzt = naechster + rng.exponential(r)
            naechster = jetzt + rng.exponential(1.0 / b)
        frei = jetzt + rest
        if i >= n // 10:
            summe += frei - ankunft[i]
            arbeit += dauern[i]
    return (summe - arbeit) / (n - n // 10)


@pytest.mark.parametrize("b,r,lam", [(1 / 60, 20 / 3, 0.36), (1 / 270, 30.0, 0.225)])
def test_kalenderuhr_kette_formel_und_simulation(b, r, lam):
    op = X.kette_kalenderuhr(lam, 0.5, b, r, False)
    kal = X.kette_kalenderuhr(lam, 0.5, b, r, True)
    assert op == pytest.approx(X.zelle("exp", "fortsetzen", b, r, lam).durchlauf, rel=1e-9)     # Kette gegen Pollaczek-Chintschin
    assert kal - op == pytest.approx(X.zusatz_kalenderuhr(b, r), rel=1e-8)                      # Kette gegen die Formel
    laeufe = [kalender_simulation(b, r, lam, 60_000, [8, i]) for i in range(8)]
    se = np.std(laeufe, ddof=1) / math.sqrt(len(laeufe))
    assert abs(np.mean(laeufe) - (kal - 2.0)) < 4 * se
    assert abs(np.mean(laeufe) - (op - 2.0)) > abs(np.mean(laeufe) - (kal - 2.0))


def zwei_stationen_simulation(b, r, plaetze, kalender, n, seed):
    """Ereignisse mit Restarbeit und Zeit bis zum Ausfall je Station (kein Übergangsraten-Modell)."""
    rng = np.random.default_rng(seed)
    rest = [rng.exponential(2.0), None]               # Restarbeit je Station, None: nichts in Arbeit
    bis_ausfall = [rng.exponential(1.0 / b), rng.exponential(1.0 / b)]
    reparatur = [0.0, 0.0]
    dazwischen = fertig = 0
    t = start = 0.0
    while fertig < n:
        arbeitet = [reparatur[0] <= 0 and dazwischen < plaetze, reparatur[1] <= 0 and dazwischen > 0]
        if arbeitet[1] and rest[1] is None:
            rest[1] = rng.exponential(2.0)
        kandidaten = []
        for i in (0, 1):
            if reparatur[i] > 0:
                kandidaten.append((reparatur[i], "heil", i))
                continue
            if arbeitet[i]:
                kandidaten.append((rest[i], "fertig", i))
            if arbeitet[i] or kalender:
                kandidaten.append((bis_ausfall[i], "ausfall", i))
        schritt, art, wer = min(kandidaten)
        t += schritt
        for i in (0, 1):
            if reparatur[i] > 0:
                reparatur[i] -= schritt
            else:
                if arbeitet[i]:
                    rest[i] -= schritt
                if arbeitet[i] or kalender:
                    bis_ausfall[i] -= schritt
        if art == "heil":
            reparatur[wer] = 0.0
        elif art == "ausfall":
            reparatur[wer] = rng.exponential(r)
            bis_ausfall[wer] = rng.exponential(1.0 / b)
        elif wer == 0:
            dazwischen += 1
            rest[0] = rng.exponential(2.0)
        else:
            dazwischen -= 1
            rest[1] = None
            fertig += 1
            if fertig == n // 10:
                start = t
    return (n - n // 10) / (t - start) * 60


def test_zwei_stationen_handwert_ein_platz():
    """Ein Platz: Die Stationen arbeiten abwechselnd, ein Zyklus dauert 2 * E[C] = 2 * 2 / 0,9 min: 13,5 je Stunde."""
    assert X.kette_zwei_stationen(2.0, 1 / 60, 20 / 3, 1, False) == pytest.approx(60 / (2 * 2 / 0.9), rel=1e-9)


@pytest.mark.parametrize("plaetze", [1, 3])
@pytest.mark.parametrize("kalender", [False, True])
def test_zwei_stationen_gegen_eigene_simulation(plaetze, kalender):
    laeufe = [zwei_stationen_simulation(1 / 60, 20 / 3, plaetze, kalender, 25_000, [9, i]) for i in range(6)]
    se = np.std(laeufe, ddof=1) / math.sqrt(len(laeufe))
    soll = X.kette_zwei_stationen(2.0, 1 / 60, 20 / 3, plaetze, kalender)
    assert abs(np.mean(laeufe) - soll) < max(4 * se, 0.01 * soll)


def log_integral_scipy(b, kappe):
    """ln E[exp(bS); S <= kappe] mit scipy im Bereich der Dauer, mit ausgeklammertem größtem Wert und Teilintervallen."""
    d = DICHTEN["logn"]

    def logf(s):
        return b * s + d.logpdf(s)

    stuetzen = [1e-9, 1.0, 2.0, 4.0, 8.0, 16.0, 40.0]
    stuetzen = [x for x in stuetzen if x < kappe] + [kappe - w for w in (2000.0, 500.0, 100.0, 30.0) if kappe - w > 40.0] + [kappe]
    stuetzen = sorted(set(stuetzen))
    spitze = max(logf(x) for x in stuetzen)
    summe = sum(scipy_integrate.quad(lambda s: math.exp(logf(s) - spitze), a, e, limit=400, epsabs=0, epsrel=1e-10)[0]
                for a, e in zip(stuetzen, stuetzen[1:]))
    return spitze + math.log(summe)


@pytest.mark.parametrize("kappe", [60, 1000, 6000, 10_000, 15_000])
def test_kappgrenzen_gegen_scipy(kappe):
    b, r, lam = KRAN
    k = X.lognormal_gekappt(b, r, lam, kappe)
    masse = DICHTEN["logn"].cdf(kappe)
    assert k["ln_e_ebs"] == pytest.approx(log_integral_scipy(b, kappe) - math.log(masse), rel=1e-5)
    assert k["log10_ueber"] == pytest.approx(DICHTEN["logn"].logsf(kappe) / math.log(10), rel=1e-6)


@pytest.mark.parametrize("kappe", [60, 1000, 4000])
def test_zweites_moment_der_gekappten_dauer(kappe):
    """E[C^2 | S <= kappe] über das Integral des Moments bei fester Dauer (aus der Laplace-Transformierten geprüft, siehe oben)."""
    b, r, lam = KRAN
    k = X.lognormal_gekappt(b, r, lam, kappe)
    kk = 1 / b + r
    d = DICHTEN["logn"]

    def logm2(s):
        e = math.expm1(b * s)
        wert = 2 * e * (1 / b ** 2 + r / b + r ** 2) + 2 * kk ** 2 * e ** 2 - 2 * s * kk * math.exp(b * s)
        return math.log(wert) + d.logpdf(s) if wert > 0 else -math.inf

    stuetzen = sorted({x for x in (1e-3, 0.5, 1, 2, 4, 8, 16, 40, 200, kappe - 1000, kappe - 100, kappe - 20, kappe) if 0 < x <= kappe})
    spitze = max(logm2(x) for x in stuetzen)
    summe = sum(scipy_integrate.quad(lambda s: math.exp(logm2(s) - spitze), a, e, limit=400, epsabs=0, epsrel=1e-10)[0]
                for a, e in zip(stuetzen, stuetzen[1:]))
    m2 = math.exp(spitze) * summe / d.cdf(kappe)
    assert k["zelle"].ec2 == pytest.approx(m2, rel=1e-3)


def test_momentformel_fester_dauer_fuer_kleine_dauern_gegen_die_transformierte():
    b, r = 1 / 60, 20 / 3
    kk = 1 / b + r
    for s in (0.5, 2.0, 10.0, 40.0):
        e = math.expm1(b * s)
        formel = 2 * e * (1 / b ** 2 + r / b + r ** 2) + 2 * kk ** 2 * e ** 2 - 2 * s * kk * math.exp(b * s)
        assert momente_orakel_fest(s, b, r, "gleich")[1] == pytest.approx(formel, rel=1e-6)


# ---------------------------------------------------------------------- Kennzahlen der App


def test_bestand_haelften_gegen_zaehlen_an_zeitpunkten():
    ankunft, dauer, arbeit, rep, neu = zufallsinstanz(4321)
    e = S.simuliere(ankunft, dauer, arbeit, rep, "gleich", neu)
    faktor = 1000
    an, en = np.array(ankunft) * faktor, e.ende * faktor
    h1, h2 = E.bestand_haelften(an, en)
    schluss = int(an[-1])
    if schluss == 0:
        pytest.skip("alle Aufträge zugleich")
    zeiten = np.arange(schluss) + 0.5
    anzahl = ((an[:, None] <= zeiten) & (en[:, None] > zeiten)).sum(axis=0)
    mitte = schluss // 2
    assert h1 == pytest.approx(anzahl[:mitte].mean()) and h2 == pytest.approx(anzahl[mitte:].mean())
