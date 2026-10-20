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

## Änderungen vom 19.10.2026 (Prüfauftrag)

- **P0-1 Initialzustand**: vorher galt `inaktiv` ohne frühere Vibrationsmeldung (69 Ziele). Jetzt Zustand nur mit Beleg: `window_open`/`window_close` über das Ankerframe (Ergebnis für alle 98 unverändert, jetzt belegt), 10 Erschütterungen am Run-Anfang `unbekannt`, 49 `motion` `nicht_zutreffend`. Geänderte Aggregate: Stratum `shock | inaktiv` von 50 auf 40 Ziele (LR 37 richtig), neues Stratum `shock | unbekannt` 10 (LR 9 richtig); alle Kennzahlen zu `window_close` und `window_open` unverändert.
- **P0-2 Haltezeit**: Zuordnung über Ereignis-ID und Label-Trial statt nächstes Label; beide Wege identisch, keine Fehlzuordnung gefunden. Neue Spalten `gt_primaer_id`, `haltezeit_label_s`, `n_close_labels_15s`.
- **Neu**: `ff1_sensitivitaet.py`, `ff1_haltezeit5.py`, sechs CSV-Dateien, Tests `test_zustand_beleg`, `test_haltezeit_zuordnung`, `test_sensitivitaet_b1`, `test_sensitivitaet_d6`, `test_sensitivitaet_raender`, `test_haltezeit5`.

## Tests

`test_ff1_auswertung.py` prüft Kernzahlen gegen die eingefrorenen Ausgaben (`dedup/fehlalarme.csv`, `dedup/klassen.csv`, `klassifikation/vorhersagen.csv`, Fusions-Zusammenfassungen), die Vollständigkeit der Nenner (197 = richtig + falsche Klasse + unterdrückt), den Ausschluss von GEN/COMBI, Beleg und Gegenprobe des Zustands, die Haltezeitzuordnung, die Reproduktion der eingefrorenen Schwellen, die Poll-Überlappung, und führt alle fünf Skripte erneut aus: Eingaben einschließlich `regeln.py`, `regeln_fusion.py` und der Rohframes unverändert (SHA-256), Ausgaben byteidentisch.
