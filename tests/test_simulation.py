"""Ereignisliste: Mini-Instanzen M1 bis M3, jeder Handler einzeln, die Vorrangregel. Störungsweise Rechnung gegen die Ereignisliste auf
vielen winzigen Instanzen mit Gleichständen; Zähler belegen, dass jeder Zweig läuft."""

import numpy as np
import pytest

import uuh_simulation as S
import uuh_zufall as Z
from conftest import M1, M2, M3, NIE, neu_aus_tabelle, zufallsinstanz
from uuh_regeln import ARBEITET, ARBEITSZEIT, FORTSETZEN, FREI, GLEICH, KALENDER, NEU, REGELN, REPARIERT


def liste(m, regel, art=ARBEITSZEIT, protokoll=False):
    return S.simuliere(m["ankunft"], m["dauer"], m["arbeitszeit"], m["reparatur"], regel, neu_aus_tabelle(m["neu"]), art, protokoll)


def stoerung(m, regel):
    return S.rechne_stoerungsweise(m["ankunft"], m["dauer"], m["arbeitszeit"], m["reparatur"], regel, neu_aus_tabelle(m["neu"]))


@pytest.mark.parametrize("rechne", [liste, stoerung])
def test_m1_trennt_alle_drei_regeln(rechne):
    erwartet = {FORTSETZEN: (8, 2, 0, 1), NEU: (13, 3, 4 + 3, 2), GLEICH: (17, 3, 4 + 3, 2)}
    for regel, (ende, versuche, verloren, ausfaelle) in erwartet.items():
        e = rechne(M1, regel)
        assert (e.beginn.tolist(), e.ende.tolist(), e.versuche.tolist(), e.verloren.tolist(), e.ausfaelle) == (
            [0], [ende], [versuche], [verloren], ausfaelle), regel


@pytest.mark.parametrize("rechne", [liste, stoerung])
@pytest.mark.parametrize("regel", REGELN)
def test_m2_vorrang_erst_fertig_dann_ausfall(rechne, regel):
    e = rechne(M2, regel)
    assert e.beginn.tolist() == [0, 4] and e.ende.tolist() == [4, 11]
    assert e.versuche.tolist() == [1, 2] and e.verloren.tolist() == [0, 0] and e.ausfaelle == 1


def test_m3_trennt_die_beiden_ausfalluhren():
    assert liste(M3, FORTSETZEN, ARBEITSZEIT).ende.tolist() == [12]
    kalender = liste(M3, FORTSETZEN, KALENDER)
    assert kalender.ende.tolist() == [14] and kalender.ausfaelle == 2 and kalender.beginn.tolist() == [10]


def test_kalenderuhr_ankunft_waehrend_der_reparatur_wartet():
    # Ausfall bei 3 im Leerlauf, Reparatur 10: der bei 5 ankommende Auftrag beginnt erst bei 13.
    e = S.simuliere([5], [2], [3, NIE], [10], FORTSETZEN, art=KALENDER)
    assert (e.beginn.tolist(), e.ende.tolist()) == ([13], [15])


def lauf_und_kran(n=2, arbeitszeit=(5, 7, NIE), reparatur=(3, 3), regel=FORTSETZEN, art=ARBEITSZEIT):
    lauf = S._Lauf([0, 2][:n], [4, 6][:n], list(arbeitszeit), list(reparatur), lambda j, v: 9, regel, art, False)
    return lauf, S.Kran(bis_ausfall=arbeitszeit[0])


def test_handler_bei_ankunft_stellt_an_und_belegt_den_freien_kran():
    lauf, kran = lauf_und_kran()
    S.bei_ankunft(lauf, kran)
    assert (kran.zustand, kran.auftrag, kran.rest, kran.versuch) == (ARBEITET, 0, 4, 1) and lauf.beginn[0] == 0
    S.bei_ankunft(lauf, kran)                                   # der Kran ist belegt: der zweite wartet
    assert list(lauf.schlange) == [1] and kran.auftrag == 0


def test_handler_bei_fertig_nimmt_den_naechsten():
    lauf, kran = lauf_und_kran()
    S.bei_ankunft(lauf, kran)
    S.bei_ankunft(lauf, kran)
    S.vorruecken(lauf, kran, 4)
    S.bei_fertig(lauf, kran)
    assert lauf.ende[0] == 4 and lauf.fertig == 1 and (kran.auftrag, kran.rest) == (1, 6) and lauf.beginn[1] == 4
    assert kran.bis_ausfall == 1                                # 5 minus 4 Arbeit


@pytest.mark.parametrize("regel,erwartet", [(FORTSETZEN, (4, 1, 0)), (NEU, (9, 9, 3)), (GLEICH, (4, 4, 3))])
def test_handler_bei_ausfall_wendet_die_regel_an_und_beginnt_die_reparatur(regel, erwartet):
    lauf, kran = lauf_und_kran(arbeitszeit=(3, 7, NIE), regel=regel)
    S.bei_ankunft(lauf, kran)
    S.vorruecken(lauf, kran, 3)
    S.bei_ausfall(lauf, kran)
    assert (kran.dauer, kran.rest, lauf.verloren[0]) == erwartet
    assert (kran.zustand, kran.reparatur_ende, kran.bis_ausfall, kran.ausfaelle, kran.auftrag) == (REPARIERT, 6, 7, 1, 0)
    assert lauf.versuche[0] == 2
    S.vorruecken(lauf, kran, 6)
    assert kran.rest == erwartet[1] and kran.bis_ausfall == 7   # während der Reparatur läuft nichts
    S.bei_reparaturende(lauf, kran)
    assert kran.zustand == ARBEITET and kran.auftrag == 0


def test_handler_bei_ausfall_im_leerlauf_trifft_keinen_auftrag():
    lauf, kran = lauf_und_kran(art=KALENDER)
    S.bei_ausfall(lauf, kran)
    assert kran.zustand == REPARIERT and kran.auftrag == -1 and lauf.versuche == [0, 0]
    S.vorruecken(lauf, kran, 3)
    S.bei_reparaturende(lauf, kran)
    assert kran.zustand == FREI


def test_naechstes_ereignis_bei_gleicher_zeit_nach_rang():
    lauf, kran = lauf_und_kran(arbeitszeit=(4, NIE, NIE))
    lauf.ankunft = [0, 4]
    S.bei_ankunft(lauf, kran)
    assert S.naechstes_ereignis(lauf, kran) == (4, S.RANG_FERTIG, 0)      # Fertig vor Ausfall vor Ankunft, alle bei 4
    kran.rest = 5
    assert S.naechstes_ereignis(lauf, kran)[:2] == (4, S.RANG_AUSFALL)
    kran.zustand, kran.reparatur_ende, kran.auftrag = REPARIERT, 4, -1
    assert S.naechstes_ereignis(lauf, kran)[:2] == (4, S.RANG_REPARATUR)  # Reparaturende vor Ankunft
    assert (S.RANG_FERTIG, S.RANG_AUSFALL, S.RANG_REPARATUR, S.RANG_ANKUNFT) == (0, 1, 2, 3)


def test_protokoll_markiert_verlorene_arbeit():
    e = liste(M1, GLEICH, protokoll=True)
    teile = [(t["von"], t["bis"], t["art"]) for t in e.segmente]
    assert teile == [(0, 4, "verloren"), (4, 6, "reparatur"), (6, 9, "verloren"), (9, 11, "reparatur"), (11, 17, "arbeit")]
    fort = liste(M1, FORTSETZEN, protokoll=True)
    assert [(t["von"], t["bis"], t["art"]) for t in fort.segmente] == [(0, 4, "arbeit"), (4, 6, "reparatur"), (6, 8, "arbeit")]


def test_protokoll_markiert_auch_fruehere_teile_desselben_versuchs():
    """Kalenderuhr: Nach dem Neubeginn im Leerlauf gibt es keinen Auftrag; verloren sind nur Teile des getroffenen Versuchs."""
    e = S.simuliere([0, 0], [3, 5], [3, 4, NIE], [2, 2], GLEICH, art=KALENDER, protokoll=True)
    teile = [(t["art"], t["auftrag"], t["von"], t["bis"]) for t in e.segmente]
    assert teile == [("arbeit", 0, 0, 3), ("reparatur", 1, 3, 5), ("verloren", 1, 5, 9), ("reparatur", 1, 9, 11),
                     ("arbeit", 1, 11, 16)]


ZAEHLER_INSTANZEN = 600


def gleich_wie(a: S.Ergebnis, b: S.Ergebnis) -> bool:
    return (all(np.array_equal(getattr(a, k), getattr(b, k)) for k in ("beginn", "ende", "versuche", "verloren"))
            and a.ausfaelle == b.ausfaelle)


def test_stoerungsweise_rechnung_gleich_der_ereignisliste_und_jeder_zweig_laeuft():
    zweige = {"gleichstand_fertig_ausfall": 0, "mehrfach_ausfall": 0, "ausfall_ohne_arbeit": 0, "ankunft_gleich_ende": 0,
              "wartet": 0, "leerlauf": 0}
    abweichend = {("fortsetzen", "neu"): 0, ("neu", "gleich"): 0, ("fortsetzen", "gleich"): 0}
    for seed in range(ZAEHLER_INSTANZEN):
        ankunft, dauer, arbeit, rep, neu = zufallsinstanz(seed)
        ergebnisse = {}
        for regel in REGELN:
            a = S.simuliere(ankunft, dauer, arbeit, rep, regel, neu, protokoll=True)
            b = S.rechne_stoerungsweise(ankunft, dauer, arbeit, rep, regel, neu)
            assert gleich_wie(a, b), (seed, regel)
            ergebnisse[regel] = a
            enden = set(a.ende.tolist())
            for t in a.segmente:
                if t["art"] == "reparatur" and t["von"] in enden:
                    zweige["gleichstand_fertig_ausfall"] += 1           # Ausfall im Augenblick eines Endes: erst fertig
            zweige["mehrfach_ausfall"] += int((a.versuche >= 3).any())
            zweige["ausfall_ohne_arbeit"] += int(((a.versuche > 1) & (a.verloren == 0)).any() and regel != FORTSETZEN)
            zweige["ankunft_gleich_ende"] += len(enden & set(ankunft))
            zweige["wartet"] += int((a.beginn > np.array(ankunft)).any())
            zweige["leerlauf"] += int((a.beginn[1:] > a.ende[:-1]).any())
        for p, q in abweichend:
            abweichend[(p, q)] += int(not gleich_wie(ergebnisse[p], ergebnisse[q]))
    assert all(v > 20 for v in zweige.values()), zweige
    assert all(v > 50 for v in abweichend.values()), abweichend       # keine Regel ist heimlich eine andere


def test_neubeginn_mit_fester_dauer_ist_bei_neu_und_gleich_dasselbe_mit_streuender_nicht():
    """Positivkontrolle zur erwarteten Nullspalte: bei fester Dauer liefern Neu ziehen und Gleiche Dauer dasselbe, bei streuender nicht."""
    for art, soll_gleich in (("fest", True), ("uni", False)):
        auf = Z.Auftraege(art, 0.36, 3000, 35)
        erg = {}
        for regel in (NEU, GLEICH):
            arbeit, rep = Z.uhren_des_krans(35, 1 / 60, 20 / 3)
            erg[regel] = S.simuliere(auf.ankunft, auf.dauer, arbeit, rep, regel, auf.neue_dauer)
        assert gleich_wie(erg[NEU], erg[GLEICH]) is soll_gleich, art


@pytest.mark.parametrize("art", ["exp", "fest", "uni", "erlang", "logn"])
@pytest.mark.parametrize("regel", REGELN)
def test_beide_wege_gleich_auf_gezogenen_auftraegen_in_ticks(art, regel):
    auf = Z.Auftraege(art, 0.36, 4000, 11)
    e = {}
    for name, funktion in (("liste", S.simuliere), ("stoerung", S.rechne_stoerungsweise)):
        arbeit, rep = Z.uhren_des_krans(11, 1 / 9, 1.0)          # häufige Ausfälle, viele Wiederholungen
        e[name] = funktion(auf.ankunft, auf.dauer, arbeit, rep, regel, auf.neue_dauer)
    assert gleich_wie(e["liste"], e["stoerung"])
    assert e["liste"].ausfaelle > 500


def test_zugaenge_in_reihenfolge_und_jede_zeit_nichtnegativ():
    auf = Z.Auftraege("exp", 0.36, 2000, 3)
    arbeit, rep = Z.uhren_des_krans(3, 1 / 60, 20 / 3)
    e = S.simuliere(auf.ankunft, auf.dauer, arbeit, rep, GLEICH)
    assert np.all(e.beginn >= auf.ankunft) and np.all(e.ende - e.beginn >= auf.dauer)
    assert np.all(e.beginn[1:] >= e.ende[:-1])                   # der Reihe nach, eine Station


def test_unbekannte_regel():
    with pytest.raises(ValueError):
        S.simuliere([0], [1], [NIE], [1], "x")
    with pytest.raises(ValueError):
        S.belegung_neubeginn(np.array([1]), [NIE], [1], FORTSETZEN, None)


def test_lindley_hand():
    beginn, ende = S.lindley(np.array([0, 1, 10]), np.array([5, 2, 3]))
    assert beginn.tolist() == [0, 5, 10] and ende.tolist() == [5, 7, 13]
