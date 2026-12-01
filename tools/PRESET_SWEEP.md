# Presets: Wahl und Messung

Erzeugt mit `tools/nachmessung.py` (Ergebnis in `tools/nachmessung.json`).

## Vorab festgelegt

* **Zufalls-Seed 35** für alle sechs Presets. Er stand als Standard des Gerüsts fest, bevor etwas gemessen wurde; kein Seed wurde nach Sicht
  gewählt oder gewechselt.
* **20 000 gezählte Aufträge** (Standard der Regler), 2 000 Vorlauf.
* **Kriterien** wie vorab notiert (exakt und im gezeigten Lauf), unverändert übernommen.
* **200 neue Seeds** 2000 bis 2199, im Skript festgeschrieben, bevor gemessen wurde.

## Ergebnis

| Preset | exakt erfüllt | Lauf, Seed 35 | von 200 Seeds | Spannweite „Gleiche Dauer über Fortsetzen“ im Lauf (min / Median / max) |
|---|---|---|---|---|
| Kranwerte: drei Regeln, zwei Ergebnisse | ja | +30,0 % (Grenze 15 %) | 200 | +19,5 / +33,3 / +67,7 % |
| Feste Dauer: neu ist gleich | ja | 0 verschiedene Aufträge | 200 | −2,4 / +14,0 / +31,9 % |
| Gleichverteilt: alle drei verschieden | ja | drei verschiedene Folgen | 200 | +2,2 / +15,1 / +36,3 % |
| Viele kurze Ausfälle: gleiche Dauer überlastet | ja | Bestand 174,5 → 552,9 (3,17-fach) | **150** | +2 050 / +9 513 / +21 752 % |
| Wenige lange Ausfälle: Abstand unter 6 % | ja | kein Laufkriterium | – | −8,1 / +4,2 / +18,5 % (27 von 200 Seeds unter 0) |
| Fast volle Last (95 %) | ja | 279,9 gegen 78,3 min | 200 | +52,6 / +147,9 / +595,8 % |

## Die schwache Stelle

Das Laufkriterium des vierten Presets (zweite Hälfte des Bestands mindestens doppelt so hoch wie die erste) unterscheidet Überlast nur schlecht:

* mit Überlast (102,9 %) gilt es in 150 von 200 Läufen,
* ohne Überlast beim Preset mit 95 % Last in 43 von 200 und beim Preset mit 60 min Reparatur in 20 von 200 Läufen.

Das Kriterium wurde nicht geändert und der Seed nicht gewechselt. App und README sagen deshalb nirgends, dass ein wachsender Bestand in einem
Lauf Überlast belegt; die Überlast steht aus der exakten Rechnung fest.

## Namen

Zwei vorab notierte Namen wurden geändert, ohne Werte oder Kriterien zu ändern:

* „Viele kurze Ausfälle: der Kran läuft voll“ → „Viele kurze Ausfälle: gleiche Dauer überlastet“ (nur bei gleicher Dauer).
* „Wenige lange Ausfälle: die Regel zählt kaum“ → „Wenige lange Ausfälle: Abstand unter 6 %“ (Zählung statt Wertung).
