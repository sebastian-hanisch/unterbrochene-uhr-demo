"""AppTest: Standard, jedes Preset mit seinem Abnahmekriterium, jeder Button, jeder Regler an beiden Enden, die Ecken aller Regler (mit dem
schlimmsten Fall am Reglermaximum), die Regler in den Reitern und der Permalink."""

import os
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import uuh_constants as C
import uuh_evaluation as E
import uuh_presets as P

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import nachmessung as NM  # noqa: E402

APP_PATH = str(ROOT / "app.py")
TIMEOUT = int(os.environ.get("APPTEST_TIMEOUT", "300"))  # unter Last (parallele Läufe) reichen 180 s nicht immer
WAEHLER = ("selectbox", "radio", "select_slider", "slider", "number_input")
FEHLERWOERTER = ("widersprechen sich", "nicht verlässlich")
KURZ = {"n": "1000"}


def ohne_fehler(at, wo=""):
    assert not at.exception, (wo, [str(e) for e in at.exception])
    for meldung in at.error:
        assert not any(w in meldung.value for w in FEHLERWOERTER), (wo, meldung.value)


def frisch(**params) -> AppTest:
    at = AppTest.from_file(APP_PATH, default_timeout=TIMEOUT)
    for k, v in params.items():
        at.query_params[k] = v
    at.run()
    ohne_fehler(at, params)
    return at


def meldungen(at, art=None) -> list:
    arten = (art,) if art else ("success", "info", "warning", "error")
    return [x.value for a in arten for x in getattr(at, a)]


def kennzahl(at, label):
    return next(m for m in at.metric if m.label == label)


def test_app_laedt_mit_den_standardwerten():
    at = frisch()
    assert at.title[0].value.endswith("Die unterbrochene Uhr")
    assert kennzahl(at, "Fortsetzen: Durchlaufzeit exakt").value == "13,78 min"
    assert kennzahl(at, "Neu ziehen: Durchlaufzeit exakt").value == "13,78 min"
    assert kennzahl(at, "Gleiche Dauer: Durchlaufzeit exakt").value == "18,42 min"
    assert kennzahl(at, "Gleiche Dauer: Durchlaufzeit exakt").delta == "tatsächliche Auslastung 82,8 %"
    assert len(at.get("plotly_chart")) == 7
    assert any("Gegenprobe" in t or "stimmen bei allen drei Regeln überein" in t for t in meldungen(at, "success"))


ERWARTET = {
    "Kranwerte: drei Regeln, zwei Ergebnisse": [("warning", "„Gleiche Dauer“ liegt 33,7 % über „Fortsetzen“")],
    "Feste Dauer: neu ist gleich": [("warning", "„Neu ziehen“ und „Gleiche Dauer“ fallen zusammen (gleiches Mittel)"),
                                    ("info", "0 von 22 000 Aufträgen verschieden")],
    "Gleichverteilt: alle drei verschieden": [("warning", "(11,19 gegen 9,70 min)"), ("info", "Die drei Ereignisfolgen sind verschieden")],
    "Viele kurze Ausfälle: gleiche Dauer überlastet": [("error", "„Gleiche Dauer“ (Auslastung 102,9 %) überlastet den Kran"),
                                                       ("warning", "wächst in diesem Lauf sichtbar weiter")],
    "Wenige lange Ausfälle: Abstand unter 6 %": [("warning", "„Gleiche Dauer“ liegt 4,7 % über „Fortsetzen“")],
    "Fast volle Last (95 %)": [("warning", "(193,80 gegen 57,11 min)")],
}


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_preset_erfuellt_kriterium_und_zeigt_die_passenden_verdikte(name):
    k = NM.kriterium(name, E.analyse(E.settings_aus_preset(name)))
    assert k["exakt"] and k["lauf"] in (True, None)
    at = frisch()
    at.sidebar.button(key=f"preset_{name}").click().run()
    ohne_fehler(at, name)
    for art, wort in ERWARTET[name]:
        assert any(wort in t for t in meldungen(at, art)), (name, art, wort, meldungen(at, art))
    gleich = kennzahl(at, "Gleiche Dauer: Durchschnitt im Lauf")
    if name == "Viele kurze Ausfälle: gleiche Dauer überlastet":
        assert kennzahl(at, "Gleiche Dauer: Durchlaufzeit exakt").value == "überlastet"
        assert gleich.delta == "schätzt keinen Mittelwert"
    else:
        assert gleich.delta.endswith("min gegen exakt")


def test_jeder_button_ohne_fehler():
    labels = [b.label for b in frisch().button]
    assert len(labels) == len(C.PRESETS) + 1
    for index, label in enumerate(labels):
        at = frisch()
        at.button[index].click().run()
        ohne_fehler(at, label)


def regler(at, key):
    for art in WAEHLER:
        try:
            return getattr(at.sidebar, art)(key=key)
        except KeyError:
            continue
    raise AssertionError(key)


@pytest.mark.parametrize("state_key", list(P.SETTING_SPECS))
@pytest.mark.parametrize("rand", ["lo", "hi"])
def test_jeder_regler_der_seitenleiste_an_beiden_enden(state_key, rand):
    at = frisch(**KURZ)
    wert = getattr(P.SETTING_SPECS[state_key], rand)
    regler(at, state_key).set_value(wert).run()
    ohne_fehler(at, (state_key, rand))


@pytest.mark.parametrize("params", [
    pytest.param({"dauer": "exp", "reparatur": "1.0", "verf": "80", "last": "50", "n": "1000", "seed": "1"}, id="alle-minima"),
    pytest.param({"dauer": "erlang", "reparatur": "60.0", "verf": "99", "last": "95", "n": "50000", "seed": "9999"}, id="alle-maxima"),
    pytest.param({"dauer": "erlang", "reparatur": "1.0", "verf": "80", "last": "95", "n": "50000"}, id="schlimmster-fall"),
    pytest.param({"dauer": "fest", "reparatur": "60.0", "verf": "99", "last": "50", "n": "1000"}, id="kaum-ausfaelle"),
])
def test_ecken_aller_regler(params):
    frisch(**params)


def test_hinweis_wenn_das_vierte_moment_fehlt():
    at = frisch(dauer="exp", reparatur="1.0", verf="88", last="70", n="1000")
    assert any("E[C^4] unendlich" in t for t in meldungen(at, "warning"))
    assert any("20 von 20 Läufen liegen unter dem exakten Wert" in t for t in meldungen(at, "warning"))
    assert not any("E[C^4]" in t for t in meldungen(frisch(**KURZ)))


@pytest.mark.parametrize("params", [{}, {"n": "1000", "reparatur": "60.0", "verf": "99", "seed": "5"}])
def test_stoerungsregler_an_beiden_enden(params):
    at = frisch(**params)
    schieber = [s for s in at.main.slider]
    if not schieber:
        assert any("Störung" in t for t in meldungen(at, "info")) or any("Nur eine Störung" in c.value for c in at.caption)
        return
    assert len(schieber) == 1
    for rand in ("min", "max"):
        s = at.main.slider[0]
        s.set_value(int(getattr(s, rand))).run()
        ohne_fehler(at, (params, rand))


def test_regler_in_den_reitern():
    at = frisch(**KURZ)
    for n in C.PRUEF_LAENGEN:
        at.radio(key="pruef_laenge").set_value(n).run()
        ohne_fehler(at, n)
    exakt = {}
    for uhr in ("arbeit", "kalender"):
        at.radio(key="uhr_radio").set_value(uhr).run()
        ohne_fehler(at, uhr)
        exakt[uhr] = (kennzahl(at, "Zeit neben der Arbeit, exakt").value, kennzahl(at, "Zeit neben der Arbeit, im Lauf").value,
                      kennzahl(at, "Ausfälle im Lauf").value)
    assert exakt["arbeit"][0] == "11,78 min" and exakt["kalender"][0] == "12,44 min"
    assert exakt["arbeit"][1] != exakt["kalender"][1] and exakt["arbeit"][2] != exakt["kalender"][2]


def test_permalink_wird_uebernommen_begrenzt_und_gespiegelt():
    at = frisch(dauer="uni", reparatur="12", verf="85", last="60", n="5000", seed="7")
    assert at.sidebar.selectbox(key="dauer_select").value == "uni"
    assert at.sidebar.select_slider(key="reparatur_slider").value == 10.0
    assert at.sidebar.slider(key="verf_slider").value == 85 and at.sidebar.slider(key="last_slider").value == 60
    assert at.sidebar.select_slider(key="auftraege_slider").value == 5000
    assert at.sidebar.number_input(key="seed_input").value == 7
    assert at.query_params["reparatur"] in ("10.0", ["10.0"]) and at.query_params["dauer"] in ("uni", ["uni"])
    kaputt = frisch(dauer="logn", reparatur="x", verf="abc", seed="-3", n="1000")
    assert kaputt.sidebar.selectbox(key="dauer_select").value == C.DEFAULT_DAUER
    assert kaputt.sidebar.slider(key="verf_slider").value == C.DEFAULT_VERF
    assert kaputt.sidebar.number_input(key="seed_input").value == C.SEED_MIN


def test_neue_auftraege_aendern_den_seed_und_die_werte_im_lauf():
    at = frisch()
    vorher = kennzahl(at, "Fortsetzen: Durchschnitt im Lauf").value
    exakt = kennzahl(at, "Fortsetzen: Durchlaufzeit exakt").value
    next(b for b in at.sidebar.button if b.label.startswith("🎲")).click().run()
    ohne_fehler(at)
    assert at.sidebar.number_input(key="seed_input").value != C.DEFAULT_SEED
    assert kennzahl(at, "Fortsetzen: Durchschnitt im Lauf").value != vorher
    assert kennzahl(at, "Fortsetzen: Durchlaufzeit exakt").value == exakt


def test_ausklapper_in_der_vorgesehenen_reihenfolge():
    labels = [e.label for e in frisch(**KURZ).expander]
    wichtig = ["So funktionieren die drei Regeln", "🔧 Wie wir das erreichen", "⚠️ Annahmen, Grenzen und bekannte Probleme",
               "📐 Mathematische Formulierung"]
    assert [x for x in labels if x in wichtig] == wichtig and labels[-1] == wichtig[-1]


def test_reiter():
    namen = [t.label for t in frisch(**KURZ).tabs]
    assert namen[:5] == ["Welcher Test findet welche Verwechslung?", "Gleiche Verfügbarkeit, anderes Ergebnis",
                         "Wann läuft die Ausfalluhr?", "Der Mittelwert, den kein Lauf sieht", "Ein Lauf täuscht"]
    assert "✅ Gegenprobe" in namen
