"""Momente, Existenzgrenzen, Pollaczek-Chintschin und Ketten: Handwerte und Randfälle (M4, M5)."""

import math

import pytest

import uuh_exakt as X
from uuh_regeln import FORTSETZEN, GLEICH, NEU, REGELN


def test_m4_fertigstellung_bei_fester_dauer():
    b, r = 1 / 60, 20 / 3
    assert X.momente_fortsetzen("fest", b, r)[0] == pytest.approx(2 * (1 + b * r)) == pytest.approx(2.0 + 2.0 / 9)
    gleich = X.momente_gleiche_dauer("fest", b, r)[0]
    assert gleich == pytest.approx(math.expm1(2 / 60) * (60 + 20 / 3))
    assert round(gleich, 4) == 2.2597 and round(X.momente_fortsetzen("fest", b, r)[0], 4) == 2.2222


def test_m5_zwei_stationen_ein_platz():
    assert X.kette_zwei_stationen(2.0, 1 / 60, 20 / 3, 1, False) == pytest.approx(13.5)
    with pytest.raises(ValueError):
        X.kette_zwei_stationen(2.0, 1 / 60, 20 / 3, 0, False)
    assert len(X.zustaende_zwei_stationen(10)) == 44


def test_fast_ohne_ausfaelle_bleibt_die_dauer():
    """b = 1e-5 liegt eine Größenordnung unter der kleinsten Ausfallrate der Regler (1,7e-4). Noch viel kleinere Raten verlieren in der
    Formel des Neuziehens durch Auslöschung Stellen."""
    for art in ("fest", "exp", "uni", "erlang"):
        es, es2 = X.transformiert(art, 1, 0.0), X.transformiert(art, 2, 0.0)
        for regel in REGELN:
            m1, m2 = X.MOMENTE[regel](art, 1e-5, 1e-5)
            assert m1 == pytest.approx(es, rel=2e-4) and m2 == pytest.approx(es2, rel=2e-4), (art, regel)


@pytest.mark.parametrize("art,es,es2", [("fest", 2, 4), ("exp", 2, 8), ("uni", 2, 4 + 1 / 3), ("erlang", 2, 5), ("logn", 2, 5)])
def test_momente_der_dauer(art, es, es2):
    """Mittel 2; E[S^2]: fest 4, exponentiell 2*4, gleichverteilt 1 bis 3: 4 + 1/3, Erlang-4 und lognormal mit CV 0,5: 5."""
    assert X.transformiert(art, 1, 0.0) == pytest.approx(es, rel=1e-9)
    assert X.transformiert(art, 2, 0.0) == pytest.approx(es2, rel=1e-9)


def test_exponentiell_neu_ziehen_hat_die_momente_des_fortsetzens():
    for b, r in ((1 / 60, 20 / 3), (0.25, 1.0), (1 / 540, 60.0)):
        assert X.momente_neu_ziehen("exp", b, r) == pytest.approx(X.momente_fortsetzen("exp", b, r), rel=1e-8)


def test_fest_neu_ziehen_gleich_gleiche_dauer():
    for b, r in ((1 / 60, 20 / 3), (0.25, 1.0), (1 / 540, 60.0)):
        assert X.momente_neu_ziehen("fest", b, r) == pytest.approx(X.momente_gleiche_dauer("fest", b, r), rel=1e-8)


def test_existenzgrenzen_exponentiell():
    """E[C^k] bei gleicher Dauer endlich genau für k b < a = 0,5."""
    assert X.momente_gleiche_dauer("exp", 0.5, 1.0) == (math.inf, math.inf)
    assert X.momente_gleiche_dauer("exp", 0.6, 1.0)[0] == math.inf
    m1, m2 = X.momente_gleiche_dauer("exp", 0.25, 1.0)                  # Grenze 2b = a: Mittel endlich, zweites Moment nicht
    assert m1 == pytest.approx((1 + 0.25) / (0.5 - 0.25)) and m2 == math.inf
    assert all(math.isfinite(m) for m in X.momente_gleiche_dauer("exp", 0.249, 1.0))
    assert [X.momentordnung("exp", GLEICH, b) for b in (0.6, 0.5, 0.3, 0.25, 0.2, 1 / 6, 0.15, 0.125, 0.1249, 1 / 60)] == [
        0, 0, 1, 1, 2, 2, 3, 3, 4, 29]


def test_momentordnung_andere_verteilungen_und_regeln():
    for art in ("fest", "uni", "erlang"):
        assert X.momentordnung(art, GLEICH, 0.25) >= 4
    assert X.momentordnung("logn", GLEICH, 1e-6) == 0
    assert X.momente_gleiche_dauer("logn", 1e-6, 1.0) == (math.inf, math.inf)
    for art in ("exp", "logn"):
        for regel in (FORTSETZEN, NEU):
            assert X.momentordnung(art, regel, 0.25) == math.inf
            assert all(math.isfinite(m) for m in X.MOMENTE[regel](art, 0.25, 1.0))


def test_pk_hand():
    # M/M/1 ohne Ausfälle: lam 0,25, E[C] 2, E[C^2] 8: W = 0,25 * 8 / (2 * 0,5) = 2, T = 4
    z = X.durchlauf_pk(0.25, 2.0, 8.0)
    assert (z.status, z.warten, z.durchlauf, z.auslastung) == ("ok", 2.0, 4.0, 0.5)


def test_pk_ueberlast_und_unendlich():
    assert X.durchlauf_pk(0.5, 2.0, 8.0).status == "ueberlastet"            # Auslastung genau 1
    assert X.durchlauf_pk(0.6, 2.0, 8.0).status == "ueberlastet"
    assert X.durchlauf_pk(0.1, 2.0, math.inf).status == "unendlich"
    assert X.durchlauf_pk(0.1, math.inf, math.inf).status == "unendlich"
    assert X.durchlauf_pk(0.6, 2.0, math.inf).status == "ueberlastet"       # überlastet geht vor


def test_standardfehler_nur_mit_viertem_moment():
    assert X.zelle("exp", GLEICH, 0.1249, 1.0, 0.1).standardfehler_sinnvoll
    assert not X.zelle("exp", GLEICH, 0.125, 1.0, 0.1).standardfehler_sinnvoll
    assert X.zelle("exp", GLEICH, 0.125, 1.0, 0.1).status == "ok"
    assert not X.zelle("exp", GLEICH, 0.25, 1.0, 0.5).standardfehler_sinnvoll          # überlastet


def test_parameter():
    assert X.ausfallrate(0.9, 20 / 3) == pytest.approx(1 / 60)
    assert X.ankunftsrate(0.8, 0.9) == pytest.approx(0.36)
    for art in ("exp", "fest"):
        z = X.zelle(art, FORTSETZEN, 1 / 60, 20 / 3, 0.36)
        assert z.auslastung == pytest.approx(0.8)


def test_abkuerzung_trifft_das_mittel_und_laesst_die_streuung_weg():
    b, r, lam = 1 / 60, 20 / 3, 0.36
    kurz = X.warten_abkuerzung("exp", 0.9, lam)
    echt = X.zelle("exp", FORTSETZEN, b, r, lam)
    assert kurz.ec == pytest.approx(echt.ec)
    assert echt.ec2 - kurz.ec2 == pytest.approx(2 * b * r ** 2 * 2.0)         # der fehlende Anteil 2 b r^2 E[S]
    assert echt.warten - kurz.warten == pytest.approx(lam * 2 * b * r ** 2 * 2.0 / (2 * (1 - 0.8)))


def test_unbekannte_verteilung():
    with pytest.raises(ValueError):
        X.schwelle("x")


def test_kalenderuhr_formel_ist_r_mal_unverfuegbarkeit():
    for a, r in ((0.9, 20 / 3), (0.8, 1.0), (0.99, 60.0)):
        b = X.ausfallrate(a, r)
        assert X.zusatz_kalenderuhr(b, r) == pytest.approx(r * (1 - a))


def test_zwei_stationen_viele_plaetze_naehern_sich_der_einzelleistung():
    """Mit vielen Plätzen steigt der Durchsatz und bleibt unter der Leistung einer Station (27 je Stunde)."""
    werte = [X.kette_zwei_stationen(2.0, 1 / 60, 20 / 3, p, False) for p in (1, 2, 5, 10, 30)]
    assert werte == sorted(werte) and werte[-1] < 27.0 and werte[-1] > 25.0
