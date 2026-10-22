# FF1 – Umsetzung der P0-Auswertungen (Abschlussbericht, 19.10.2026)

Grundlage: `berichte/FF1_AUDIT_2026-10-19.md`, Abschnitt C (P0-1 bis P0-3). Alle Auswertungen laufen auf eingefrorenen Pipeline-Ausgaben und Referenzdateien. Keine Modell-, Regel- oder Schwellenänderung, kein Training, kein GEN/COMBI, keine Thesis-Änderung, kein Commit.

## 1. Neue Skripte und Ausgabedateien

Code: `02_BL_events/ff1_auswertung/` (neu, untracked)

| Datei | Zweck |
|---|---|
| `ff1_gemeinsam.py` | Pfade der eingefrorenen Eingaben, Entwicklungssatz-Filter mit Prüfung, Wilson (deskriptiv), Run-Streuung, Schreiben |
| `ff1_zustand_haltezeit.py` | P0-2: Zustand, Haltezeit, zweiter Frame, Vorhersage/Meldung je Ziel-Root; Aggregate; Primärsignatur |
| `ff1_stufen.py` | P0-1: Fehlerzerlegung Kandidat / Klassifikation / Nachverarbeitung für d7, lr, rf (B0, B1_trigger) mit Gegenproben |
| `ff1_positionen.py` | P0-3: A1/A2/A3 und Fusionen je Ereignismenge (D, B+D, C+D, pooled), Ebenen Beobachtung und Erkennung |
| `test_ff1_auswertung.py` | 9 Tests (Kernzahlen, Nenner, GEN/COMBI-Ausschluss, Reproduzierbarkeit, Nur-Lesen) |
| `README.md` | Aufruf, Definitionen, Nenner |

Ausgaben: `02_BL_events/pipeline_output/evaluation/ff1/` (neu)

| Datei | Zeilen | Inhalt |
|---|---|---|
| `ff1_zustand_haltezeit_roots.csv` | 200 | je Ziel-Root: Zustand (Referenz), s seit VIBRATION_DETECTED / NO_VIBRATION, Haltezeit, Haltezeitklasse, zweiter 52-B-Frame und Abstand, Vorhersage d7/lr/rf, gemeldet B0/B1_trigger, richtig |
| `ff1_zustand_haltezeit.csv` | 180 | Aggregate je Modell × Klasse × Stratum × Kennzahl mit n, Treffer, Anteil, Wilson, Runs, Run-Min/Max, Definition, Quelle |
| `ff1_primaersignatur.csv` | 16 | Primärsignatur × Klasse, ohne und mit Wiederholungen |
| `ff1_stufen.csv` | 132 | Langformat mit Zähler, Nenner, Definition, Quelle |
| `ff1_stufen_uebersicht.csv` | 6 | eine Zeile je Modell × Variante |
| `ff1_positionen.csv` | 30 | Ereignismenge, Ebene, Pfad, Variante, Voraussetzung, Sicht, Kennzahlen, Latenz mit Definition, Quelle |

## 2. Ausgeführte Befehle und Testergebnisse

Aus `02_BL_events/`:

```bash
python ff1_auswertung/ff1_zustand_haltezeit.py
python ff1_auswertung/ff1_stufen.py
python ff1_auswertung/ff1_positionen.py
python ff1_auswertung/test_ff1_auswertung.py
```

Ergebnis: alle drei Skripte Exit 0; `9 von 9 Tests bestanden`. Die Tests prüfen unter anderem: 197 ok-Ziele = richtig gemeldet + falsche Klasse + unterdrückt für jedes Modell und jede Variante; Meldungen = richtig am Ziel + fehlalarme_weit; `fehlalarme_eng` und Baseline-Fehlalarme identisch mit `dedup/fehlalarme.csv`; `fehlalarme_weit` identisch mit `fusion_a1a2/zusammenfassung.csv`; Vorhersagen in der Detailtabelle identisch mit `klassifikation/vorhersagen.csv`; A1-Zeile für D aus zwei Quellen identisch; GEN/COMBI in keiner Ausgabe; erneuter Lauf aller Skripte lässt die 15 Eingabedateien unverändert (SHA-256) und erzeugt byteidentische Ausgaben.

Das Stufenskript bricht zusätzlich selbst ab, wenn seine Macro-F1- oder Fehlalarmzahlen von den eingefrorenen Dateien abweichen (Gegenprobe im Code).

## 3. Nachgerechnete Kernzahlen und Abweichungen zum Audit

**P0-2 (Zustand, Haltezeit, zweiter Frame), Schema pooled, 197 ok-Ziele:**

| Zielklasse | Zustand aktiv | kein zweiter Frame / zweiter Frame | LR richtig (Klassifikation) | Wilson | Run-Streuung |
|---|---|---|---|---|---|
| close | ja, 27 | 26 / 1 | 9 (0,33) | 0,19–0,52 | 0,00–0,50 über 10 Runs |
| close | nein, 22 | 1 / 21 | 21 (0,95) | 0,78–0,99 | 0,67–1,00 |
| open | nein, 49 | 4 / 45 | 44 (0,90) | | |
| shock | nein, 50 | 50 / 0 | 46 (0,92) | | |

LR richtig nach zweitem Frame: close ohne 9/27, mit 21/22; open ohne 0/4, mit 44/45. RF im aktiven Zustand ebenfalls 9/27, im inaktiven 22/22; D7 0/49 (nie `close`). Nach B1_trigger gemeldet und richtig: LR 9/27 bzw. 21/22 (B1 ändert an close nichts).

Haltezeit (Label close − Label open) × Zustand, close: ~5 s 10 aktiv / 0 inaktiv; ~15 s 10/0; ~28 s 7/3; ~40 s 0/9; ~120 s 0/10. LR richtig: ~5 s 9/10, ~15 s 0/10, ~28 s 2/10 (aktiv 0/7, inaktiv 2/3), ~40 s 9/9, ~120 s 10/10.

**P0-2 (Primärsignatur):** Signatur ohne Wiederholungen `K>C:52 C>K:43` bei 49/49 close, 49/49 open, 49/50 shock; motion drei eigene Signaturen (47/1/1); eine shock-Signatur abweichend. Fünf verschiedene Signaturen, genau eine kommt in mehr als einer Klasse vor.

**P0-1 (Stufen), pooled:**

| Modell / Variante | Stufe 2 richtig (197) | Stufe 3 richtig gemeldet | falsche Klasse | unterdrückt | Rückstell-Meldungen (118) | 2-h (18) | fehlalarme_eng | fehlalarme_weit | FP/h Baseline | Macro-F1 |
|---|---|---|---|---|---|---|---|---|---|---|
| d7 B0 | 144 | 144 | 53 | 0 | 118 | 18 | 139 | 192 | 0,465 | 0,537 |
| d7 B1 | 144 | 144 | 52 | 1 | 1 | 18 | 21 | 73 | 0,465 | 0,610 |
| lr B0 | 169 | 169 | 28 | 0 | 118 | 18 | 139 | 167 | 0,465 | 0,735 |
| lr B1 | 169 | 168 | 27 | 2 | 17 | 18 | 37 | 64 | 0,465 | 0,807 |
| rf B0 | 161 | 161 | 36 | 0 | 117 | 18 | 138 | 174 | 0,465 | 0,694 |
| rf B1 | 161 | 159 | 35 | 3 | 25 | 18 | 46 | 81 | 0,465 | 0,760 |

Stufe 1: 200/200 Ziele mit Kandidat (definitorisch), 457 Kandidaten, 339 Roots (197 ziel, 118 Rückstellung, 18 Bericht, 3 ohne Referenz, 3 unsicher), 118 Follow-ups (68 induzierte Erschütterungen, 49 zweite Bewegungsframes, 1 Rückstellung, kein Ziel). Problem A zum Vergleich (Oracle-Fenster, LR): 0,866 über fünf Klassen, **0,833 über vier Ereignisklassen** (jetzt als Ausgabe vorhanden), 167/194 Ereignisfenster richtig.

**P0-3 (Positionen):**

| Menge (Ziele) | Pfad / Variante | Sicht am Anker | Macro-F1 | richtig | Fehlalarme (weit) | Baseline-Alerts/h | Latenz Median |
|---|---|---|---|---|---|---|---|
| D (39) | A1 LR B1 | 39/39 | 0,815 | 32 | 10 | 0 (0,5 h) | 4,6 s (Konstruktion) |
| D (39) | A3 | 39/39 | 0,987 | 38 | 0 | 0 | 0,25 s |
| D (39) | A1+A3 strict / fallback | | 0,987 / 1,000 | 38 / 39 | 0 / 0 | 0 | 0,25 s |
| D (39) | A2 G1 / G2 / G3 | 39/39 | 0,372 / 0,469 / 0,483 | 29 / 20 / 22 | 176 / 34 / 40 | 38,3 / 0 / 8,1 | 2,0 s |
| D (39) | A1+A2 | | 0,815 | 32 | 10 | 0 | 4,6 s |
| B+D (117) | A1 LR B1 | 117/117 | 0,801 | 99 | 41 | 0,462 (26,0 h) | 4,6 s |
| B+D (117) | A3 | 116/117 | 0,975 | 114 | 3 | 0 | 0,25 s |
| B+D (117) | A1+A3 strict / fallback | | 0,987 / 0,953 | 114 / 117 | 0 / 14 | 0 / 0,462 | 0,25 s |
| C+D (79) | A1 LR B1 | 79/79 | 0,818 | 66 | 19 | 0 (0,74 h) | 4,6 s |
| C+D (79) | A2 G1 / G2 / G3 | 79/79 | 0,329 / 0,449 / 0,410 | 52 / 40 / 39 | 289 / 73 / 86 | 52,4 / 0 / 1,3 | 1,95 s |
| C+D (79) | A1+A2 | | 0,818 | 66 | 19 | 0 | 4,6 s |

Beobachtungsebene (Kernanalyse, D6 ±0,5 s): eigener A3-Block an 116 von 117 Zielen in B/D; eigener A2-Block an 79 von 79 Zielen in C/D und an 0 von 118 in A/B.

**Abweichungen zum Audit:** keine inhaltlichen. Zwei Präzisierungen: (1) Die eingefrorenen Ausgaben verwenden **zwei Fehlalarmdefinitionen**: `dedup/fehlalarme.csv` zählt nur Nicht-Ziel-Meldungen (37 für LR B1), die Fusions-Zusammenfassungen zählen zusätzlich falsche Klassen am Ziel (64). Das Audit nannte 37 „Fehlalarme“ und 64 in der Freeze-Übersicht ohne den Unterschied zu benennen; beide stehen jetzt getrennt. (2) Im aktiven Zustand ist ein close-Ereignis (1/27) **mit** zweitem Frame (nicht null), im inaktiven eines (1/22) ohne; das Audit hatte 26/27 und 21/22 richtig, die Formulierung „praktisch deterministisch“ bleibt.

## 4. Wissenschaftliche Aussagen, die diese Auswertungen ermöglichen

- **Mehrdeutigkeit im Merkmalsraum (FF1.1):** Der Primäraustausch (52 B zum Koordinator, 43 B zurück) ist für Öffnen, Schließen und eigenständige Erschütterung identisch (49/49/49). Die Trennung von open/close gegen shock entsteht ausschließlich aus Folgeframes und Poll-Timing. Das ist eine Aussage über die untersuchte Signaturdefinition und die 13 Merkmale, keine grundsätzliche Informationsgrenze.
- **Ausbleibende Meldung ↔ Zustand (FF1.1):** Bei aktivem Erschütterungszustand fehlt der zweite 52-B-Frame beim Schließen in 26 von 27 Fällen, bei inaktivem in 1 von 22. Der Klassifikationsfehler der LR für close konzentriert sich im aktiven Zustand (18 von 19 Fehlern). Der Zustand ist Referenzgröße, nicht Merkmal; die Aussage ist korrelativ.
- **Konfundierung (Grenze):** Zustand und Haltezeit sind im Versuchsplan bis auf die 28-s-Stufe (7 aktiv, 3 inaktiv) vollständig gekoppelt. Ob der Zustand oder der zeitliche Abstand den Fehler erklärt, ist mit diesen Daten nicht entscheidbar. Zusätzlich: bei ~5 s Haltezeit sind 9 von 10 Schließen trotz aktivem Zustand richtig, bei ~15 s 0 von 10. Der Fehler hängt also nicht allein am fehlenden zweiten Frame; naheliegend ist der noch laufende Poll-Nachlauf des Öffnens im 4,5-s-Fenster (Hypothese, nicht geprüft).
- **Fehlerverteilung je Stufe (FF1.1):** Die Kandidatenstufe verliert kein Ziel (definitorisch) und schleust 139 Nicht-Ziel-Roots ein; die Klassifikationsstufe verliert 28 von 197 Zielen (LR), fast alle close→shock; die Nachverarbeitung B1 entfernt 101 der 118 Rückstellungsmeldungen, kostet 2 Ziele und ändert die 18 2-h-Berichte nicht. Die Fehlalarmrate im Leerlauf (0,465/h) ist in jeder Variante gleich und besteht ausschließlich aus 2-h-Berichten.
- **Beobachtungspositionen (FF1.2):** Auf denselben 39 Ereignissen in D sieht A1 alle, A3 fast alle (38) mit 0 Fehlalarmen und 0,25 s Latenz, A2 findet die Blöcke (39/39) aber trennt die Klassen schlecht (Macro-F1 ≤ 0,48) und erzeugt mit G1 38 Alerts je Stunde im Leerlauf. Auf 117 Ereignissen in B/D hebt die Fusion A1+A3 die A1-Leistung von 0,801 auf 0,987 (strict) bzw. 0,953 (fallback). A2 ist in A/B an keinem der 118 Ziele ereignisgekoppelt (keine App), in C/D an allen 79 (App verbunden): die Beobachtbarkeit des Cloud-Pfads hängt an der App, die des lokalen Pfads am Client.

## 5. Verbleibende methodische Einschränkungen

- Entwicklungsdaten mit Design-Leakage (Merkmale, Konstanten 52 B / 4,5 s / 29,9–33,6 s / ±0,5 s und D7-Blätter am ganzen Satz; Variante und Modell nach OOF-Sicht gewählt). Die Tabellen berichten das eingefrorene Verfahren, sie korrigieren das nicht.
- Ereignisse eines Runs sind nicht unabhängig (fünf Ereignisse im festen Raster, ein Bediener, eine Montage). Wilson-Intervalle sind deskriptiv; die Run-Streuung steht daneben (close aktiv: 0,00–0,50 über 10 Runs).
- Zustand ↔ Haltezeit konfundiert; Konfiguration ↔ Monat ↔ Firmware konfundiert; Kausalaussagen sind ausgeschlossen.
- Kleine Zellen: Zustand × Haltezeit hat 3 bis 10 Ereignisse je Zelle; D hat 39 Ziele und 0,5 h Baseline; Baselines mit App 0,74 h ohne 2-h-Bericht, daher FP/h für A2 mit App nicht belastbar.
- Zustandsreferenz ist die entschlüsselte VibrationSensor-Meldung; Fälle zwischen Meldung und tatsächlichem Sensorzustand (Verzögerung ~2–3 s) sind nicht aufgelöst.
- Ereignismengen D, B+D, C+D, pooled sind nur innerhalb einer Menge vergleichbar; die Tabelle trennt sie, ein Gesamtranking der Pfade ist nicht zulässig.
- A1-Latenz ist eine Konstruktionsgröße (4,6 s), keine Messung; A2-/A3-Latenzen beziehen Pi- und Sniffer-Uhr mit −165 ppm Drift aufeinander (unkorrigiert, bei 15-min-Runs ≤ 0,15 s).
- Candidate Recall ist definitorisch; die Tabellen weisen das aus, eine Aussage über Ereignisse ohne 52-B-Frame ist nicht möglich.
