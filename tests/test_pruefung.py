"""Das Prüfverfahren mit Stapelmitteln und das Schichtende am Gate: Mini-Instanzen von Hand."""

import math

import numpy as np
import pytest

import uuh_constants as C
import uuh_pruefung as P
import uuh_schicht as G


def test_stapelmittel_hand():
    assert P.stapelmittel(np.arange(1.0, 8.0), 3).tolist() == [1.5, 3.5, 5.5]        # der Rest 7 fällt weg
    with pytest.raises(ValueError):
        P.stapelmittel(np.arange(3.0), 4)


def test_ungepaart_hand():
    a, b = np.array([1.0, 3.0]), np.array([5.0, 7.0])                                  # Mittel 2 und 6, je Standardfehler 1
    se = math.sqrt(2.0 / 2 + 2.0 / 2)
    assert 4.0 > 2 * se and P.trennt_ungepaart(a, b)
    assert not P.trennt_ungepaart(a, np.array([3.0, 5.0]))                             # Abstand 2 < 2 * 1,41


def test_gepaart_hand_erkennt_was_ungepaart_uebersieht():
    a = np.array([1.0, 9.0, 3.0, 11.0])
    b = a + np.array([0.9, 1.0, 1.1, 1.0])                                             # fast immer 1 mehr
    assert P.trennt_gepaart(a, b) and not P.trennt_ungepaart(a, b)


def test_identische_laeufe_werden_gepaart_nie_gemeldet():
    a = np.array([1.0, 2.0, 4.0])
    assert not P.trennt_gepaart(a, a.copy()) and not P.trennt_ungepaart(a, a.copy())
    assert P.trennt_gepaart(a, a + 1.0)                                                # gleiche Differenz ohne Streuung


def test_ausschnitt_nach_dem_vorlauf():
    assert P.ausschnitt_gezaehlt(np.arange(20), 10).tolist() == list(range(1, 11))


def test_urteile_einer_wiederholung_hat_alle_schluessel_und_bei_fester_dauer_gepaart_nie_neu_gegen_gleich():
    urteile = P.urteile_einer_wiederholung("fest", 1, 2, laengen=(400,))
    assert len(urteile) == 3 * 2 + 3
    assert urteile["neu-gleich|400|gepaart"] is False


def test_bestehen_auch_die_schwaechste_verdaechtige_variante():
    """Die Schwelle 0 meldet fast alles: Sie ist die schwächste verdächtige Variante und fällt in der Kontrolle auf."""
    a, b = P.stapel_eines_seeds("exp", 3, (2000,)), P.stapel_eines_seeds("exp", 4, (2000,))
    assert P.trennt_ungepaart(a[("fortsetzen", 2000)], b[("fortsetzen", 2000)], schranke=0.0)


# ---------------------------------------------------------------------- Schichtende


def test_schicht_hand_ohne_wechsel():
    """Zwei Spuren, Ankünfte bei 0, 1 und 12 mit Dauern 20, 15 und 5: Die dritte beginnt, wenn die zweite bei 16 fertig ist."""
    for regel in G.REGELN_SCHICHT:
        assert G.simuliere_gate([0, 1, 12], [20, 15, 5], 1000, regel, spuren=(2, 1)).tolist() == [20, 16, 21]


def test_schicht_hand_mit_wechsel():
    """Blocklänge 10: ab 10 eine Spur, ab 20 wieder zwei.
    beenden: Beide laufen zu Ende (20 und 16). Die dritte beginnt erst, wenn weniger als eine Spur belegt ist, also bei 20: fertig 25.
    zurueck: Bei 10 wird die jüngere (ab 1, 9 geleistet, Rest 6) unterbrochen und vorn eingereiht. Bei 20 endet die erste, die
    unterbrochene läuft weiter bis 26, die dritte bekommt mit der zweiten Spur ab 20 ihren Platz: fertig 25."""
    ankunft, dauer = [0, 1, 12], [20, 15, 5]
    assert G.simuliere_gate(ankunft, dauer, 10, "beenden", spuren=(2, 1)).tolist() == [20, 16, 25]
    assert G.simuliere_gate(ankunft, dauer, 10, "zurueck", spuren=(2, 1)).tolist() == [20, 26, 25]


def test_schicht_unterbrochen_wird_die_juengste_und_vorn_eingereiht():
    # Von 3 auf 1 Spur bei 10: die beiden jüngsten werden unterbrochen; die ältere der beiden kommt zuerst wieder dran.
    ende = G.simuliere_gate([0, 1, 2], [30, 30, 30], 10, "zurueck", spuren=(3, 1))
    assert ende[0] < ende[1] < ende[2]


def test_schicht_ankuenfte_haben_blockweise_die_angegebenen_raten():
    an = G.ankuenfte(5, 60, 100) / 60000.0
    block = (an // 60).astype(int)
    anzahl = np.bincount(block, minlength=1200)[:1200]
    assert anzahl[0::2].mean() == pytest.approx(90.0, rel=0.02) and anzahl[1::2].mean() == pytest.approx(36.0, rel=0.03)
    assert np.all(np.diff(an) >= 0)


def test_schicht_regeln_gleich_ohne_besetzungswechsel():
    ankunft = list(range(0, 400, 3))
    dauer = [7 + i % 5 for i in range(len(ankunft))]
    a = G.simuliere_gate(ankunft, dauer, 10 ** 9, "beenden")
    b = G.simuliere_gate(ankunft, dauer, 10 ** 9, "zurueck")
    assert a.tolist() == b.tolist()
    with pytest.raises(ValueError):
        G.simuliere_gate(ankunft, dauer, 10, "x")


def test_pruefseeds_liegen_ausserhalb_der_reglerseeds_und_ueberschneiden_sich_nicht():
    assert min(C.PRUEF_SEEDS_A) > C.SEED_MAX and not set(C.PRUEF_SEEDS_A) & set(C.PRUEF_SEEDS_B)
    assert len(C.PRUEF_SEEDS_A) == len(C.PRUEF_SEEDS_B) == C.PRUEF_WIEDERHOLUNGEN
