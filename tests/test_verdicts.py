"""Verdikte an von Hand gesetzten Werten: jede Schwelle der Art und jede Zahl im Text, Grammatik bei einem und mehreren."""

import math

import pytest

import uuh_evaluation as E
import uuh_exakt as X
from uuh_regeln import ARBEITSZEIT, FORTSETZEN, GLEICH, KALENDER, NEU


def zelle(t, rho=0.8, momente=math.inf):
    return X.Zelle("ok", rho, t - 2.0, t, 2.0, 5.0, momente)


def ueber(rho):
    return X.Zelle("ueberlastet", rho, math.inf, math.inf, 2.0, 5.0)


def unendlich():
    return X.Zelle("unendlich", math.inf, math.inf, math.inf, math.inf, math.inf, 0)


def zellen(f, n, g):
    return {FORTSETZEN: f, NEU: n, GLEICH: g}


# --- Regeln -------------------------------------------------------------------------------------------------------------------------------


def test_regeln_fallen_zusammen_unter_der_schwelle():
    art, text = E.verdict_regeln(zellen(zelle(10.0), zelle(10.01), zelle(10.049)))
    assert art == "success" and "fallen zusammen" in text and "0,49 %" in text and "Schwelle 0,5 %" in text


def test_regeln_schwelle_genau_erreicht_ist_abweichend():
    art, _ = E.verdict_regeln(zellen(zelle(10.0), zelle(10.0), zelle(10.0501)))
    assert art == "warning"


def test_regeln_weichen_ab_mit_zusammenfallendem_paar():
    art, text = E.verdict_regeln(zellen(zelle(10.0), zelle(10.0), zelle(12.5)))
    assert art == "warning" and "„Gleiche Dauer“ liegt 25,0 % über „Fortsetzen“" in text and "(12,50 gegen 10,00 min)" in text
    assert "„Fortsetzen“ und „Neu ziehen“ fallen zusammen (gleiches Mittel)" in text
    art, text = E.verdict_regeln(zellen(zelle(10.0), zelle(12.0), zelle(12.02)))
    assert "„Neu ziehen“ und „Gleiche Dauer“ fallen zusammen (Abstand 0,17 %)" in text


def test_regeln_alle_verschieden_ohne_paarsatz():
    _, text = E.verdict_regeln(zellen(zelle(10.0), zelle(11.0), zelle(12.0)))
    assert "fallen zusammen" not in text


def test_regeln_eine_ueberlastet_einzahl():
    art, text = E.verdict_regeln(zellen(zelle(10.0), zelle(10.0), ueber(1.029)))
    assert art == "error" and "„Gleiche Dauer“ (Auslastung 102,9 %) überlastet den Kran" in text
    assert "„Fortsetzen“ und „Neu ziehen“ fallen zusammen (Abstand 0,0 %)" in text


def test_regeln_zwei_ueberlastet_mehrzahl_und_nur_eine_stabil():
    art, text = E.verdict_regeln(zellen(zelle(36.0), ueber(1.143), ueber(1.341)))
    assert art == "error" and "überlasten den Kran" in text and "und „Gleiche Dauer“" in text
    assert "Ein endliches Mittel hat nur „Fortsetzen“: 36,00 min." in text


def test_regeln_ueberlastet_mit_abweichung_unter_den_uebrigen():
    _, text = E.verdict_regeln(zellen(zelle(8.0), zelle(12.0), ueber(1.1)))
    assert "Unter den übrigen liegt „Neu ziehen“ 50,0 % über „Fortsetzen“." in text


def test_regeln_unendlich():
    art, text = E.verdict_regeln(zellen(zelle(10.0), zelle(11.0), unendlich()))
    assert art == "error" and "Bei „Gleiche Dauer“ ist die mittlere Durchlaufzeit unendlich." in text


# --- Lauf ---------------------------------------------------------------------------------------------------------------------------------


def lauf(f, g):
    return {FORTSETZEN: {"durchlauf": f}, NEU: {"durchlauf": f}, GLEICH: {"durchlauf": g}}


def test_lauf_ueber_und_unter():
    art, text = E.verdict_lauf(zellen(zelle(10.0), zelle(10.0), zelle(12.0)), lauf(20.0, 23.0))
    assert art == "info" and "15,0 % über" in text and "exakt sind es +20,0 %" in text
    _, text = E.verdict_lauf(zellen(zelle(10.0), zelle(10.0), zelle(12.0)), lauf(20.0, 19.0))
    assert "5,0 % unter" in text


def test_lauf_ueberlastet_und_unendlich():
    art, text = E.verdict_lauf(zellen(zelle(10.0), zelle(10.0), ueber(1.1)), lauf(10.0, 100.0))
    assert art == "warning" and "ist überlastet" in text and "schätzt keinen Mittelwert" in text and "exakt sind es" not in text
    _, text = E.verdict_lauf(zellen(zelle(10.0), zelle(10.0), unendlich()), lauf(10.0, 100.0))
    assert "ohne endliches Mittel" in text


def test_lauf_ohne_viertes_moment():
    art, text = E.verdict_lauf(zellen(zelle(10.0), zelle(10.0), zelle(12.0, momente=3)), lauf(10.0, 11.0))
    assert art == "warning" and "E[C^4] hier unendlich" in text


# --- Folgen und Bestand -------------------------------------------------------------------------------------------------------------------


def folgen(a, b, c):
    return {(FORTSETZEN, NEU): a, (NEU, GLEICH): b, (FORTSETZEN, GLEICH): c}


def test_folgen_ein_gleiches_paar():
    art, text = E.verdict_folgen("fest", folgen(7, 0, 7), 1100)
    assert art == "info" and "„Neu ziehen“ und „Gleiche Dauer“ liefern in diesem Lauf dieselbe Ereignisfolge: 0 von 1 100" in text
    assert "„Fortsetzen“ und „Neu ziehen“: 7; „Fortsetzen“ und „Gleiche Dauer“: 7" in text


def test_folgen_alle_gleich_und_alle_verschieden():
    assert "Alle drei Regeln liefern" in E.verdict_folgen("fest", folgen(0, 0, 0), 5)[1]
    text = E.verdict_folgen("uni", folgen(1, 2, 3), 5)[1]
    assert "Die drei Ereignisfolgen sind verschieden" in text and "Wahrscheinlichkeitsgesetz" not in text
    assert "dasselbe Wahrscheinlichkeitsgesetz" in E.verdict_folgen("exp", folgen(1, 2, 3), 5)[1]


@pytest.mark.parametrize("h1,h2,rho,art,wort", [
    (10.0, 20.0, 1.03, "warning", "wächst in diesem Lauf sichtbar weiter"),
    (10.0, 19.9, 1.03, "warning", "sich der Bestand nicht"),
    (10.0, 40.0, 0.98, "info", "nicht überlastet"),
])
def test_bestand_schwelle_zweifach_und_ueberlast(h1, h2, rho, art, wort):
    z = ueber(rho) if rho >= 1 else zelle(10.0, rho)
    a, text = E.verdict_bestand((h1, h2), z)
    assert a == art and wort in text


def test_bestand_zahlen():
    _, text = E.verdict_bestand((4.0, 10.0), zelle(10.0, 0.828))
    assert "4,0 Aufträge" in text and "10,0 in der zweiten (2,50-fach)" in text and "82,8 %" in text


# --- Reparatur, Abkürzung, Uhr ----------------------------------------------------------------------------------------------------------


def reparatur_zeilen(f, n, g, xs=(1.0, 2.0, 5.0)):
    def z(w):
        return ueber(1.2) if w is None else zelle(w)

    return [{"x": x, "zellen": zellen(z(a), z(b), z(c))} for x, a, b, c in zip(xs, f, n, g)]


def test_reparatur_alle_steigend():
    art, text = E.verdict_reparatur(reparatur_zeilen((1, 2, 3), (4, 5, 6), (7, 8, 9)))
    assert art == "success" and "Bei „Fortsetzen“, „Neu ziehen“ und „Gleiche Dauer“ steigt" in text and "über alle 3" in text


def test_reparatur_u_form_mit_ueberlast_vorn():
    art, text = E.verdict_reparatur(reparatur_zeilen((1, 2, 3), (4, 5, 6), (None, 8, 9)))
    assert art == "warning" and "Bei „Gleiche Dauer“ gilt das nicht" in text and "bei 2 min" in text
    assert "die kürzeste Reparatur überlastet den Kran" in text


def test_reparatur_kleinste_vorn_aber_nicht_durchgehend():
    _, text = E.verdict_reparatur(reparatur_zeilen((1, 2, 3), (4, 6, 5), (7, 8, 9)))
    assert "Bei „Neu ziehen“ steigt die Durchlaufzeit nicht durchgehend; am kleinsten ist sie bei 1 min." in text


def test_reparatur_ohne_endliches_mittel():
    _, text = E.verdict_reparatur(reparatur_zeilen((1, 2, 3), (4, 5, 6), (None, None, None)))
    assert "hat keine der Reparaturdauern ein endliches Mittel" in text


def test_abkuerzung_text():
    art, text = E.verdict_abkuerzung([{"reparatur": 1.0, "fehler": -4.3}, {"reparatur": 60.0, "fehler": -73.0}])
    assert art == "warning" and "in allen 2 Fällen" in text and "um 4,3 % bei 1 min" in text and "um 73,0 % bei 60 min" in text


@pytest.mark.parametrize("kal,art", [(10.06, "warning"), (10.04, "info")])
def test_uhr_schwelle(kal, art):
    a, text = E.verdict_uhr({ARBEITSZEIT: {"ohne_arbeit": 10.0}, KALENDER: {"ohne_arbeit": kal}}, 1 / 60, 20 / 3)
    assert a == art and "b r² / (1 + b r) = 0,667 min" in text


# --- Einzelläufe, Nachweis, Gegenprobe, Simulation, lognormal ----------------------------------------------------------------------------


def test_einzellauf_zaehlt_unter_dem_exakten_wert_mit_grammatik():
    art, text = E.verdict_einzellauf(zelle(10.0), [9.0, 11.0, 12.0], GLEICH)
    assert art == "info" and "1 von 3 Läufen liegt unter dem exakten Wert" in text and "von 9,00 bis 12,00 min" in text
    assert "2 von 3 Läufen liegen unter" in E.verdict_einzellauf(zelle(10.0), [9.0, 9.5, 12.0], GLEICH)[1]
    assert "0 von 3 Läufen liegen unter" in E.verdict_einzellauf(zelle(10.0), [10.0, 11.0, 12.0], GLEICH)[1]


def test_einzellauf_ohne_mittel_und_ohne_viertes_moment():
    art, text = E.verdict_einzellauf(ueber(1.2), [1.0, 2.0], GLEICH)
    assert art == "error" and "Der Kran ist überlastet" in text and "exakt" not in text
    assert "Das Mittel ist unendlich" in E.verdict_einzellauf(unendlich(), [1.0, 2.0], GLEICH)[1]
    art, text = E.verdict_einzellauf(zelle(10.0, momente=2), [1.0, 2.0], GLEICH)
    assert art == "warning" and "kein üblicher Standardfehler" in text


def nachweis_zellen():
    return {f"{p}-{q}|100|{a}": i for i, (p, q, a) in enumerate(
        (p, q, a) for p, q in ((FORTSETZEN, NEU), (NEU, GLEICH), (FORTSETZEN, GLEICH)) for a in ("gepaart", "ungepaart"))}


def test_nachweis_blind_nur_bei_exp_und_fest():
    art, text = E.verdict_nachweis(nachweis_zellen(), "exp", 100, 200)
    assert art == "warning" and "Für „Fortsetzen“ gegen „Neu ziehen“ ist diese Verteilung blind" in text and "in 0 (gepaart) und 1" in text
    art, text = E.verdict_nachweis(nachweis_zellen(), "fest", 100, 200)
    assert "Für „Neu ziehen“ gegen „Gleiche Dauer“ ist diese Verteilung blind" in text and "in 2 (gepaart) und 3" in text
    art, text = E.verdict_nachweis(nachweis_zellen(), "uni", 100, 200)
    assert art == "info" and "blind" not in text and "„Neu ziehen“ gegen „Gleiche Dauer“: gepaart in 2, ungepaart in 3" in text


def test_gegenprobe_texte():
    gut = {r: {"abweichend": 0, "ausfaelle_gleich": True} for r in (FORTSETZEN, NEU, GLEICH)}
    assert E.verdict_gegenprobe(gut, 22000) == ("success", E.verdict_gegenprobe(gut, 22000)[1])
    assert "je 22 000 Aufträge" in E.verdict_gegenprobe(gut, 22000)[1]
    schlecht = dict(gut, neu={"abweichend": 0, "ausfaelle_gleich": False})
    art, text = E.verdict_gegenprobe(schlecht, 5)
    assert art == "error" and "widersprechen sich bei „Neu ziehen“" in text


def test_simulation_schwelle_drei_standardfehler():
    art, text = E.verdict_simulation([{"abstand": 1.0}, {"abstand": -3.0}])
    assert art == "success" and "2 von 2 Zellen" in text and "3,0 Standardfehler." in text
    art, text = E.verdict_simulation([{"abstand": 1.0}, {"abstand": -3.1}])
    assert art == "warning" and "1 von 2 Zellen" in text


def kappe(k, t, ec=2.27, status="ok", zu_gross=False):
    z = zelle(t) if status == "ok" else (ueber(1.5) if status == "ueberlastet" else unendlich())
    return {"kappe": k, "zelle": z, "ec": ec, "zu_gross": zu_gross}


def test_lognormal_haengt_an_der_kappgrenze():
    art, text = E.verdict_lognormal([kappe(20, 12.38), kappe(4000, 92.1), kappe(15000, 0, ec=3.8e28, status="ueberlastet")])
    assert art == "error" and "nur bei Auslastung unter 100 % endlich" in text and "Bei 20 min wären es 12,38 min" in text
    assert "bei 4 000 min 92,10 min" in text and "Ab 15 000 min Kappgrenze ist der Kran überlastet" in text and "3,8 · 10^28" in text


def test_lognormal_flach_ueber_alle_kappen():
    _, text = E.verdict_lognormal([kappe(20, 32.72, ec=2.23), kappe(20000, 32.72, ec=2.23)])
    assert "bleibt die mittlere Durchlaufzeit im gekappten Modell bei 32,72 min" in text and "hängt die mittlere Durchlaufzeit an ihr" not in text


def test_lognormal_alle_ueberlastet_und_nur_eine_stabil():
    _, text = E.verdict_lognormal([kappe(20, 0, status="ueberlastet"), kappe(60, 0, status="ueberlastet")])
    assert "Mit jeder der gezeigten Kappgrenzen ist der Kran überlastet" in text
    _, text = E.verdict_lognormal([kappe(20, 15.0), kappe(60, 0, ec=math.inf, status="ueberlastet")])
    assert "Bei 20 min Kappgrenze wären es 15,00 min Durchlaufzeit" in text and "zu groß für eine Gleitkommazahl." in text
    assert "Gleitkommazahl min" not in text


def test_kappen_durchlauf_text():
    assert E.kappen_durchlauf_text(kappe(1, 12.0)) == "12,00 min"
    assert E.kappen_durchlauf_text(kappe(1, 0, status="ueberlastet")) == "überlastet"
    assert E.kappen_durchlauf_text(kappe(1, 0, status="unendlich", zu_gross=True)).startswith("endlich, aber zu groß")


def test_zelle_text():
    assert E.zelle_text(zelle(13.777)) == "13,78 min"
    assert E.zelle_text(ueber(1.1)) == "überlastet" and E.zelle_text(unendlich()) == "Mittel unendlich"
