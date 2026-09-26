# Audit der Datenverarbeitungs-, Feature- und Modellpipeline

Stand 17.09.2026. Vollständiges, unabhängiges Audit von Code, Daten und Dokumentation
in `02_BL_events/`. **Kein Code wurde verändert.**

**Methodik dieses Audits:** Alle 20 Pipeline-Skripte (~7.000 Zeilen) wurden vollständig
gelesen. Alle zentralen Kennzahlen wurden mit *eigenem, unabhängigem Code* (eigene
Leave-one-run-out-Implementierung, eigene Zählungen direkt aus `dataset/` bzw.
`prepared/`) nachgerechnet — nicht durch Wiederausführung der Projektskripte. Jede
Aussage unten trägt eine Herkunftsangabe:
- **[repro]** = von mir unabhängig nachgerechnet, Ergebnis genannt
- **[code]** = direkt aus dem Quelltext belegt (Datei:Zeile)
- **[artefakt]** = aus einer vorhandenen Pipeline-Ausgabe gelesen (nicht neu gerechnet)
- **[nicht prüfbar]** = mit vorhandenen Daten nicht unabhängig prüfbar

---

## A. Pipelineübersicht (rekonstruiert aus dem Code, nicht aus der Doku)

| # | Stufe | Skript | Input | Output | Zweck | Nachfolger |
|---|---|---|---|---|---|---|
| 0 | Datei-Metadaten | `extract_fields/extract_metadata.py` | `dataset/**/*.pcap(ng)` | `extracted/metadata/capture_meta.csv` | capinfos-Kennzahlen, SHA256 je Aufnahme | 1 (Sollwerte), QC |
| 1 | Paketextraktion | `extract_fields/extract_packets.py` | `dataset/**/*.pcap`, `capture_meta.csv` | `extracted/{eth,zigbee}/…/*.csv`, `extraction_manifest.csv` | tshark-Feldextraktion (Feldlisten in `utils/fields.py`) | 2a, 2b |
| 2a | Run-Index | `prepare/build_run_index.py` | `extracted/` | `prepared/run_index.csv` | Gültigkeitsfenster = Schnittmenge beider Kanäle, ns-genau | 2b, 3a–3d, 5a |
| 2b | Aufbereitung | `prepare/build_prepared_packets.py` | `extracted/`, `run_index.csv` | `prepared/{eth,zigbee}/…`, `prepare_manifest.csv` | sortieren, auf Fenster beschneiden, `epoch_ns/t_rel_s/iat_s`, Retransmissions markieren | 4a, 5b, Anker-/Online-Skripte |
| 3a | Ground Truth (Labels) | `prepare/build_ground_truth.py` | `dataset/*/labels.csv`, `run_index.csv` | `ground_truth/events.csv`, `run_gt.csv` | manuelle Handlungslabels prüfen und normieren | 3c, 3d, 5a |
| 3b | Ground Truth (API) | `prepare/build_api_ground_truth.py` | `dataset/*/longpoll*.jsonl` | `api_events.csv`, `api_run_gt.csv` | Systemmeldungen als zweite GT-Quelle | 3c |
| 3c | Bewertungsreferenz | `prepare/build_eval_reference.py` | `events.csv`, `api_events.csv` | `eval_events.csv` | Join beider Quellen; Episoden, Shock-Herkunft | 3d |
| 3d | Sperrintervalle | `prepare/build_busy_intervals.py` | `eval_events.csv`, `run_gt.csv`, `run_index.csv` | `busy_intervals.csv` | wo keine Negativfenster gezogen werden dürfen (−60 s/+150 s; A/C-Eventruns komplett) | 5a |
| 4a | Verkehrsanalyse | `analysis/analyze_traffic.py` | `prepared/`, Manifeste, `capture_meta.csv` | `analysis/traffic_volume.csv` | Volumen/Raten/Verlust je Run+Kanal, check_-Spalten | Thesis-Zahlen |
| 4b | Thesis-Zahlen | `analysis/make_thesis_numbers.py` | `ground_truth/`, Manifeste | `thesis/zahlen.tex` | LaTeX-Makros aller Kennzahlen | Thesis |
| 5a | Fensterliste | `features/build_windows.py` | `run_index`, `events.csv`, `busy_intervals` | `features/_windows/windows.csv` | Fenster [Label−5 s, Label+35 s]; Negativfenster kacheln freie Zeit | 5b |
| 5b | Merkmalsmatrix | `features/build_features.py` | `windows.csv`, `prepared/` | `_windows/window_features.csv` | ALLE Merkmale für ALLE Fenster, einmal gerechnet | 5c, Invarianz, 5-Klassen, finales Modell |
| 5c | Feature-Sets | `features/make_feature_set.py` | `window_features.csv` | `features/<Set>_v01/features.csv` + `manifest.json` | Spalten-/Zeilen-/Labelauswahl je Set; GEN-Ausschluss; Negativ-Deckelung/Zeitschnitt | 6 |
| 6 | Training/Evaluation | `models/train_eval.py` | Feature-Sets | `evaluation/metrics_v01.csv`, Konfusionen | RF (LORO, 5 Seeds) für A-Sets; IsolationForest für B-Sets | Thesis |
| 7a | Invarianz | `models/invarianz_experiment.py` | `window_features.csv` | Konsole | train B/D → test A/C | Thesis |
| 7b | Anker | `models/anker_validierung.py` | `prepared/`, `events.csv` | Konsole | Label- vs. 52-B-Frame-Anker (eigene Feature-Kopie!) | Thesis |
| 7c | 5-Klassen | `models/klassifikator_5klassen.py` | `window_features.csv` | Konsole + Konfusions-CSV | Variante B mit `none`-Klasse | Thesis |
| 8a | Finales Modell | `models/train_final_model.py` | `window_features.csv` | `models/event_classifier_A-ZB.joblib` | RF auf allen 212 Ereignisfenstern (ohne GEN) | 8b |
| 8b | Online-PoC | `models/online_klassifikator.py` | `prepared/…ZIGBEE.csv`, Modell, optional `labels.csv` | Konsole | 52-B-Detektion → Frame-Anker → Klassifikation (eigene Feature-Kopie!) | Thesis (GEN) |
| — | QC | `check_capture_meta.py` | `capture_meta.csv` | Konsole | Stichprobenprüfung Stufe 0 — **auf 38 Runs veraltet** | — |

**Abweichungen Doku ↔ Code:**
1. `IDS_Projekt_Anmerkungen.md` beschreibt eine **ältere, nicht mehr existierende
   Pipeline** (Stufen 1–8 mit `zigbee_enriched.csv`, `crosslayer_events.csv`,
   `ML_dataset_v4` …). Die aktuelle Codebasis entspricht der `Gesamtdokumentation.md`.
   Beim Schreiben der Thesis nur Letztere als Referenz verwenden; Zahlen aus
   `IDS_Projekt_Anmerkungen.md` (z. B. App-Takt 20,14 s, Cloud 300 s, Funkstille 9,58 s)
   sind teils überholt. **[code]**
2. `IDS_Entwurf.md` rechnet mit **35-s-Fenstern (2469/Tag)**; der Code verwendet
   **40 s (2160/Tag)** (`train_eval.py:48`). **[code]**
3. Kleinere veraltete Docstrings: „26 von 32 Runs" (`build_api_ground_truth.py:15`),
   „64 Paket-CSVs" (`build_prepared_packets.py:4`) — Ist-Stand 45 Runs / 90 Dateien.
4. Es gibt **keine IDS-Schicht-1-Implementierung** (Watchdog/Frame-Counter-Regeln) im
   Code — nur das Einklassenmodell in `train_eval.py`. Deckt sich mit Doku §19.

---

## B. Findings (priorisiert)

Prioritäten: **P0** Ergebnis/Aussage nicht haltbar · **P1** relevantes methodisches
Problem · **P2** Reproduzierbarkeit/Robustheit · **P3** Verbesserung.

### P0

| # | Ort | Problem | Warum problematisch | Auswirkung | Korrektur |
|---|---|---|---|---|---|
| P0-1 | `models/online_klassifikator.py:188–190` (`ist_status`) | **Der 2-h-Heartbeat-Filter ist wirkungslos.** Die Phase wird relativ zum *Dateianfang* gerechnet; der Heartbeat liegt aber an beliebiger Phase. **[repro]** An B-LONG/B-LONG-A erkennt der Filter **0 von 18** Heartbeats (Phasen 7053 s bzw. 6228 s statt < 5 s). | Die Aussage in `Live_Anwendung_Vorgehen.md` und Gesamtdoku §17 „Der 2-h-Statustakt wird herausgefiltert (sonst 12 Fehlalarme/Tag)" ist **falsch für die vorliegende Implementierung**. Im echten Langzeitbetrieb erzeugt der Online-Klassifikator ~12 Fehldetektionen/Tag. | GEN-Ergebnisse unberührt (GEN enthält keinen Heartbeat, 0 gefiltert **[repro]**). Aber der Satz darf so nicht in die Thesis. | Entweder (a) Filter korrekt implementieren: Phase aus beobachteten 52-B-Frames *lernen* (erste Beobachtung ohne Ereigniskontext setzt die Phase; wissenschaftlich sauber: „Angreifer braucht ≤ 2 h Beobachtung") oder (b) den Filter aus dem Code entfernen und die 12 Fehlalarme/Tag ehrlich als Grenze berichten. |
| P0-2 | Git-Repository (`04_anlernen_key/join_qr_key.md`, `04_anlernen_key/files/zigbee_anlernen.json`, Historie ab Commit `dc49fa9`) | **Zigbee-Schlüsselmaterial/Install-Code liegt getrackt im Repo und in der Git-Historie** (bekannt als offener Punkt 21, weiterhin offen). **[code/repro]** | Bei Abgabe/Weitergabe des Repos wird das Testbed kompromittierbar identifizierbar; die eigene Regel „Schlüsselwert nicht drucken/teilen" wird verletzt. | Kein Einfluss auf Messergebnisse; Abgabe-Blocker. | Vor jeder Weitergabe: Dateien entfernen **und** Historie neu schreiben (`git filter-repo`), Schlüssel im Controller idealerweise rotieren (Werksreset/Neuanlernen wäre allerdings ein Testbed-Eingriff — dann erst nach den letzten Aufnahmen). |
| P0-3 | Gesamtdoku §15/§17 vs. `pipeline_output/evaluation/` | **Mehrere Headline-Zahlen der Doku entsprechen nicht dem aktuellen Artefaktstand**, obwohl sie als „[gemessen], 45 Runs" markiert sind: A-ZB Klassifikation Doku 0,929 ↔ gespeichert/reproduziert **0,9345 ± 0,0036 [repro]**; A-ETH Klassifikation 0,315 ↔ **0,3503 [repro]**; Variante B 0,946 (355 `none`) ↔ **0,9552 (395 `none`) [repro]**; GEN label-verankert „9/10" ↔ **8/10 [repro]** mit dem gespeicherten Modell. | Wenn diese Zahlen so in die Thesis wandern, sind sie aus dem abgegebenen Code nicht reproduzierbar — genau der Vorwurf, den die Arbeit vermeiden will. Ursachen: Mischung aus 44-Run-Stand, Zahlen aus unterschiedlichen Skripten (Anker-Skript vs. `train_eval.py`, s. P1-6) und Nachlauf der Pipeline. | Qualitativ ändert sich nichts (alle Kernaussagen halten), quantitativ weichen Werte um 0,005–0,035 ab; „9/10" → „8/10" ist sichtbar. | Vor dem Schreiben **einen finalen, versionierten Gesamtlauf** machen und alle Zahlen ausschließlich aus dessen Artefakten zitieren (ideal: alle Modell-Skripte schreiben CSV/JSON statt nur Konsole, `make_thesis_numbers.py` um Modellmetriken erweitern). |

### P1

| # | Ort | Problem | Warum problematisch | Auswirkung | Korrektur |
|---|---|---|---|---|---|
| P1-1 | `features/build_features.py:182–196` + Gesamtdoku §14 | **Fehlinterpretation von `zbREL_evsrc_iat_med`.** Doku/Kommentar: „Pollrate des meldenden Knotens — 15 s Bewegung vs. 7,5 s Kontakt, Firmwareeigenschaft". Tatsächlich **[repro]**: In Ereignisfenstern dominiert die *Fast-Poll-Phase*; Median je Klasse: motion **0,46 s**, shock/window je **0,50 s**. Die Basis-Pollraten 7,5/15 s existieren (über alle 45 Runs bestätigt **[repro]**), sind aber *nicht* das, was dieses Merkmal in Ereignisfenstern misst. | Die Erklärung „warum das Modell funktioniert" ist an dieser Stelle falsch; ein Prüfer, der die Verteilung ansieht, findet das. Die Übertragbarkeitsargumentation bleibt haltbar (auch die Fast-Poll-Rate ist Firmwareverhalten), muss aber umformuliert werden. | Interpretations-, kein Rechenfehler. Wichtigste Merkmale bleiben `zbEV_d_min/d1/d_max` **[repro: Importance 0,116/0,102/0,075]**. | In der Thesis das Merkmal korrekt beschreiben (Fast-Poll-IAT des meldenden Knotens); die 7,5/15-s-Basisraten getrennt als Systeminvariante berichten. |
| P1-2 | Variante B / Gesamtdoku §15 („0 % Fehlalarme") | **„0 % Fehlalarme, `none` perfekt getrennt" ist ein Stichproben-Artefakt der `none`-Deckelung.** **[repro]** In der vollen Detektionsaufgabe (2403 Fenster) gibt es genau **7 False Positives — alle 7 sind 2-h-Heartbeat-Fenster** (von 11 Heartbeat-Fenstern in der Auswahl); 0 False Negatives. Die 40er-Deckelung zieht die 11 Heartbeat-Fenster nur zufällig (nicht) in die 5-Klassen-Stichprobe. | „0 %" suggeriert eine Trennschärfe, die gegen den bekannten Störprozess (Heartbeat) nicht besteht. Die eigene Doku nennt die Einschränkung bereits — aber die Schlagzeile „0 %/0 %" widerspricht ihr. | Ehrlichere, stärkere Aussage verfügbar: „Fehlalarme ausschließlich auf dem 2-h-Statustakt (7/2191; ≈ 12/Tag ohne Phasenfilter), sonst 0." | Zahl in der Thesis so berichten; optional Heartbeat-Fenster gezielt in die 5-Klassen-Stichprobe aufnehmen (stratifizieren statt gleichmäßig deckeln). |
| P1-3 | `prepare/build_busy_intervals.py` + Config-A-Baselines | **Negativklassen-Reinheit von B-LONG-A ist prinzipiell unverifizierbar** (Config A = kein API-Client → keine Referenz, ob ungelabelte Ereignisse auftraten). Die `no_api_reference`-Regel greift nur bei Runs *mit Labels*; Baselines ohne Labels gelten als frei. | 1079 der 3555 Negativfenster stammen aus einem Run ohne jede GT-Absicherung. | Risiko praktisch klein: **[repro]** B-LONG-A enthält genau 6 52-B-Frames, alle im exakten 7201,3-s-Raster (= Heartbeat), keine weiteren → keine Hinweise auf unbemerkte Ereignisse. | In der Thesis als bewusste Annahme + 52-B-Gegenprüfung dokumentieren (die Gegenprüfung ist stark, weil jedes Sensorereignis ein 52-B-Frame erzeugt). |
| P1-4 | `models/anker_validierung.py:90` | **Das Anker-Experiment nutzt das Label zur Kandidatenwahl** (52-B-Frame ± 10 s um das Label). Es beantwortet „verträgt die Merkmalsrechnung den Ankerversatz?" — nicht „findet der Angreifer den Anker?". Letzteres zeigt erst der Online-PoC (Segmentierer). | Wenn die Thesis das Experiment als „realer Angriff ohne Label" verkauft, ist das angreifbar. | Delta bestätigt **[repro: Label 0,9345 vs. Frame 0,9255, Δ 0,009; Frame-Anker für alle 212 gefunden]** — Kernaussage hält. | Formulierung präzisieren: Anker-Experiment = Robustheit der Fensterlage; Online-PoC = End-to-End ohne Label. |
| P1-5 | RQ4 / IDS-Teil | **Positivklasse (Angriffe) fehlt vollständig; IDS-Schicht 1 existiert nicht als Code.** Alle IDS-Zahlen sind reine Fehlalarm-Messungen. **[code]** | Bekannt und in Doku/Manifesten korrekt deklariert („Positivklasse leer"). Solange das so ist, sind *keinerlei* Aussagen über Erkennungsraten zulässig. | RQ4 unbeantwortet bis Angriffsaufnahmen existieren. | Wie geplant: Angriffsaufnahmen + Schicht-1-Skript + Bewertung je Episode. |
| P1-6 | `models/anker_validierung.py`, `models/online_klassifikator.py`, (`klassifikator_5klassen.py`) | **Dreifach duplizierter Feature-Code.** Die Merkmalsberechnung ist in `build_features.py`, `anker_validierung.py` und `online_klassifikator.py` je eigenständig implementiert. Aktuell exakt konsistent — **[repro]** 1140 Vergleiche offline vs. online, max. Abweichung 3,6 · 10⁻¹⁵ — aber jede künftige Änderung kann die drei still auseinanderlaufen lassen. Zusätzlich erklärt die abweichende Spaltenreihenfolge/Implementierung die 0,929-vs-0,934-Differenz zwischen Anker-Skript und `train_eval.py` (RF ist gegenüber Spalten-/Zeilenreihenfolge bei festem Seed nicht invariant). | Zahlen zum „gleichen" Experiment unterscheiden sich je nach Skript um bis zu ~0,005 — SSOT-Problem. | Siehe P0-3. | Feature-Funktion in ein Modul (`features/zigbee_features.py`) ziehen und aus allen drei Stellen importieren; `online_klassifikator.py:201` `.get(c, 0.0)` durch harte Schema-Prüfung ersetzen (fehlende Spalte = Fehler, nicht 0). |

### P2

| # | Ort | Problem | Auswirkung | Korrektur |
|---|---|---|---|---|
| P2-1 | `extract_metadata.py:169–172` | Skip-Logik auskommentiert + Append-Modus → zweiter Lauf verdoppelt alle Zeilen (bekannter Bug; aktuell sauber: 90 Zeilen, 0 Dubletten **[repro]**). `load_existing()` wird berechnet, aber nicht genutzt. | Stiller Datenfehler bei vergessenem Löschen; nachgelagerte `expected`-Prüfung nutzt dann `dict`-Überschreiben (letzter Eintrag gewinnt) und maskiert das. | Skip-Logik reaktivieren oder auf „immer neu schreiben" umstellen (bevorzugt: atomar neu schreiben wie alle anderen Stufen). |
| P2-2 | `extract_packets.py:71–75` | **Toter Testcode auf Modulebene** führt bei jedem Lauf/Import eine tshark-Extraktion von B-A/run01 aus; bricht, wenn die Datei fehlt. (Bekannt als offener Punkt 20.) | Verwirrende Laufzeit, unnötige Abhängigkeit; verhindert Import des Moduls in Tests. | Zeilen entfernen. |
| P2-3 | `extract_packets.py:150` | Glob `*/*/*/*.pcap` erfasst **keine .pcapng**, `extract_metadata.py` schon (aktuell 90× .pcap, 0× .pcapng → kein Ist-Fehler **[repro]**). | Eine künftige .pcapng-Aufnahme wäre in Stufe 0 sichtbar, würde aber still nicht extrahiert. | Suffix-Menge vereinheitlichen. |
| P2-4 | `extraction_manifest.csv` (Append) | 184 Zeilen für 90 Dateien, 63 Schlüssel mehrfach **[repro]**. Als Log gewollt, als „Manifest" missverständlich — es gibt keine eindeutige Zuordnung „aktueller Stand". | Reproduzierbarkeits-/Nachvollzugslücke. | Zusätzlich ein konsolidiertes Manifest schreiben (je Datei letzter Eintrag) oder Lauf-ID-Spalte. |
| P2-5 | `check_capture_meta.py` | Hart auf 38 Runs/76 Zeilen codiert → meldet beim aktuellen Stand (45/90) Fehler. | QC-Skript unbrauchbar, schlimmstenfalls gewöhnt man sich an rote Ausgaben. | Sollwerte aus `dataset/` ableiten statt hart kodieren. |
| P2-6 | `train_eval.py:227–231` | `metrics_v01.csv` mischt beim Teil-Lauf alte und neue Zeilen ohne Zeitstempel je Zeile. | Metrikdatei kann Sets verschiedener Datenstände enthalten, ohne dass man es sieht. | Spalte `erzeugt`/`n_runs_datenstand` je Zeile; oder Datei immer komplett neu rechnen. |
| P2-7 | Repo-Wurzel | **Keine `requirements.txt`/kein Version-Pinning, kein README mit Ausführungsreihenfolge** (Reihenfolge steht nur in Doku-MDs). Gemessen: Python 3.12.9, pandas 3.0.2, scikit-learn 1.9.0, numpy 2.4.0. | Reproduktion durch Dritte hängt an impliziten Versionen; RF-Ergebnisse sind sklearn-versionsabhängig. | `requirements.txt` mit exakten Versionen + 10-Zeilen-README (Reihenfolge = Tabelle A). |
| P2-8 | Thesis-Repo `content/zahlen.tex` | Stand 32 Runs/137 Ereignisse — veraltet gegenüber Pipeline-`zahlen.tex` (45 Runs). | Falsche Zahlen im Thesis-Text, sobald Makros benutzt werden. | Regenerieren + Kopierschritt dokumentieren (oder `\input` direkt auf Pipeline-Ausgabe). |
| P2-9 | `train_eval.py` (IsolationForest) | Einklassenmodell nur mit `random_state=0`, ein Seed; Angreifer-Konfusionsmatrix nur vom letzten Seed. | Streuung des IDS-Ergebnisses unbekannt (bei FP=0 unkritisch, bei B-ALL 2/Tag relevant). | Auch hier 5 Seeds berichten. |
| P2-10 | `invarianz_experiment.py` / Validierungs-Doku | Doku nennt Detektion **0,993**, Gesamtdoku **0,997**; Reproduktion ergibt **0,9966** **[repro]**. Zwei Dokumente, zwei Zahlen. | SSOT-Problem (Unterfall von P0-3). | Eine Quelle, ein Artefakt. |

### P3

| # | Ort | Problem | Korrektur |
|---|---|---|---|
| P3-1 | `build_features.py:107–118` (`is_public_ip`) | Multicast/Broadcast/Link-Local (224.x, 255.x, 169.254.x) zählen als „öffentliche Peers"; CGNAT 100.64/10 ebenso. | `ipaddress`-Modul verwenden. Wirkung gering (eth-Merkmale tragen ohnehin wenig). |
| P3-2 | `build_features.py:168` vs. `:302` | Teilfenster halb-offen `[a, b)`, Hauptfenster beidseitig geschlossen `[start, end]` → ein Paket exakt auf `end` fehlt im letzten Teilfenster. | Konvention vereinheitlichen; praktisch ohne Messfolgen. |
| P3-3 | `build_windows.py:73–84` (`config_of`) | Unbekannte Bedingungsnamen fallen still auf „B". | `raise` statt Default, damit Tippfehler auffallen. |
| P3-4 | `build_eval_reference.py:227–248` | Debug-Ausgaben („SELINA", `blub`) im Produktionsskript. | Entfernen. |
| P3-5 | `train_eval.py:76–79` | Degenerierter Fold (nur eine Klasse im Training) wird still mit Konstantvorhersage gefüllt. | Zählen und ausgeben (aktuell betrifft es keine realen Folds der A-Sets). |
| P3-6 | `pipeline_output/` teilweise in Git (212 Dateien) | Abgeleitete Artefakte im Repo; ok für Abgabe-Snapshot, aber inkonsistent (nur Teilmenge). | Bewusst entscheiden: ganz rein (Reproduzierbarkeits-Snapshot) oder ganz raus + Regenerationsanleitung. |

---

## C. Unabhängig bestätigte Ergebnisse

Alle folgenden Werte habe ich mit eigenem Code aus Rohdaten bzw. Vorstufen nachgerechnet:

| Aussage | Ergebnis der Nachrechnung |
|---|---|
| 45 Runs, 90 Aufnahmen (45×2 Kanäle), alle auswertbar | ✔ bestätigt (dataset-Glob und `run_index.csv` identisch) |
| 222 Sensorereignisse: 59 open / 59 close / 54 motion / 50 shock | ✔ **direkt aus den rohen `labels.csv`** gezählt = Pipeline-`events.csv`; alle 222 im Gültigkeitsfenster |
| 3555 Negativfenster, 222 Positivfenster; kein Fenster außerhalb des Gültigkeitsbereichs; keine Überlappung Negativ↔Negativ; **kein** Negativfenster enthält eine API-Sensormeldung; **0** Negativfenster aus A/C-Eventruns | ✔ alle vier Invarianten bestätigt |
| Feature-Sets: A-ZB/B-ZB/B-ALL 212+2191, A-strikt/ETH/BOTH 80+824; GEN in keinem Set; `eth_p8444`/`eth_rst` in keinem A-Set; keine Label-/API-/Zeit-Spalten im Merkmalsraum | ✔ bestätigt (inkl. Manifest-Abgleich) |
| Zeitschnitt der Langzeit-Baselines: Training strikt vor Fehlalarm-Messstrecke, Schutzlücke 200 s (B-LONG) / 120 s (B-LONG-A) | ✔ bestätigt |
| A-ZB: Detektion MacroF1 **0,992**, Klassifikation **0,9345 ± 0,0036** | ✔ eigene LORO-Implementierung reproduziert `metrics_v01.csv` exakt |
| A-ETH: Klassifikation 0,350; Detektion 0,474 ≈ **unter** Trivialregel „immer none" (0,477) | ✔ bestätigt — die Kernaussage „eth0 trägt in Config A kein Ereignissignal" hält |
| A-ZB-strikt 0,983/0,950; A-BOTH 0,983/0,917 (gespeichert) | ✔ Artefakt konsistent, Stichprobe nachvollzogen |
| Invarianz train B/D (132) → test A/C (80): Klassifikation ~0,94, Detektion 0,997 | ✔ (0,937 bzw. 0,9966 in meiner Implementierung; Differenzen zur Doku implementierungsbedingt, s. P1-6) |
| Anker: Frame-Anker für **alle 212** Ereignisse gefunden, Δ MacroF1 Label↔Frame ≈ 0,009 | ✔ Kernaussage bestätigt |
| Basis-Polling 7,50 s (0x748c) / 15,02 s (0x7995) über alle 45 Runs; Fast-Poll ~0,5 s nach Ereignissen | ✔ bestätigt (Median der IATs ≥ 2 s: 7,500–7,503 s in 45/45 Runs) |
| 52-B-Signatur: 0 in allen Kurz-Baselines; 12 (B-LONG) + 6 (B-LONG-A), Abstände exakt 7201,3–7201,4 s | ✔ bestätigt — stützt auch die Negativklassen-Reinheit von B-LONG-A |
| Längste Zigbee-Funkstille 9,88 s (B-LONG-A), zweitgrößte 9,58 s | ✔ bestätigt (→ Watchdog-Schwelle 30 s hat Faktor ≥ 3) |
| ETH0-Byteraten-Bänder je Config: A 76–113 · C 247–285 · B 451–645 · D 605–776 B/s, überlappungsfrei; Zigbee 9,8–16,0 B/s config-invariant | ✔ bestätigt |
| Long-Poll-Zyklus ~31,3 s | ✔ 31,32 s (SYN→8444, B-B/run01) |
| zbEV_d1-Mediane je Klasse: open 1,73 / close 4,65 / motion 3,82 / shock 30,01 s | ✔ bestätigt (Doku: 1,74/4,69/3,82/30,01) |
| Wichtigste Merkmale ereignisrelativ (zbEV_d_min, zbEV_d1, zbEV_d_max) | ✔ bestätigt (Importance 0,116/0,102/0,075) |
| IDS B-ZB: FP-Rate 0,000 % auf 1076 Holdout-Fenstern (contamination 0,05 und 0,005) | ✔ bestätigt; B-ALL 0,093 % ≈ 2/Tag laut Artefakt |
| Online-PoC am GEN (voll online): 6 Anker, 0 Fehldetektionen, 5/6 typkorrekt, 8/10 Ereignisse erfasst (Verschmelzung bei kurzer Haltezeit) | ✔ selbst ausgeführt — deckt sich mit der Segmentierungs-Erzählung der Doku |

**Nicht unabhängig prüfbar** mit vorliegenden Daten: App-Takt 20,14 s und Cloud-Takt
300 s (in der Doku bereits als „nicht bestätigt" markiert); funkseitige Verlustquote
gegen tatsächlich gesendete Frames (nur über Zählerlücken schätzbar — Methode ist
korrekt begründet); alles „[früher]"-Markierte der Gesamtdoku.

## D. Aussagen, die die Arbeit derzeit NICHT machen sollte

1. **„Der 2-h-Statustakt wird im Online-Betrieb herausgefiltert."** Falsch für den
   implementierten Filter (P0-1). Entweder Filter reparieren oder als offene Grenze
   berichten.
2. **„0 % Fehlalarme / `none` perfekt getrennt" (Variante B) als absolute Aussage.**
   Korrekt ist: Fehlalarme ausschließlich auf 2-h-Statusfenstern (7 von 2191; ≈ 12/Tag
   unbehandelt) (P1-2).
3. **„9/10 am GEN-Holdout."** Aktueller Stand der Artefaktkette: 8/10 (P0-3). Zahl nach
   finalem Lauf neu erheben und einfrieren.
4. **„Pollrate 15 s vs. 7,5 s trägt die Klassifikation"** als Beschreibung von
   `zbREL_evsrc_iat_med` (P1-1).
5. **App-Takt 20,14 s / Cloud-Kontakt 300 s** — von der eigenen Nachprüfung nicht
   bestätigt; nachmessen oder streichen (steht so schon in der Doku, muss aber auch aus
   `IDS_Entwurf.md`-Zitaten ferngehalten werden).
6. **Jegliche IDS-Erkennungsrate** (Angriffe) — Positivklasse existiert nicht (P1-5).
   Zulässig sind ausschließlich Fehlalarm-Aussagen über Normalverkehr, und diese nur
   für die zwei gemessenen Configs (B, A) eines einzelnen Haushalts.
7. **„Alle Zahlen aus 45 Runs reproduzierbar"**, solange Doku-Zahlen und Artefakte
   divergieren (P0-3) — erst nach dem finalen Gesamtlauf behaupten.
8. Gerät-zu-Gerät-Übertragbarkeit als Ergebnis — bleibt eine durch Invarianz gestützte
   **Annahme** (die Doku rahmt das bereits korrekt; beibehalten).

## E. Data-Leakage-Audit

| Pfad | Befund |
|---|---|
| Fenster desselben Runs in Train und Test | ✔ sauber: LORO gruppiert nach `condition/run`; eigene Reimplementierung liefert identische Zahlen. Positiv- und Negativfenster desselben Runs bleiben zusammen. |
| Zeitlich überlappende Fenster | Positivfenster können sich bei kurzen Hold-Zeiten überlappen (open/close < 40 s Abstand) — **innerhalb** eines Runs, durch LORO unschädlich; Negativfenster überlappen nie (geprüft: 0). |
| Negativfenster mit unbekannten Ereignissen | A/C-Eventruns komplett gesperrt (geprüft: 0 Negativfenster von dort). Restrisiko nur B-LONG-A (P1-3), durch 52-B-Scan entkräftet. |
| GEN-Holdout in Entwicklung/Training/Hyperparameter | ✔ In allen sechs Feature-Sets, im finalen Modell, in Invarianz-/Anker-/5-Klassen-Skripten ausgeschlossen (Code + Daten geprüft). GEN durchläuft nur die Aufbereitung (richtig so, gleiche Verarbeitung). Einmalige Verwendung im Live-PoC ist dokumentiert — in der Thesis explizit als „einmalige Endauswertung" deklarieren und GEN danach nicht erneut anfassen. |
| Manuelle Labels als Merkmal | ✔ nein — `trial`/Label-Spalten sind in `features.csv` nicht enthalten (geprüft). Label dient nur als Fensteranker; Anker-Experiment + Online-PoC quantifizieren die Abhängigkeit. |
| Long-Poll/API beim Angreifer | ✔ nein — `eth_p8444`/`eth_rst` fehlen in allen A-Sets (geprüft); Long-Poll-Inhalt taucht nirgends als Merkmal auf. B-ALL nutzt nur 8444-*Metadaten* (deklariert). |
| Entschlüsselte Zigbee-Felder / Netzwerkschlüssel | ✔ nein — extrahierte Felder sind Header-Metadaten (NWK-Header/Aux-Header sind unverschlüsselt); keine Payload-Felder in `utils/fields.py`; Merkmale nutzen nur `frame_len`, Zeit, `wpan_src16`, Frame-Typ, Zählerpräsenz. |
| Absolute Adressen / PAN / IP | ✔ keine festen Adressen im Merkmalsraum; „meldender Knoten" wird über den 52-B-Frame identifiziert (übertragbar); IPs nur als RFC1918-Klassifikation (P3-1 Randfälle). Koordinator-Annahme 0x0000 ist spezifikationsfest. |
| Run-/Config-Namen, Dateinamen, absolute Zeit | ✔ nur Metaspalten, nicht im Merkmalsraum (geprüft); `start_ns` etc. werden vor `matrix()` entfernt. |
| Merkmale, aus denen Config trivial folgt | Für Zigbee-Sets: Byteraten config-invariant (bestätigt) — genau deshalb ist A-ZB über alle Configs zulässig; das Invarianzexperiment belegt es hart (train B/D → test A/C, 0,94). Für eth-Sets: Config-Trennung ist real, deshalb korrekt auf A/C beschränkt. |
| Preprocessing/Feature-Selection vor Split | ✔ keine datengetriebene Selektion im Trainingspfad; einzige globale Entscheidung ist der Ausschluss der konstanten Spalte `zbREL_n_sender` (konstant über alle Fenster → kein Leakage) und die dokumentierte Teilfenster-Zuordnung (auf denselben CV-Daten entschieden — milder „Entwicklungs-Bias", kein Run-Leakage; im GEN-Holdout abgesichert). |
| Hyperparameter anhand Testdaten | RF-Defaults + 300/400 Bäume, keine Suche im Code; contamination wird als Kurve berichtet, nicht selektiert. ✔ |
| **Takt-/Timing-Leakage** (Modell lernt Versuchsrhythmus) | Gaps/Holds sind je Run permutiert; absolute Zeit ist kein Merkmal; `zbEV_*` sind ereignis-relativ. Bester Beleg: GEN mit komplett anderen Zeiten wird 8/10 klassifiziert; Detektion misslingt auf eth0 trotz identischer Taktung der Fenster → Modell nutzt nicht den Takt. Restrisiko benannt: Hold-Zeiten {5,15,28,40,120} sind eine endliche Menge — `zbEV_d_max` kodiert bei Fensterereignissen teilweise die Hold-Dauer. Da Holds über Runs permutiert sind und GEN (11/67/36/93/18 s) generalisiert, ist das akzeptabel, gehört aber in die Limitationen. |
| Anker-Experiment „ohne Label" | Teilweise idealisiert (P1-4) — Kandidatensuche ±10 s um das Label. |

**Fazit Leakage:** Kein P0-Leakage gefunden. Die Architektur (eine Merkmalsmatrix,
Auswahl erst in Stufe C; Sperrintervalle; LORO; GEN-Ausschluss ab Stufe C) ist
methodisch überdurchschnittlich sauber.

## F. Reproduzierbarkeits-Audit

**Was funktioniert:** klare Stufentrennung mit eigenen Ausgabeverzeichnissen; `dataset/`
wird nie beschrieben (in `configs.py` sogar erzwungen); ns-Ganzzahl-Zeitrechnung
konsistent; Manifeste mit tshark-Kommandozeile und Versionen; SHA256 je Rohdatei;
deterministische Negativauswahl (gleichmäßiges Subsampling statt Zufall); feste Seeds;
Fensterdefinition zentral. Meine Reproduktion der Metriken aus den Feature-CSVs war
exakt (A-ZB 0,9345 ✔).

**Was fehlt / bricht:**
1. Kein Version-Pinning, kein README mit Reihenfolge (P2-7).
2. Stufe 0 nicht idempotent (P2-1); `extraction_manifest` append-mehrdeutig (P2-4);
   `metrics_v01.csv` misch-anfällig (P2-6).
3. Modellvalidierungs-Skripte (Invarianz, Anker, 5-Klassen, Online) schreiben nur auf
   die Konsole → ihre Zahlen sind nicht als Artefakt versioniert und driften gegen die
   Doku (P0-3).
4. Ergebnisse hängen von sklearn-Version und (bei festem Seed) von Spalten-/Zeilen-
   reihenfolge ab → ±0,005 „Implementierungsrauschen". In der Thesis Streuung über
   Seeds UND diese Sensitivität einmal ehrlich benennen.
5. `check_capture_meta.py` veraltet (P2-5).
6. Ein kompletter Nachlauf von Stufe 0–6 ist ansonsten aus dem Repo heraus machbar
   (alle Pfade relativ zu `PROJECT_ROOT`, Aufruf aus `02_BL_events/`).

## G. Thesis-Audit: was in die Methodik muss / was nicht

**Muss beschrieben werden** (trägt Ergebnisse):
- Zwei-Kanal-Aufnahme mit gemeinsamer Uhr; Gültigkeitsfenster = Schnittmenge (sonst
  strukturell leere Merkmale — das Argument aus `extract_packets.py`-Kommentar K12 ist gut).
- ns-Ganzzahl-Zeitbasis (Begründung Float-Auflösung) — ein Satz.
- Dreiteilung der Ground Truth (Label = Anker; API = Vollständigkeitsreferenz; Schlüssel
  = nie im Erkennungspfad) inkl. `no_api_reference`-Regel und Kopplungsfenster 5 s mit
  der gemessenen Lücke (1,25–3,25 s vs. „kein Kontakt im Run").
- Fensterdefinition [−5, +35] mit Herleitung; Anker = Label, kanalneutral, + Jitter-Argument.
- Negativfenster: Kachelung, Sperrintervalle (−60/+150 s), Deckelung 400/Run,
  Zeitschnitt ⅔/⅓ mit Schutzlücke — inkl. der Zahl „ohne Regel stammen 2159 von 3555
  aus einem einzigen Run".
- Eine Merkmalsmatrix, sechs Sichten (Fairness des Set-Vergleichs); Ausschluss von
  8444/RST beim Angreifer mit Messbegründung.
- LORO-Begründung; Multi-Seed; Macro-F1; Aggregation gepoolt über Folds (Runs mit mehr
  Fenstern wiegen mehr — als Designentscheidung nennen).
- Retransmission-Deduplikation (Zähler-basiert) und ihre Wirkung auf die Haltezeit-Messung.
- Heartbeat K56 (52 B alle 7201 s) als Störprozess + Konsequenz für Detektionsregeln.
- GEN-Protokoll: durchläuft Aufbereitung, ab Stufe C ausgeschlossen, genau eine Endauswertung.

**Reine Implementierungsdetails** (Anhang oder weglassen): capinfos-Spaltenmapping,
CSV-Encodings/Locale-Umformung, Append-/Idempotenz-Mechanik, Verzeichnislayout,
`helper_*`-Notizskripte, `01_motion_detection/`-Altbestand, Debug-Ausgaben.

**Fehlender methodischer Schritt:** keiner im Angreiferpfad. Im Betreiberpfad fehlen
Angriffe + Schicht 1 (bekannt). Optional sinnvoll: ein Satz zur Sensitivität der
Ergebnisse auf Bibliotheksversionen/Spaltenreihenfolge (s. F-4).

**Unnötige Komplexität:** keine substanzielle; die Doppelimplementierungen (P1-6) sind
das einzige echte Vereinfachungsziel.

## H. Vorgeschlagene Tests (konkret)

Invarianten-/Regressionstests, je ~10–30 Zeilen, als `tests/test_invarianten.py`:

1. `test_rohdaten_vollstaendig`: Anzahl pcap-Dateien == 2 × Anzahl Runs; jede
   `labels.csv` hat Gegenstück in `events.csv`-Runs.
2. `test_capture_meta_eindeutig`: keine doppelte `source_file` in `capture_meta.csv`
   (fängt P2-1).
3. `test_fenster_im_gueltigkeitsbereich`: alle Zeilen aus `windows.csv` innerhalb
   `run_index`-Grenzen (heute erfüllt).
4. `test_negativ_disjunkt`: Negativfenster überlappen einander nicht und enthalten
   keine `eval_events`-Meldung (heute erfüllt).
5. `test_keine_negativen_aus_ac_eventruns` (heute erfüllt).
6. `test_gen_nie_im_training`: `E-W-B-GEN` in keinem `features/<Set>/features.csv`, und
   `joblib`-Metadatum `trained_on` enthält den Ausschluss.
7. `test_verbotene_spalten`: A-Sets ohne `eth_p8444`/`eth_rst`; kein Set mit
   `trial`/`label`/`epoch`-Spalten im Merkmalsteil.
8. `test_split_zeitschnitt`: max(`end_ns` train) < min(`start_ns` holdout_fp) je
   Langzeit-Run (heute erfüllt: 200 s/120 s Lücke).
9. `test_online_feature_schema`: `online_klassifikator.features()` liefert exakt die
   Spalten des gespeicherten Modells; Vergleich auf 20 Referenzfenstern mit Toleranz
   1e-9 gegen `window_features.csv` (heute: max 3,6e-15) — **der wichtigste Test**,
   weil er P1-6 dauerhaft absichert.
10. `test_heartbeat_filter`: synthetischer Frame-Strom mit Heartbeat bei beliebiger
    Phase → Filter muss ihn erkennen (deckt P0-1; schlägt heute fehl).
11. `test_pipeline_deterministisch`: zweimal Stufe 5a–5c auf identischen Eingaben →
    byte-identische `features.csv`.
12. `test_loro_gruppenintegritaet`: in jeder Falte ist die Testgruppe disjunkt von den
    Trainingsgruppen (Schutz gegen künftige Refactorings).

## I. Minimaler Verbesserungsplan

**1. Zwingend vor der Abgabe** (Reihenfolge = Empfehlung):
1. P0-1: Heartbeat-Filter reparieren *oder* Behauptung streichen und Grenze berichten (½ Tag).
2. P0-3: Finalen Gesamtlauf machen; alle Validierungs-Skripte um CSV/JSON-Ausgabe
   ergänzen; **alle** Zahlen in Doku/Thesis aus diesem einen Lauf (1 Tag, gemeinsam mit
   P1-6-Refactoring: Feature-Funktion in ein Modul).
3. P0-2: Schlüsselmaterial aus Repo + Historie vor jeder Weitergabe (½ Tag).
4. P1-1/P1-2: Zwei Textkorrekturen (Merkmalsinterpretation; „0 %"-Formulierung) — reine
   Schreibarbeit.
5. P1-5: Angriffsaufnahmen + Schicht 1, solange das Testbed steht (bekannt, eigenes
   Arbeitspaket).
6. P2-8: `zahlen.tex` regenerieren.

**2. Wissenschaftlich sehr sinnvoll:**
- Tests 6–10 aus H (ein Nachmittag) — sie machen die Sauberkeits-*Behauptungen* der
  Thesis zu geprüften *Eigenschaften*.
- P1-3-Absatz (B-LONG-A-Reinheit) und Anker-Präzisierung (P1-4) in die Limitationen.
- IsolationForest mit 5 Seeds (P2-9); requirements.txt (P2-7).
- Heartbeat-Fenster gezielt in die 5-Klassen-/Detektions-Stichprobe stratifizieren und
  die „Fehlalarme = nur Statustakt"-Aussage als eigenes kleines Ergebnis berichten.

**3. Nice-to-have:** P2-1…P2-6, P3-1…P3-6, konsolidiertes Manifest, README.

---

## Nachtrag: Stand nach den Fixes (17.09.2026, abends)

Die P0/P1-Code-Findings und die P2-Punkte 1–9 sind umgesetzt; ein finaler
Gesamtlauf der Modellstufe ist erfolgt. **Ab jetzt gilt: jede Zahl der Arbeit
kommt aus `pipeline_output/evaluation/` bzw. `zahlen.tex`, nicht aus Doku-Text.**

| Fix | Umsetzung | Beleg |
|---|---|---|
| P0-1 Heartbeat-Filter | Phase wird aus dem Strom gelernt (`online_klassifikator.py`) | B-LONG 11/12, B-LONG-A 5/6 gefiltert (vorher 0/18); Test `test_heartbeat_filter_beliebige_phase` |
| P0-3/P1-6 SSOT | Kanonisches Modul `features/zigbee_merkmale.py` (`A_ZB_SPALTEN`); alle Modell-/Validierungsskripte importieren es und schreiben Artefakte nach `evaluation/`; `make_thesis_numbers.py` erzeugt daraus 82 Makros | Parität 10⁻¹⁵; `metrics_v01.csv` mit Zeitstempel je Zeile; `zahlen.tex` in Pipeline **und** Thesis-Repo regeneriert |
| P1-1/P1-2 | Interpretation `zbREL_evsrc_iat_med` und „0 %"-Formulierung in Gesamtdoku/Varianten-Doku korrigiert | §14/§15/§16 Gesamtdoku |
| P2-1…P2-9 | `extract_metadata` idempotent; toter Testcode raus; pcapng-Glob; `check_capture_meta` ableitend (läuft grün, 45 Runs); IsolationForest 5 Seeds; Debug-Block raus; `config_of` wirft; `requirements.txt` + `README.md` | Skripte + QC-Lauf |
| Tests | `tests/test_invarianten.py`, 12 Invarianten | **12/12 grün** |

**Finale Zahlen (Artefaktstand 17.09., 45 Runs, kanonisches Modul):**
A-ZB Detektion **0,992 ± 0,001**, Klassifikation **0,934 ± 0,004**;
A-ZB-strikt 0,983/0,950; A-ETH 0,473/0,350 (Trivialregel 0,477);
A-BOTH 0,983/0,917; Invarianz 0,937 / Detektion 0,995 ± 0,002;
Anker Label 0,934 vs. Frame 0,926 (Δ 0,009, 212/212 Anker);
5-Klassen **0,955 ± 0,002** (0/212 verpasst, 0/395 `none`-Fehlalarme;
in der vollen Detektion sind alle 7 FPs Heartbeat-Fenster);
GEN label-verankert 8/10, voll online 6 Anker / 5 typkorrekt / 0 Fehldetektionen;
B-ZB 0 Alarme/Tag (contamination ≤ 0,02; 5 Seeds), B-ALL 0,093 % ≈ 2/Tag.

**Weiterhin offen:** P0-2 (Schlüsselmaterial aus Git-Historie — nur auf
explizites Go, da `git filter-repo` die Historie umschreibt); P1-5
(Angriffsaufnahmen + IDS-Schicht 1); P3-1 `is_public_ip` (bewusst
zurückgestellt, weil eine Änderung `window_features.csv` verändern würde —
für den nächsten vollständigen Neuberechnungslauf vorgemerkt); Thesis-Text
auf Makros umstellen, sobald die Ergebnis-Kapitel geschrieben werden.

## Gesamturteil

Die Pipeline ist für eine Masterarbeit **methodisch überdurchschnittlich sauber**: die
kritischen Leakage-Pfade sind konstruktiv ausgeschlossen (und von mir datenseitig
bestätigt), die Kernergebnisse (A-ZB ~0,93–0,95, Invarianz, Anker-Robustheit,
A-ETH-Negativergebnis, IDS-Fehlalarmseite) reproduzieren unabhängig. Die realen
Probleme liegen nicht in der Statistik, sondern (a) im wirkungslosen
Online-Heartbeat-Filter, (b) in driftenden Zahlen zwischen Doku und Artefakten wegen
dreifach dupliziertem Feature-/Experiment-Code ohne versionierte Ausgaben, (c) in zwei
falsch interpretierten bzw. zu absolut formulierten Aussagen und (d) im
Schlüsselmaterial in der Git-Historie. Alle vier sind mit überschaubarem Aufwand vor
der Abgabe behebbar.
