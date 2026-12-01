"""Konstanten: Reglerwerte, Namen, feste Annahmen, Farben und Presets. Alle Anlagenwerte sind Annahmen, an keinem Betrieb gemessen."""

# Kran: mittlere Dauer eines Auftrags in Minuten (Annahme).
MITTLERE_DAUER_MIN = 2.0

DAUER_NAMEN = {"exp": "exponentiell", "fest": "fest 2 min", "uni": "gleichverteilt 1 bis 3 min", "erlang": "Erlang-4 (CV 0,5)"}
REPARATUREN = (1.0, 2.0, 5.0, 20.0 / 3.0, 10.0, 20.0, 30.0, 60.0)     # mittlere Reparaturdauer in Minuten
VERF_MIN, VERF_MAX, DEFAULT_VERF = 80, 99, 90                          # Verfügbarkeit in Prozent
LAST_MIN, LAST_MAX, DEFAULT_LAST = 50, 95, 80                          # Auslastung in Prozent, bezogen auf das Fortsetzen
AUFTRAGSZAHLEN = (1000, 2000, 5000, 10000, 20000, 50000)
DEFAULT_AUFTRAEGE = 20000
SEED_MIN, SEED_MAX, DEFAULT_SEED = 1, 9999, 35
DEFAULT_DAUER = "exp"
DEFAULT_REPARATUR = 20.0 / 3.0
VORLAUF_ANTEIL = 10             # vor den gezählten Aufträgen läuft ein Zehntel so viele als Vorlauf

REGEL_NAMEN = {"fortsetzen": "Fortsetzen", "neu": "Neu ziehen", "gleich": "Gleiche Dauer"}
UHR_NAMEN = {"arbeit": "Arbeitszeit: nur während der Arbeit", "kalender": "Kalenderzeit: auch im Leerlauf"}

SCHWELLE_ZUSAMMEN = 0.5         # Prozent: liegt der Abstand der Regeln darunter, nennt die App sie zusammenfallend

# Zeitstreifen der Hauptansicht
STREIFEN_AUFTRAEGE = 3000       # Zeitstreifen kommen aus einem Lauf der Ereignisliste über höchstens so viele erste Aufträge
STREIFEN_STOERUNGEN = 60        # so viele Störungen sind höchstens anwählbar

# Welcher Test findet welche Verwechslung (vorgerechnet, Kranwerte)
STAPEL = 20                     # Stapelmittel je Lauf
SCHRANKE_SE = 2.0               # ab so vielen Standardfehlern Abstand gilt ein Unterschied als nachgewiesen
PRUEF_LAENGEN = (1000, 10000, 50000)
PRUEF_WIEDERHOLUNGEN = 200
PRUEF_SEEDS_A = tuple(range(10001, 10001 + PRUEF_WIEDERHOLUNGEN))
PRUEF_SEEDS_B = tuple(range(20001, 20001 + PRUEF_WIEDERHOLUNGEN))
PRUEF_PAARE = (("fortsetzen", "neu"), ("neu", "gleich"), ("fortsetzen", "gleich"))

# Ein Lauf täuscht
EINZEL_LAEUFE = 20
EINZEL_SEEDS = tuple(range(40001, 40001 + EINZEL_LAEUFE))

# Der Mittelwert, den kein Lauf sieht (lognormal, gleiche Dauer)
LOG_KAPPEN = (20, 60, 200, 1000, 3000, 4000, 5000, 6000, 10000, 15000, 20000)
LOG_LAENGEN = (1000, 10000, 50000)
LOG_LAEUFE = 10
LOG_SEEDS = tuple(range(50001, 50001 + LOG_LAEUFE))

FARBE_REGEL = {"fortsetzen": "#4c78a8", "neu": "#f2a900", "gleich": "#e45756"}
FARBE_ARBEIT = "#2F6B65"
FARBE_VERLOREN = "#e45756"
FARBE_REPARATUR = "#7f7f7f"


def _preset(dauer="exp", reparatur=DEFAULT_REPARATUR, verfuegbarkeit=DEFAULT_VERF, last=DEFAULT_LAST, auftraege=DEFAULT_AUFTRAEGE,
            seed=DEFAULT_SEED):
    return {"dauer": dauer, "reparatur": reparatur, "verfuegbarkeit": verfuegbarkeit, "last": last, "auftraege": auftraege, "seed": seed}


PRESETS = {
    "Kranwerte: drei Regeln, zwei Ergebnisse": _preset(),
    "Feste Dauer: neu ist gleich": _preset(dauer="fest"),
    "Gleichverteilt: alle drei verschieden": _preset(dauer="uni"),
    "Viele kurze Ausfälle: gleiche Dauer überlastet": _preset(reparatur=1.0),
    "Wenige lange Ausfälle: Abstand unter 6 %": _preset(reparatur=60.0),
    "Fast volle Last (95 %)": _preset(last=95),
}
PRESET_HELP = {
    "Kranwerte: drei Regeln, zwei Ergebnisse": "Exponentielle Dauer, 90 % Verfügbarkeit, Reparatur 6,67 min, Auslastung 80 %. Exakt: "
                                               "13,78 min beim Fortsetzen und beim Neuziehen, 18,42 min bei gleicher Dauer.",
    "Feste Dauer: neu ist gleich": "Jeder Auftrag dauert 2 min. Eine feste Dauer neu zu ziehen ergibt dieselbe Dauer.",
    "Gleichverteilt: alle drei verschieden": "Dauer von 1 bis 3 min. Exakt: 9,70, 10,93 und 11,19 min.",
    "Viele kurze Ausfälle: gleiche Dauer überlastet": "Reparatur 1 min bei gleicher Verfügbarkeit: Störungen im Mittel alle 9 min "
                                                      "Arbeit. Bei gleicher Dauer liegt die Auslastung bei 102,9 %.",
    "Wenige lange Ausfälle: Abstand unter 6 %": "Reparatur 60 min bei gleicher Verfügbarkeit. Exakt: 35,11 gegen 36,75 min.",
    "Fast volle Last (95 %)": "Auslastung 95 % (bezogen auf das Fortsetzen). Exakt: 57,11 gegen 193,80 min.",
}
