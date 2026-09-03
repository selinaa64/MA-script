# Ground Truth (Stufe 2, Teil A2)

Erzeugt mit `prepare/build_ground_truth.py` aus den `labels.csv` des
Datensatzes und dem Run-Index aus Teil A.

Ausgabe unter `pipeline_output/prepared/ground_truth/`:

| Datei | Inhalt |
|---|---|
| `events.csv` | eine Zeile je gelabeltem Ereignis |
| `run_gt.csv` | eine Zeile je Run mit Anzahlen und Fensterprüfung |

**Trennungsprinzip:** Diese Dateien sind ausschliesslich Ground Truth. Sie
liegen bewusst in einem eigenen Unterordner und nicht im Run-Index, damit
sie nicht versehentlich in den Merkmalsraum gelangen. Der Run-Index
beschreibt technische Eigenschaften der Aufnahmen, die Ground Truth
beschreibt, was tatsächlich passiert ist.

## 1. Umfang

**137 Sensorereignisse** und **4 Kontextmarker** in 32 Runs.

| Art | Aktion | Anzahl |
|---|---|---:|
| Sensorereignis | motion | 39 |
| Sensorereignis | window_open | 34 |
| Sensorereignis | window_close | 34 |
| Sensorereignis | shock | 30 |
| | **Summe** | **137** |
| Kontextmarker | app_open | 2 |
| Kontextmarker | app_close | 2 |

**Die Unterscheidung ist keine Formsache.** `app_open` und `app_close`
kommen ausschliesslich in B-SESSION/run01 und run02 vor — und das sind
Baselines, in denen kein Sensor ausgelöst wurde. Die beiden Marker
kennzeichnen den Zustandswechsel eines *Störfaktors*: sie trennen die drei
Abschnitte App-zu / App-offen / App-zu innerhalb desselben Runs und
ermöglichen damit die Messung des App-Confounds ohne Vergleich zwischen
Runs.

Sie sind niemals eine Klasse für den Klassifikator. Die Zahl, mit der
gerechnet und die in der Arbeit berichtet wird, ist **137**.

Im Code sind beide Arten getrennt: `SENSOR_EVENTS` gegen
`CONTEXT_MARKERS`, in `events.csv` als Spalte `kind`
(`sensor_event` / `context_marker`), in `run_gt.csv` als getrennte Zähler
`n_sensor_events` und `n_context_markers`.

Verteilung über die Bedingungen:

| Bedingung | Ereignisse |
|---|---|
| E-W-B | 20 × open, 20 × close |
| E-W-D | 10 × open, 10 × close |
| E-M-B | 20 × motion |
| E-M-D | 10 × motion |
| E-M-A | 5 × motion |
| E-S-B, E-S-D | je 10 × shock |
| E-S-A, E-S-C | je 5 × shock |
| E-COMBI | 4 × motion, 4 × open, 4 × close |
| B-SESSION | 2 × app_open, 2 × app_close |

Zehn Runs enthalten keine Ereignisse: B-A ×2, B-B ×4, B-C, B-D ×2, B-LONG.
Das sind die reinen Baselines und damit die Nullverteilung.

## 2. Fensterprüfung

| Prüfung | Ergebnis |
|---|---:|
| Ereignisse ausserhalb des Gültigkeitsfensters | **0** von 141 (137 + 4) |
| kleinster Abstand zum Fensteranfang | 37,8 s |
| kleinster Abstand zum Fensterende | **160,8 s** |
| Ereignisse mit weniger als 60 s Abstand zum Fensterende | **0** |

Die letzte Zeile beantwortet K13 direkt: bei einem Post-Roll von 60 s liegt
für **jedes** Ereignis das vollständige Merkmalsfenster innerhalb des
gemeinsamen Zeitbereichs beider Kanäle. Die Prüfung korrigiert derzeit
nichts, sie belegt, dass nichts zu korrigieren ist.

## 3. Zweite Ground-Truth-Quelle

26 von 32 Runs enthalten eine `longpoll_events*.jsonl`. Es fehlen genau
sechs: B-A/run01, B-A/run02, B-C/run01, E-M-A/run01, E-S-A/run01,
E-S-C/run01 — also ausschliesslich A- und C-Bedingungen, in denen kein
lokaler API-Client lief. Das ist kein Defekt, sondern eine Eigenschaft
dieser Bedingungen.

## 4. Formatunterschied in den Labels

Es gibt zwei `labels.csv`-Formate: die neueren Aufnahmen haben
`(id, run, trial, action, epoch, config)`, die kurzen Baselines nur
`(action, epoch)`. Betroffen sind die vier Ereignisse in B-SESSION, denen
die `trial`-Angabe fehlt.

Die `trial`-Werte der übrigen Runs verteilen sich auf 1 bis 5 mit 28, 28,
28, 28 und 25 Ereignissen. Die drei fehlenden in trial 5 stammen aus
E-COMBI, das nur vier Durchgänge hat.

## 5. Konsequenzen

### K15 — Ground Truth physisch getrennt halten

`events.csv` und `run_gt.csv` werden nie an die Paket- oder Merkmalsdaten
angejoint, sondern ausschliesslich zur Bewertung herangezogen. Der Anker
für Fenster kommt aus dem Verkehr, nicht aus den Labels.

### K16 — Post-Roll-Prüfung bleibt, greift aber aktuell nicht

Der kleinste Abstand eines Ereignisses zum Fensterende beträgt 160,8 s.
Ein Post-Roll von bis zu 160 s wäre für den vorhandenen Datensatz noch
unkritisch. Die Prüfung aus K13 bleibt trotzdem im Fensterbau, weil sie bei
kürzeren Runs oder längeren Fenstern greifen muss.

### K17 — Gruppierung braucht einen definierten Schlüssel

Für Trainings- und Testtrennung (LORO, Trial-Gruppierung) wird `trial`
gebraucht. B-SESSION hat keine Angabe. Da es sich um Baselines ohne
Sensorereignis handelt, ist die saubere Lösung, die Trial-Gruppierung nur
auf die Event-Bedingungen anzuwenden und Baselines über `(condition, run)`
zu gruppieren — nicht, einen Ersatzwert zu erfinden.

### K18 — Auswertungen mit Long-Poll-Ground-Truth schliessen A und C aus

Sechs Runs haben keine `longpoll_events*.jsonl`. Jede Auswertung, die den
Long-Poll als Referenz nutzt, darf diese Runs nicht einschliessen,
andernfalls entsteht ein scheinbarer Ausfall, der eine Eigenschaft der
Bedingung ist. Die Spalte `has_longpoll_gt` in `run_gt.csv` ist dafür der
Filter.

### K19 — Kontextmarker nie als Klasse behandeln

`app_open` und `app_close` markieren einen Störfaktor, kein Ereignis. Jede
Klassenbildung filtert auf `kind == "sensor_event"`. Umgekehrt werden die
Marker gebraucht, wenn der App-Confound in B-SESSION ausgewertet wird —
weglassen wäre also ebenso falsch wie mitklassifizieren.

### Keine Konsequenz

- Kein Ereignis muss verworfen oder umgelabelt werden.
- Die unterschiedliche Zeitabdeckung der Kanäle wirkt sich auf kein
  einziges Ereignis aus.
