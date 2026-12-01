# Die unterbrochene Uhr – Streamlit-Demo

**[→ Demo live ausprobieren](https://sebastianhanisch-unterbrochene-uhr-demo.streamlit.app/)**

Demo der Linie „Ereignisdiskrete Simulation“ in der „Konzepte“-Reihe für die Website „Sebastian Hanisch – Operations Research und Machine Learning“. **Ein Kran fällt aus: Was geschieht mit dem angefangenen Auftrag?** Drei Regeln, die in einem Simulator ähnlich aussehen: **Fortsetzen** (preemptive resume), **Neu ziehen** (preemptive repeat different: mit neu gezogener Dauer beginnen) und **Gleiche Dauer** (preemptive repeat identical: dieselbe Dauer von vorn).

Die Frage schließt an „Schadet ‚schneller‘ nie?“ an: Dort wird nichts unterbrochen. Die Frage nach der Restzeit stellt sich auch beim Start einer Rechnung mitten im Betrieb („Start aus dem laufenden Betrieb“); dort ist sie unbekannt, hier legt sie eine Regel fest.

## Warum dieses Problem

An den angenommenen Kranwerten (Auftrag exponentiell mit Mittel 2 min, Verfügbarkeit 90 %, Reparatur im Mittel 6,67 min, Auslastung 80 %) ist die exakte mittlere Durchlaufzeit **13,78 min** beim Fortsetzen und beim Neuziehen und **18,42 min** bei gleicher Dauer (+33,7 %). Vorab erwartet war, dass die Regel bei diesen Werten fast egal ist (unter 5 % Abstand); das ist **widerlegt**, auch bei fester Dauer (+14,0 %). Welche Regel zu einer wirklichen Tätigkeit passt, beantwortet keine Rechnung.

## Modell

Alle Werte sind **Annahmen**, an keinem Betrieb gemessen.

- Ein Kran, eine Schlange, der Reihe nach; Aufträge als Poisson-Strom. Dauer im Mittel 2 min: exponentiell, fest, gleichverteilt von 1 bis 3 min oder Erlang-4 (Variationskoeffizient 0,5). Lognormal (ebenfalls 0,5) steht nur im Reiter „Der Mittelwert, den kein Lauf sieht“.
- Ausfälle nach exponentiell verteilter **Arbeitszeit**, Rate b; Reparatur exponentiell mit Mittel r; Verfügbarkeit A = 1 / (1 + b r). Der ausgefallene Kran behält den Auftrag, die Reparatur beginnt sofort; keine Teilfortschritte, keine Reihenfolgewahl.
- **Auslastung** ist auf die Leistung beim Fortsetzen bezogen: Ankunftsrate = Auslastung × A / 2 min. Die tatsächliche Auslastung jeder Regel wird daneben angezeigt.
- **Zeit:** ganze Ticks von 1 ms, gezogene Dauern aufgerundet. **Vorrangregel:** (Zeit, Rang der Ereignisart, laufende Nummer) mit Fertig 0, Ausfall 1, Reparaturende 2, Ankunft 3. Ist die Restarbeit gleich der Zeit bis zum Ausfall, wird der Auftrag fertig; der Ausfall trifft den nächsten Auftrag, wenn er beginnt.
- **Zufall:** SplitMix64. Ankunft und erste Dauer gehören zum Auftrag, eine neu gezogene Dauer zum Paar (Auftrag, Versuch), die Arbeitszeit bis zum n-ten Ausfall und die n-te Reparaturdauer zum Kran. Alle Regeln sehen dieselben Aufträge. Nach dem ersten Unterschied trifft dieselbe Störung nicht mehr zwingend denselben Auftrag; die Bindung der Störungen an den Kran ist eine Modellwahl.
- Der gezeigte Lauf startet leer; ein Zehntel so viele Aufträge wie gezählt läuft als Vorlauf mit.

| Regler | Bereich | Standard |
|---|---|---|
| Auftragsdauer | exponentiell, fest 2 min, gleichverteilt 1 bis 3 min, Erlang-4 | exponentiell |
| Reparaturdauer im Mittel | 1, 2, 5, 6,67, 10, 20, 30, 60 min | 6,67 min |
| Verfügbarkeit je Arbeitszeit | 80 bis 99 % | 90 % |
| Auslastung bezogen auf das Fortsetzen | 50 bis 95 % | 80 % |
| Gezählte Aufträge | 1 000 bis 50 000 | 20 000 |
| Zufalls-Seed | 1 bis 9999 | 35 |

## Methodik

- **Ereignisliste** mit je einem Handler für Ankunft, Fertig, Ausfall und Reparaturende; die Unterbrechungsregel und die Frage, wann die Ausfalluhr läuft, sind je eine eigene Funktion (`uuh_regeln.py`). Sie schreibt die Zeitstreifen und rechnet die Kalenderuhr.
- **Störungsweise Rechnung** ohne Ereignisliste für die Zahlen der App: Beim Fortsetzen wird jede Störung dem Auftrag zugeordnet, in dessen Arbeit sie fällt; bei den Neubeginn-Regeln wird nur am getroffenen Auftrag Versuch für Versuch gerechnet; dann die Lindley-Rekursion. Gleichheit mit der Ereignisliste je Auftrag prüfen die Tests und die Gegenprobe in der App.
- **Exakt:** Momente der Fertigstellungsdauer C (erster Beginn bis fertig) je Regel und Pollaczek-Chintschin; Markov-Ketten für die Kalenderuhr und für zwei Stationen. Formeln im 📐-Ausklapper der App.
- **Existenzgrenzen:** Bei gleicher Dauer ist E[C^k] genau dann endlich, wenn E[e^{k b S}] endlich ist. Die mittlere Durchlaufzeit braucht E[C^2]. Damit der Durchschnitt eines langen Laufs die übliche Streuung der Größenordnung 1/√n hat, braucht es E[C^4]: In einer stationären GI/G/1 mit endlicher Varianz der Wartezeit ist die Summe der seriellen Korrelationen der Wartezeiten genau dann endlich, wenn das vierte Moment der Bedienungsdauer endlich ist (Daley 1968; von der Arbeit ist nur die Seite mit der Kurzfassung eingesehen, die Aussage zum vierten Moment steht hier nach Sekundärquellen, dem EURANDOM-Bericht 2005-061 und einem Text von W. Whitt zu schweren Tails, dort nur die betreffenden Stellen).

## Befunde (gerechnet und gemessen)

### Drei Regeln, Kranwerte (exakt)

| Auftragsdauer | Fortsetzen | Neu ziehen | Gleiche Dauer |
|---|---|---|---|
| exponentiell | 13,78 min (80,0 %) | 13,78 min (80,0 %) | 18,42 min (82,8 %) |
| fest | 9,33 min (80,0 %) | 10,64 min (81,3 %) | 10,64 min (81,3 %) |
| gleichverteilt | 9,70 min (80,0 %) | 10,93 min (81,2 %) | 11,19 min (81,5 %) |
| Erlang-4 | 10,44 min (80,0 %) | 11,50 min (81,0 %) | 12,36 min (81,7 %) |
| lognormal | 10,44 min | 11,49 min | **kein endliches Mittel** |

In Klammern die tatsächliche Auslastung.

**Je Last (Verfügbarkeit 90 %, Reparatur 6,67 min), Mehrzeit „Gleiche Dauer“ gegen „Fortsetzen“:**

| Auslastung | 50 % | 70 % | 80 % | 90 % | 95 % |
|---|---|---|---|---|---|
| exponentiell | +15,4 % | +24,0 % | +33,7 % | +68,9 % | +239,3 % |
| fest | +6,2 % | +9,9 % | +14,0 % | +26,1 % | +57,9 % |
| gleichverteilt | +6,8 % | +10,9 % | +15,4 % | +28,9 % | +65,6 % |
| Erlang-4 | +8,2 % | +13,1 % | +18,4 % | +34,9 % | +83,4 % |

Bei exponentieller Dauer und 95 % sind es 57,11 gegen 193,80 min.

### Gleiche Verfügbarkeit, anderes Ergebnis

Exponentielle Dauer, 90 %, Last 80 %, mittlere Durchlaufzeit in Minuten:

| Reparatur | 1 | 2 | 5 | 6,67 | 10 | 20 | 30 | 60 |
|---|---|---|---|---|---|---|---|---|
| Fortsetzen (= Neu ziehen) | 11,51 | 11,91 | 13,11 | 13,78 | 15,11 | 19,11 | 23,11 | 35,11 |
| Gleiche Dauer | überlastet (102,9 %) | 35,48 | 19,22 | 18,42 | 18,50 | 21,40 | 25,07 | 36,75 |

**„Viele kurze Ausfälle sind besser als wenige lange“ gilt beim Fortsetzen, nicht allgemein.** Über alle Einstellungen der Regler gezählt (je Verteilung 920 Paare aus Verfügbarkeit und Last, acht Reparaturdauern): Beim Fortsetzen steigt die Durchlaufzeit in allen 3 680 Fällen mit der Reparaturdauer. Beim Neuziehen steigt sie nur bei exponentieller Dauer durchgehend (920 von 920, dort ist es dasselbe Gesetz wie das Fortsetzen), bei fester, gleichverteilter und Erlang-4-Dauer in 0 von je 920. Bei gleicher Dauer steigt sie in 0 von 3 680, und die kürzeste Reparatur (1 min) ist in 0 von 3 680 Fällen die beste.

**Die Abkürzung „Auftragsdauer durch die Verfügbarkeit teilen“** trifft beim Fortsetzen die mittlere Fertigstellungsdauer, aber nicht ihre Streuung. Wartezeit bis zum Beginn (exponentiell, Kranwerte): bei 6,67 min Reparatur 23,1 % zu niedrig, bei 20 min 47,4 %, bei 60 min 73,0 %. Beim Fortsetzen wartet man bei 30 min Reparatur 20,89 min, bei 1 min 9,29 min (Faktor 2,25), bei gleicher Verfügbarkeit. **Das ist Lehrbuchwirkung** (M/G/1, Streuung der Fertigstellungsdauer). Dass Streuung Wartezeit erzeugt, zeigt [M/G/1 und Kingman](https://github.com/sebastian-hanisch/mg1-kingman-demo); diese Demo wendet denselben Mechanismus auf Ausfälle an.

### Welcher Test findet welche Verwechslung?

Prüfverfahren: je Regel ein Lauf, Durchlaufzeiten in 20 Stapel, Meldung ab mehr als zwei Standardfehlern Abstand. **Gepaart** mit denselben Aufträgen und Ausfällen, **ungepaart** mit unabhängigen. Kranwerte, 200 Wiederholungen, **10 000 Aufträge je Lauf** (Meldungen von 200):

| Verteilung | Fortsetzen / Neu ziehen | Neu ziehen / Gleiche Dauer | Fortsetzen / Gleiche Dauer |
|---|---|---|---|
| exponentiell: gepaart / ungepaart | 12 / 11 (dasselbe Gesetz) | 173 / 92 | 176 / 98 |
| fest | 91 / 35 | 0 / 16 (dieselben Läufe) | 91 / 35 |
| gleichverteilt | 76 / 29 | 25 / 12 | 95 / 41 |
| Erlang-4 | 63 / 27 | 53 / 23 | 130 / 50 |

- **Für die Durchlaufzeiten ist die exponentielle Dauer blind für „Fortsetzen“ gegen „Neu ziehen“** (Gedächtnislosigkeit: Beginn, Ende und Zahl der Versuche haben dasselbe Gesetz; die verlorene Arbeit unterscheidet die Regeln), **fest ist blind für „Neu ziehen“ gegen „Gleiche Dauer“** (Lauf für Lauf identisch; gepaart nie gemeldet, die 16 ungepaarten Meldungen sind Fehlalarme). Beides folgt aus der Theorie; gemessen ist, dass es sich im Test so zeigt.
- **Kontrolle** (dieselbe Regel gegen sich selbst, unabhängige Läufe, nominell rund 5 bis 6 %, also etwa 11 bis 12 von 200): bei 10 000 Aufträgen 9 bis 16 Meldungen, bei 50 000 10 bis 18, **bei 1 000 Aufträgen 30 bis 74**. Bei 1 000 Aufträgen meldet das Verfahren also weit häufiger falsch als nominell.
- Eine Verteilung, die eine Verwechslung sehen kann, findet sie in einem Lauf nicht in jedem Fall: Bei gleichverteilter Dauer meldet das ungepaarte Verfahren „Neu ziehen“ gegen „Gleiche Dauer“ (exakt 10,93 gegen 11,19 min) in 12 von 200 Wiederholungen, also so oft wie in der Kontrolle; gepaart in 25, bei 50 000 Aufträgen gepaart in 22.
- Vorab erwartet war, dass dieser ungepaarte Test in weniger als der Hälfte der Fälle trennt (bestätigt: 12 von 200) und dass der gepaarte öfter trennt (bestätigt: 25 gegen 12).

Die Zahlen gelten für dieses Prüfverfahren und die Kranwerte. Unabhängige Wiederholungen statt Stapelmitteln oder Vergleiche der ganzen Verteilung sind nicht geprüft.

### Wann läuft die Ausfalluhr?

Nur exponentielle Dauer und Fortsetzen, eine Station, **Zeit neben der Arbeit** (Durchlaufzeit minus Bearbeitungszeit). Mit der Kalenderuhr (auch der leere Kran fällt aus, gleiche Rate b und Reparatur r) ist sie um b r² / (1 + b r) = r (1 − A) länger, unabhängig von der Last (elementar hergeleitet; Test gegen Markov-Kette und Simulation):

| Last | Reparatur 6,67 min | Reparatur 30 min |
|---|---|---|
| 50 % | +21,4 % | +55,1 % |
| 80 % | +5,7 % | +14,2 % |

Zwei Stationen, Station 1 hat immer Arbeit, Durchsatz je Stunde bei den Kranwerten: Kalenderuhr gegen Arbeitszeituhr −7,5 % bei einem Platz, −4,5 % bei zwei, −3,1 % bei drei, −1,7 % bei fünf, −0,6 % bei zehn. Bei einem Platz arbeiten die Stationen abwechselnd: 13,50 je Stunde mit der Arbeitszeituhr.

### Der Mittelwert, den kein Lauf sieht

Lognormale Dauer mit gleicher Dauer von vorn: Bei jedem b > 0 ist E[e^{bS}] unendlich, also auch die mittlere Fertigstellungsdauer. **Voraussetzung:** eine unbeschränkte Dauer (der Zufallsgenerator selbst liefert höchstens rund 60 min; so lange Dauern kämen in Läufen dieser Länge auch ohne diese Grenze praktisch nie vor). Ist die Dauer beschränkt (jede wirkliche Tätigkeit), sind alle Momente der Fertigstellungsdauer endlich; die mittlere Durchlaufzeit ist endlich, solange die Auslastung unter 100 % bleibt. Beides hängt an der Schranke. Gekappt bei T Minuten (Kranwerte, exakt integriert):

| T in min | P(Dauer > T) | mittlere Fertigstellungsdauer | mittlere Durchlaufzeit |
|---|---|---|---|
| 20 bis 3 000 | 10^-7 bis 10^-55 | 2,27 min | 12,38 bis 12,39 min |
| 4 000 | 10^-59 | 2,27 min | 92,10 min |
| 6 000 | 10^-66 | 2,27 min | 2,4 · 10^24 min |
| 10 000 | 10^-74 | 2,65 min | 2,0 · 10^74 min |
| 15 000 | 10^-81 | 3,8 · 10^28 min | überlastet |

Die Durchlaufzeit wächst früher als die Fertigstellungsdauer, weil in ihr das zweite Moment mit e^{2bS} steckt. Einzelne Läufe (je Länge 10 mit festen Seeds) bleiben im Bereich weniger Minuten: Ihre Durchschnitte liegen bei 1 000 Aufträgen zwischen 7,1 und 16,7 min, bei 10 000 zwischen 10,2 und 15,3 min, bei 50 000 zwischen 11,8 und 13,4 min; die längste dabei gezogene Dauer war 16,0 min. Diese Durchschnitte rücken zusammen und **schätzen trotzdem keinen Mittelwert des Modells**.

### Ein Lauf täuscht

- 20 Läufe zu 20 000 Aufträgen an den Kranwerten bei gleicher Dauer: 14,80 bis 31,50 min um den exakten Wert 18,42 min; 14 davon darunter.
- Verfügbarkeit 88 %, Reparatur 1 min, Last 70 %, exponentiell, 1 000 Aufträge: exakt 192,29 min, **alle 20 Läufe liegen darunter** (22,89 bis 152,17 min). Dort ist die Auslastung bei gleicher Dauer 96,3 % (die 70 % beziehen sich auf das Fortsetzen) und E[C^4] unendlich. Die Läufe sind kurz, starten leer und laufen nahe an voller Auslastung; das Beispiel trennt diese Ursachen nicht. Es ist **nach Sicht gewählt**: Die Einstellung diente als Probe für das fehlende vierte Moment und steht hier, weil dort alle Läufe darunter lagen; sie ist kein Regelfall (an den Kranwerten sind es 14 von 20). Die 20 Zufalls-Seeds standen vorher fest.
- Über alle Reglerstände (88 320 Zellen aus Verteilung, Reparatur, Verfügbarkeit, Last und Regel) ist der Kran in 1 779 Zellen überlastet; eine stabile Zelle mit unendlichem Mittel gibt es nicht. In **135 stabilen Zellen ist E[C^4] unendlich** (davon 48 ohne endliches E[C^3]), alle mit gleicher Dauer, exponentiell, Reparatur 1 oder 2 min, Verfügbarkeit 80 bis 88 % und Last 50 bis 74 %. Dort zeigt die App einen Hinweis.

### Simulation neben den exakten Werten

Je Zelle 24 Läufe zu 200 000 gezählten Aufträgen: An den Kranwerten (4 Verteilungen × 3 Regeln) liegen alle 12 Zellen höchstens 1,2 Standardfehler vom exakten Wert entfernt. In 23 weiteren Zellen (die Einstellungen der Presets und einige Ecken; vor dem Lauf im Skript festgelegt, nur Zellen mit endlichem E[C^4]) ist der größte Abstand 2,7 Standardfehler.

### Schichtende (nur als Absatz in der App)

Eigenes Gate: Besetzungsblöcke im Wechsel mit 1,5 Ankünften je Minute auf 6 Spuren (75 % Last) und 0,6 je Minute auf 3 Spuren (60 %), Abfertigung exponentiell mit Mittel 3 min, 8 Läufe. „Unterbrechen und vorn einreihen“ statt „zu Ende führen“ erhöht den Anteil mit mehr als 10 min Wartezeit um 0,28 Prozentpunkte bei 60-Minuten-Blöcken, 0,46 bei 30 und 0,60 bei 15, und die mittlere Wartezeit um 9,4 %, 17,3 % und 30,3 %. Die entfallende Mehrarbeit ist nicht als Kosten gezählt; andere Lasten sind nicht gemessen. Vorab war mit mindestens 5 Prozentpunkten gerechnet worden; das ist **nicht** eingetreten.

## Presets

Alle Presets nutzen den Zufalls-Seed 35, der vor jeder Messung feststand, und 20 000 gezählte Aufträge. Jedes weicht in höchstens einem Regler vom Standard ab. Die Kriterien wurden vorab festgelegt; „von 200“ zählt, wie oft das Laufkriterium mit den neuen Seeds 2000 bis 2199 gilt.

| Preset | exakt | Laufkriterium | Seed 35 | von 200 |
|---|---|---|---|---|
| Kranwerte: drei Regeln, zwei Ergebnisse | 13,78 = 13,78; 18,42 | gleiche Dauer mindestens 15 % über Fortsetzen | +30,0 % | 200 |
| Feste Dauer: neu ist gleich | 9,33 / 10,64 / 10,64 | Neu ziehen und Gleiche Dauer identisch | identisch | 200 |
| Gleichverteilt: alle drei verschieden | 9,70 / 10,93 / 11,19 | drei verschiedene Ereignisfolgen | verschieden | 200 |
| Viele kurze Ausfälle: gleiche Dauer überlastet | 11,51; 102,9 % | Bestand unter Gleiche Dauer: zweite Hälfte mindestens doppelt so hoch | 174,5 → 552,9 | **150** |
| Wenige lange Ausfälle: Abstand unter 6 % | 35,11 gegen 36,75 | keines | – | – |
| Fast volle Last (95 %) | 57,11 gegen 193,80 | Gleiche Dauer über Fortsetzen | 279,93 gegen 78,31 min | 200 |

Das Kriterium des vierten Presets ist **schwach**: Mit 102,9 % wächst die Schlange langsam gegenüber ihren Schwankungen, und der Bestand verdoppelt sich nur in 150 von 200 Läufen. Umgekehrt verdoppelt er sich auch ohne Überlast: beim Preset mit 95 % Last in 43 und beim Preset mit 60 min Reparatur in 20 von 200 Läufen. Die App sagt deshalb nicht aus einem Lauf, dass der Kran überlastet ist. Beim Preset mit 60 min Reparatur liegt „Gleiche Dauer“ im Lauf in 27 von 200 Seeds sogar unter „Fortsetzen“. Zwei Preset-Namen weichen von den vorab notierten ab, weil „der Kran läuft voll“ nur für gleiche Dauer gilt und „zählt kaum“ eine Wertung war.

## Ehrliche Grenzen

- Die Demo sagt **nicht**, welche Regel für einen wirklichen Kran richtig ist.
- Eine Station, keine Reihenfolgewahl, keine Sicherungspunkte, Ausfälle unabhängig von Auftrag und Last.
- Die Meldequoten gelten für das beschriebene Prüfverfahren an den Kranwerten.
- Die Kalenderuhr ist nur für exponentielle Dauer und Fortsetzen verglichen; die Zwei-Stationen-Kette nur für exponentielle Zeiten.
- Die Aussage „Mittel unendlich“ bei lognormaler Dauer gilt dem Modell mit unbeschränkter Dauer.
- Ein einzelner Lauf streut stark, besonders bei hoher Last und langen Reparaturen.
- Die Aussage zum vierten Moment stützt sich auf Literatur, die hier nur aus Trefferangaben bekannt ist; sie ist nicht selbst nachgerechnet.
- Rechenzeit: Der Hauptlauf aller drei Regeln braucht höchstens einige Zehntelsekunden; die Experimente „Ein Lauf täuscht“, „lognormal“ und die Gegenprobe rechnen beim ersten Aufruf mit. Am Reglerrand (kurze Reparaturen, 80 % Verfügbarkeit, 95 % Last, 50 000 Aufträge) kann ein Seitenaufbau rund 10 s dauern (auf dem Entwicklungsrechner).

## Verifikation

**Testzahl:** 409 Tests (`pytest tests -q -n 4`).

| Prüfung | Datei | Anderer Rechenweg? |
|---|---|---|
| Mini-Instanzen von Hand (ein Auftrag mit drei Regeln, Vorrang bei Gleichstand, beide Ausfalluhren, Momente, zwei Stationen) | `test_simulation.py`, `test_exakt.py`, `test_regeln.py` | Handrechnung |
| Simulator Tick für Tick aus den Annahmen, ohne Ereignisliste und ohne die Regelfunktion, auf 250 Zufallsinstanzen je Regel und Ausfalluhr, samt Zeitstreifen | `test_oracle_unterbrochene_uhr.py` | ja |
| Momente aus der Laplace-Transformierten (Ableitung auf einem Kreis in der komplexen Ebene), mit scipy gemittelt; Wachstum wie e^{kbs} | `test_oracle_unterbrochene_uhr.py` | ja |
| Pollaczek-Chintschin, Kalenderuhr und zwei Stationen gegen eigene Simulationen; Kappgrenzen gegen scipy | `test_oracle_unterbrochene_uhr.py` | ja |
| Störungsweise Rechnung gegen Ereignisliste auf 600 winzigen Instanzen mit Gleichständen, Zähler je Zweig | `test_simulation.py` | gleiche Quelle |
| Zufall bitgleich bzw. höchstens 1 ulp gegen die skalare Vorlage | `test_zufall.py` | ja (`decimal`) |
| Messzahlen dieses README (ohne die Rechenzeit am Reglerrand und die Angaben zum Testaufbau) | `test_claims.py` | vorgerechnete Dateien plus Stichproben neu gerechnet |
| Verdikte an handgesetzten Werten, Presets, Randfälle, Layout, AppTest, Footer, Laufzeit-Importe, Determinismus | übrige Dateien | – |

Nicht neu gerechnet werden in den Tests die vollen Messreihen (dafür `generate_precomputed.py` und `tools/nachmessung.py`) und die Rechenzeiten. Alle Rechenwege und Orakel stammen aus derselben Quelle (KI-gestützt erstellt); eine unabhängige Prüfung durch Dritte steht nicht dahinter.

## Dateistruktur

| Datei | Zweck |
|---|---|
| `.github/workflows/tests.yml` | CI: Push, Pull Request, wöchentlicher Canary |
| `app.py` | Streamlit-App |
| `uuh_regeln.py` | die Unterbrechungsregel und die Ausfalluhr |
| `uuh_simulation.py` | Ereignisliste und störungsweise Rechnung |
| `uuh_exakt.py` | Momente, Existenzgrenzen, Pollaczek-Chintschin, Ketten, Kappgrenzen |
| `uuh_pruefung.py` | Prüfverfahren mit Stapelmitteln |
| `uuh_schicht.py` | Schichtende am Gate |
| `uuh_evaluation.py` | Kennzahlen, Zeitstreifen, Verdikte |
| `uuh_visualization.py` | Plotly-Abbildungen |
| `uuh_zufall.py`, `uuh_rng.py` | Zufall (vektorisiert) und unveränderte skalare Vorlage |
| `uuh_constants.py`, `uuh_presets.py`, `uuh_layout.py` | Regler, Presets, Permalink, fester Kopf |
| `modul_frisch.py` | lädt Hilfsmodule nach einem Update neu |
| `generate_precomputed.py`, `precomputed_sweep.json` | vorgerechnete Nachweisquoten, Gegenprobe, Schichtende |
| `tools/nachmessung.py`, `tools/nachmessung.json`, `tools/PRESET_SWEEP.md` | Presets, 200 Seeds, Simulation, Reglerraster, Rechenzeiten |
| `tests/` | Tests |

## Bewusst nicht umgesetzt

Sicherungspunkte und Teilfortschritte, Ausfälle, die von der Last abhängen, mehrere Kräne mit Wechsel des Auftrags, Reihenfolgeregeln, andere Verteilungen der Ausfälle und der Reparatur. Das Schichtende ist nur als Absatz beschrieben.

## Lokal ausführen

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Vorgesehen ist Python 3.14 in der Streamlit Community Cloud; die CI rechnet mit Python 3.12.

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Gebaut mit Streamlit, Plotly und NumPy; SciPy nur in den Tests.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zur Reihe: [Ereignisdiskrete Simulation: Uhr, Stau, Prüfung](https://sebastianhanisch.net/konzepte-ereignissimulation.html).
