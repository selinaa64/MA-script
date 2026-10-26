# FF1-Nachauswertungen (P0-1 bis P0-3 vom 19.10.2026, Prüfung und Zusatzanalysen vom 19.10.2026)

Reproduzierbare Auswertungen auf **eingefrorenen** Pipeline-Ausgaben. Kein Training, keine Regel- oder Schwellenänderung, keine Nutzung von `E-W-B-GEN` oder `E-COMBI` (wird in jeder Eingabe ausgeschlossen und geprüft). Grundlage: `MA-script/FF1_AUDIT_2026-10-19.md` (Abschnitt C), `MA-script/FF1_P0_UMSETZUNG_2026-10-19.md`, `MA-script/FF1_PRUEFUNG_ZUSATZ_2026-10-19.md`.

Aufruf aus `02_BL_events/` (Reihenfolge wichtig, die späteren Skripte lesen `ff1_zustand_haltezeit_roots.csv`):

```bash
python ff1_auswertung/ff1_zustand_haltezeit.py
python ff1_auswertung/ff1_stufen.py
python ff1_auswertung/ff1_positionen.py
python ff1_auswertung/ff1_sensitivitaet.py
python ff1_auswertung/ff1_haltezeit5.py
python ff1_auswertung/test_ff1_auswertung.py
python ff1_auswertung/ff1_framedrop.py          # unabhängig von den anderen, LR/RF/D7, ca. 20–30 min
python ff1_auswertung/test_ff1_framedrop.py     # --schnell ohne Wiederholungslauf
python ff1_auswertung/ff1_faltenstabilitaet.py   # Regeln statt Zahlen, einige Minuten
python ff1_auswertung/test_ff1_faltenstabilitaet.py   # --schnell ohne Wiederholungslauf
```

Ausgaben unter `pipeline_output/evaluation/ff1/`:

| Datei | Inhalt | Skript |
|---|---|---|
| `ff1_zustand_haltezeit_roots.csv` | eine Zeile je Ziel-Root (200): Erschütterungszustand mit Beleg, Haltezeit (ID-Weg und Label-Gegenprobe), zweiter 52-B-Frame, Vorhersage d7/lr/rf, Ausgang B0/B1_trigger | `ff1_zustand_haltezeit.py` |
| `ff1_zustand_haltezeit.csv` | Aggregate je Modell, Zielklasse, Stratum (gesamt, Zustand aktiv/inaktiv/unbekannt, zweiter Frame, Haltezeit, Zustand×Haltezeit) mit Wilson (deskriptiv) und Run-Streuung | `ff1_zustand_haltezeit.py` |
| `ff1_primaersignatur.csv` | Primärsignatur des ersten Austauschs × Ereignisklasse (ohne/mit Wiederholungen), 197 ok-Ziele | `ff1_zustand_haltezeit.py` |
| `ff1_stufen.csv` | Langformat: Stufe (Kandidat, Klassifikation, Nachverarbeitung), Modell, Variante, Kennzahl, Zähler, Nenner, Definition, Quelle | `ff1_stufen.py` |
| `ff1_stufen_uebersicht.csv` | eine Zeile je Modell und Variante (B0, B1_trigger) | `ff1_stufen.py` |
| `ff1_positionen.csv` | A1/A2/A3 und Fusionen je Ereignismenge (D 39, B+D 117, C+D 79, pooled 197), Ebenen Beobachtung und Erkennung, Beobachtervoraussetzung je Zeile | `ff1_positionen.py` |
| `ff1_sensitivitaet_b1.csv` | B1-Rückstellfenster: 41 vorab festgelegte Varianten × 3 Modelle (Verschiebung beider Grenzen, nur untere, nur obere, geweitet, verengt um 0,05/0,1/0,2/0,5/1,0 s); Macro-F1, Recall je Klasse, unterdrückte Ziele, Rückstellungen, Fehlalarme | `ff1_sensitivitaet.py` |
| `ff1_sensitivitaet_d6.csv` | D6-Kopplungstoleranz in der Fusion A1+A3: 11 Toleranzen × 3 Auswertungen × 3 Ausgänge; Macro-F1, Alerts, Fehlalarme, Ziele ohne Alert, Paarungskennzahlen | `ff1_sensitivitaet.py` |
| `ff1_sensitivitaet_raender.csv` | Lage der Daten relativ zu den Schwellen (Rückstellabstände, ~28-s-Schließungen, A3-Versatz, nicht zugeordnete A3-Kandidaten) | `ff1_sensitivitaet.py` |
| `ff1_haltezeit5_roots.csv` | 148 Ziel-Roots (open/close/shock, ok): Poll-Kette aus den Rohframes, Polls vor dem Anker, letzter Datenframe des Knotens davor, Kette des vorangehenden Öffnens relativ zum Schließanker, OOF-Wahrscheinlichkeiten, Logit-Zerlegung (finales Modell als Stellvertreter) | `ff1_haltezeit5.py` |
| `ff1_haltezeit5.csv` | Aggregate je Zustand × Haltezeit für window_close | `ff1_haltezeit5.py` |
| `ff1_haltezeit5_spezifitaet.csv` | Überlappungsmuster (`n_polls >= 10` oder `erster_poll_s < 0,45`) je Kandidatentyp, mit LR-Vorhersage window_close | `ff1_haltezeit5.py` |
| `ff1_framedrop_manipulationen.csv` | eine Zeile je Ziel-Ereignis (197) und Manipulation (6 898): Szenario, Frametyp, entfernte Frames (relativ zum Kandidaten), Basis- und neue Meldung (B1_trigger), Ausgang, richtig vorher/nachher, geänderte Merkmale | `ff1_framedrop.py` |
| `ff1_framedrop.csv` | Aggregate je Szenario × Frametyp, gesamt und je Klasse: Anteile der Ausgänge, Ereignisse und Runs mit Änderung, richtig → falsch / falsch → richtig | `ff1_framedrop.py` |
| `ff1_framedrop_ereignisse.csv` | je Ereignis: Frames je Typ im Kontext, kritische Einzelverluste je Typ | `ff1_framedrop.py` |

## Definitionen, die man kennen muss

- **Zustand** (`zustand_vibration`): Erschütterungsbit (Bit 1 des IAS-`zone_status`) des Fenstersensors vor dem Kandidaten. Beleg in `zustand_beleg`: bei `window_open`/`window_close` der Statusreport des Ereignisses selbst (`ankerframe_zone_status`; die vom Öffnen/Schließen ausgelöste Erschütterung kommt frühestens 1,4 s später als eigener Report), bei `shock` der letzte frühere Report des Geräts (`vorheriger_report`) oder `unbekannt` ohne früheren Report (`keiner`, 10 Erschütterungen am Run-Anfang); `motion` ist ein anderes Gerät (`nicht_zutreffend`). Gegenprobe `zustand_vorheriger_report` aus der Meldungsfolge stimmt in 89 von 89 Fällen mit dem Ankerframe überein. Referenzgröße, kein Merkmal.
- **Haltezeit**: Label `window_close` minus Label `window_open` desselben Trials (Ereignis-ID → `label_trial` aus `eval_events.csv`). Gegenprobe `haltezeit_label_s` (nächstes close-Label ≤ 15 s) ist für alle 50 Schließungen identisch; `n_close_labels_15s` ist überall 1. Klassen ~5/~15/~28/~40/~120 s nach Versuchsplan (gemessene Werte der 5-s-Stufe: 6,2 bis 7,1 s). **Zustand und Haltezeit sind konfundiert** (nur die 28-s-Stufe ist gemischt: 7 aktiv, 3 inaktiv); keine Kausalaussage.
- **Candidate Recall** ist definitorisch 1,0: der Referenzanker ist selbst ein 52-B-Frame.
- **Fehlalarm, zwei Definitionen** in den eingefrorenen Ausgaben: `dedup/fehlalarme.csv` zählt nur Nicht-Ziel-Meldungen (`fehlalarme_eng`, pooled LR B1_trigger 37); `fusion_a1a*/zusammenfassung.csv` zählt zusätzlich falsche Klassen am Ziel (`fehlalarme_weit`, 64). Beide stehen in `ff1_stufen*.csv` nebeneinander.
- **Fehlalarme je Stunde** nur auf den 13 Baselines (38,72 h); alle 18 Baseline-Meldungen sind 2-h-Berichte. 11,2 je Tag ist Extrapolation.
- **Macro-F1**: drei verschiedene Größen, in `ff1_stufen.csv` getrennt ausgewiesen: Problem A fünf Klassen (0,866), Problem A vier Ereignisklassen (0,833), Ereignisebene nach B1_trigger (0,807).
- **Wilson-Intervalle** sind deskriptiv; Ereignisse eines Runs sind nicht unabhängig (festes Raster, ein Bediener). Dazu steht je Stratum die Streuung über Runs.
- **Ereignismengen** in `ff1_positionen.csv` dürfen nicht gegeneinander verglichen werden; nur Zeilen derselben Menge sind ein kontrollierter Vergleich.
- **A3-Latenz** ist gemessen (Blockende + 0,24 s Blockpause); **A1-Latenz** 4,6 s ist Konstruktion (Kontextlänge + ACK-Frist).
- **Sensitivität B1/D6** ist keine Optimierung: Raster vorab festgelegt, alle Varianten berichtet, keine ausgewählt. B1 rechnet mit der eingefrorenen Klasse `B1Knoten`; die Fensterkonstanten werden nur im Prozess überschrieben, `regeln.py` bleibt unverändert (Hash im Test). Die Variante `eingefroren` (29,9–33,6 s) und die Toleranz 0,5 s reproduzieren `dedup/*.csv` bzw. `fusion_a1a3/zusammenfassung.csv` exakt (Abbruch sonst).
- **Poll-Kette** (`ff1_haltezeit5`): MAC Data Requests des Knotens nach dem Anker, solange der Abstand unter 2 s bleibt (wie `NACHLAUF_ABSTAND_NS` in `features/build_features.py`). `polls_im_kontext` gleicht dem Merkmal `n_polls` in 148 von 148 Fällen. Die **Logit-Zerlegung** nutzt das finale LR-Modell (`live_modell/lr_kern_abstand_parameter.json`) als Stellvertreter der OOF-Modelle; seine Vorhersage stimmt bei den 49 Schließungen in 47 Fällen mit der OOF-Vorhersage überein.

## Frame-Drop-Ablation FF1.1 (25.10.2026, Phase 5 der finalen Evaluation)

**Zweck.** Welche Zigbee-Frames trägt die Rekonstruktion, und was passiert mit der A1-Meldung, wenn der Sniffer Frames nicht sieht? Ergänzt die Beobachtung „Primärsignatur identisch, Klasse steckt im Folgeverkehr“ um einen kontrollierten Eingriff.

**Verfahren** (`ff1_framedrop.py`; nichts gelernt, keine Regel/Schwelle geändert): Streaming-Kern des Replay-Tests Teil 1 (`problem_b/live_tracker.py`) mit dem LR-Modell der äußeren Falte (pooled), in der der Run im Test liegt, also out of fold. Je Ziel-Ereignis (197 `ziel:*` aus `kandidaten_gt.csv`, ohne GEN/COMBI/E7) wird der Tracker bis vor den Kontext gefahren, sein Zustand kopiert und das Ereignisfenster unverändert (Basis) und je Manipulation ohne die gewählten Frames abgespielt. Die Basis entspricht für alle 197 Ereignisse exakt dem vollen Replay und `klassifikation/vorhersagen.csv` / `dedup/meldungen.csv` (B1_trigger), sonst Abbruch. Frametypen im Merkmalskontext [−0,5; +4,5) s des Ereignisknotens: `primaer_52` (der Kandidat), `weitere_52`, `sensor_daten_sonst` (51/43 B u. a.), `koordinator_daten`, `data_requests`, `acks_data_requests`; die Zahl je Typ gleicht den eingefrorenen Zählmerkmalen (Test). Szenarien: **einzel** (jeder Frame einzeln), **typ_burst** (alle Frames des Typs), **zeit_burst** (alle Frames aller Knoten in (t0; t0 + d], d = 0,25/0,5/1/2/4,5 s; Sensitivität). Ausgang: erste Root-Entscheidung des Knotens in [t0 − 0,5; t0 + 4,5] s und ihre B1_trigger-Meldung.

**Ergebnis** (Anteil der Manipulationen mit geänderter Meldung; Basis 168/197 richtig):

| Szenario | Typ | Ereignisse | Manipulationen | Meldung geändert | davon verloren | richtig → falsch |
|---|---|---|---|---|---|---|
| einzel | primaer_52 | 197 | 197 | 76,6 % (Rest: gleiche Meldung von anderem Frame) | 42,6 % | 125 |
| einzel | weitere_52 | 115 | 116 | 79,3 % | 1,7 % | 91 |
| einzel | sensor_daten_sonst | 50 | 301 | 0 % | 0 | 0 |
| einzel | koordinator_daten | 197 | 617 | 11,0 % | 0 | 49 (8 falsch → richtig) |
| einzel | data_requests | 197 | 1 868 | 9,0 % | 0,3 % | 111 (27 falsch → richtig) |
| einzel | acks_data_requests | 197 | 1 861 | 1,9 % | 0 | 25 (8 falsch → richtig) |
| typ_burst | sensor_daten_sonst / koordinator_daten / data_requests / acks | 50 / 197 / 197 / 197 | je 1 | 42,0 / 34,5 / 26,4 / 19,3 % | ≤ 0,5 % | 21 / 48 / 37 / 28 |
| zeit_burst | 0,25 / 0,5 / 1 / 2 / 4,5 s | 197 | je 1 | 1,5 / 34,5 / 57,4 / 76,1 / 70,6 % | 0 | 3 / 51 / 87 / 124 / 124 |

Befunde:
1. **Die Klasse hängt an den 52-B-Frames.** Fehlt der Kandidat, bleibt die Entscheidung nie dieselbe: Erschütterung geht fast immer ganz verloren (46/50; kein zweiter 52-B-Frame, der Root werden könnte), Öffnen wird über den zweiten 52-B-Frame als Schließen gemeldet (44/49), Bewegung und Schließen teils als gleiche Meldung von einem späteren Frame. Fehlt der zweite 52-B-Frame (`zweiter_52_vorhanden`, `n_k2c_52`, `zweiter_52_abstand_s`), ändert sich die Meldung bei Öffnen in 45 von 45 Einzelverlusten (42-mal zu Erschütterung), bei Schließen in 20 von 23 (überwiegend zu Erschütterung), bei Bewegung in 27 von 48 (25-mal zu Öffnen).
2. **MAC-Verkehr ist einzeln robust, gebündelt nicht.** Ein einzelner fehlender Data Request, ACK oder Koordinatorframe ändert die Meldung in 2–11 % der Fälle; fehlen alle eines Typs, in 19–35 %. Einzelne andere Sensordatenframes (51/43 B) ändern nie etwas, alle zusammen in 42 % (Zählmerkmale `n_k2c_51`, `n_k2c_43`).
3. **Zeitliche Empfindlichkeit:** Ein Sniffer-Ausfall bis 0,25 s nach dem Kandidaten ist fast folgenlos (3/197); ab 0,5 s ändert sich jede dritte Meldung, ab 2 s drei von vier. Das Kontextfenster von 4,5 s ist also nicht gleichmäßig wichtig; der Folgeverkehr der ersten Sekunden trägt die Klasse.
4. Ein Verlust kann zufällig auch korrigieren (falsch → richtig, v. a. bei Data Requests), was die Rauschabhängigkeit der Merkmale zeigt; keine Aussage über Verbesserung.
5. Reale Verlusthäufigkeit gehört zu FF2.1 (Phase 6: Counter-Sprünge, Orphan-ACKs, ifdrop); hier wird nur die Wirkung bei Verlust gemessen. E-W-B run04 k00004 ist ein natürliches Beispiel für einen verlorenen Statusframe vor dem Kandidaten (`03_IDS/docs/DOKU_FF2.md` E.11).

**Modellvergleich (Erweiterung 25.10.2026, nach Rückfrage).** Dieselben 6 898 Manipulationen zusätzlich mit RF und der Regel D7 derselben Falten (Klasse `Modelle`, `mit_rf=True`); die Basis entspricht auch für RF und D7 exakt `vorhersagen.csv` / `dedup/meldungen.csv` (Abbruch sonst), die LR-Zeilen sind unverändert. Anteil der Manipulationen mit geänderter Meldung:

| Szenario / Typ | LR | RF | D7 |
|---|---|---|---|
| Basis richtig (von 197) | 168 | 159 | 144 |
| einzel: Kandidat (`primaer_52`) | 76,6 % | 86,8 % | 74,1 % |
| einzel: zweiter 52-B (`weitere_52`) | 79,3 % | 47,4 % | 56,0 % |
| einzel / alle: andere Sensordaten (51/43 B) | 0 % / 42,0 % | 0 % / 0 % | 0,3 % / 98,0 % |
| einzel / alle: Koordinatorframes | 11,0 % / 34,5 % | 0 % / 0 % | 0 % / 0 % |
| einzel / alle: Data Requests | 9,0 % / 26,4 % | 10,2 % / 33,0 % | 0 % / 0 % |
| einzel / alle: ACKs | 1,9 % / 19,3 % | 0,05 % / 0,5 % | 0 % / 0 % |
| Sniffer-Ausfall 0,25 / 0,5 / 1 / 2 / 4,5 s | 1,5 / 34,5 / 57,4 / 76,1 / 70,6 % | 1,5 / 18,3 / 55,3 / 84,8 / 98,5 % | 0,5 / 0,5 / 0,5 / 21,8 / 58,4 % |

Befunde: (1) Der Verlust des Kandidaten ändert die Meldung bei **jedem** Modell (74–87 %); das ist eine Grenze der Beobachtung, nicht eines Modells. (2) Wie stark ein Verlust im Folgeverkehr wirkt, hängt davon ab, **welche Merkmale das Modell nutzt**: LR stützt sich auf Zählmerkmale des MAC-Verkehrs (Polls, ACK-Pending, Koordinatorframes) und reagiert schon auf einzelne fehlende MAC-Frames; RF ist dort fast unempfindlich, fällt bei langem Ausfall aber fast immer auf `idle` (4,5 s: 98 % der Meldungen verloren); die Regel D7 ignoriert MAC-Verkehr ganz, hängt aber vollständig an den übrigen Sensordatenframes (alle weg: 98 %). (3) Das genaueste Modell (LR) ist zugleich das gegenüber einzelnen MAC-Verlusten empfindlichste. Robustheit und Basisgüte sind also gegeneinander abzuwägen; eine Modellwahl wird daraus nicht abgeleitet (FF1 eingefroren).

Grenzen: drei Klassifizierer derselben Falten, einzelner Kontext; Verlust wird als unabhängiges Entfernen modelliert (keine Funkphysik, keine Wiederholungslogik des Senders: eine vorhandene MAC-Wiederholung des Frames bleibt im Strom und kann den Verlust ersetzen); Ereignisse eines Runs sind abhängig (Spalte `runs_mit_aenderung`).

**Dateien.** Neu: `ff1_framedrop.py`, `test_ff1_framedrop.py` (8 Tests: Ausgänge synthetisch, Vollständigkeit und Ausschluss je Modell, gleiche Manipulationen je Modell, Frametypen = eingefrorene Zählmerkmale, Basis = eingefrorene Meldungen je Modell, Aggregate konsistent, Befunde LR, Modellvergleich, Wiederholung byteidentisch bei unveränderten Eingaben einschließlich `regeln.py` und `live_tracker.py`). Ausgaben (SHA-256, Anfang; Stand mit RF/D7): `ff1_framedrop.csv` 5a9205e16c8dd07c, `ff1_framedrop_ereignisse.csv` d241839f7493b08e, `ff1_framedrop_manipulationen.csv` 23e699d4cf913c40 (20 694 Zeilen = 3 × 6 898; Spalte `modell`). Keine bestehende Datei geändert. Nicht committet.

## Faltenstabilität der festen Werte: Regeln statt Zahlen (Spezifikation freigegeben 25.10.2026, umgesetzt; Ergebnis am Ende des Abschnitts)

**Anlass.** Mehrere ergebnisrelevante Werte wurden explorativ auf dem ganzen Entwicklungssatz bestimmt und auf denselben Daten bewertet (`MASTERARBEIT_PIPELINE_VERSTEHEN.md` 5.1: in-sample). Hier wird jeder dieser Werte nachträglich als **Regel** formuliert. Die Regel wird in jeder Falte nur auf die Trainingsruns angewandt. Gezeigt wird, ob dabei derselbe Wert herauskommt und, falls nicht, wie sich die Ergebnisse auf den Testruns ändern.

**Offenlegung.** Die Regeln werden mit Kenntnis der eingefrorenen Werte formuliert; das ist kein Blindtest. Um das klein zu halten, gelten vier Vorgaben:
- Jede Regel ist einfach (häufigster Wert, Maximum oder Minimum plus feste Marge, Abdeckungsquantil).
- Jede Regel steht **vor** der ersten Rechnung fest.
- Die Marge ist entweder dieselbe wie im eingefrorenen Design oder aus einem anderen Wert abgeleitet; keine Marge wird je Regel frei gewählt.
- Für jede Regel ist eine Variante festgelegt, die zeigt, ob die Aussage von der Marge abhängt.

**Daten.** Nur der Entwicklungssatz (43 Runs), ohne GEN, COMBI und E7. Faltung wie im Hauptlauf: Schema `pooled`, 2 Falten nach Run (`models/build_folds.py`). Zusätzlich, nur beschreibend, wird jede Regel einmal je ausgelassenem Ereignisrun angewandt (Leave-one-run-out), um die Streuung des Werts zu zeigen. Referenz: `analysis_new/events/events_anker.csv`, `events_primaersignatur.csv`, `events_folgeverkehr.csv` (Anker mit `anchor_status = ok`).

**Regeln.**

| Nr. | Wert (eingefroren) | Regel, angewandt auf die Trainingsruns einer Falte | Marge / Rundung | Variante |
|---|---|---|---|---|
| R-1 | Kandidatenlänge 52 B (`ak:340`) | alle Längen, die bei mindestens 5 % der Zielereignisse (Öffnen, Schließen, Bewegung, eigenständige Erschütterung) die Länge des Ankerframes sind (`events_primaersignatur.frame_len`) | – | Schwelle 1 % |
| R-2 | Kontextende +4,5 s (`bw:166`) | Maximum des Abstands vom Anker zum letzten weiteren 52-B-Frame desselben Knotens, der zum Ereignis gehört: erster 52-B-Frame nach dem Anker bis zum nächsten konkurrierenden Ereignis, ohne Anker einer Rückstellung | + 0,5 s (= Kontextbeginn, Uhrenversatz), auf 0,5 s aufgerundet | Marge 0 s |
| R-3 | Kontextbeginn −0,5 s und Kopplungstoleranz ±0,5 s (D6; `bw:165`, `ak:356`) | kleinste symmetrische Toleranz im 0,1-s-Raster, bei der mindestens 98 % der Trainingsanker mit A3-Referenzblock ihren Block finden (`events_folgeverkehr.a3_ref_versatz_s`) | – | 95 % |
| R-4 | B1-Rückstellfenster 29,9–33,6 s (`regeln.py:26–27`) | kleinster und größter Abstand zwischen dem Anker einer Rückstellung und dem Anker ihres auslösenden Ereignisses (eigenständige Erschütterung bzw. Öffnen/Schließen bei induzierter Erschütterung) | Untergrenze: Minimum − 0,05 s, auf 0,1 s **ab**gerundet; Obergrenze: Maximum + 0,05 s, auf 0,1 s **auf**gerundet | Marge 0 s |
| R-5 | Blockpausen-Lernparameter: 4 Histogrammkanten je Dekade, Talanteil 0,1 % (`ak:308–309`) | keine Regel, sondern Sensitivität: Blockpause je Falte und Dienst mit 3 / 4 / 5 Kanten je Dekade und Talanteil 0,05 / 0,1 / 0,2 % neu lernen | – | – |
| R-6 | Austauschlücke 2 s (`ak:291`), Nachlaufkette 2 s (`bf:202`), ACK-Frist 100 ms (`ak:367`) | Mitte der breitesten Lücke der Abstände auf logarithmischer Skala (für die ACK-Frist: Maximum der ACK-Abstände × 4) | – | nur Wertvergleich |

**Auswertung je Regel.**
1. Wert je Falte und Streuung über Leave-one-run-out, gegenübergestellt dem eingefrorenen Wert.
2. Stimmt der Faltenwert mit dem eingefrorenen Wert überein, ist das Ergebnis auf der Testfalte per Konstruktion unverändert; das wird so berichtet und nicht neu gerechnet.
3. Weicht er ab, wird die betroffene Stufe auf der Testfalte mit dem Faltenwert neu gerechnet. Es werden nur Werte eingesetzt, Modell, Merkmalsvariante und übrige Regeln bleiben eingefroren:
   - R-1: Candidate Recall auf den Testzielen (Anteil der Testziele, deren Ankerlänge in der gelernten Menge liegt) und Folgen für Problem B.
   - R-2, R-3: Kandidaten, Merkmale und Klassifikation (LR, pooled, B1_trigger) bzw. Fusion A1+A3.
   - R-4: B1_trigger auf den Testfalten.
   - R-5: A3-Kandidaten und A3-Kennzahlen.
   - Berichtet wird die Änderung gegenüber dem eingefrorenen Stand: Macro-F1, richtige Ziele (168/197), Fehlalarme, Candidate Recall.
4. Keine eingefrorene Ausgabe wird überschrieben. Ausgaben: `pipeline_output/evaluation/ff1/ff1_faltenstabilitaet.csv` (Werte je Regel, Falte und Variante), `ff1_faltenstabilitaet_wirkung.csv` (nur bei Abweichung), dazu Skript `ff1_faltenstabilitaet.py` und Tests.

**Vorab festgelegte Erwartung.** R-1, R-2, R-3 und R-6 ergeben in beiden Falten den eingefrorenen Wert. R-4 kann an der Untergrenze abweichen, weil sie knapp ist (+0,2 s → Macro-F1 0,752). R-5 ändert die Blockpause höchstens innerhalb derselben Lücke. Abweichungen werden berichtet; nichts wird daraufhin angepasst.

**Sprachregel für die Thesis.** „Die Parameter wurden explorativ bestimmt. Zur Prüfung wurden sie nachträglich als Regeln formalisiert und in jeder Falte allein aus den Trainingsdaten neu bestimmt; sie ergeben dieselben Werte (Abweichungen: …).“ **Nicht** behauptet wird, die Werte seien blind gefunden worden oder auf andere Geräte übertragbar. Die Regeln beschreiben, wie man die Werte für ein anderes System neu bestimmen würde; dafür braucht es dort gelabelte Ereignisaufnahmen mit Klartextreferenz.

### Ergebnis (25.10.2026, `ff1_faltenstabilitaet.py`)

**Umsetzungskorrektur (offengelegt).** R-2 schloss im ersten Lauf nur Rückstellungsanker mit Status `ok` aus; die Spezifikation sagt „ohne Anker einer Rückstellung“ ohne Statusbedingung. Korrigiert auf alle Rückstellungsanker. Am Ergebnis ändert das nichts (siehe R-2), weil der Ausreißer gar keinen Referenzanker hat.

| Regel | eingefroren | Falte 1 | Falte 2 | Leave-one-run-out | Befund |
|---|---|---|---|---|---|
| R-1 Kandidatenlänge (5 %, ebenso 1 %) | 52 B | 52 | 52 | immer 52 | **stabil**; Candidate Recall auf den Testzielen 1,0 / 1,0 (98 bzw. 99 Ziele), jetzt aus Trainingsdaten bestimmt und nicht mehr per Definition |
| R-2 Kontextende (Marge 0,5 s) | 4,5 s | 4,5 | 33,0 | 4,5 … 33,0 | **stabil bis auf einen bekannten Messfehler**: In E-W-D run01 k00016 (Schließen) fehlt der Frame der induzierten Erschütterung beim Sniffer; dadurch fehlen in der Referenz auch Erschütterung und Rückstellung, und der Rückstellungsframe (+32,2 s) wird als Folgeframe gezählt. 114 von 115 Abständen ≤ 4,0 s; ohne diesen Run überall 4,5 s. Marge 0 s: 4,0 s. Eine Maximum-Regel ist nicht robust gegen einen einzelnen Verlust. Wirkung für Falte 2 nicht gerechnet (ein anderes Fenster würde Neubau der Fenster und Neutraining verlangen) |
| R-3 Kopplung/Kontextbeginn (98 %) | ±0,5 s | 0,4 | 0,5 | 0,4 … 0,5 | **Grenzfall**: 3 Versätze liegen zwischen 0,4 und 0,5 s. Wirkung von 0,4 s auf die Fusion A1+A3 (vorhandene D6-Sensitivität, B+D): strict 0,987 → 0,983 (ein Alarm weniger), fallback und A1 unverändert. 95 %: 0,3–0,4 s. Kontextbeginn 0,4 s nicht neu trainiert |
| R-4 B1-Untergrenze (Marge 0,05 s) | 29,9 s | 29,9 | 29,9 | immer 29,9 | **stabil** (Marge 0 s: 29,9–30,0) |
| R-4 B1-Obergrenze | 33,6 s | 61,3 | 61,8 | 61,6 … 61,8 | **mit dieser Regel nicht reproduzierbar**: Die Regel misst ab dem auslösenden Ereignis der Episode (bei induzierter Erschütterung das Öffnen). Wird während der Erschütterung geschlossen, verlängert sich der Zustand; die Rückstellung kommt ~30 s nach der **letzten** Handlung (Öffnen 31,5–61,7 s, Schließen 32,2–32,5 s, eigenständige Erschütterung 30,0–33,5 s). Das eingefrorene Fenster misst wie B1 selbst ab dem vorigen Root (30,00–33,52 s, `ff1_sensitivitaet_raender.csv`). Wirkung des Faltenfensters auf die Testfalte (LR, B1_trigger): Macro-F1 0,7975 → 0,8026 (Falte 1) bzw. 0,8171 → 0,8110 (Falte 2); je Falte 2 Ziele mehr unterdrückt, 3–4 Rückstellungen mehr unterdrückt, 3–4 Fehlalarme weniger |
| R-5 Blockpause tcp_8444 (9 Parameterpaare) | 0,237 s | 0,237–0,316 | 0,215–0,316 | – | **praktisch stabil**: höchstens 7 von 142 061 8444-Paketabständen liegen im Schwankungsbereich |
| R-5 Blockpause tcp_443 | 1,0 / 1,78 s | 1,0–2,37 | 1,47–2,15 | – | **empfindlich**: 15 217 von 167 407 443-Paketabständen liegen im Schwankungsbereich; die A2-Blockbildung hängt an den Histogrammparametern (DNS, NTP und sonstige Dienste ebenso) |
| R-6 Austauschlücke | 2 s | 0,075 | 0,075 | 0,075 | **mit dieser Regel nicht reproduzierbar**: Die breiteste Lücke liegt im Millisekundenbereich (zwischen Frame und ACK); der eingefrorene Wert liegt in einer anderen Lücke (0,6–5 s). Die Wahl der „richtigen“ Lücke ist inhaltliches Wissen |
| R-6 Nachlaufkette | 2 s | 0,075 | 0,075 | 0,075 | ebenso; betrifft nur QC-Spalten, nicht das Modell |
| R-6 ACK-Frist (max × 4) | 100 ms | 85 ms | 46 ms | 46–85 ms | kleiner als eingefroren; höchstens 1 beobachteter ACK-Abstand liegt zwischen den Werten |

**Einordnung.**
1. **Aus einer einfachen Regel faltenstabil ableitbar** sind die Kandidatenlänge (52 B), die B1-Untergrenze (29,9 s), das Kontextende (4,5 s, bis auf einen bekannten Messfehler) und die Kopplungstoleranz im Bereich 0,4–0,5 s. Diese Werte hängen nicht an einzelnen Runs.
2. **Nicht aus einer generischen Regel ableitbar** sind die B1-Obergrenze, die Austauschlücke und die Nachlaufkette. Sie beruhen auf inhaltlicher Zuordnung: ab welchem Ereignis die Rückstellung zählt (letzte Handlung statt Episodenbeginn) bzw. welche Lücke der Verteilung gemeint ist. Das ist Referenzwissen über das Geräteverhalten und wird so berichtet, nicht nachträglich in eine passende Regel umgebaut.
3. **Die A2-Blockbildung (tcp_443) ist empfindlich** gegenüber den unbegründeten Histogrammparametern; A3 (tcp_8444) praktisch nicht.
4. Keine eingefrorene Ausgabe und kein Wert wurde geändert.

**Dateien.** `ff1_faltenstabilitaet.py`, `test_ff1_faltenstabilitaet.py` (4 Tests: Regelfunktionen synthetisch, Vollständigkeit inkl. Selbsttest der Blockpause, R-1, Wiederholung byteidentisch bei unveränderten `regeln.py` und `analyse_kern.py`). Ausgaben: `ff1_faltenstabilitaet.csv` 2d7983ae883ba2da, `ff1_faltenstabilitaet_wirkung.csv` 87710bcf2c5137b2. Laufzeit einige Minuten (R-5 lernt die Blockpause 18-mal). Nicht committet.

## Änderungen vom 19.10.2026 (Prüfauftrag)

- **P0-1 Initialzustand**: vorher galt `inaktiv` ohne frühere Vibrationsmeldung (69 Ziele). Jetzt Zustand nur mit Beleg: `window_open`/`window_close` über das Ankerframe (Ergebnis für alle 98 unverändert, jetzt belegt), 10 Erschütterungen am Run-Anfang `unbekannt`, 49 `motion` `nicht_zutreffend`. Geänderte Aggregate: Stratum `shock | inaktiv` von 50 auf 40 Ziele (LR 37 richtig), neues Stratum `shock | unbekannt` 10 (LR 9 richtig); alle Kennzahlen zu `window_close` und `window_open` unverändert.
- **P0-2 Haltezeit**: Zuordnung über Ereignis-ID und Label-Trial statt nächstes Label; beide Wege identisch, keine Fehlzuordnung gefunden. Neue Spalten `gt_primaer_id`, `haltezeit_label_s`, `n_close_labels_15s`.
- **Neu**: `ff1_sensitivitaet.py`, `ff1_haltezeit5.py`, sechs CSV-Dateien, Tests `test_zustand_beleg`, `test_haltezeit_zuordnung`, `test_sensitivitaet_b1`, `test_sensitivitaet_d6`, `test_sensitivitaet_raender`, `test_haltezeit5`.

## Tests

`test_ff1_auswertung.py` prüft Kernzahlen gegen die eingefrorenen Ausgaben (`dedup/fehlalarme.csv`, `dedup/klassen.csv`, `klassifikation/vorhersagen.csv`, Fusions-Zusammenfassungen), die Vollständigkeit der Nenner (197 = richtig + falsche Klasse + unterdrückt), den Ausschluss von GEN/COMBI, Beleg und Gegenprobe des Zustands, die Haltezeitzuordnung, die Reproduktion der eingefrorenen Schwellen, die Poll-Überlappung, und führt alle fünf Skripte erneut aus: Eingaben einschließlich `regeln.py`, `regeln_fusion.py` und der Rohframes unverändert (SHA-256), Ausgaben byteidentisch.
