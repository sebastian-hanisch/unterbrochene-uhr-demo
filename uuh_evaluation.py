"""Auswertung: Einstellungen, exakte Werte, Läufe, Zeitstreifen, Tabellen und die Verdikte als reine Funktionen."""

import math
from dataclasses import dataclass

import numpy as np

import uuh_constants as C
import uuh_exakt as X
import uuh_simulation as S
import uuh_zufall as Z
from uuh_regeln import ARBEITSZEIT, FORTSETZEN, GLEICH, KALENDER, NEU, REGELN


@dataclass(frozen=True)
class Settings:
    dauer: str = C.DEFAULT_DAUER
    reparatur: float = C.DEFAULT_REPARATUR
    verfuegbarkeit: int = C.DEFAULT_VERF          # Prozent
    last: int = C.DEFAULT_LAST                    # Prozent, bezogen auf das Fortsetzen
    auftraege: int = C.DEFAULT_AUFTRAEGE          # gezählte Aufträge
    seed: int = C.DEFAULT_SEED

    @property
    def a(self) -> float:
        return self.verfuegbarkeit / 100.0

    @property
    def b(self) -> float:
        return X.ausfallrate(self.a, self.reparatur)

    @property
    def lam(self) -> float:
        return X.ankunftsrate(self.last / 100.0, self.a)

    @property
    def vorlauf(self) -> int:
        return self.auftraege // C.VORLAUF_ANTEIL


def settings_aus_preset(name: str) -> Settings:
    return Settings(**C.PRESETS[name])


# ---------------------------------------------------------------------- Zahlen als Text


def zahl(x: float, stellen: int = 1, vorzeichen: bool = False) -> str:
    """Zahl mit Dezimalkomma und Leerzeichen als Tausendertrenner."""
    text = f"{x:+,.{stellen}f}" if vorzeichen else f"{x:,.{stellen}f}"
    return text.replace(",", " ").replace(".", ",")


def gross(x: float, stellen: int = 1) -> str:
    """Für Werte, die um viele Größenordnungen verschieden sein können: ab einer Million als Zehnerpotenz."""
    if math.isinf(x):
        return "zu groß für eine Gleitkommazahl"
    if abs(x) < 1e6:
        return zahl(x, stellen)
    hoch = int(math.floor(math.log10(abs(x))))
    return f"{zahl(x / 10 ** hoch, 1)} · 10^{hoch}"


def prozent(x: float, stellen: int = 1, vorzeichen: bool = False) -> str:
    return f"{zahl(x, stellen, vorzeichen)} %"


def reparatur_text(r: float) -> str:
    return zahl(r, 0) if abs(r - round(r)) < 1e-9 else zahl(r, 2)


def regel_name(regel: str) -> str:
    return f"„{C.REGEL_NAMEN[regel]}“"


def aufzaehlung(namen: list) -> str:
    if len(namen) == 1:
        return namen[0]
    return ", ".join(namen[:-1]) + " und " + namen[-1]


def anzahl_wort(n: int, einzahl: str, mehrzahl: str) -> str:
    return f"{zahl(n, 0)} {einzahl if n == 1 else mehrzahl}"


# ---------------------------------------------------------------------- exakte Werte


def exakte_zellen(s: Settings, art: str = None) -> dict:
    return {r: X.zelle(art or s.dauer, r, s.b, s.reparatur, s.lam) for r in REGELN}


def zelle_text(z: X.Zelle, stellen: int = 2) -> str:
    if z.status == "ueberlastet":
        return "überlastet"
    if z.status == "unendlich":
        return "Mittel unendlich"
    return f"{gross(z.durchlauf, stellen)} min"


def abstand_prozent(werte) -> float:
    """Um so viel Prozent liegt der größte Wert über dem kleinsten."""
    werte = list(werte)
    return 100.0 * (max(werte) / min(werte) - 1.0)


# ---------------------------------------------------------------------- Läufe


def ziehe(s: Settings, n: int = None, seed: int = None, art: str = None) -> Z.Auftraege:
    gesamt = s.auftraege + s.vorlauf if n is None else n
    return Z.Auftraege(art or s.dauer, s.lam, gesamt, s.seed if seed is None else seed)


def uhren(s: Settings, seed: int = None):
    return Z.uhren_des_krans(s.seed if seed is None else seed, s.b, s.reparatur)


def rechne(s: Settings, auf: Z.Auftraege, regel: str, seed: int = None) -> S.Ergebnis:
    arbeit, rep = uhren(s, seed)
    return S.rechne_stoerungsweise(auf.ankunft, auf.dauer, arbeit, rep, regel, auf.neue_dauer)


def rechne_liste(s: Settings, auf: Z.Auftraege, regel: str, art_uhr: str = ARBEITSZEIT, protokoll: bool = False,
                 seed: int = None) -> S.Ergebnis:
    arbeit, rep = uhren(s, seed)
    return S.simuliere(auf.ankunft, auf.dauer, arbeit, rep, regel, auf.neue_dauer, art_uhr, protokoll)


def bestand_haelften(ankunft: np.ndarray, ende: np.ndarray):
    """Mittlere Zahl der Aufträge im System in der ersten und in der zweiten Hälfte der Zeit von 0 bis zur letzten Ankunft."""
    schluss = int(ankunft[-1])
    mitte = schluss // 2
    werte = []
    for von, bis in ((0, mitte), (mitte, schluss)):
        anwesend = np.clip(np.minimum(ende, bis) - np.maximum(ankunft, von), 0, None)
        werte.append(float(anwesend.sum()) / (bis - von))
    return tuple(werte)


def lauf_kennzahlen(auf: Z.Auftraege, e: S.Ergebnis, vorlauf: int) -> dict:
    """Mittelwerte über die gezählten Aufträge in Minuten; Zähler über den ganzen Lauf."""
    t = Z.TICKS_JE_MINUTE
    durchlauf = (e.ende - auf.ankunft)[vorlauf:]
    warten = (e.beginn - auf.ankunft)[vorlauf:]
    return {"durchlauf": float(durchlauf.sum()) / len(durchlauf) / t,
            "warten": float(warten.sum()) / len(warten) / t,
            "ausfaelle": int(e.ausfaelle),
            "verloren_min": float(e.verloren.sum()) / t,
            "versuche_max": int(e.versuche.max()),
            "bestand": bestand_haelften(auf.ankunft, e.ende)}


@dataclass
class Analyse:
    settings: Settings
    auftraege: Z.Auftraege
    ergebnisse: dict
    zellen: dict
    lauf: dict


def analyse(s: Settings) -> Analyse:
    auf = ziehe(s)
    erg = {r: rechne(s, auf, r) for r in REGELN}
    return Analyse(s, auf, erg, exakte_zellen(s), {r: lauf_kennzahlen(auf, erg[r], s.vorlauf) for r in REGELN})


def verschiedene_auftraege(a: S.Ergebnis, b: S.Ergebnis) -> int:
    """Zahl der Aufträge, bei denen sich Beginn, Ende, Zahl der Versuche oder verlorene Arbeit unterscheiden."""
    anders = (a.beginn != b.beginn) | (a.ende != b.ende) | (a.versuche != b.versuche) | (a.verloren != b.verloren)
    return int(np.count_nonzero(anders))


def folgen_vergleich(erg: dict) -> dict:
    return {(p, q): verschiedene_auftraege(erg[p], erg[q]) for p, q in C.PRUEF_PAARE}


def gegenprobe_lauf(a: Analyse) -> dict:
    """Ereignisliste gegen störungsweise Rechnung am gewählten Lauf: je Regel die Zahl abweichender Aufträge und der Ausfallzahlen."""
    heraus = {}
    for r in REGELN:
        liste = rechne_liste(a.settings, a.auftraege, r)
        heraus[r] = {"abweichend": verschiedene_auftraege(liste, a.ergebnisse[r]),
                     "ausfaelle_gleich": liste.ausfaelle == a.ergebnisse[r].ausfaelle}
    return heraus


# ---------------------------------------------------------------------- Zeitstreifen


def zeitstreifen(s: Settings) -> dict:
    """Ereignisliste mit Protokoll über die ersten höchstens 3 000 Aufträge des Laufs, je Regel."""
    n = min(s.auftraege + s.vorlauf, C.STREIFEN_AUFTRAEGE)
    auf = ziehe(s, n=n)
    laeufe = {r: rechne_liste(s, auf, r, protokoll=True) for r in REGELN}
    stoerungen = {r: {seg["ausfall"]: seg for seg in laeufe[r].segmente if seg["art"] == "reparatur"} for r in REGELN}
    anzahl = min([len(v) for v in stoerungen.values()] + [C.STREIFEN_STOERUNGEN])
    return {"auftraege": auf, "laeufe": laeufe, "stoerungen": stoerungen, "anzahl": anzahl}


def stoerung_info(z: dict, k: int) -> dict:
    """Je Regel: Zeitpunkt der k-ten Störung, getroffener Auftrag, seine erste Dauer, Versuche, verlorene Arbeit und wann er fertig ist."""
    t = Z.TICKS_JE_MINUTE
    heraus = {}
    for r in REGELN:
        rep = z["stoerungen"][r][k]
        j = rep["auftrag"]
        e = z["laeufe"][r]
        heraus[r] = {"zeit": rep["von"], "reparatur_min": (rep["bis"] - rep["von"]) / t, "auftrag": j,
                     "dauer_min": int(z["auftraege"].dauer[j]) / t, "versuche": int(e.versuche[j]),
                     "verloren_min": int(e.verloren[j]) / t, "fertig_nach_min": (int(e.ende[j]) - rep["von"]) / t,
                     "ankunft": int(z["auftraege"].ankunft[j])}
    return heraus


def streifen_fenster(z: dict, k: int, vorher_min: float = 8.0, nachher_min: float = 8.0) -> dict:
    """Abschnitte je Regel rund um die k-te Störung, Zeiten in Minuten ab deren Beginn. Das Fenster reicht bis nach dem Ende des
    längsten der drei getroffenen Aufträge."""
    t = Z.TICKS_JE_MINUTE
    info = stoerung_info(z, k)
    bis = max(i["fertig_nach_min"] for i in info.values()) + nachher_min
    heraus = {}
    for r in REGELN:
        null = info[r]["zeit"]
        teile = []
        for seg in z["laeufe"][r].segmente:
            von, ende = (seg["von"] - null) / t, (seg["bis"] - null) / t
            if ende <= -vorher_min or von >= bis:
                continue
            teile.append({"von": max(von, -vorher_min), "bis": min(ende, bis), "art": seg["art"], "auftrag": seg["auftrag"],
                          "versuch": seg["versuch"], "ausfall": seg["ausfall"], "dauer": ende - von})
        heraus[r] = teile
    return {"von": -vorher_min, "bis": bis, "teile": heraus, "info": info}


# ---------------------------------------------------------------------- Kurven


def kurve_last(s: Settings) -> list:
    zeilen = []
    for last in range(C.LAST_MIN, C.LAST_MAX + 1):
        lam = X.ankunftsrate(last / 100.0, s.a)
        zeilen.append({"x": last, "zellen": {r: X.zelle(s.dauer, r, s.b, s.reparatur, lam) for r in REGELN}})
    return zeilen


def kurve_reparatur(s: Settings, art: str = None, punkte=None) -> list:
    """Bei fester Verfügbarkeit und Last: je Reparaturdauer die exakten Werte. Mit der Reparatur ändert sich auch der Störungsabstand."""
    zeilen = []
    for r_min in (C.REPARATUREN if punkte is None else punkte):
        b = X.ausfallrate(s.a, r_min)
        zeilen.append({"x": r_min, "abstand": 1.0 / b,
                       "zellen": {r: X.zelle(art or s.dauer, r, b, r_min, s.lam) for r in REGELN}})
    return zeilen


def raster_reparatur(n: int = 60) -> list:
    """Feines, logarithmisch geteiltes Raster von 1 bis 60 min für die Kurve, mit den Reglerwerten."""
    fein = [float(60.0 ** (i / (n - 1))) for i in range(n)]
    return sorted(set(fein) | set(C.REPARATUREN))


def abkuerzung_tabelle(s: Settings) -> list:
    """Wartezeit bis zum ersten Beginn: Fortsetzen exakt gegen die Abkürzung „jede Dauer durch die Verfügbarkeit teilen“."""
    kurz = X.warten_abkuerzung(s.dauer, s.a, s.lam)
    zeilen = []
    for r_min in C.REPARATUREN:
        z = X.zelle(s.dauer, FORTSETZEN, X.ausfallrate(s.a, r_min), r_min, s.lam)
        zeilen.append({"reparatur": r_min, "warten": z.warten, "abkuerzung": kurz.warten,
                       "fehler": 100.0 * (kurz.warten / z.warten - 1.0)})
    return zeilen


# ---------------------------------------------------------------------- Ausfalluhr


def uhr_exakt(s: Settings) -> dict:
    """Exponentielle Dauer, Fortsetzen: beide Ausfalluhren aus der Markov-Kette, eine Station."""
    heraus = {}
    for art in (ARBEITSZEIT, KALENDER):
        durchlauf = X.kette_kalenderuhr(s.lam, 1.0 / X.T0, s.b, s.reparatur, art == KALENDER)
        heraus[art] = {"durchlauf": durchlauf, "ohne_arbeit": durchlauf - X.T0}
    return heraus


def uhr_lauf(s: Settings, art_uhr: str) -> dict:
    auf = ziehe(s, art="exp")
    e = rechne_liste(s, auf, FORTSETZEN, art_uhr)
    k = lauf_kennzahlen(auf, e, s.vorlauf)
    arbeit = float(auf.dauer[s.vorlauf:].sum()) / s.auftraege / Z.TICKS_JE_MINUTE
    return {"durchlauf": k["durchlauf"], "ohne_arbeit": k["durchlauf"] - arbeit, "warten": k["warten"], "ausfaelle": k["ausfaelle"]}


def zwei_stationen_tabelle(s: Settings, plaetze=(1, 2, 3, 5, 10)) -> list:
    zeilen = []
    for p in plaetze:
        a = X.kette_zwei_stationen(X.T0, s.b, s.reparatur, p, False)
        k = X.kette_zwei_stationen(X.T0, s.b, s.reparatur, p, True)
        zeilen.append({"plaetze": p, "arbeit": a, "kalender": k, "unterschied": 100.0 * (k / a - 1.0)})
    return zeilen


# ---------------------------------------------------------------------- Ein Lauf täuscht und lognormal


def einzellaeufe(s: Settings, art: str = None, seeds=C.EINZEL_SEEDS) -> dict:
    """Je Regel das Mittel der Durchlaufzeit aus je einem Lauf pro Zufalls-Seed (gezählte Aufträge wie eingestellt)."""
    heraus = {r: [] for r in REGELN}
    for seed in seeds:
        auf = ziehe(s, seed=seed, art=art)
        for r in REGELN:
            e = rechne(s, auf, r, seed=seed)
            heraus[r].append(float((e.ende - auf.ankunft)[s.vorlauf:].sum()) / s.auftraege / Z.TICKS_JE_MINUTE)
    return heraus


def lognormal_durchschnitte(s: Settings, laengen=C.LOG_LAENGEN, seeds=C.LOG_SEEDS) -> list:
    """Gleiche Dauer mit lognormaler Dauer: je Länge und Zufalls-Seed der Durchschnitt EINES Laufs und die längste gezogene Dauer.
    Das sind Eigenschaften einzelner Läufe; sie schätzen keinen Mittelwert, denn der ist in diesem Modell unendlich."""
    zeilen = []
    for n in laengen:
        vorlauf = n // C.VORLAUF_ANTEIL
        for seed in seeds:
            auf = Z.Auftraege("logn", s.lam, n + vorlauf, seed)
            e = rechne(s, auf, GLEICH, seed=seed)
            zeilen.append({"laenge": n, "seed": seed,
                           "durchschnitt": float((e.ende - auf.ankunft)[vorlauf:].sum()) / n / Z.TICKS_JE_MINUTE,
                           "laengste_dauer": int(auf.dauer.max()) / Z.TICKS_JE_MINUTE})
    return zeilen


def lognormal_kappen(s: Settings, kappen=C.LOG_KAPPEN) -> list:
    return [X.lognormal_gekappt(s.b, s.reparatur, s.lam, k) for k in kappen]


# ---------------------------------------------------------------------- Verdikte (reine Funktionen)


def zusammenfallende(werte: dict, schwelle: float = C.SCHWELLE_ZUSAMMEN) -> list:
    """Regelpaare, deren Werte um weniger als die Schwelle auseinanderliegen."""
    return [(p, q) for p, q in C.PRUEF_PAARE if p in werte and q in werte and abstand_prozent([werte[p], werte[q]]) < schwelle]


def verdict_regeln(zellen: dict):
    """Wie viel macht die Regel aus (exakt)? Rückgabe (Art, Text)."""
    stabil = {r: z.durchlauf for r, z in zellen.items() if z.status == "ok"}
    ueber = [r for r in REGELN if zellen[r].status == "ueberlastet"]
    unendlich = [r for r in REGELN if zellen[r].status == "unendlich"]
    if ueber or unendlich:
        saetze = []
        if ueber:
            namen = aufzaehlung([f"{regel_name(r)} (Auslastung {prozent(100 * zellen[r].auslastung)})" for r in ueber])
            saetze.append(f"{namen} {'überlastet' if len(ueber) == 1 else 'überlasten'} den Kran: Die Schlange wächst ohne Grenze.")
        if unendlich:
            namen = aufzaehlung([regel_name(r) for r in unendlich])
            saetze.append(f"Bei {namen} ist die mittlere Durchlaufzeit unendlich.")
        if len(stabil) >= 2:
            lo, hi = min(stabil, key=stabil.get), max(stabil, key=stabil.get)
            d = abstand_prozent(stabil.values())
            namen = aufzaehlung([regel_name(r) for r in REGELN if r in stabil])
            if d < C.SCHWELLE_ZUSAMMEN:
                saetze.append(f"{namen} fallen zusammen (Abstand {prozent(d)}).")
            else:
                saetze.append(f"Unter den übrigen liegt {regel_name(hi)} {prozent(d)} über {regel_name(lo)}.")
        elif len(stabil) == 1:
            r = next(iter(stabil))
            saetze.append(f"Ein endliches Mittel hat nur {regel_name(r)}: {zahl(stabil[r], 2)} min.")
        return "error", " ".join(saetze)
    d = abstand_prozent(stabil.values())
    if d < C.SCHWELLE_ZUSAMMEN:
        return "success", (f"Die drei Regeln fallen zusammen: Die mittlere Durchlaufzeit liegt höchstens {prozent(d, 2)} auseinander "
                           f"(Schwelle {prozent(C.SCHWELLE_ZUSAMMEN)}).")
    lo, hi = min(stabil, key=stabil.get), max(stabil, key=stabil.get)
    text = (f"Die Regeln weichen ab: {regel_name(hi)} liegt {prozent(d)} über {regel_name(lo)} "
            f"({zahl(stabil[hi], 2)} gegen {zahl(stabil[lo], 2)} min).")
    paare = zusammenfallende(stabil)
    if paare:
        p, q = paare[0]
        genau = abstand_prozent([stabil[p], stabil[q]]) < 1e-6
        text += (f" {regel_name(p)} und {regel_name(q)} fallen zusammen "
                 f"({'gleiches Mittel' if genau else 'Abstand ' + prozent(abstand_prozent([stabil[p], stabil[q]]), 2)}).")
    return "warning", text


def verdict_lauf(zellen: dict, lauf: dict):
    """Was zeigt der gezeigte Lauf beim Vergleich „gleiche Dauer“ gegen „fortsetzen“?"""
    mehr = 100.0 * (lauf[GLEICH]["durchlauf"] / lauf[FORTSETZEN]["durchlauf"] - 1.0)
    richtung = f"{prozent(abs(mehr))} {'über' if mehr >= 0 else 'unter'}"
    text = f"Im gezeigten Lauf liegt der Durchschnitt bei {regel_name(GLEICH)} {richtung} dem beim {regel_name(FORTSETZEN)}"
    g, f = zellen[GLEICH], zellen[FORTSETZEN]
    if g.status != "ok":
        grund = "überlastet" if g.status == "ueberlastet" else "ohne endliches Mittel"
        return "warning", (text + f". {regel_name(GLEICH)} ist {grund}: Der Durchschnitt dieses Laufs schätzt keinen Mittelwert "
                                  "und hängt an der Lauflänge.")
    exakt = 100.0 * (g.durchlauf / f.durchlauf - 1.0)
    text += f"; exakt sind es {prozent(exakt, 1, True)}."
    if not g.standardfehler_sinnvoll:
        return "warning", (text + f" Bei {regel_name(GLEICH)} ist E[C^4] hier unendlich: Wie weit ein einzelner Lauf danebenliegt, "
                                  "sagt ein üblicher Standardfehler aus solchen Läufen wenig.")
    return "info", text + " Ein einzelner Lauf kann deutlich über oder unter dem exakten Wert liegen."


def verdict_folgen(art: str, vergleich: dict, n: int):
    """Sind die Ereignisfolgen (Beginn, Ende, Versuche, verlorene Arbeit je Auftrag) je Regelpaar gleich?"""
    gleich = [(p, q) for (p, q), d in vergleich.items() if d == 0]
    if gleich:
        p, q = gleich[0]
        if len(gleich) == len(vergleich):
            return "info", f"Alle drei Regeln liefern in diesem Lauf dieselbe Ereignisfolge ({zahl(n, 0)} Aufträge)."
        rest = [f"{regel_name(a)} und {regel_name(b)}: {zahl(d, 0)}" for (a, b), d in vergleich.items() if d != 0]
        return "info", (f"{regel_name(p)} und {regel_name(q)} liefern in diesem Lauf dieselbe Ereignisfolge: 0 von {zahl(n, 0)} "
                        f"Aufträgen verschieden. Verschiedene Aufträge bei den anderen Paaren: {'; '.join(rest)}.")
    teile = "; ".join(f"{regel_name(a)} und {regel_name(b)}: {zahl(d, 0)}" for (a, b), d in vergleich.items())
    text = f"Die drei Ereignisfolgen sind verschieden. Verschiedene Aufträge von {zahl(n, 0)}: {teile}."
    if art == "exp":
        text += (f" Verschiedene Läufe heißen nicht verschiedene Verteilungen: Bei exponentieller Dauer haben Beginn, Ende und Zahl der "
                 f"Versuche bei {regel_name(FORTSETZEN)} und {regel_name(NEU)} dasselbe Wahrscheinlichkeitsgesetz. Die verlorene Arbeit "
                 f"unterscheidet die Regeln: Bei {regel_name(FORTSETZEN)} ist sie null.")
    return "info", text


def verdict_bestand(bestand: tuple, zelle: X.Zelle):
    """Wächst der Bestand unter „gleiche Dauer“ im gezeigten Lauf (zweite Hälfte mindestens doppelt so hoch wie die erste)?"""
    h1, h2 = bestand
    faktor = h2 / h1 if h1 > 0 else math.inf
    text = (f"Bestand unter {regel_name(GLEICH)} im gezeigten Lauf: im Mittel {zahl(h1)} Aufträge in der ersten Hälfte der Zeit, "
            f"{zahl(h2)} in der zweiten ({zahl(faktor, 2)}-fach).")
    if zelle.status == "ueberlastet":
        if faktor >= 2:
            return "warning", text + " Die Schlange wächst in diesem Lauf sichtbar weiter."
        return "warning", (text + f" Der Kran ist mit {prozent(100 * zelle.auslastung)} überlastet, doch in diesem Lauf verdoppelt "
                                  "sich der Bestand nicht: In einem einzelnen Lauf können die Schwankungen das Wachstum überdecken.")
    return "info", text + f" Die exakte Auslastung ist {prozent(100 * zelle.auslastung)}; der Kran ist nicht überlastet."


def verdict_reparatur(zeilen: list):
    """Sind bei fester Verfügbarkeit kurze Ausfälle besser? Je Regel: steigt die Durchlaufzeit über die Reparaturdauern durchgehend?"""
    steigend, andere = [], []
    for r in REGELN:
        werte = [z["zellen"][r].durchlauf if z["zellen"][r].status == "ok" else math.inf for z in zeilen]
        if all(a < b for a, b in zip(werte, werte[1:])):
            steigend.append(r)
        else:
            i = min(range(len(werte)), key=werte.__getitem__)
            andere.append((r, zeilen[i]["x"], werte[i], math.isinf(werte[0])))
    saetze = []
    if steigend:
        namen = aufzaehlung([regel_name(r) for r in steigend])
        saetze.append(f"Bei {namen} steigt die Durchlaufzeit über alle {len(zeilen)} Reparaturdauern: Kurze Ausfälle sind besser.")
    for r, x, wert, vorn_unendlich in andere:
        if math.isinf(wert):
            saetze.append(f"Bei {regel_name(r)} hat keine der Reparaturdauern ein endliches Mittel.")
        elif x == zeilen[0]["x"]:
            saetze.append(f"Bei {regel_name(r)} steigt die Durchlaufzeit nicht durchgehend; am kleinsten ist sie bei "
                          f"{reparatur_text(x)} min.")
        else:
            extra = " (die kürzeste Reparatur überlastet den Kran)" if vorn_unendlich else ""
            saetze.append(f"Bei {regel_name(r)} gilt das nicht: Am kleinsten ist die Durchlaufzeit bei {reparatur_text(x)} min "
                          f"Reparatur ({zahl(wert, 2)} min); kürzere Ausfälle sind dort schlechter{extra}.")
    return ("success" if not andere else "warning"), " ".join(saetze)


def verdict_abkuerzung(zeilen: list):
    erst, letzt = zeilen[0], zeilen[-1]
    return "warning", (f"Die Abkürzung gibt die Wartezeit in allen {len(zeilen)} Fällen zu niedrig an: um {prozent(-erst['fehler'])} bei "
                       f"{reparatur_text(erst['reparatur'])} min Reparatur und um {prozent(-letzt['fehler'])} bei "
                       f"{reparatur_text(letzt['reparatur'])} min.")


def verdict_uhr(exakt: dict, b: float, r: float):
    op, kal = exakt[ARBEITSZEIT]["ohne_arbeit"], exakt[KALENDER]["ohne_arbeit"]
    mehr = 100.0 * (kal / op - 1.0)
    art = "warning" if mehr >= C.SCHWELLE_ZUSAMMEN else "info"
    return art, (f"Mit der Kalenderuhr ist die Zeit neben der Arbeit {prozent(mehr)} länger ({zahl(kal, 2)} gegen {zahl(op, 2)} min). "
                 f"Der Unterschied von {zahl(kal - op, 3)} min ist gleich b r² / (1 + b r) = {zahl(X.zusatz_kalenderuhr(b, r), 3)} min "
                 "und hängt bei diesen Annahmen nicht an der Last.")


def verdict_einzellauf(zelle: X.Zelle, werte: list, regel: str):
    """Wie liegen die Einzelläufe zum exakten Wert?"""
    lo, hi = min(werte), max(werte)
    spanne = f"{len(werte)} Läufe bei {regel_name(regel)}: Durchschnitt von {gross(lo, 2)} bis {gross(hi, 2)} min"
    if zelle.status != "ok":
        grund = "Der Kran ist überlastet" if zelle.status == "ueberlastet" else "Das Mittel ist unendlich"
        return "error", f"{spanne}. {grund}: Es gibt keinen Mittelwert, den diese Läufe schätzen."
    unter = sum(1 for w in werte if w < zelle.durchlauf)
    text = (f"{spanne}; exakt {zahl(zelle.durchlauf, 2)} min. {zahl(unter, 0)} von {len(werte)} Läufen "
            f"{'liegt' if unter == 1 else 'liegen'} unter dem exakten Wert.")
    if not zelle.standardfehler_sinnvoll:
        return "warning", text + " E[C^4] ist hier unendlich: Aus diesen Läufen lässt sich kein üblicher Standardfehler bilden."
    return "info", text


def minuten(x: float, stellen: int = 2) -> str:
    return gross(x, stellen) if math.isinf(x) else f"{gross(x, stellen)} min"


def kappen_durchlauf_text(k: dict) -> str:
    """Die mittlere Durchlaufzeit im gekappten Modell als Text."""
    if k["zelle"].status == "ueberlastet":
        return "überlastet"
    if k["zu_gross"]:
        return "endlich, aber zu groß für eine Gleitkommazahl"
    return minuten(k["zelle"].durchlauf)


def verdict_lognormal(kappen: list):
    """Lognormal, gleiche Dauer: Was hängt an der Kappgrenze? `kappen` aufsteigend nach der Kappgrenze."""
    text = "Ohne Kappgrenze ist die mittlere Fertigstellungsdauer unendlich, also gibt es keine mittlere Durchlaufzeit."
    erste, letzte = kappen[0], kappen[-1]
    stabil = [k for k in kappen if k["zelle"].status == "ok"]
    ueber = [k for k in kappen if k["zelle"].status == "ueberlastet"]
    if not stabil:
        return "error", text + " Mit jeder der gezeigten Kappgrenzen ist der Kran überlastet."
    werte = [k["zelle"].durchlauf for k in stabil]
    if len(stabil) == len(kappen) and abstand_prozent(werte) < C.SCHWELLE_ZUSAMMEN:
        return "error", (text + f" Über alle gezeigten Kappgrenzen von {zahl(erste['kappe'], 0)} bis {zahl(letzte['kappe'], 0)} min "
                         f"bleibt die mittlere Durchlaufzeit im gekappten Modell bei {zahl(werte[0], 2)} min. Bei so seltenen Ausfällen "
                         "beginnt der Bereich, in dem sie wächst, erst bei noch größeren Kappgrenzen.")
    kleinste, groesste = stabil[0], stabil[-1]
    text += " Mit Kappgrenze hängt die mittlere Durchlaufzeit an ihr und ist nur bei Auslastung unter 100 % endlich: "
    if len(stabil) == 1:
        text += (f"Bei {zahl(kleinste['kappe'], 0)} min Kappgrenze wären es {minuten(kleinste['zelle'].durchlauf)} Durchlaufzeit.")
    else:
        text += (f"Bei {zahl(kleinste['kappe'], 0)} min wären es {minuten(kleinste['zelle'].durchlauf)} Durchlaufzeit, bei "
                 f"{zahl(groesste['kappe'], 0)} min {minuten(groesste['zelle'].durchlauf)}.")
    if ueber:
        text += f" Ab {zahl(ueber[0]['kappe'], 0)} min Kappgrenze ist der Kran überlastet."
    if math.isinf(letzte["ec"]) or abstand_prozent([erste["ec"], letzte["ec"]]) >= C.SCHWELLE_ZUSAMMEN:
        text += (f" Die mittlere Fertigstellungsdauer selbst steht bei {zahl(erste['kappe'], 0)} min Kappgrenze bei "
                 f"{minuten(erste['ec'])} und bei {zahl(letzte['kappe'], 0)} min: {minuten(letzte['ec'])}.")
    return "error", text


def verdict_nachweis(zellen: dict, art: str, laenge: int, wiederholungen: int):
    """Welche Verwechslung findet diese Prüfverteilung? `zellen`: {Schlüssel: Zahl der Meldungen} aus der Vorrechnung."""
    blind, sieht = [], []
    for p, q in C.PRUEF_PAARE:
        gleiches_gesetz = (art == "exp" and (p, q) == (FORTSETZEN, NEU)) or (art == "fest" and (p, q) == (NEU, GLEICH))
        (blind if gleiches_gesetz else sieht).append((p, q))
    saetze = []
    if blind:
        p, q = blind[0]
        gep, ung = zellen[f"{p}-{q}|{laenge}|gepaart"], zellen[f"{p}-{q}|{laenge}|ungepaart"]
        saetze.append(f"Für {regel_name(p)} gegen {regel_name(q)} ist diese Verteilung blind: Beide haben für den Zeitablauf dasselbe Gesetz. Gemeldet wird "
                      f"trotzdem in {gep} (gepaart) und {ung} (ungepaart) von {wiederholungen} Wiederholungen; das sind Fehlalarme.")
    for p, q in sieht:
        gep, ung = zellen[f"{p}-{q}|{laenge}|gepaart"], zellen[f"{p}-{q}|{laenge}|ungepaart"]
        saetze.append(f"{regel_name(p)} gegen {regel_name(q)}: gepaart in {gep}, ungepaart in {ung} Wiederholungen.")
    return ("warning" if blind else "info"), " ".join(saetze)


def verdict_gegenprobe(probe: dict, n: int):
    schlecht = [r for r, p in probe.items() if p["abweichend"] or not p["ausfaelle_gleich"]]
    if schlecht:
        return "error", ("Die beiden Rechenwege widersprechen sich bei " + aufzaehlung([regel_name(r) for r in schlecht]) +
                         ". Die Zahlen oben sind nicht verlässlich.")
    return "success", (f"Ereignisliste und störungsweise Rechnung stimmen bei allen drei Regeln überein: je {zahl(n, 0)} Aufträge, "
                       "Beginn, Ende, Versuche und verlorene Arbeit gleich, gleiche Zahl der Ausfälle.")


def verdict_simulation(zeilen: list, grenze: float = 3.0):
    """Vorgerechnete Simulation neben den exakten Werten: Abstände in Standardfehlern."""
    mit = [z for z in zeilen if z["abstand"] is not None]
    groesster = max(abs(z["abstand"]) for z in mit)
    drin = sum(1 for z in mit if abs(z["abstand"]) <= grenze)
    art = "success" if drin == len(mit) else "warning"
    return art, (f"{drin} von {len(mit)} Zellen liegen höchstens {zahl(grenze, 0)} Standardfehler vom exakten Wert entfernt; "
                 f"der größte Abstand ist {zahl(groesster, 1)} Standardfehler.")


def simulation_abstand(exakt: float, mittel: float, se: float) -> float:
    return (mittel - exakt) / se
