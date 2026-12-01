"""Die unterbrochene Uhr - interaktive Konzept-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Linie „Ereignisdiskrete Simulation“: Ein Kran fällt aus. Was geschieht mit dem angefangenen Auftrag? Drei Regeln (fortsetzen, mit neu
gezogener Dauer beginnen, mit derselben Dauer beginnen) rechnen dieselben Aufträge, daneben stehen die exakten Werte. Aufbau nach
DEMO-PLAYBOOK.md (§2): fester Kopf, Presets in der Seitenleiste, Hauptansicht, Kernfrage, Experimente, Annahmen.

Lauffähig mit: streamlit run app.py
"""
# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)

import dataclasses
import json
from pathlib import Path

import streamlit as st

import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden, bevor einzelne Namen importiert werden

import uuh_constants as C
import uuh_evaluation as E
import uuh_exakt as X
import uuh_visualization as V
from uuh_layout import dunkles_design, kopf_css
from uuh_presets import (
    bounds,
    init_session_state_defaults,
    load_permalink_settings,
    randomize_seed,
    sidebar_presets,
    sync_query_params,
)
from uuh_regeln import ARBEITSZEIT, FORTSETZEN, GLEICH, KALENDER, NEU, REGELN, UHRARTEN

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

st.set_page_config(page_title="Die unterbrochene Uhr – Sebastian Hanisch", layout="wide")
zahl, prozent, gross = E.zahl, E.prozent, E.gross


@st.cache_data(show_spinner=False)
def _vorgerechnet():
    return json.loads((Path(__file__).resolve().parent / "precomputed_sweep.json").read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False, max_entries=24)
def _analyse(s):
    return E.analyse(s)


@st.cache_data(show_spinner=False, max_entries=24)
def _streifen(s):
    return E.zeitstreifen(s)


@st.cache_data(show_spinner=False, max_entries=24)
def _kurven(s):
    return E.kurve_last(s), E.kurve_reparatur(s, punkte=E.raster_reparatur()), E.kurve_reparatur(s)


@st.cache_data(show_spinner=False, max_entries=24)
def _einzellaeufe(s):
    return E.einzellaeufe(s)


@st.cache_data(show_spinner=False, max_entries=24)
def _lognormal(s):
    return E.lognormal_durchschnitte(s), E.lognormal_kappen(s)


def _ohne_wirkung(s, *felder):
    """Setzt Felder, von denen eine Rechnung nicht abhängt, auf den Standard, damit der Zwischenspeicher sie wiederfindet."""
    return dataclasses.replace(s, **{f: getattr(E.Settings(), f) for f in felder})


@st.cache_data(show_spinner=False, max_entries=24)
def _uhr(s, art_uhr):
    return E.uhr_exakt(s), E.uhr_lauf(s, art_uhr), E.zwei_stationen_tabelle(s)


@st.cache_data(show_spinner=False, max_entries=24)
def _gegenprobe(s):
    return E.gegenprobe_lauf(E.analyse(s))


# Fester Kopf: nur der Titel bleibt beim Scrollen oben (Stylesheet in uuh_layout.py).
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("🛠️ Die unterbrochene Uhr")
st.markdown(
    """
**Ein Kran fällt aus: Was geschieht mit dem angefangenen Auftrag?** Ein Simulator muss das festlegen. Er kann die Arbeit **fortsetzen**, mit einer **neu
gezogenen Dauer** beginnen oder **dieselbe Dauer** von vorn beginnen. Diese Demo aus der Linie „Ereignisdiskrete Simulation“ rechnet alle drei Regeln mit
denselben Aufträgen und stellt exakte Werte daneben. Alle Anlagenwerte sind **Annahmen**.

Die Frage schließt an „Schadet ‚schneller‘ nie?“ an: Dort wird nichts unterbrochen. Weiter unten stehen der Abschnitt **🚧 Wo die Annahmen enden**, der
Ausklapper **⚠️ Annahmen, Grenzen und bekannte Probleme** und die **📐 Mathematische Formulierung**.
"""
)

with st.expander("So funktionieren die drei Regeln", expanded=True):
    st.markdown(
        """
1. Ein Kran arbeitet Aufträge **der Reihe nach** ab. Er fällt nach einer zufälligen **Arbeitszeit** aus; die Reparatur beginnt sofort.
2. Der ausgefallene Kran **behält seinen Auftrag**. Nach der Reparatur arbeitet er an ihm weiter, und die **Regel** sagt, wie viel Arbeit noch fehlt.
3. Dieselben Ankünfte, ersten Dauern, Arbeitszeiten bis zum Ausfall und Reparaturdauern gelten für alle drei Regeln.

| Regel | Fachbegriff | Restarbeit nach der Reparatur | Bild einer Tätigkeit (ein Bild, keine Aussage über Kräne) |
|---|---|---|---|
| **Fortsetzen** | preemptive resume | was vorher noch fehlte; nichts geht verloren | eine Zählung, deren Stand notiert bleibt |
| **Neu ziehen** | preemptive repeat different | eine neu gezogene Dauer aus derselben Verteilung; die geleistete Arbeit ist verloren | eine Suche, die von vorn beginnt und diesmal kürzer oder länger dauern kann |
| **Gleiche Dauer** | preemptive repeat identical | dieselbe Dauer ganz; die geleistete Arbeit ist verloren | eine Übertragung, die nach einem Abbruch neu startet: gleich groß, also gleich lang |

Welche Regel zu einer wirklichen Tätigkeit passt, beantwortet keine Rechnung. Das ist eine Frage an die Tätigkeit.
"""
    )

st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

load_permalink_settings()
init_session_state_defaults()

with st.sidebar:
    sidebar_presets()  # Schnellstart oben, das aktive Preset ist hervorgehoben
    st.header("⚙️ Einstellungen")
    st.markdown("**Aufträge am Kran**")
    dauer = st.selectbox("Auftragsdauer (im Mittel 2 min)", list(C.DAUER_NAMEN), format_func=C.DAUER_NAMEN.get, key="dauer_select",
                         help="Die Verteilung der Dauer. Erlang-4: Summe aus vier exponentiellen Teilen, Variationskoeffizient 0,5.")
    last = st.slider("Auslastung in %, bezogen auf das Fortsetzen", *bounds("last_slider"), key="last_slider",
                     help="Legt die Ankunftsrate fest. Die anderen Regeln leisten weniger; ihre tatsächliche Auslastung steht daneben.")
    st.markdown("**Störungen**")
    verf = st.slider("Verfügbarkeit je Arbeitszeit in %", *bounds("verf_slider"), key="verf_slider",
                     help="Arbeitszeit zwischen zwei Ausfällen im Verhältnis zu Arbeitszeit plus Reparatur. Ausfälle gibt es nur "
                          "während der Arbeit.")
    reparatur = st.select_slider("Reparaturdauer im Mittel in min", options=list(C.REPARATUREN), format_func=E.reparatur_text,
                                 key="reparatur_slider",
                                 help="Bei fester Verfügbarkeit ändert sich mit der Reparaturdauer auch der Abstand der Störungen.")
    st.caption(f"Störung im Mittel alle {zahl(1 / X.ausfallrate(verf / 100, reparatur))} min Arbeit.")
    st.markdown("**Lauf**")
    auftraege = st.select_slider("Gezählte Aufträge im gezeigten Lauf", options=list(C.AUFTRAGSZAHLEN),
                                 format_func=lambda v: zahl(v, 0), key="auftraege_slider",
                                 help="Davor läuft ein Zehntel so viele Aufträge als Vorlauf mit (Start mit leerem Kran).")
    seed = st.number_input("Zufalls-Seed", *bounds("seed_input"), key="seed_input", step=1)
    st.button("🎲 Neue Aufträge generieren", width="stretch", on_click=randomize_seed)

sync_query_params({"dauer_select": dauer, "reparatur_slider": reparatur, "verf_slider": int(verf), "last_slider": int(last),
                   "auftraege_slider": auftraege, "seed_input": int(seed)})

settings = E.Settings(dauer, float(reparatur), int(verf), int(last), int(auftraege), int(seed))
vorgerechnet = _vorgerechnet()
kennung = "_".join(str(x) for x in (dauer, E.reparatur_text(reparatur), verf, last, auftraege, int(seed)))

with st.spinner("Drei Regeln rechnen dieselben Aufträge …"):
    a = _analyse(settings)

# --- Hauptansicht --------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🎯 Drei Regeln, dieselben Aufträge")
st.caption(f"Auftragsdauer {C.DAUER_NAMEN[dauer]}, Verfügbarkeit {verf} %, Störung im Mittel alle {zahl(1 / settings.b)} min Arbeit, "
           f"Reparatur im Mittel {E.reparatur_text(reparatur)} min (exponentiell), {zahl(settings.lam, 3)} Aufträge je Minute "
           f"({last} % bezogen auf das Fortsetzen).")
spalten = st.columns(3)
for spalte, r in zip(spalten, REGELN):
    z = a.zellen[r]
    with spalte:
        st.markdown(f"**{C.REGEL_NAMEN[r]}**")
        st.metric(f"{C.REGEL_NAMEN[r]}: Durchlaufzeit exakt", E.zelle_text(z),
                  delta=f"tatsächliche Auslastung {prozent(100 * z.auslastung)}" if z.status != "unendlich" else "kein endliches Mittel",
                  delta_color="off")
        # Delta immer als „Lauf minus exakt“, ohne Farbe: Ein einzelner Lauf ist weder besser noch schlechter als der exakte Wert.
        st.metric(f"{C.REGEL_NAMEN[r]}: Durchschnitt im Lauf", f"{gross(a.lauf[r]['durchlauf'], 2)} min",
                  delta=(f"{zahl(a.lauf[r]['durchlauf'] - z.durchlauf, 2, True)} min gegen exakt" if z.status == "ok"
                         else "schätzt keinen Mittelwert"), delta_color="off")
st.caption(f"Durchlaufzeit: von der Ankunft bis fertig. Gezählt sind {zahl(settings.auftraege, 0)} Aufträge nach "
           f"{zahl(settings.vorlauf, 0)} Aufträgen Vorlauf; alle drei Regeln sehen dieselben Ankünfte und ersten Dauern.")
art, text = E.verdict_lauf(a.zellen, a.lauf)
getattr(st, art)(text)
st.dataframe([{
    "Regel": C.REGEL_NAMEN[r],
    "Ausfälle im Lauf": zahl(a.lauf[r]["ausfaelle"], 0),
    "verlorene Arbeit in min": zahl(a.lauf[r]["verloren_min"]),
    "meiste Versuche eines Auftrags": zahl(a.lauf[r]["versuche_max"], 0),
} for r in REGELN], hide_index=True, width="stretch")
st.caption("Die drei Zähler gelten für den ganzen Lauf samt Vorlauf.")

# --- Zeitstreifen --------------------------------------------------------------------------------------------------------------------------

st.markdown("### Eine Störung nach der anderen")
with st.spinner("Die Ereignisliste schreibt die Zeitstreifen …"):
    streifen = _streifen(settings)
if streifen["anzahl"] < 1:
    st.info(f"In den ersten {zahl(streifen['auftraege'].n, 0)} Aufträgen fällt der Kran bei mindestens einer Regel nicht aus. "
            "Kürzere Reparaturen, eine geringere Verfügbarkeit oder ein anderer Zufalls-Seed zeigen eher Störungen.")
else:
    if streifen["anzahl"] > 1:
        k = st.slider("Störung Nummer", 1, streifen["anzahl"], 1, key=f"stoerung_{kennung}",
                      help="Die n-te Störung des Krans. Arbeitszeit bis dahin und Reparaturdauer sind in allen drei Regeln dieselben.")
    else:
        k = 1
        st.caption("Nur eine Störung ist in allen drei Regeln anwählbar.")
    fenster = E.streifen_fenster(streifen, k)
    st.plotly_chart(V.build_streifen(fenster, k), width="stretch", key="streifen_chart")
    info = fenster["info"]
    st.dataframe([{
        "Regel": C.REGEL_NAMEN[r],
        "Störung beginnt bei Minute": zahl(info[r]["zeit"] / 60000, 1),
        "trifft Auftrag": V.auftragsname(info[r]["auftrag"]),
        "seine erste Dauer in min": zahl(info[r]["dauer_min"], 2),
        "Reparatur in min": zahl(info[r]["reparatur_min"], 2),
        "Versuche bis fertig": zahl(info[r]["versuche"], 0),
        "verlorene Arbeit in min": zahl(info[r]["verloren_min"], 2),
        "fertig nach min": zahl(info[r]["fertig_nach_min"], 2),
    } for r in REGELN], hide_index=True, width="stretch")
    st.caption(f"Zeitstreifen aus der Ereignisliste über die ersten {zahl(streifen['auftraege'].n, 0)} Aufträge (anwählbar sind "
               f"höchstens {C.STREIFEN_STOERUNGEN} Störungen). Nach dem ersten Unterschied der Regeln trifft dieselbe Störung des "
               "Krans nicht mehr zwingend denselben Auftrag. Versuche und verlorene Arbeit zählen über die ganze Bearbeitung des "
               "getroffenen Auftrags.")

art, text = E.verdict_folgen(dauer, E.folgen_vergleich(a.ergebnisse), settings.auftraege + settings.vorlauf)
getattr(st, art)(text)
art, text = E.verdict_bestand(a.lauf[GLEICH]["bestand"], a.zellen[GLEICH])
getattr(st, art)(text)
st.caption("Ein wachsender Bestand in einem einzelnen Lauf belegt für sich keine Überlast. Über 200 Zufalls-Seeds verdoppelte er sich "
           "beim Preset mit 95 % Last (nicht überlastet) in 43 Läufen, beim Preset mit 1 min Reparatur (102,9 %, überlastet) nur in 150. "
           "Ob der Kran überlastet ist, sagt die exakte Auslastung.")

st.markdown("---")

# --- Kernfrage -----------------------------------------------------------------------------------------------------------------------------

st.markdown("## ❓ Wie viel macht die Regel aus?")
art, text = E.verdict_regeln(a.zellen)
getattr(st, art)(text)
st.dataframe([{
    "Regel": C.REGEL_NAMEN[r],
    "mittlere Fertigstellungsdauer in min": "unendlich" if a.zellen[r].status == "unendlich" else zahl(a.zellen[r].ec, 4),
    "tatsächliche Auslastung": prozent(100 * a.zellen[r].auslastung),
    "Wartezeit bis zum Beginn in min": zahl(a.zellen[r].warten, 2) if a.zellen[r].status == "ok" else "–",
    "Durchlaufzeit": E.zelle_text(a.zellen[r]),
} for r in REGELN], hide_index=True, width="stretch")
st.caption("Exakt, ohne Simulation: Momente der Fertigstellungsdauer (erster Beginn bis fertig) und die Formel von Pollaczek-Chintschin.")
if any(z.status == "ok" and not z.standardfehler_sinnvoll for z in a.zellen.values()):
    st.warning("Bei „Gleiche Dauer“ ist in dieser Einstellung E[C^4] unendlich. Das Mittel der Durchlaufzeit existiert, aber der "
               "Durchschnitt eines Laufs hat nicht die übliche Streuung der Größenordnung 1/√n. Standardfehler und "
               "Konfidenzintervalle aus Läufen haben hier nicht die gewohnte Bedeutung.")

kurve_l, kurve_r, tabelle_r = _kurven(settings)
links, rechts = st.columns(2)
with links:
    st.markdown("**Über die Auslastung** (alles andere wie eingestellt)")
    st.plotly_chart(V.build_kurve(kurve_l, "Auslastung in %, bezogen auf das Fortsetzen", settings.last), width="stretch",
                    key="kurve_last_chart")
with rechts:
    st.markdown("**Über die Reparaturdauer** (gleiche Verfügbarkeit und Last)")
    st.plotly_chart(V.build_kurve(kurve_r, "mittlere Reparaturdauer in min (log.)", settings.reparatur, log_x=True,
                                  punkte=C.REPARATUREN), width="stretch", key="kurve_reparatur_chart")
st.caption(f"Eine Linie endet, wo die Regel den Kran überlastet; Werte über {zahl(V.DECKEL_MIN, 0)} min sind nicht gezeichnet. Wo sich "
           "die dicke blaue und die gestrichelte Linie decken, liefern „Fortsetzen“ und „Neu ziehen“ dasselbe Mittel.")

st.markdown("---")

# --- Experimente ---------------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Fünf Experimente")
tab_test, tab_gleich, tab_uhr, tab_log, tab_lauf = st.tabs([
    "Welcher Test findet welche Verwechslung?", "Gleiche Verfügbarkeit, anderes Ergebnis", "Wann läuft die Ausfalluhr?",
    "Der Mittelwert, den kein Lauf sieht", "Ein Lauf täuscht"])

with tab_test:
    nw = vorgerechnet["nachweis"]
    meta = nw["meta"]
    st.markdown(
        f"""
Wer zwei Regeln verwechselt, will das in einem Test bemerken. Das **Prüfverfahren** hier: je Regel ein Lauf, die Durchlaufzeiten in
{meta['stapel']} Stapel geteilt. Gemeldet wird ein Unterschied, wenn die Mittel mehr als {zahl(meta['schranke_se'], 0)} Standardfehler auseinanderliegen.
**Gepaart** sehen beide Läufe dieselben Aufträge und Ausfälle, **ungepaart** unabhängige. Vorgerechnet an den Kranwerten (90 %, Reparatur 6,67 min,
80 %) mit {meta['wiederholungen']} Wiederholungen. Die Regler der Seitenleiste ändern diese Zahlen nicht; nur der Hinweis unter der Tabelle folgt der
eingestellten Auftragsdauer.
"""
    )
    laenge = st.radio("Aufträge je Lauf", list(meta["laengen"]), index=1, format_func=lambda v: zahl(v, 0), horizontal=True,
                      key="pruef_laenge")
    kran = E.Settings()
    zeilen = []
    for verteilung in C.DAUER_NAMEN:
        zellen = E.exakte_zellen(kran, verteilung)
        for p, q in C.PRUEF_PAARE:
            gleiches_gesetz = (verteilung == "exp" and (p, q) == (FORTSETZEN, NEU)) or (verteilung == "fest" and (p, q) == (NEU, GLEICH))
            schluessel = f"{p}-{q}|{laenge}"
            zeilen.append({
                "Verteilung": C.DAUER_NAMEN[verteilung],
                "Paar": f"{C.REGEL_NAMEN[p]} / {C.REGEL_NAMEN[q]}",
                "exakter Abstand der Mittel": ("keiner: dasselbe Gesetz" if gleiches_gesetz else
                                               prozent(E.abstand_prozent([zellen[p].durchlauf, zellen[q].durchlauf]))),
                "gepaart gemeldet": f"{nw['meldungen'][verteilung][schluessel + '|gepaart']} von {meta['wiederholungen']}",
                "ungepaart gemeldet": f"{nw['meldungen'][verteilung][schluessel + '|ungepaart']} von {meta['wiederholungen']}",
            })
    st.dataframe(zeilen, hide_index=True, width="stretch")
    st.markdown(f"**Für die eingestellte Auftragsdauer ({C.DAUER_NAMEN[dauer]}):**")
    art, text = E.verdict_nachweis(nw["meldungen"][dauer], dauer, int(laenge), meta["wiederholungen"])
    getattr(st, art)(text)
    st.markdown("**Kontrolle: Wie oft meldet das Verfahren einen Unterschied, wo keiner ist?** Dieselbe Regel gegen sich selbst, zwei "
                "unabhängige Läufe.")
    st.dataframe([{
        "Verteilung": C.DAUER_NAMEN[v], "Regel": C.REGEL_NAMEN[r],
        **{f"{zahl(n, 0)} Aufträge": f"{nw['meldungen'][v][f'kontrolle-{r}|{n}']} von {meta['wiederholungen']}" for n in meta["laengen"]},
    } for v in C.DAUER_NAMEN for r in REGELN], hide_index=True, width="stretch")
    kontrolle = {n: [nw["meldungen"][v][f"kontrolle-{r}|{n}"] for v in C.DAUER_NAMEN for r in REGELN] for n in meta["laengen"]}
    kurz, mittel, lang = meta["laengen"]
    st.markdown(
        f"Bei einem richtigen Standardfehler aus {meta['stapel']} Stapeln wären rund 5 bis 6 % Fehlalarme zu erwarten, also etwa 11 bis 12 von "
        f"{meta['wiederholungen']}. Bei {zahl(kurz, 0)} Aufträgen sind es {min(kontrolle[kurz])} bis {max(kontrolle[kurz])}: weit mehr. "
        f"Bei {zahl(mittel, 0)} Aufträgen sind es {min(kontrolle[mittel])} bis {max(kontrolle[mittel])}, bei {zahl(lang, 0)} "
        f"{min(kontrolle[lang])} bis {max(kontrolle[lang])}. Die ungepaarten Meldequoten sind gegen diese Zahlen zu lesen; für das gepaarte Verfahren "
        f"zeigt das Paar mit gleichem Gesetz (exponentiell) die Fehlalarme. Eine Deutung, nicht "
        f"gemessen: Bei {zahl(kurz // meta['stapel'], 0)} Aufträgen je Stapel sind benachbarte Stapel noch korreliert, und der "
        "Standardfehler wird zu klein."
    )
    st.markdown(
        """
Die beiden blinden Stellen folgen aus der Theorie. Bei **exponentieller** Dauer ist die Restdauer nach jeder Unterbrechung wieder exponentiell verteilt
(Gedächtnislosigkeit): Fortsetzen und Neuziehen haben für Beginn, Ende und Durchlaufzeit dasselbe Gesetz (nicht für die verlorene Arbeit). Bei **fester** Dauer ergibt Neuziehen dieselbe Dauer: Neu ziehen und Gleiche Dauer
liefern Lauf für Lauf dasselbe. Dass ein Verfahren eine Verwechslung bei einer Verteilung **sehen kann**, heißt nicht, dass es sie in einem Lauf
**findet**.
"""
    )

with tab_gleich:
    st.markdown(f"Gleiche **Verfügbarkeit** ({verf} %) und gleiche Last ({last} %), verschiedene Reparaturdauern. Mit kürzeren Reparaturen "
                f"kommen die Störungen entsprechend öfter. Auftragsdauer {C.DAUER_NAMEN[dauer]}.")
    st.dataframe([{
        "Reparatur in min": E.reparatur_text(z["x"]),
        "Störung alle … min Arbeit": zahl(z["abstand"]),
        **{C.REGEL_NAMEN[r]: E.zelle_text(z["zellen"][r]) for r in REGELN},
    } for z in tabelle_r], hide_index=True, width="stretch")
    art, text = E.verdict_reparatur(tabelle_r)
    getattr(st, art)(text)
    st.markdown("**Die Abkürzung „jede Dauer durch die Verfügbarkeit teilen“** statt Ausfälle zu simulieren: Sie trifft beim Fortsetzen "
                "die mittlere Fertigstellungsdauer, aber nicht ihre Streuung.")
    abk = E.abkuerzung_tabelle(settings)
    st.plotly_chart(V.build_abkuerzung(abk), width="stretch", key="abkuerzung_chart")
    st.dataframe([{
        "Reparatur in min": E.reparatur_text(z["reparatur"]),
        "Wartezeit mit Ausfällen (Fortsetzen)": f"{zahl(z['warten'], 2)} min",
        "Wartezeit mit der Abkürzung": f"{zahl(z['abkuerzung'], 2)} min",
        "Abkürzung daneben": prozent(z["fehler"], 1, True),
    } for z in abk], hide_index=True, width="stretch")
    art, text = E.verdict_abkuerzung(abk)
    getattr(st, art)(text)
    st.markdown(
        """
**Beim Fortsetzen ist das Lehrbuchwirkung:** Eine Station mit Poisson-Ankünften (M/G/1) wartet länger, wenn die Fertigstellungsdauer stärker streut,
und lange Reparaturen streuen sie stark. Dass Streuung Wartezeit erzeugt, ist das Thema von
[M/G/1 und Kingman](https://github.com/sebastian-hanisch/mg1-kingman-demo); dieser Reiter wendet denselben Mechanismus auf Ausfälle an.
"""
    )

with tab_uhr:
    st.markdown(
        f"""
Bisher läuft die **Ausfalluhr** nur während der Arbeit. Sie kann auch nach **Kalenderzeit** laufen: Dann fällt auch der leere Kran aus. Dieser Reiter
rechnet nur **exponentielle** Dauer und nur **Fortsetzen** (die Auftragsdauer der Seitenleiste wirkt hier nicht), mit Verfügbarkeit, Reparatur und Last
wie eingestellt. Beide Uhren haben dieselbe Ausfallrate {zahl(1000 * settings.b, 2)} je 1 000 min, gezählt in der Zeit, in der die Uhr läuft. Das heißt
nicht dasselbe: Mit der Kalenderuhr steht der Kran {100 - verf} % **aller** Zeit in Reparatur, mit der Arbeitszeituhr nur
{zahl(settings.last / 100 * (100 - verf))} % (Last mal Unverfügbarkeit).
"""
    )
    uhr_art = st.radio("Ausfalluhr für den Lauf unten", list(UHRARTEN), format_func=C.UHR_NAMEN.get, horizontal=True, key="uhr_radio")
    with st.spinner("Ketten und ein Lauf der Ereignisliste …"):
        uhr_exakt, uhr_lauf, stationen = _uhr(_ohne_wirkung(settings, "dauer"), uhr_art)
    m1, m2, m3 = st.columns(3)
    m1.metric("Zeit neben der Arbeit, exakt", f"{zahl(uhr_exakt[uhr_art]['ohne_arbeit'], 2)} min",
              delta=C.UHR_NAMEN[uhr_art].split(":")[0], delta_color="off")
    m2.metric("Zeit neben der Arbeit, im Lauf", f"{zahl(uhr_lauf['ohne_arbeit'], 2)} min",
              delta=f"{zahl(uhr_lauf['ohne_arbeit'] - uhr_exakt[uhr_art]['ohne_arbeit'], 2, True)} min gegen exakt", delta_color="off")
    m3.metric("Ausfälle im Lauf", zahl(uhr_lauf["ausfaelle"], 0), delta="samt Leerlauf bei der Kalenderuhr", delta_color="off")
    st.markdown("**Eine Station** (Zeit neben der Arbeit = Durchlaufzeit minus reine Bearbeitungszeit):")
    st.dataframe([{
        "Ausfalluhr": C.UHR_NAMEN[u], "Durchlaufzeit exakt": f"{zahl(uhr_exakt[u]['durchlauf'], 3)} min",
        "Zeit neben der Arbeit": f"{zahl(uhr_exakt[u]['ohne_arbeit'], 3)} min",
    } for u in (ARBEITSZEIT, KALENDER)], hide_index=True, width="stretch")
    art, text = E.verdict_uhr(uhr_exakt, settings.b, settings.reparatur)
    getattr(st, art)(text)
    st.markdown("**Zwei Stationen hintereinander**, dazwischen wenige Plätze. Station 1 hat immer Arbeit und arbeitet nur, solange hinter ihr ein "
                "Platz frei ist; die Plätze zählen den Platz an Station 2 mit. Durchsatz je Stunde, exakt aus der Markov-Kette:")
    st.dataframe([{
        "Plätze": z["plaetze"], "Arbeitszeituhr je Stunde": zahl(z["arbeit"], 2), "Kalenderuhr je Stunde": zahl(z["kalender"], 2),
        "Unterschied": prozent(z["unterschied"], 1, True),
    } for z in stationen], hide_index=True, width="stretch")
    st.caption("Mit der Arbeitszeituhr läuft die Uhr einer blockierten oder leeren Station nicht. Der Vergleich gilt für exponentielle "
               "Zeiten und Fortsetzen; auf andere Regeln und Verteilungen ist er nicht übertragen.")

with tab_log:
    st.markdown(
        r"""
Eine **lognormale** Dauer (Mittel 2 min, Variationskoeffizient 0,5) sieht harmlos aus. Mit **gleicher Dauer** von vorn ist ihre mittlere
Fertigstellungsdauer trotzdem **unendlich**: Bei fester Dauer $s$ ist sie $(e^{bs} - 1)(1/b + r)$, und $E[e^{bS}]$ ist für die lognormale
Verteilung bei jedem $b > 0$ unendlich. **Voraussetzung:** eine unbeschränkte lognormale Dauer. Ist die Dauer beschränkt, wie bei jeder
wirklichen Tätigkeit, ist das Mittel endlich. Die Aussage gilt dem Modell.
"""
    )
    kran_log = E.exakte_zellen(settings, "logn")
    st.markdown(f"Mit denselben lognormalen Dauern und den eingestellten Werten: Fortsetzen **{E.zelle_text(kran_log[FORTSETZEN])}**, "
                f"Neu ziehen **{E.zelle_text(kran_log[NEU])}**, Gleiche Dauer **kein endliches Mittel**.")
    with st.spinner("30 einzelne Läufe und die Integrale mit Kappgrenze …"):
        durchschnitte, kappen = _lognormal(_ohne_wirkung(settings, "dauer", "auftraege", "seed"))
    st.markdown("**Einzelne Läufe** verschiedener Länge. Jeder Punkt ist der Durchschnitt **eines** Laufs. Über die Läufe wird bewusst nicht "
                "gemittelt: Im Modell mit unbeschränkter Dauer gibt es kein Mittel, das sie schätzen. Der Zufallsgenerator selbst liefert "
                "höchstens rund 60 min; so lange Dauern kämen in Läufen dieser Länge auch ohne diese Grenze praktisch nie vor.")
    st.plotly_chart(V.build_lognormal(durchschnitte), width="stretch", key="lognormal_chart")
    st.caption(f"Je Länge {C.LOG_LAEUFE} Läufe mit festen Zufalls-Seeds {C.LOG_SEEDS[0]} bis {C.LOG_SEEDS[-1]}; die längste in diesen "
               f"{len(durchschnitte)} Läufen gezogene Dauer ist {zahl(max(z['laengste_dauer'] for z in durchschnitte))} min.")
    st.markdown("**Mit Kappgrenze** (die Dauer ist höchstens so lang): ein anderes Modell. Alle Momente der Fertigstellungsdauer sind endlich, die "
                "mittlere Durchlaufzeit nur bei einer Auslastung unter 100 %. Exakt integriert:")
    st.plotly_chart(V.build_kappen(kappen), width="stretch", key="kappen_chart")
    st.dataframe([{
        "Kappgrenze in min": zahl(k["kappe"], 0),
        "P(Dauer darüber) ohne Kappung": f"10^{zahl(k['log10_ueber'], 0)}",
        "mittlere Fertigstellungsdauer in min": gross(k["ec"], 2),
        "tatsächliche Auslastung": prozent(100 * k["zelle"].auslastung) if k["zelle"].auslastung < 10 else "über 1 000 %",
        "mittlere Durchlaufzeit": E.kappen_durchlauf_text(k),
    } for k in kappen], hide_index=True, width="stretch")
    art, text = E.verdict_lognormal(kappen)
    getattr(st, art)(text)
    st.markdown(
        """
Dauern, bei denen sich die gekappten Werte sichtbar ändern, zieht ein Lauf dieser Längen praktisch nie (zweite Spalte). Auch Durchschnitte, die mit
wachsender Länge zusammenrücken, lassen deshalb nicht erkennen, dass das unbeschränkte Modell keinen Mittelwert hat. Keiner von ihnen schätzt
einen Mittelwert dieses Modells.
"""
    )

with tab_lauf:
    st.markdown(f"**{C.EINZEL_LAEUFE} Läufe** je Regel mit den eingestellten Werten und {zahl(settings.auftraege, 0)} gezählten Aufträgen, "
                f"mit festen Zufalls-Seeds {C.EINZEL_SEEDS[0]} bis {C.EINZEL_SEEDS[-1]} (der Zufalls-Seed der Seitenleiste wirkt hier nicht).")
    with st.spinner("20 Läufe je Regel (bei vielen Ausfällen einige Sekunden) …"):
        einzel = _einzellaeufe(_ohne_wirkung(settings, "seed"))
    st.plotly_chart(V.build_einzellaeufe(einzel, a.zellen), width="stretch", key="einzel_chart")
    for r in REGELN:
        art, text = E.verdict_einzellauf(a.zellen[r], einzel[r], r)
        getattr(st, art)(text)

st.markdown("---")

# --- Wie wir das erreichen -----------------------------------------------------------------------------------------------------------------

with st.expander("🔧 Wie wir das erreichen"):
    tab_wege, tab_probe = st.tabs(["Rechenwege", "✅ Gegenprobe"])
    with tab_wege:
        st.markdown(
            """
1. **Ereignisliste** mit je einem Handler für Ankunft, Fertig, Ausfall und Reparaturende. Reihenfolge nach (Zeit, Rang der Ereignisart, laufende
   Nummer): Fertig 0, Ausfall 1, Reparaturende 2, Ankunft 3. Sie liefert die Zeitstreifen und rechnet die Kalenderuhr.
2. **Störungsweise Rechnung** ohne Ereignisliste: Beim Fortsetzen wird jede Störung dem Auftrag zugeordnet, in dessen Arbeitszeit sie fällt; bei den
   Neubeginn-Regeln wird nur am getroffenen Auftrag Versuch für Versuch gerechnet. Danach liefert die Lindley-Rekursion Beginn und Ende. Sie rechnet
   die Zahlen aus den Läufen mit der Arbeitszeituhr (außer den Zeitstreifen).
3. **Exakt:** Momente der Fertigstellungsdauer je Regel in geschlossener Form (bei gleichverteilter und lognormaler Dauer numerisch integriert), Formel von
   Pollaczek-Chintschin, Markov-Ketten für die Kalenderuhr und zwei Stationen.

Zufall: SplitMix64 mit je einem Strom für Ankünfte und erste Dauern, einem je Versuchsnummer für neu gezogene Dauern und zwei Strömen des Krans (Arbeitszeit
bis zum n-ten Ausfall, n-te Reparaturdauer). Logarithmus, Exponentialfunktion und Kosinus sind aus Grundrechenarten gebaut. Ziel: Ein Zufalls-Seed soll
auch auf anderen Plattformen dieselben Aufträge liefern.
"""
        )
    with tab_probe:
        st.markdown("**Zwei Rechenwege, dieselben Aufträge** (gewählter Lauf samt Vorlauf, Ausfalluhr nach Arbeitszeit):")
        with st.spinner("Die Ereignisliste rechnet den ganzen Lauf nach …"):
            probe = _gegenprobe(settings)
        art, text = E.verdict_gegenprobe(probe, settings.auftraege + settings.vorlauf)
        getattr(st, art)(text)
        st.caption("Beide Rechenwege stammen aus derselben Quelle; ein gemeinsamer Denkfehler wäre so nicht zu finden. Dagegen stehen die "
                   "exakten Werte unten und in den Tests ein Simulator, der die Regeln Tick für Tick aus den Annahmen nachspielt.")
        gp = vorgerechnet["gegenprobe"]
        st.markdown(f"**Exakt neben Simulation** an den Kranwerten, vorgerechnet: {gp['meta']['laeufe']} Läufe zu je "
                    f"{zahl(gp['meta']['gezaehlt'], 0)} gezählten Aufträgen je Zelle.")
        st.dataframe([{
            "Auftragsdauer": C.DAUER_NAMEN[z["art"]], "Regel": C.REGEL_NAMEN[z["regel"]], "exakt": f"{zahl(z['exakt'], 3)} min",
            "Simulation (Mittel)": f"{zahl(z['mittel'], 3)} min", "Standardfehler": f"{zahl(z['se'], 3)} min",
            "Abstand in Standardfehlern": zahl(z["abstand"], 1, True),
        } for z in gp["zeilen"]], hide_index=True, width="stretch")
        art, text = E.verdict_simulation(gp["zeilen"])
        getattr(st, art)(text)
        st.caption("Bei fester Dauer sind die Zeilen „Neu ziehen“ und „Gleiche Dauer“ gleich, weil beide dieselben Läufe sind. An den "
                   "Kranwerten ist E[C^4] für alle Zellen endlich.")

# --- Grenzen -------------------------------------------------------------------------------------------------------------------------------

st.subheader("🚧 Wo die Annahmen enden")
st.markdown(
    """
| Annahme | Was außerhalb gilt |
|---|---|
| Eine Station, der Reihe nach, ein ausgefallener Kran behält den Auftrag | Wechselt der Auftrag auf einen anderen Kran oder darf ein anderer vorziehen, ist das eine weitere Regel, die hier nicht gerechnet ist. |
| Ausfälle unabhängig von Auftrag und Last | **Ausfälle, die von der Last abhängen** (etwa häufiger bei voller Schlange), sind nicht gerechnet. |
| Kein Zwischenstand | Mit **Sicherungspunkten** ginge nur die Arbeit seit dem letzten Punkt verloren, eine Regel zwischen Fortsetzen und Gleiche Dauer. Sie ist hier nicht gerechnet. |
| Ausfälle der Ausfalluhr an den Kran gebunden | Die n-te Störung gehört zum Kran. Eine Bindung an den Auftrag wäre eine andere Modellwahl. |
"""
)
schicht = vorgerechnet["schicht"]["zeilen"]
st.markdown(
    "**Schichtende: dieselbe Frage ohne Ausfall.** Auch wenn die Besetzung sinkt, muss ein Simulator festlegen, was mit laufenden "
    "Abfertigungen geschieht. Gerechnet an einem eigenen kleinen Gate (Annahmen): Besetzungsblöcke im Wechsel mit 1,5 Ankünften je "
    "Minute auf 6 Spuren (75 % Last) und 0,6 je Minute auf 3 Spuren (60 %), Abfertigung exponentiell mit Mittel 3 min. Werden die "
    "überzähligen Abfertigungen unterbrochen und vorn eingereiht statt zu Ende geführt, steigt der Anteil mit mehr als 10 min Wartezeit "
    f"um {zahl(schicht[0]['punkte'], 2)} Prozentpunkte bei Blöcken von {schicht[0]['block']} min und um {zahl(schicht[-1]['punkte'], 2)} "
    f"bei {schicht[-1]['block']} min, und die mittlere Wartezeit um {prozent(schicht[0]['mehr_warten'])} bzw. "
    f"{prozent(schicht[-1]['mehr_warten'])} (Mittel aus 8 Läufen). Dafür entfällt die Mehrarbeit der überzähligen Spuren, die hier nicht "
    "als Kosten gezählt ist. Für andere Lasten ist das nicht gemessen."
)

with st.expander("⚠️ Annahmen, Grenzen und bekannte Probleme"):
    st.markdown(
        """
**Annahmen** (alle Werte sind angenommen, an keinem Betrieb gemessen):
* Ein Kran, eine Schlange, der Reihe nach; keine Reihenfolgewahl, keine Teilfortschritte. Ein ausgefallener Kran behält den Auftrag, die Reparatur
  beginnt sofort.
* Aufträge kommen als Poisson-Strom; die Dauer hat im Mittel 2 min.
* Ausfälle nach exponentiell verteilter Arbeitszeit, Reparaturdauer exponentiell. Ausfälle unabhängig von Auftrag und Last.
* **Auslastung** ist auf die Leistung beim Fortsetzen bezogen: Ankunftsrate = Auslastung × Verfügbarkeit / 2 min.
* **Zeit:** ganze Ticks von 1 ms, gezogene Dauern aufgerundet. Aufgerundete exponentielle Zeiten sind geometrisch verteilt und damit weiter gedächtnislos.
* **Vorrangregel:** (Zeit, Rang: Fertig 0, Ausfall 1, Reparaturende 2, Ankunft 3, laufende Nummer). Ist die Restarbeit gleich der Zeit bis zum Ausfall,
  wird der Auftrag **fertig**; der Ausfall trifft dann den nächsten Auftrag in dem Augenblick, in dem er beginnt.
* **Zufall:** Ankunft und erste Dauer gehören zum Auftrag, eine neu gezogene Dauer zum Paar (Auftrag, Versuch), die Arbeitszeit bis zum n-ten Ausfall und
  die n-te Reparaturdauer zum Kran. So sehen alle drei Regeln dieselben Aufträge. Nach dem ersten Unterschied trifft dieselbe Störung nicht mehr zwingend
  denselben Auftrag.
* Start mit leerem Kran; ein Zehntel so viele Aufträge wie gezählt läuft als Vorlauf mit.

**Grenzen:**
* Die Demo sagt nicht, welche Regel für einen wirklichen Kran richtig ist.
* „Kurze Ausfälle sind besser als lange“ gilt in den gerechneten Einstellungen durchgehend (über alle acht Reparaturdauern) nur beim Fortsetzen
  (bei exponentieller Dauer deshalb auch beim Neuziehen, dort hat der Zeitablauf dasselbe Gesetz). Einzelne Vergleiche zugunsten kürzerer
  Ausfälle gibt es auch bei den anderen Regeln.
* Die Meldequoten im Reiter „Welcher Test findet welche Verwechslung?“ gelten für das dort beschriebene Prüfverfahren und die Kranwerte. Andere
  Verfahren (etwa unabhängige Wiederholungen oder Vergleiche der Verteilung) sind nicht geprüft.
* Die Kalenderuhr ist nur für exponentielle Dauer und Fortsetzen verglichen.

**Bekannte Probleme und Unsicherheiten:**
* Ein einzelner Lauf streut stark, besonders bei hoher Last und langen Reparaturen.
* Bei „Gleiche Dauer“ mit exponentieller Dauer fehlt bei kurzen Reparaturen und niedriger Verfügbarkeit schon das vierte Moment der
  Fertigstellungsdauer; die App meldet das.
* Das Prüfverfahren mit Stapelmitteln meldet bei kurzen Läufen weit häufiger falsch als nominell.
* Werte, die für eine Gleitkommazahl zu groß sind, werden als solche benannt.
"""
    )

with st.expander("📐 Mathematische Formulierung"):
    st.markdown(
        """
**Lesehilfe.** Gegeben sind Verteilung der Dauer, Ausfallrate, Reparatur und Ankunftsrate; gesucht ist je Regel die mittlere Durchlaufzeit. Der Weg führt
über die **Fertigstellungsdauer** $C$: die Zeit vom ersten Beginn eines Auftrags bis zu seinem Ende.

| Symbol | Bedeutung |
|---|---|
| $S$ | Dauer eines Auftrags ohne Ausfälle |
| $b$ | Ausfälle je Minute Arbeit |
| $R$, $r$ | Reparaturdauer, exponentiell mit Mittel $r$ |
| $A$ | Verfügbarkeit je Arbeitszeit |
| $\\lambda$ | Ankunftsrate je Minute |
| $C$ | Fertigstellungsdauer |
| $W$, $T$ | Wartezeit bis zum ersten Beginn, Durchlaufzeit |
| $\\rho$ | tatsächliche Auslastung |

**Verfügbarkeit und Last:**
"""
    )
    st.markdown(r"$$A = \frac{1}{1 + b\,r}, \qquad \lambda = \text{Last} \cdot \frac{A}{E[S]}, \qquad \rho = \lambda\,E[C]$$")
    st.markdown("**Eine Station** (M/G/1 mit Fertigstellungsdauer; die $C$ sind unabhängig, weil die Arbeitszeit bis zum Ausfall "
                "gedächtnislos ist). Für $\\rho < 1$ gilt, falls $E[C^2]$ endlich ist:")
    st.markdown(r"$$T = W + E[C], \qquad W = \frac{\lambda\,E[C^2]}{2\,(1 - \rho)}$$")
    st.markdown("**Fortsetzen.** Gegeben $S$ ist die Zahl der Ausfälle Poisson-verteilt mit Mittel $bS$:")
    st.markdown(r"$$E[C] = E[S]\,(1 + b r), \qquad E[C^2] = E[S^2]\,(1 + b r)^2 + 2\,b\,r^2\,E[S]$$")
    st.markdown("**Neu ziehen.** Die Zahl $N$ der Fehlversuche ist geometrisch mit Erfolgswahrscheinlichkeit $p = E[e^{-bS}]$. Mit "
                "$U$ exponentiell mit Rate $b$ ist ein Fehlversuch $X = U + R$ unter der Bedingung $U < S$, der gelingende Versuch $Y = S$ "
                "unter $S \\le U$:")
    st.markdown(r"$$C = X_1 + \dots + X_N + Y$$")
    st.markdown("Alle $X_i$ und $Y$ sind unabhängig, also $E[C] = E[N]\\,E[X] + E[Y]$ und entsprechend die Varianz einer zufälligen Summe. "
                "Alle Momente sind endlich, wenn $S$ alle Momente hat.")
    st.markdown("**Gleiche Dauer.** Bei fester Dauer $s$ ist")
    st.markdown(r"$$E[C \mid S = s] = \left(e^{bs} - 1\right)\left(\tfrac{1}{b} + r\right)$$")
    st.markdown("und mit $k = 1/b + r$")
    st.markdown(r"$$E[C^2 \mid S = s] = 2\left(e^{bs} - 1\right)\left(\tfrac{1}{b^2} + \tfrac{r}{b} + r^2\right) + 2k^2\left(e^{bs} - 1\right)^2 - 2\,s\,k\,e^{bs}$$")
    st.markdown(
        """
**Existenz:** $E[C^m]$ ist genau dann endlich, wenn $E[e^{mbS}]$ endlich ist. Bei fester oder gleichverteilter Dauer immer; bei Erlang-4 für
$mb < 2$ je Minute; bei exponentieller Dauer mit Rate $a = 0{,}5$ je Minute für $mb < a$; bei lognormaler Dauer für kein $b > 0$.

Die mittlere Durchlaufzeit braucht $E[C^2]$. Damit der Durchschnitt eines langen Laufs die übliche Streuung der Größenordnung $1/\\sqrt{n}$ hat, braucht
es in dieser Warteschlange $E[C^4]$: In einer stationären GI/G/1 mit endlicher Varianz der Wartezeit ist die Summe der seriellen Korrelationen der
Wartezeiten genau dann endlich, wenn das vierte Moment der Bedienungsdauer endlich ist (Daley 1968, unten; von der Arbeit ist nur die Seite mit der
Kurzfassung eingesehen, die Aussage zum vierten Moment steht hier nach Sekundärquellen: EURANDOM-Bericht 2005-061 und W. Whitt zu schweren Tails,
dort nur die betreffenden Stellen).

**Kalenderuhr** (exponentielle Reparatur, Fortsetzen): Wer einen leeren Kran trifft, findet ihn mit Wahrscheinlichkeit $b/(\\lambda + b + 1/r)$ in Reparatur.
Das ist eine M/G/1-Schlange mit besonderer erster Bedienung, und es folgt
"""
    )
    st.markdown(r"$$T_{\text{Kalender}} = T_{\text{Arbeitszeit}} + \frac{b\,r^2}{1 + b\,r} = T_{\text{Arbeitszeit}} + r\,(1 - A)$$")
    st.markdown(
        """
Die Formel ist hier elementar hergeleitet und in den Tests gegen die Markov-Kette und eine Simulation geprüft.

**Literatur:** Asmussen, Fiorini, Lipsky, Rolski, Sheahan: *Asymptotic Behavior of Total Times For Jobs That Must Start Over If a Failure Occurs*,
[arXiv:0706.0403](https://arxiv.org/abs/0706.0403): Beim Neubeginn mit gleicher Dauer und unbeschränkter Dauer ist die Gesamtzeit immer heavy-tailed.
Daley, D. J. (1968): The serial correlation coefficients of waiting times in a stationary single server queue. *Journal of the Australian Mathematical
Society* 8, 683–699. Die Aussage zum Mittel bei lognormaler Dauer folgt aus der Formel oben. Pollaczek-Chintschin mit Fertigstellungsdauer ist
Lehrbuchstoff.
"""
    )

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zur Reihe: [Ereignisdiskrete Simulation: Uhr, Stau, Prüfung](https://sebastianhanisch.net/konzepte-ereignissimulation.html)."
)
