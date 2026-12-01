"""Auswertung: Einstellungen, Zahlen als Text, Kennzahlen eines Laufs, Zeitstreifen, Tabellen."""

import math

import numpy as np
import pytest

import uuh_constants as C
import uuh_evaluation as E
import uuh_simulation as S
import uuh_visualization as V
from conftest import M1, M2, neu_aus_tabelle
from uuh_regeln import FORTSETZEN, GLEICH, NEU, REGELN


def test_settings_standard_und_abgeleitetes():
    s = E.Settings()
    assert (s.dauer, s.verfuegbarkeit, s.last, s.auftraege, s.seed, s.vorlauf) == ("exp", 90, 80, 20000, 35, 2000)
    assert s.b == pytest.approx(1 / 60) and s.lam == pytest.approx(0.36)


def test_zahlen_als_text():
    assert E.zahl(1234.5, 1) == "1 234,5" and E.zahl(-2, 0, True) == "-2" and E.zahl(3, 2, True) == "+3,00"
    assert E.gross(999999.4, 0) == "999 999" and E.gross(2.43e24, 1) == "2,4 · 10^24"
    assert E.gross(math.inf) == "zu groß für eine Gleitkommazahl"
    assert E.reparatur_text(20 / 3) == "6,67" and E.reparatur_text(60.0) == "60"
    assert E.aufzaehlung(["a"]) == "a" and E.aufzaehlung(["a", "b"]) == "a und b" and E.aufzaehlung(["a", "b", "c"]) == "a, b und c"


def test_abstand_prozent():
    assert E.abstand_prozent([10.0, 12.5, 11.0]) == pytest.approx(25.0)


def test_lauf_kennzahlen_hand():
    e = S.Ergebnis(np.array([0, 60000]), np.array([60000, 180000]), np.array([1, 3]), np.array([0, 30000]), 2)

    class Auf:
        ankunft = np.array([0, 30000])

    k = E.lauf_kennzahlen(Auf(), e, vorlauf=1)
    assert (k["durchlauf"], k["warten"], k["ausfaelle"], k["verloren_min"], k["versuche_max"]) == (2.5, 0.5, 2, 0.5, 3)


def test_bestand_haelften_hand():
    # letzte Ankunft 100: Hälften 0-50 und 50-100. Auftrag 1 da von 0 bis 100, Auftrag 2 von 100 bis 120.
    assert E.bestand_haelften(np.array([0, 100]), np.array([100, 120])) == (1.0, 1.0)
    assert E.bestand_haelften(np.array([0, 40, 100]), np.array([30, 90, 110])) == (pytest.approx(0.8), pytest.approx(0.8))


def test_verschiedene_auftraege_hand():
    erg = {r: S.simuliere(M1["ankunft"], M1["dauer"], M1["arbeitszeit"], M1["reparatur"], r, neu_aus_tabelle(M1["neu"]))
           for r in REGELN}
    assert E.folgen_vergleich(erg) == {(FORTSETZEN, NEU): 1, (NEU, GLEICH): 1, (FORTSETZEN, GLEICH): 1}
    gleich = {r: S.simuliere(M2["ankunft"], M2["dauer"], M2["arbeitszeit"], M2["reparatur"], r, neu_aus_tabelle(M2["neu"]))
              for r in REGELN}
    assert set(E.folgen_vergleich(gleich).values()) == {0}


def test_analyse_liefert_alle_regeln_mit_denselben_auftraegen():
    a = E.analyse(E.Settings(auftraege=1000))
    assert set(a.ergebnisse) == set(REGELN) and a.auftraege.n == 1100
    assert all(np.all(a.ergebnisse[r].beginn >= a.auftraege.ankunft) for r in REGELN)


def test_gegenprobe_lauf_findet_eine_verfaelschung():
    a = E.analyse(E.Settings(auftraege=1000))
    assert all(p["abweichend"] == 0 and p["ausfaelle_gleich"] for p in E.gegenprobe_lauf(a).values())
    a.ergebnisse[GLEICH].ende[500] += 1
    probe = E.gegenprobe_lauf(a)
    assert probe[GLEICH]["abweichend"] == 1
    assert E.verdict_gegenprobe(probe, 1100)[0] == "error"


def test_zeitstreifen_und_fenster():
    s = E.Settings()
    z = E.zeitstreifen(s)
    assert z["auftraege"].n == C.STREIFEN_AUFTRAEGE and 1 <= z["anzahl"] <= C.STREIFEN_STOERUNGEN
    info = E.stoerung_info(z, 1)
    zeiten = {info[r]["zeit"] for r in REGELN}
    assert len(zeiten) == 1 and len({info[r]["auftrag"] for r in REGELN}) == 1       # bis zur ersten Störung sind alle gleich
    assert info[FORTSETZEN]["verloren_min"] == 0 and info[GLEICH]["verloren_min"] >= 0
    for k in (1, z["anzahl"]):
        f = E.streifen_fenster(z, k)
        info = f["info"]
        assert {info[r]["reparatur_min"] for r in REGELN} == {info[FORTSETZEN]["reparatur_min"]}   # n-te Reparatur: Kran
        assert f["bis"] == pytest.approx(max(i["fertig_nach_min"] for i in info.values()) + 8.0)
        for r in REGELN:
            assert all(f["von"] <= t["von"] < t["bis"] <= f["bis"] for t in f["teile"][r])
            assert any(t["art"] == "reparatur" and t["von"] == 0 for t in f["teile"][r])
        assert not any(t["art"] == "verloren" for t in f["teile"][FORTSETZEN])
        assert V.build_streifen(f, k).data


def test_zeitstreifen_ohne_stoerung():
    z = E.zeitstreifen(E.Settings(verfuegbarkeit=99, reparatur=60.0, auftraege=1000, seed=5))
    assert z["anzahl"] >= 0 and z["auftraege"].n == 1100


def test_kurven():
    s = E.Settings()
    last = E.kurve_last(s)
    assert [z["x"] for z in last] == list(range(50, 96))
    rep = E.kurve_reparatur(s)
    assert [z["x"] for z in rep] == list(C.REPARATUREN) and rep[0]["abstand"] == pytest.approx(9.0)
    raster = E.raster_reparatur()
    assert set(C.REPARATUREN) <= set(raster) and raster == sorted(raster) and raster[0] == 1.0 and raster[-1] == 60.0


def test_abkuerzung_immer_zu_niedrig_und_der_fehlbetrag_waechst_mit_der_reparatur():
    zeilen = E.abkuerzung_tabelle(E.Settings())
    assert all(z["fehler"] < 0 for z in zeilen)
    assert [z["fehler"] for z in zeilen] == sorted((z["fehler"] for z in zeilen), reverse=True)
    mehr = [z["warten"] - z["abkuerzung"] for z in zeilen]
    assert all(m / z["reparatur"] == pytest.approx(mehr[0] / zeilen[0]["reparatur"]) for m, z in zip(mehr, zeilen))


def test_einzellaeufe_klein():
    w = E.einzellaeufe(E.Settings(auftraege=1000), seeds=(1, 2, 3))
    assert all(len(w[r]) == 3 and min(w[r]) > 0 for r in REGELN)
    # Der Zufalls-Seed der Einstellung wirkt nicht: die Seeds sind fest
    assert w == E.einzellaeufe(E.Settings(auftraege=1000, seed=99), seeds=(1, 2, 3))


def test_uhr_lauf_beide_uhren_verschieden():
    s = E.Settings(auftraege=2000, last=50)
    a, k = E.uhr_lauf(s, "arbeit"), E.uhr_lauf(s, "kalender")
    assert k["ausfaelle"] > a["ausfaelle"] and a["ohne_arbeit"] != k["ohne_arbeit"]


def test_diagramme_baubar_am_rand():
    for s in (E.Settings(reparatur=1.0, verfuegbarkeit=80, last=95, auftraege=1000), E.Settings(verfuegbarkeit=99, last=50)):
        a = E.analyse(s)
        w = E.einzellaeufe(s, seeds=(1, 2))
        assert V.build_einzellaeufe(w, a.zellen).data
        assert V.build_kurve(E.kurve_last(s), "x", s.last).data
        assert V.build_abkuerzung(E.abkuerzung_tabelle(s)).data
        kappen = E.lognormal_kappen(s, kappen=(20, 1000, 20000))
        assert V.build_kappen(kappen).data
        assert V.build_lognormal(E.lognormal_durchschnitte(s, laengen=(1000,), seeds=(1, 2))).data
    assert all(ax.fixedrange for ax in V.build_kurve(E.kurve_last(E.Settings()), "x", 80).select_xaxes())
