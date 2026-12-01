"""Randfälle: ein Auftrag, zwei Aufträge, keine Ausfälle, Ausfall bei Restzeit 0, Gleichstände, Reglerecken."""

import numpy as np
import pytest

import uuh_constants as C
import uuh_evaluation as E
import uuh_exakt as X
import uuh_simulation as S
import uuh_zufall as Z
from conftest import NIE
from uuh_regeln import FORTSETZEN, GLEICH, NEU, REGELN


@pytest.mark.parametrize("regel", REGELN)
def test_ein_auftrag(regel):
    for rechne in (S.simuliere, S.rechne_stoerungsweise):
        e = rechne([5], [3], [NIE, NIE], [1], regel, lambda j, v: 3)
        assert (e.beginn.tolist(), e.ende.tolist(), e.ausfaelle) == ([5], [8], 0)


@pytest.mark.parametrize("regel", REGELN)
def test_zwei_auftraege_zugleich_der_reihe_nach(regel):
    for rechne in (S.simuliere, S.rechne_stoerungsweise):
        e = rechne([0, 0], [2, 2], [NIE, NIE], [1], regel, lambda j, v: 2)
        assert e.beginn.tolist() == [0, 2] and e.ende.tolist() == [2, 4]


@pytest.mark.parametrize("regel", REGELN)
def test_ausfall_genau_am_ende_des_letzten_auftrags_findet_nicht_statt(regel):
    """Nach dem letzten Auftrag gibt es keinen mehr, der bei Restzeit 0 getroffen werden könnte."""
    for rechne in (S.simuliere, S.rechne_stoerungsweise):
        e = rechne([0], [4], [4, NIE], [3], regel, lambda j, v: 4)
        assert (e.ende.tolist(), e.versuche.tolist(), e.ausfaelle) == ([4], [1], 0)


@pytest.mark.parametrize("regel", REGELN)
def test_zwei_ausfaelle_in_folge_ohne_arbeit(regel):
    """Arbeitszeit 4 reicht genau für Auftrag 1; Auftrag 2 fällt beim Beginn aus, danach reicht die Arbeitszeit 1 für seine Dauer 1."""
    for rechne in (S.simuliere, S.rechne_stoerungsweise):
        e = rechne([0, 0], [4, 1], [4, 1, NIE], [3, 3], regel, lambda j, v: 1)
        assert (e.ende.tolist(), e.versuche.tolist(), e.verloren.tolist()) == ([4, 8], [1, 2], [0, 0])


def test_versuch_passt_genau_in_die_arbeitszeit():
    """Neubeginn: Ist die neue Dauer gleich der Zeit bis zum nächsten Ausfall, wird der Auftrag fertig."""
    for rechne in (S.simuliere, S.rechne_stoerungsweise):
        e = rechne([0], [6], [4, 6, NIE], [2, 2], GLEICH, None)
        assert e.ende.tolist() == [12] and e.ausfaelle == 1


@pytest.mark.parametrize("regel", REGELN)
def test_ankunft_im_augenblick_des_endes(regel):
    for rechne in (S.simuliere, S.rechne_stoerungsweise):
        e = rechne([0, 3], [3, 3], [NIE, NIE], [1], regel, lambda j, v: 3)
        assert e.beginn.tolist() == [0, 3]


def test_keine_ausfaelle_im_ganzen_lauf():
    auf = Z.Auftraege("exp", 0.36, 200, 1)
    for regel in REGELN:
        arbeit, rep = Z.uhren_des_krans(1, 1e-9, 1.0)
        e = S.rechne_stoerungsweise(auf.ankunft, auf.dauer, arbeit, rep, regel, auf.neue_dauer)
        assert e.ausfaelle == 0 and e.versuche.max() == 1
        assert np.array_equal(e.ende - e.beginn, auf.dauer)


@pytest.mark.parametrize("dauer", list(C.DAUER_NAMEN))
@pytest.mark.parametrize("ecke", [(1.0, 80, 95), (60.0, 99, 50), (1.0, 99, 50), (60.0, 80, 95)])
def test_reglerecken_exakt_und_im_lauf(dauer, ecke):
    s = E.Settings(dauer, ecke[0], ecke[1], ecke[2], 1000, 9999)
    a = E.analyse(s)
    for z in a.zellen.values():
        assert z.status in ("ok", "ueberlastet")                 # im Reglerbereich gibt es kein stabiles unendliches Mittel
        assert z.auslastung > 0 and (z.status != "ok" or z.durchlauf >= z.ec > 0)
    assert all(a.lauf[r]["durchlauf"] > 0 for r in REGELN)
    E.verdict_regeln(a.zellen)
    E.verdict_lauf(a.zellen, a.lauf)
    E.verdict_reparatur(E.kurve_reparatur(s))
    E.verdict_lognormal(E.lognormal_kappen(s, kappen=(20, 200, 6000)))


def test_grenze_2b_gleich_a_ist_ueberlastet_oder_ohne_endliches_zweites_moment():
    """Verfügbarkeit 80 % mit 1 min Reparatur: b = 0,25 und a = 0,5, also 2b = a. Das zweite Moment ist unendlich, und bei jeder
    Last des Reglers (ab 50 %) ist der Kran mindestens voll."""
    for last in range(C.LAST_MIN, C.LAST_MAX + 1):
        z = E.exakte_zellen(E.Settings(reparatur=1.0, verfuegbarkeit=80, last=last))[GLEICH]
        assert z.ec2 == float("inf") and z.status == "ueberlastet" and z.auslastung >= 1.0 - 1e-12


def test_verfuegbarkeit_99_alle_regeln_fast_gleich():
    z = E.exakte_zellen(E.Settings(verfuegbarkeit=99, last=50))
    assert E.abstand_prozent([v.durchlauf for v in z.values()]) < 3.0


def test_neue_dauer_wird_nur_beim_neuziehen_verlangt():
    def nie(j, v):
        raise AssertionError("darf nicht gezogen werden")

    for regel in (FORTSETZEN, GLEICH):
        assert S.simuliere([0], [6], [4, 3, 10, NIE], [2, 2, 2], regel, nie).ende[0] > 6
    with pytest.raises(AssertionError):
        S.simuliere([0], [6], [4, 3, 10, NIE], [2, 2, 2], NEU, nie)


def test_kappgrenze_mit_seltenen_ausfaellen_bleibt_flach():
    k = E.lognormal_kappen(E.Settings(verfuegbarkeit=99, reparatur=60.0, last=50), kappen=(20, 1000, 20000))
    assert E.abstand_prozent([x["zelle"].durchlauf for x in k]) < 0.5


def test_momentordnung_im_ganzen_reglerbereich_nur_bei_exponentiell_begrenzt():
    for r in C.REPARATUREN:
        for a in range(C.VERF_MIN, C.VERF_MAX + 1):
            b = X.ausfallrate(a / 100, r)
            for art in C.DAUER_NAMEN:
                k = X.momentordnung(art, GLEICH, b)
                if k < 4:
                    assert art == "exp" and b >= 0.125 - 1e-12 and r in (1.0, 2.0) and a <= 88
