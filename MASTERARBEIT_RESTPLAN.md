# MASTERARBEIT_RESTPLAN – Thesis-Restarbeit, E1/E7-Readiness, G1/G2-Minimalplan, nächste Aufgaben (Stand 21.10.2026)

Zweck: Was fehlt noch bis zur Abgabe (23.11.2026), was ist technisch bereit, was blockiert, und in welcher Reihenfolge. Nichts hiervon ist implementiert oder gestartet; alle Aufnahmen und Codeänderungen warten auf Freigabe. Grundlage: `MASTERARBEIT_PIPELINE_VERSTEHEN.md`, `MASTERARBEIT_FF_NACHWEISE.md`, `03_IDS/docs/AUFNAHMEPLAN_E1_E7.md`, ChatGPT-Bericht vom 21.10. (Abschnitt G „Priorisierter Minimalplan“).

---

## A. Ausgangslage in drei Sätzen

FF1 ist eingefroren, vollständig ausgewertet und mit Holdout und Stresstest klein bestätigt; offen ist nur der Thesis-Text. FF2 ist spezifiziert (v1), auf E0 ausgewertet und als Null-Ergebnis dokumentiert; der unabhängige Nachweis (E1, E7) fehlt. Die Thesis hat Einleitung, Stand der Forschung, Versuchsaufbau und Aufbereitung weitgehend fertig; Entwicklung, Evaluation, Diskussion und Fazit sind Platzhalter oder beschreiben die Vorgängerpipeline.

---

## B. Ausstehende Thesis-Arbeit je Kapitel

| Prio | Kapitel (Datei) | Ist | Zu tun | Quelle im Repo |
|---|---|---|---|---|
| 1 | Entwicklung von Ereigniserkennung und IDS (`05_resultate.tex`) | Platzhalter, veraltet | Neu schreiben: Problem A (Fenster, Merkmale, Modelle, Falten), Problem B (Kandidat, R1, Klassifikation, B1_trigger), A3-Regeltabelle, Fusion; FF2-Methode (Architektur, Indikatoren, Entscheider, Referenzmatrix). Alte IDS-Regeln nur als Abgrenzung | `MASTERARBEIT_PIPELINE_VERSTEHEN.md` Abschn. 2, 5, 8; `DOKU_FF2.md` B/C; `docs/problem_a_freeze.md`, `problem_b_freeze.md`, `SPEZIFIKATION_v1.md` |
| 1 | Evaluation (`05c_evaluation.tex`) | Platzhalter, 4 Abschnitte veraltet | Neu: Evaluationsdesign (Cross-Run, Holdout, Nenner), FF1-Ergebnisse (Stufen, Positionen, Strata, Sensitivität, GEN/COMBI), FF2-Ergebnisse (E0-Zellen, Fehlerbilanz, Indikatoren), nach Aufnahme E1/E7 | `evaluation/ff1/*.csv`, `fusion_a1a3/`, `a3/`, `dedup/`, GEN/COMBI, `03_IDS/output/thesis/*.tex` |
| 2 | Analyse des Netzwerkverkehrs (`04_implementierung.tex`) | Sensorereignisse leer | Primärsignatur, Folgeverkehr, Episoden, A2 nur mit App, On-Demand | `analysis_new/events/`, `ff1_primaersignatur.csv`, `ff1_positionen.csv` |
| 2 | Diskussion (`06_diskussion.tex`), Fazit (`07_zusammenfassung.tex`) | Platzhalter | Beantwortung je FF, Geltungsgrenzen (Design-Leakage, Konfundierung, eine Installation, Beobachter = Empfänger, n klein), Einordnung nach Literaturbericht | `MASTERARBEIT_FF_NACHWEISE.md` Abschn. 2–4 |
| 3 | Grundlagen (`02_grundlagen.tex`) | Long Polling, ZCL/IAS, TLS, IDS, ML Platzhalter | kurze Abschnitte, nur was Methode und Ergebnisse brauchen | Bosch Best Practice; `build_zigbee_ground_truth.py` |
| 3 | Daten/Aufbereitung (`03_Daten.tex`, `03b_aufbereitung.tex`) | ausgearbeitet | Widersprüche beheben (Client = curl-Skript, Abonnementdauer, Statusreports ohne Zustellung, Entwicklungssatz 43, Holdout-Protokoll) | `THESIS_ABGLEICH_KAP45.md`, `holdout_protokoll.md` |
| 3 | Einleitung, Stand der Forschung | ausgearbeitet | „Inkonsistenz“ definieren; Positionierung und Bib-Korrekturen aus dem Literaturbericht; Excel K1–K22 | ChatGPT-Bericht 21.10. |
| 4 | Anhang (`08_appendix.tex`) | LSTM veraltet | entfernen oder als Vorarbeit kennzeichnen; `zahlen.tex`-Altblock prüfen | `make_thesis_numbers.py --alte-behalten` |

Keine Thesis-Datei wird ohne ausdrückliche Anweisung geändert.

---

## C. E1/E7-Readiness (nur Prüfung, nichts gestartet)

Bezug: `03_IDS/docs/AUFNAHMEPLAN_E1_E7.md` (Hypothesen H1-a…d, H7-a…e, Ablauf, Ausschlusskriterien). Bewertung je Punkt: **bereit** · **zu prüfen** (vor der Aufnahme am Pi oder im Code verifizieren) · **Blocker** (ohne Entscheidung/Code nicht auswertbar).

| Nr | Punkt | Befund | Bewertung |
|---|---|---|---|
| R1 | Ground-Truth-Zuordnung für neue Runs | Die Prepare-Pipeline findet neue Runs automatisch über Globs (`dataset/*/*/*/labels.csv`, `longpoll_events*.jsonl`, extrahierte CSV). Labels per Tastendruck wie `capture_event_final.sh`; Zigbee-Referenz nur mit Profil `zigbee_gt`; Ankertabelle entsteht in `eval_holdout.ankertabelle` ohne `analyze_events.py` | bereit, mit R3 |
| R2 | Auswertungspfad für Runs außerhalb des Entwicklungssatzes | `03_IDS/ids/eingaben.py` liest A1-Alerts aus `dedup/meldungen.csv` und A3-Kandidaten aus `a3/kandidaten_roh.csv`; beide existieren nur für Entwicklungsruns (faltenbasiert). Für E1/E7 liefert `eval_holdout.werte_aus(bedingungen, mit_baselines, manifest, aus_dir)` mit `lade(bedingungen, konfiguration, mit_baselines)` den kompletten Strom (finale A1-Artefakte, A3 mit Bezug aller Baselines, Tabelle primary, Fusion, Referenz) für beliebige Bedingungen; nur `main()` ist auf `E-W-B-GEN` festgelegt, `eval_combi.py` nutzt den Import bereits | **kein harter Blocker**, aber Skript `03_IDS/scripts/run_e1e7.py` fehlt (importiert `eval_holdout`, übersetzt `a1_roots.csv`/`a3_kandidaten.csv` in die Eingabeform von `eingaben.py`) |
| R3 | Neue Bedingungen in der eingefrorenen FF1-Prüfkette | Mehrere Prüfungen setzen genau 43 Entwicklungsruns + GEN + COMBI voraus: `analyze_events.py` bricht bei unbekannter Bedingung ab; `helper_clock_drift.py` (`N_ENTWICKLUNG_SOLL = 43`); `build_zigbee_ground_truth.ABNAHME_AUSSCHLUSS` (Abnahme gegen API würde in E7 Abweichungen melden, weil Zustellungen fehlen); `tests/test_invarianten.py` (`NICHT_IM_ENTWICKLUNGSSATZ`); `make_thesis_numbers.HOLDOUT`. Legt man E1-/E7-Runs unter `dataset/events/` ab, müssen die Bedingungsnamen in diese Ausschlusslisten, sonst schlagen QC und Tests fehl | **Blocker (Entscheidung):** Option a) Bedingungen `E1-B`, `E7-B` in die Ausschlusslisten eintragen (kleine, dokumentierte Edits in eingefrorenen Prüfskripten; FF1-Ergebnisse bleiben unverändert); Option b) eigener Datenwurzelpfad für 03_IDS mit Kopie des Prepare-Pfads (kein Edit an FF1, aber mehr Code). Empfehlung: a), vor der Aufnahme mit Testlauf |
| R4 | Zeitstempel und Zeitbasis | eth0, Client-Log, Labels, `pilot_timeline.csv` auf Pi-Systemzeit; Zigbee auf Sniffer-Uhr ab erstem Frame (−165 ppm → ≤ 0,25 s je 25 min). E7-Vorlauf 24 h ohne Capture; Capture startet bei T0 + 23 h 45 min, Sniffer-Uhr startet dann neu | bereit; NTP-Status des Pi vorher dokumentieren |
| R5 | Trennung Funkereignis / Client-Zustellung | Referenzschicht trennt bereits: `zigbee_events` (Funk), `api_events` (Zustellung, `ref_zustellung`), Client-Log je Zyklus (`ref_pfad`). Im Verfall fehlt die Zustellung → `ref_zustellung = nein`, `ref_pfad = unzuverlaessig` → IDS0-Alarm `begruendet`. **Aber:** IDS1 `nicht_entscheidbar` wird dann als `enthaltung_korrekt` bewertet (`referenz.kategorie`, `FF2_EVALUATIONSPROTOKOLL.md` §7), nicht als „übersehen durch Enthaltung“, wie H7-c im Aufnahmeplan annimmt | **Blocker (Definition K-1):** vor E7 festlegen, wie Enthaltung bei bestätigter Nichtzustellung zählt. Vorschlag ohne Spezifikationsänderung: Kategorie beibehalten und zusätzlich die Kennzahl `enthaltung_bei_nichtzustellung` (nicht_entscheidbar ∧ sensormeldung ja ∧ zustellung nein) aus den gespeicherten Referenzspalten berichten |
| R6 | Nachlieferung nach Re-Subscribe | Aufnahmeplan sieht `nachgeliefert` vor (Zustellung nach Erneuerung, nicht im Fenster); `referenz.py` kennt nur `verspaetet` bis +60 s | zu ergänzen im Auswerteskript (keine Änderung an v1-Kategorien; eigene Spalte aus `api_events` nach dem Re-Subscribe-Zeitpunkt der Zeitlinie) |
| R7 | Abonnementerneuerung und Subscribe-Zeitpunkt | `start_longpoll.sh` erneuert nie (ein `RE/subscribe`, Schleife `RE/longPoll`); die Subscription-ID wird nur auf stdout ausgegeben („Subscription ID: …“), ohne Zeitstempel und nicht in `longpoll_events*.jsonl`; der Subscribe-Zeitpunkt ist nur über den ersten Zyklus im Log (`received_epoch`, wenige Sekunden später) rekonstruierbar. `set -euo pipefail`: ein Transportfehler beendet den Client (dann E1 statt E7 → Ausschluss) | zu prüfen: Wrapper nach Freigabe unter `03_IDS/scripts/pi/` (stdout mit Zeitstempel in Prozess-Log schreiben), Client selbst unverändert |
| R8 | Zeitlinie der Störung | E1: `capture_pilot.sh P-CLIENT-B <run> [term\|kill]` schreibt `pilot_timeline.csv` (Phase, Aktion `client_stop_requested/completed`, `client_restart_requested/ready`, Epoche). E7: kein Skript; Ablauf (Capture-Start, Re-Subscribe) braucht dieselbe Zeitlinie | E1 bereit; E7-Skript nach Freigabe als Kopie der `capture_event_final.sh`-Logik mit `log_timeline` |
| R9 | Spezifikation unverändert | `konfig.SPEZIFIKATION_VERSION = "v1 (2026-10-19)"`, Konstanten und SHA-256 der Eingaben im `manifest.json`; `test_ids.py` prüft Reproduzierbarkeit | bereit; `run_e1e7.py` muss dasselbe Manifest-Schema schreiben |
| R10 | Kennzahlen vorab festgelegt | `FF2_EVALUATIONSPROTOKOLL.md` §7 und ChatGPT-Bericht „Vorab festzulegende Kennzahlen“: getrennte Nenner (Sensormeldungen, Entscheidungen, Zeit), unbegründete Alarme/h, begründete Alarme bei bestätigter Nichtzustellung, übersehen / durch Enthaltung, Enthaltungsanteil, unbegründete Enthaltung, Indikatorlatenz (letzter Aufbau → `inaktiv`, erster Aufbau → `aktiv`), Phasenzuordnung über Zeitlinie | bereit, mit R5 |
| R11 | Pi-Ist-Stand | seit September unbekannt (Firmware, Netzkonfiguration, tshark, NTP) | zu prüfen vor jeder Aufnahme (Aufnahmeplan Abschn. 0), nur lesend |
| R12 | Fallzahl | E1: 2–3 Läufe (TERM, TERM, KILL); E7: 2 Läufe (zwei Tage) | Entscheidung Selina |

**Stand nach Arbeitspaket 1 (21.10.2026, Freigabe R3 Option A und K-1):**
- R2 erledigt: `03_IDS/scripts/run_e7.py` wertet die Bedingung `E-V-B` über `eval_holdout.werte_aus` aus (Readiness-Prüfung, vier Zellen, Phasen, `ref_subscription`, `befund`, `nachgeliefert`, Zusatzkennzahl, Hypothesenabgleich); Mechanik auf E-W-B gegen E0 verifiziert (Oracle × Detektor identisch).
- R3 erledigt (Option A): `utils/configs.E7_BEDINGUNGEN = {"E-V-B"}` in allen Ausschlusslisten (analyze_events, build_windows, helper_clock_drift, make_thesis_numbers, ff1_gemeinsam, extract_fields/helper, 03_IDS konfig) und Zigbee-Referenz für E7 (`build_eval_reference.ZIGBEE_REFERENZ`, `ABNAHME_AUSSCHLUSS`); Test `test_e7_bedingungen_ausgeschlossen`. Simulation mit einer Kopie eines Entwicklungsruns als `E-V-B/run01`: Stufen 0–3, Helper und Tests bestanden, danach entfernt und Byteidentität der Pipeline-Ausgaben geprüft.
- R5/K-1 erledigt: Zusatzkennzahl `enthaltung_bei_nichtzustellung` (`ids/e7.py`), v1-Kategorien unverändert; Nenner in `AUFNAHMEPLAN_E1_E7.md` 2.2.
- R6 erledigt: `nachgeliefert` getrennt von der Zustellung (nach `client_restart_ready`, ohne eigenen Funkframe).
- R7 erledigt: `scripts/pi/e7_start_client.sh` protokolliert stdout des unveränderten Clients mit Zeitstempel (Subscription ID, `CLIENT_EXIT`), `e7_resubscribe.sh` die Erneuerung.
- R8 erledigt: `scripts/pi/capture_e7.sh` schreibt `e7_timeline.csv` (Phasen, Verfall aus dem Client-Log, Stopp/Neustart) und `labels.csv`.
- R9 erledigt: `output/e7/manifest.json` mit denselben Konstanten wie E0, SHA-256 der Artefakte, des Holdout-Manifests, der Hypothesen und der Rohdateien.
- R10 erledigt: Hypothesen und Kennzahlen eingefroren (`docs/e7_hypothesen.csv`, Aufnahmeplan 2.1–2.2).
- Nebenwirkung, dokumentiert: Nach dem Prepare-Lauf mit E7-Daten ändern sich die Eingabehashes von `api_events.csv` und `run_index.csv` im E0-Manifest; `run_e0_ff23.py` einmal erneut ausführen (CSV-Ausgaben bleiben byteidentisch, geprüft in der Simulation).
- Korrekturen 22.10. (Gegenprüfung ChatGPT, bestätigt): Erneuerung gilt nur mit Subscription ID im erneuerten Prozessprotokoll (`client_restart_ready`, sonst `client_restart_failed` und Phase `erneuerung_unbestaetigt`); Stopp gilt nur ohne laufenden Clientprozess (`client_stop_completed`, sonst `client_stop_failed` und Abbruch der Erneuerung); Nichtzustellung zählt im K-1-Nenner nur bei verlässlichem Client-Log (`log_verlaesslich`, `nichtzustellung_bestaetigt`); Phasenbeleg je Ereignis (`ref_subscription_beleg`), Phasenrand getrennt; Referenzbilanz Labels → Zigbee → Anker → Roots → Alerts → Entscheidungen je Phase (`e7_referenzbilanz.csv`, Grundlage für G2); Nachlieferung nur als `potenziell_nachgeliefert`; Probeordner `E-V-B-PROBE` (ausgeschlossen, nie ausgewertet); Probelauf mit Kopie eines Entwicklungsruns vollständig durchlaufen (Readiness 13/13, Tests 59/14/6/8), entfernt, Ausgaben byteidentisch.
- R11 erledigt (21.10.): Pi-Ist-Stand `03_IDS/docs/pi_iststand_20261021_1653.txt`; Probelauf der Pi-Skripte an der Hardware (`E-V-B-PROBE/run01`) durchlaufen und ausgewertet (Readiness 12/13, nur Verfall übersprungen; Hypothesen 36/36). Dabei behoben: Client-Marken nicht mehr in `labels.csv`; `api_run_gt.csv` eine Zeile je Run bei mehreren Client-Logs; `CLIENT_EXIT` auch bei SIGTERM; Indikatorlatenz je Phase; `--probelauf`.
- E7-Lauf 1 gestartet am 21.10.2026, 17:53:44 (Client); Aufnahme ab 22.10. ≈ 17:39; Checkliste nach der Aufnahme in `03_IDS/docs/AUFNAHMEPLAN_E1_E7.md` 2.7. Lauf 2 nur nach Freigabe; E1 zurückgestellt (Stopp/Neustart-Phase in E7 wird mit ausgewertet, ersetzt E1 nicht).
- **G2 erledigt (21.10.):** `03_IDS/scripts/g2_abdeckung.py` → `output/g2/`, `tab_g2_kette.tex`, `tab_g2_vierfelder.tex`; Befund in `DOKU_FF2.md` E.5. **G1 auf E0 erledigt (21.10.):** `scripts/g1_pfadbaseline.py` → `output/g1/`, `tab_g1_pfadmonitor.tex`; E7-Phasen werden nach Lauf 1 automatisch ergänzt (`g1_e7_phasen.csv`). Revision 21.10. (Prüfung der vier Dateien): Vierfelder mit einheitlicher Definition A3+ (tabellenbekannt im Ankerfenster, unknown nie A3+; Zahlen unverändert), G1 als Ablationsvergleich (gleiche Indikatoren wie IDS1), Ursache `syn_burst_koinzident_zustellungen` statt „Zustellburst“, Fehlercode −32001 verpflichtend für `verfall_*`, IDS0/IDS1 getrennt, E7-Ereignisvergleich vorbereitet (`g1_e7_ereignisbezug.csv`); 15 Alarme = 14 A1-Fehlalarme + 1 A3-unknown am Ziel (nicht „sämtlich A1-Fehlalarme“). Tests `tests/test_g1g2.py` 7/7. Korrektur: Fehlauslösung E-W-B run01 = 3,1 s (nicht 21,3 s); `output/e0_indikatoren_zeitanteile.csv` veraltet.
- Ergebniskapitel FF2 vorbereitet: `MASTERARBEIT_FF_NACHWEISE.md` Abschnitt 7 (je Tabelle: Forschungsfrage, Ergebnisse, Ableitung, Testbed-Grenzen, offene Nachweise).

---

## D. G1 – Fairer Path-only-Vergleich (technischer Plan, nicht implementiert)

**Frage:** Was erkennt ein ereignisunabhängiger Pfadmonitor (nur die Indikatoren aus `zustand.py`) an Pfadstörungen, und was kann nur der ereignisbezogene Abgleich (IDS0/IDS1) zusätzlich sagen? Beide Aufgaben werden getrennt berichtet; kein Gleichstand wird konstruiert, keine Regel wird nach E1/E7 geändert.

**Eingaben:** `prepared/{eth,zigbee}` je Run (E0, später E1/E7), `pilot_timeline.csv` (Phasen; E0 hat eine Phase „normal“), `e0_entscheidungen.csv` (bzw. E1/E7-Entscheidungen), Client-Log (Referenz der Pfadverfügbarkeit, nur zur Bewertung).

**Verfahren:**
1. Aus `Zustand` den stückweise konstanten Zustandsverlauf je Run ableiten (Stützstellen: Paketzeiten und ihre Ablaufzeitpunkte, wie in `_zeitanteil`; neue Funktion `intervalle(von, bis)` → Liste (t_von, t_bis, a3_pfad, eth0_still, a2_luecke)).
2. Phasen aus der Zeitlinie (E1: vor / Stopp / nach Neustart; E7: gültig / Verfall / erneuert; E0: normal; Startphase bis 40 s nach Gültigkeitsbeginn immer getrennt).
3. Je Phase: Zeitanteil je Zustand, Zahl und Dauer der Episoden ≠ aktiv, Latenz Störungsbeginn → erster Zustand ≠ aktiv und Störungsende → `aktiv`, irrtümliche Episoden außerhalb der Störphase (Fehlauslösungen, z. B. SYN-Burst koinzident mit Zustellungen), erkennbare Ursache offline klassifiziert (Fehlerschleife: Antwortgröße/Takt 1,33 s; Stopp: FIN/RST-Muster; Stille).
4. Ereignisbezug getrennt: je Sensormeldung in einer Störphase die Aussage des Pfadmonitors („Pfad gestört seit t“) neben IDS0 und IDS1 getrennt („Meldung X ohne tabellenbekannte A3-Signatur“, Empfangsreferenz separat); Tabelle, welche Meldungen nur der Abgleich zuordnen kann und welche er nicht zuordnen kann (Enthaltung).

**Ausgaben:** `03_IDS/output/g1_pfadstatus_intervalle.csv`, `g1_pfadstatus_phasen.csv`, `g1_ereignisbezug.csv`, `thesis/tab_g1.tex`. **Kennzahlen:** Zeitanteile, Episoden, Latenz (Median, max), Fehlauslösungen je Stunde (E0-Nenner 31,06 h), Treffer je Störphase. **Tests:** E0-Zeitanteile gleich `e0_indikatoren_zeitanteile.csv`; Determinismus; keine Änderung an `zustand.py`-Konstanten. **Aufwand:** 6–8 h; auf E0 sofort möglich, Störphasen erst mit E1/E7.

---

## E. G2 – Bidirektionale Abdeckungsdiagnose (technischer Plan, nicht implementiert)

**Frage:** Auf denselben Runs: Welche referenzierten Sensormeldungen haben A1-Alert und A3-Nachweis, nur eines davon, oder keines, und woran liegt das fehlende Glied jeweils? A3-ohne-A1 wird nie als Alarm gewertet; ohne referenzierbares Ereignis heißt die Kategorie „ungeklärt“.

**Eingaben (alle vorhanden):** `events_anker.csv` (R: 117 Ziele mit sicherem Anker, Folgen, Rückstellungen, `api_ns`), `dedup/meldungen.csv` (A1-Roots mit `gemeldet`/`unterdrueckt`, `gt_primaer_id`), `kandidaten_gt.csv` (alle 52-B-Kandidaten inkl. immediate_followup), `a3/kandidaten_roh.csv` + Tabelle (A3-Detektor), `api_events.csv` (Zustellung), `zigbee_counter_gaps.csv` (Funkverlust), `e0_entscheidungen.csv` (Paarung A1↔A3, bereits berechnet).

**Verfahren:**
1. Zuordnungen: R↔A1 über Anker = Kandidatenframe (`gt_primaer_id`); R↔A3 im Fenster [−0,5; +1,5] s um den Anker, eins zu eins, nächster Eintrag; A1↔A3 aus `e0_entscheidungen.csv` (Classifier LR × Detektor) übernehmen.
2. Vier disjunkte Mengen über die 117 Sensormeldungen: (a) A1+ A3+, (b) A1+ A3−, (c) A3+ A1−, (d) A1− A3−. Zusätzlich außerhalb von R: A1+ ohne R (Statusreport, Rückstellung, sonstige), A3+ ohne R (Rückstellung, unknown, Systemmeldung, 1785 B), A3+ A1− ohne R = ungeklärt.
3. Zerlegung A1− (Priorität): kein Funkframe (API-Meldung ohne Zigbee-Frame oder Counter-Lücke), Kandidat vorhanden aber `immediate_followup` (R1), Vorhersage idle, durch B1_trigger unterdrückt, falsche Klasse (zählt als A1+, Konflikt getrennt). Zerlegung A3−: kein Kandidat (Generator; Zustellung laut `api_events` vorhanden?), Kandidat `unknown` (Nutzlast tabellenfremd, +781 B), außerhalb des Fensters (Versatz), E2-entfernt (nur in E2-Läufen).
4. Je Zelle (Oracle/Classifier × Oracle/Detektor) dieselbe Vierfeldertafel; Oracle×Oracle als Nullbaseline.

**Erwartete E0-Konsistenz (muss aufgehen):** (a)+(b)+(c)+(d) = 117; A1− = 2 (a1_fehlen) + unterdrückte/idle Ziele; A3− enthält den 1785-B-Fall; Klassenkonflikte 16 an Zielen bleiben in (a) mit Kennzeichen.

**Ausgaben:** `03_IDS/output/g2_abdeckung_mengen.csv` (eine Zeile je Sensormeldung mit Menge und Zerlegung), `g2_abdeckung_zusammenfassung.csv` (Vierfeldertafel je Zelle), `g2_ohne_referenz.csv`, `thesis/tab_g2.tex`, Abbildung Vierfelder. **Kennzahlen:** Anteile je Menge bezogen auf 117; Anteil A3+ ohne A1 bezogen auf referenzierte Meldungen; Zerlegung absolut. **Tests:** Disjunktheit und Summe 117; Konsistenz mit `e0_fehlerbilanz.csv` (a1_fehlen = 2, a3_nur_unknown = 1); Determinismus. **Aufwand:** 6–8 h, vollständig offline auf E0 möglich.

**V2 (Klassenkonsistenz) wird nicht geplant:** die Klassenkonflikte stehen bereits als Spalte in `e0_entscheidungen.csv` (29 LR); eine Analyse der Ursachen (Erkennungsfehler, induzierte Erschütterung, Rückstellung, Mehrfachmeldung) ist in G2 Schritt 3 enthalten; keine Modellierung der A3-Klassen.

---

## F. Priorisierte nächste Aufgaben

**Nächste drei (nach Freigabe):**
1. **G2 auf E0 implementieren** (`03_IDS/scripts/g2_abdeckung.py`, Tests, Tabelle): rein offline, kein Pi, beantwortet den zweitstärksten Gutachtereinwand und bereitet die E1/E7-Auswertung vor (dieselben Zuordnungen). 6–8 h.
2. **E1/E7-Readiness abschließen**: Entscheidung R3 (Ausschlusslisten) und K-1 (Enthaltung bei Nichtzustellung) treffen; `run_e1e7.py` als Trockenlauf auf E-W-B run01 (Entwicklungsrun, nur Mechanik) bauen; Pi-Ist-Stand dokumentieren; E7-Capture-Skript und Client-Wrapper unter `03_IDS/scripts/pi/` anlegen. 8–10 h. Danach Aufnahmen E7 (2 Tage) und E1 (2–3 Läufe) nach Aufnahmeplan.
3. **Thesis Kapitel 5/5c neu aufsetzen** (Methode FF1/FF2, Ergebnisse FF1 vollständig, FF2 E0): Kapitelstruktur nach `THESIS_ABGLEICH_KAP45.md`, Tabellen aus Abschnitt 6 der Nachweise; FF1-Tabellen als `.tex` erzeugen (Tabular-Writer wiederverwenden). 20–30 h Text.

**Danach:** G1 (nach E1/E7, Störphasen vorhanden); offene Phase-2-Analysen (Tabelle unten); Diskussion/Fazit; Grundlagen-Platzhalter; Bib-Korrekturen K1–K22; Commit der untracked Dateien (nur auf Anweisung).

**Offene explorative Phase-2-Analysen** (übernommen aus dem Plan vom 20.10.; Analysen 1 und 2 sind erledigt, `03_IDS/docs/PHASE2_ANALYSEN.md`). Alle nur lesend auf den 43 Entwicklungsruns, ohne GEN/COMBI, ohne neue Merkmale oder Modelle; Ergebnis je Analyse: Skript unter `ff1_auswertung/` oder `03_IDS/scripts/`, CSV, Befundnotiz in `PHASE2_ANALYSEN.md`, Eintrag in `MASTERARBEIT_FF_NACHWEISE.md` mit Status E (explorativ).

| Prio | Analyse | Frage | Daten | FF | Nutzen | Aufwand |
|---|---|---|---|---|---|---|
| 5 | Funkseitige Beobachtungslücken: alle 12 Counter-Sprünge, Koordinator-Waisen (43/49 B), Verlustdauer, Sniffer-Last/Uhrzeit, Zensierung am Aufnahmeende | Welche Verlustarten gibt es, wie lang, was ist passiv erkennbar? | Rohframes aller Runs, `zigbee_counter_gaps.csv` | FF2.1 | ersetzt oder begründet E4; Beobachtbarkeitsmatrix Funk | 3 h |
| 4 | Erschütterungszustand und Rückstelltiming über alle Episoden: Dauer bis NO_VIBRATION, Verlängerung durch Folge-Erschütterung, Lage zum B1-Fenster | Wie fest ist die 30-s-Rückstellung (gemessen 29,9999–33,52 s)? | `zigbee_events.csv`, `kandidaten_gt.csv` | FF1.1 | belegt die B1-Randlage physikalisch | 2 h |
| 3 | Ereignisabstände und Poll-Ketten über alle Klassen: `dt_voriger`, Kettenlänge je Report-Typ, Überlappungsfälle außerhalb der 5-s-Stufe | Welche Merkmalswerte entstehen nur durch das Versuchsraster? | `kandidaten_gt.csv`, Rohframes | FF1.1 | Grenze „Raster kodiert Erkennbarkeit“; Haltezeiten künftiger Aufnahmen | 3 h |
| 6 | A2-Verkehr ereignisweise (C/D): App-Abfragezyklus vs. Push, Blockgrößen | Ist A2 Push oder Poll? | `events_folgeverkehr.csv`, eth0 C/D | FF1.2 | Einordnung gegen Cloud-Signatur-Literatur (Rückfrage H-6) | 3 h |
| 7 | Drift je Run: Schranke je Run, Sensitivität der Paarung für ≤ 25 min | Reicht die feste Toleranz in jedem Run? | `qc/clock_drift/` | FF1.2, FF2 | Nachweis je Run statt pauschal | 1 h |
| 8 | Datenqualität/Abdeckung: Gültigkeitsfenster, Randverluste, Retransmissions je Tag, Firmware-Datum | Begünstigen Aufnahmebedingungen bestimmte Klassen (Konfiguration ↔ Monat)? | `run_index.csv`, `capture_meta.csv`, `api_events.csv` | alle | Tabelle Runs × Datum × Firmware × Konfiguration für Kap. 4 | 2 h |

**Entscheidungen, die nur Selina treffen kann:**
- R3: Option a (Ausschlusslisten in eingefrorenen Prüfskripten ergänzen) oder b (eigener Datenpfad).
- K-1: Bewertung der IDS1-Enthaltung bei bestätigter Nichtzustellung (Zusatzkennzahl vs. v2-Kategorie).
- Freigabe E7/E1 (Datum, Läufe, alter Client ohne Härtung), E4 ja/nein.
- Umgang mit den veralteten Abschnitten in `05_resultate.tex`/`05c_evaluation.tex` und den LSTM-Anhängen.

**Rückfragen an ChatGPT (ergänzend zu L-1…L-4 und H-1…H-7):**
- N-1: Ist „Enthaltung bei bestätigter Nichtzustellung“ in der Abstaining-Literatur (Pietraszek 2007, Bauer 2011) als Kosten der Enthaltung zu berichten, und welche Kennzahl ist üblich?
- N-2: Gibt es einen etablierten Begriff für periodische, ereignisfreie Statusberichte als Fehlalarmquelle metadatenbasierter Ereigniserkennung (für FF1.1/FF2.3)?
- N-3: Ist die Bewertung des Abonnementverfalls als „legitime Nichtzustellung“ (kein Angriff) in der Literatur zur Zustellgarantie lokaler APIs abgedeckt (vgl. L-1)?

---

## G. Nicht mehr tun (ChatGPT-Bericht Abschnitt G, bestätigt)

Kein neuer ML-Classifier; keine neuen Sensoren/Plattformen; keine allgemeine Fusion; keine zusätzliche Forschungsfrage; kein künstliches Angriffsszenario; keine Änderung eingefrorener IDS1-Schwellen auf Basis von E1/E7; keine Aussagen über kryptographische oder Controller-Integrität; E4 (Sniffer-Stopp) nur, falls FF2.1 mit natürlichen Lücken nicht auswertbar bleibt; GEN/COMBI nie erneut rechnen; V2 nur als Nebenprodukt von G2.
