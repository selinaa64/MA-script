# FF1 – Abschließende technische Prüfung und gezielte Zusatzanalysen (19.10.2026)

Bezug: Auftrag „FF1 – Abschließende technische Prüfung und gezielte Zusatzanalysen“ (P0 Zuordnungen validieren, P1 Schwellwertsensitivität und 5-s-Auffälligkeit). Grundlage sind ausschließlich eingefrorene Pipeline-Ausgaben, Referenzdateien und Rohframes des Entwicklungssatzes; `E-W-B-GEN` und `E-COMBI` werden in jeder Eingabe ausgeschlossen und geprüft. Keine Modelle, Regeln, Trainingsdaten oder eingefrorenen Ergebnisse verändert; keine Thesis-Datei verändert; kein Commit, kein Push. Alle neuen und geänderten Dateien liegen untracked im Repository.

Code: `02_BL_events/ff1_auswertung/` (geändert: `ff1_gemeinsam.py`, `ff1_zustand_haltezeit.py`, `test_ff1_auswertung.py`, `README.md`; neu: `ff1_sensitivitaet.py`, `ff1_haltezeit5.py`). Ausgaben: `02_BL_events/pipeline_output/evaluation/ff1/`.

## 1. Geprüfte Punkte und Ergebnisse

### P0-1 Initialzustand (`zustand_vor()`)

**Betroffen:** 69 der 197 ok-Zielereignisse hatten keine frühere VibrationSensor-Meldung im Run und bekamen bisher `inaktiv` zugewiesen: 49 motion, 10 shock (jeweils die erste Erschütterung eines E-S-Runs), 9 window_open (jeweils das erste Öffnen eines E-W-Runs), 1 window_close (`E-W-A_run02_k00002`, dessen Öffnen keine Erschütterung auslöste).

**Unabhängig nachweisbar?** Ja für Öffnen und Schließen, nein für die 10 Erschütterungen am Run-Anfang, nicht anwendbar für motion:

- Jeder Statusreport des Fenstersensors in `zigbee_events.csv` trägt den vollen IAS-`zone_status`: Bit 0 Kontakt offen, Bit 1 Erschütterung. Das Bit 1 des Reports, der das Öffnen oder Schließen selbst meldet, ist der Zustand vor dem Ereignis, weil die vom Öffnen/Schließen ausgelöste Erschütterung frühestens 1,4 s später als eigener Report folgt. Gegenprobe: Bei allen 89 ok-Öffnungen/-Schließungen mit früherem Report stimmt das Ankerbit mit der Meldungsfolge überein (89 von 89). Für die 9 ersten Öffnungen und die eine Schließung ergibt das Ankerbit `inaktiv`; das bisherige Ergebnis bleibt, ist jetzt aber belegt.
- Für die 10 ersten Erschütterungen gibt es keinen früheren Report. Der Anker ist selbst der Wechsel des Erschütterungsbits; die Protokollsemantik (Zone Status Change Notification nur bei Wechsel, alle 430 Reports sind Change Notifications) spricht für `inaktiv`, das zählt aber nicht als unabhängiger Beleg. Gemäß Auftrag jetzt `unbekannt` (Beleg `keiner`). Der Pipeline-Schritt `prepare/build_zigbee_ground_truth.py` markiert dieselben Fälle als `startannahme`.
- Die 49 motion-Ereignisse stammen vom Bewegungsmelder, einem anderen Gerät; in E-M-Runs gibt es keinen Fenstersensor-Report. Jetzt `nicht_zutreffend` statt `inaktiv`.

**Neu berechnete Aggregate** (`ff1_zustand_haltezeit.csv`): Stratum `shock | inaktiv` 50 → 40 Ziele (LR 37 richtig, RF 28, D7 40), neues Stratum `shock | unbekannt` 10 (LR 9, RF 9, D7 10). Alle Kennzahlen zu window_close (27 aktiv / 22 inaktiv; LR 9 von 27 / 21 von 22) und window_open (49 inaktiv) unverändert. Einziger Widerspruch zwischen Ankerbit und Meldungsfolge: `E-W-B_run04_k00004`, ein Anker mit unsicherer Zeit, der in keinem Aggregat steht; der Widerspruch passt zum Status `zeit_unsicher`.

### P0-2 Haltezeitzuordnung (`haltezeit_fuer()`)

Für alle 50 Schließungen (49 ok, 1 unsicher) liegt genau ein `window_close`-Label in 15 s (Abstand Anker–Label 0,01 bis 0,62 s). Die Zuordnung ist eindeutig. Zusätzlich jetzt der ID-Weg: `gt_primaer_id` → `eval_events.csv` (`label_trial`) → open- und close-Label desselben Trials in `events.csv`. Beide Wege liefern für alle 50 identische Werte (größte Abweichung 0,000 s nach Rundung, 0,005 s roh). Keine Fehlzuordnung. Der ID-Weg ist jetzt die Hauptdefinition, der Label-Weg bleibt als Gegenprobe in der Tabelle (`haltezeit_label_s`, `n_close_labels_15s`). Hinweis: die Nennstufe ~5 s ist real 6,2 bis 7,1 s.

### P1-3 Schwellwertsensitivität (`ff1_sensitivitaet.py`)

Keine Optimierung: Raster vorab festgelegt, alle Varianten berichtet, keine ausgewählt. Die eingefrorene Variante reproduziert `dedup/klassen.csv`, `dedup/fehlalarme.csv` und die `unterdrueckt`-Spalte von `dedup/meldungen.csv` exakt (3 Modelle, 1 017 Roots); die Toleranz 0,5 s reproduziert `fusion_a1a3/zusammenfassung.csv` exakt (3 Auswertungen × 4 Ausgänge).

**B1 (29,9–33,6 s), LR pooled, Auswahl aus 41 Varianten:**

| Variante | Fenster (s) | Macro-F1 | Ziele richtig gemeldet | Ziele unterdrückt | Rückstellungen gemeldet | Fehlalarme (eng) |
|---|---|---|---|---|---|---|
| eingefroren | 29,9–33,6 | 0,8071 | 168 | 2 | 17 | 37 |
| beide ±0,05 | 29,85–33,55 / 29,95–33,65 | 0,8071 | 168 | 2 | 17 | 37 |
| untere +0,1 | 30,0–33,6 | 0,8014 | 167 | 2 | 18 | 38 |
| untere +0,2 | 30,1–33,6 | 0,7522 | 161 | 8 | 58 | 78 |
| untere −0,5 | 29,4–33,6 | 0,8071 | 168 | 3 | 17 | 38 |
| untere −1,0 | 28,9–33,6 | 0,8012 | 167 | 7 | 21 | 42 |
| obere −0,1 | 29,9–33,5 | 0,8028 | 167 | 3 | 19 | 39 |
| obere +0,1 bis +1,0 | 29,9–33,7 … 34,6 | 0,8071 | 168 | 2 | 17 | 37 |
| geweitet 1,0 | 28,9–34,6 | 0,8012 | 167 | 7 | 21 | 42 |

Ränder (`ff1_sensitivitaet_raender.csv`): die 118 Rückstellungen liegen 29,9999 bis 33,52 s nach dem vorigen Root, 45 davon unter 30,1 s; die untere Grenze liegt also 0,1 s unter einem dichten Cluster. Die ~28-s-Schließungen liegen 28,63 bis 29,97 s nach dem Öffnen; eine (29,969 s) liegt im Fenster und wird bei allen Modellen fälschlich unterdrückt (bekannt aus `b1_fehlerfaelle.csv`). Baseline-Fehlalarme (18) hängen in keiner Variante vom Fenster ab. RF und D7 verhalten sich gleich: untere Grenze +0,2 s kostet RF 0,044 und D7 0,060 Macro-F1.

**Befund:** Das Fenster ist gegen Verschiebungen bis ±0,05 s unempfindlich, gegen Vergrößerungen der oberen Grenze bis +1,0 s unempfindlich, aber die untere Grenze ist kritisch: +0,2 s halbiert die unterdrückten Rückstellungen (101 → 60) und senkt Macro-F1 auf 0,752; −1,0 s unterdrückt 7 statt 2 Ziele (die ~28-s-Stufe rückt ins Fenster). Die Rückstellzeit des Sensors (≈ 30,0 s) und die 28-s-Stufe des Versuchsplans liegen weniger als 0,4 s auseinander; der Regelrand ist durch den Versuchsplan bestimmt.

**D6 (±0,5 s) in der Fusion A1+A3, B+D combined:**

| Toleranz (s) | strict Macro-F1 | strict Ziele ohne Alert | fallback Macro-F1 | fallback Fehlalarme | zugeordnete Paare |
|---|---|---|---|---|---|
| 0,1 | 0,8927 | 22 | 0,9334 | 18 | 153 |
| 0,2–0,3 | 0,9826 | 4 | 0,9500 | 15 | 181–185 |
| 0,4 | 0,9826 | 4 | 0,9527 | 14 | 187 |
| 0,45–0,75 | 0,9870 | 3 | 0,9527 | 14 | 189 |
| 1,0–2,0 | 0,9912 | 2 | 0,9527 | 14 | 190–191 |

Ränder: der A3-Versatz der 378 zugeordneten Paare liegt bei maximal 0,443 s (4 Paare über 0,4 s, 8 über 0,3 s); nicht zugeordnete A3-Kandidaten in Ereignisruns liegen mindestens 0,752 s vom nächsten Anker. In keiner Variante tritt Wettbewerb um einen Kandidaten oder eine Abweichung der kausalen Zuordnung auf. **Befund:** Die Fusion ist im Bereich 0,45 bis 0,75 s invariant; unter 0,45 s verliert strict Paare mit großem Versatz (Clock-Drift-Mischung zweier Uhren), ab 1,0 s gewinnt strict ein weiteres Ziel. Fallback ist ab 0,4 s invariant. Die Referenzzuordnung von A3 (`eval_a3.py`) hat dieselben Ränder (max. 0,443 s, nächster nicht zugeordneter Anker 0,752 s) und wurde nicht neu gerechnet.

### P1-4 Auffälligkeit der 5-s-Stufe (`ff1_haltezeit5.py`)

**Belegt (Rohframes, OOF-Vorhersagen, Merkmale):**

- Folgeframe scheidet aus: 0 von 10 (5 s) und 0 von 10 (15 s) mit zweitem 52-B-Frame.
- Poll-Timing erklärt die Merkmalsunterschiede vollständig: Die 10 Schließungen der 5-s-Stufe liegen 6,17 bis 6,73 s nach dem Öffnen. Die Poll-Kette des Öffnens (Report + Erschütterungsreport) dauert 7,0 bis 7,5 s und läuft durch das Schließen hindurch (gemessene Kette ab Öffnen 11,5 bis 12,0 s, 23 bis 24 Polls). Im Merkmalsfenster des Schließens liegt deshalb bei allen 10 ein Poll vor dem Anker und der erste Poll danach kommt früher: `n_polls` 10 statt 8, `erster_poll_s` 0,14 bis 0,49 statt 0,50. Bei 15 s ist die Kette des Öffnens 8 bis 12 s vorbei (0 von 10 mit Poll vor dem Anker). Das Merkmal `n_polls` stimmt in 148 von 148 Fällen mit den im Kontext gezählten Polls der Rohframes überein.
- Im finalen LR-Modell (Stellvertreter der OOF-Modelle; Vorhersage bei 47 von 49 Schließungen gleich der OOF-Vorhersage) tragen genau diese beiden Merkmale den Unterschied der Logit-Differenz close − shock: Mittel 2,04 (5 s) gegen −1,05 (15 s); Beitrag `n_polls` 6,27 gegen 4,87, `erster_poll_s` 1,56 gegen 0,01, alle übrigen Merkmale gleich.
- A2-/A3-Sicht unterscheidet sich zwischen den Stufen nicht (A3-Sicht 6 von 10 in beiden, konfigurationsbedingt).
- Gegenprobe an Nicht-Schließungen: Unter allen Kandidaten des Fenstersensors (open, close, shock, Rückstellungen, 2-h-Berichte, 254 Roots) tragen außer den 10 Schließungen der 5-s-Stufe genau zwei Erschütterungen das Überlappungsmuster (`n_polls ≥ 10` oder `erster_poll_s < 0,45`): `E-S-A_run01_k00009` (46-B-Datenframe des Knotens 0,6 s davor) und `E-S-D_run02_k00001` (46-/43-B-Austausch 5,7 bzw. 4,7 s davor, Poll-Kette läuft). Beide werden von LR und RF als window_close vorhergesagt (p_close 0,56 und 0,999). Keine andere Erschütterung, Rückstellung oder Öffnung zeigt das Muster.

**Hypothese (mit n = 2 gestützt, nicht belegt):** Das Modell erkennt die 5-s-Schließungen nicht an einer eigenen Signatur, sondern an der Überlappung des Merkmalsfensters mit dem auslaufenden Verkehr des Knotens. Im Versuchsplan legt nur die 5-s-Stufe ein Ereignis in die Poll-Kette des vorigen; deshalb ist das Muster im Entwicklungssatz fast ausschließlich mit window_close verknüpft, und das Modell lernt es (in jeder Falte aus den 5-s-Schließungen der anderen Falte). Eine Kausalaussage ist mit diesem Versuchsplan nicht möglich; die beiden Erschütterungen mit Muster stützen die Hypothese, reichen aber nicht als Nachweis.

## 2. Gefundene Fehler und vorgenommene Korrekturen

| Nr. | Fund | Bewertung | Korrektur |
|---|---|---|---|
| 1 | `zustand_vor()` setzte ohne früheren Report `inaktiv` (69 Ziele). | Für 59 Ziele (open/close/motion) im Ergebnis richtig, aber unbelegt bzw. nicht anwendbar; für 10 shock nicht unabhängig belegbar. | Dreiwertiger Zustand mit Belegspalte; Ankerbit für open/close; `unbekannt` für 10 shock; `nicht_zutreffend` für motion. Aggregate neu berechnet, Stratum `unbekannt` ergänzt. |
| 2 | `haltezeit_fuer()` nahm das nächste close-Label (≤ 15 s). | Eindeutig und korrekt für alle 50; kein Fehler. | ID-Weg (Trial) als Hauptdefinition, Label-Weg als Gegenprobe mit Test. |
| 3 | Gegenprobe deckte einen Widerspruch Ankerbit/Meldungsfolge bei `E-W-B_run04_k00004` auf. | Anker bereits als `zeit_unsicher` geführt, in keinem Aggregat. | Keine; im Test festgehalten. |

Keine Änderung an Pipeline, Modellen, Regeln oder eingefrorenen Ausgaben. Die beiden Regelmodule `regeln.py` und `regeln_fusion.py` sowie die Rohframes sind im Reproduzierbarkeitstest per SHA-256 als unverändert geprüft.

## 3. Neue Skripte, CSVs und Testergebnisse

Skripte (alle ausgeführt, Exit 0, aus `02_BL_events/`):

```bash
python ff1_auswertung/ff1_zustand_haltezeit.py
python ff1_auswertung/ff1_sensitivitaet.py
python ff1_auswertung/ff1_haltezeit5.py
python ff1_auswertung/test_ff1_auswertung.py
```

Neue CSV-Dateien in `pipeline_output/evaluation/ff1/`: `ff1_sensitivitaet_b1.csv` (123 Zeilen), `ff1_sensitivitaet_d6.csv` (99), `ff1_sensitivitaet_raender.csv` (6), `ff1_haltezeit5_roots.csv` (148), `ff1_haltezeit5.csv` (7), `ff1_haltezeit5_spezifitaet.csv` (12). Geändert: `ff1_zustand_haltezeit_roots.csv` (neue Spalten `gt_primaer_id`, `zustand_beleg`, `zustand_vorheriger_report`, `haltezeit_label_s`, `n_close_labels_15s`), `ff1_zustand_haltezeit.csv` (198 statt 180 Zeilen durch das Stratum `unbekannt`).

Tests: 14 von 14 bestanden (vorher 9). Neu: `test_zustand_beleg`, `test_haltezeit_zuordnung`, `test_sensitivitaet_b1`, `test_sensitivitaet_d6`, `test_sensitivitaet_raender`, `test_haltezeit5`; der Reproduzierbarkeitstest führt jetzt alle fünf Skripte aus, hasht 23 Eingabedateien plus die Rohframes der 20 E-W-/E-S-Runs und verlangt byteidentische Ausgaben.

## 4. Neue wissenschaftlich relevante Erkenntnisse

**FF1.1 (A1-Rekonstruktion, Mehrdeutigkeit):**

- Die Trennung von Schließen und Erschütterung bei aktivem Zustand beruht, wo sie gelingt (5-s-Stufe), auf dem Verkehr des vorangehenden Ereignisses, nicht auf dem Ereignis selbst. Damit sind von den 30 richtig klassifizierten Schließungen (LR) 9 auf Überlappung zurückzuführen; ohne das Vorereignis bleiben bei aktivem Zustand 0 von 17 richtig (15-s- und 28-s-Stufe). Die Mehrdeutigkeit der A1-Signatur ist also größer als die Rohquote 30 von 49 anzeigt.
- Das Überlappungsmuster ist ein Artefakt des Versuchsrasters: Es tritt beim Fenstersensor fast nur in der 5-s-Stufe auf und wird vom Modell mit window_close verknüpft. Zwei Erschütterungen mit demselben Muster werden als window_close fehlklassifiziert. Für die Thesis heißt das: Haltezeiten unter der Poll-Kettenlänge (≈ 7,5 s) sind im Entwicklungssatz nicht unabhängig von der Klasse.
- Der Zustand vor dem Ereignis ist für Öffnen/Schließen aus dem Ankerframe selbst ablesbar (für den Referenzbeobachter mit Schlüssel). Für den schlüssellosen Beobachter A1 bleibt er unsichtbar; das stützt die Formulierung, dass der zweite 52-B-Frame beobachtbar, der Zustand aber nicht ist.
- Das B1-Fenster ist an der unteren Grenze durch den Versuchsplan bestimmt: Rückstellzeit (≥ 29,9999 s) und 28-s-Stufe (≤ 29,97 s) liegen 0,03 s auseinander. Die berichtete Robustheit gilt für ±0,05 s; bei anderen Haltezeitrastern oder anderer Sensorfirmware wäre das Fenster neu zu bestimmen.

**FF1.2 (Beobachtungspositionen):**

- Die A1+A3-Fusion ist gegen die Kopplungstoleranz im Bereich 0,45 bis 0,75 s invariant; der maximale A3-Versatz von 0,443 s liegt nahe an der eingefrorenen Toleranz, was die Clock-Drift-Diskussion (zwei unkorrigierte Uhren) für D6 konkretisiert: unter 0,45 s gingen Paare verloren.
- Fallback-Fehlalarme (14) und A1-Kennzahlen hängen nicht von D6 ab; strict-Verluste unter 0,45 s sind reine Zuordnungsverluste.

## 5. Verbleibende Einschränkungen

- Die Zustandsangabe `unbekannt` für 10 Erschütterungen ist konservativ; die Protokollsemantik spricht für `inaktiv`, wurde aber nicht als Beleg gewertet.
- Die Logit-Zerlegung nutzt das finale Modell, nicht die OOF-Modelle der Falten (47 von 49 gleiche Vorhersagen); die Beiträge sind daher Näherung.
- Die Überlappungshypothese ist mit n = 2 Gegenfällen gestützt, nicht belegt; ein Versuchsplan mit Erschütterungen und Öffnungen kurz nach anderen Ereignissen fehlt.
- Sensitivitätsraster sind endlich; zwischen den Stützstellen wurde nicht interpoliert. Die B1-Analyse variiert nur B1_trigger, nicht R1 (4,5 s) und nicht B1_previous_root.
- D6 wurde nur in der Fusion variiert; die A3-Referenzzuordnung (`eval_a3.py`) und das A2-Merkmal wurden nicht neu gerechnet, sondern über die Abstandsverteilungen beurteilt.
- Wilson-Intervalle bleiben deskriptiv (abhängige Ereignisse je Run); Design-Leakage der eingefrorenen Pipeline (Kommentarblock 18.10.) bleibt bestehen.
- GEN und COMBI wurden nicht verwendet; alle Aussagen gelten für den Entwicklungssatz.
