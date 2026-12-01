"""Die beiden Modellregeln: was mit dem angefangenen Auftrag geschieht und wann die Ausfalluhr läuft."""

import pytest

import uuh_regeln as G


def nie():
    raise AssertionError("hier darf nicht neu gezogen werden")


def test_fortsetzen_behaelt_dauer_und_rest_und_verliert_nichts():
    assert G.restarbeit_nach_ausfall(G.FORTSETZEN, 6, 2, nie) == (6, 2, 0)


def test_neu_ziehen_zieht_genau_einmal_und_verliert_die_geleistete_arbeit():
    gezogen = []

    def neu():
        gezogen.append(1)
        return 5

    assert G.restarbeit_nach_ausfall(G.NEU, 6, 2, neu) == (5, 5, 4)
    assert gezogen == [1]


def test_gleiche_dauer_beginnt_dieselbe_dauer_von_vorn():
    assert G.restarbeit_nach_ausfall(G.GLEICH, 6, 2, nie) == (6, 6, 4)


def test_ausfall_ohne_geleistete_arbeit_verliert_nichts():
    assert G.restarbeit_nach_ausfall(G.GLEICH, 6, 6, nie) == (6, 6, 0)
    assert G.restarbeit_nach_ausfall(G.NEU, 6, 6, lambda: 3) == (3, 3, 0)


def test_jede_regel_gibt_bei_gleichem_zustand_ein_eigenes_ergebnis():
    ergebnisse = {G.restarbeit_nach_ausfall(r, 6, 2, lambda: 5) for r in G.REGELN}
    assert len(ergebnisse) == 3


@pytest.mark.parametrize("art,zustand,laeuft", [
    ("arbeit", "arbeitet", True), ("arbeit", "frei", False), ("arbeit", "repariert", False),
    ("kalender", "arbeitet", True), ("kalender", "frei", True), ("kalender", "repariert", False),
])
def test_uhr_laeuft(art, zustand, laeuft):
    assert G.uhr_laeuft(art, zustand) is laeuft


def test_unbekannte_werte():
    for aufruf in (lambda: G.restarbeit_nach_ausfall("x", 1, 1, nie), lambda: G.uhr_laeuft("x", "frei"),
                   lambda: G.uhr_laeuft("arbeit", "x")):
        with pytest.raises(ValueError):
            aufruf()
