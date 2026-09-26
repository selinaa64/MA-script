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

### K26 — Die Bewertungsreferenz ist der Join beider Quellen, nicht eine von beiden

**Der Befund.** In den Fenster- und COMBI-Runs löst der Erschütterungssensor
aus, ohne dass eine Erschütterung gelabelt wurde. Das ist richtig so:
`labels.csv` hält Handlungen fest, und die Versuchsperson hat dort das Fenster
bedient, nicht am Sensor gerüttelt. Fensterkontakt und Erschütterungssensor
sind aber derselbe Knoten `0x748c`, deshalb erzeugt jede Fensterbewegung
potentiell beides.

| | gelabelt | ungelabelt |
|---|---:|---:|
| Erschütterungsepisoden (`VIBRATION_DETECTED`) | 20 in 4 Runs | **46 in 7 Runs** |

Beleg an E-W-B/run01, gemeinsame Zeitachse aus beiden Quellen:

| t | Quelle | |
|---:|---|---|
| 0,0 s | LABEL | window_open (trial 1) |
| 1,6 s | API | ShutterContact = OPEN |
| 2,8 s | API | VibrationSensor = **VIBRATION_DETECTED** |
| 7,1 s | LABEL | window_close (trial 1) |
| 7,2 s | API | ShutterContact = CLOSED |
| 39,7 s | API | VibrationSensor = NO_VIBRATION |

Trial 4 desselben Runs zeigt den Gegenfall: dort liegen 41 s zwischen Öffnen
und Schließen, der 30-s-Timer war abgelaufen, und es entstehen **zwei**
Episoden. Trial 5 zeigt den dritten Fall: Öffnen ohne jede Auslösung.
Sechs Episoden auf zehn Kontaktwechsel.

**Warum das eine Konsequenz erzwingt.** Wird gegen `events.csv` bewertet,
zählt in diesen 7 Runs jede korrekte Erkennung einer Erschütterung als
Fehlalarm. Die berichtete Fehlalarmrate wäre dann nicht konservativ, sondern
falsch. Werden aus diesen Runs zusätzlich Nullfenster gezogen, lernt das
Modell, dass eine Erschütterungssignatur *keine* Erschütterung bedeutet.

**Durch Nachaufnehmen nicht behebbar.** Jede Aufnahme mit Fensterereignissen
erzeugt ungelabelte Erschütterungen — das folgt aus der Bauart des Knotens.
Zusätzliche E-S-Runs vergrößern nur die Menge, nicht die Vielfalt: gelabelte
Erschütterung kommt dann weiterhin ausschliesslich im E-S-Kontext vor, und
das Modell kann Runeigenschaften statt Sensorverhalten lernen.

**Zusätzlich gemessen:** alle 199 Kontakt- und Erschütterungsmeldungen sind
**52-Byte-Frames desselben Knotens**. Über die Framegröße sind die beiden
Dienste nicht trennbar. Was trennt, ist die Kurzadresse `wpan_src16` (im
Klartext, trennt Bewegungsmelder von Fensterknoten) und innerhalb des
Fensterknotens der zeitliche Abstand zum vorangehenden Frame.

**Konsequenz.** Weder `events.csv` noch `api_events.csv` ist die
Bewertungsreferenz. Die Referenz ist ihr Join in einer dritten Datei
(`prepare/build_eval_reference.py` → `eval_events.csv`), die je beobachtbarem
Ereignis beide Ebenen als Spalten trägt:

- die Meldungsebene (Dienst und Zustand) aus `api_events.csv`
- die Handlungsebene (Label) aus `events.csv`, sofern zuordenbar
- eine **Herkunftsspalte** je Erschütterung: `shock_standalone`,
  `shock_from_open`, `shock_from_close`, `restore`
- Sperrintervalle je Run für die Ziehung der Nullverteilung

Damit entfällt die Wahl zwischen beiden Ebenen: Erschütterung bleibt eine
vollwertige Klasse mit allen 66 Episoden, und es ist jederzeit ablesbar,
welche davon gewollt waren.

**Zwei Grenzen, die dabei einzuhalten sind.**

1. Die Herkunftsspalte wird aus der API bestimmt — das ist zulässig, weil in
   der Referenz bewertet und nicht entschieden wird. Der Detektor darf sie
   nicht verwenden; er muss den Kontakt-Erschütterungs-Abstand aus dem
   Zigbee-Kanal ableiten. Zwei getrennte Codepfade.
2. Die Schwelle von rund 2,15 s (siehe `notes_api_ground_truth.md`,
   Abschnitt 4) stammt aus n = 11 über alle Daten. Als beschreibender Befund
   ist das zulässig, als fester Parameter nicht — sie wird je Trainingsfaltung
   neu bestimmt.

**Runs, die für die Nullverteilung ausfallen:** E-M-A/run01, E-S-A/run01 und
E-S-C/run01 haben Ereignisse, aber keine Long-Poll-Referenz. Wo dort
Erschütterungen lagen, ist unbekannt; aus ihnen dürfen keine Negativfenster
gezogen werden. Die reinen Baselines ohne Long-Poll (B-A, B-C) sind
unproblematisch, weil sie nachweislich ereignisfrei sind.

### Keine Konsequenz

- Kein Ereignis muss verworfen oder umgelabelt werden.
- Die unterschiedliche Zeitabdeckung der Kanäle wirkt sich auf kein
  einziges Ereignis aus.
