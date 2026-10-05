# Problem B, Sicht A3: Kandidatenstrom und Regel im Long-Poll-Verkehr

**Status: FROZEN, eingefroren am 05.10.2026.** Ab jetzt werden an A3 keine
Regel, keine Tabelle, keine Toleranz und kein Zeitwert mehr geändert; auch
nicht aufgrund von Live-Läufen oder des Holdouts. Problem A,
Problem B/A1 und D6 (±0,5 s) sind unverändert. `E-W-B-GEN` und `E-COMBI`
wurden nicht verwendet. Die Live-Läufe (Funktionstest, Stresslauf) sind nicht
eingeflossen.

A3 gibt es nur mit lokalem Client: Konfiguration B und D (18 Ereignisruns, 9
Baselines). Alle Zahlen sind out of fold am Entwicklungssatz.

## 1. Festlegungen

| Stufe | Festlegung | Skript |
|---|---|---|
| Kandidat | `lp_zyklus` unverändert: vollständige 8444-Verbindung, deren Blockfolge vom Leerlaufzyklus abweicht, verankert am ersten abweichenden Block. Jeder Kandidat bleibt im Strom, auch mit unbekannter Nutzlast | `problem_b/build_candidates_a3.py` (Kern: `kr_kandidatenrate`) |
| Bezug | vorhandene Bezüge je Falte (`fold_bezug.py`), mit `wende_an` angewandt; nichts neu gelernt | ebenda |
| Klassifikation | Regeltabelle Nutzlast → Meldungsart, je Falte aus den Trainingsruns gelernt (`RegelA3` aus Problem A). Nur beobachtete Nutzlasten, keine abgeleiteten. Nicht in der Tabelle = `unknown`: Kandidat ja, Alert nein | `problem_b/regeln_a3.py` (`A3Tabelle`) |
| Follow-up | `restore` nie Alert; `shock` ist Follow-up, wenn höchstens 4,5 s davor ein `window_open` oder `window_close` lag (nicht notwendig der vorige Kandidat); sonst wird nichts unterdrückt | `problem_b/regeln_a3.py` (`A3Folge`) |
| Auswertung | getrennt B (4 Falten), D (2 Falten), „B+D combined“ (2 Falten; nicht `pooled`) | `problem_b/eval_a3.py` |

Kein ML-Modell und keine neu optimierte Schwelle. Die beiden Zeitwerte sind
übernommen: ±0,5 s ist D6, die 4,5 s sind die Kontextlänge von R1 aus A1.
Keiner von beiden wurde an A3 nachgestellt.

Die Regeln von A1 (`problem_b/regeln.py`) sind unverändert; die A3-Regeln
stehen deshalb in einer eigenen Datei.

## 2. Referenz und Zuordnung

```text
manuell gelabelte Zielhandlung (labels.csv)
→ Zigbee-Anker (events_anker.csv, aus dem entschlüsselten Zigbee-Mitschnitt)
→ A3-Kandidat, dessen Block höchstens ±0,5 s (D6) vom Anker beginnt
```

- Zielereignisse in B und D: 120 gelabelte Handlungen, davon 117 mit
  `anchor_status = ok` und 3 `zeit_unsicher`. Die drei unsicheren gehen in
  keine zusammengefasste Kennzahl ein.
- Die Ankertabelle verbindet Label und Frame in B und D über die Liste der
  API-Meldungen. Damit die API nicht als unabhängige Referenz gilt, bildet
  `eval_a3.py` die Zuordnung ein zweites Mal ohne API (Label → nächstes
  Zigbee-Ereignis passender Art, gierig, Toleranz 15 s wie in
  `build_eval_reference.py`). Ergebnis: 18 von 18 Runs identisch, 120 von 120
  Labels mit demselben Frame.
- Stimmt die Zuordnung ohne API nicht in jedem Run mit der Ankertabelle
  überein, bricht `eval_a3.py` ab (harte Bedingung, kein Hinweis).
- Kandidat und Anker werden gierig nach dem kleinsten Abstand gepaart; jeder
  höchstens einmal. Die API-Zeit geht nicht ein.

**Folgemeldungen.** Auch Art und Zeitpunkt der induzierten Erschütterungen
und der Rückstellungen lassen sich aus dem entschlüsselten Zigbee-Mitschnitt
allein bestimmen. `eval_a3.py` wendet dafür dieselbe Funktion
(`classify_episodes` aus `build_eval_reference.py`, die in A und C ohnehin
die Referenz bildet) nur auf die Zigbee-Ereignisse der B- und D-Runs an und
vergleicht Frame für Frame mit der Ankertabelle
(`folge_zigbee_pruefung.csv`):

| Art laut Ankertabelle | Anker mit Frame | gleiche Klasse und Rolle allein aus Zigbee |
|---|---|---|
| Zielereignis | 120 | 120 |
| induzierte Erschütterung | 41 | 41 |
| Rückstellung | 71 | 71 |

Die Referenz der Folgemeldungen ist damit unabhängig von der API. Nicht
bestätigen lassen sich zwei API-Meldungen in E-W-D/run01 (eine induzierte
Erschütterung und ihre Rückstellung), zu denen der Zigbee-Frame fehlt
(`kein_zigbee`); sie haben keinen Anker und erscheinen im Strom als „ohne
Referenz“.

## 3. Kandidatenstrom

- Selbsttest: Mit dem Bezug aller Baselines ergibt der Strom dieselben 314
  Kandidaten wie die Analyse (235 in Ereignisruns, 79 in Baselines).
- Die Kandidaten hängen nicht vom Bezug der Falte ab (0 von 20 Runs
  verschieden).

Nutzlasten in den Ereignisruns: 1004 (29), 1006 (30), 1037 (29), 1054 (54),
1060 (64), 1785 (1), 1818 (1), 1835 (18), 1841 (8), 945 (1).

## 4. Generator

| Größe | B | D | B+D combined |
|---|---|---|---|
| Zielereignisse (Anker ok) | 78 | 39 | 117 |
| Candidate Recall | 77 von 78 | 38 von 39 | 115 von 117 |
| Kandidaten in den Ereignisruns | 156 | 79 | 235 |
| Kandidaten je Zielereignis | 1,95 | 1,98 | 1,96 |
| davon Folgen (induziert / Rückstellung) | 26 / 48 | 13 / 23 | 39 / 71 |
| davon ohne Referenz in ±0,5 s | 3 | 4 | 7 |
| Baseline-Stunden | 25,48 | 0,50 | 25,98 |
| Fehlkandidaten Baseline | 79 | 0 | 79 |
| Fehlkandidaten je Stunde, mit Sonderintervallen | 3,10 | 0 | 3,04 |
| Fehlkandidaten je Stunde, ohne Sonderintervalle | 0,04 | 0 | 0,04 |

- Die beiden Zielereignisse ohne Kandidat in ±0,5 s haben einen Kandidaten
  kurz danach: +0,98 s (E-S-D/run01, Nutzlast 1841) und +1,11 s
  (E-W-B/run01, Nutzlast 1785).
- 73 der 79 Baseline-Kandidaten stammen aus der Fehlerschleife des Clients
  in B-LONG (Nutzlast 1630), 5 aus Update, App-Sitzung und Verbindungen
  außerhalb des Takts, 1 liegt außerhalb jedes Sonderintervalls. Sie lösen
  keinen Alert aus, bleiben aber Fehlkandidaten des Generators.
- Für D gibt es nur 0,5 h Baseline; die Fehlkandidatenrate dort ist kaum
  belegt.

## 5. Regeltabelle und `unknown`

| Nutzlast | Meldungsart | in Falten (von 8) |
|---|---|---|
| 1004 | `window_open` | 8 |
| 1006 | `window_close` | 8 |
| 1037 | `motion` | 8 |
| 1054 | `restore` | 8 |
| 1060 | `shock` | 8 |
| 1835 | `restore` | 8 |
| 1841 | `shock` | 7 |
| 1818 | `motion` | 4 |

1785 steht in keiner Tabelle: Es gibt nur einen Fall, und sein Block liegt
1,11 s nach dem Anker, also ohne Referenz in ±0,5 s. 1787 kommt nicht vor und
wird nicht ergänzt.

`unknown` in „B+D combined“: 82 Kandidaten. 79 in Baselines; 3 in
Ereignisruns: 1818 (eine Bewegung, in ihrer Testfalte nicht in der Tabelle),
1785 (ein Öffnen), 945 (Batteriemeldung). In D zusätzlich zweimal 1841, weil
dort eine Falte nur drei Trainingsruns hat.

## 6. Follow-up

Übergänge zwischen aufeinanderfolgenden Kandidaten in den Ereignisruns:
**217** ist die Zahl ALLER Paare aufeinanderfolgender Kandidaten (235
Kandidaten in 18 Runs, je Run einer weniger). **44** davon haben 1 bis 4,5 s
Abstand; nur diese stehen in der Tabelle. Unter 1 s liegt kein Paar, die
übrigen 173 liegen über 4,5 s auseinander.

| Übergang | Paare mit 1–4,5 s |
|---|---|
| `window_open` → `shock` | 26 (und 1 als `unknown` → `shock`) |
| `window_close` → `shock` | 14 |
| `shock` → `window_close` | 1 (ein Zielereignis, 4,36 s) |
| `window_close` → `restore` | 1 |
| `restore` → `shock` | 1 (induziert, 3,09 s nach dem Schließen) |

Regel gegen die Referenz („B+D combined“):

| Referenz | Alert | Follow-up | restore | abstain |
|---|---|---|---|---|
| Ziel `shock` (eigenständig) | 29 | 0 | 0 | 0 |
| induzierte Erschütterung | 1 | 38 | 0 | 0 |
| Rückstellung | 0 | 0 | 71 | 0 |

Die eine nicht erkannte induzierte Erschütterung folgt auf das Öffnen mit
der unbekannten Nutzlast 1785; die Regel sieht dort kein Öffnen.

## 7. Ereignisebene

Recall | Precision | F1:

| Klasse | B | D | B+D combined |
|---|---|---|---|
| `window_open` | 0,947 \| 1,000 \| 0,973 | 1,000 \| 1,000 \| 1,000 | 0,966 \| 1,000 \| 0,983 |
| `window_close` | 1,000 \| 0,950 \| 0,974 | 1,000 \| 1,000 \| 1,000 | 1,000 \| 0,967 \| 0,983 |
| `motion` | 0,950 \| 1,000 \| 0,974 | 1,000 \| 1,000 \| 1,000 | 0,966 \| 1,000 \| 0,983 |
| `shock` | 1,000 \| 0,952 \| 0,976 | 0,900 \| 1,000 \| 0,947 | 0,967 \| 0,935 \| 0,951 |
| Macro-F1 (vier Zielklassen) | 0,974 | 0,987 | 0,975 |

| Größe | B | D | B+D combined |
|---|---|---|---|
| Alerts | 78 | 38 | 117 |
| davon richtig | 76 | 38 | 114 |
| Fehlalarme | 2 | 0 | 3 |
| Alerts auf Baselines (je Stunde) | 0 | 0 | 0 |
| Alerts je Zielereignis | 0,987 | 0,974 | 0,983 |
| Zielereignisse mit mehreren Alerts | 0 | 0 | 0 |
| unkorrigierte Cross-Clock-Latenz, Median / 90 % / Maximum | 0,24 / 0,29 / 0,80 s | 0,25 / 0,30 / 0,43 s | 0,25 / 0,29 / 0,80 s |

**Latenz.** Die Zahl in der Tabelle ist eine **unkorrigierte
Cross-Clock-Latenz**: `entscheidbar_ns` (letztes Paket des Blocks plus
Blockpause 0,24 s, Systemzeit des Pi) minus Zigbee-Anker (Zeit des Sniffers,
die der Systemzeit vorausläuft). Als reine Sensitivität, mit den Varianten
der Drift-QC (`latenz_drift.csv`; Kandidaten, Zuordnung und Alerts
unverändert):

| Variante | B | D | B+D combined |
|---|---|---|---|
| V0, unkorrigiert | 0,244 / 0,292 / 0,799 s | 0,250 / 0,296 / 0,425 s | 0,248 / 0,294 / 0,799 s |
| V1, je Run gemessen bzw. Median | 0,300 / 0,314 / 0,847 s | 0,304 / 0,319 / 0,433 s | 0,301 / 0,315 / 0,847 s |
| V2, −155,8 ppm | 0,298 / 0,308 / 0,844 s | 0,301 / 0,313 / 0,433 s | 0,299 / 0,311 / 0,844 s |
| V3, −179,5 ppm | 0,306 / 0,323 / 0,851 s | 0,308 / 0,326 / 0,434 s | 0,306 / 0,324 / 0,851 s |

Robuster Bereich: Median **0,25 bis 0,31 s**, 90 % unter 0,33 s, Maximum
0,80 bis 0,85 s. Unkorrigiert ist die Latenz im Median um rund 0,05 s zu
klein. Davon entfallen 0,24 s auf das Abwarten der Blockpause.

### Was nicht stimmt, Fall für Fall („B+D combined“)

Verfehlte Zielereignisse (3):

| Run | Ziel | Ursache |
|---|---|---|
| E-W-B/run01 | Öffnen | Nutzlast 1785 unbekannt; Block zudem 1,11 s nach dem Anker |
| E-M-B/run01 | Bewegung | Nutzlast 1818 in dieser Falte nicht in der Tabelle |
| E-S-D/run01 | Erschütterung | Block 0,98 s nach dem Anker, außerhalb ±0,5 s; als `shock` gemeldet, zählt aber als Fehlalarm |

Fehlalarme (3):

| Run | Alert | Ursache |
|---|---|---|
| E-W-B/run01 | `shock` | induzierte Erschütterung nach dem unbekannten Öffnen (1785) |
| E-S-D/run01 | `shock` | die eigenständige Erschütterung von oben, 0,98 s nach dem Anker |
| E-W-B/run04 | `window_close` | ein gelabeltes Schließen, dessen Zigbee-Anker `zeit_unsicher` ist (der Anker liegt 2,49 s später) |

Zwei der drei Fehlalarme sind also echte Zielereignisse, die an der
Referenz bzw. der Toleranz scheitern. Alle Abweichungen hängen an drei
Dingen: den seltenen Nutzlasten mit +781 B (1785, 1818, 1841), der Toleranz
±0,5 s und unsicheren Ankern. Die +781-B-Blöcke kommen durchweg später (0,40
bis 1,11 s nach dem Anker).

### B gegen D

- D hat weniger Trainingsruns je Falte (3 statt 9). In einer D-Falte fehlt
  1841 in der Tabelle; zwei Kandidaten werden dort `unknown` statt `shock`:
  die späte eigenständige Erschütterung aus E-S-D/run01 und eine induzierte
  Erschütterung. D hat dadurch keinen Fehlalarm; das verfehlte Zielereignis
  (Block außerhalb ±0,5 s) bleibt in beiden Auswertungen.
- B enthält die 24-h-Baseline; die Fehlkandidatenrate stammt praktisch nur
  von dort.

## 8. Grenzen

- **Absolute Nutzlastsignaturen sind systemspezifisch.** Die Tabelle hängt
  an der Größe der Meldung und damit vermutlich an Gerätenamen, Firmware und
  API-Version. Sie gilt für diesen Aufbau und ist keine übertragbare Regel.
- **+781-B-Varianten.** 28 von 235 Kandidaten (1785: 1, 1818: 1, 1835: 18,
  1841: 8). Unter den 60 Kontaktmeldungen im Strom (1004: 29, 1006: 30,
  1785: 1) ist es eine. Die Tabelle aus allen
  Entwicklungsruns (`tabelle_alle_entwicklungsruns.csv`) enthält 1818, 1835
  und 1841, aber nicht 1785 und nicht 1787. Ein Öffnen oder Schließen in
  dieser Variante wird nicht gemeldet, und seine induzierte Erschütterung
  wird dann als `shock` gemeldet.
- **Referenz.** Candidate Recall ist an ±0,5 s gebunden; die zwei Fehlfälle
  haben einen Kandidaten 1 s später.
- **D ist explorativ.** 0,5 h Baseline, zwei Runs je Klasse, je Falte drei
  Trainingsruns. Die Zahlen für D allein tragen keine eigene Aussage.
- **Kein Test im Dauerbetrieb.** Alle Zahlen stammen aus Aufnahmen mit einem
  Ereignis alle 60 bis 220 s.

## 9. Dateien

`pipeline_output/problem_b/a3/`: `kandidaten_roh.csv`, `kandidaten_runs.csv`,
`kandidaten_gt.csv`, `tabelle.csv`, `tabelle_alle_entwicklungsruns.csv`,
`alerts.csv`, `generator.csv`, `klassen.csv`, `fehlalarme.csv`,
`unknown.csv`, `uebergaenge.csv`, `unsicher.csv`,
`label_zigbee_pruefung.csv`, `folge_zigbee_pruefung.csv`,
`latenz_drift.csv`, `zusammenfassung.csv`.

Tests: sieben Invarianten in `tests/test_invarianten.py` (Strom ohne
Referenz und ohne Holdout; Regeln; Tabelle nur aus dem Training; Alerts;
Zielereignisse ohne API bestimmt; Folgemeldungen allein aus Zigbee bestimmt;
Latenz-Sensitivität ändert keine Zählung).

## 10. Prüfung vor dem Freeze (05.10.2026)

- Strom und Auswertung neu erzeugt: alle 14 bisherigen Ausgabedateien
  bytegleich; die Kennzahlen der Klassifikation sind unverändert.
- Latenz mit den Driftvarianten: siehe Abschnitt 7.
- Referenz der Folgemeldungen allein aus Zigbee: 41 von 41 und 71 von 71,
  siehe Abschnitt 2.
- Die Zuordnung Label → Zigbee ohne API ist Abbruchbedingung der Auswertung.
