"""Plotly-Abbildungen. Alle Achsen sind gesperrt (fixedrange), damit Touch-Geräte beim Scrollen nicht am Diagramm hängen bleiben.
Die Legende steht über dem Diagramm (unter der Achse verdeckt sie Teilstriche und Achsentitel)."""

import math

import plotly.graph_objects as go
from plotly.subplots import make_subplots

import uuh_constants as C
from uuh_regeln import REGELN

DECKEL_MIN = 10_000.0          # Werte darüber werden in den Kurven nicht gezeichnet


def lock_axes(fig):
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    return fig


def _base(fig, height=360):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=70, b=40),
                      legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom"), plot_bgcolor="rgba(0,0,0,0)", separators=", ")
    return lock_axes(fig)


def _streifenart(teil: dict, nummer_fmt) -> tuple:
    if teil["art"] == "reparatur":
        return "Reparatur", C.FARBE_REPARATUR, ""
    if teil["art"] == "verloren":
        return "verlorene Arbeit", C.FARBE_VERLOREN, nummer_fmt(teil["auftrag"])
    return "Arbeit, die zählt", C.FARBE_ARBEIT, nummer_fmt(teil["auftrag"])


def auftragsname(j: int) -> str:
    return f"A{j + 1}"


def build_streifen(fenster: dict, k: int):
    """Drei Zeitstreifen untereinander (je Regel einer), Zeit in Minuten ab Beginn der k-ten Störung der jeweiligen Regel.
    Arbeit, die zählt, verlorene Arbeit und Reparaturen; die Beschriftung nennt den Auftrag."""
    titel = [C.REGEL_NAMEN[r] for r in REGELN]
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.1, subplot_titles=titel)
    gezeigt = set()
    breite = fenster["bis"] - fenster["von"]
    for zeile, r in enumerate(REGELN, start=1):
        gruppen = {}
        for teil in fenster["teile"][r]:
            name, farbe, text = _streifenart(teil, auftragsname)
            gruppen.setdefault((name, farbe), []).append((teil, text))
        for (name, farbe), eintraege in gruppen.items():
            laengen = [t["bis"] - t["von"] for t, _ in eintraege]
            fig.add_trace(go.Bar(
                y=["Kran"] * len(eintraege), x=laengen, base=[t["von"] for t, _ in eintraege], orientation="h", name=name,
                legendgroup=name, showlegend=name not in gezeigt, marker=dict(color=farbe, line=dict(color="white", width=1)),
                text=[text if laenge > breite / 45 else "" for (_, text), laenge in zip(eintraege, laengen)],
                textposition="inside", insidetextanchor="middle", textangle=0,
                customdata=[[t["von"], t["bis"], t["dauer"], "Reparatur" if t["art"] == "reparatur" else
                             f"{auftragsname(t['auftrag'])}, Versuch {t['versuch']}"] for t, _ in eintraege],
                hovertemplate="%{customdata[3]}: %{customdata[0]:.2f} bis %{customdata[1]:.2f} min "
                              "(%{customdata[2]:.2f} min)<extra>" + name + "</extra>"), row=zeile, col=1)
            gezeigt.add(name)
        fig.add_vline(x=0, line=dict(color="rgba(0,0,0,0.6)", width=1, dash="dot"), row=zeile, col=1)
    fig.update_xaxes(range=[fenster["von"], fenster["bis"]])
    fig.update_xaxes(title_text=f"Minuten seit Beginn der Störung {k} (je Regel zu ihrem eigenen Zeitpunkt)", row=3, col=1)
    fig.update_yaxes(showticklabels=False)
    fig.update_layout(barmode="overlay", uniformtext=dict(minsize=9, mode="hide"))
    fig = _base(fig, height=430)
    return fig


def _kurve_werte(zeilen: list, regel: str) -> list:
    werte = []
    for z in zeilen:
        zelle = z["zellen"][regel]
        werte.append(zelle.durchlauf if zelle.status == "ok" and zelle.durchlauf <= DECKEL_MIN else None)
    return werte


def build_kurve(zeilen: list, achse: str, marke: float, log_x: bool = False, punkte=None):
    """Exakte mittlere Durchlaufzeit je Regel (logarithmische Hochachse). Wo eine Regel überlastet ist, endet ihre Linie."""
    fig = go.Figure()
    xs = [z["x"] for z in zeilen]
    stil = {"fortsetzen": dict(width=5), "neu": dict(width=2.5, dash="dash"), "gleich": dict(width=2.5)}
    for r in REGELN:
        fig.add_trace(go.Scatter(x=xs, y=_kurve_werte(zeilen, r), mode="lines", name=C.REGEL_NAMEN[r], connectgaps=False,
                                 line=dict(color=C.FARBE_REGEL[r], **stil[r]),
                                 hovertemplate="%{x:.3g}: %{y:.2f} min<extra>" + C.REGEL_NAMEN[r] + "</extra>"))
    fig.add_vline(x=marke, line=dict(color="rgba(128,128,128,0.8)", width=1, dash="dot"))
    fig.update_yaxes(title_text="mittlere Durchlaufzeit in min (log.)", type="log")
    fig.update_xaxes(title_text=achse)
    if log_x:
        ticks = list(punkte)
        fig.update_xaxes(type="log", tickvals=ticks, ticktext=[f"{v:.3g}".replace(".", ",") for v in ticks])
    return _base(fig, height=420)


def build_abkuerzung(zeilen: list):
    """Wartezeit bis zum ersten Beginn über der Reparaturdauer: mit Ausfällen (Fortsetzen) und mit der Abkürzung."""
    xs = [z["reparatur"] for z in zeilen]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=[z["warten"] for z in zeilen], mode="lines+markers", name="Ausfälle, Fortsetzen (exakt)",
                             line=dict(color=C.FARBE_REGEL["fortsetzen"], width=3),
                             hovertemplate="Reparatur %{x:.3g} min: %{y:.2f} min<extra></extra>"))
    fig.add_trace(go.Scatter(x=xs, y=[z["abkuerzung"] for z in zeilen], mode="lines+markers",
                             name="Abkürzung: Dauer durch die Verfügbarkeit teilen",
                             line=dict(color=C.FARBE_REPARATUR, width=2, dash="dash"),
                             hovertemplate="Abkürzung: %{y:.2f} min<extra></extra>"))
    fig.update_xaxes(title_text="mittlere Reparaturdauer in min (log.)", type="log", tickvals=xs,
                     ticktext=[f"{v:.3g}".replace(".", ",") for v in xs])
    fig.update_yaxes(title_text="Wartezeit bis zum Beginn in min", rangemode="tozero")
    return _base(fig, height=380)


def build_einzellaeufe(werte: dict, zellen: dict):
    """Je Regel die Durchschnitte einzelner Läufe als Punkte und der exakte Wert als Strich (logarithmisch)."""
    fig = go.Figure()
    for i, r in enumerate(REGELN):
        w = werte[r]
        fig.add_trace(go.Scatter(x=w, y=[i + (k % 5 - 2) * 0.07 for k in range(len(w))], mode="markers", name=C.REGEL_NAMEN[r],
                                 marker=dict(color=C.FARBE_REGEL[r], size=8),
                                 hovertemplate="Lauf: %{x:.2f} min<extra>" + C.REGEL_NAMEN[r] + "</extra>"))
        z = zellen[r]
        if z.status == "ok":
            fig.add_trace(go.Scatter(x=[z.durchlauf, z.durchlauf], y=[i - 0.3, i + 0.3], mode="lines", showlegend=False,
                                     line=dict(color="rgba(0,0,0,0.85)", width=3),
                                     hovertemplate="exakt: %{x:.2f} min<extra></extra>"))
    fig.update_yaxes(tickvals=list(range(3)), ticktext=[C.REGEL_NAMEN[r] for r in REGELN], autorange="reversed")
    fig.update_xaxes(title_text="Durchschnitt der Durchlaufzeit je Lauf in min (log.); schwarzer Strich: exakt", type="log")
    return _base(fig, height=330)


def build_lognormal(zeilen: list):
    """Gleiche Dauer, lognormal: der Durchschnitt einzelner Läufe je Länge. Es wird bewusst nichts über die Läufe gemittelt."""
    fig = go.Figure()
    laengen = sorted({z["laenge"] for z in zeilen})
    for i, n in enumerate(laengen):
        w = [z for z in zeilen if z["laenge"] == n]
        name = f"{n:,} Aufträge".replace(",", " ")
        fig.add_trace(go.Scatter(x=[z["durchschnitt"] for z in w], y=[i + (k % 5 - 2) * 0.07 for k in range(len(w))],
                                 mode="markers", name=name, marker=dict(size=9),
                                 customdata=[[z["laengste_dauer"]] for z in w],
                                 hovertemplate="Durchschnitt dieses Laufs: %{x:.2f} min; längste Dauer %{customdata[0]:.1f} min"
                                               "<extra></extra>"))
    fig.update_yaxes(tickvals=list(range(len(laengen))), ticktext=[f"{n:,}".replace(",", " ") for n in laengen],
                     autorange="reversed", title_text="Aufträge je Lauf")
    werte = [z["durchschnitt"] for z in zeilen]
    if max(werte) / min(werte) > 20:
        fig.update_xaxes(type="log")
    fig.update_xaxes(title_text="Durchschnitt der Durchlaufzeit EINES Laufs in min (schätzt keinen Mittelwert)")
    return _base(fig, height=320)


def build_kappen(kappen: list):
    """Mit Kappgrenze: mittlere Fertigstellungsdauer und mittlere Durchlaufzeit je Kappgrenze, als Zehnerpotenzen."""
    xs = [f"{k['kappe']:,.0f}".replace(",", " ") for k in kappen]

    def hoch(w):
        return None if not math.isfinite(w) else math.log10(w)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=[hoch(k["ec"]) for k in kappen], mode="lines+markers", name="mittlere Fertigstellungsdauer",
                             line=dict(color=C.FARBE_REGEL["fortsetzen"], width=3),
                             hovertemplate="Kappgrenze %{x} min: 10^%{y:.2f} min<extra></extra>"))
    fig.add_trace(go.Scatter(x=xs, y=[hoch(k["zelle"].durchlauf) if k["zelle"].status == "ok" else None for k in kappen],
                             mode="lines+markers", name="mittlere Durchlaufzeit (fehlt, wo überlastet)",
                             line=dict(color=C.FARBE_REGEL["gleich"], width=3),
                             hovertemplate="Kappgrenze %{x} min: 10^%{y:.2f} min<extra></extra>"))
    fig.update_xaxes(title_text="Kappgrenze der Dauer in min", type="category")
    fig.update_yaxes(title_text="Zehnerpotenz der Minuten")
    return _base(fig, height=360)
