# Live-Tracking: Entwicklung, Funktionsweise und Betrieb

Stand 18.09.2026, rekonstruiert aus dem Repository (Code, Tests, Artefakte,
Git-Historie) zum Stand des Tags `freeze-angreifer-v2`. Diese Dokumentation
beschreibt ausschließlich den Angreifer-/Privacy-Leakage-Pfad; der
IDS-/Betreiberteil ist nicht Gegenstand.

**Ausgewertete Quellen** (alle Aussagen sind daraus belegt; nichts ist aus
mündlicher Überlieferung übernommen):

| Quelle | Rolle |
|---|---|
| `models/live_tracker.py` | Strom-Zustandsmaschine (Live/Replay) |
| `models/online_klassifikator.py` | Segmentierungsregeln, Heartbeat-Filter, Batch-Referenz |
| `features/zigbee_merkmale.py` | kanonische Merkmalsberechnung, Spaltenliste, Schema-Prüfung |
| `models/train_final_model.py`, `pipeline_output/models/event_classifier_A-ZB.joblib` | finales Modell (Metadaten aus dem Artefakt gelesen) |
| `models/e2e_angreifer_eval.py`, `pipeline_output/evaluation/e2e_baseline40/`, `e2e_kandidaten/` | End-to-End-Evaluation und Kennzahlen |
| `tests/test_invarianten.py` | 14 automatisierte Invariantentests |
| `E2E_Angreifer_Evaluation.md`, `Gesamtdokumentation.md`, `README.md`, `Audit_Pipeline_2026-09-17.md`, `Live_Anwendung_Vorgehen.md` | Methodik- und Audit-Dokumentation |
| Git-Commits `ccf7c39` (17.09.), `7cc5c80`, `a39342c`, `6b35a50` (18.09.); Tags `freeze-angreifer-v1`, `freeze-angreifer-v2` | Entwicklungshistorie |
| `../live_files/LIVE_ZIGBEE.pcapng` (untracked) | pcap-Beleg des ersten echten Live-Laufs vom 18.09. |

---

## 1. Ziel und Abgrenzung

**Zweck:** Das Live-Tracking beantwortet die End-to-End-Frage des
Angreiferszenarios: *Kann ein passiver Beobachter aus einem kontinuierlichen,
unbekannten Zigbee-Frame-Strom ohne Ground Truth, ohne Netzwerkschlüssel und
ohne API-Zugang automatisiert eine Liste von Sensorereignissen mit Typ und
Zeitpunkt erzeugen?* Es ist die Betriebsform des Ereigniserkenners — dieselben
Regeln, Merkmale und dasselbe Modell wie in der Offline-Evaluation, nur als
laufender Prozess statt als rückblickende Auswertung.

**Abgrenzung:**
- *Training* findet ausschließlich offline statt (label-verankerte Fenster
  aus `window_features.csv`, Runs des eigenen Testbeds). Der Live-Pfad lädt
  nur das fertige Modellartefakt.
- *Ground Truth* (manuelle Labels, Long-Poll/API, Netzwerkschlüssel) kommt im
  Live-Pfad nirgends vor; sie dient allein der späteren Benotung. Der
  Erkennungspfad konsumiert genau fünf Metadatenfelder je Frame (siehe §5).
- *Evaluation* der Live-Fähigkeit erfolgt getrennt und LORO-sauber durch
  `models/e2e_angreifer_eval.py` (§ „Evaluation" der Gesamtdokumentation);
  der Live-Tracker selbst bewertet nichts.

## 2. Gesamtarchitektur

Datenfluss vom Funksignal bis zur Ereigniszeile:

```
[Sensoren]--Zigbee/802.15.4-->[nRF52840-Sniffer, USB /dev/ttyACM0]
                                        |
                Raspberry Pi (Capture-Host, Benutzer raspi)
                 tshark -i /dev/ttyACM0 -w -          (ein Leser am Port)
                   |__ tee LIVE_ZIGBEE.pcapng          (Rohsicherung)
                   |__ tshark -r - -l -T fields ...    (5 Felder, zeilenweise)
                                        |
                         SSH-Pipe (raspi@192.168.0.107)
                                        |
               Auswertungsrechner (Windows, Repo 02_BL_events)
                 python models/live_tracker.py -  [--log ...jsonl]
                   Ringpuffer -> Kandidaten-Segmentierung -> Heartbeat-Filter
                   -> Fenster [Anker-5s, Anker+35s] -> 38 Merkmale
                   -> RandomForest (event_classifier_A-ZB.joblib)
                   -> Konsole ("Aktivitaet erkannt" / "EREIGNIS: <Klasse>")
                      + optional JSONL-Protokoll
```

Aufgabenteilung: Der **Raspberry Pi** ist reiner Sensor-/Capture-Host — er
dekodiert keine Semantik, sondern verzweigt den einen seriellen Sniffer-Strom
in (a) eine vollständige pcapng-Sicherung (für Archiv und spätere
Pipeline-Auswertung) und (b) einen zeilenweisen Feldstrom. Das **Streaming**
ist eine ungepufferte Textpipe über SSH (`-l` = line-buffered bei tshark).
Die **gesamte Erkennung** (Zustand, Regeln, Merkmale, Modell) läuft auf dem
Auswertungsrechner — bewusst dort, weil das joblib-Modell an die
Trainingsumgebung (scikit-learn 1.9.0, `requirements.txt`) gebunden ist.

## 3. Beteiligte Skripte und Module

| Modul | Aufgabe | Eingaben | Ausgaben | zentrale Elemente | hängt ab von |
|---|---|---|---|---|---|
| `features/zigbee_merkmale.py` | die EINE kanonische Merkmalsberechnung | Frame-Dicts (5 Felder) | 38-Merkmal-Vektor | `feat_zigbee()`, `A_ZB_SPALTEN` (verbindliche Spaltenreihenfolge), `merkmalsvektor()` mit harter Schema-Prüfung (wirft bei fehlender Spalte, statt still 0,0 einzusetzen) | — |
| `models/online_klassifikator.py` | Regelwerk + Batch-Werkzeug | prepared-CSV (+ optional labels.csv nur für Auswertungsmodus) | Konsole + `evaluation/online_<name>.json` | `finde_anker()` (Alt-Baseline, 40-s-Regel), `finde_anker_kandidaten()` (eingefrorener Standard inkl. K29-Dedup), `ist_status()` (Heartbeat, gelernte Phase); alle Konstanten (§4) | zigbee_merkmale |
| `models/live_tracker.py` | Strom-Zustandsmaschine für Live/Replay | stdin-Feldzeilen („-") oder Aufnahme-Datei | Konsole zweistufig + optional JSONL | `KandidatenStrom` (inkrementelle Segmentierung, identisch zur Batch-Funktion), `LiveTracker` (Puffer, Fälligkeit, Klassifikation) | online_klassifikator (Konstanten/`ist_status`), zigbee_merkmale, Modellartefakt |
| `models/train_final_model.py` | erzeugt das Live-Modell | `window_features.csv` | `event_classifier_A-ZB.joblib` | RandomForest(400 Bäume, `class_weight=balanced`, Seed 0); Artefakt-Metadaten: 212 Trainingsfenster, „alle Ereignisruns ausser E-W-B-GEN", Spalten = `A_ZB_SPALTEN` | zigbee_merkmale |
| `models/e2e_angreifer_eval.py` | LORO-saubere Ereignis-Evaluation beider Segmentierungen | prepared-CSVs + Ground Truth (nur zur Benotung, nach der Emission) | `e2e_<variante>/` (events/anchors/summary) | greedy 1:1-Zuordnung, Episoden-/Zustandswechselmetriken | online_klassifikator, zigbee_merkmale |
| `tests/test_invarianten.py` | 14 automatisierte Invarianten (§7) | Repo-Artefakte | pass/fail | u. a. Strom↔Batch-Äquivalenz, Schema-Parität, Heartbeat, Retransmission | alle obigen |

## 4. Online-Erkennung im Detail

Alle Konstanten stammen direkt aus dem aktuellen Code
(`online_klassifikator.py`, `live_tracker.py`); ihre Werte sind an den
Entwicklungs-Runs gemessene Firmware-Eigenschaften (Herleitung in
`E2E_Angreifer_Evaluation.md` und Gesamtdokumentation §10/§17):

| Konstante | Wert | Bedeutung / Herleitung |
|---|---|---|
| `PRE`, `POST` | 5,0 s / 35,0 s | Merkmalsfenster [Anker−5, Anker+35]; +35 deckt die 30,0–33,5-s-Rückstellung des Erschütterungssensors ab |
| `MERGE_KURZ_S` | 4,5 s | Begleitframes desselben Zustandswechsels: induzierter Shock 1,25–3,25 s nach Kontaktwechsel, Bewegungspaar 3,78–3,89 s; Schwelle liegt in der Lücke zum kleinsten Hold (5 s) |
| `RESTORE_LO_S`/`RESTORE_HI_S` | 28,0 / 38,5 s | Rückstellband nach einem Shock-Onset, je Onset genau einmal konsumierbar |
| `RETRANS_S` | 5,0 s | K29-Dedup: identischer (Knoten, Sicherheitszähler) innerhalb dieser Zeit = MAC-Retransmission, kein Ereignis (seit v2) |
| `STATUS_PERIOD`/`STATUS_TOL` | 7201,35 s / 5,0 s | 2-h-Statustakt des Kontaktknotens; Phase wird aus dem Strom gelernt |
| `NEW_EVENT_GAP` | 40,0 s | nur Alt-Baseline `finde_anker` (Vergleichszwecke) |
| `PUFFER_S` | 120,0 s | Ringpuffer des Live-Trackers, ≫ Fensterlänge |

**Verarbeitung je eintreffendem Frame** (`LiveTracker.frame`):

1. Frame in den Ringpuffer; Einträge älter als 120 s fallen heraus.
2. *Fälligkeit:* Alle wartenden Anker `a` mit `strom_zeit > a + 35 s` werden
   klassifiziert — erst dann ist ihr Merkmalsfenster vollständig. Der
   Fortschritt der Zeit wird aus den Frame-Zeitstempeln abgeleitet, nicht aus
   der Wanduhr (deterministisch, replay-identisch; Konsequenz siehe Latenz).
3. Ist der Frame **52 Byte** lang (die Ereignis-Rahmenlänge dieses Systems),
   durchläuft er die Kandidatenregel **je Quellknoten**:
   - **Dedup (v2):** identischer (Knoten, Sicherheitszähler) ≤ 5 s nach dem
     Original → Wiederholung, verwerfen.
   - **Begleitframe:** ≤ 4,5 s nach dem Kandidatenstart desselben Knotens →
     verschmelzen; der Begleiter wird zum potenziellen Shock-*Onset* (und
     ersetzt den Kandidatenstart in der Onset-Liste, denn ein Kontaktwechsel
     selbst erzeugt keine Rückstellung, sein induzierter Shock schon).
   - **Rückstellung:** fällt der Frame in ein offenes Band
     [Onset+28 s, Onset+38,5 s], wird genau dieses eine Band konsumiert und
     der Frame verschmolzen. Ein *weiterer* Frame im Band ist bewusst ein
     neuer Kandidat — das verhindert, dass ein echtes Folgeereignis
     (z. B. Fenster-Schließen bei Hold 40 s) verschluckt wird.
   - Sonst: **neuer Ereigniskandidat** (Anker = Frame-Zeit).
4. Neuer Kandidat → **Heartbeat-Prüfung**: liegt ein früherer Kandidat
   ≈ n·7201,35 s (±5 s, n ≥ 1) zurück, ist es der 2-h-Statusbericht →
   gefiltert (Meldung, keine Klassifikation). Das *erste* Vorkommen im Strom
   ist prinzipbedingt nicht erkennbar (eine Fehldetektion je Strombeginn;
   der Angreifer „lernt" die Phase in ≤ 2 h Beobachtung).
5. Sonst: sofortige Meldung **„Aktivität erkannt"** (der Angreifer weiß in
   diesem Moment, *dass* etwas passiert ist) und Aufnahme in die Warteliste;
   die Typaussage folgt bei Fälligkeit (Schritt 2).

**Gespeicherter Zustand** (vollständig): Ringpuffer; je Knoten der aktuelle
Kandidatenstart und die offenen Rückstell-Onsets; die Dedup-Tabelle
(Knoten, Zähler)→Zeit; die Liste aller bisherigen Kandidatenzeiten (für die
Heartbeat-Phase); die Warteliste unklassifizierter Anker. Es gibt keinen
gerätespezifischen Zustand über Adress-*Werte* — Adressen dienen nur als
Gruppierungsetikett „gleicher Sender" (§11).

**Trennung Segmentierung ↔ Klassifikationsfenster:** Die Segmentierung
entscheidet *wann* ein Ereignis beginnt (Kandidatenregel, keine Totzeit
zwischen Ereignissen desselben Knotens ab ~5 s Abstand); das
Klassifikationsfenster ist eine davon unabhängige, feste Beobachtungsspanne
von 40 s um jeden Anker. Fenster benachbarter Ereignisse dürfen sich
überlappen. Historisch war beides in der 40-s-Regel vermischt — die Trennung
ist das Kernergebnis der Segmentierungs-Iteration (§6).

## 5. Merkmalsbildung und Klassifikation

**Beobachtete Felder (vollständige Liste, `FELDER` in `live_tracker.py`):**
`frame.time_epoch`, `frame.len`, `wpan.src16`, `wpan.frame_type`,
`zbee.sec.counter`. Alle fünf stehen unverschlüsselt im MAC-/NWK-/
Aux-Header; kein Schlüssel, keine Nutzlast, keine API-Daten. Die
Ground-Truth-Freiheit des Pfads ist zusätzlich testgesichert
(`test_verbotene_spalten`: keine Label-/Trial-/API-Spalten im Merkmalsraum)
und wurde im Audit datenseitig geprüft (Leakage-Audit, Teil E des
Audit-Berichts).

**Merkmale:** Bei Fälligkeit eines Ankers werden aus den Pufferframes im
Fenster [−5 s, +35 s] die **38 kanonischen A-ZB-Merkmale** gerechnet
(`feat_zigbee`): Volumen/Raten, Paketgrößen, Interarrival-Statistik,
Burst-Struktur, Senderstruktur (relational), Längenhistogramm (43/45/49/52),
und die klassifikationstragende ereignisrelative Zeitstruktur der
52-B-Frames (`zbEV_*`: Abstände d1/d2/min/max, Lage t1–t3, Paar- und
Rückstellungs-Indikatoren). Die Fensterdauer geht fix mit 40 s in die
Ratenmerkmale ein.

**Modell:** `event_classifier_A-ZB.joblib` — RandomForest, 400 Bäume,
`class_weight=balanced`, Seed 0; trainiert auf allen 212 label-verankerten
Ereignisfenstern der Entwicklungs-Runs (GEN-Holdout ausgeschlossen; so im
Artefakt-Metadatum dokumentiert). Vier Klassen: `window_open`,
`window_close`, `motion`, `shock`. „Nichts passiert" ist im Live-Pfad keine
Modellklasse, sondern folgt aus der Segmentierung (kein Kandidat → keine
Klassifikation).

**Konsistenzprüfungen Modell ↔ Code:** (1) Beim Start vergleicht der Tracker
die im joblib gespeicherte Spaltenliste mit `A_ZB_SPALTEN` und bricht bei
Abweichung ab. (2) `merkmalsvektor()` wirft, wenn eine Modellspalte nicht
berechnet wird — ein stilles Schema-Auseinanderlaufen (früher `.get(c, 0.0)`)
ist damit ausgeschlossen. (3) `test_online_feature_schema` prüft die
numerische Parität der Online-Merkmale gegen die Trainingsmatrix
(gemessen ≤ 10⁻¹⁵).

**Latenz:** Die Typaussage liegt systembedingt **~35 s** hinter dem Ereignis
(Fenster muss sich füllen); gemessen in der E2E-Evaluation: Median 35,05 s,
Spanne [31,8; 43,5]. Da Fälligkeit über Frame-Zeitstempel erkannt wird,
kommt bei Funkstille bis zu ~10 s hinzu (längste gemessene Stille 9,88 s) —
erst der nächste Frame stößt die Klassifikation an. Die *Detektion*
(„Aktivität erkannt") erfolgt dagegen unmittelbar beim 52-B-Frame.

## 6. Entwicklung und Fixes (rekonstruiert aus Historie, Tests und Artefakten)

Chronologie der belegbaren Iterationen:

| # | ursprüngliches Problem | Ursache | Änderung/Fix | methodische Bedeutung | Beleg |
|---|---|---|---|---|---|
| 1 | Heartbeat-Filter des Batch-Online-Tools wirkungslos: 0 von 18 Statusframes der Langzeit-Baselines erkannt (~12 Fehldetektionen/Tag im Dauerbetrieb) | Implementierungsfehler: Taktphase wurde relativ zum *Dateianfang* angenommen; der 2-h-Takt liegt aber an beliebiger Phase | Phase wird aus dem Strom gelernt: Kandidat ≈ n·7201,35 s nach einem früheren Kandidaten → Statustakt. Validiert: B-LONG 11/12, B-LONG-A 5/6 gefiltert; nur das erste Vorkommen bleibt prinzipbedingt | Implementierungsfehler, der eine dokumentierte Behauptung („wird herausgefiltert") falsch machte; Fix macht die Grenze ehrlich quantifizierbar (1 Fehldetektion je Strombeginn statt 12/Tag) | Audit P0-1; Commit `ccf7c39`; `test_heartbeat_filter_beliebige_phase` |
| 2 | Dreifach duplizierte Merkmalsberechnung (Training, Anker-Experiment, Online) lieferte für „dasselbe" Experiment abweichende Zahlen (±0,005) | Konsistenzproblem: RF-Ergebnisse hängen bei festem Seed von Spaltenreihenfolge/Implementierungsdetails ab | Zentralisierung in `features/zigbee_merkmale.py` (+ `A_ZB_SPALTEN`, harte Schema-Prüfung); numerische Parität 10⁻¹⁵ nachgewiesen | Konsistenz Offline↔Online als *getestete Eigenschaft* statt Annahme; Voraussetzung für jede Live-Aussage | Audit P1-6/P0-3; `ccf7c39`; `test_online_feature_schema`, `test_azb_spalten_kanonisch` |
| 3 | 40-s-Segmentierung verschmilzt dichte Folgen: E2E-Recall nur 0,675; Close bei Hold < 90 s ohne eigenen Anker (bei Hold 40 s ganz verloren), Folge-Shocks mit Gap ≤ ~70 s verkettet; Match-Quote bei Ereignisabstand < 40 s: 0 % | algorithmisch: Segmentierung und Fensterlänge waren in einer Regel vermischt; jeder Folgeframe (auch die 30-s-Rückstellung) verlängerte die Kette | kandidatenbasierte Segmentierung je Quellknoten (Begleitframe ≤ 4,5 s; einmal konsumierbares Rückstellband [28; 38,5] s je Onset); Konstanten aus den Entwicklungs-Runs, GEN unbenutzt | Kernbeitrag der Live-Fähigkeit: P 0,986 / R 0,995 / F1 0,991, 154/154 Episoden, identische Bewertung vorher/nachher als Ablation dokumentiert | `E2E_Angreifer_Evaluation.md`; Artefakte `e2e_baseline40/` vs. `e2e_kandidaten/`; `ccf7c39`, Freeze `7cc5c80` (v1) |
| 4 | Batch-Werkzeug denkt rückblickend (liest komplette Aufnahme) — kein echter Live-Betrieb möglich | fehlende Betriebsform, kein Fehler | `live_tracker.py`: inkrementelle Zustandsmaschine (Ringpuffer, Fälligkeit über Frame-Zeit, zweistufige Ausgabe); Strom↔Batch-Äquivalenz testgesichert | Offline-Ergebnisse übertragen sich beweisbar auf den Strombetrieb | Commit `a39342c`; `test_live_tracker_strom_gleich_batch` |
| 5 | Erster echter Live-Lauf (18.09.): Geisterereignis „window_open" ohne physisches Ereignis | MAC-Retransmission der Rückstellung (identischer Sicherheitszähler 50303, 13 ms Abstand) traf das bereits konsumierte Rückstellband und wurde neuer Kandidat — ein Fall, der in 45 Aufnahmen (73 Retransmissions) nie aufgetreten war | K29-Dedup vor der Segmentierung (identischer (Knoten, Zähler) ≤ 5 s = Wiederholung), identisch in Batch und Strom; Replay der Live-Session: 4/4 reale Ereignisse, kein Geist; E2E-Kennzahlen unverändert | Live-Test als Methodenelement: deckt Fehlerklassen auf, die skriptgesteuerte Aufnahmen nicht zeigen; Korrektur begründet, versioniert (v1→v2), pcap-belegt | pcap `LIVE_ZIGBEE.pcapng`; Commit `6b35a50`, Tag `freeze-angreifer-v2`; Retransmission-Testfall |
| 6 | Im selben Live-Lauf: dichte reale Folge (Fensteraktion, 34 s später Bewegung) → Fensteraktion als „motion" typisiert | keine Fehlfunktion: die Frames des späteren Ereignisses fallen in das 40-s-Fenster des früheren und verzerren dessen Merkmalsbild | keine Codeänderung; als Dichte-Grenze mit Live-Beleg dokumentiert | ehrliche, prinzipielle Grenze der fensterbasierten Metadatensicht (Detektion und Zeitpunkt blieben korrekt) | `E2E_Angreifer_Evaluation.md` (Live-Befund-Abschnitt) |

Reine **Deployment-Probleme** (keine Verfahrensänderungen): einmaliger
Sniffer-Port-Konflikt (nur ein Leser an `/dev/ttyACM0` → Verzweigung per
`tee`), harmlose `SyntaxWarning`-Ausgaben des nRF-Extcap-Skripts auf stderr,
Pfad-/Namensabweichungen zwischen Doku-Beispielen und realem Pi-Setup (§9).

## 7. Tests und Absicherung

`tests/test_invarianten.py` (14 Tests, Stand v2 alle grün; lauffähig direkt
oder via pytest). Für den Live-Pfad zentral:

| Test | abgesicherte Eigenschaft |
|---|---|
| `test_live_tracker_strom_gleich_batch` | **Strom ↔ Batch-Äquivalenz** der Segmentierung: identische Anker auf synthetischen Mustern (inkl. Retransmission) und drei echten Runs (E-W-B, E-S-B, E-COMBI) |
| `test_kandidaten_segmentierung_zeitmuster` | Zeitregeln gegen synthetische Firmware-Muster: Hold 5 s trennt open/close; Rückstellband verschluckt Close bei Hold 40 nicht; Shock-Folgen Gap 60 s trennen; Motion-Paar verschmilzt; Knoten unabhängig; Retransmission der Rückstellung erzeugt keinen Geist; Baseline-Verhalten unverändert |
| `test_online_feature_schema` | numerische Parität Online-Merkmale ↔ Trainingsmatrix (Toleranz 10⁻⁹, gemessen 10⁻¹⁵); Modellspalten = `A_ZB_SPALTEN` |
| `test_merkmalsvektor_wirft_bei_fehlender_spalte` | kein stilles Auffüllen bei Schema-Abweichung |
| `test_heartbeat_filter_beliebige_phase` | Statustakt wird ab dem zweiten Vorkommen bei beliebiger Phase erkannt; echte Ereignisse nicht gefiltert |
| übrige 9 Tests | Datens-/Pipelinehygiene, auf der der Live-Pfad aufsetzt: GEN nie im Training (inkl. Modell-Metadatum), verbotene Spalten, Fenstergrenzen, Negativfenster-Disjunktheit, Zeitschnitt, Rohdaten-Vollständigkeit u. a. |

**Nur experimentell/manuell geprüft** (nicht automatisiert): das
SSH-/tshark-Streaming selbst (ein erfolgreicher Live-Lauf + Replay der
Feldzeilen über stdin), das Verhalten bei Verbindungsabbruch, Langzeit-
Stabilität des Live-Prozesses, `--echtzeit`-Replay.

## 8. Replay-Modus

Der Tracker akzeptiert drei Eingabeformen (`frames_aus()`):
1. `-` = stdin-Feldzeilen (Live-Betrieb; eine Zeile je Frame, 5 Felder,
   komma-getrennt, ohne Kopfzeile — exakt das tshark-Ausgabeformat),
2. eine **prepared-CSV** aus `pipeline_output/prepared/zigbee/…`
   (Kopfzeile wird erkannt; Frames werden nach Zeit sortiert),
3. eine Feldzeilen-Datei (gespeicherter Live-Strom).

Replay dient drei Zwecken: (a) *Verifikation* — dieselbe Aufnahme muss im
Tracker dieselben Ereignisse liefern wie das Batch-Werkzeug (so wurde der
Retransmission-Fix am Live-pcap nachgewiesen: vorher 5, nachher 4 Ereignisse);
(b) *Regression* — jede Codeänderung ist gegen archivierte Aufnahmen prüfbar;
(c) *Demonstration* — `--echtzeit` spielt die Zeitstempel-Abstände nach
(Pausen > 30 s werden übersprungen), sodass der zeitliche Ablauf inkl.
~35-s-Verzögerung erlebbar ist. Unterschied zum echten Live-Betrieb: Replay
verarbeitet standardmäßig so schnell wie möglich und deterministisch aus
Datei; ansonsten ist der Codepfad identisch (gleiche Klasse, gleiche Regeln).

## 9. Echter Live-Betrieb (aktuelles Setup)

**Umgebung (verifiziert durch den Lauf vom 18.09.):** Laptop Windows, Repo
`C:\Users\selin\OneDrive\masterarbeit\00-doku-oder-so\MA-script\02_BL_events`;
Raspberry Pi Benutzer `raspi`, erreichbar als `raspi@192.168.0.107` (wlan0;
eth0 = 192.168.4.1 ist das Smart-Home-Subnetz); nRF52840 an `/dev/ttyACM0`
(„nRF Sniffer for 802.15.4").

**Tatsächlich verwendeter, funktionierender Befehl** (aus dem Live-Lauf):

```bash
ssh raspi@192.168.0.107 "tshark -i /dev/ttyACM0 -w - | tee /home/raspi/capture/LIVE_ZIGBEE.pcapng | tshark -r - -l -T fields -E separator=, -e frame.time_epoch -e frame.len -e wpan.src16 -e wpan.frame_type -e zbee.sec.counter" | python models/live_tracker.py - --log pipeline_output/evaluation/live_log.jsonl
```

Dabei entsteht: (a) die vollständige Rohsicherung als pcapng auf dem Pi
(`tee`-Verzweigung, weil der serielle Port nur einen Leser verträgt), (b) der
5-Felder-Zeilenstrom über SSH an den Tracker, (c) optional das
JSONL-Protokoll für die spätere Benotung.

**Dokumentierte Inkonsistenzen zwischen Code-Beispielen und realem Setup**
(Beispiele sind funktional äquivalent, aber wörtlich veraltet):
- Docstring von `live_tracker.py` und `README.md` nennen `dumpcap -i
  nrf802154` und `ssh pi@192.168.4.1`; real verwendet werden `tshark -i
  /dev/ttyACM0` und `raspi@192.168.0.107` (192.168.4.1 ist die
  eth0-Adresse des Pi im Smart-Home-Subnetz, nicht der SSH-Zugang vom
  Laptop im Heimnetz).
- Beispieldateiname `LIVE_ZIGBEE.pcap` vs. real `LIVE_ZIGBEE.pcapng`
  (tshark `-w -` schreibt pcapng); für die Auswertung irrelevant.
- Die `SyntaxWarning`-Zeilen des Extcap-Skripts (`nrf802154_sniffer.py`)
  erscheinen auf stderr und haben keine Datenwirkung.
- `live_files/LIVE_ZIGBEE.pcapng` und `live_log.jsonl` sind derzeit nicht
  im Git erfasst (untracked) — der pcap-Beleg des v2-Befunds sollte für die
  Nachvollziehbarkeit archiviert werden. *(Stand 18.09., bewusst offen.)*

**Voraussetzungen:** Pi: Wireshark/tshark mit nRF-Extcap (vorhanden),
NTP-Zeitsync (für die spätere Zuordnung zur Ground Truth), Platz auf der
SD-Karte. Laptop: Python-Umgebung gemäß `requirements.txt` (scikit-learn
1.9.0 — joblib-Modelle sind versionsgebunden), Repo auf Stand
`freeze-angreifer-v2` (`git describe --tags`).

## 10. Reproduzierbarer Ablauf

| Schritt | Befehl / Handlung | Status |
|---|---|---|
| 1. Voraussetzungen prüfen | Laptop: `git describe --tags` → `freeze-angreifer-v2…`; `python tests/test_invarianten.py` → 14/14 | ✅ verifiziert |
| 2. Sniffer prüfen | Pi: `tshark -D` listet `/dev/ttyACM0 (nRF Sniffer for 802.15.4)`; kurzer Test-Capture | ✅ verifiziert |
| 3. Replay testen | `python models/live_tracker.py pipeline_output/prepared/zigbee/E-W-B/run01/E-W-B_run01_ZIGBEE.csv` → 10 Ereignisse, 0 Statustakte | ✅ verifiziert |
| 4./5. Live-Stream + Capture | den SSH-Befehl aus §9 starten (Sicherung läuft via `tee` automatisch mit) | ✅ verifiziert (Lauf 18.09.) |
| 6. Tracker starten | ist Teil desselben Befehls (`… \| python models/live_tracker.py - --log …`) | ✅ verifiziert |
| 7. Ereignis auslösen | Fenster/Bewegung/Erschütterung am Testbed; „Aktivität erkannt" erscheint sofort, Klasse nach ~35 s | ✅ verifiziert (4/4 Ereignisse der Session korrekt detektiert) |
| 8. Ausgabe und Log prüfen | Konsole + `live_log.jsonl` (eine JSON-Zeile je Meldung: aktivitaet/ereignis/statustakt mit Epoch) | ✅ verifiziert |
| 9. Gegen Ground Truth evaluieren | Long-Poll parallel mitschreiben (Config B), pcap nach `dataset/` überführen, Pipeline + `e2e_angreifer_eval` bzw. Abgleich `live_log.jsonl` ↔ API-Meldungen | ⬜ **noch zu verifizieren** — geplanter finaler E-FINAL-Lauf; der Lauf vom 18.09. hatte keine parallele Ground Truth und zählt als Entwicklungs-Beobachtung |
| zusätzlich offen | Langzeit-Livebetrieb (Stunden; Heartbeat-Lernphase, Verbindungsstabilität), Verhalten bei SSH-Abbruch | ⬜ noch zu verifizieren |

## 11. Grenzen und Annahmen

**Annahmen über System und Beobachtbarkeit:**
- Zigbee-Kanal (im Testbed 11) und Opfernetz sind gefunden; der Sniffer
  empfängt verlustarm (funkseitiger Verlust wird offline über
  Zählerlücken beziffert; Live-Robustheit gegen Verlust ist nicht gemessen).
- Die **52-Byte-Ereignislänge** und sämtliche Zeitkonstanten (Paar 3,8 s,
  induzierter Shock ≤ 3,25 s, Rückstellung 30,0–33,5 s, Basis-Polling
  7,50/15,02 s, 2-h-Statustakt) sind Firmware-Eigenschaften **dieses**
  Systems (Bosch SHC II, Software 10.35), gemessen am eigenen Testbed. Der
  Ansatz überträgt sich konzeptionell auf baugleiche Systeme, die Werte sind
  aber systemspezifisch.
- Adressen werden ausschließlich **relational** benutzt („gleicher Sender"),
  nie als gelernte Werte — belegt durch Code und Invarianz-Experiment
  (train B/D → test A/C ohne Leistungsabfall). Einzige wertbasierte Annahme
  wäre die spezifikationsfeste Koordinator-Adresse 0x0000; sie wird aktuell
  nicht einmal verwendet.

**Belegte bzw. nicht belegte Generalisierung:**
- Belegt: Config-Invarianz (App-/Client-Zustand des Opfers egal);
  Label-Unabhängigkeit der Fensterlage; Strom↔Batch-Gleichheit;
  End-to-End auf 31 Entwicklungs-Runs (LORO): P 0,986 / R 0,995.
- Nicht belegt: Übertragung auf ein **anderes Geräteexemplar/anderes
  Testbed** (Training und „Opfer" sind dasselbe physische System);
  Verhalten unter **natürlichen** Nutzungsmustern (alle Aufnahmen
  skriptgesteuert); der finale Nachweis auf einer nie gesehenen Aufnahme
  steht aus (E-FINAL).

**Bekannte Fehlerquellen im Live-Betrieb (alle beobachtet oder gemessen):**
- ~35 s Entscheidungsverzug, plus bis ~10 s bei Funkstille.
- Eine Fehldetektion je Strombeginn (erstes 2-h-Statusframe, Phase noch
  unbekannt); danach 5/5 bzw. 11/12 gefiltert (Replays der Langzeit-Baselines).
- Spontane einzelne 52-B-Frames des Kontaktknotens außerhalb des 2-h-Rasters
  (3 Fälle in 8,8 h Entwicklungsdaten + 0,3/h-Größenordnung) — echte
  Systemframes, als Ereignis nicht widerlegbar.
- Dichte-Grenze: Frames eines späteren Ereignisses im Fenster eines früheren
  können dessen *Typaussage* kippen (Live-Beleg 18.09.); zwei Zustandswechsel
  desselben Knotens ≤ 4,5 s sind nicht trennbar; ein echtes Ereignis exakt im
  offenen Rückstellband (28–38,5 s nach Onset) wird als Rückstellung gelesen
  (1/212 in der Evaluation).
- Verspätete Rückstellungen nach maskierten Re-Triggern können als Ereignis
  erscheinen (Kandidat der Fehldetektionsklasse; per Ground Truth im
  E-FINAL-Lauf quantifizierbar).

**Aussagen, die derzeit NICHT zulässig sind:** Erkennungsraten auf fremden
Installationen oder anderen Geräteexemplaren; „fehlalarmfrei" (gemessen sind
0,34 Fehldetektionen/h auf Ereignis-Runs bzw. 1 je Strombeginn auf
Baselines); Leistungszahlen unter natürlicher Ereignisdichte, solange der
E-FINAL-/Natural-Usage-Nachweis fehlt.

---

## Zuordnung zu den Thesis-Kapiteln

| Dokumentierter Aspekt | passendes Thesis-Kapitel |
|---|---|
| Ziel/Abgrenzung des Live-Trackings (§1) | 7 Entwicklung — Online-Anwendung auf kontinuierlichem Verkehr (Einleitung des Unterkapitels) |
| Gesamtarchitektur, Pi/Streaming/Auswertungsrechner (§2, §9) | 2 Testumgebung und Netzwerkarchitektur (Erweiterung um den Live-Aufbau) + 7 Online-Anwendung |
| beobachtete Felder, Metadaten-Only-Nachweis (§5) | 4 Datenerfassung / 7 gemeinsame Grundlage; Leakage-Argument auch 9 Diskussion (Validität) |
| Kandidatenregel, Zustände, Konstanten (§4) | 7 Ereigniskandidaten und Ankerbildung + 7 Segmentierung |
| Trennung Segmentierung ↔ Klassifikationsfenster (§4) | 7 Segmentierung (Designentscheidung) sowie 5 Randbedingungen der Klassifikationsfenster (Verweis) |
| Merkmalsbildung, Modell, Schema-Prüfungen, Latenz (§5) | 7 Online-Merkmalsbildung und Klassifikation |
| Baseline-40s vs. Kandidaten-Segmentierung, Ablation (§6 Nr. 3) | 8 Evaluation — End-to-End im kontinuierlichen Verkehr + Segmentierung |
| ereignisbasierte Bewertungsmethodik (match/verschmolzen/verpasst, Episoden) | 8 Evaluation — ereignisbasierte Bewertungsmethodik |
| Fehldetektionen, Statustakt, Entscheidungsverzug (§5, §11) | 8 Evaluation — Fehlalarme und Entscheidungsverzögerung |
| Heartbeat-Fix, Retransmission-Fix, Live-Befunde (§6 Nr. 1, 5, 6) | 8 Evaluation (Live-Befunde) + 9 Diskussion (Grenzen, Methodenreflexion); der Retransmission-Fall auch 6 Verkehrsanalyse (Retransmissions) |
| Tests/Invarianten, Strom↔Batch-Äquivalenz (§7) | 7 Entwicklung (Qualitätssicherung) bzw. 1 Forschungsdesign (Reproduzierbarkeit) |
| Replay-Modus (§8) | 7 Online-Anwendung (Verifikationswerkzeug); ggf. Anhang |
| reproduzierbarer Ablauf (§10) | Anhang (Betriebsanleitung); Schritt 9 gehört zu 8 Evaluation (geplanter E-FINAL-Lauf) |
| Grenzen und Annahmen (§11) | 9 Diskussion — Limitationen, Validität, Übertragbarkeit |
