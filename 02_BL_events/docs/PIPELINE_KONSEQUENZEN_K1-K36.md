# Pipeline-Konsequenzen K1–K36 (Entwurfsregeln der Stufen 0–3d, aus den Stufen-Notizen vom September 2026)

Herkunft: die neun Stufen-Notizen unter `analysis_pipeline/` (`extract_metadata/notes.md`, `extract_fields/notes.md`, `prepare/notes_run_index.md`, `notes_prepared_packets.md`, `notes_ground_truth.md`, `notes_api_ground_truth.md`, `notes_zigbee_ground_truth.md`, `notes_eval_reference.md`, `notes_busy_intervals.md`; Stand 32 Runs / 64 Dateien, September 2026) wurden am 22.10.2026 gelöscht (Git-Historie bis Commit 6437d14); ihre dauerhaft gültigen Inhalte sind die hier wörtlich übernommenen Konsequenzen K1–K36. **Zahlen in den Begründungen beziehen sich auf den damaligen Stand (32 Runs) und sind nicht aktuell**; aktuelle Zahlen stehen in `selina_notes_pipeline.md`, in den Helpern (`analysis_pipeline/**/helper_*.py`) und in `../../MASTERARBEIT_PIPELINE_VERSTEHEN.md` Abschnitt 4 B. Die Regeln sind im Code umgesetzt (Nachweis je Stufe dort). Docstrings in `prepare/build_eval_reference.py`, `prepare/build_zigbee_ground_truth.py` und `analysis_pipeline/prepare/helper_ground_truth.py` nennen noch die alten Notizdateien (Code bewusst unverändert).

## K1 — Vor jeder Zeitdifferenz nach Zeitstempel sortieren

*Quelle: `analysis_pipeline/extract_metadata/notes.md` (Stufe 0 (Metadaten)).*

Aus Befund 2. Die Dateireihenfolge der Pakete ist in 5 Aufnahmen nicht
streng monoton. Ohne Sortierung entstehen negative Interarrival-Zeiten,
die Minimum und Mittelwert verzerren, und „letztes Paket vor dem
Ereignis" kann das falsche Paket treffen.

Umsetzung in Stufe 2: nach dem Einlesen jeder Paket-CSV
`sort_values("frame_time_epoch", kind="stable")`, danach erst IAT und
Fensterzuordnung.

Betrifft: alle Kanäle, nicht nur die fünf auffälligen Dateien — die
Sortierung ist billig und macht das Verhalten unabhängig von der Datei.

## K2 — Zeitstempel nicht als float führen

*Quelle: `analysis_pipeline/extract_metadata/notes.md` (Stufe 0 (Metadaten)).*

Der Rücksprung von 37 ns in B-D/run01 war in einer float-basierten
Messung als „gleicher Zeitstempel" erschienen. `float64` hat bei
Epoch-Werten um 1,79·10⁹ nur noch etwa 100 ns Auflösung, die ETH0-Daten
sind aber nanosekundengenau.

Umsetzung: `frame_time_epoch` als Text einlesen und in Integer-Nanosekunden
umrechnen, oder mit `Decimal` arbeiten. Für pandas ist
`pd.to_datetime(..., unit=None)` mit datetime64[ns] ebenfalls exakt.

## K3 — Gültigkeitsfenster je Run mitführen

*Quelle: `analysis_pipeline/extract_metadata/notes.md` (Stufe 0 (Metadaten)).*

Aus Befund 3. Für jeden Run gilt:

    gueltig_von  = max(erster ETH0-Zeitstempel, erster Zigbee-Zeitstempel)
    gueltig_bis  = min(letzter ETH0-Zeitstempel, letzter Zigbee-Zeitstempel)

Umgesetzt in Stufe 2, Teil A (`prepare/build_run_index.py`). Alle Fenster
für Ereignisse und für die Nullverteilung werden darauf beschnitten.

## K4 — Nullverteilung auf den gemeinsamen Bereich beziehen

*Quelle: `analysis_pipeline/extract_metadata/notes.md` (Stufe 0 (Metadaten)).*

Wenn Baseline-Fenster als Negativbeispiele gezogen werden, darf die
Grundgesamtheit nicht die ETH0-Dauer sein, sondern der gemeinsame
Bereich. Sonst entstehen Fenster ohne Zigbee-Abdeckung, in denen
zigbee-basierte Merkmale strukturell leer sind — das Modell würde
„kein Zigbee-Frame" als Signal lernen, obwohl es ein Aufnahmeartefakt ist.

## K5 — Für künftige Aufnahmen: Sniffer-Start und -Stopp koppeln

*Quelle: `analysis_pipeline/extract_metadata/notes.md` (Stufe 0 (Metadaten)).*

Der Versatz beim Start und beim Ende entsteht, weil beide Mitschnitte
unabhängig gestartet und beendet werden. Im Aufnahmeskript sollte der
Zigbee-Sniffer vor dem ETH0-Sniffer gestartet und nach ihm beendet werden,
damit der Zigbee-Kanal den ETH0-Kanal immer vollständig überdeckt.

Keine Konsequenz für die vorhandenen Daten, nur für neue Aufnahmen.

## K6 — Strukturell leere Spalten von der Merkmalsbildung ausschließen

*Quelle: `analysis_pipeline/extract_fields/notes.md` (Stufe 1 (Paketextraktion)).*

`tls_record_opaque_type`, `wpan_src64`, `wpan_dst64` und
`tcp_analysis_retransmission` sind über den gesamten Datensatz leer. Sie
bleiben in den Stufe-1-CSVs erhalten, werden im Merkmalsmanifest aber mit
`excluded_reason = structurally_empty` geführt. Erneut prüfen, sobald neue
Aufnahmen dazukommen — ob eine Spalte leer ist, ist eine Eigenschaft des
Datensatzes, nicht des Feldes.

## K7 — TLS-Record-Typen auf 20–24 einschränken

*Quelle: `analysis_pipeline/extract_fields/notes.md` (Stufe 1 (Paketextraktion)).*

Nur im Standard definierte Typen zulassen, verworfene Zahl in die QC
schreiben (aktuell 1 von 111 874).

## K8 — Nicht-TCP-Verkehr bewusst behandeln

*Quelle: `analysis_pipeline/extract_fields/notes.md` (Stufe 1 (Paketextraktion)).*

1 664 ARP-, 162 IPv6-, 6 IGMP- und 1 816 UDP-Pakete werden aus
TCP-basierten Merkmalen ausgeschlossen, ihre Zahl je Fenster aber als
eigene Größe geführt. So bleibt die Paketsumme je Fenster nachvollziehbar.

## K9 — `tcp_stream` von tshark übernehmen

*Quelle: `analysis_pipeline/extract_fields/notes.md` (Stufe 1 (Paketextraktion)).*

Die Streamzuordnung stammt aus dem Dissector. Eine eigene Schlüsselung
über Portpaare wäre bei langen Aufnahmen falsch, weil Ports wiederverwendet
werden — in B-LONG ergäbe das rund 300 Streams weniger als vorhanden.

## K10 — Die 10-Sekunden-Grenze als Prüfgröße behalten

*Quelle: `analysis_pipeline/extract_fields/notes.md` (Stufe 1 (Paketextraktion)).*

Die größte Sendepause je Run ist der empfindlichste Ausfalldetektor der
Pipeline. Überschreitet sie auf eth0 deutlich 10 s, ist der Mitschnitt zu
prüfen, bevor er ausgewertet wird.

## K11 — Frame-Counter-QC je Run statt aggregiert

*Quelle: `analysis_pipeline/extract_fields/notes.md` (Stufe 1 (Paketextraktion)).*

Die Verlustquoten sind derzeit über alle 32 Runs summiert. Ein einzelner
schlechter Run verschwindet darin. Die Kennzahl gehört je Run in die
QC-Tabelle; die Gesamtzahl bleibt als Zusammenfassung.

## K11b — Zeitabstände nur über lückenlose Zähler bilden

*Quelle: `analysis_pipeline/extract_fields/notes.md` (Stufe 1 (Paketextraktion)).*

Ein verlorener Frame sieht in einer Zeitdifferenz wie eine echte, viel
längere Verzögerung aus. Jede Differenz zwischen zwei Frames desselben
Knotens wird deshalb nur gebildet, wenn der Frame-Counter lückenlos ist
(siehe K24 in `analysis_pipeline/prepare/notes_api_ground_truth.md`).

## K12 — Gültigkeitsfenster ist die Grundgesamtheit, nicht die Runlänge

*Quelle: `analysis_pipeline/prepare/notes_run_index.md` (Stufe 2a (Gültigkeitsfenster)).*

Ereignisfenster und Fenster der Nullverteilung werden auf
`[valid_from_ns, valid_to_ns]` beschnitten. Ohne diese Beschneidung
entstünden Fenster ohne Zigbee-Abdeckung, in denen die zigbee-basierten
Merkmale strukturell leer sind — das Modell würde „kein Zigbee-Frame" als
Signal lernen, obwohl es ein Aufnahmeartefakt ist.

Betroffen sind 0,00–7,51 s je Run, bei B-LONG 1,86 s von 86 400 s.

## K13 — Fensterbreite gegen den Rand prüfen

*Quelle: `analysis_pipeline/prepare/notes_run_index.md` (Stufe 2a (Gültigkeitsfenster)).*

Ein Merkmalsfenster reicht über den Ankerzeitpunkt hinaus (bisher bis +60 s
Post-Roll). Ein Anker kurz vor `valid_to_ns` liefert damit ein
unvollständiges Fenster. Beim Fensterbau ist zu prüfen, ob das **gesamte**
Fenster im Gültigkeitsbereich liegt, nicht nur der Anker; andernfalls wird
der Kandidat als nicht auswertbar markiert statt als Fehlklassifikation
gezählt.

Geprüft in Teil A2: der kleinste Abstand eines Ereignisses zum Fensterende
beträgt 160,8 s (siehe `notes_ground_truth.md`). Die Prüfung greift also
derzeit nicht, bleibt aber im Fensterbau.

## K14 — Relativen Verlust bei kurzen Runs im Blick behalten

*Quelle: `analysis_pipeline/prepare/notes_run_index.md` (Stufe 2a (Gültigkeitsfenster)).*

Bei den kurzen S-Runs (480–608 s) liegt der Verlust bei bis zu 1,33 %. Das
ist für die aktuellen Aufnahmen unkritisch, wäre aber bei noch kürzeren
Runs relevant. Für neue Aufnahmen gilt K5: den Zigbee-Sniffer vor dem
ETH0-Sniffer starten und nach ihm beenden, damit der Funkkanal den
Netzwerkkanal vollständig überdeckt.

## K15 — Ground Truth physisch getrennt halten

*Quelle: `analysis_pipeline/prepare/notes_ground_truth.md` (Stufe 3a (Handlungsreferenz)).*

`events.csv` und `run_gt.csv` werden nie an die Paket- oder Merkmalsdaten
angejoint, sondern ausschliesslich zur Bewertung herangezogen. Der Anker
für Fenster kommt aus dem Verkehr, nicht aus den Labels.

## K16 — Post-Roll-Prüfung bleibt, greift aber aktuell nicht

*Quelle: `analysis_pipeline/prepare/notes_ground_truth.md` (Stufe 3a (Handlungsreferenz)).*

Der kleinste Abstand eines Ereignisses zum Fensterende beträgt 160,8 s.
Ein Post-Roll von bis zu 160 s wäre für den vorhandenen Datensatz noch
unkritisch. Die Prüfung aus K13 bleibt trotzdem im Fensterbau, weil sie bei
kürzeren Runs oder längeren Fenstern greifen muss.

## K17 — Gruppierung braucht einen definierten Schlüssel

*Quelle: `analysis_pipeline/prepare/notes_ground_truth.md` (Stufe 3a (Handlungsreferenz)).*

Für Trainings- und Testtrennung (LORO, Trial-Gruppierung) wird `trial`
gebraucht. B-SESSION hat keine Angabe. Da es sich um Baselines ohne
Sensorereignis handelt, ist die saubere Lösung, die Trial-Gruppierung nur
auf die Event-Bedingungen anzuwenden und Baselines über `(condition, run)`
zu gruppieren — nicht, einen Ersatzwert zu erfinden.

## K18 — Auswertungen mit Long-Poll-Ground-Truth schliessen A und C aus

*Quelle: `analysis_pipeline/prepare/notes_ground_truth.md` (Stufe 3a (Handlungsreferenz)).*

Sechs Runs haben keine `longpoll_events*.jsonl`. Jede Auswertung, die den
Long-Poll als Referenz nutzt, darf diese Runs nicht einschliessen,
andernfalls entsteht ein scheinbarer Ausfall, der eine Eigenschaft der
Bedingung ist. Die Spalte `has_longpoll_gt` in `run_gt.csv` ist dafür der
Filter.

## K19 — Kontextmarker nie als Klasse behandeln

*Quelle: `analysis_pipeline/prepare/notes_ground_truth.md` (Stufe 3a (Handlungsreferenz)).*

`app_open` und `app_close` markieren einen Störfaktor, kein Ereignis. Jede
Klassenbildung filtert auf `kind == "sensor_event"`. Umgekehrt werden die
Marker gebraucht, wenn der App-Confound in B-SESSION ausgewertet wird —
weglassen wäre also ebenso falsch wie mitklassifizieren.

## K20 — Anker gegen die API-Ground-Truth bewerten, nicht gegen die Labels

*Quelle: `analysis_pipeline/prepare/notes_api_ground_truth.md` (Stufe 3b (Zustellreferenz)).*

Ein aus dem Verkehr abgeleiteter Anker entspricht einer **Meldung**, nicht
einer Handlung. Gegen `events.csv` gemessen entstünden bei Fensterereignissen
zwei- bis dreimal so viele scheinbare Fehlalarme wie tatsächlich vorhanden.
Referenz für die Ankerbewertung ist `api_events.csv`.

## K21 — Detektion zweistufig: erkennen, dann auf Sensorsignatur prüfen

*Quelle: `analysis_pipeline/prepare/notes_api_ground_truth.md` (Stufe 3b (Zustellreferenz)).*

Die Systemmeldungen erzeugen denselben Verkehr wie Sensormeldungen. Nach der
Detektion muss geprüft werden, ob die Signatur zu einem bekannten
Sensordienst gehört. Ohne diese zweite Stufe werden Firmware- und
Batteriemeldungen mitklassifiziert.

## K22 — Ankerbewertung in A- und C-Bedingungen nur eingeschränkt möglich

*Quelle: `analysis_pipeline/prepare/notes_api_ground_truth.md` (Stufe 3b (Zustellreferenz)).*

Sechs Runs haben keine API-Ground-Truth. Dort bleibt nur `events.csv` als
Referenz, mit der bekannten 1:n-Unschärfe. Das ist zu dokumentieren, statt
die Ergebnisse dieser Runs mit denen der B- und D-Bedingungen zu vermischen.

## K23 — Das Verhältnis Labels zu Meldungen ist ein QC-Signal

*Quelle: `analysis_pipeline/prepare/notes_api_ground_truth.md` (Stufe 3b (Zustellreferenz)).*

Die Verhältnisse sind je Ereignistyp stabil (1:1 bei Bewegung, 1:2 bei
Erschütterung, 1:2,2–2,6 bei Fenster). Weicht ein Run davon ab, ist entweder
eine Meldung verlorengegangen oder ein Sensor hat unerwartet reagiert. Der
Wert gehört in die QC je Run.

## K24 — Zeitabstände nur über lückenlose Frame-Counter messen

*Quelle: `analysis_pipeline/prepare/notes_api_ground_truth.md` (Stufe 3b (Zustellreferenz)).*

Jede Zeitdifferenz zwischen zwei Zigbee-Frames desselben Knotens wird nur
gebildet, wenn der NWK-Frame-Counter lückenlos ist. Ein verlorener Frame
sieht sonst wie eine echte, viel längere Verzögerung aus. Die Zahl der
verworfenen Paare gehört in die QC.

## K25 — Die Erschütterungskopplung ist ein Hinweis, keine Regel

*Quelle: `analysis_pipeline/prepare/notes_api_ground_truth.md` (Stufe 3b (Zustellreferenz)).*

68 % der Kontaktwechsel erzeugen eine Erschütterungsmeldung, 28 % sind vom
laufenden Timer maskiert, 4 % lösen nicht aus. Ein Merkmal „Erschütterung
folgt auf Kontaktwechsel" darf deshalb nicht als notwendige Bedingung
formuliert werden. Umgekehrt ist die Maskierung vorhersagbar: liegt die
letzte Erschütterung weniger als 30 s zurück, ist keine neue Meldung zu
erwarten.

## K26 — Die Bewertungsreferenz ist der Join beider Quellen, nicht eine von beiden

*Quelle: `analysis_pipeline/prepare/notes_ground_truth.md` (Stufe 3a (Handlungsreferenz)).*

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

## K27 — Auf dem Funkkanal ist Bewegung 1:2, nicht 1:1

*Quelle: `analysis_pipeline/prepare/notes_eval_reference.md` (Stufe 3c (Bewertungsreferenz)).*

Auf Labelebene entspricht einer Bewegung genau eine API-Meldung. Auf
Frameebene sind es **zwei** Frames im Abstand von rund 3,8 s. Ein Detektor,
der Anker im Zigbee-Kanal zählt, findet in jedem E-M-Run zehn statt fünf. Ohne
diese Kenntnis werden fünf davon als Fehlalarme gezählt.

Umsetzung: Frames desselben Knotens im Abstand unter 5 s zu einem Anker
zusammenfassen, bevor gegen die Referenz verglichen wird. Die Zahl der
zusammengefassten Paare gehört in die QC.

## K28 — Ereignisse ohne Funkbeleg abstinent behandeln

*Quelle: `analysis_pipeline/prepare/notes_eval_reference.md` (Stufe 3c (Bewertungsreferenz)).*

Die beiden Ereignisse in E-W-B/run04 und E-W-D/run01 werden bei jeder
Auswertung, die den Funkkanal nutzt, als nicht bewertbar markiert statt als
Fehltreffer gezählt. Auf eth0 bleiben sie auswertbar. Die Markierung kommt in
Schritt 3 als Spalte `zigbee_frame_missing` in `eval_events.csv`.

## K29 — Retransmissions vor jeder Zählung entfernen

*Quelle: `analysis_pipeline/prepare/notes_eval_reference.md` (Stufe 3c (Bewertungsreferenz)).*

Vier Runs enthalten Retransmissions (E-S-B/run01 zwei, E-W-B/run02,
E-W-D/run02 je eine). Sie tragen denselben NWK-Frame-Counter wie das Original.
Ohne Entfernung erscheinen sie als zusätzliche Ereignisse — bei E-S-B/run01
wären das 12 statt 10. Jede Zählung und jeder Zeitabstand arbeitet auf den
Erstsendungen.

## K30 — Frames ohne Meldung sind noch nicht erklärt

*Quelle: `analysis_pipeline/prepare/notes_eval_reference.md` (Stufe 3c (Bewertungsreferenz)).*

Die zwei Frames in E-M-B/run03 und run04 haben keine API-Entsprechung. Solange
die Ursache offen ist, dürfen sie bei einer Auswertung auf dem Funkkanal nicht
stillschweigend als Fehlalarm gezählt werden.

## K31 — Negativfenster nur aus freier Zeit ziehen

*Quelle: `analysis_pipeline/prepare/notes_busy_intervals.md` (Stufe 3d (Sperrintervalle)).*

Jede Ziehung eines Nullfensters prüft gegen `busy_intervals.csv`. Das Fenster
muss **vollständig** außerhalb aller Sperrintervalle des Runs liegen, nicht
nur sein Ankerzeitpunkt — dieselbe Regel wie K13 für das Gültigkeitsfenster.

## K32 — Die Nullverteilung ist stark von B-LONG geprägt

*Quelle: `analysis_pipeline/prepare/notes_busy_intervals.md` (Stufe 3d (Sperrintervalle)).*

24 der 27,7 freien Stunden stammen aus einem einzigen Run. Werden Nullfenster
gleichverteilt über die freie Zeit gezogen, kommen rund 87 % aus B-LONG und
damit aus einem einzigen Tag mit einem einzigen Verkehrsprofil. Für die
Bewertung ist die Zahl der Fenster je Run mit auszuweisen; eine nach Runs
geschichtete Ziehung ist die Alternative.

## K33 — Bei neuen Aufnahmen erneut prüfen

*Quelle: `analysis_pipeline/prepare/notes_busy_intervals.md` (Stufe 3d (Sperrintervalle)).*

Die Sperrung eines ganzen Runs greift automatisch, sobald ein Run gelabelte
Ereignisse ohne Long-Poll-Referenz hat. Für künftige Aufnahmen gilt deshalb:
den lokalen API-Client mitlaufen lassen, sonst ist der Run für die
Nullverteilung verloren.

## K34 — Ab hier liest alles aus `prepared/`, nicht mehr aus `extracted/`

*Quelle: `analysis_pipeline/prepare/notes_prepared_packets.md` (Stufe 2b (aufbereitete Pakete)).*

Die Stufe-1-CSVs bleiben als Zwischenstand erhalten, sind aber unsortiert und
nicht beschnitten. Jede Auswertung ab Stufe 3 liest ausschließlich
`pipeline_output/prepared/`. Wo in einer Analyse noch `extracted/` steht, ist
das ein Fehler.

## K35 — `is_retransmission` vor jeder Zählung anwenden

*Quelle: `analysis_pipeline/prepare/notes_prepared_packets.md` (Stufe 2b (aufbereitete Pakete)).*

Retransmissions stehen weiterhin in den Dateien. Jede Zählung von Ereignissen
oder Ankern filtert `is_retransmission != True`; jede Zeitdifferenz zwischen
zwei Frames desselben Knotens ebenfalls (vgl. K24, K29). Ohne diesen Filter
hätte E-S-B/run01 zwölf statt zehn Erschütterungsereignisse.

## K36 — `t_rel_s` als Zeitachse verwenden, nicht Epoch

*Quelle: `analysis_pipeline/prepare/notes_prepared_packets.md` (Stufe 2b (aufbereitete Pakete)).*

Für Fensterbau und Darstellung ist `t_rel_s` die praktischere Achse: sie
beginnt in jedem Run bei 0 und ist direkt mit dem Gültigkeitsfenster
verankert. Für exakte Differenzen bleibt `epoch_ns` maßgeblich, weil dort
keine Rundung stattfindet.

