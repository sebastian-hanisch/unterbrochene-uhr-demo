"""Jede Zahl aus README und App-Text.

Zwei Ebenen: (1) Die Sätze der README werden aus den vorgerechneten Dateien (`precomputed_sweep.json`, `tools/nachmessung.json`) und aus
den exakten Rechnungen neu gebildet und wörtlich gesucht, dazu die Schwellen selbst geprüft. (2) Stichproben aus den Dateien werden mit
dem Code der Demo neu gerechnet. Zufall und Simulation sind plattformfest (Ganzzahlen und Grundrechenarten); die Gleitkomma-Auswertungen
werden mit relativer Toleranz verglichen. Nicht neu gerechnet werden die vollen Messreihen und die Rechenzeiten.
"""

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import uuh_constants as C
import uuh_evaluation as E
import uuh_exakt as X
import uuh_pruefung as P
import uuh_schicht as G
from uuh_regeln import FORTSETZEN, GLEICH, NEU, REGELN

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import generate_precomputed as GP  # noqa: E402
import nachmessung as NM  # noqa: E402

README = (ROOT / "README.md").read_text(encoding="utf-8")
APP = (ROOT / "app.py").read_text(encoding="utf-8")
APPTEXT = " ".join(" ".join(k.value for k in ast.walk(ast.parse(APP)) if isinstance(k, ast.Constant) and isinstance(k.value, str)).split())
VOR = json.loads((ROOT / "precomputed_sweep.json").read_text(encoding="utf-8"))
NACH = json.loads((ROOT / "tools" / "nachmessung.json").read_text(encoding="utf-8"))
KRAN = E.Settings()
z = E.zahl


def in_readme(*teile):
    flach = " ".join(README.split())
    for t in teile:
        assert " ".join(t.split()) in flach, t


def in_app(*teile):
    for t in teile:
        assert " ".join(t.split()) in APPTEXT, t


def mehr(a, b):
    return 100 * (a / b - 1)


def test_kranwerte_tabelle():
    namen = {"exp": "exponentiell", "fest": "fest", "uni": "gleichverteilt", "erlang": "Erlang-4"}
    for art, name in namen.items():
        zellen = E.exakte_zellen(KRAN, art)
        zeile = " | ".join(f"{z(c.durchlauf, 2)} min ({z(100 * c.auslastung)} %)" for c in zellen.values())
        in_readme(f"| {name} | {zeile} |")
    logn = E.exakte_zellen(KRAN, "logn")
    assert logn[GLEICH].status == "unendlich"
    in_readme(f"| lognormal | {z(logn[FORTSETZEN].durchlauf, 2)} min | {z(logn[NEU].durchlauf, 2)} min | **kein endliches Mittel** |")
    e, f = E.exakte_zellen(KRAN, "exp"), E.exakte_zellen(KRAN, "fest")
    in_readme(f"**{z(e[FORTSETZEN].durchlauf, 2)} min** beim Fortsetzen und beim Neuziehen und **{z(e[GLEICH].durchlauf, 2)} min** bei "
              f"gleicher Dauer (+{z(mehr(e[GLEICH].durchlauf, e[FORTSETZEN].durchlauf))} %)",
              f"auch bei fester Dauer (+{z(mehr(f[GLEICH].durchlauf, f[FORTSETZEN].durchlauf))} %)")
    assert mehr(f[GLEICH].durchlauf, f[FORTSETZEN].durchlauf) > 5 and mehr(e[GLEICH].durchlauf, e[FORTSETZEN].durchlauf) > 5


def test_lasttabelle():
    for art, name in (("exp", "exponentiell"), ("fest", "fest"), ("uni", "gleichverteilt"), ("erlang", "Erlang-4")):
        werte = []
        for last in (50, 70, 80, 90, 95):
            zellen = E.exakte_zellen(E.Settings(art, last=last))
            werte.append(f"+{z(mehr(zellen[GLEICH].durchlauf, zellen[FORTSETZEN].durchlauf))} %")
        in_readme(f"| {name} | " + " | ".join(werte) + " |")
    voll = E.exakte_zellen(E.Settings(last=95))
    in_readme(f"Bei exponentieller Dauer und 95 % sind es {z(voll[FORTSETZEN].durchlauf, 2)} gegen {z(voll[GLEICH].durchlauf, 2)} min.")


def test_reparaturtabelle():
    zeilen = E.kurve_reparatur(KRAN)
    in_readme("| Fortsetzen (= Neu ziehen) | " + " | ".join(z(r["zellen"][FORTSETZEN].durchlauf, 2) for r in zeilen) + " |")
    gleich = [r["zellen"][GLEICH] for r in zeilen]
    text = [f"überlastet ({z(100 * c.auslastung)} %)" if c.status == "ueberlastet" else z(c.durchlauf, 2) for c in gleich]
    in_readme("| Gleiche Dauer | " + " | ".join(text) + " |")
    for r in zeilen:
        assert r["zellen"][NEU].durchlauf == pytest.approx(r["zellen"][FORTSETZEN].durchlauf, rel=1e-8)


def test_kurze_ausfaelle_ueber_alle_reglerstaende():
    m, v = NACH["raster"]["monoton"], NACH["raster"]["kleinster_wert_bei_kuerzester"]
    assert all(m["fortsetzen"][a] == [920, 920] for a in C.DAUER_NAMEN)
    assert m["neu"]["exp"] == [920, 920] and all(m["neu"][a] == [0, 920] for a in ("fest", "uni", "erlang"))
    assert all(m["gleich"][a] == [0, 920] for a in C.DAUER_NAMEN) and all(v["gleich"][a] == 0 for a in C.DAUER_NAMEN)
    in_readme("je Verteilung 920 Paare aus Verfügbarkeit und Last, acht Reparaturdauern",
              "in allen 3 680 Fällen mit der Reparaturdauer", "(920 von 920,", "in 0 von je 920",
              "Bei gleicher Dauer steigt sie in 0 von 3 680", "in 0 von 3 680 Fällen die beste")
    assert (C.VERF_MAX - C.VERF_MIN + 1) * (C.LAST_MAX - C.LAST_MIN + 1) == 920 and len(C.REPARATUREN) == 8


def test_ganzes_raster_neu_gerechnet():
    """Alle 88 320 Zellen neu: Status, Momentordnung und die Frage nach den kurzen Ausfällen (die exakte Rechnung braucht wenige Sekunden)."""
    r = json.loads(json.dumps(NM.raster()))
    for schluessel in ("zahl", "monoton", "kleinster_wert_bei_kuerzester", "ohne_e4_arten", "ohne_e4_reparaturen",
                       "ohne_e4_verfuegbarkeit", "ohne_e4_last"):
        assert r[schluessel] == NACH["raster"][schluessel], schluessel


def test_abkuerzung_und_faktor():
    zeilen = {r["reparatur"]: r for r in E.abkuerzung_tabelle(KRAN)}
    in_readme(f"bei 6,67 min Reparatur {z(-zeilen[20 / 3]['fehler'])} % zu niedrig, bei 20 min {z(-zeilen[20.0]['fehler'])} %, bei "
              f"60 min {z(-zeilen[60.0]['fehler'])} %",
              f"bei 30 min Reparatur {z(zeilen[30.0]['warten'], 2)} min, bei 1 min {z(zeilen[1.0]['warten'], 2)} min (Faktor "
              f"{z(zeilen[30.0]['warten'] / zeilen[1.0]['warten'], 2)})")


def test_nachweistabelle_aus_der_vorrechnung():
    m = VOR["nachweis"]["meldungen"]
    meta = VOR["nachweis"]["meta"]
    assert (meta["wiederholungen"], meta["laengen"], meta["stapel"], meta["schranke_se"]) == (200, [1000, 10000, 50000], 20, 2.0)
    namen = {"exp": "exponentiell: gepaart / ungepaart", "fest": "fest", "uni": "gleichverteilt", "erlang": "Erlang-4"}
    for art, name in namen.items():
        zellen = []
        for p, q in C.PRUEF_PAARE:
            text = f"{m[art][f'{p}-{q}|10000|gepaart']} / {m[art][f'{p}-{q}|10000|ungepaart']}"
            if art == "exp" and (p, q) == (FORTSETZEN, NEU):
                text += " (dasselbe Gesetz)"
            if art == "fest" and (p, q) == (NEU, GLEICH):
                text += " (dieselben Läufe)"
            zellen.append(text)
        in_readme(f"| {name} | " + " | ".join(zellen) + " |")
    kontrolle = {n: [m[a][f"kontrolle-{r}|{n}"] for a in C.DAUER_NAMEN for r in REGELN] for n in meta["laengen"]}
    in_readme(f"bei 10 000 Aufträgen {min(kontrolle[10000])} bis {max(kontrolle[10000])} Meldungen, bei 50 000 {min(kontrolle[50000])} "
              f"bis {max(kontrolle[50000])}, **bei 1 000 Aufträgen {min(kontrolle[1000])} bis {max(kontrolle[1000])}**")
    assert min(kontrolle[1000]) >= 2 * 12 and max(kontrolle[10000]) <= 20 and max(kontrolle[50000]) <= 20
    assert all(m["fest"][f"neu-gleich|{n}|gepaart"] == 0 for n in meta["laengen"])
    ung, gep = m["uni"]["neu-gleich|10000|ungepaart"], m["uni"]["neu-gleich|10000|gepaart"]
    in_readme(f"in {ung} von 200 Wiederholungen", f"gepaart in {gep}, bei 50 000 Aufträgen gepaart in "
                                                  f"{m['uni']['neu-gleich|50000|gepaart']}",
              f"(bestätigt: {ung} von 200)", f"(bestätigt: {gep} gegen {ung})")
    assert ung < 100 and gep > ung                                    # die beiden vorab formulierten Erwartungen
    u = E.exakte_zellen(KRAN, "uni")
    in_readme(f"(exakt {z(u[NEU].durchlauf, 2)} gegen {z(u[GLEICH].durchlauf, 2)} min)")
    assert min(kontrolle[10000]) <= ung <= max(kontrolle[10000])      # "so oft wie in der Kontrolle"


def test_statistik_der_kontrolle_nominell_sechs_prozent():
    from scipy import stats
    assert 2 * stats.t.sf(2.0, df=19) == pytest.approx(0.06, abs=0.002)


@pytest.mark.parametrize("art", list(C.DAUER_NAMEN))
def test_erste_wiederholung_des_nachweises_neu_gerechnet(art):
    neu = P.urteile_einer_wiederholung(art, C.PRUEF_SEEDS_A[0], C.PRUEF_SEEDS_B[0])
    assert {k: bool(v) for k, v in neu.items()} == VOR["nachweis"]["erste_wiederholung"][art]


def test_kalenderuhr_und_zwei_stationen():
    for last, r, text in ((50, 20 / 3, None), (50, 30.0, None), (80, 20 / 3, None), (80, 30.0, None)):
        u = E.uhr_exakt(E.Settings(reparatur=r, last=last))
        assert u["kalender"]["durchlauf"] - u["arbeit"]["durchlauf"] == pytest.approx(r * 0.1, rel=1e-8)

    def p(last, r):
        u = E.uhr_exakt(E.Settings(reparatur=r, last=last))
        return f"+{z(mehr(u['kalender']['ohne_arbeit'], u['arbeit']['ohne_arbeit']))} %"

    in_readme(f"| 50 % | {p(50, 20 / 3)} | {p(50, 30.0)} |", f"| 80 % | {p(80, 20 / 3)} | {p(80, 30.0)} |")
    s = {x["plaetze"]: x for x in E.zwei_stationen_tabelle(KRAN)}
    in_readme(f"{z(s[1]['unterschied'])} % bei einem Platz, {z(s[2]['unterschied'])} % bei zwei, {z(s[3]['unterschied'])} % bei drei, "
              f"{z(s[5]['unterschied'])} % bei fünf, {z(s[10]['unterschied'])} % bei zehn".replace("-", "−"),
              f"{z(s[1]['arbeit'], 2)} je Stunde mit der Arbeitszeituhr")


def test_kalenderuhr_unabhaengig_von_der_last_ueber_den_reglerbereich():
    """Der Zusatz r (1 - A) aus der Markov-Kette an den Ecken von Last, Verfügbarkeit und Reparatur."""
    for last in (50, 80, 95):
        for a in (80, 90, 99):
            for r_min in (1.0, 20 / 3, 60.0):
                u = E.uhr_exakt(E.Settings(reparatur=r_min, verfuegbarkeit=a, last=last))
                assert u["kalender"]["durchlauf"] - u["arbeit"]["durchlauf"] == pytest.approx(r_min * (1 - a / 100), rel=1e-6)


@pytest.mark.parametrize("uhr", ["arbeit", "kalender"])
def test_anteil_der_zeit_in_reparatur_im_lauf(uhr):
    """App-Text: Mit der Kalenderuhr steht der Kran 1 - A aller Zeit in Reparatur, mit der Arbeitszeituhr Last mal (1 - A)."""
    s = E.Settings(last=50, auftraege=50000)
    auf = E.ziehe(s, art="exp")
    e = E.rechne_liste(s, auf, FORTSETZEN, uhr, protokoll=True)
    schluss = int(e.ende.max())
    in_reparatur = sum(min(t["bis"], schluss) - t["von"] for t in e.segmente if t["art"] == "reparatur" and t["von"] < schluss)
    soll = 0.1 if uhr == "kalender" else 0.5 * 0.1
    assert in_reparatur / schluss == pytest.approx(soll, rel=0.12)
    in_app("% **aller** Zeit in Reparatur, mit der Arbeitszeituhr nur")


def test_rechenzeit_des_hauptlaufs_unter_zwei_sekunden():
    zeiten = NACH["zeiten"]
    assert max(v for k, v in zeiten.items() if k.startswith("analyse_")) < 2.0
    in_readme("Der Hauptlauf aller drei Regeln braucht höchstens einige Zehntelsekunden")


def test_lognormal_kappen():
    k = {x["kappe"]: x for x in E.lognormal_kappen(KRAN)}

    def p(t):
        return f"10^{z(k[t]['log10_ueber'], 0)}"

    flach = [k[t] for t in (20, 60, 200, 1000, 3000)]
    assert {z(x["ec"], 2) for x in flach} == {z(k[20]["ec"], 2)}
    werte = [x["zelle"].durchlauf for x in flach]
    assert E.abstand_prozent(werte) < 0.01
    in_readme(f"| 20 bis 3 000 | {p(20)} bis {p(3000)} | {z(k[20]['ec'], 2)} min | {z(min(werte), 2)} bis {z(max(werte), 2)} min |")
    for t in (4000, 6000, 10000):
        in_readme(f"| {z(t, 0)} | {p(t)} | {z(k[t]['ec'], 2)} min | {E.gross(k[t]['zelle'].durchlauf, 2 if t == 4000 else 1)} min |")
    in_readme(f"| 15 000 | {p(15000)} | {E.gross(k[15000]['ec'], 1)} min | überlastet |")
    assert k[15000]["zelle"].status == "ueberlastet"


def test_lognormal_einzellaeufe():
    d = E.lognormal_durchschnitte(KRAN)
    assert len(d) == 30 and C.LOG_LAEUFE == 10
    teile = []
    for n in C.LOG_LAENGEN:
        w = [x["durchschnitt"] for x in d if x["laenge"] == n]
        teile.append((min(w), max(w)))
    (a, b), (c, e), (f, g) = teile
    in_readme(f"bei 1 000 Aufträgen zwischen {z(a)} und {z(b)} min, bei 10 000 zwischen {z(c)} und {z(e)} min, bei 50 000 zwischen "
              f"{z(f)} und {z(g)} min", f"die längste dabei gezogene Dauer war {z(max(x['laengste_dauer'] for x in d))} min")
    assert g - f < e - c < b - a                                    # "rücken zusammen"


def test_ein_lauf_taeuscht():
    kran = E.einzellaeufe(KRAN)[GLEICH]
    exakt = E.exakte_zellen(KRAN)[GLEICH].durchlauf
    in_readme(f"{z(min(kran), 2)} bis {z(max(kran), 2)} min um den exakten Wert {z(exakt, 2)} min; "
              f"{sum(w < exakt for w in kran)} davon darunter")
    s = E.Settings(reparatur=1.0, verfuegbarkeit=88, last=70, auftraege=1000)
    w = E.einzellaeufe(s)[GLEICH]
    c = E.exakte_zellen(s)[GLEICH]
    assert c.status == "ok" and not c.standardfehler_sinnvoll and all(x < c.durchlauf for x in w) and len(w) == 20
    in_readme(f"exakt {z(c.durchlauf, 2)} min, **alle 20 Läufe liegen darunter** ({z(min(w), 2)} bis {z(max(w), 2)} min)")


def test_raster_der_existenzgrenzen():
    r = NACH["raster"]
    zahlen = r["zahl"]
    in_readme(f"{z(zahlen['zellen'], 0)} Zellen", f"in {z(zahlen['ueberlastet'], 0)} Zellen überlastet",
              f"**{zahlen['ok_ohne_e4']} stabilen Zellen ist E[C^4] unendlich** (davon {zahlen['ok_ohne_e3']} ohne endliches E[C^3])",
              "Reparatur 1 oder 2 min, Verfügbarkeit 80 bis 88 % und Last 50 bis 74 %")
    assert zahlen["unendlich"] == 0 and r["ohne_e4_arten"] == [["exp", "gleich"]] and r["ohne_e4_reparaturen"] == [1.0, 2.0]
    assert r["ohne_e4_verfuegbarkeit"] == [80, 88] and r["ohne_e4_last"] == [50, 74]
    assert zahlen["zellen"] == 4 * 8 * 20 * 46 * 3


def test_gegenprobe_und_weitere_zellen():
    gp, weitere = VOR["gegenprobe"]["zeilen"], NACH["simulation"]["zeilen"]
    assert len(gp) == 12 and len(weitere) == 23
    assert (VOR["gegenprobe"]["meta"]["laeufe"], VOR["gegenprobe"]["meta"]["gezaehlt"]) == (24, 200_000)
    assert NACH["simulation"]["meta"] == NM.SIM and (NM.SIM["laeufe"], NM.SIM["gezaehlt"]) == (24, 200_000)
    g1, g2 = max(abs(x["abstand"]) for x in gp), max(abs(x["abstand"]) for x in weitere)
    assert g1 <= 3 and g2 <= 3
    in_readme(f"alle 12 Zellen höchstens {z(g1)} Standardfehler", "In 23 weiteren Zellen",
              f"ist der größte Abstand {z(g2)} Standardfehler")
    for x in gp:
        c = E.exakte_zellen(KRAN, x["art"])[x["regel"]]
        assert x["exakt"] == pytest.approx(c.durchlauf, rel=1e-9) and c.standardfehler_sinnvoll


@pytest.mark.parametrize("index", [0, 5, 11])
def test_stichprobe_der_gegenprobe_neu_gerechnet(index):
    x = VOR["gegenprobe"]["zeilen"][index]
    m = VOR["gegenprobe"]["meta"]
    neu = GP.gegenprobe_lauf(x["art"], x["regel"], m["erster_seed"], m["gezaehlt"], m["vorlauf"])
    assert neu == pytest.approx(x["erster_lauf"], rel=1e-9)


def test_schicht_zahlen():
    zeilen = {x["block"]: x for x in VOR["schicht"]["zeilen"]}
    in_readme(f"um {z(zeilen[60]['punkte'], 2)} Prozentpunkte bei 60-Minuten-Blöcken, {z(zeilen[30]['punkte'], 2)} bei 30 und "
              f"{z(zeilen[15]['punkte'], 2)} bei 15, und die mittlere Wartezeit um {z(zeilen[60]['mehr_warten'])} %, "
              f"{z(zeilen[30]['mehr_warten'])} % und {z(zeilen[15]['mehr_warten'])} %")
    assert max(x["punkte_max"] for x in zeilen.values()) < 5            # vorab erwartet waren mindestens 5 Punkte
    assert len(VOR["schicht"]["meta"]["seeds"]) == 8
    in_readme("1,5 Ankünften je Minute auf 6 Spuren (75 % Last) und 0,6 je Minute auf 3 Spuren (60 %)", "Mittel 3 min, 8 Läufe")
    assert G.RATEN == (1.5, 0.6) and G.SPUREN == (6, 3) and G.ABFERTIGUNG_MIN == 3.0 and G.GRENZE_MIN == 10.0
    assert [G.RATEN[i] * G.ABFERTIGUNG_MIN / G.SPUREN[i] for i in (0, 1)] == pytest.approx([0.75, 0.6])


def test_schicht_erster_seed_neu_gerechnet():
    """Block 15 min, erster Seed, mit einem Bruchteil der Zyklen: derselbe Anfang ergibt dieselbe Richtung; die gespeicherten Werte des
    vollen Laufs werden an einem kleineren Umfang nur auf Größenordnung geprüft."""
    voll = next(x for x in VOR["schicht"]["zeilen"] if x["block"] == 15)["erster_seed"]
    k = G.kennzahlen_gate(VOR["schicht"]["meta"]["seeds"][0], 15, 600)
    for regel in G.REGELN_SCHICHT:
        assert k[regel]["mittel"] == pytest.approx(voll[regel]["mittel"], rel=0.15)
        assert k[regel]["anteil_ueber"] == pytest.approx(voll[regel]["anteil_ueber"], abs=0.006)
    assert k["zurueck"]["mittel"] > k["beenden"]["mittel"] and k["zurueck"]["anteil_ueber"] > k["beenden"]["anteil_ueber"]


def test_presettabelle_und_seeds():
    p, s = NACH["presets"], NACH["seeds"]
    assert list(p) == list(C.PRESETS) == list(s)
    assert all(v["exakt"] for v in p.values()) and all(v["lauf"] in (True, None) for v in p.values())
    erfuellt = {n: s[n]["erfuellt"] for n in C.PRESETS}
    assert list(erfuellt.values()) == [200, 200, 200, 150, None, 200]
    namen = list(C.PRESETS)
    w1 = p[namen[0]]["werte"]["gleich_mehr_lauf"]
    h1, h2 = p[namen[3]]["werte"]["bestand_gleich"]
    l6 = p[namen[5]]["werte"]["durchlauf_lauf"]
    in_readme(f"| +{z(w1)} % | 200 |", f"| {z(h1)} → {z(h2)} | **150** |",
              f"{z(l6['gleich'], 2)} gegen {z(l6['fortsetzen'], 2)} min | 200 |",
              "sich nur in 150 von 200 Läufen",
              f"beim Preset mit 95 % Last in {s[namen[5]]['bestand_ab_2']} und beim Preset mit 60 min Reparatur in "
              f"{s[namen[4]]['bestand_ab_2']} von 200 Läufen",
              f"in {s[namen[4]]['gleich_negativ']} von 200 Seeds sogar unter")
    assert NM.SEEDS_200 == tuple(range(2000, 2200)) and "Seeds 2000 bis 2199" in README
    for name in namen:
        assert f"| {name} |" in README
    in_app(f"verdoppelte er sich beim Preset mit 95 % Last (nicht überlastet) in {s[namen[5]]['bestand_ab_2']} Läufen",
           f"nur in {s[namen[3]]['erfuellt']}")


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_preset_nachgerechnet(name):
    k = NM.kriterium(name, E.analyse(E.settings_aus_preset(name)))
    gespeichert = NACH["presets"][name]
    assert (k["exakt"], k["lauf"]) == (gespeichert["exakt"], gespeichert["lauf"])
    assert k["werte"]["verschieden"] == gespeichert["werte"]["verschieden"]
    for regel in REGELN:
        assert k["werte"]["durchlauf_lauf"][regel] == pytest.approx(gespeichert["werte"]["durchlauf_lauf"][regel], rel=1e-9)


@pytest.mark.parametrize("name,seed", [("Viele kurze Ausfälle: gleiche Dauer überlastet", 2003),
                                       ("Wenige lange Ausfälle: Abstand unter 6 %", 2100)])
def test_ein_seed_der_200_neu_gerechnet(name, seed):
    _, _, lauf, mehr_prozent, faktor, _ = NM._seed_teil((name, seed))
    assert -30 < mehr_prozent < 30000 and faktor > 0 and lauf in (True, False, None)


def test_reglertabelle_und_modell():
    in_readme("| Reparaturdauer im Mittel | 1, 2, 5, 6,67, 10, 20, 30, 60 min | 6,67 min |", "| Verfügbarkeit je Arbeitszeit | 80 bis 99 % | 90 % |",
              "| Auslastung bezogen auf das Fortsetzen | 50 bis 95 % | 80 % |", "| Gezählte Aufträge | 1 000 bis 50 000 | 20 000 |",
              "| Zufalls-Seed | 1 bis 9999 | 35 |", "ganze Ticks von 1 ms", "Fertig 0, Ausfall 1, Reparaturende 2, Ankunft 3",
              "ein Zehntel so viele Aufträge wie gezählt", "Zufalls-Seed 35", "20 000 gezählte Aufträge")
    assert C.VORLAUF_ANTEIL == 10 and C.MITTLERE_DAUER_MIN == X.T0 == 2.0


def test_testzahl_in_der_readme():
    lauf = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests"],
                          cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    anzahl = int(re.search(r"(\d+) tests collected", lauf.stdout).group(1))
    assert f"**Testzahl:** {anzahl} Tests" in README


def test_keine_planungsbegriffe_und_keine_verbotenen_woerter():
    for text in (README, APPTEXT):
        for wort in ("Vormessung", "Pflichtenheft", "AP 0", "Stück ", "geplant", "Saatwert", "trägt", "läuft lokal", "Schwanz",
                     "selbst entwickelt"):
            assert wort not in text, wort


def test_andere_demos_der_linie_nur_als_titel():
    for slug in ("schneller-schadet", "start-im-betrieb", "ereignisuhr-demo", "gleichzeitige-ereignisse", "simulator-pruefen"):
        assert slug not in README and slug not in APP, slug
