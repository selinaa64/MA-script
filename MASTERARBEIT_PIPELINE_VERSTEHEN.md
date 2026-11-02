# MASTERARBEIT_PIPELINE_VERSTEHEN – Die Implementierung von FF1 und FF2, rekonstruiert aus dem Code (Stand 22.10.2026)

**Zweck.** Dieses Dokument ist die zentrale Implementierungserklärung des Repositories `MA-script`. Es beantwortet für jeden aktiven Verarbeitungsschritt dieselben Fragen: Zweck, Input, technische Umsetzung mit Konstanten und Aufruf, Output, ein echtes Beispiel, Entscheidungen und ihre Begründung, wissenschaftlicher Bezug, Grenzen, Thesis-Relevanz und Nachweis. Es ist so geschrieben, dass sich daraus der Methodik- und Implementierungsteil der Masterarbeit schreiben lässt, ohne die Skripte chronologisch nachzuerzählen.

**Verifikationsgrundlage (21./22.10.2026).** Fünf unabhängige Prüfläufe am Code und an den Ergebnisdateien (Berichte A–E im Scratchpad der Sitzung, Kennzeichnung jeder Aussage als Code-Stelle, Ergebnisdatei, Docstring oder unklar), ergänzt um eigene Nachrechnungen. Markdown-Dokumente wurden nur als Hinweise verwendet. Wo Code und Dokumentation abweichen, steht es in Abschnitt 9. Nichts am produktiven Code, an eingefrorenen Ergebnissen, am Raspberry Pi oder am laufenden E7-Client wurde verändert.

**Lesereihenfolge.** (1) Abschnitt 1 (Gesamtbild, Flussdiagramm), (2) Abschnitt 3 (Datensatz und Nenner), (3) Abschnitt 4 A–E (Schritte), (4) Abschnitt 5 und 6 (Festlegungen, Ergebnisse), (5) Abschnitt 7 (Beispiel durch alle Stufen), (6) Abschnitt 8 (kritische Prüfung). Forschungsfragen, Literaturbezug, Nachweismatrix und Thesis-Kapitelzuordnung stehen in `MASTERARBEIT_FF_NACHWEISE.md`; Restarbeit und Korrekturlisten in `MASTERARBEIT_RESTPLAN.md`; der Tagesstand in `MA_STATUS.md`.

**Legende Skriptstatus:** eingefroren (FF1-Hauptpfad, Tag `event-classifier-abgeschlossen`, 06.10.2026; wird nicht mehr verändert) · aktiv (FF2 und Nachauswertungen; Spezifikation v1 eingefroren) · QC (nur lesend) · Live/Pi (Aufnahme- und Live-Skripte am Pi) · Archiv (wird nicht mehr ausgeführt). **Legende Ergebnisstatus:** I implementiert · T getestet · E auf Entwicklungsdaten ausgewertet · U unabhängig bestätigt · G geplant. **Beleg-Kennzeichnung:** [Code] am Quelltext geprüft · [Datei] aus einer Ergebnisdatei gelesen · [Doku] nur dokumentiert · [unklar].

---

## 1. Gesamtüberblick

### 1.1 Das System in einem Absatz

Ein Raspberry Pi ist zugleich Router des Bosch-Controllers, Messpunkt und Long-Poll-Client. Er zeichnet parallel den verschlüsselten Zigbee-Funk (nRF-Sniffer, Kanal 11) und den TLS-Verkehr des Controllers auf eth0 auf. Die FF1-Pipeline (`02_BL_events`) extrahiert daraus ohne Netzwerkschlüssel Paketmetadaten, bildet aus Tastendruck-Labels, Long-Poll-Klartext und entschlüsseltem Funk eine Bewertungsreferenz, charakterisiert den Verkehr (Blöcke, Takte, Hintergrund), und rekonstruiert Sensorereignisse an drei Positionen: A1 Zigbee-Funk (52-B-Frame als Kandidat, 13 Metadatenmerkmale, logistische Regression, Nachverarbeitung R1/B1), A3 lokaler Long-Poll tcp/8444 (Abweichung vom Leerlaufzyklus, Nutzlasttabelle) und A2 Cloud tcp/443 (nur mit App ereignisgekoppelt). Eine Fusion A1+A3 kombiniert beide. Die FF2-Implementierung (`03_IDS`) liest die eingefrorenen A1-Alerts und A3-Kandidaten, paart sie kausal im Fenster [−0,5; +1,5] s, entscheidet bei `t_dec` in drei Varianten (IDS0, IDS0_naiv, IDS1 mit Enthaltung aus passiven Pfad- und Funkindikatoren) und bewertet jede Entscheidung gegen drei getrennte Referenzen (Sensormeldung, Zustellung, Pfad). Ausgewertet sind E0 (Normalbetrieb, 27 B/D-Runs), die Diagnosen G1 (Ablation Pfadindikatoren) und G2 (Populationsbilanz); E7 (Abonnementverfall) läuft seit 21.10.2026 und ist noch nicht ausgewertet.

### 1.2 Die sieben Fragen

1. **Teilpipelines und Zusammenhang.** (a) Aufnahme am Pi → Rohdaten; (b) Stufen 0–4a (Extraktion, Aufbereitung, Referenzen, Verkehrsumfang; `run_pipeline.py`); (c) Verkehrsanalyse (`NEW_analysis_captures`: Baseline-Bezug, Ankertabelle); (d) Problem A (Fenster, Merkmale, Falten, Modelle auf Oracle-Fenstern); (e) Problem B (Ströme A1/A2/A3 ohne Referenz, Klassifikation OOF, B1, Fusion); (f) Finalisierung (finales Modell, Holdout-Artefakte, GEN/COMBI, Live-Nachweis); (g) FF1-Nachauswertung; (h) FF2 (Eingaben, Zustand, Entscheider, Referenz, Metriken; E0, G1, G2, E7). (b)–(g) sind FF1 und eingefroren; (h) liest nur.
2. **Wo FF1 endet und FF2 beginnt.** FF1 endet mit den Dateien `problem_b/dedup/meldungen.csv` (A1-Alerts, pooled LR B1_trigger) und `problem_b/a3/kandidaten_roh.csv` plus `holdout/artefakte/a3_tabelle_primary.csv` (A3-Kandidaten und Nutzlasttabelle). FF2 beginnt in `03_IDS/ids/eingaben.py`, das genau diese Dateien liest [Code eingaben.py:49–110]. Die FF1-Fusion A1+A3 ist kein Teil von FF2; IDS0 ist aber auf E0 praktisch ihr Residuum (Abschnitt 8.5).
3. **Beobachtungspositionen und Voraussetzungen.** A1: Zigbee-Funk ohne Schlüssel, Sniffer in Funkreichweite (Angreifer- und Betreiberperspektive). A2: tcp/443 des Controllers am Uplink, passiv; nur mit verbundener App ereignisgekoppelt (0 von 118 ohne App) [Datei ff1_positionen.csv]. A3: tcp/8444 zwischen Controller und Pi; setzt einen authentifizierten Long-Poll-Client voraus, den der Beobachter selbst betreibt (Betreiberperspektive; Beobachter = Empfänger).
4. **ML, Regeln, Nachverarbeitung.** Trainiertes Modell nur an einer Stelle: logistische Regression auf 13 Merkmalen für A1 (Problem A, out of fold; final `live_modell/lr_kern_abstand.joblib`); RF und D7 als Vergleich; G3 (binäre LR) für A2. Regelbasiert: Kandidatendefinition 52 B, R1, B1_trigger, A3-Nutzlasttabelle und Follow-up, Fusion strict/fallback, alle FF2-Regeln (Paarung, t_dec, IDS0/IDS1, Indikatoren). Nachverarbeitung: R1 (Follow-up 4,5 s), B1_trigger (Rückstellfenster 29,9–33,6 s).
5. **Verschlüsselte Metadaten vs. entschlüsselte Referenz.** Im Betrieb (Erkennung, Indikatoren) nur Kopffelder ohne Schlüssel: IEEE-802.15.4-/NWK-Kopf, Security-Counter, Längen, Zeiten; eth0 IP/TCP-Kopf, Längen, TLS-Record-Typen. Entschlüsselter Zigbee (Profil `zigbee_gt`), Long-Poll-Klartext (`api_events.csv`, Client-Log) und Labels sind ausschließlich Referenz R (Stufe 3, `referenz.py`, Oracle-Eingaben als Eingabevariante). Geprüft: keine Referenzspalte ist Merkmal [Code build_features.py:556–561; Tests `test_verbotene_spalten`, `test_kandidatenstrom_ohne_referenz_und_adressen`; Code entscheider.py:73–107].
6. **Vorliegende vs. erst durch E7 entstehende Ergebnisse.** Vorliegend: alle FF1-Ergebnisse (Problem A, Problem B A1/A2/A3/Fusion, GEN, COMBI, Nachauswertungen, Live-Nachweis), FF2 E0 (6 Zellen × 3 Varianten), G1, G2, Phase-2-Analysen. Erst durch E7: Indikatorlatenz bei realem Verfall/Stopp/Neustart, erste reale Nichtzustellung (Kennzahl K-1, Enthaltungsbilanz), Hypothesenprüfung H7-a…e, G1-Störphasen und ereignisbezogener E7-Vergleich, Status U für FF2.1/FF2.2.
7. **Nur Offline-Evaluation oder Diagnostik.** Nicht Teil des Detektors: alle Referenz-Builder (Stufe 3), Verkehrsanalyse-Vergleiche (K1, F2, P, N, F, V), Problem A (Oracle-Fenster), Drift-QC, Robustheit, `eval_candidates`, `eval_a2`, `eval_a3`, Fusionsauswertung, Holdout-Skripte, `ff1_auswertung/`, `make_thesis_numbers`, in FF2 `referenz.py`, `metriken.py`, G1, G2, Phase 2, `make_thesis_material`. Detektor im engeren Sinn: `build_candidates` + `regeln.py` + Modell (A1), `build_candidates_a3` + `regeln_a3` (A3), `zustand.py` + `entscheider.py` (FF2).

### 1.3 Flussdiagramm (entspricht dem Code; gelb = Referenz, grün = FF1 eingefroren, blau = FF2 aktiv, violett = Diagnostik)

```mermaid
flowchart TB
  subgraph PI["Raspberry Pi: Router, Messpunkt, Long-Poll-Client"]
    direction LR
    ZB[("Zigbee-Sniffer nRF, Kanal 11\n*.pcap verschlüsselt, µs, Sniffer-Uhr")]
    ETH[("tshark eth0\n*.pcapng TLS, ns, Pi-Uhr")]
    LAB[("labels.csv\nTastendruck je Handlung")]
    LP[("start_longpoll.sh\nlongpoll_events*.jsonl Klartext, nur B/D")]
  end
  subgraph S0["Stufen 0–2 (run_pipeline.py), ohne Schlüssel, Profil angreifer"]
    direction TB
    M0["0 extract_metadata → capture_meta.csv"]
    X1["1 extract_packets → extracted/{eth,zigbee}"]
    R2a["2a build_run_index → run_index.csv"]
    P2b["2b build_prepared_packets → prepared/{eth,zigbee}"]
    M0 --> X1 --> R2a --> P2b
  end
  subgraph REF["Stufe 3: Referenz R (nur Bewertung)"]
    direction TB
    G3a["3a build_ground_truth → events.csv"]
    G3b["3b build_api_ground_truth → api_events.csv"]
    G3z["3b' build_zigbee_ground_truth (Profil zigbee_gt)\n→ zigbee_events.csv, zigbee_counter_gaps.csv"]
    G3c["3c build_eval_reference → eval_events.csv"]
    G3d["3d build_busy_intervals → busy_intervals.csv"]
    G3a --> G3c
    G3b --> G3c
    G3z --> G3c --> G3d
  end
  subgraph AN["Stufe 4: Verkehrsanalyse (NEW_analysis_captures)"]
    direction TB
    AB["analyze_baseline → baseline_bezug.json\n(Blockpause, Klassen, Hintergrund, Leerlaufzyklus)"]
    AE["analyze_events → events_anker.csv (Ankertabelle),\nevents_folgeverkehr.csv (D6-Beleg)"]
    AB --> AE
  end
  subgraph PA["Problem A: Separierbarkeit auf Oracle-Fenstern"]
    direction TB
    W["build_windows: [Anker−0,5; +4,5) s, Negativfenster"]
    F["build_features: 13 Merkmale kern+abstand"]
    FS["make_feature_set / build_folds / fold_bezug"]
    TE["train_eval: D7 / LR / RF out of fold"]
    W --> F --> FS --> TE
  end
  subgraph PB["Problem B: Rekonstruktion im Strom (FF1-Ergebnis)"]
    direction TB
    C1["build_candidates: 52-B-Frame, R1 4,5 s"]
    K1["classify_candidates: LR out of fold"]
    D1["dedup_eval: B1_trigger 29,9–33,6 s → A1-Alerts"]
    A3["build_candidates_a3 / eval_a3:\nlp_zyklus, Nutzlasttabelle → A3-Alerts"]
    A2["build_candidates_a2 / eval_a2:\ncloud_block, G1/G2/G3"]
    FU["fusion_a1a3: D6 ±0,5 s, strict / fallback"]
    C1 --> K1 --> D1 --> FU
    A3 --> FU
  end
  subgraph FIN["Finalisierung und unabhängige Prüfung"]
    direction TB
    TF["train_final / train_final_holdout:\nLR final, A3-Tabelle (18 B/D-Ereignisruns)"]
    HO["eval_holdout GEN (1×) / eval_combi COMBI (1×)"]
    LV["live_tracker / replay_test: Nachspielbarkeit"]
    TF --> HO
    TF --> LV
  end
  subgraph FF2["FF2: Konsistenzprüfung (03_IDS, liest nur)"]
    direction TB
    EI["eingaben.py\nS: A1-Alerts, A3-Kandidaten+Tabelle · R: Anker, api_events, Client-Log"]
    ZU["zustand.py: a3_pfad (40 s, ≥4 SYN/10 s),\neth0_still 30 s, a2_luecke 30 s, a1_funk 60 s"]
    EN["entscheider.py: Paarung [−0,5; +1,5] s,\nt_dec = max(root+4,6 s, entscheidbar), IDS0/naiv/IDS1"]
    RE["referenz.py / metriken.py:\n3 Referenzen, 14 Kategorien, Fehlerbilanz"]
    E0["run_e0_ff23: E0, 6 Zellen × 3 Varianten"]
    GG["g2_abdeckung / g1_pfadbaseline / phase2_*"]
    E7["run_e7: E7-Phasen, Hypothesen, K-1 (nach Lauf 1)"]
    EI --> EN
    ZU --> EN --> RE --> E0 --> GG
    RE --> E7
  end
  ZB --> M0
  ETH --> M0
  LAB --> G3a
  LP --> G3b
  P2b --> AB
  P2b --> W
  P2b --> C1
  P2b --> A3
  P2b --> A2
  P2b --> ZU
  G3c --> AE
  G3d --> W
  AE --> W
  AB --> F
  AB --> A3
  AB --> A2
  AE -. Referenz .-> K1
  AE -. Referenz .-> D1
  AE -. Referenz .-> A3
  TE -. Modelle je Falte .-> K1
  D1 --> EI
  A3 --> EI
  TF -- "a3_tabelle_primary.csv" --> EI
  AE -. Referenz .-> EI
  G3b -. Referenz .-> EI
  LP -. Client-Log .-> EI
  classDef ref fill:#fff3cd,stroke:#b58900;
  classDef frozen fill:#e8f4ea,stroke:#2d7a3a;
  classDef active fill:#e3ecf7,stroke:#2b5797;
  classDef diag fill:#f3e8f7,stroke:#7a2d8a;
  class G3a,G3b,G3z,G3c,G3d,LAB,LP ref;
  class M0,X1,R2a,P2b,AB,AE,W,F,FS,TE,C1,K1,D1,A3,A2,FU,TF,HO,LV frozen;
  class EI,ZU,EN,RE,E0,E7 active;
  class GG diag;
```

Gestrichelte Pfeile: Referenz wird nachträglich angehängt, nie als Merkmal gelesen. Die Fusion A1+A3 (FF1) und der FF2-Entscheider lesen dieselben A1-Alerts und A3-Kandidaten, aber unabhängig voneinander.

---

## 2. Repository-Karte

| Verzeichnis | Inhalt | Status |
|---|---|---|
| `02_BL_events/dataset/` | Rohdaten, unveränderlich: `baselines/<cond>/<run>/`, `events/<cond>/<run>/`, `generalization/E-W-B-GEN/run01/`; je Run `<cond>_<run>_ETH0.pcap` (tatsächlich pcapng, ns), `<cond>_<run>_ZIGBEE.pcap` (µs, Snaplen 255, DLT 230), `labels.csv`, `qc.csv`, in B/D `longpoll_events*.jsonl`, `longpoll_process.log`, bei neueren Runs `hold_plan.csv`, `gap_plan.csv`, `window_trial_qc.csv`/`motion_trial_qc.csv`. E7-Runs `events/E-V-B/run01` und `run03` (Stand 30.10.2026) ohne `qc.csv`, dafür `e7_timeline.csv`, `client.pid`, `longpoll_prozess*.log`, `longpoll_events.jsonl` + `longpoll_events_erneuert.jsonl` | Daten |
| `02_BL_events/capture_baseline.sh`, `capture_event_final.sh` (v13), `capture_pilot.sh`, `start_longpoll.sh`, `sniffer_file/` | Aufnahme am Pi; Long-Poll-Client (curl, ein `RE/subscribe`, `RE/longPoll` 30 s, kein Retry, keine Erneuerung) | Live/Pi, produktiv, nicht verändern |
| `02_BL_events/extract_fields/`, `prepare/`, `analysis_pipeline/analyze_traffic.py`, `run_pipeline.py` | Stufen 0–4a | eingefroren |
| `02_BL_events/analysis_pipeline/**/helper_*.py`, `check_capture_meta.py`, `helper_clock_drift.py` | Prüfungen je Stufe (nur lesend) | QC |
| `02_BL_events/analysis_pipeline/make_thesis_numbers.py` | `zahlen.tex` (229 Makros; liest nur Stufen 0–4a und Archiv-JSONs, **nicht** Problem B/Holdout/FF1-Auswertung) | eingefroren |
| `02_BL_events/NEW_analysis_captures/` | Verkehrsanalyse: `analyse_kern.py` (Kern), `analyze_baseline.py`, `analyze_events.py`, Drift-QC | eingefroren / QC |
| `02_BL_events/features/`, `models/` | Problem A (Fenster, Merkmale, Sets, Falten, Bezug je Falte, Training, Robustheit) | eingefroren / QC |
| `02_BL_events/problem_b/` | Problem B: Regeln, Ströme A1/A2/A3, Klassifikation, Dedup, Fusionen, finale Artefakte, Holdout/COMBI, Live | eingefroren / Live |
| `02_BL_events/ff1_auswertung/` | FF1-Nachauswertung (5 Skripte, 12 CSV, 14 Tests) | aktiv (abgeschlossen 19.10.) |
| `02_BL_events/tests/test_invarianten.py` | 59 Invariantentests über alle Stufen | QC |
| `02_BL_events/utils/` | `configs.py` (Pfade, `E7_BEDINGUNGEN`), `fields.py` (tshark-Feldlisten), `utils.py` | eingefroren |
| `02_BL_events/pipeline_output/` | alle Ausgaben: `extracted/`, `prepared/`, `analysis/`, `analysis_new/`, `features/`, `qc/`, `evaluation/`, `problem_b/`, `holdout/`, `thesis/`; `_*`-Ordner Archiv | Ergebnisse |
| `02_BL_events/docs/` | Freeze- und Entscheidungsdokumente (`problem_a_freeze.md`, `problem_b_freeze.md`, `problem_b_a2/a3/a1a2/a1a3/gen/combi.md`, `holdout_protokoll.md`, `clock_drift_qc.md`, `baseline_analyse_uebersicht.md`, `ereignis_analyse_uebersicht.md`, `selina_notes_pipeline.md`, `PIPELINE_KONSEQUENZEN_K1-K36.md`, Live-Dokus); `docs/ids/` nur noch `FF1_ABSCHLUSS_2026-10-17.md`, `FF2_MACHBARKEIT_EVENT_INTERCEPTION_2026-10-17.md`; `evt-old/IDS_Projekt_Anmerkungen.md` Archiv | Doku |
| `02_BL_events/_features/`, `_models/`, `analysis_pipeline/_analyze_*.py`, `live_logs/` | Archiv der alten Pipeline (`freeze-angreifer-v2`, 18.09.2026) bzw. Live-Logs 02./04.10. | Archiv / Live |
| `03_IDS/ids/` | FF2-Module: `konfig`, `eingaben`, `zustand`, `entscheider`, `referenz`, `metriken`, `e7`, `g1`, `g2` | aktiv (Spezifikation v1 eingefroren) |
| `03_IDS/scripts/` | `run_e0_ff23.py`, `run_e7.py`, `g1_pfadbaseline.py`, `g2_abdeckung.py`, `sensitivitaet_paarungsfenster.py`, `make_thesis_material.py`, `phase2_statusreports.py`, `phase2_a3_nutzlast.py`, `pi/` (E7-Skripte) | aktiv / Live/Pi |
| `03_IDS/tests/` | `test_ids.py` (6), `test_e7.py` (8), `test_g1g2.py` (7), `test_sensitivitaet_fenster.py` (4) | QC |
| `03_IDS/docs/` | `DOKU_FF2.md` (Einstieg FF2), `SPEZIFIKATION_v1.md`, `03_IDS/docs/FF2_EVALUATIONSPROTOKOLL.md`, `AUFNAHMEPLAN_E1_E7.md`, `FALLBEISPIELE.md`, `e7_hypothesen.csv`, `pi_iststand_*.txt` | Doku |
| `03_IDS/output/` | `e0_*.csv`, `manifest.json`, `g1/`, `g2/`, `phase2/`, `thesis/` (6 Tabellen, 3 Abbildungen), nach E7 `e7/` | Ergebnisse |
| `MA-script/*.md` | `MA_STATUS.md`, `MASTERARBEIT_PIPELINE_VERSTEHEN.md`, `MASTERARBEIT_FF_NACHWEISE.md`, `MASTERARBEIT_RESTPLAN.md` | Pflegedokumente |
| `MA-script/berichte/` | datierte Prüfberichte (Entscheidungshistorie, unverändert), `literatur/` (Prüfprotokoll, Quellenprüfbericht, Lückenmatrix), `historie/` (überholte Zwischenstände) | Beleg |

Drei Wireshark-Profile außerhalb des Repos: `angreifer` (ohne Netzwerkschlüssel, Stufe 1), `zigbee_gt` (mit Schlüssel, nur Stufe 3b'), Standard. Der Schlüssel erscheint in keiner Datei des Repos (Suche nach 16-Byte-Hex-Mustern: 0 Treffer) [Datei].

---

## 3. Datensatz, Populationen, Nenner

| Größe | Wert | Quelle |
|---|---|---|
| Runs (FF1-Datensatz) | 45 = 13 Baselines (B-A 2, B-B 4, B-C 1, B-D 2, B-LONG 1, B-LONG-A 1, B-SESSION 2) + 31 Ereignisruns (E-{W,M,S}-{A,B,C,D}: je 4 in B, je 2 in A/C/D; E-COMBI 1) + 1 Holdout (E-W-B-GEN); 90 pcaps, alle 45 Runs `usable`. Alle Makros in `zahlen.tex` beziehen sich auf diese 45 Runs (`make_thesis_numbers.py` entfernt E7 beim Einlesen) | `run_index.csv`, `capture_meta.csv` |
| E7-Runs (FF2, zusätzlich) | Bedingung `E-V-B`: run01 (22.10.2026) ist durch die Stufen 0–4a gelaufen (Stand 30.10.: `run_index.csv` 46 Runs, `capture_meta.csv` 92 Dateien); run03 (29.10.2026, Commit 6170f33; run02 existiert nicht) liegt nur in `dataset/events/E-V-B/run03/` und ist noch **nicht** extrahiert, aufbereitet oder referenziert (erst nach `python run_pipeline.py`: 47 Runs, 94 Dateien). Beide Runs tragen je zwei Long-Poll-Dateien (`longpoll_events.jsonl` vor, `longpoll_events_erneuert.jsonl` nach der Erneuerung); Stufe 3b liest beide. Die erneuerte Datei von run01 wurde am 29.10. durch den 273 841 Zeilen langen Log des bis 27.10. weitergelaufenen Clients ersetzt (7 `result`-Objekte, 1 davon nach Fensterende) | `dataset/events/E-V-B/*`, `prepare/build_api_ground_truth.py:135–139` |
| Entwicklungssatz | 43 Runs (30 Ereignis + 13 Baseline); GEN (Holdout) und COMBI (Stresstest) ausgeschlossen; E7-Bedingung `E-V-B` nur Stufen 0–4a (Referenz aus Zigbee trotz laufendem Client, `build_eval_reference.ZIGBEE_REFERENZ`), aus Analyse, Fenstern, Modellen, Abnahme, Drift-QC und Thesis-Zahlen ausgeschlossen | `build_windows.AUSGESCHLOSSEN`, `utils/configs.E7_BEDINGUNGEN` |
| Gültige Dauer | 47,89 h gesamt; 43 Entwicklungsruns 47,22 h (Ereignis 8,50 h, Baseline 38,72 h); Verlust durch Schnitt beider Kanäle 0–7,5 s je Run | `run_index.csv`, `kandidaten_runs.csv` |
| Konfigurationen | A: kein Client, App zu · B: Client, App zu · C: kein Client, App offen · D: Client, App offen; Baselines analog (B-LONG = B, B-LONG-A = A, B-SESSION = B mit App-Sitzung) | `capture_event_final.sh:210–217`, `analyze_baseline.KONFIGURATION` |
| Handlungen (Labels) | 222 Sensorereignisse (59 open, 59 close, 54 motion, 50 shock) + 4 Kontextmarker | `events.csv` |
| Referenzmeldungen | API 283 in 29 Runs (276 Sensor); entschlüsselter Zigbee 430 Meldungen; `eval_events.csv` 432 Zeilen (276 api in 20 Runs, 156 zigbee in 12 A/C-Runs); alle 222 Labels zugeordnet; 130 Erschütterungsepisoden = 80 induziert + 50 eigenständig; 12 Counter-Lücken (alle je 1 Frame) | `api_events.csv`, `zigbee_events.csv`, `eval_events.csv`, `zigbee_counter_gaps.csv` |
| **FF1-Nenner** | 200 Zielereignisse mit Zigbee-Anker, davon **197 sicher** (49/49/49/50), 3 zeitunsicher; 339 A1-Roots (457 Kandidaten, 118 Follow-ups); 38,72 h Baseline für Alerts je Stunde; A3: 117 Ziele in B+D (78 B, 39 D), 25,98 h Baseline | `kandidaten_gt.csv`, `kandidaten_recall.csv`, `a3/zusammenfassung.csv` |
| **FF2-Nenner (E0)** | 27 B/D-Runs (18 Ereignis, 9 Baseline), 31,06 h Exposition (Baseline 25,98 h); **117 Sensormeldungen** mit sicherem Anker (29/29/29/30); **143 Entscheidungen** (Classifier LR; 205 Roots, 62 ohne Alert) bzw. 117 (Oracle); 804 Entscheidungen über 6 Zellen; 314 A3-Detektor-Einträge; 234 API-Sensormeldungen | `e0_population.csv`, `e0_entscheidungen.csv` |
| Holdout / Stresstest | GEN: 1 Run, 0,30 h, 10 Ziele (5 open, 5 close), keine Baseline; COMBI: 1 Run, 0,365 h, 11 sichere Ziele | `holdout/*/kennzahlen.csv` |

**Nenner-Regel:** Handlungen (Labels), Sensormeldungen (Referenz), Entscheidungen (Alerts) und Zeit (Exposition) werden nie vermischt; G2 bilanziert die Kette zwischen ihnen (Abschnitt 4 E.9). Korrektur gegenüber früheren Dokumentständen: „205 Entscheidungszeitpunkte“ ist falsch; 205 sind die Roots der LR-Zelle einschließlich 62 Roots ohne Entscheidung; Indikatoren sind an den 143 Entscheidungen gesetzt, die Pfadreferenz an allen 205 Roots [Datei e0_entscheidungen.csv].

---

## 4. Die Verarbeitungsschritte im Detail

Jeder Schritt in derselben Gliederung: **Zweck · Input · Umsetzung (Funktionen, Konstanten, Ausführen) · Output · Beispiel · Entscheidungen und Begründung · Wissenschaftlicher Bezug · Grenzen · Thesis · Nachweis.** Alle Pfade relativ zu `02_BL_events/` (A–D) bzw. `03_IDS/` (E); Ausgaben unter `pipeline_output/` (kurz `po/`) bzw. `03_IDS/output/`. Hilfsschritte sind kürzer gehalten.

### A. Datenerhebung und Referenzbildung

#### A.1 Aufnahme am Raspberry Pi (`capture_baseline.sh`, `capture_event_final.sh` v13) — Live/Pi, produktiv

- **Zweck.** Je Aufruf ein Run: gleichzeitiger Mitschnitt von eth0 (tshark) und Zigbee-Kanal 11 (nRF-Sniffer), Handlungsprotokoll per Tastendruck, in B/D zusätzlich der Long-Poll-Client; Versuchsplan mit variierten Halte- und Pausenzeiten.
- **Input.** Argumente `<ID> <RUN>`; Hardware eth0, `/dev/ttyACM0`; Controller 192.168.4.25:8444 [Code capture_baseline.sh:19–24]. Ereignisruns: Typ und Mindestabstand aus der ID (E-W 90 s, Sensor 0x748c; E-S 60 s; E-M 220 s, Sensor 0x7995; COMBI 220 s), Konfiguration aus dem letzten Buchstaben, 5 Trials (COMBI 4) [Code capture_event_final.sh:200–241].
- **Umsetzung.** Vorab `check_api_state` (35 s tshark auf Port 8444: bei B/D muss Verkehr da sein, bei A/C nicht) [Code capture_baseline.sh:94–126]; `tshark -i eth0 -a duration -w` plus `timeout DURATION python3 nrf802154_sniffer.py --channel 11 --capture` [Code :203–215]; Labels `action,epoch` mit `date +%s.%N` (Pi-Uhr) [Code :128–131]; Hold-Pläne E-W je Run fest (z. B. B:2 = 15 28 40 120 5 s), Gap-Pläne variiert (90–150 s), Shock-Gaps 60–110 s, Motion-Gaps 220–290 s, Post-Roll 60 s für alle Klassen, Vorlauf 45 s [Code capture_event_final.sh:247–432, :88–103]; Long-Poll-Start vor dem API-Check, Abbruch bei bestehender 8444-Verbindung [Code :587–641]; Live-QC: nächster 52-B-Frame des Sensors binnen ±1,5 s um ein Fensterlabel, Bewegungsmelder-Frame in [−10; +15] s [Code :1088–1287]. **Ausführen:** nur am Pi, `sudo ./capture_baseline.sh B-A 1` bzw. `./capture_event_final.sh E-W-B 1`. Nicht Teil der Offline-Pipeline.
- **Output.** `dataset/<group>/<ID>/runNN/` mit den beiden pcaps, `labels.csv`, `qc.csv`, in B/D `longpoll_events.jsonl` und `longpoll_process.log`, bei v13 `hold_plan.csv`, `gap_plan.csv`, `*_trial_qc.csv`.
- **Beispiel.** E-W-B run02: `labels.csv` Trial 1 `window_open 1787673191.065`, `window_close …209.741`; `hold_plan.csv` geplant 15 s, gemessen 18,675 s; `gap_plan.csv` geplant 90/130/105/150, gemessen 93,1/133,2/106,8/152,2 s; `qc.csv` 2634 eth0-Pakete, 1192 Zigbee-Frames, 27 rohe 52-B-Anker, 1860 Pakete auf 8444, alles OK [Datei].
- **Entscheidungen.** Gap-Variation gegen Protokoll-Konfundierung, einheitlicher Post-Roll 60 s, damit die Fensterlänge kein Klassensignal wird, Spiegelung der A/C-Pläne aus B/D: im Skript begründet [Code :94–101, :286–289]. Unbegründet im Code: Vorlauf 45 s, Toleranz 1,5 s, MIN_DURATION, Hold-Werte 5/15/28/40/120 s (nur „balanciert“).
- **Wissenschaftlicher Bezug.** Grundlage aller FF; die festen Haltezeiten erzeugen die in FF1.1 sichtbare Konfundierung Zustand × Haltezeit (Abschnitt 4 D.11). Der Pi als Router + Client + Messpunkt begründet, warum Event-Interception am lokalen Pfad nicht passiv beobachtbar ist (Beobachter = Empfänger).
- **Grenzen.** Labels sind Tastendruckzeiten (Versatz zur Meldung −2,97…+8,64 s). Ältere Runs stammen von früheren Skriptversionen (23 ohne `gap_plan.csv`); 14 Runs tragen die Long-Poll-Datei unter dem Standardnamen `longpoll_events_baseline.jsonl`; in 9 Baselines liegt eine Long-Poll-Datei, obwohl `capture_baseline.sh` keinen Client startet (Herkunft aus dem Code nicht ersichtlich [unklar]). Die Zigbee-pcap trägt keine Software-/Firmware-Version.
- **Thesis.** Kap. 4 (Versuchsaufbau, Aufnahmematrix) ist ausgearbeitet; zu ergänzen: Client = curl-Skript ohne Erneuerung (nicht `boschshcpy`), Abonnementdauer 24 h, E7-Runs außerhalb der Matrix. Tabelle der Hold-/Gap-Pläne gehört in den Anhang.
- **Nachweis.** `capture_event_final.sh:200–432, 587–641, 1088–1391`; `dataset/events/E-W-B/run02/*`; Prüfung `check_capture_meta.py`.

#### A.2 Long-Poll-Client (`start_longpoll.sh`) — Live/Pi, produktiv, unverändert

- **Zweck.** Zweite Referenzquelle: was der Controller über die lokale API an einen authentifizierten Client meldet; zugleich erzeugt er den A3-Verkehr auf tcp/8444.
- **Input.** Client-Zertifikat unter `~/bosch-api/`, URL `https://192.168.4.25:8444/remote/json-rpc`, Ausgabepfad [Code :4–14].
- **Umsetzung.** Ein `RE/subscribe` (api-version 3.12) liefert die Poll-ID; Endlosschleife `RE/longPoll [POLL_ID, 30]` je Aufruf ein neuer curl-Prozess = neue TLS-Verbindung; jede Antwort als JSON-Zeile mit `received_epoch = time.time()` [Code :24–85]. Keine Erneuerung des Abonnements, kein Retry; nach 24 h antwortet der Controller mit Fehler −32001 im 1,33-s-Takt (B-LONG, E7).
- **Output.** `longpoll_events*.jsonl` (eine Zeile je Antwort), Prozesslog mit `Subscription ID:`.
- **Beispiel.** E-W-B run02: `received_epoch 1787673189.9044`, `ShutterContact … OPEN`; eth0-Spur: Zigbee-Frame 24 um …189.787, 663-B-TLS-Record vom Controller 7,7 ms später, Klartext-Empfang 110 ms nach dem Record, dann FIN/RST und neuer Handshake (nächster Poll) [Datei prepared/eth].
- **Entscheidungen.** Timeout 30 s und Protokollversion im Code unbegründet; die Takte 31,31 s (Leerlaufzyklus) und 1,33 s (Fehlerschleife) sind Folge dieses Clients und bestimmen die FF2-Schwellen.
- **Wissenschaftlicher Bezug.** FF1.2 (Position A3), FF2 (Zustellreferenz, Pfadreferenz, A3-Signaturen); der Verfall nach 24 h ist der reale Nichtzustellungsmechanismus von E7.
- **Grenzen.** `received_epoch` ist Client-Zeit nach curl-Rückkehr; Gerätezeit nur für LatestMotion verfügbar (Verzug Median 0,151 s). Ein Transportfehler beendet den Client (`set -euo pipefail`).
- **Thesis.** Kap. 4/5: Client und Zeitstempel beschreiben, Abonnementverfall nennen; Kap. 8: Takte als Herkunft der Schwellen.
- **Nachweis.** `start_longpoll.sh:24–85`; `build_api_ground_truth.py`; `helper_ground_truth.py` J1–J14.

#### A.3 Zigbee-Sniffer (`sniffer_file/nrf802154_sniffer.py`) — Live/Pi

Nordic-Extcap-Skript; schreibt klassisches pcap (Snaplen 255, DLT 230 wpan-nofcs, Zeit in µs) [Code :245–269]. Zeitbasis: Pi-Uhr beim ersten Frame, danach Sniffer-Timer mit Überlaufkorrektur [Code :102–145]. Das ist die Ursache der Drift von −165 ppm gegen die Pi-Uhr (Abschnitt 4 C.4). Thesis: Kap. 5 „Zeitbasis“ (ausgearbeitet).

### B. Datenaufbereitung (Stufen 0–4a, `run_pipeline.py`)

**Ausführen (aus `02_BL_events/`):** `python run_pipeline.py` (alle Stufen 0–4a, Abbruch beim ersten Fehler), `--ab 3a` ab einer Stufe, `--pruefen` danach alle zehn Helper plus `tests/test_invarianten.py`, `--nur-pruefen` nur Prüfungen [Code run_pipeline.py:25–51]. Voraussetzungen: Python 3.12, `tshark`/`capinfos` 4.6.6 im PATH, Profile `angreifer` und `zigbee_gt`.

#### B.1 Stufe 0: Metadaten (`extract_fields/extract_metadata.py`) — eingefroren

- **Zweck.** Vollständigkeitsreferenz: `capinfos` je Rohdatei, Datei wird jedes Mal neu geschrieben (idempotent).
- **Input.** Alle `*.pcap`/`*.pcapng` unter `dataset/` mit genau 4 Pfadebenen (`identify_capture`) [Code utils/utils.py:31–66].
- **Umsetzung.** `capinfos -T -m -Q -K -P`, Spaltenauswahl `KEEP`, Dezimalkomma-Normalisierung, zusätzlich IDB-Snaplen aus pcapng, SHA-256 je Datei [Code :79–135]. **Ausführen:** `python extract_fields/extract_metadata.py`.
- **Output.** `po/extracted/metadata/capture_meta.csv` (21 Spalten: `packet_count`, `duration_s`, `file_type`, `encapsulation`, `time_precision`, `snaplen`, `sha256`, …).
- **Beispiel.** E-W-B run02 ETH0: pcapng/ether/ns, 2634 Pakete, 1085,44 s, Dumpcap 4.4.15; ZIGBEE: pcap/wpan-nofcs/µs, Snaplen 255, 1192 Frames, 1078,72 s. Gesamt 92 Zeilen (90 FF1 + 2 E-V-B run01), Σ 445 446 Pakete im FF1-Datensatz; `strict_time_order=False` nur in 5 ETH0-Dateien (B-B run04, B-D run01, B-LONG, E-M-B run04, E-S-B run02) [Datei].
- **Entscheidungen.** Neu schreiben statt anhängen (Audit P2-1) [Doku Docstring]; keine Schwellen.
- **Bezug / Grenzen.** Vollständigkeit der Extraktion (Stufe 1 prüft Zeilen = `packet_count`). Stufe 0 (22.10., `extracted_at` 16:05:03Z) und Stufe 1 (28.09. für die 90 FF1-Dateien, 22.10. nur für E-V-B run01) stammen aus verschiedenen Läufen; Konsistenz nur über Manifest-Vergleich.
- **Thesis.** Kap. 5 „Technische Eigenschaften der Rohaufnahmen“ (ausgearbeitet); Zahlen aus `zahlen.tex`.
- **Nachweis.** `check_capture_meta.py` (Zeilen = pcaps, Namensschema, SHA, Kanal-Invarianten), `helper_analysis.py`; Tests `test_rohdaten_vollstaendig`, `test_capture_meta_eindeutig`.

#### B.2 Stufe 1: Paketextraktion ohne Schlüssel (`extract_fields/extract_packets.py`) — eingefroren

- **Zweck.** Je Rohdatei eine CSV mit einer Zeile je Paket, genau die Sicht eines passiven Beobachters ohne Netzwerkschlüssel.
- **Input.** Rohdateien; Sollzahlen aus `capture_meta.csv`; Feldlisten `utils/fields.py`.
- **Umsetzung.** `tshark -r <pcap> -C angreifer -T fields -E occurrence=a -E aggregator=|` (bei ETH0 zusätzlich `tcp.desegment_tcp_streams:FALSE`, damit eine Zeile ein Paket bleibt) [Code :41–76]; Streaming über Popen; Idempotenz über Manifest (Kopfzeile, Zeilenzahl, tshark-Version, Profil, Argumente) [Code :169–205]; Exit 2 bei Zeilenabweichung. **Ausführen:** `python extract_fields/extract_packets.py` (überspringt, was zum Manifest passt).
- **Output.** `po/extracted/{eth,zigbee}/<cond>/<run>/<cond>_<run>_{ETH0,ZIGBEE}.csv`; `extraction_manifest.csv`. Spalten ETH0 (29): Provenienz + `frame_number, frame_time_epoch, frame_len, frame_cap_len, eth_src/dst/type, ip_src/dst/proto/len, tcp_srcport/dstport/stream/flags/len/seq, tcp_analysis_retransmission, tls_record_content_type/opaque_type/length, udp_srcport/dstport, dns_qry_name`. Spalten ZIGBEE (33): Provenienz + `frame_number, frame_time_epoch, frame_len, wpan_frame_length, wpan_frame_type, wpan_cmd, wpan_security, wpan_ack_request, wpan_pending, wpan_pan_id_compression, wpan_version, wpan_src/dst_addr_mode, wpan_seq_no, wpan_dst_pan, wpan_src16, wpan_dst16, wpan_src64, wpan_dst64, zbee_nwk_frame_type, zbee_nwk_cmd_id, zbee_nwk_radius, zbee_nwk_seqno, zbee_nwk_src/dst, zbee_sec_counter, zbee_sec_src64, zbee_sec_key_id` [Code fields.py:11–75]. Ohne Schlüssel sind `zbee_nwk_cmd_id`, `wpan_src64`, `wpan_dst64` immer leer [Datei].
- **Beispiel.** E-W-B run02 Frame 24 (das Öffnen in Trial 1): 52 B, Datenframe 0x0001, PAN 0x3dda, 0x748c → 0x0000, Security-Counter 46492, EUI-64 des Kontaktsensors im Security-Header, Key-ID 0x01; Frame 25 ist der 3-B-ACK [Datei].
- **Entscheidungen.** Profil ohne Schlüssel (Begründung im Code und README: Stufe 1 = Angreifersicht; mit Schlüssel wäre nur `zbee_nwk_cmd_id` befüllt, am Archivvergleich 45/45 geprüft); Desegmentierung aus; Versionsabhängigkeit der Retransmission-Markierung dokumentiert [Code :34–40, :59–61, :181–183].
- **Wissenschaftlicher Bezug.** Definiert die Informationsmenge, auf der FF1.1/FF1.2 und die FF2-Indikatoren beruhen (Metadaten: Längen, Zeiten, Kopffelder, Counter). Der Security-Counter steht unverschlüsselt im Header und ist deshalb Funkindikator (`a1_funk`).
- **Grenzen.** Schlüssellosigkeit wird nur indirekt geprüft (leere `zbee_nwk_cmd_id`); eine geänderte Profilkonfiguration (Decode-As) würde das Manifest nicht erkennen.
- **Thesis.** Kap. 5 „Paketextraktion ohne Netzwerkschlüssel“, Feldtabelle im Anhang (vorhanden).
- **Nachweis.** `analysis_pipeline/extract_fields/helper.py` (Struktur, leere Spalten, Zigbee-Invarianten: 1 PAN, 3 Kurzadressen, alle MAC-Kommandos Data Request, ≤ 127 B, ACK 3 B); Tests `test_extraktion_ohne_schluessel`, `test_extraktion_einheitlich`.

#### B.3 Stufe 2a: Gültigkeitsfenster (`prepare/build_run_index.py`) — eingefroren

- **Zweck.** Je Run der Zeitbereich, den beide Kanäle abdecken; alles außerhalb ist nicht beurteilbar.
- **Umsetzung.** Zeit als `int(Decimal(text)·1e9)` (float64 löst bei 1,79e9 nur ≈ 240 ns auf) [Code :42–48]; `valid_from = max(erster eth0, erster Zigbee)`, `valid_to = min(letzter eth0, letzter Zigbee)`; fehlender Kanal oder leerer Schnitt → `usable=False` [Code :100–125]; Verluste `loss_start/end` [Code :134–135]. **Ausführen:** `python prepare/build_run_index.py`.
- **Output.** `po/prepared/run_index.csv` (25 Spalten, u. a. `valid_from_ns`, `valid_to_ns`, `valid_duration_s`, `loss_total_s`).
- **Beispiel.** E-W-B run02: Zigbee startet 5,03 s später und endet 1,68 s früher → Fenster = Zigbee-Spanne 1078,72 s [Datei]. Gesamt: 46/46 usable (45 FF1 + E-V-B run01), Verlust 0–7,51 s (Median 2,18 s) [Datei].
- **Entscheidungen.** Decimal statt float, keine Sortierung (Rücksprünge nur µs) im Docstring begründet; Rundung auf 6 Nachkommastellen unbegründet.
- **Bezug / Grenzen.** Jede Rate und Exposition (FF1 Alerts/h, FF2 31,06 h) bezieht sich auf dieses Fenster. Ein stiller Kanal verkürzt das Fenster künstlich (bis ≈ 7,8 s Randeffekt beim 7,5-s-Poll-Takt).
- **Thesis.** Kap. 5 „Gemeinsames Gültigkeitsfenster“ (ausgearbeitet).
- **Nachweis.** `helper_run_index.py` (Fensterregel, Verlustbilanz, Paketzahl = capinfos).

#### B.4 Stufe 2b: Aufbereitete Pakete (`prepare/build_prepared_packets.py`) — eingefroren

- **Zweck.** Sortieren, ganzzahlige ns-Zeit, auf das Fenster beschneiden, Funkwiederholungen markieren (nicht löschen).
- **Umsetzung.** `epoch_ns`, stabile Sortierung mit Zählung der Rückwärtsschritte, Beschnitt inklusive Ränder, `t_rel_s`, `iat_s`, `pkt_index`; Retransmission = zweites Vorkommen von `(wpan_src16, zbee_sec_counter)` [Code :66–131]. **Ausführen:** `python prepare/build_prepared_packets.py`.
- **Output.** `po/prepared/{eth,zigbee}/<cond>/<run>/…csv` (ETH0 33, ZIGBEE 38 Spalten), `prepare_manifest.csv`.
- **Beispiel.** E-W-B run02 Zigbee: 1192 → 1192 Zeilen, 1 Retransmission (Frames 484/485, Counter 46507, 2,84 ms Abstand); eth0 2634 → 2620 (8 vor, 6 nach dem Fenster). Gesamt 445 446 → 444 914 (532 = 0,12 % verworfen), 73 Retransmissions [Datei].
- **Entscheidungen.** Konsequenzen K1/K2/K12/K29 (`docs/PIPELINE_KONSEQUENZEN_K1-K36.md`). Inkonsistenz: Retransmissionsschlüssel über Kurzadresse, während die Zigbee-Referenz EUI-64 nutzt (folgenlos: eine PAN, drei feste Kurzadressen).
- **Bezug.** Grundlage aller Merkmale, Indikatoren und Analysen; Grenze: Retransmissions bleiben in den Daten und werden in jedem Schritt eigens ausgeschlossen.
- **Thesis.** Kap. 5 „Zeitliche Normalisierung“ (ausgearbeitet).
- **Nachweis.** `helper_prepared_packets.py` P1–P15 (Bilanz, Sortierung, Fenster, eth0-Pause ≤ 10,5 s, Retransmission trägt gleiche Sequenz und Länge); `test_extraktion_ohne_schluessel`.

#### B.5 Stufe 3a: Handlungsreferenz (`prepare/build_ground_truth.py`) — eingefroren, nur Referenz

- **Zweck.** Tastendruck-Labels als Handlungsebene der Referenz; Prüfung gegen das Gültigkeitsfenster.
- **Umsetzung.** Zwei Labelformate; `capture_start/end` übersprungen; `SENSOR_EVENTS` window_open/close, motion, shock; `CONTEXT_MARKERS` app_open/close; unbekannte Aktion → Exit 2; keine Toleranzen [Code :37–50, :131–161]. **Ausführen:** `python prepare/build_ground_truth.py`.
- **Output.** `po/prepared/ground_truth/events.csv` (eine Zeile je Handlung, `epoch_ns`, `in_valid_window`), `run_gt.csv` (`has_labels`, `has_longpoll_gt`, Zähler je Klasse).
- **Beispiel.** E-W-B run02 Trial 1 `window_open 1787673191065293216`, Rand 49,2 s; Run: 5 open, 5 close, Long-Poll vorhanden. Gesamt 222 Sensorereignisse + 4 Marker, 0 außerhalb des Fensters [Datei].
- **Grenzen.** `has_longpoll_gt` ist Dateiexistenz, nicht Inhalt; Kontextmarker ohne `trial`.
- **Thesis.** Kap. 5 „Manuelles Handlungsprotokoll“ (ausgearbeitet).
- **Nachweis.** `helper_ground_truth.py` I1–I11 (u. a. I11: Long-Poll genau in B/D-Konfigurationen).

#### B.6 Stufe 3b: Zustellreferenz (`prepare/build_api_ground_truth.py`) — eingefroren, nur Referenz

- **Zweck.** Jede Meldung, die der Controller dem Client zugestellt hat, mit Empfangszeit; in B/D die primäre Referenz der Sensormeldungen und die FF2-Zustellreferenz.
- **Umsetzung.** Alle `longpoll_events*.jsonl` je Run; je `result`-Objekt eine Zeile; `SENSOR_SERVICES` ShutterContact/VibrationSensor/LatestMotion, `SYSTEM_SERVICES` SoftwareUpdate/BatteryLevel, Rest `unknown`; `received_epoch_ns` via Decimal; mehrere Dateien je Run werden zu einer Run-Zeile aggregiert (E7) [Code :55–65, :135–158]. **Ausführen:** `python prepare/build_api_ground_truth.py`.
- **Output.** `api_events.csv` (`service, kind, device_id, state_value, received_epoch_ns, …`), `api_run_gt.csv`.
- **Beispiel.** E-W-B run02: ShutterContact OPEN, `received_epoch_ns 1787673189904402300` (118 ms nach dem Funkframe); Run 26 Meldungen (10 Kontakt, 16 Vibration) zu 10 Labels. Gesamt 283 Meldungen in 29 Runs (276 Sensor, 4 System, 3 unknown) [Datei].
- **Bezug.** `ref_zustellung` in FF2; Nullkontrolle: Statusreports ohne Zustandswechsel erzeugen keine Zustellung (Baselines nur System-/unknown-Meldungen) [Datei]. In E7 ist eine fehlende Zustellung genau das erwartete Signal.
- **Grenzen.** Zeitbasis Pi nach curl; in E7 ist `api_events` zwar geschrieben, aus `eval_events` aber ausgeschlossen (Referenz dort aus Zigbee). Fehlerantworten (`error` statt `result`, in E7 die −32001-Antworten) werden still übersprungen [Code :109–110], die Nichtzustellung ist in `api_events.csv` nur als Fehlen sichtbar. Zeilen außerhalb des Gültigkeitsfensters bleiben erhalten (`in_valid_window=False`); seit dem 29.10. enthält `E-V-B/run01/longpoll_events_erneuert.jsonl` den Log des bis 27.10. weitergelaufenen Clients (273 841 Zeilen, 7 `result`-Objekte, 1 nach Fensterende), ein Neulauf der Stufe 3b verändert deshalb `api_events.csv` für E-V-B run01.
- **Thesis.** Kap. 5 „Sensormeldungen der lokalen API“ (ausgearbeitet; Abonnementdauer und „Statusreports ohne Zustellung“ ergänzen).
- **Nachweis.** `helper_ground_truth.py` J1–J14 (Zeilen = JSONL-Objekte, Alternieren OPEN/CLOSED, Gerätezeit nur LatestMotion).

#### B.7 Stufe 3b': Funkreferenz aus entschlüsseltem Zigbee (`prepare/build_zigbee_ground_truth.py`) — eingefroren, nur Referenz

- **Zweck.** Unabhängige Referenz der Sensormeldungen aus dem Funk selbst (für A/C-Runs ohne Client, für E7, und als Abnahme der API-Referenz); Counter-Lücken als Beobachtungsverlust.
- **Input.** Zigbee-pcaps; Wireshark-Profil `zigbee_gt` mit Schlüssel (nur hier) [Code :78].
- **Umsetzung.** tshark mit fester Feldliste (`zbee_zcl_ias.zone.status`, APS-Typ/Cluster, Counter, EUI-64), keine Nutzdaten in der Ausgabe; Geräte über EUI-64 (Kontaktsensor `18:fc:26:…:1c:50`: Bit 0 Kontakt, Bit 1 Erschütterung; Bewegungsmelder `00:0d:6f:…:cb:e4`: Bit 0 Bewegung) [Code :86–96]; Meldung nur bei APS-Data auf Cluster 0x0500 mit Zonenstatus; Wechsel = XOR mit dem Vorzustand (Start 0, erster Frame `startannahme`), Statusframe ohne Wechsel zählt als Supervisionsbericht; Retransmission über (EUI, Counter); Lücke `counter > prev+1` (bis `COUNTER_JUMP=100`) setzt `zeit_unsicher` [Code :204–257]. Abnahmekonstanten `ABNAHME_DT −0,1…1,5 s`, Ausschluss GEN/COMBI/E7 [Code :106–113]. **Ausführen:** `python prepare/build_zigbee_ground_truth.py` (ggf. `ZIGBEE_GT_PROFILE=<name>`).
- **Output.** `zigbee_events.csv` (Statuswechsel mit `frame_number`, `sec_counter`, `zone_status`, `zeit_unsicher`), `zigbee_counter_gaps.csv`, `zigbee_run_gt.csv`.
- **Beispiel.** E-W-B run02 Frame 24: ShutterContact OPEN, Counter 46492, Zonenstatus 0x0031; Run 26 Meldungen = 26 API-Meldungen, 2 Statusframes ohne Wechsel, keine Lücke. Gesamt 430 Meldungen, 12 Counter-Lücken (je 1 Frame; 9 Bewegungsmelder, 3 Kontakt), 422 Statusframes ohne Wechsel; Abnahme gegen API in 27 Referenzruns: 231 von 234 eins zu eins, Verzug Frame→API −0,020 … 1,299 s (Median 0,107 s) [Datei, nachgerechnet].
- **Entscheidungen.** IAS-Zone-Kodierung und EUI-64 statt Kurzadresse im Docstring begründet; Toleranz −0,1/1,5 s aus Messung; `COUNTER_JUMP` Konvention; Startzustand 0 nicht gesondert belegt (32 Startannahmen).
- **Wissenschaftlicher Bezug.** Zwei unabhängige Referenzquellen mit Abnahme gegeneinander sind die methodische Grundlage der Ankertabelle (FF1) und der dreiteiligen FF2-Referenz; die Counter-Lücken sind die Referenz für `a1_funk` (FF2.1) und die Blindfleck-Aussage „Funkverlust nur rückblickend“.
- **Grenzen.** Die Referenz hängt am selben Sniffer wie die Erkennung: ein verlorener Frame ist auch in der Referenz verloren (in A/C keine Lücke, Z9). Für E7 bildet diese Quelle die Referenz trotz laufendem Client.
- **Thesis.** Kap. 5 „Sensormeldungen aus dem entschlüsselten Zigbee-Verkehr“ (ausgearbeitet, Tabelle IAS-Bits vorhanden); Docstring-Zahlen 28/254/251 sind veraltet (jetzt 27/234/231).
- **Nachweis.** `helper_zigbee_ground_truth.py` Z1–Z9; Tests `test_zigbee_gt_vollstaendig_entschluesselt`, `test_zigbee_gt_ohne_nutzdaten`, `test_baselines_ereignisfrei`.

#### B.8 Stufe 3c: Bewertungsreferenz (`prepare/build_eval_reference.py`) — eingefroren, nur Referenz

- **Zweck.** Meldungsebene (API bzw. Zigbee) mit der Handlungsebene (Labels) verbinden; Episoden und Herkunft der Erschütterungen bestimmen; eine Referenzquelle je Run.
- **Umsetzung.** Quelle `api`, wo Long-Poll und nicht E7, sonst `zigbee` (`ZIGBEE_REFERENZ = E7_BEDINGUNGEN`); `match_labels`: Kandidat bei |Δt| ≤ `MATCH_TOLERANCE_S = 15 s`, gierig nach kleinstem Abstand, jede Seite höchstens einmal; `classify_episodes`: VIBRATION_DETECTED → `onset`, Klasse `shock_from_open/close`, wenn in den letzten `COUPLING_WINDOW_S = 5 s` ein Kontaktwechsel lag, sonst `shock_standalone`; NO_VIBRATION → `restore` [Code :59, :89, :104, :124–226]. **Ausführen:** `python prepare/build_eval_reference.py`.
- **Output.** `eval_events.csv` (23 Spalten: `event_id`, `event_class` (6 Klassen), `event_role`, `episode_id`, `reference_source`, `label_*`, `match_delta_s`, …).
- **Beispiel.** `E-W-B_run02_0001` window_open, Referenzzeit = API-Empfang, Label 1,161 s **nach** der Meldung; `_0002` induzierte Erschütterung 2,084 s nach dem Öffnen (`shock_from_open`, `onset`), `_0004` deren Rückstellung. Gesamt 432 Zeilen, alle 222 Labels zugeordnet, 130 Episoden (80 induziert, 50 eigenständig), Episodendauer Median 30,05 s [Datei].
- **Entscheidungen.** 15 s aus den gemessenen Maxima (7,5/3,3/8,6 s) mit Reserve; 5 s aus der Lücke zwischen 3,25 s (letzte induzierte) und ∞ (im Code mit 130/80/50 begründet und nachgerechnet bestätigt); Referenzzeit = Zustellzeitpunkt (0,116–0,626 s nach Gerätezeit bei LatestMotion).
- **Wissenschaftlicher Bezug.** Legt fest, was ein „Zielereignis“ ist (FF1-Nenner 197) und was Folgeereignis ist (induzierte Erschütterung, Rückstellung); die Episodenlogik erklärt die Mehrdeutigkeit, die FF1.1 misst.
- **Grenzen.** Rein zeitliche Herkunftsklassifikation; zwei Zeitbasen (`time_source`); ein Label ohne Meldung bleibt stumm (nur in Z8/W15 sichtbar).
- **Thesis.** Kap. 5 „Bildung der Bewertungsreferenz“ (ausgearbeitet, zwei Tabellen).
- **Nachweis.** `helper_eval_reference.py` W1–W19 (u. a. W9 Zweitimplementierung der Herkunft, W16 Meldung ohne Frame ⇒ Zählerlücke); `test_eval_reference_eine_quelle_je_run`.

#### B.9 Stufe 3d: Sperrintervalle (`prepare/build_busy_intervals.py`) — eingefroren, nur Referenz

- **Zweck.** Zeiten, in denen keine Negativbeispiele gezogen werden dürfen (Nullverteilung „clean idle“).
- **Umsetzung.** `sensor_report` [t−60 s, t+150 s] um jede Referenzmeldung; `sniffer_loss` um jede Counter-Lücke; `no_reference` ganzer Run ohne Referenz; Beschnitt auf das Fenster [Code :72–73, :131–153]. **Ausführen:** `python prepare/build_busy_intervals.py`.
- **Output.** `busy_intervals.csv` (444 Intervalle: 432 + 12 + 0; frei 39,97 h = 83,5 %, davon 95,7 % aus Baselines) [Datei].
- **Entscheidungen.** PRE = Fensterbreite, POST „großzügig wegen Nachlauf“ (K30); der konkrete Wert 150 s unbegründet.
- **Bezug / Grenzen.** Definiert die Negativklasse von Problem A (FF1.1 Fehlalarmbilanz). Rückstellungen und Supervisionsberichte in Baselines sind nicht gesperrt (gewollt: Normalverkehr).
- **Thesis.** Kap. 5 „Ausschlussbereiche“ (ausgearbeitet).
- **Nachweis.** `helper_busy_intervals.py` B1–B9 (B6/B7: kein Label, keine Meldung in freier Zeit); Tests `test_counter_luecken_gesperrt`, `test_kein_run_mit_ereignissen_ohne_referenz`.

#### B.10 Stufe 4a: Verkehrsumfang (`analysis_pipeline/analyze_traffic.py`) — eingefroren

Kennzahlen je Run und Kanal (pcap → extract → cut → window, Raten, Funkverlust über Zählerlücken je EUI-64, eth0-Pausen-Heuristik 12,0 s) → `po/analysis/traffic_volume.csv` (92 Zeilen: 90 FF1 + 2 E-V-B run01, alle Prüfspalten 0) [Datei]. Zigbee-Rate 0,61/0,88/1,22 Pakete/s, eth0 0,60/2,14/3,11 Pakete/s (min/Median/max) [Datei]. Thesis: Kap. 5/6 Datengrundlage (Makros in `zahlen.tex`). Hinweis: der Pausen-Detektor hat zwei Schwellen (12,0 s hier, 10,5 s im Helper P11); `loss_frames` zählt alle Knoten (35) gegenüber 12 Sensorlücken in 3b'.

### C. Analyse der Netzwerkaufnahmen (`NEW_analysis_captures/`)

Nicht in `run_pipeline.py`; Aufruf einzeln aus `02_BL_events/`: `python NEW_analysis_captures/analyze_baseline.py`, dann `python NEW_analysis_captures/analyze_events.py` (bricht ohne Bezug ab), optional `analyse_clock_drift.py` → `analyse_drift_sensitivitaet.py`.

#### C.1 Gemeinsamer Kern (`analyse_kern.py`) — eingefroren

- **Zweck.** Eine Definition für alles, was Baseline- und Ereignisanalyse, Merkmalsbildung und Problem B gemeinsam brauchen: Einordnung jedes Frames, Blockzerlegung auf eth0, Takte, Kandidatengeneratoren, Kanalkopplung.
- **Umsetzung (die tragenden Definitionen, alle [Code]).** Einordnung U1: Zigbee-Rahmenart aus `wpan_frame_type`/`wpan_cmd` (Data Request = 0x04), Rolle je Kurzadresse über EUI-64 (`lerne_kurzadressen`); eth0-Dienst aus Ports (tcp_443, tcp_8444, dns_53, ntp_123, nicht_ip, sonstige), Sicht A3 = Controller beteiligt, A2 = ohne tcp_8444 [:623–931]. **Blockpause je Dienst** aus dem Tal der Abstandsverteilung (Histogramm auf `TAL_KANTEN` 10^(−4…3), Klassen < 0,1 % leer, Schwelle = geometrische Mitte des breitesten Tals): gelernt tcp_443 1,778 s, tcp_8444 0,237 s [:1735–1772; Datei baseline_bezug.json]. **Block** = Pakete eines Dienstes derselben TCP-Verbindung ohne Pause > Blockpause; je Block Nutzlast vom/zum Controller, SYN/Ende, Handshake, `angeschnitten`; **robuste Klasse** = (nutzlast_vom, nutzlast_zum) mit Toleranz ±1 B zum häufigsten Vertreter [:2458–2772]. **Taktkatalog T**: Reihen (Polls je Knoten, Austausch-Signaturen, Rundrufe, Blockklassen), `periode_s` = Median, taktfest wenn (q75−q25)/Median ≤ 0,05 [:3153–3329]. **Generatoren KR** [:3500–3531]: A1 `zigbee_laenge` = Datenframe eines Sensorknotens mit `frame_len ∈ (52,)`; A3 `lp_zyklus` = vollständige tcp_8444-Verbindung, deren Blockklassenfolge vom Leerlaufzyklus `4226|1551 > 781|1457 > 787|31` abweicht, verankert am ersten abweichenden Block; A2 `cloud_block` = tcp_443-Block außerhalb der Takt-Verbindung, nicht angeschnitten, Nutzlast > 0, Klasse nicht in der Hintergrundliste (17 Klassen). **K1 Kanalkopplung**: Treffer, wenn ein Block in [t − tol, t + tol] beginnt; `KOPPLUNG_TOLERANZ_S = 0,5` (D6) [:356, :3612–3713]. `ACK_FRIST_NS = 100 ms` [:367].
- **Output.** Keine eigene Datei; Funktionen für Baseline/Ereignis/Features/Problem B.
- **Entscheidungen.** 52 B als Kandidatenlänge aus der Primärsignaturmessung (384/384 ok-Anker sind 52 B); D6 ±0,5 s mit Messzahlen im Kommentar (225/228 A3-Referenzblöcke in ±0,5 s, 227 in ±1 s, 228 in ±2 s; A2 ±2 s nur scheinbar besser) [:342–355], bestätigt durch `events_folgeverkehr.csv` [Datei]. Toter Code: `fasse_ueber_runs_zusammen` (NotImplementedError), `GATEWAY_IP` unbenutzt, `LUECKE_EINGRENZEN=False`-Zweig unerreichbar; `helper_baseline.py` ist ein nicht importiertes Ad-hoc-Skript.
- **Wissenschaftlicher Bezug.** Kap. 6 (Charakterisierung): Block, Takt, Hintergrund und Leerlaufzyklus sind die beobachteten Primitive, auf denen A2/A3-Kandidaten und die FF2-Schwellen (31,31 s, 10 s) beruhen.
- **Grenzen.** Blockpause aus 13 Baselines; bei kleinen Fit-Mengen instabil (tcp_443 1,0 vs. 1,78 s je Falte, Abschnitt D.4). Testbed-Konstanten (MAC/IP des Controllers) nur zur Einordnung.
- **Thesis.** Kap. 6 Methode (Blockzerlegung, Takte) mit **einer** Abbildung des Leerlaufzyklus und einer Tabelle der taktfesten Reihen (aus `baseline_takte.csv`) wäre ein echter Mehrwert; Generatoren als Definition in Kap. 7.
- **Nachweis.** `analyse_kern.py:340, 356, 367, 1735–1772, 2458–2772, 3153–3329, 3500–3531`; `baseline_bezug.json`.

#### C.2 Baseline-Analyse und eingefrorener Bezug (`analyze_baseline.py`) — eingefroren

- **Zweck.** Den Ruhezustand beschreiben und den Bezug (Blockpause, Klassenvertreter, Hintergrundliste, Leerlaufzyklus) aus den 13 Baselines lernen und einfrieren.
- **Input.** `run_index.csv` (nur `B-*`), Paketdateien; Referenz nur zur Prüfung der Ereignisfreiheit (S2) und zur Markierung von Sonderintervallen (S3: Systemmeldungen, Update-Download, App-Sitzung, Client-Fehlerschleife, Cloud-Neuaufbau, Sniffer-Verlust).
- **Umsetzung.** Schritte U1, S3, Z2 (Knoten/Takte), Z3 (Längen/Austausch), Z4 (Zähler), E2 (Blöcke), E3 (Verbindungen), T, KR, K1, F2 (Konfigurationstest); jede Kennzahl im Umfang „alles“ und „ohne Sonderintervalle“ [Code :828–904]. **Ausführen:** `python NEW_analysis_captures/analyze_baseline.py`.
- **Output.** `po/analysis_new/baseline/baseline_*.csv`, **`baseline_bezug.json`** (`gelernt_aus` alle 13 Runs; Parameter TAL_ANTEIL 0,001, NUTZLAST_TOLERANZ 1, TAKT_STREUUNG 0,05, TAKT_MIN 3, TAKT_VERB_MIN 0,8).
- **Beispiel.** Leerlaufzyklus B-B run02 Verbindung 2: Block `4226|1551` (SYN, Handshake) → `781|1457` → `787|31` (Ende), Beginn bei 6,55 / 7,59 / 37,66 s; taktfest tcp_8444 31,30–31,32 s, tcp_443 `35|31` 10,001 s (Lebenszeichen), `aufbau takt-verbindung` ≈ 300 s, ntp 2048 s [Datei baseline_takte.csv]. A1-Kandidaten in Baselines nur B-LONG (12) und B-LONG-A (6), 0,5/h; A3 78 in B-LONG (74 × `4226|1551 > 1630|1488` = Fehlerschleife) [Datei].
- **Entscheidungen.** Bezug nur aus Baselines (nie aus Ereignisruns); Sonderintervalle gelten für beide Kanäle; 29 Sonderintervalle markiert [Datei]. F2: nur die App-Achse trennt Konfigurationen (A2 Bytes/h, Kandidaten/h), die Client-Achse nirgends [Datei baseline_konfiguration.csv].
- **Wissenschaftlicher Bezug.** FF1.2 (A2 ist nur mit App ereignisgekoppelt), FF2.1 (Takte als Schwellenherkunft), Kap. 6.
- **Grenzen.** 13 Baselines, davon nur zwei lang; Hintergrundliste hängt an der Taktfestigkeit über alle Fit-Baselines.
- **Thesis.** Kap. 6 „Baseline-Verkehr“ (teilweise ausgearbeitet; „40-Sekunden-Beobachtungsfenster“ dort ist veraltet); Quelle `docs/baseline_analyse_uebersicht.md` (§6 enthält verworfene IDS-Regelideen, nicht übernehmen).
- **Nachweis.** `analyze_baseline.py:183–185, 343–548, 572–783, 843–904`; `baseline_bezug.json`, `baseline_takte.csv`, `baseline_kandidaten.csv`.

#### C.3 Ereignisanalyse und Ankertabelle (`analyze_events.py`) — eingefroren

- **Zweck.** Ereignisverkehr beschreiben; Bezug nur anwenden; die **Ankertabelle** als Bindeglied zwischen Referenz und Funkframe erzeugen.
- **Input.** 30 Ereignisruns des Entwicklungssatzes (unbekannte Bedingung → Abbruch; GEN/COMBI/E7 ausgeschlossen) [Code :149–156, :217–238]; `baseline_bezug.json`; Referenzdateien.
- **Umsetzung.** Schritt A: je `eval_events`-Zeile der zeitlich nächste freie Frame aus `zigbee_events.csv` mit gleichem Dienst/Zustand binnen 10 s (`ANKER_TOLERANZ_NS`); `anchor_status` ok / zeit_unsicher / kein_zigbee; `ereignisart` primaer / folge_induziert / folge_restore; `primaer_event_id` [Code :389–619]. Schritt P (Primärsignatur: Austausch ab Anker), N (Pollnachlauf, Episode), F (nächster A3-/A2-Kandidat binnen 5 s, A3 zusätzlich über API gepaart), V (Vergleich Baseline/Ereignis) [Code :722–1730]. **Ausführen:** `python NEW_analysis_captures/analyze_events.py`.
- **Output.** `po/analysis_new/events/events_anker.csv` (390 Zeilen: primaer 200, folge_restore 120, folge_induziert 70; ok 384, zeit_unsicher 4, kein_zigbee 2), `events_primaersignatur.csv`, `events_folgeverkehr.csv`, `events_episode.csv`, `events_vergleich.csv`, `events_kandidaten_zeitpunkte.csv`.
- **Beispiel.** `E-W-B_run02_0001` window_open: Anker Frame 24 (…189.787), `api_minus_zigbee 0,118 s`, ok, nächstes abhängiges Ereignis +2,045 s (induzierte Erschütterung), Episode bis 19,73 s [Datei]. Primärsignatur: alle ok-Anker 52 B; open/close/shock `K>C:52 C>K:43` (in der Baseline 18-mal = 2-h-Berichte), motion eigene Signatur (47/49, nie in der Baseline) [Datei]. Folgeverkehr A3: 228 ok-Anker mit Referenzblock, Versatz −0,356 … +1,115 s, Median −0,033 s, 77 % negativ (Erklärung: Drift, Abschnitt C.4) [Datei].
- **Entscheidungen.** Ankertoleranz 10 s und Kontext 10/40 s als Konstanten; die D6-Zahlen im Kernkommentar stammen aus diesem Schritt.
- **Wissenschaftlicher Bezug.** FF1.1 (Primärsignatur identisch für drei Klassen → Mehrdeutigkeit), FF1.2 (Versatz Funk → A3/A2), FF2 (Ankertabelle ist die Referenz `anker_ok` für Oracle-Roots, Fehlerbilanz und G2).
- **Grenzen.** Ankertabelle hängt an beiden Referenzquellen; zeitunsichere Anker (4) und Meldungen ohne Frame (2) sind sichtbar, aber ausgeschlossen.
- **Thesis.** Kap. 6 „Sensorereignisse“ (Platzhalter) → Primärsignatur-Tabelle (`ff1_primaersignatur.csv`), Versatzverteilung Funk→A3 als Abbildung (aus `events_folgeverkehr.csv`); Kap. 7 nur Verweis.
- **Nachweis.** `analyze_events.py:389–619, 1242–1436`; `events_anker.csv`, `events_folgeverkehr.csv`; Kommentar-Diskrepanz: `analyze_events.py:191` „−0,43 s“ ist Block-minus-API, nicht der Anker-Versatz (−0,356 s).

#### C.4 Zeitbasis und Drift (`analyse_clock_drift.py`, `analyse_drift_sensitivitaet.py`, `models/drift_sensitivitaet_stufe2.py`) — QC

- **Zweck.** Messen, wie stark die Sniffer-Uhr gegen die Pi-Uhr läuft, und prüfen, ob das irgendeine Aussage ändert; nichts korrigieren.
- **Umsetzung.** Je Run Theil-Sen über (Laufzeit seit erstem Zigbee-Frame, Versatz) mit Referenz in Rangfolge A3-Paket > A2-Block > API; belastbar bei n ≥ 5, MAD ≤ 5 ms, KI ≤ 30 ppm [Code analyse_clock_drift.py:148–204]. Sensitivität Stufe 1: Zeitachsen im Speicher umrechnen (V0 muss den Ist-Zustand reproduzieren, sonst Abbruch); Stufe 2 bis zur Vorhersage.
- **Ergebnis.** 14 belastbare Fits, Median **−165,1 ppm** (−179,5 … −155,8); erwarteter Versatz 15 min −0,15 s, 24 h −14,3 s [Datei drift_je_run.csv, drift_erwartung.csv]. Wirkung: D6-Abdeckung 225/228 unverändert; A3-Versatz-Median −0,033 → +0,016 s (die scheinbare „Antwort vor dem Frame“ ist Drift); kein Ereignisfenster ändert ein Merkmal; Macro-F1 in 13 von 42 Set-Modell-Paaren um ≤ 0,022 geändert; A1 (nur Zigbee-Zeit) unberührt [Datei urteil.csv, stufe2/kennzahlen.csv].
- **Entscheidungen.** `KOPPLUNG_TOLERANZ_S` wurde vor der Driftmessung festgelegt und danach nicht geändert; keine Korrektur in der Pipeline (Begründung: Aussagen driftinvariant).
- **Bezug / Grenzen.** Jede Cross-Layer-Zeitangabe (A3-Latenz 0,248 s, mit Drift 0,30 s; FF2-Fenster) ist über zwei Uhren gemessen. In B-LONG (24 h) wächst der Versatz auf ≈ 14 s; betrifft nur Roots ohne Zustellung.
- **Thesis.** Kap. 5 „Zeitbasis“ (ausgearbeitet). Kap. 7/8 nur Verweis plus ein Satz zur Sensitivität.
- **Nachweis.** `qc/clock_drift/*`, `docs/clock_drift_qc.md`, `helper_clock_drift.py`.

### D. FF1: Ereignisrekonstruktion

**Warum zwei Probleme.** Problem A misst die **Separierbarkeit** der Klassen auf Referenz-Fenstern (Oracle-Segmentierung: das Fenster liegt um einen bekannten Frame). Problem B misst die **Rekonstruktion im laufenden Strom** ohne Referenz (Kandidat → Klasse → Nachverarbeitung) mit denselben Modellen und Merkmalen. Die Differenz der beiden trennt Fehler aus begrenzter Information in den Metadaten von Fehlern der Verarbeitung (Lücke G3 der Lückenmatrix). Problem B liefert das FF1-Ergebnis; Problem A ist Grundlage und Nullvergleich.

**Ausführen Problem A (aus `02_BL_events/`):** `python features/build_windows.py` → `features/build_features.py` → `features/make_feature_set.py` → `models/build_folds.py` → `models/fold_bezug.py` → `models/train_eval.py` (Hauptlauf Variante `kern`) → `models/train_eval.py --variante kern+abstand --sichten a1` (ebenso `kern+history`, `kern+abstand+history`) → `models/robustheit.py`.

#### D.1 Fensterbildung (`features/build_windows.py`) — eingefroren

- **Zweck.** Festlegen, welche Zeitabschnitte Merkmalsvektoren werden und welches Label sie tragen.
- **Umsetzung.** Ereignisfenster D1 = `[Anker − 0,5 s; Anker + 4,5 s)` (`VOR_NS`, `NACH_NS`) für jede primäre Zielmeldung mit Anker ok und ohne Counter-Lücke im Fenster; Folgemeldungen bekommen kein Fenster. Negativfenster: `hn_bericht_52b` (jeder 52-B-Sensor-Datenframe, der nicht gesperrt ist), `hn_austausch` (erster Frame eines Austauschs anderer Länge), `idle_raster` (5-s-Kacheln ab Fensterbeginn); Vorrang in dieser Reihenfolge; verworfen bei Sperre, Rand, Überlappung; jede bekannte Meldung in einem Negativfenster → Abbruch [Code :165–166, :268–452].
- **Output.** `po/features/_windows/windows.csv`: 194 Ereignisfenster (49 open, 48 close, 47 motion, 50 shock) + 27 964 Negativfenster (637 hn_austausch, 18 hn_bericht_52b, 27 309 idle_raster) = 28 158; 6 Ereignisfenster verworfen (3 Counter-Lücke, 3 zeitunsicher) [Datei].
- **Beispiel.** `E-W-B_run02_w00001` window_open, Start …189.287, Ende …194.287, `clean_positive`, eine eigene Folgemeldung im Fenster. Die 18 `hn_bericht_52b` sind genau die 2-h-Berichte aus B-LONG/B-LONG-A; in Ereignisruns sind alle 52-B-Berichte gesperrt [Datei].
- **Entscheidungen.** D1 „entschieden 02.10.2026“ (Kommentar); Grundlage: Nachlauf der Polls 5,5/6,9 s (Median) und 5-s-Fensteranteile des Taktkatalogs; Ableitung nur in `docs/ereignis_analyse_uebersicht.md` §5 und `problem_a_freeze.md`. Negativfenster an Frames verankert, damit die Fensterlage kein Artefakt ist (Docstring).
- **Wissenschaftlicher Bezug.** FF1.1: Oracle-Segmentierung ist der Nullvergleich für den Strom; die Negativklasse mit „harten“ Frames (2-h-Berichte) macht den Hintergrund als Fehlerquelle messbar (Lücke G2/G3).
- **Grenzen.** Ereignisfenster liegen um einen bekannten Frame (Oracle-Anteil, im Spaltenverzeichnis als `offline_oracle_only` geführt); nur 18 harte Negative aus zwei Baselines.
- **Thesis.** Kap. 7 Methode „Fensterbildung“ kurz (ein Absatz + Zahlen); die Fensterzahlen als Tabelle (Klasse × Konfiguration).
- **Nachweis.** `build_windows.py:165–176, 268–485`; `qc/windows/*`; Tests `test_fenster_im_gueltigkeitsbereich`, `test_negativfenster_disjunkt`, `test_negativfenster_ohne_meldung_und_ohne_luecke`.

#### D.2 Merkmalsbildung (`features/build_features.py`) — eingefroren

- **Zweck.** Eine Zeile je Fenster, jedes Merkmal genau einmal definiert; dieselbe Funktion `funkmerkmale` wird in Problem B und im Live-Tracker aufgerufen.
- **Umsetzung.** Fokus-Knoten-Regel: Sender des ersten nicht wiederholten Sensor-Datenframes im Fenster, sonst Sender des ersten Data Requests, sonst kein Fokus [Code :369–404]. Alle Zeitmerkmale beziehen sich auf das Fokusereignis. Die **13 Merkmale `kern+abstand`** [Code :408–447; Datei a1_pooled/manifest.json]: `n_k2c_52`, `n_k2c_51`, `n_k2c_43`, `n_k2c_sonst` (Datenframes Knoten→Koordinator je Länge), `n_c2k_43`, `n_c2k_48`, `n_c2k_sonst` (Koordinator→Knoten), `zweiter_52_vorhanden`, `n_polls` (Data Requests), `erster_poll_s`, `poll_abstand_median_s`, `n_ack_pending` (Data Requests, deren ACK binnen 100 ms das Pending-Bit trägt), `zweiter_52_abstand_s`. Weitere Gruppen (nicht im Hauptmodell): `a1_history` (`dt_voriger_52_s`, Rückblick 65 s), `a2` (`a2_n_kandidaten`, `a2_kandidat_in_toleranz`), `fusion` (`fusion_a2/a3_bei_fokus`), `a3_regel` (`a3_nutzlast_bei_fokus`), QC. Verboten als Merkmal: Meta-, Zeitstempel-, Adressspalten [Code :556–561]. **Ausführen:** `python features/build_features.py`.
- **Output.** `po/features/_roh/merkmale_roh.csv` (28 158 × 39), `merkmale_spalten.csv` (Gruppe, `im_modell_erlaubt`, `requires_fold_fit`, Verfügbarkeit offline/live).
- **Beispiel.** `E-W-B_run02_w00001` (open): n_k2c_52 = 2, n_c2k_43 = 2, zweiter_52_vorhanden = 1, n_polls = 8, erster_poll_s 0,498, poll_abstand_median_s 0,499, n_ack_pending 2, zweiter_52_abstand_s 2,045 (= die induzierte Erschütterung). Hard Negative `B-LONG_run01_w01379` (2-h-Bericht): n_k2c_52 = 1, n_c2k_43 = 1, n_polls = 9, erster_poll_s 0,498, zweiter_52 = 0. Rasterfenster `B-B_run01_w00001`: alles 0 außer n_polls = 1 [Datei].
- **Entscheidungen.** Merkmale sind Zähler und Zeiten aus Kopffeldern, bewusst ohne Nutzlastwerte von A2 (konfigurationsabhängig, D5); History verworfen, obwohl OOF besser (Argument: kodiert das Versuchsraster, `problem_a_freeze.md` §4); die Wahl von `kern+abstand` fiel **nach** den OOF-Ablationen (Design-Leakage, eingeräumt).
- **Wissenschaftlicher Bezug.** FF1.1: Die Merkmale erfassen genau die Unterscheidungsinformation (zweiter Frame = induzierte Erschütterung; Poll-Kette), die bei identischer Primärsignatur übrig bleibt. Erklärbarkeit: Logit-Zerlegung in `ff1_haltezeit5.py` (Abschnitt D.11).
- **Grenzen.** NaN-Struktur ist klassenabhängig (`zweiter_52_abstand_s` bei shock 100 % NaN) und wird per Median imputiert; ACK-Zuordnung bei mehreren ACKs nimmt den ersten.
- **Thesis.** Kap. 7 Methode: Merkmalstabelle (13 Zeilen: Name, Definition, Begründung) **ist Pflicht**; Fokus-Regel ein Absatz.
- **Nachweis.** `build_features.py:369–447, 531–563`; `qc/features/features_fokus.csv`, `features_nan.csv`; `merkmale_spalten.csv`.

#### D.3 Feature-Sets, Falten, Bezug je Falte (`make_feature_set.py`, `models/build_folds.py`, `models/fold_bezug.py`) — eingefroren

- **Zweck.** Pools und Spaltenvarianten je Sicht/Konfiguration definieren; Cross-Run-Falten mit Gewichten; den Kandidatenbezug je Falte nur aus Trainings-Baselines lernen (kein Lecken des Bezugs).
- **Umsetzung.** Sets `a1_{A,B,C,D,pooled}`, `a2_*`, `fusion_a1a2_*`, `fusion_a1a3_{B,D,pooled_BD}`; Varianten kern (12), kern+abstand (13), kern+history, kern+abstand+history [Code make_feature_set.py:96–161]. Falten: A/C/D je 2 (run01 → 1, run02 → 2), B 4 (run0i → i), pooled 2 (A/C/D run01 + B run01/03 → 1); Baselines reihum; `fit_bezug` = Baselines außerhalb des Tests; Gewichte `1/(5·n_Klasse)` [Code build_folds.py:122–221]. `fold_bezug`: Selbsttest (Bezug aus allen 13 Baselines muss `baseline_bezug.json` gleichen, Matrix zellengleich `merkmale_roh.csv`), dann je Falte `lerne` (E2, T, KR) und `wende_an` [Code fold_bezug.py:114–196].
- **Output.** `po/features/<set>/manifest.json`, `_folds/folds.csv`, `gewichte.csv`, `schemata.json`, `_folds/bezug/<schema>_f<falte>.json`, `matrix/merkmale_<kennung>.csv` (12 verschiedene Bezüge für 14 Falten).
- **Entscheidungen.** Falten nach Run (kein Run in Training und Test); Gewichte klassenbalanciert statt run-balanciert (Faktor > 5000, Docstring); Bezug lernt aus Baselines aller Konfigurationen (dokumentiert).
- **Bezug / Grenzen.** Cross-Run-Evaluation ist die Mindestbedingung für FF1-Kennzahlen; die Blockpause tcp_443 schwankt je Falte (1,0 vs. 1,78 s), betroffen sind nur A2-/Fusionsspalten (bis 56 Fenster), nie A1 oder A3.
- **Thesis.** Kap. 7 Evaluationsdesign: Faltenschema als kleine Tabelle; Gewichte ein Satz.
- **Nachweis.** `qc/folds/folds_runs.csv`, `folds_bezug.csv`; Prüfungen im Code (kein Testrun im Fit) [Code build_folds.py:178–189; fold_bezug.py:188–196].

#### D.4 Problem A: Training und Auswertung (`models/train_eval.py`, `models/robustheit.py`) — eingefroren / QC

- **Zweck.** Je Set und Falte drei Verfahren auf der Trainingsfalte anpassen, auf der Testfalte vorhersagen (out of fold), Macro-F1 über fünf Klassen.
- **Umsetzung.** D7 Regelbaseline (Blätter nach `n_k2c_52`/`n_k2c_51`, Blattklasse = größte Gewichtssumme) [Code :137–152]; LR `C = 1`, `max_iter 5000` auf `StandardScaler`-Werten (L2/multinomial über sklearn-Defaults) [Code :127, :369–380]; RF 500 Bäume, `min_samples_leaf 2`, `max_features sqrt`, Seed 20261002 [Code :124–126]; Median-Imputation nur aus der Trainingsfalte; `sample_weight = w·n` [Code :342–358]. Metriken: Precision/Recall/F1 je Klasse, Macro-F1 = nanmean [Code :261–276]. `robustheit.py`: Seeds 1–5, verschachtelte Wahl (LR C ∈ {0,1; 1; 10}, RF leaf ∈ {1, 2, 5}) ohne Übernahme [Code robustheit.py:82–87, :243–247].
- **Output.** `po/evaluation/problem_a/{vorhersagen,metriken_set,metriken_klasse,metriken_falte,konfusion,idle_gruppen,d7_blaetter}.csv`, `lauf.json`; `ablation_<variante>/`; `robustheit/`.
- **Ergebnis [Datei].** a1_pooled, kern (12 Merkmale): LR 0,768 (close-Recall 0,31), RF 0,749, D7 0,690. **kern+abstand (13): LR 0,866** (open 0,90, close 0,625, motion 1,0, shock 0,92, idle 0,9994), RF 0,834, D7 0,690; A 0,804, B 0,841, C 0,870, D 0,899. kern+history 0,891, kern+abstand+history LR 0,933 / RF 0,943 (verworfen). Seeds 1–5 RF 0,838–0,842; nested LR 0,872 (C = 0,1 häufig gewählt), RF 0,852. Hard Negatives: 0 von 18 2-h-Berichten als idle (alle Modelle); Konfusion close → shock 16.
- **Beispiel.** `E-W-B_run02_w00001`: a1_pooled d7/lr/rf → window_open; `B-LONG_run01_w01379` (2-h-Bericht) → shock (alle A1-Modelle) [Datei vorhersagen.csv].
- **Entscheidungen.** Parameter fest, keine Suche (Docstring); LR Hauptmodell, weil bei `kern+abstand` in allen fünf a1-Sets über RF; D7-Blätter am ganzen Entwicklungssatz entworfen (Docstring). Beides nach OOF-Einsicht (Freeze-Dokument räumt „keine vollständig unabhängige Evaluation“ ein).
- **Wissenschaftlicher Bezug.** FF1.1: Separierbarkeit als Obergrenze; Schließen ist auch bei Oracle-Segmentierung die schwache Klasse (Informationsgrenze, nicht Verarbeitung). G5 (Regel vs. ML) als Aspekt: D7 0,69 vs. LR 0,87.
- **Grenzen.** Design-Leakage (Varianten-/Modellwahl); kleine Sets (A/C/D ≈ 5 Fenster je Klasse und Falte); keine Tests für `evaluation/problem_a/*` in `test_invarianten.py` (nur Abbruchbedingungen im Skript).
- **Thesis.** Kap. 7 Ergebnisse: Tabelle Macro-F1 je Variante × Modell (pooled) **und** je Klasse für kern+abstand; Konfusion close/shock als Tabelle; Robustheit ein Absatz. Status E ausweisen.
- **Nachweis.** `train_eval.py:124–152, 342–384`; `ablation_kern+abstand/metriken_set.csv`; `robustheit/*.csv`; `docs/problem_a_freeze.md`.

**Ausführen Problem B (aus `02_BL_events/`, in dieser Reihenfolge):** `python problem_b/build_candidates.py` → `eval_candidates.py` → `classify_candidates.py` → `dedup_eval.py` → `build_candidates_a2.py` → `eval_a2.py` → `build_candidates_a3.py` → `eval_a3.py` → `fusion_a1a3.py` → `fusion_a1a2.py` → `train_final.py` → `live_modell.py --export` → `replay_test.py` → `train_final_holdout.py`; `eval_holdout.py` und `eval_combi.py` nie erneut ausführen (GEN/COMBI sind einmalig geöffnet; Tests fixieren die SHA-256).

#### D.5 A1-Kandidatenstrom und Regel R1 (`problem_b/build_candidates.py`, `regeln.py`) — eingefroren

- **Zweck.** Kandidaten im laufenden Zigbee-Strom ohne jede Referenz; je Kandidat Kontext und die 13 Merkmale mit dem Kandidaten als Fokus; R1 trennt Roots von unmittelbaren Folgekandidaten.
- **Umsetzung.** Kandidat = Datenframe 0x0001 an den Koordinator von einem Sensorknoten, `frame_len = 52`, keine Retransmission [Code build_candidates.py:128–137]; Kontext `[t − 0,5 s; t + 4,5 s]`, `funkmerkmale(…, fokus=(adresse, t))` [Code :158–159]; Knoten anonym `k1, k2, …` nach Reihenfolge des ersten Auftretens [Code :156]. **R1** (`R1Knoten`): Kandidat < 4,5 s nach dem letzten Root desselben Knotens ist `immediate_followup` und verschiebt den Root nicht [Code regeln.py:35–53]. **Ausführen:** `python problem_b/build_candidates.py`.
- **Output.** `po/problem_b/kandidaten_roh.csv` (457 Kandidaten in 43 Runs; 339 Roots, 118 Follow-ups), `kandidaten_runs.csv` (Dauer, Kandidaten je h).
- **Beispiel (E-W-B run02, Knoten k1).** k00004 (100,0 s, Root, Rückstellung), **k00005 (160,9 s, Root, Trial 2 Öffnen: n_k2c_52 = 2, zweiter_52 = 1, Abstand 1,87 s, n_polls 8)**, k00006 (162,8 s, Follow-up = induzierte Erschütterung), **k00007 (190,9 s, Root, Trial 2 Schließen: n_k2c_52 = 3)**, k00008/k00009 (Follow-ups), k00010 (223,2 s, Root, Rückstellung) [Datei kandidaten_gt.csv].
- **Entscheidungen.** 52 B = Definition der harten Negativen aus Problem A; R1 = Kontextlänge, Befund 118 markiert, 0 Ziele (Abbruch in `eval_candidates`, wenn ein Ziel markiert würde); zeitbasierte Rückstellregel hier bewusst nicht (Docstring); eingefroren 02.10.2026.
- **Wissenschaftlicher Bezug.** FF1.1 (Strom statt Oracle-Fenster; kontinuierliche Erkennung mit Fehlalarmen je Zeit, Lücke G2); Candidate Recall ist **definitorisch 1,0**, weil der Referenzanker selbst ein 52-B-Frame ist (Tautologie, in G2 ausgewiesen).
- **Grenzen.** Ein verlorener Frame ist weder Kandidat noch Referenz; `kontext_vollstaendig` wird nur gekennzeichnet.
- **Thesis.** Kap. 7 Methode „Kandidat und R1“ (ein Absatz, die Regel als Pseudocode); Tabelle Kandidaten/Roots/Follow-ups je Bedingung ist entbehrlich, die Zahl 457/339/118 im Text reicht.
- **Nachweis.** `build_candidates.py:128–198`; `regeln.py:18–53`; Tests `test_kandidatenstrom_ohne_referenz_und_adressen`, `test_r1_unterdrueckt_kein_zielereignis`; Replay: Streaming = Offline, 0 Abweichungen [Datei replay_vergleich.json].

#### D.6 Referenz anhängen (`problem_b/eval_candidates.py`) — eingefroren, nur Referenz

Zuordnung „genau der Frame“ (`kandidat_ns == anker_ns`) → `gt_typ` ∈ {`ziel:<klasse>`, `ziel_unsicher:*`, `folge_induziert`, `folge_restore`, `folge_motion_2`, `bericht_2h`, `ohne_referenz`} [Code :116–152]; der Strom bleibt unverändert (Test `test_bewertung_aendert_den_kandidatenstrom_nicht`). Verteilung: 197 sichere Ziele (49/49/49/50), 3 zeitunsicher, 119 Rückstellungen, 68 induzierte, 49 `folge_motion_2`, 18 2-h-Berichte, 3 ohne Referenz [Datei kandidaten_gt.csv]. Thesis: Kap. 7 Evaluationsdesign (Nenner 197; Rückstellungen und 2-h-Berichte als Nicht-Ziele definieren).

#### D.7 Klassifikation out of fold (`problem_b/classify_candidates.py`) — eingefroren

- **Zweck.** Roots je äußerer Falte mit den **unveränderten** Problem-A-Modellen klassifizieren (vor jeder Deduplizierung), Wahrscheinlichkeiten ohne Schwelle.
- **Umsetzung.** Training auf `features/a1_<schema>/features.csv` der Trainingsruns; Selbsttest: Vorhersagen auf den Problem-A-Testfenstern müssen den eingefrorenen exakt gleichen [Code :191–198]; Vorhersage auf den Roots der Testruns; jeder Root je Schema/Modell genau einmal [Code :220–226]. **Ausführen:** `python problem_b/classify_candidates.py`.
- **Output.** `po/problem_b/klassifikation/vorhersagen.csv` (p je Klasse), `ziele_klasse.csv`, `ziele_konfusion.csv`, `nichtziele.csv`, `restore_analyse.csv`, `je_falte.csv`.
- **Beispiel (pooled, LR, Falte 2).** k00005 open → window_open p = 0,99998; **k00007 close → window_open p ≈ 1,0 (falsche Klasse)**; k00004/k00010 Rückstellungen → shock; k00025 (Trial 5, Schließen 6,4 s nach dem Öffnen) → window_close 0,99998. Alle 18 2-h-Berichte nicht idle (LR 17 shock, 1 close) [Datei].
- **Bezug / Grenzen.** Stufe 2 der FF1-Fehlerzerlegung (169/197 richtig = 0,858; Verwechslungen close→shock 17/49). Wahrscheinlichkeiten unkalibriert.
- **Thesis.** Kap. 7 Ergebnisse: Konfusion an Zielen (4 × 4) als Tabelle; Satz zum Selbsttest.
- **Nachweis.** `classify_candidates.py:105–226`; Test `test_jeder_root_genau_einmal_out_of_fold`.

#### D.8 Deduplizierung B0 / B1_trigger (`problem_b/dedup_eval.py`, `regeln.py`) — eingefroren

- **Zweck.** Aus den Root-Vorhersagen den Meldungsstrom bilden und die Rückstellungen des Erschütterungszustands unterdrücken; Auswertung auf Ereignisebene.
- **Umsetzung.** `B1Knoten.schritt()` [Code regeln.py:91–109]: Zustand aktiv ab einem Root mit Vorhersage `shock` oder (`window_open`/`window_close` mit zweitem 52-B-Frame); ein weiterer Root desselben Knotens mit `29,9 s ≤ dt ≤ 33,6 s` zum Auslöser wird **unterdrückt** (keine Meldung, Zustand gelöscht); dt > 33,6 s → Zustand verfällt; ein unterdrückter Root aktiviert nichts. `b1_zustand` akzeptiert nur die vier beobachtbaren Spalten (sonst ValueError) [Code dedup_eval.py:99–116]. Kennwerte: Recall/Precision je Klasse, Macro-F1 über vier Zielklassen, Fehlalarme **eng** (Nicht-Ziel-Meldungen) und Baseline-Alerts je Stunde (38,72 h) [Code :124–209]. B1_previous_root nur als Sensitivität. **Ausführen:** `python problem_b/dedup_eval.py`.
- **Output.** `po/problem_b/dedup/meldungen.csv` (je Root `gemeldet`, `unterdrueckt`, `bezug_ns`; **die A1-Eingabe von FF2**), `klassen.csv`, `fehlalarme.csv`, `restore.csv`, `mehrfach.csv`, `je_falte.csv`, `b1_fehlerfaelle.csv`.
- **Ergebnis (pooled LR) [Datei].** | | B0 | **B1_trigger** | B1_previous_root | |---|---|---|---| | Macro-F1 | 0,735 | **0,807** | 0,818 | | Ziele richtig (197) | 169 | 168 | 168 | | Meldungen | 336 | 232 | 222 | | Fehlalarme eng | 139 | 37 (17 Rückst., 18 2-h, 2 o. Ref.) | 27 | | Fehlalarme weit (inkl. falsche Klasse) | 167 | 64 | – | | Baseline-Alerts/h | 0,465 | 0,465 | 0,465 | | Rückstellungen unterdrückt (118) | 0 | 101 | 111 | | Ziele fälschlich unterdrückt | 0 | 2 | 2 | | je Falte | 0,718/0,754 | 0,798/0,817 | 0,809/0,827 |. Je Konfiguration (LR, B1): A 0,728, B 0,790, C 0,859, D 0,815.
- **Beispiel.** k00005: Zustand vorher gelöscht (k00004 unterdrückt), gemeldet als window_open, aktiviert den Zustand (zweiter Frame). **k00007 (Schließen, 29,969 s nach k00005): fälschlich unterdrückt** (im Fenster), Folgefehler: k00010 (Rückstellung) wird gemeldet (shock), weil der unterdrückte Root nichts aktivierte. Korrekt unterdrückt: k00004 (dt 32,3 s). 2-h-Bericht `B-LONG_run01_k00001`: LR shock p = 0,577, gemeldet (alle 18) [Datei meldungen.csv, b1_fehlerfaelle.csv].
- **Entscheidungen.** Fenster 29,9–33,6 s aus den Rückstellungen des Entwicklungssatzes (30,00–33,52 s), eingefroren, **nicht out of fold** (Kommentar regeln.py:23–25). B1_trigger statt des numerisch besseren B1_previous_root per Prinzip (Zustand hat Auslöser und Dauer), ausdrücklich keine Auswahl nach Ergebnis (Docstring). Kein D8 (Fensterzustand), keine 2-h-Regel (Freeze).
- **Wissenschaftlicher Bezug.** FF1.1 (Nachverarbeitung als eigene Fehlerstufe; Zustandsregel gegen identische Signaturen, Kat. 1 der Literatur, HoMonit); FF1 Hauptkennzahl 0,807 und 0,465 Alerts/h (Lücke G2: Fehlalarme je Zeit).
- **Grenzen.** 45 von 118 Rückstellungen liegen 30,0–30,1 s (0,1 s über der Untergrenze); +0,2 s kostet 0,055 Macro-F1 (`ff1_sensitivitaet_b1.csv`); zwei Fehlalarm-Definitionen (eng 37, weit 64) nebeneinander; Baselines mit nur 18 Alerts.
- **Thesis.** Kap. 7 Methode: B1 als Pseudocode mit Begründung; Ergebnisse: Tabelle B0/B1 (Macro-F1, Ziele, Fehlalarme eng/weit, Alerts/h, unterdrückt) **ist die zentrale FF1-Tabelle**, plus Sensitivität der Untergrenze als Abbildung oder kleine Tabelle (Kap. 7 Diskussion).
- **Nachweis.** `regeln.py:26–27, 91–109`; `dedup_eval.py:99–209`; Tests `test_b1_nur_beobachtbare_groessen`, `test_b1_zeitfenster_eingefroren`; `docs/problem_b_freeze.md` Teil 1.

#### D.9 Sicht A2: Cloud-Blöcke (`regeln_a2.py`, `build_candidates_a2.py`, `eval_a2.py`) — eingefroren

- **Zweck.** Prüfen, ob der Cloud-Verkehr tcp/443 Sensorereignisse trägt: Generatoren G1 (`cloud_block` des Kerns), G2 (feste Taktabweichung: Blockabstand < 0,95 × Historienmedian, Historie 3–5), G3 (binäre LR auf sechs relativen Merkmalen je Falte); Klassenstufe `RegelA2` (1-NN auf der Nutzlast) [Code regeln_a2.py:46–93; eval_a2.py:116–138]. Referenzzuordnung ±0,5 s gierig.
- **Ergebnis [Datei a2/zusammenfassung.csv].** Ohne App (A/B): Candidate Recall 0 von 40 bzw. 78. Mit App: D G1 0,372 (205 Alerts, 176 Fehlalarme, 38/h Baseline), G2 0,469, G3 0,483; C+D combined G1 0,329, G2 0,449, G3 0,410; G3 PR-AUC 0,73–0,84. Latenz ≈ 2 s (Blockpause 1,78 s).
- **Entscheidungen.** Alle A2-Parameter laut Plan 05.10.2026 vorab festgelegt (Docstring); A2-Nutzlast bewusst kein ML-Merkmal (D5: konfigurationsabhängig).
- **Wissenschaftlicher Bezug.** FF1.2: A2 ist nur mit verbundener App ereignisgekoppelt und selbst dann mit hoher Fehlkandidatenrate (150–180/h); damit ist A2 für FF2 nur Kontext (`a2_luecke`, nie Veto). Negativbefund, der die Positionsaussage trägt (Lücke G4).
- **Grenzen.** Baseline mit App nur 0,74 h; G3 lernt mit D6 als Label.
- **Thesis.** Kap. 7 Ergebnisse FF1.2: eine Zeile je Generator in der Positionstabelle; Methode G1–G3 kurz (Negativbefund braucht keine Tiefe); Detail in `docs/problem_b_a2.md`.
- **Nachweis.** `eval_a2.py:116–298`; Tests `test_a2_historie_regeln`, `test_a2_g1_ist_der_generator_des_kerns`, `test_a2_training_ohne_testruns`.

#### D.10 Sicht A3: Long-Poll-Zyklus und Nutzlasttabelle (`regeln_a3.py`, `build_candidates_a3.py`, `eval_a3.py`) — eingefroren

- **Zweck.** Sensormeldungen aus dem lokalen Long-Poll-Verkehr (nur B/D) ohne Klartext erkennen: Kandidat = Verbindung, deren Blockfolge vom Leerlaufzyklus abweicht; Meldungsart aus der Nutzlast des abweichenden Blocks.
- **Umsetzung.** Kandidat `lp_zyklus` des Kerns mit `kandidat_ns` (Blockbeginn), `nutzlast_vom`, `entscheidbar_ns = bis_ns + 0,237 s`, `folge`, `sonderintervall` [Code build_candidates_a3.py:112–118]. **A3Tabelle**: je Nutzlast die Klasse mit größtem Gewicht aus den Trainingsruns der Falte (`RegelA3.lerne` aus Problem A), nur Meldungsarten, Gleichstand → unknown; unbekannte Nutzlast → `unknown` [Code regeln_a3.py:42–63]. **A3Folge**: `unknown` → abstain; `restore` → nie Alert; `shock` < 4,5 s nach einem open/close-Fenster → `followup`; sonst Alert [Code regeln_a3.py:66–91]. Referenz: Kandidat ↔ Anker gierig bei |Δ| ≤ 0,5 s; harte Abbruchbedingung: Label → Zigbee ohne API muss die Ankertabelle in jedem Run reproduzieren [Code eval_a3.py:119–170, 205–248]. **Ausführen:** `python problem_b/build_candidates_a3.py`, `python problem_b/eval_a3.py`.
- **Output.** `po/problem_b/a3/kandidaten_roh.csv` (**A3-Eingabe von FF2**), `kandidaten_runs.csv`, `kandidaten_gt.csv`, `tabelle.csv` (je Falte), `tabelle_alle_entwicklungsruns.csv`, `alerts.csv`, `unknown.csv`, `uebergaenge.csv`, `latenz_drift.csv`, `zusammenfassung.csv`.
- **Nutzlasttabelle (B+D, alle Falten gleich) [Datei].** 1004 window_open, 1006 window_close, 1037 motion, 1054 restore, 1060 shock, 1818 motion (+781), 1835 restore (+781), 1841 shock (+781). 1785/1787 (open/close +781) sind in keiner Tabelle (je ≤ 1 Beobachtung).
- **Ergebnis B+D [Datei a3/zusammenfassung.csv].** Candidate Recall 0,983 (115/117), **Macro-F1 0,975**, 117 Alerts / 114 richtig / 3 Fehlalarme, 0 Baseline-Alerts/h, 82 unknown (74 × 1630 B Fehlerschleife B-LONG), Latenz `entscheidbar − Anker` Median 0,248 s, q90 0,294, max 0,799 s (mit Drift 0,30 s). B: 0,974; D: 0,987.
- **Beispiel.** `E-W-B_run02_a3_0005`: Nutzlast 1004, Folge `4226|1551 > 781|1457 > neu 1004|31` → window_open, Versatz zum Anker −0,0101 s, entscheidbar +0,272 s; `a3_0007` 1006 → window_close (A3 benennt das Schließen richtig, das A1 als window_open sieht); `a3_0006` 1060 shock, Rolle followup (1,87 s nach dem Öffnen); `a3_0008` 1054 restore. **Unknown:** `E-M-B_run01_a3_0001` Nutzlast 1818 fehlt in Falte 1 → abstain (Ziel motion verloren); `E-W-B_run01_a3_0001` 1785 = 1004 + 781 → unknown (ohne Referenz in A3, in FF2 der einzige Zustellungsalarm) [Datei].
- **Entscheidungen.** Tabelle rein beobachtet, nichts abgeleitet (auch nicht „+781“), Docstring; Follow-up 4,5 s = R1-Kontext, gestützt durch induzierte Erschütterungen 1,24–3,09 s ohne Gegenbeispiel bis 4,5 s (`uebergaenge.csv`); Tabelle aller Entwicklungsruns nur für Holdout/Live/FF2, „damit wird hier nichts bewertet“.
- **Wissenschaftlicher Bezug.** FF1.2: Position A3 ist die genaueste und schnellste, setzt aber den Client voraus; die +781-B-Verschmelzung (Phase-2-Analyse 2) ist die mechanistische Grenze der Nutzlasttabelle (Lücke G4; Signaturbrüche an Zyklusgrenzen).
- **Grenzen.** Nutzlasten systemspezifisch; zwei Uhren; D explorativ (0,5 h Baseline); Tabelle aller 18 B/D-Ereignisruns ist für FF2 In-sample (Abschnitt 8.3).
- **Thesis.** Kap. 7 Methode: Leerlaufzyklus, Kandidat, Tabelle und Follow-up (kompakt, mit der Tabelle der 8 Nutzlasten); Ergebnisse in der Positionstabelle; Blockfolge-Beispiel als Abbildung wäre hilfreich (Kap. 6 oder 7).
- **Nachweis.** `regeln_a3.py:42–91`; `eval_a3.py:119–248, 334–342`; Tests `test_a3_tabelle_nur_aus_training`, `test_a3_regeln`, `test_a3_zielereignisse_ohne_api_bestimmt`, `test_a3_latenz_sensitivitaet_aendert_nichts`; `docs/problem_b_a3.md`.

#### D.11 Fusion A1+A3 und A1+A2 (`regeln_fusion.py`, `fusion_a1a3.py`, `fusion_a1a2.py`) — eingefroren

- **Zweck.** A1-Roots mit A3-Kandidaten zusammenführen und zwei feste Varianten berichten; A1+A2 als Negativkontrolle (ein Koinzidenzmerkmal).
- **Umsetzung A1+A3.** Paarung `paare(root_ns, a3_ns, 0,5 s)`: alle Paare |Δ| ≤ D6, engstes zuerst, eins zu eins; kausale Variante `paare_kausal` muss dieselbe Zuordnung liefern (Abbruch sonst) [Code regeln_fusion.py:53–96; fusion_a1a3.py:220–222]. Ausgang: klassifizierbarer A3 → **immer** A3-Klasse; A3 restore/followup → kein Alert; kein A3 oder unknown → **strict** kein Alert, **fallback** A1 nach B1_trigger [Code regeln_fusion.py:110–131]. Entscheidungszeit: `max(entscheidbar, root)` bei A3, sonst strict root + 0,5 s, fallback root + 4,6 s. Fehlalarm **weit** (jeder Alert, der kein richtig gemeldetes Ziel ist). **Ausführen:** `python problem_b/fusion_a1a3.py`, `python problem_b/fusion_a1a2.py`.
- **Output.** `po/problem_b/fusion_a1a3/roots.csv`, `zusammenfassung.csv`, `wechsel.csv`, `latenz.csv`, `a3_ohne_root.csv`, `zuordnung_qc.csv`; `fusion_a1a2/*`.
- **Ergebnis B+D (LR) [Datei].** A1_B1_trigger 0,801 (140 Alerts, 99 richtig, 41 FA weit, 0,462/h); **strict 0,987** (114/114/0 FA, 0 Baseline-Alerts/h, 3 Ziele ohne Alert, Latenz 0,248 s); **fallback 0,953** (131/117/14 FA = 12 2-h-Berichte + 2 ohne Referenz, 0,462/h). D: strict 0,987, fallback 1,0. Wechsel: 16 falsche Klassen → richtig, 2 kein Alert → richtig, 3 richtig → kein Alert (nur strict: 1818-unknown, zwei A3-Blöcke 0,98/1,11 s nach dem Anker). A1+A2: pooled 0,807 → 0,794 (Negativbefund).
- **Beispiel.** Trial 2 (E-W-B run02): k00005 ↔ a3_0005 → window_open (0,272 s nach Root); k00007 (A1 unterdrückt) ↔ a3_0007 → window_close (richtig); k00010 (A1-Fehlalarm shock) ↔ a3_0010 restore → kein Alert. Der Trial ist in beiden Varianten vollständig richtig [Datei roots.csv].
- **Entscheidungen.** D6 nicht neu optimiert (Sensitivität 0,45–0,75 s identisch, `ff1_sensitivitaet_d6.csv`); beide Varianten eingefroren, keine gewählt.
- **Wissenschaftlicher Bezug.** FF1.2 (Fusion derselben Meldekette an zwei Positionen, Lücke G4) und Vorlage von FF2: die kausale Paarung, D6 und die Entscheidungszeit sind in `03_IDS` wiederverwendet; IDS0 ist auf E0 das Residuum von strict (Abschnitt 8.5).
- **Grenzen.** strict verliert 3 Ziele; fallback erbt die 2-h-Berichte; nur B/D.
- **Thesis.** Kap. 7 Ergebnisse FF1.2: Positionstabelle (A1, A2, A3, A1+A3 strict/fallback je Menge) **ist die zweite zentrale FF1-Tabelle**; Fusionsregel als Pseudocode in der Methode.
- **Nachweis.** `regeln_fusion.py:53–131`; `fusion_a1a3/zusammenfassung.csv`, `wechsel.csv`; Tests `test_fusion_regeln`, `test_fusion_zuordnung_kausal`, `test_fusion_roots`; `docs/problem_b_a1a3.md`, `problem_b_a1a2.md`.

#### D.12 Finalisierung, Holdout, Stresstest, Live (`train_final.py`, `live_modell.py`, `train_final_holdout.py`, `eval_holdout.py`, `eval_combi.py`, `live_tracker.py`, `replay_test.py`) — eingefroren / Live

- **Zweck.** Ein finales LR an allen Entwicklungsfenstern (für Live und Holdout); alle Artefakte mit SHA-256 einfrieren; Holdout GEN und Stresstest COMBI genau einmal auswerten; nachweisen, dass der Streaming-Tracker die Offline-Pipeline exakt reproduziert.
- **Umsetzung.** `train_final`: Imputer → Scaler → LR auf 28 158 Fenstern; Manifest [Code :78–130]; `live_modell --export` schreibt die Parameter als JSON und beweist Gleichheit mit dem Pickle. `train_final_holdout`: `a1_pooled`/`a1_B`, A1+A2, RegelA2, A3-Tabellen primary (B+D, 18 Runs, 225 Kandidaten) und secondary (B); Manifest mit SHA aller Artefakte und Konstanten [Code :105–285]. `eval_holdout.werte_aus()`: Ströme ohne Referenz → Entscheidungen mit geladenen Artefakten → Referenz zuletzt → Kennzahlen mit Wilson-Intervallen; Öffnen nur mit bestandenem, bytegleich wiederholtem Trockenlauf, sauberem Arbeitsstand und Tag; `oeffnung.json` vor dem Laden [Code :647–800, :1079–1105]. `eval_combi` importiert `werte_aus` unverändert. `live_tracker`: Frame → Kandidat → R1 → Puffer → Merkmale → Modell → B1; Entscheidung bei `t0 + 4,6 s` [Code :73–168]. `replay_test`: Streaming = Offline über 43 Runs, 457 Kandidaten, 339 Roots, 9 Prüfpunkte, 0 Abweichungen [Datei replay_vergleich.json].
- **Ergebnis GEN (1 Run, 10 Ziele open/close) [Datei].** A1 LR B1 6/10 (4 Schließen/Öffnen → shock), RF 7/10, D7 3/10; A3 9/10 (ein Schließen mit 1787 B → unknown), 1 Fehlalarm; A1+A3 strict 9/9 (0 FA), **fallback 10/10 (0 FA)**; A2 0 Kandidaten. Wilson 9/10 [0,60; 0,98]. **COMBI (11 Ziele):** A1 7/11 (alle 4 Schließen im aktiven Vibrationszustand → shock), A3 und Fusion 11/11, 0 FA; B1 4/4 Rückstellungen unterdrückt, 0 Ziele unterdrückt.
- **Live (02./04.10.2026, keine Evaluation).** Funktionstest 11/11 Handlungen, 9/9 Rückstellungen unterdrückt; Stresslauf 12/12 Öffnen/Schließen im aktiven Vibrationszustand als shock (A3 nicht live angebunden); Nachspielen identisch. Kein 12-h-Leerlauf in `live_logs/`.
- **Entscheidungen.** primary/secondary beide berichtet; keine Auswahl nach Holdout (RF im Holdout besser, nicht gewählt). GEN: erste Öffnung 05.10. abgebrochen (`status: begonnen`, Rohdatenpfad), gültig ist der technische Rerun (gleiches Manifest, `tags: []`), durch Test auf SHA fixiert.
- **Wissenschaftlicher Bezug.** Einzige unabhängigen Bestätigungen von FF1 (Status U, n = 10 und 11): sie bestätigen den Mechanismus (Schließen im aktiven Zustand → shock bei A1; A3 und Fusion stabil), nicht die Rate.
- **Grenzen.** GEN ohne motion/shock/Baseline; COMBI 0,365 h; `macro_f1_observed` über 2–3 Klassen nicht mit dem 4-Klassen-Wert vergleichbar; Holdout dreimal berührt (`holdout_protokoll.md` Nachtrag).
- **Thesis.** Kap. 7 Evaluationsdesign: Freeze- und Öffnungsprotokoll (zwei Absätze, ehrlich inkl. Rerun); Ergebnisse GEN/COMBI als kleine Tabelle mit Wilson-Intervallen; Live als Nachspielbarkeitsnachweis (ein Absatz, Kap. 7 oder Anhang).
- **Nachweis.** `po/holdout/manifest.json`, `trockenlauf/pruefungen.csv`, `gen_technischer_rerun_rohdatenpfad/kennzahlen.csv`, `combi/kennzahlen.csv`; Tests `test_holdout_*`, `test_combi_*`, `test_replay_streaming_gleich_offline`; `docs/problem_b_gen.md`, `problem_b_combi.md`, `holdout_protokoll.md`.

#### D.13 FF1-Nachauswertung (`ff1_auswertung/*.py`) — aktiv, abgeschlossen 19.10.

**Ausführen (aus `02_BL_events/`):** `python ff1_auswertung/ff1_zustand_haltezeit.py` → `ff1_stufen.py` → `ff1_positionen.py` → `ff1_sensitivitaet.py` → `ff1_haltezeit5.py` → `test_ff1_auswertung.py` (14 Tests, nur lesend auf eingefrorenen Ausgaben, byteidentisch reproduzierbar). Ausgaben `po/evaluation/ff1/*.csv` (12 Dateien).

| Skript | Frage (FF) | Verfahren | Hauptbefund [Datei] | Thesis |
|---|---|---|---|---|
| `ff1_stufen.py` | FF1.1: Wo entstehen die Fehler? | Zerlegung Stufe 1 Kandidat (197 Ziele, Candidate Recall definitorisch 1,0) → Stufe 2 Klassifikation → Stufe 3 Nachverarbeitung; Gegenprobe gegen dedup/fusion mit Abbruch | Stufe 2: 169/197 (0,858; close→shock 17/49); Stufe 3 B1: 168 richtig, 27 falsche Klasse, 2 unterdrückt; FA weit 64 / eng 37; 0,465/h | Kap. 7 Ergebnisse: Stufentabelle (3 Zeilen) |
| `ff1_positionen.py` | FF1.2 | Beobachtung (eigener Block ±0,5 s) und Erkennung getrennt auf gemeinsamen Mengen D 39, B+D 117, C+D 79, pooled 197 | A3-Block 116/117 in B+D; A2 79/79 mit App, 0/118 ohne; Erkennung: A1 0,80–0,81, A3 0,975–0,987, strict 0,987, fallback 0,95–1,0, A2 0,33–0,48 | Kap. 7: Positionstabelle |
| `ff1_zustand_haltezeit.py` | FF1.1 Zustand × Haltezeit | Zustand = Bit 1 des Zonenstatus vor dem Kandidaten (Referenz), Haltezeit über Label-Trial; Primärsignatur × Klasse | close richtig: Zustand aktiv 9/27 (26/27 ohne zweiten Frame) vs. inaktiv 21/22; nach Haltezeit ~5 s 9/10, ~15 s 0/10, ~28 s 2/10, ~40 s 9/9, ~120 s 10/10; Signatur `K>C:52 C>K:43` identisch 49/49/49 | Kap. 7 Diskussion FF1.1: Stratumtabelle + Signaturtabelle |
| `ff1_sensitivitaet.py` | Robustheit B1/D6 | 41 B1-Varianten × 3 Modelle (Monkeypatch, Regeln unverändert), D6-Raster 0,1–2,0 s | B1 ±0,05 s unverändert; Untergrenze +0,2 s → 0,752 (58 Rückstellungen gemeldet); 45/118 Rückstellungen < 30,1 s; D6 0,45–0,75 s identisch | Kap. 7 Diskussion: Abbildung Macro-F1 über Untergrenze |
| `ff1_haltezeit5.py` | Warum ist ~5 s erkennbar? | Poll-Ketten aus Rohframes; Überlappungsmuster (n_polls ≥ 10 oder erster_poll < 0,45 s); Logit-Zerlegung close−shock | 5-s-Schließungen 9/10 richtig durch Poll-Überlappung des Öffnens (10/10 Polls vor dem Anker); Muster sonst nur bei 2/50 eigenständigen Erschütterungen (beide als close) | Kap. 7 Diskussion (Hypothese, n = 2) |

Wissenschaftlicher Bezug: Lücken G1 (Zustandsabhängigkeit der Richtung), G3 (Fehlerquellen trennen). Grenzen: Zustand, zweiter Frame und Haltezeit sind durch das Versuchsraster konfundiert; alle Werte Entwicklungsdaten (E).

#### D.14 Thesis-Zahlen (`analysis_pipeline/make_thesis_numbers.py`) — eingefroren

Liest nur Stufen 0–4a, Drift-QC und Archiv-JSONs; **keine** Datei aus `problem_b/`, `holdout/`, `evaluation/ff1/` [Code, vollständige Durchsicht]; erwartet `evaluation/online_E-W-B-GEN_run01.json`, das nicht existiert; `--alte-behalten` übernimmt 76 Archiv-Makros als Block „NICHT NEU BERECHNET“. In der Thesis sind 95 von 229 Makros benutzt (Kap. 5: 85, Kap. 6: 13), kein Altblock-Makro, keines für Problem A/B/A3/Fusion/GEN/COMBI/E0. Folge: FF1-Ergebniszahlen müssen als `.tex`-Tabellen oder neue Makros erzeugt werden (Tabular-Writer `make_thesis_material.tex()` ist wiederverwendbar).

### E. FF2: Konsistenzprüfung (`03_IDS/`)

**Idee.** Der Betreiber sieht passiv den Funk (A1, ohne Schlüssel) und den Long-Poll-Verkehr seines eigenen Clients (A3, nur Metadaten). FF2 fragt, ob zu jeder aus A1 rekonstruierten Sensormeldung die erwartete lokale Zustellung als tabellenbekannte A3-Signatur im Zeitfenster erscheint, unter welchen Beobachtungsbedingungen das beurteilbar ist, und wie Vorstufenfehler durchschlagen. Referenzen (Klartext, Schlüssel, Labels, Client-Log) dienen nur der Bewertung. Spezifikation v1 (19.10.2026) ist eingefroren; Änderungen nur als v2 (Nachträge in `docs/SPEZIFIKATION_v1.md` Abschnitt „Errata und Nachtrag v1.1“).

**Ausführen (aus `03_IDS/`):** `python scripts/run_e0_ff23.py` → `python scripts/g2_abdeckung.py` → `python scripts/g1_pfadbaseline.py` → `python scripts/make_thesis_material.py` → `python tests/test_ids.py`, `tests/test_g1g2.py`, `tests/test_e7.py`; explorativ `scripts/phase2_statusreports.py`, `scripts/phase2_a3_nutzlast.py`; E7 nach Lauf 1 `python scripts/run_e7.py --nur-pruefen` → `python scripts/run_e7.py` (Checkliste `docs/AUFNAHMEPLAN_E1_E7.md` 2.7).

#### E.1 Konfiguration (`ids/konfig.py`) — aktiv, v1 eingefroren

Alle Konstanten an einer Stelle; FF1-Konstanten importiert, nicht kopiert (`ACK_FRIST_NS`, `KOPPLUNG_TOLERANZ_S`, `VOR_NS`, `NACH_NS`, `E7_BEDINGUNGEN`) [Code :29–31]. Werte: Fenster `FENSTER_VOR_NS` 0,5 s / `FENSTER_NACH_NS` 1,5 s; `ENTSCHEIDUNG_NACH_NS` = 4,5 + 0,1 = 4,6 s; `ZUSTELL_NACHLAUF_NS` 60 s; `A3_PFAD_INAKTIV_NS` 40 s; Fehlerschleife ≥ 4 in 10 s; `ETH0_STILL_NS`, `A2_LUECKE_NS` 30 s; `A1_FUNK_LUECKE_NS` 60 s; `CLIENTLOG_VERFUEGBAR_NS` 40 s; E7: 24 h ± 5 min, Fehlercode −32001, Nachlieferfenster 120 s; `NICHT_ENTWICKLUNG` = GEN, COMBI, E-V-B, E-V-B-PROBE; Auswertung „B+D combined“, A1 pooled/LR/B1_trigger [Code :33–89]. Hart codiert außerhalb: ±5 s „nah“ (metriken.py:71, g2.py), Phasenrand 60 s (e7.py:75), Latenzsuche 600 s / 0,5 s. Herkunft laut Kommentar: Takte 31,31 s / 10 s / 1,33 s aus den Baselines, Fenster aus A3-Latenz und +781-B-Fällen, „alle Schwellen an E0 entwickelt“ [Code :8–16]. **Korrektur:** Die Nutzlasttabelle stammt laut Holdout-Manifest aus den **18 B/D-Ereignisruns** (225 Trainingskandidaten), nicht aus „allen 43 Entwicklungsruns“ [Datei holdout/manifest.json]; das sind genau die Ereignisruns von E0.

#### E.2 Eingaben S und R (`ids/eingaben.py`) — aktiv

- **Zweck.** Nur lesende Loader; Schicht S (passive Eingaben) und R (Referenz) getrennt; Oracle-Varianten ersetzen eine Rekonstruktionsstufe durch die Referenz.
- **Umsetzung [Code].** `runs()`: 27 Testruns der A3-Auswertung B+D ohne NICHT_ENTWICKLUNG, mit Gültigkeitsfenster [:31–41]. `a1_classifier(r, modell)`: `dedup/meldungen.csv` (pooled, lr|rf|d7, B1_trigger) → Roots mit `alert`, `unterdrueckt`; Referenzspalten nur mitgeführt [:49–62]. `a1_oracle(r)`: aus `events_anker.csv`, Alert = primäre Zielmeldung mit Anker ok; Folgeereignisse als Roots ohne Alert [:75–90]. `a3_detektor(r)`: `a3/kandidaten_roh.csv` + Tabelle → Meldungsart oder `unknown` [:98–110]. `a3_oracle(r)`: `api_events.csv` Sensormeldungen mit Empfangszeit [:113–126]. `client_zyklen(r)`: jede Long-Poll-Antwort mit `fehlerantwort` [:129–147]. `eth_frames`, `zigbee_frames` über `analyse_kern.lade_kanal` [:150–155].
- **Populationen [Datei].** 205 LR-Roots (143 Alerts: 115 Ziele, 3 unsicher, 11 Rückstellungen, 12 2-h-Berichte, 2 ohne Referenz; 62 unterdrückt), 228 Oracle-Roots (117 Alerts, 111 Folgeereignisse), 314 A3-Detektor-Einträge (81 unknown), 234 API-Meldungen, 6732 Client-Zyklen (B-LONG 5701).
- **Bezug / Grenzen.** Die A1-Alerts sind OOF, aber mit Design-Leakage aus FF1; A3-Tabelle In-sample. `knoten_im_run` ungenutzt.
- **Thesis.** Kap. 8 Methode „Eingaben und Referenzen“ (Schichten S/R als Tabelle: Quelle, Perspektive, Verwendung).
- **Nachweis.** `eingaben.py:31–160`; `output/e0_population.csv`; Test `test_population`.

#### E.3 Beobachtungsqualität (`ids/zustand.py`) — aktiv

- **Zweck.** Passiv und kausal (nur Daten ≤ t) sagen, ob die Beobachtung zum Entscheidungszeitpunkt tragfähig ist.
- **Umsetzung [Code :47–96].** Aus eth0: Zeiten der 8444-SYN des Clients (`flags & 0x12 == 0x02`, dst 192.168.4.25:8444, src 192.168.4.1), aller 443-Pakete, aller Pakete. Aus Zigbee: Counter-Sprünge je Knoten (Datenframes Knoten→Koordinator ohne Retransmission, `diff > 1`), Zeit = Frame **nach** der Lücke. `a3_pfad(t)`: ≥ 4 SYN in (t−10 s, t] → `fehlerschleife`; letzter SYN ≤ 40 s → `aktiv`; sonst `inaktiv`. `eth0_still(t)`: kein Paket seit 30 s. `a2_luecke(t)`: 443 seit 30 s (nur Kontext). `a1_funk(t, knoten)`: Sprung in (t−60 s, t] → `luecke`. `fehlausloesung(von, bis)`: Lückenmetriken und Zeitanteile je Zustand über die ganze Laufzeit.
- **Output.** `output/e0_indikatoren.csv` (je Run: SYN-Zahl, max. Lücke, Episoden, Zeitanteile `zeit_*`), `e0_counter_spruenge.csv`.
- **Ergebnis E0 [Datei].** `inaktiv` nur in der Startphase vor dem ersten Aufbau (2,1–30,4 s je Run; Summe 358 s); Fehlerschleife 89,9 s in B-LONG (Verfall; Latenz erste Fehlerantwort → Zustand 3,0 s) und 3,1 s in E-W-B run01 (4 Aufbauten in 7 s, zeitlich koinzident mit 3 Zustellungen; Kausalität nicht belegt); `eth0_still` nur vor dem ersten Paket; 11 Counter-Sprünge = GT-Lücken ohne COMBI; Abstand letzter→nächster Datenframe 0,5–479 s = obere Schranke der Verlustlatenz, im einzigen Fall mit bekanntem Verlustzeitpunkt (E-W-D run01) 30,0 s. `a1_funk = luecke` an 6 LR-Entscheidungen (29 über alle Zellen), alle konsistent, weil der Zustellnachweis vorrangig ist; in keiner früheren Doku erwähnt.
- **Entscheidungen.** Schwellen = Takte dieses Clients (31,31 s → 40 s; 10 s → 30 s; 1,33 s → ≥ 4/10 s), an E0 festgelegt (eingeräumt); `a2_luecke` nie Veto (ereignisweise unbrauchbar). Die in der Spezifikation genannte Sensitivität ±1 Takt ist **nicht implementiert**.
- **Wissenschaftlicher Bezug.** FF2.1: Beobachtungsqualität aus der Beobachtung selbst hergeleitet (Lücke G8d), Störursachen am Beobachter getrennt (G10); Funkverlust nur rückblickend sichtbar (Counter nur in Datenframes).
- **Grenzen.** Zirkularität der Fehlauslösungsraten; Latenz bei Stopp (E1) nie gemessen; Knotenzuordnung verlangt exakt den Root-Frame.
- **Thesis.** Kap. 8 Methode: Indikatortabelle (Name, Quelle, Regel, Schwelle, Herkunft) **Pflicht**; Ergebnisse `tab_indikatoren.tex`, `abb_counter_latenz.pdf`.
- **Nachweis.** `zustand.py:47–139`; Test `test_indikatoren_normalbetrieb`.

#### E.4 Entscheider (`ids/entscheider.py`) — aktiv

- **Zweck.** Kausale Eins-zu-eins-Paarung A1-Alert ↔ A3-Eintrag, Entscheidungszeit, drei Varianten.
- **Umsetzung [Code :43–109].** `paare_kausal_fenster`: Roots in Zeitfolge; freier A3-Eintrag mit `root − 0,5 s ≤ a3 ≤ root + 1,5 s`, minimaler |Δ|, verbraucht. Nur Roots mit Alert werden gepaart (Roots ohne Alert → `keine_entscheidung`, verbrauchen nichts). `t_dec = max(root + 4,6 s, entscheidbar_ns)`. `bekannt` = Meldungsart ∈ {open, close, motion, shock, restore}; `irgendein` = gepaart (auch unknown). **IDS0**: konsistent ⇔ bekannt, sonst alarm. **IDS0_naiv**: konsistent ⇔ irgendein. **IDS1**: bekannt → konsistent; sonst `a3_pfad ≠ aktiv` oder `eth0_still` → `nicht_entscheidbar` (Grund `pfad:*`); sonst `a1_funk = luecke` → `nicht_entscheidbar` (`funk:luecke`); sonst alarm. `klassenkonflikt` (A1-Klasse ≠ A3-Meldungsart) nur als Spalte. `entferne_a3` (E2) ist von keinem Skript aufgerufen.
- **Beispiel (E-W-B run02 k00005).** gepaart a3_0005 (Versatz −0,0101 s, 1004 → window_open), `t_dec` = root + 4,6 s (entscheidbar +0,272 s dominiert nicht), Indikatoren aktiv/False/False/ok → IDS0 = naiv = IDS1 = konsistent. **1785-B-Fall (E-W-B run01 k00001):** gepaart a3_0001 bei +1,1145 s, unknown → IDS0 alarm, naiv konsistent, IDS1 alarm (Pfad aktiv), Klassenkonflikt ja. **2-h-Bericht (B-LONG k00001):** kein A3-Eintrag → alle drei alarm [Datei e0_entscheidungen.csv].
- **Entscheidungen.** Fenster asymmetrisch aus A3-Latenz max 0,80 s und +781-B-Fällen bis 1,11 s plus Drift (Kommentar); der Maximalversatz 1,1145 s ist genau der 1785-B-Fall, der den einzigen Zustellungsalarm liefert → Fenster an E0 gesetzt (eingeräumt; keine Begründung für 1,5 statt z. B. 1,2 s). `t_dec` wie der A1-Live-Tracker; auf E0 dominiert `entscheidbar` nie (0/143). `unknown` kein Zustellnachweis (Docstring: zeigt in E7, dass Verkehr allein keine Zustellung ist; 74 Fehlerantwortblöcke 1630 B wären naiv „Zustellungen“). Pfadgrund vor Funkgrund in IDS1.
- **Wissenschaftlicher Bezug.** FF2 Kern (Lücke G7: passive, schlüssellose, ereignisweise Prüfung derselben Meldekette an zwei Positionen mit „ohne Zustellnachweis“ als Ausgang); FF2.2 (IDS1 als Enthaltung aus Metadaten, G8); Selbsttest gegen `regeln_fusion.paare_kausal` sichert die Gleichheit mit der FF1-Paarung bei ±0,5 s.
- **Grenzen.** Auf E0 nie belegt: `t_dec`-max-Zweig, `nicht_entscheidbar`, `funk:luecke`-Veto (6 Lücken ohne Wirkung); Roots ohne Alert paaren nicht (die FF1-Fusion paart auch unterdrückte Roots).
- **Thesis.** Kap. 8 Methode: Pseudocode des Entscheiders (vorhanden in `DOKU_FF2.md` C) und `abb_architektur.pdf`; Sprachregel: `alarm` = „ohne tabellenbekannte A3-Signatur“, nie „Inkonsistenz“.
- **Nachweis.** `entscheider.py:43–109`; Tests `test_paarung_selbsttest`, `test_e0_null_unterschied`.

#### E.5 Referenz und Bewertung (`ids/referenz.py`, `ids/metriken.py`) — aktiv

- **Zweck.** Jede Entscheidung gegen drei **unabhängige** Referenzgrößen bewerten, ohne die Indikatoren (nichtzirkulär); feste Nenner; disjunkte Fehlerbilanz je Sensormeldung.
- **Umsetzung [Code referenz.py:42–106].** `ref_sensormeldung` aus `gt_typ` (ja | unsicher | restore | induziert | nein). `ref_zustellung`: Klartext in [root − 0,5; root + 1,5] s → ja; bis +60 s → verspaetet; sonst nein. `ref_pfad`: Client-Zyklen in (t_dec − 40 s, t_dec]: keine → gestoppt; Fehlerantwort → unzuverlaessig; sonst verfuegbar; ohne Log unbekannt. `kategorie()` in fester Reihenfolge → **14 Kategorien** (richtig, begruendet, uebersehen, uebersehen_durch_enthaltung, unbegruendet_a1_fehlalarm, …_rueckstellung, unbegruendet_zustellung_vorhanden, alarm_bei_nicht_verfuegbarem_pfad, enthaltung_korrekt, enthaltung_unbegruendet, enthaltung_bei_a1_fehlalarm, konsistent_ohne_referenz, a1_fehlen, folgeereignis_ohne_alert); Reihenfolgeeffekt: Alarm an einem 2-h-Bericht in einer gestoppten Phase bleibt `unbegruendet_a1_fehlalarm`. `metriken.zusammenfassung`: je Zelle × Variante Entscheidungen, Ausgänge, Kategorien, unbegründete Alarme je h (Exposition / Baseline). `metriken.fehlerbilanz`: je sichere Zielmeldung die Stufe `a1_fehlen` > `a1_klasse_falsch` > `a3_fehlt`/`a3_ausserhalb_fenster` (±5 s) > `a3_nur_unknown` > `ok` [Code metriken.py:50–79].
- **Output.** `e0_entscheidungen.csv` (1276 Zeilen über 6 Zellen), `e0_zusammenfassung.csv` (18 Zeilen), `e0_fehlerbilanz.csv` (6 × 117).
- **Entscheidungen.** Drei getrennte Referenzen statt einer Ground Truth (Kernidee der Matrix, Spezifikation §8); `verspaetet` bis 60 s und Pfadreferenz 40 s (= Indikatorwert, andere Quelle) ohne weitere Begründung [unklar]; 14 statt der dokumentierten 13 Kategorien (`konsistent_ohne_referenz` zusätzlich).
- **Wissenschaftlicher Bezug.** FF2.2/2.3: Ohne getrennte Referenz für Zustellung und Pfad wäre eine Enthaltung nicht bewertbar (Lücke G8c: „geschehen, nicht aufgezeichnet“ als eigener Typ) und eine Fehlerfortpflanzung nicht zerlegbar (G9).
- **Grenzen.** 9 der 14 Kategorien auf E0 nie belegt (nur synthetisch getestet); Pfadreferenz hängt am Client-Log (in E7 maßgeblich).
- **Thesis.** Kap. 8 Methode: Referenzmatrix (3 Referenzen × Ausgänge → Kategorien) als Tabelle **Pflicht**; Fehlerbilanz-Stufen als Liste.
- **Nachweis.** `referenz.py:42–106`; `metriken.py:21–79`; Tests `test_e0_fehlerbilanz_und_fehlen`, `test_kategorien_und_zusatzkennzahl_verfall`.

#### E.6 E0-Lauf (`scripts/run_e0_ff23.py`) — aktiv

- **Zweck.** E0 (Normalbetrieb) und FF2.3: sechs Eingabezellen (A1 Oracle/LR/RF/D7 × A3 Oracle/Detektor; vier Hauptzellen) × drei Varianten auf 27 B/D-Runs, deterministisch mit Manifest (SHA-256 der 9 Eingaben).
- **Ergebnis [Datei e0_zusammenfassung.csv].** Oracle×Oracle 117 Entscheidungen, 117 richtig, 0 Alarme. LR×Oracle 143: 129 konsistent, 14 Alarme (alle A1-Fehlalarme), 2 A1-Fehlen. Stand A3 out of fold (25.10.; in-sample-Werte nur noch in den Diagnosezellen `…_insample`): Oracle×Detektor 117: 2 Alarme (1785 B, 1818 B), naiv 0. **LR×Detektor 143: 127 konsistent, 16 Alarme IDS0 (14 A1-Fehlalarme: 12 2-h-Berichte + 2 ohne Referenz; 2 `unbegruendet_zustellung_vorhanden`), naiv 14; IDS1 15 Alarme + 1 unbegründete Enthaltung (`funk:luecke`); 0,515 unbegründete Alarme/h (Baseline 0,462/h); 30 Klassenkonflikte.** RF×Detektor 150 Entscheidungen, D7 134. IDS0 = IDS1 in 800 von 804 Entscheidungen; `ref_pfad = verfuegbar` an allen 1276 Zeilen; kein Root mit Sensormeldung ja und Zustellung nein. Fehlerbilanz LR: 97 ok, 16 a1_klasse_falsch, 2 a1_fehlen, 2 a3_nur_unknown.
- **Wissenschaftlicher Bezug.** FF2.2: im Normalbetrieb ändert IDS1 genau einen Fall ohne Gewinn (`DOKU_FF2.md` E.10, E.12); FF2.3: Oracle-Zellen als Nullbaseline, alle 16 Alarme auf zwei Mechanismen zurückgeführt (Statusreport-Periodik; tabellenfremde Nutzlasten, darunter die +781-B-Verschmelzung; Phase 2), Zerlegung je Entscheidung in E.11.
- **Grenzen.** Entwicklungsdaten (Schwellen, Fenster, Tabelle); keine reale Nichtzustellung; eine Installation.
- **Thesis.** Kap. 8 Ergebnisse: `tab_e0_zellen.tex`, `tab_fehlerbilanz.tex`, `abb_e0_bewertung.pdf`; Formulierungen in `MASTERARBEIT_FF_NACHWEISE.md` Abschnitt 7.
- **Nachweis.** `run_e0_ff23.py:46–131`; `output/manifest.json`; Test `test_reproduzierbar_und_nur_lesend` (byteidentisch).

#### E.7 Phase-2-Analysen (`scripts/phase2_statusreports.py`, `phase2_a3_nutzlast.py`) — aktiv, explorativ

(1) 52-B-Frames des Kontaktsensors ohne Statuswechsel sind ein periodischer Bericht alle 7 201,3 s, dessen Zähler bei jedem Statusreport neu startet (16 von 21 mit exakt 1,000 Perioden; B-LONG-A erster Bericht 2,9997 Perioden nach dem letzten Wechsel); passiv nur rückblickend trennbar: als `shock` gemeldete Zielereignisse 66/67 mit 52-B-Frame desselben Senders nach 29–35 s (nach Referenzklasse 46/46 Erschütterung, 17/17 Schließen, 3/4 Öffnen; bei Schließen/Öffnen ist der Frame die Rückstellung der induzierten Erschütterung), Frames ohne zugeordneten Statuswechsel 0/20 (Korrektur 27.10.2026). (2) +781-B-Nutzlasten entstehen genau bei Zyklusphase 1,035–1,048 s nach dem SYN (28/28), Dreiblock-Fälle nie unter 1,2 s; erste Zyklen nach Client-Start nie betroffen (0/9) [Datei sr_zusammenfassung.csv, a3_nutzlast_zusammenfassung.csv]. Beide erklären die beiden Fehlalarmquellen von E0, ändern keine Regel (Freeze). Thesis: Kap. 6 (Periodik als Verkehrsmerkmal) und Kap. 8 Diskussion (Ursachen); `abb_statusreports.pdf`, `abb_a3_phase.pdf`.

#### E.8 G1: Ablationsvergleich Pfadindikatoren vs. Abgleich (`ids/g1.py`, `scripts/g1_pfadbaseline.py`) — aktiv

- **Zweck.** Zwei getrennte Aufgaben, keine gemeinsame Kennzahl: (1) Pfadstörung ereignisunabhängig erkennen (nur `a3_pfad`/`eth0_still`, also die Indikatoren von IDS1 allein); (2) je Entscheidung Pfadzustand neben IDS0 und IDS1 und die Empfangsreferenz stellen. Kein unabhängiger Konkurrenzdetektor, sondern Ablation.
- **Umsetzung [Code g1.py:64–254].** Stückweise konstanter Verlauf von `a3_pfad` (Stützstellen SYN, SYN+10 s, SYN+40 s), `eth0_still`-Intervalle, Episoden mit Lage (Startphase/Betrieb) und belegter Ursache (`verfall_fehlerantworten_im_log` nur bei Code −32001 im Intervall; `syn_burst_koinzident_zustellungen` bei ≥ 2 Klartext-Zustellungen in den 10 s davor, als Koinzidenz; sonst `unbelegt`), Latenz erste −32001 → `fehlerschleife`, Phasenkennzahlen (grenzüberschreitende Episoden anteilig, `episoden_beginnend/ueberlappend`), Ereignisbezug mit `a3_signatur`, `abgleich_IDS0`, `abgleich_IDS1`, `ref_zustellung`; E7-Varianten `ereignisbezug_e7` vorbereitet.
- **Ergebnis E0 [Datei output/g1/*].** 2 Betriebsepisoden in 31,06 h (0,064/h): B-LONG 89,9 s (Verfall, 74 Fehlerantworten −32001, Latenz 3,0 s), E-W-B run01 3,1 s (Koinzidenz). 143/143 Entscheidungen bei aktivem Pfad; Stand OOF: 16 IDS0-Alarme = 14 A1-Fehlalarme ohne Zustellung + 2 Alarme am Ziel mit A3-Signatur unknown bei vorhandener Zustellung; IDS1 15 Alarme + 1 Enthaltung.
- **Entscheidungen (Revision 21.10. nach externer Prüfung).** Ursache „Zustellburst“ zu Koinzidenz abgeschwächt; Fehlercode verpflichtend; „Zustellnachweis vorhanden“ durch „tabellenbekannte A3-Signatur im Fenster“ ersetzt; IDS0/IDS1 getrennt.
- **Wissenschaftlicher Bezug.** Gutachtereinwand „Pfadmonitor genügt“: auf E0 liefert der Abgleich keine Pfadinformation über die Indikatoren hinaus und keine reale Inkonsistenz (ehrliches Null-Ergebnis); in E7 benennt der Abgleich die 4 nicht zugestellten Meldungen, bei normalem Pfad ist der Mehrwert ungeprüft (E2 offen).
- **Grenzen.** Nur Normalbetrieb; E7-Phasen und ereignisbezogener E7-Vergleich folgen automatisch (`g1_e7_phasen.csv`, `g1_e7_ereignisbezug.csv`).
- **Thesis.** Kap. 8 Ergebnisse/Diskussion: `tab_g1_pfadmonitor.tex`; ein Absatz zur Ablationslogik.
- **Nachweis.** `g1.py`, `g1_pfadbaseline.py`; Tests `test_g1_zeitanteile_gleich_e0`, `test_g1_ereignisbezug_getrennt`, `test_g1_episoden_fehlercode_und_phasen_synthetisch`; `DOKU_FF2.md` E.6.

#### E.9 G2: Populations- und Ausschlussbilanz (`ids/g2.py`, `scripts/g2_abdeckung.py`) — aktiv

- **Zweck.** Drei Nenner (Handlungen, Sensormeldungen, Entscheidungen) nie vermischen; die Kette je Zielmeldung mit jedem Ausfall benennen; Vierfeldertafel je Zelle mit **einer** Definition: A1+ = Alert der A1-Quelle an der Meldung, A3+ = tabellenbekannter Eintrag der A3-Quelle im Fenster [−0,5; +1,5] s um den Zigbee-Anker (`unknown` nie A3+; Oracle-Zellen: Klartext-Zustellung, Detektor-Zellen: Metadatensignatur ohne Empfangsnachweis); IDS0-Ausgang daneben, Abweichung geprüft.
- **Ergebnis E0 [Datei output/g2/*].** Kette 120 Handlungen → 120 Zigbee-Meldungen → 117 sichere Anker → 117 52-B-Kandidaten → 117 R1-Roots (2 durch B1 unterdrückt) → 115 Alerts → 115 Entscheidungen (Stand OOF: 113 konsistent, 2 Alarme; 18 Klassenkonflikte, davon 16 bekannt bei konsistenten). Vierfelder LR×Detektor 113/2/2/0 (A1+ nur unknown 2, A1− unterdrückt 2, ids0_abweichung 0, Anker = Root in 117/117); Oracle×Oracle 117/0/0/0. A3 ohne A1: 185 von 314 (74 × 1630 B Fehlerschleife + 5 andere unknown, 60 Rückstellungen, 39 induzierte Erschütterungen, 6 ohne Referenz, 1 unknown), nie Alarm. Candidate Recall tautologisch (Anker = Frame).
- **Wissenschaftlicher Bezug.** Zweiter Gutachtereinwand (A3-only-Fälle, Klassenfehler): bidirektionale Abdeckung mit disjunkter Zerlegung (Lücke G9); zeigt den Blindfleck „Funkverlust an Zielen in E0 unbeobachtbar“.
- **Thesis.** Kap. 8 Ergebnisse: `tab_g2_kette.tex`, `tab_g2_vierfelder.tex`; Methode: Definition A1+/A3+ ein Absatz.
- **Nachweis.** `g2.py:56–221`; Tests `test_g2_kette_und_nenner`, `test_g2_vierfelder_e0`, `test_g2_vierfelder_synthetisch`; `DOKU_FF2.md` E.5.

#### E.10 E7: Abonnementverfall (`ids/e7.py`, `scripts/run_e7.py`, `scripts/pi/*.sh`, `docs/e7_hypothesen.csv`) — aktiv; Lauf 1 (`E-V-B/run01`, 22.10.) ausgewertet (`DOKU_FF2.md` E.8); Lauf 2 (`E-V-B/run03`, 29.10.) aufgenommen, Stufen 0–4a noch nicht gelaufen, nicht ausgewertet (Stand 30.10.2026)

- **Zweck.** Erster realer Nichtzustellungsfall ohne Eingriff: Der unveränderte Client wird 24 h vor der Aufnahme gestartet; die Aufnahme (ca. 23 h 45 min später) enthält die Phasen gültig → verfallen (Fehler −32001) → gestoppt → erneuert (zweiter Client). Hypothesen vorab eingefroren (SHA-256 in Aufnahmeplan 2.1).
- **Umsetzung [Code e7.py].** Zeitmarken aus Zeitlinie, Prozesslog (Subscription ID, `CLIENT_EXIT`) und Client-Log (erste −32001); `erneuerung_bestaetigt` nur mit Subscription ID im zweiten Log; `client_exit_unbeabsichtigt`; Phasenintervalle halboffen, Phasenrand 60 s [:190–264]. Je Entscheidung zusätzlich `ref_subscription` (Erwartung aus der Phase), `ref_subscription_beleg`, `log_verlaesslich` (Zyklus in [root − 40 s; root + 60 s], kein Parse-Fehler, Zyklus nach root, nach CLIENT_EXIT noch ein Zyklus), `nichtzustellung_bestaetigt`, `befund` (Metadatennachweis | Empfang | Erwartung) [:272–340]; `nachlieferung` (dieselbe Meldungsart ≤ 120 s nach bestätigter Erneuerung ohne eigenen Funkframe, „potenziell“) [:345–373]; Enthaltungsbilanz **K-1** (Nenner `nichtzustellung_mit_alert` = Sensormeldung ja ∧ Zustellung nein ∧ Log verlässlich; Zähler Enthaltung/Alarm/konsistent) [:378–406]; Referenzbilanz je Phase (Labels → Zigbee → Anker → Roots → Alerts → Entscheidungen) [:409–440]; Indikatorlatenz je Marke innerhalb der Phase [:443–473]; Hypothesenprüfung je Entscheidung/Variante mit Phasenrand [:484–514]. Eingaben über `eval_holdout.werte_aus(["E-V-B"])` (finale FF1-Artefakte, Referenz aus Zigbee). `run_e7.py`: Readiness 13 Prüfungen (Bedingung in den Ausschlusslisten, Zigbee-Referenz, keine E7-Zeile in eingefrorenen Dateien, Artefakt-SHA, Spezifikation v1, Marken, kein unbeabsichtigter Exit, Subscription-IDs, Stopp/Erneuerung bestätigt, Labels), vier Zellen, Zusammenfassung „alle“ + je Phase (Exposition = Phasendauer).
- **Pi-Skripte [Code scripts/pi].** `e7_lib.sh` (Client unverändert in eigener Session, Zeitstempel je Zeile, `CLIENT_EXIT` auch bei TERM, Stopp mit Prüfung der Prozessgruppe, erste −32001, Subscription-Epoche), `e7_start_client.sh`, `e7_resubscribe.sh` (Marken `client_stop_*`, `client_restart_*`), `capture_e7.sh` (Vorprüfungen: Client lebt, Alter ≥ 23 h 30 min; Phasen mit Fenster/Erschütterung/Bewegung; Taste `s` nur für Probeläufe; Safety-Cap 4 h), `pi_iststand.sh` (nur lesend). Probelauf `E-V-B-PROBE/run01` an der Hardware bestanden (Readiness 12/13, Hypothesenmechanik 36/36).
- **Status (22.10.2026).** Lauf 1 aufgenommen und ausgewertet (Readiness 13/13; `output/e7/E-V-B/`, `output/g1/g1_e7_*.csv`): Verfall 24 h + 1,4 s nach Subscribe; Phasen gültig 866,5 s / verfallen 312,5 s / gestoppt 7,1 s / erneuert 185,3 s; 4 Sensormeldungen der Verfallsphase ohne Klartext-Zustellung (A3 nur 1630-B-Fehlerantwortblöcke): IDS0 4/4 Alarm begründet, IDS0_naiv 0/4, IDS1 4/4 Enthaltung (K-1: 3/3 bestätigte Nichtzustellungen ohne Alarm); Latenz Verfall → `fehlerschleife` 3,0 s, Erneuerung → `aktiv` 0,5 s, Stopp in 7,1 s nicht erkennbar; H7-a/b/c/e bestätigt, H7-d nicht beurteilbar. Befund und Grenzen: `03_IDS/docs/DOKU_FF2.md` E.8. E0 byteidentisch geblieben. Bekannter Heuristikfehler: `nachlieferung` schließt eigene Funkframes nur über `klasse` aus, die bei Folgeereignissen leer ist (ein falsch-positiver „potenziell“-Hinweis, ohne Einfluss auf Entscheidungen).
- **Entscheidungen.** Verfall als legitime Nichtzustellung (kein Angriff); R3 Option A (E7-Bedingung in allen Ausschlusslisten der eingefrorenen FF1-Kette, Test `test_e7_bedingungen_ausgeschlossen`); K-1 als Zusatzkennzahl ohne Änderung der v1-Kategorien; Nachlieferung nur „potenziell“; E1 zurückgestellt (Stopp/Neustart-Phase in E7 wird mit ausgewertet, ersetzt E1 nicht); 24 h ± 5 min Toleranz, 120 s und 60 s ohne Herleitung [unklar].
- **Wissenschaftlicher Bezug.** FF2.1 (Latenz bei realem Verfall/Stopp/Neustart), FF2.2 (erste Enthaltung vs. Alarm bei bestätigter Nichtzustellung; Kosten der Enthaltung), FF2.3 (Vierfelder in Störphasen); Lücken G8 (e, f) und G10.
- **Grenzen.** Ein Lauf (zweiter nur nach Freigabe); Verfall des zweiten Clients wäre unsichtbar (Suche nur in `longpoll_events.jsonl`); Roots vor `capture_start` fielen aus den Phasen; `labels_ohne_zigbee` ist eine Zählerdifferenz; Docstring-Rest „Readiness 1–5 und 9“ und `sys.path models` in `run_e7.py` sind Schönheitsfehler.
- **Thesis.** Kap. 8 Experimente: E7-Protokoll (Phasen, Hypothesen, K-1, Ausschlusskriterien) aus `AUFNAHMEPLAN_E1_E7.md` 2; Ergebnisse nach Lauf 1 als Tabelle je Phase.
- **Nachweis.** `e7.py`, `run_e7.py:74–126, 155–265`; `tests/test_e7.py` (8, synthetisch + Mechanik gegen E0); `docs/e7_hypothesen.csv` (SHA 84b87411…).

#### E.11 Thesis-Material (`scripts/make_thesis_material.py`) — aktiv

`tex()` schreibt Tabellen aus CSV (Dezimalkomma); erzeugt `tab_e0_zellen.tex`, `tab_fehlerbilanz.tex`, `tab_indikatoren.tex`, `abb_architektur`, `abb_e0_bewertung` (zwei Tafeln: Entscheidungen vs. Sensormeldungen), `abb_counter_latenz` (obere Schranke); G1/G2 nutzen denselben Writer (`tab_g1_pfadmonitor.tex`, `tab_g2_kette.tex`, `tab_g2_vierfelder.tex`); Phase 2 liefert `abb_statusreports`, `abb_a3_phase`. Werte stimmen mit den CSV überein [Datei]. Caption-Hinweis: `tab_fehlerbilanz.tex` nennt die Stufenreihenfolge anders als der Code (inhaltlich gleichwertig, da disjunkt).

#### E.12 Sensitivität des Paarungsfensters (`scripts/sensitivitaet_paarungsfenster.py`) — aktiv, explorativ (22.10.2026)

- **Zweck.** Empfindlichkeit der Korrespondenzentscheidungen gegenüber der oberen Fenstergrenze prüfen (keine Optimierung); Spezifikation v1 und produktives Fenster unverändert.
- **Umsetzung.** Dieselbe Kette wie E0 (`entscheide` → `bewerte` → `zusammenfassung`) für die vier Hauptzellen; nur `entscheider.FENSTER_NACH_NS` wird je Fenster im Skript gesetzt und zurückgesetzt; Raster vorab +0,5 / +1,0 / +1,25 / +1,5 / +1,75 / +2,0 s bei fester Untergrenze −0,5 s; je Entscheidung zusätzlich Mehrdeutigkeit (Einträge im Fenster) und fremde Paarung (A3-Referenz). **Ausführen:** `python scripts/sensitivitaet_paarungsfenster.py` (E0) bzw. `--bedingung E-V-B` (E7, Holdout-Pfad wie `run_e7.py`). Ausgaben `output/sensitivitaet_fenster/` (`sens_zusammenfassung.csv`, `sens_aenderungen.csv`, `sens_mehrdeutig.csv`, `sens_entscheidungen.csv`, `manifest.json`, `thesis/tab_sens_fenster.tex`).
- **Ergebnis E0 [Datei].** +1,5 s reproduziert `e0_entscheidungen.csv` exakt (866 Entscheidungen); +1,75/+2,0 s ohne jede Änderung, 0 fremde Paarungen, Mehrdeutigkeit 3 → 17 → 22 Öffnen-Roots (induzierte Erschütterung rückt ins Fenster, nächster Eintrag bleibt richtig); +0,5/+1,0/+1,25 s verlieren 1–4 späte Zustellungen (Versatz 0,62–1,30 s: `E-W-B_run01_0001`, `E-S-D_run01_0007`, `E-S-B_run04_0007`, `E-M-B_run01_0001`), alle neuen Alarme `unbegruendet_zustellung_vorhanden`; IDS1 einmal `funk:luecke` bei +0,5 s.
- **Bezug / Grenzen.** FF2 Robustheit; stützt die E0-Schlussfolgerungen, hebt die In-sample-Festlegung nicht auf; Zustellreferenz bleibt beim eingefrorenen Fenster (auf E0 folgenlos, max. Versatz 1,299 s).
- **Thesis.** Kap. 8 Diskussion, ein Absatz mit `tab_sens_fenster.tex`. Details `DOKU_FF2.md` E.9.
- **Nachweis.** `tests/test_sensitivitaet_fenster.py` (4 Tests: exakte Reproduktion, produktive Ausgaben per SHA unverändert, Konstante zurückgesetzt, E0-Befunde, synthetische Paarung).

---

## 5. Eingefrorene Festlegungen: alle Konstanten, Schwellen und Regeln mit Herkunft

Kurzübersicht FF1 und FF2 in der folgenden Tabelle; die vollständige FF1-Werteliste mit Bewertung und Übertragbarkeit steht in 5.1.

| Festlegung | Wert | Code | Herkunft / Begründung | Art |
|---|---|---|---|---|
| Kandidat A1 | 52-B-Datenframe Knoten→Koordinator, keine Retransmission | `analyse_kern.KANDIDAT_LAENGEN_B`, `build_candidates.py:128–137` | Primärsignatur 384/384 Anker 52 B | Daten |
| Fenster D1 | [Anker − 0,5 s; + 4,5 s) | `build_windows.VOR_NS/NACH_NS` | Pollnachlauf 5,5/6,9 s, Fensteranteile | Daten (Ableitung nur in Doku) |
| Merkmale | 13 (`kern+abstand`) | `build_features.MERKMALE`, `a1_pooled/manifest.json` | Ablation OOF (0,768 → 0,866); History verworfen (Argument) | Auswahl nach OOF |
| Modelle | LR C = 1, max_iter 5000, skaliert; RF 500/leaf 2/sqrt, Seed 20261002; D7 feste Blätter | `train_eval.py:124–152` | fest, keine Suche; nested CV nur beschreibend | Festlegung |
| Gewichte / Imputation | 1/(5·n_Klasse); Median je Trainingsfalte | `build_folds.py:208–221`, `train_eval.py:351–358` | Docstring | Festlegung |
| Falten | nach Run; A/C/D 2, B 4, pooled 2 | `build_folds.SCHEMATA` | Cross-Run | Design |
| R1 | Follow-up < 4,5 s nach letztem Root des Knotens | `regeln.py:35–53` | = Kontextlänge; 118 markiert, 0 Ziele | Daten |
| B1_trigger | Rückstellung 29,9–33,6 s nach Auslöser (shock oder open/close mit zweitem Frame) | `regeln.RESTORE_VON_NS/BIS_NS` | Rückstellungen 30,00–33,52 s im Entwicklungssatz, nicht OOF | Daten (In-sample) |
| D6 | ±0,5 s | `analyse_kern.KOPPLUNG_TOLERANZ_S` | 225/228 Anker, vor Driftmessung; Sensitivität 0,45–0,75 s identisch | Daten |
| A3-Kandidat | tcp_8444-Verbindung, Blockfolge ≠ Leerlaufzyklus `4226|1551 > 781|1457 > 787|31` | `analyse_kern.py:3513–3522` | Baseline-Bezug (13 Runs) | Daten |
| A3-Tabelle | exakte Nutzlast → Mehrheit: 1004/1006/1037/1054/1060/1818/1835/1841; sonst unknown | `regeln_a3.A3Tabelle`, `train_final_holdout.py:220–253` | je Falte aus Trainingsruns; final aus 18 B/D-Ereignisruns | Daten |
| A3-Follow-up | shock < 4,5 s nach open/close-Fenster; restore nie Alert | `regeln_a3.A3Folge` | induzierte Erschütterungen 1,24–3,09 s | Daten |
| Fusion | strict / fallback; A3-Klasse überschreibt A1 | `regeln_fusion.ausgang` | fest, beide berichtet | Festlegung |
| Entscheidungszeit A1 | t0 + 4,5 s + 0,1 s = 4,6 s | `live_tracker.py:70`, `konfig.ENTSCHEIDUNG_NACH_NS` | Kontext + ACK-Frist | Konstruktion |
| A2 | Historie 5/3, G2 < 0,95, G3 p > 0,5, negativ ab 5 s | `regeln_a2.py:46–49`, `eval_a2.py:116` | Plan 05.10., vorab | Festlegung |
| FF2-Fenster | [−0,5; +1,5] s um den Root | `konfig.FENSTER_*` | D6 + A3-Latenz 0,80 s + +781-B bis 1,11 s + Drift; Maximalversatz = 1785-B-Fall | Daten (In-sample) |
| `t_dec` | max(root + 4,6 s, entscheidbar_ns) | `entscheider.py:86–88` | A1-Tracker; auf E0 nie bindend | Konstruktion |
| Pfadindikatoren | aktiv ≤ 40 s; Fehlerschleife ≥ 4/10 s; eth0_still 30 s; a2_luecke 30 s | `konfig.py:64–68` | Takte 31,31 s / 1,33 s / 10 s (Baselines) | Daten (In-sample) |
| Funkindikator | Counter-Sprung ≤ 60 s | `konfig.A1_FUNK_LUECKE_NS` | festgelegt | Festlegung [unklar] |
| Zustellreferenz | Fenster, `verspaetet` bis 60 s | `referenz.py:52–57` | festgelegt | Festlegung [unklar] |
| Pfadreferenz | Client-Zyklus in 40 s vor t_dec | `referenz.py:60–66` | = Indikatorwert, andere Quelle | Festlegung [unklar] |
| E7 | 24 h ± 5 min, Fehlercode −32001, Nachlieferung 120 s, Phasenrand 60 s | `konfig.py:81–84`, `e7.py:75` | Hersteller (24 h), B-LONG (Code); 120/60 s ohne Herleitung | Festlegung |
| Referenztoleranzen | Label↔Meldung 15 s; Kopplung Erschütterung 5 s; Zigbee↔API −0,1…1,5 s; Sperren 60/150 s | `build_eval_reference.py:89,104`, `build_zigbee_ground_truth.py:112`, `build_busy_intervals.py:72–73` | gemessene Maxima mit Reserve | Daten |

### 5.1 Vollständige Werteliste FF1 mit Herkunft, Bewertung und Übertragbarkeit (Bestandsaufnahme 25.10.2026)

**Umfang.** Alle aktiven Skripte in `02_BL_events/` (ohne `_*`-Ordner, `docs/evt-old`, Archive; rund 80 Dateien, 30 000 Zeilen), dazu die Aufnahmeskripte. Aufgenommen ist jeder fest kodierte Wert, der Ergebnisse steuert; rein technische Werte stehen gesammelt in 5.1.9. Die Herkunft ist die im Code oder in `02_BL_events/docs/` angegebene; nachgeprüft am Code: 52 B, D1, D6, B1-Fenster, Sperrintervalle, Kopplung 5 s, Blockpausen-Parameter. Nichts wurde geändert.

**Legende.**
- **Herkunft:** P = Protokoll/Standard (IEEE 802.15.4, Zigbee, TCP, TLS); H = Hersteller/Gerät (Bosch, Testbed); M = gemessen an eigenen Daten (*in-sample* = auf dem ganzen Entwicklungssatz bestimmt, der später auch ausgewertet wird; *OOF* = je Falte aus Trainingsruns); V = Versuchsplan; K = Konstruktion (folgt aus anderen Werten); F = Festlegung ohne Herleitung; E = nach Sicht auf Ergebnisse gewählt.
- **Übertragbar:** ja = gilt für ein anderes Zigbee-System mit Hub; Verfahren = die Methode, den Wert zu bestimmen, ist übertragbar, der Wert nicht; nein = system-, geräte- oder installationsspezifisch.
- Dateikürzel: `ak` = `NEW_analysis_captures/analyse_kern.py`, `ae` = `analyze_events.py`, `bw` = `features/build_windows.py`, `bf` = `features/build_features.py`, `te` = `models/train_eval.py`, `fo` = `models/build_folds.py`, `rg` = `problem_b/regeln*.py`, `bzg` = `prepare/build_zigbee_ground_truth.py`, `ber` = `prepare/build_eval_reference.py`, `bbi` = `prepare/build_busy_intervals.py`, `cef` = `capture_event_final.sh`.

#### 5.1.1 Beobachtung und Rohdaten

| Wert | Ort | steuert | Herkunft | Bewertung | Übertragbar |
|---|---|---|---|---|---|
| Funkkanal 11, Sniffer `/dev/ttyACM0` | `cef:67–68`, `capture_baseline.sh:20–21` | Aufnahme | H, nirgends begründet (Kanal des Netzes) | notwendig, unkritisch | nein (je Installation) |
| Controller 192.168.4.25, MAC 64:da:…, Gateway 192.168.4.1 | `ak:202–204` | Richtung, Rolle der Pakete | H (Testbed) | unkritisch; `GATEWAY_IP` ungenutzt | nein |
| Sensorliste: 3 EUI-64 → Koordinator / Bewegung / Kontakt; Bits 0/1 des ZoneStatus → Dienst | `ak:210–214`, `bzg:86–96` | Senderrolle; Dekodierung der Ground Truth | H (Testbed, Notiz zur Zigbee-GT) | nur Rolle und Referenz, kein Merkmal | nein |
| Port 8444 (lokale API), 443 (Cloud), 53/123/5353/67–68 | `ak:877–902` | Dienstzuordnung A2/A3 | P, **8444 H** | richtig | 8444 nein |
| Long-Poll: Timeout 30 s, api-version 3.12, Abo `com/bosch/sh/remote/*` | `start_longpoll.sh:29–63` | Referenz-Client | H; 30 s unbegründet | Referenz, kein Merkmal | nein |
| tshark-Profil „angreifer“ (ohne Schlüssel), `tcp.desegment_tcp_streams:FALSE` | `extract_fields/extract_packets.py:41, 63` | Beobachtermodell; eine Zeile = ein Paket | K | richtig | ja |
| Gültigkeitsfenster = Überlappung beider Kanäle | `prepare/build_run_index.py:110–111` | auswertbarer Zeitraum | K | richtig | ja |
| Funkwiederholung = (Quelle, Security-Counter) schon gesehen; nur markiert | `prepare/build_prepared_packets.py` (K29) | keine Doppelzählung | P/K | richtig | ja |
| Sollwerte der Extraktions-QC: 127 B max., ACK ohne FCS 3 B, 1 PAN, 3 Kurzadressen | `analysis_pipeline/extract_fields/helper.py:58–69` | Prüfung | P (127, 3 B) bzw. M (Testbed) | nur QC | teilweise |

#### 5.1.2 Referenz (Ground Truth) und Datenauswahl

| Wert | Ort | steuert | Herkunft | Bewertung | Übertragbar |
|---|---|---|---|---|---|
| IAS-Zone-Cluster 0x0500; Koordinator als Quelle ausgeschlossen | `bzg:80, 129` | Statusdekodierung | P (ZCL) | richtig | ja |
| Counter-Sprung > 100 = Rejoin statt Verlust | `bzg:104` | `zeit_unsicher`, Sperrintervalle | F („Konvention“) | unkritisch: alle beobachteten Lücken = 1 Frame | ja |
| Abnahme Zigbee-GT gegen API: −0,1 … +1,5 s | `bzg:112` | Prüfung der Referenz | M (−0,02 … 1,31 s) | gut belegt | Verfahren |
| **Kopplung induzierte Erschütterung 5 s** | `ber:104` | shock_from_open/close statt eigenständig | M: 1,25–3,25 s, breite Lücke; trifft die Labelaufteilung exakt (50/80) | sehr gut belegt | Verfahren (Wert gerätespezifisch) |
| Label ↔ Meldung 15 s | `ber:89` | gelabelt / ungelabelt | M (Maxima 7,5 / 3,3 / 8,6 s) + unbezifferte Reserve | ausreichend | Verfahren |
| Meldung → Zigbee-Anker 10 s | `ae:169` | Ankertabelle | M (max. 2,38 s) + Reserve | ausreichend | Verfahren |
| NO_VIBRATION ist keine Handlung | `ber:78–83` | Zuordnung Meldung → Handlung | H (30-s-Timer) | richtig | nein |
| Dienste: ShutterContact, VibrationSensor, LatestMotion / SoftwareUpdate, BatteryLevel | `prepare/build_api_ground_truth.py:55–56` | Sensor- vs. Systemmeldung | H (Bosch-API) | richtig | nein |
| Analysekontext −10 / +40 s | `ae:162–163` | Ereignisanalyse | M (Polltakt 15/7,5 s; Rückstellung ≤ 33,5 s) | nur Analyse | Verfahren |
| eth0-Folgesuche 5 s | `ae:194` | Ereignisanalyse F | M (−0,43 … +1,11 s) | nur Analyse | Verfahren |
| **Sperrintervalle 60 s vor / 150 s nach jeder Meldung** | `bbi:72–73` | Negativfenster (idle) | **F**; Begründung „entspricht der Fensterbreite“ **veraltet** (altes 60-s-Fenster, D1 hat 5 s); 150 s „bewusst großzügig“ | konservativ und unschädlich (≈ 28 h freie Baseline), aber Begründung im Code falsch | ja |
| Ausschlüsse E-W-B-GEN, E-COMBI, E7 | `bw:175–176`, `ff1_gemeinsam.py:25`, `bzg:113` | Datenrolle | V | richtig | – |
| Konfiguration und Rolle je Baseline | `analyze_baseline.py:133–150`, `bw:179–180` | Pools, Falten | V | richtig | – |

#### 5.1.3 Verkehrsanalyse und Bezug (Grundlage der IP-Kandidaten)

| Wert | Ort | steuert | Herkunft | Bewertung | Übertragbar |
|---|---|---|---|---|---|
| Blockpause je Dienst = Mitte des breitesten leeren Tals (log-Skala), je Falte aus Baselines gelernt | `ak:1771 ff.`, `models/fold_bezug.py` | Blockschnitt, `entscheidbar_ns`, alle A2/A3-Blöcke | M (OOF); Werte z. B. 1,0 s (8444), 1,78 s (443) | Verfahren gut | Verfahren |
| **Histogrammkanten 4 je Dekade (0,1 ms–1000 s); Tal = Klasse mit < 0,1 % der Abstände** | `ak:308–309` | Lage der Blockpause | **F, ohne Herleitung und ohne Sensitivität** | **offenste Stelle in A2/A3**: wirkt auf alle IP-Kandidaten | ja (generisch), ungeprüft |
| Rand „angeschnitten“ = Blockpause | `ak:2625–2627` | Ausschluss von Randblöcken | K | richtig | ja |
| Nutzlasttoleranz 1 B | `ak:374` | robuste Blockklasse | M (Schwankung 1 B, nächster Unterschied > 50 B); Kommentar nennt eine Spanne von 2 B (5704–5706) | ausreichend | Wert nein |
| Taktfest: ≥ 3 Ereignisse; Streuung (IQR/Median) ≤ 5 %; ≥ 80 % innerhalb einer Verbindung | `ak:331–333` | Taktkatalog → A2-Hintergrund | 3 K; **5 % F**; 0,8 M (echte Takte ≥ 0,9, Zweifelsfälle 0,67–0,75) | 5 % unbegründet | generisch |
| Leerlaufzyklus = häufigste Blockfolge auf tcp_8444 (`4226\|1551 > 781\|1457 > 787\|31`) | `ak:3487`, `ak:3513–3522` | A3-Kandidat = jede abweichende Folge | M (Baselines) | richtig | Verfahren |
| Takt-Verbindung = häufigster DNS-Name; DNS-Vorlauf 5 s | `ak:1521, 394` | Takt nie A2-Kandidat | M (DNS: Median 25 ms, max. 2,2 s) | richtig | Verfahren |
| Aufbaupause 5 s; Episodenlücke 30 s; Kettentoleranz 1 s; Prüfrand 60 s | `ak:260, 395–397` | Sonderintervalle (Cloud-Neuaufbau, Verbindung außer Takt) | 5 s aus 10-s-Lebenszeichen abgeleitet; **30 s, 1 s, 60 s F** | wirken nur auf Sonderintervalle | ja |
| Schnelle Pollfolge: Abstand < 0,5 × Q75; ≥ 3 kurze Abstände; Umfeld 1 s | `ak:283–285` | Beschreibung Z2, „regulär“ in T | M (zweigipflig 0,5 s gegen 7,5/15 s); 1 s F | unkritisch | Verfahren |
| Austauschlücke 2 s | `ak:291` | Gruppierung zu einem Austausch, `hn_austausch`-Anker | M (innerhalb < 0,6 s, zwischen > 5 s) | gut belegt | Wert nein |
| NWK-Wiederholungsfenster 10 s; Sequenzen modulo 256 | `ak:299, 1474` | NWK-Wiederholungen | P (8 Bit) + M (< 0,5 s gegen > 600 s) | gut belegt | ja |
| Bekannte Rahmenarten {ack, data_request, daten}; seltene Länge < 1/h; Quantil 0,99 | `ak:255–258, 1276` | Auffälligkeitslisten (U1) | M/F | nur beschreibend | – |
| A2-Kandidat: tcp_443, nicht Takt, nicht angeschnitten, Nutzlast > 0, Klasse nicht im Hintergrund | `ak:3525–3528` | Cloud-Kandidaten | K | richtig | Verfahren |
| A2/A3-Trennung: tcp_8444 nur A3 | `ak:235–239` | Sichten | K (Entscheidung 27.09.) | richtig | nein (8444) |

#### 5.1.4 Funkkandidat (A1) und Kontextfenster

| Wert | Ort | steuert | Herkunft | Bewertung | Übertragbar |
|---|---|---|---|---|---|
| **Kandidat = 52-B-Datenframe Sensor → Koordinator, keine Wiederholung** | `ak:340`, `problem_b/build_candidates.py:128–140`, `live_tracker.py:117` | Kandidatengenerator A1 | **M in-sample aus der Referenz**: alle 388 Referenzframes des Entwicklungssatzes 52 B, jede Meldungsart; Code: „die Ereignisanalyse muss ihn als Messung ausweisen“ | für Bosch richtig; **Candidate Recall = 1,0 ist dadurch Definition, kein Befund**; ein Angreifer ohne Referenz müsste die Länge anders finden | **nein** (Gerät, Firmware, Sicherheits-Overhead) |
| Koordinator 0x0000; Broadcast 0xffff und leer kein Sensor; Rahmenarten 0x0001–0x0003; Data Request 0x04 | `ak:205, 218–220`, `bf:208` | Richtung, Rahmenart | P | richtig | ja |
| **Kontext −0,5 / +4,5 s (D1)** | `bw:165–166` | Merkmalsfenster, R1, A3-Folgeregel, Entscheidungszeit | M in-sample: Primärsignatur ~0,5 s, induzierte Erschütterung ≤ 2,5 s (67/67), 2. Bewegungsaustausch 3,77–3,89 s; +6 s verworfen, weil Öffnen→Schließen ≥ 6,17 s; −0,5 s = D6 (Uhrenversatz) | gut begründet; die 6,17 s sind Eigenschaft des **Versuchsplans** | **nein** (Zeitkonstanten gerätespezifisch) |
| Fokus-Regel: Kandidat (Problem B) bzw. erster Datenframe, sonst Data Request (Problem A) | `bf:397–404` | Bezugsknoten aller Merkmale | K; trifft in 194/194 Ereignis- und 655/655 Negativfenstern den Ankerknoten | gut | ja |
| Längenklassen 51 / 43 B (Sensor → Koordinator), 43 / 48 B (Koordinator → Sensor), Rest „sonst“ | `bf:412–427` | Zählmerkmale | H/M (Analyse P: Bewegung = 52 + 51 + 2 × 43, 2 × 48) | richtig für Bosch | **nein** |
| Zweiter 52-B-Frame = 52 B nach dem Kandidaten im Kontext; Abstand dazu | `bf:415–423` | `zweiter_52_vorhanden`, `zweiter_52_abstand_s` | K (Analyse N: induzierte Erschütterung, 2. Bewegungsaustausch) | trägt die Klasse (Frame-Drop: 47–79 % je Modell) | Verfahren |
| ACK-Frist 100 ms (erster ACK gleicher MAC-Sequenz) | `ak:367`, `bf:333–347` | `n_ack_pending`, Entscheidungszeit | M (12 854 Frames: Median 0,54 ms, max. 21,3 ms) | großer Puffer, gut | ja |
| Nachlaufkette: Abstand < 2 s | `bf:202` | `nachlauf_*` (nur QC, nicht im Modell) | M (0,5 s gegen 7,5/15 s) | gut | Wert nein |
| Rückblick 65 s | `bf:206` | `dt_voriger_52_s` (History, nicht im Modell) | M (Rückstellung ≤ 62 s) | ohne Wirkung | – |
| Kopplung A2/A3 an den Fokus ±0,5 s (D6) | `bf:194, 476–486` | `fusion_a2_bei_fokus`, A3-Merkmale | M in-sample (siehe 5.1.7) | wie D6 | nein |
| Negativfenster: Herkünfte `hn_bericht_52b` > `hn_austausch` > `idle_raster`; Raster 5 s ab `valid_from` | `bw:432–439` | idle-Fenster in Problem A | K (D4: verhindert Anker-Artefakt) | gut; Rasterphase fest | ja |
| Klassen window_open, window_close, motion, shock (nur eigenständig), idle; Folgemeldungen ohne eigenes Fenster | `bw:170–171, 297, 318`, `fo:112` | Labelraum | V (Arbeitsplan 2.3) | richtig | Verfahren |

#### 5.1.5 Merkmale und Modelle

| Wert | Ort | steuert | Herkunft | Bewertung | Übertragbar |
|---|---|---|---|---|---|
| **13 Merkmale „kern+abstand“** (12 Kern + `zweiter_52_abstand_s`) | `bf:216–220`, `features/make_feature_set.py:157`, `problem_b/build_candidates.py:117` | Merkmalsraum | Familien aus Analyse P/N/F/V (in-sample) + **E**: nach Hauptlauf und Ablation per OOF gewählt (kern 0,77 → kern+abstand 0,87) | inhaltlich begründet, aber **Design-Leakage** (`docs/problem_a_freeze.md`) | Familien ja, Werte nein |
| History verworfen; Nachlauf nur QC; A2-Nutzlasten nicht im ML-Modell | `make_feature_set.py:98`, `bf:243` | Ausschlüsse | History: Begründung „kodiert Versuchsraster“, Entscheidung **nach** Ablation (E); A2: D5, nach Hauptlauf umgesetzt | vertretbar, dokumentiert | – |
| LR: C = 1, max_iter 5000, Skalierung; L2/lbfgs/multinomial **implizit** (sklearn-Default) | `te:127, 359, 372` | Hauptmodell | F (nicht getunt; Sensitivität C ∈ {0,1; 1; 10}) | richtig; nicht gesetzte Defaults sind versionsabhängig (sklearn 1.9.0) | ja |
| **LR als Hauptmodell** | Freeze | Berichtete Hauptzahl | **E** („liegt in jedem Set über RF“) | vertretbar, aber nach Ergebnis | – |
| RF: 500 Bäume, min_samples_leaf 2, sqrt, max_depth None; Seed 20261002 | `te:124–126` | Sekundärmodell | F (Seed = Entscheidungsdatum); Sensitivität leaf {1; 2; 5}, Seeds 1–5 | ok | ja |
| D7-Regel: Blätter n52 = 0 / n51 ≥ 1 / n52 ≥ 2 / sonst; Gleichstand → idle | `te:143–152` | Regelbaseline | M in-sample (explorativ, P/N/F), dann eingefroren | als Baseline ok | **nein** |
| Klassengewicht 1/(5 · n_Klasse), Gewicht × N (mittleres Gewicht 1) | `fo:209–210`, `te:343–349` | Balancierung | K | richtig | ja |
| Imputation Median der Trainingsfalte, leere Spalte → 0 | `te:356–358` | NaN | F (üblich) | ok | ja |
| Falten: A/C/D je 2 (run01/02), B 4, pooled/pooled_BD 2; B-Paarung run01+03 gegen run02+04; Baselines reihum (kurz → lang → Session) | `fo:116–138` | Kreuzvalidierung nach Run | K; die B-Paarung ist **nicht begründet** | ok | – |
| Robustheit/nested: Raster C {0,1; 1; 10}, leaf {1; 2; 5}; Seeds 1–5; Gleichstand → Hauptlaufwert | `models/robustheit.py:82–87, 243–247` | Sensitivität | F; Variante „kern+abstand“ fest gesetzt (Folge von E) | nur Bericht | ja |

#### 5.1.6 Nachverarbeitung im Strom (R1, B1) und Entscheidungszeit

| Wert | Ort | steuert | Herkunft | Bewertung | Übertragbar |
|---|---|---|---|---|---|
| R1: Kandidat < 4,5 s nach dem letzten Root des Knotens = Folgekandidat | `rg` (`regeln.py:35–53`), `build_candidates.py:196` | Root/Follow-up | K (= NACH_NS); 118 markiert, 0 Ziele | richtig | Verfahren |
| **B1-Rückstellfenster 29,9–33,6 s nach dem Auslöser** | `regeln.py:26–27` | Unterdrückung von Rückstellungen | H (30-s-Timer des Sensors) + M in-sample (30,00–33,52 s); Ränder −0,1 / +0,08 s **nicht hergeleitet** | im Kern richtig; **Untergrenze knapp** (+0,2 s → Macro-F1 0,752; ein Schließen nach 29,97 s fälschlich unterdrückt; 28-s-Haltestufe liegt nahe) | **nein** |
| B1-Auslöser: shock oder Öffnen/Schließen mit zweitem 52-B-Frame | `regeln.py:103–104` | wann `shock_active` beginnt | K aus Beobachtung (45/49 Öffnen induzieren Erschütterung); keine ausdrückliche Herleitung | plausibel | nein |
| B1_trigger statt previous_root | `regeln.py:29–32` | Hauptvariante | K; **ausdrücklich nicht nach Ergebnis** (previous_root wäre besser: 0,818 gegen 0,807) | vorbildlich | ja |
| Entscheidungszeit 4,6 s (4,5 s + ACK-Frist) | `live_tracker.py:70` | Latenz A1 | K („Konstruktion, keine Messung“) | richtig | – |
| Rückstellung 30,0 ± 0,1 s (nur Analysespalte) | `problem_b/eval_candidates.py:95–96` | `kandidat_30s_davor` | M (30,000–30,020 s) | keine Regel | – |

#### 5.1.7 IP-Pfade A2/A3 und Fusion

| Wert | Ort | steuert | Herkunft | Bewertung | Übertragbar |
|---|---|---|---|---|---|
| **Kopplungstoleranz ±0,5 s (D6)** | `ak:356`; `eval_a3.py:117`, `fusion_a1a3.py:96` | Block ↔ Anker/Root | M in-sample (Versatz −0,36 … +1,11 s; ±0,5 s: 225/228 = 98,7 %); Plan nannte 1–2 s, kleiner gewählt, weil Cloud-Abdeckung bei ±2 s nur scheinbar steigt | gut begründet; Sensitivität 0,45–0,75 s ohne Effekt | **nein** (Uhrendrift −165 ppm, Latenz) |
| A3-Nutzlasttabelle (1004 open, 1006 close, 1037/1818 motion, 1060/1841 shock, 1054/1835 restore), exakter Abgleich, Mehrheit | gelernt (`regeln_a3.py:45–63`, `train_final_holdout.py`) | A3-Klasse | M (OOF je Falte; final aus 18 B/D-Ereignisruns) | Verfahren gut; 1818 nur in 4/8 Falten, 1785 in keiner | **nein** (Gerät, Client, Firmware; Update 29.10.2026) |
| A3: unknown → kein Alarm; restore nie Alarm; Folge-shock < 4,5 s nach open/close kein Alarm | `regeln_a3.py:79–85` | A3-Ausgang | K; Folgefenster „gestützt, nicht scharf bestimmt“ (1,24–3,09 s) | ok | Verfahren |
| A2: Historie ≤ 5, mindestens 3; G2 Quotient < 0,95; G3 p > 0,5, 6 Größen; Negative ab 5 s; G2/G3 nur Konfiguration C, D | `regeln_a2.py:46–53`, `eval_a2.py:116`, `build_candidates_a2.py:93` | Cloud-Erkennung | F (Plan 05.10., vorab, ohne inhaltliche Herleitung); G3-Positive ±0,5 s (D6) | sauber vorab, aber unbegründet | generisch; App-Takt ~20 s nein |
| Fusion: Paarung eins zu eins, engstes Paar zuerst, ±D6; strict / fallback; strict entscheidet bei Root + 0,5 s | `regeln_fusion.py:48–131`, `fusion_a1a3.py:207` | Ausgang A1+A3 | K, beide vorab und beide berichtet | richtig | ja |
| Hauptmodell lr, Schema pooled; Holdout-Konfiguration B; A3 primary (B, D) / secondary (B) | `eval_holdout.py:177`, `train_final_holdout.py:103–107` | berichtete Zahlen | F/V | – | – |

#### 5.1.8 FF1-Nachauswertung (`ff1_auswertung/`)

| Wert | Ort | steuert | Herkunft | Bewertung |
|---|---|---|---|---|
| B1-Sensitivität ±0,05/0,1/0,2/0,5/1,0 s; D6-Raster 0,1–2,0 s (11 Werte) | `ff1_sensitivitaet.py:64–65` | Sensitivitätsraster | F, vorab, nichts gewählt | sauber |
| Haltezeitklassen 5/15/28/40/120 s | `ff1_zustand_haltezeit.py:98` | Strata | V | – |
| Überlappungsmuster: ≥ 10 Polls oder erster Poll < 0,45 s | `ff1_haltezeit5.py:89–90` | Diagnose 5-s-Stufe | **E** (aus dem gesichteten Befund), nur beschreibend | post hoc, so kennzeichnen |
| −0,5 / +4,5 s und 2 s als Literale kopiert | `ff1_haltezeit5.py:87–88` | Kontext, Pollkette | Kopie statt Import | **Konsistenzrisiko** |
| Frame-Drop: Zeitausfälle 0,25/0,5/1/2/4,5 s; Nachlauf 4,5 + 2 · 4,6 + 1 s | `ff1_framedrop.py:71–72` | Szenarien | F/K | vorab |

#### 5.1.9 Rein technische Werte (ohne Einfluss auf Ergebnisse)

Bildraster 10/60 s und Zufallsfensterlängen 2–60 s (`ak:249–250, 330`); Drift-Fit-Kriterien (≥ 5 Punkte, Anteil ≥ 0,5, Spanne ≥ 300 s, MAD ≤ 5 ms, KI ≤ 30 ppm, Scan −300…+50 ppm; `analyse_clock_drift.py:148–168`, „Festlegung der Nutzerin 04.10.“, nur QC; Drift-Sensitivität ändert keine Aussage, max. Δ 0,022); Capture-Warnung bei Pausen > 12 s (`analyze_traffic.py:87`); Live-Technik am Pi (Takt 0,2 s, Transportreserve 2 s „Annahme“, Warnung ohne Frames 20 s; `live_pi.py:133–156`); Aufnahme-QC und Ablauf (Vorlauf 45 s, Nachlauf 60 s, API-Check 35 s, Sync-Toleranz 15 s, ≥ 20 Zigbee-Frames, Mindestdauern; `cef:83–117, 508–535`); Versuchsplan der Abstände (E-W 90–150 s, E-S 60–110 s, E-M 220–290 s, 5 Trials je Run; GEN bewusst außerhalb dieser Bereiche).

#### 5.1.10 Bewertung und Übertragbarkeit (Zusammenfassung)

1. **Übertragbar ist das Verfahren, nicht die Zahlen.** Generisch sind die Protokollkonstanten (Koordinator, Rahmenarten, Sequenzen, Wiederholungserkennung), die ACK-Frist, die Modellparameter und die Logik: Fokus-Regel, R1/B1 als Zustandsregel, kausale Eins-zu-eins-Paarung, strict/fallback, Lernen von Blockpause und Leerlaufzyklus aus Baselines. Gerätespezifisch und bei einem anderen System neu zu bestimmen sind: Kandidatenlänge 52 B, Längenklassen 51/43/48 B, Kontext 4,5 s, B1-Rückstellfenster (30-s-Timer), D6 (Uhrendrift, Latenz), Nutzlasttabelle, Port 8444, Poll- und Berichtstakte, D7-Blätter.
2. **Woher das Wissen stammt.** Alle gerätespezifischen Werte sind aus gelabelten Ereignisaufnahmen mit entschlüsselter Zigbee- bzw. API-Referenz bestimmt. Ein Beobachter ohne solche Referenz könnte sie so nicht ableiten. Für ein anderes System braucht es mindestens eine Baseline (Blockpausen, Takte, Leerlaufzyklus) und eine gelabelte Ereignisaufnahme mit Klartextreferenz. Das ist eine Einschränkung des Bedrohungsmodells und gehört in die Diskussion.
3. **Gültigkeit (nicht nur Übertragbarkeit).** In-sample gesetzt sind 52 B (daher Candidate Recall definitorisch 1,0), D1, D6, das B1-Fenster und die D7-Blätter. Nach OOF-Ergebnis gewählt sind die Merkmalsvariante kern+abstand, der Verzicht auf History und LR als Hauptmodell. Alle FF1-Hauptkennzahlen sind deshalb Entwicklungskennzahlen; außerhalb liegen nur GEN (n = 10) und COMBI (n = 11).
4. **Robust gegen die genaue Wahl** sind die Werte mit klarer Lücke in den Daten: Kopplung 5 s, ACK-Frist, Austauschlücke 2 s, Nachlaufkette 2 s, Taktanteil 0,8, D6 (0,45–0,75 s ohne Effekt). **Empfindlich** ist die B1-Untergrenze.
5. **Ohne Herleitung und ohne Sensitivität, mit breiter Wirkung:** Histogrammkanten (4 je Dekade) und Talanteil (0,1 %) der Blockpause, Taktstreuung ≤ 5 %. Sie bestimmen alle A2/A3-Blöcke und sind die offenste Stelle der IP-Seite.
6. **Faltenstabilität (25.10.2026, `02_BL_events/ff1_auswertung/README.md`):** In jeder Falte allein aus den Trainingsruns mit vorab festgelegten Regeln bestimmt: 52 B stabil (Candidate Recall der Testziele 1,0); Kontextende 4,5 s stabil bis auf einen bekannten Sniffer-Verlust; Kopplung 0,4–0,5 s (Grenzfall, 3 Versätze); B1-Untergrenze 29,9 s stabil; B1-Obergrenze, Austauschlücke und Nachlaufkette mit einer generischen Regel **nicht** reproduzierbar (beruhen auf inhaltlicher Zuordnung); A2-Blockpause empfindlich gegenüber den Histogrammparametern, A3 praktisch nicht.
7. **Verfahrensvalidierung (26.10.2026, `02_BL_events/ff1_auswertung/README.md`):** Das ganze Verfahren je Falte nur aus den Trainingsruns (B1-Fenster nach Regel, Modell und Variante per innerer Kreuzvalidierung), 24 Zwei-Falten-Teilungen: Ereignisebene 0,795 im Mittel (0,758–0,822) gegen eingefroren 0,805 (T00: 0,807, Run-Bootstrap 0,770–0,846). Auswahl-Leakage rund 0,01; kern+abstand in 48/48 Falten gewählt, LR in 39. Vorab-Regel: Aussage unverändert.
8. **Aufräum-Befunde (nicht korrigiert, FF1 eingefroren):** veraltete Begründung der Sperrintervalle (`bbi:72`); `GATEWAY_IP` ungenutzt (`ak:204`); kopierte Literale in `ff1_haltezeit5.py:87–88`; `NUTZLAST_TOLERANZ_B` = 1 B, obwohl der Kommentar eine Spanne von 2 B nennt; Funkkanal 11 und Long-Poll-Timeout 30 s nirgends begründet.

---

## 6. Maßgebliche Ergebnisse mit Quelle und Status

| Ergebnis | Wert | Quelle | Status |
|---|---|---|---|
| Problem A pooled, kern+abstand | LR 0,866 / RF 0,834 / D7 0,690 (5 Klassen) | `evaluation/problem_a/ablation_kern+abstand/metriken_set.csv` | E (Auswahl nach OOF) |
| Problem B A1 (pooled LR B1_trigger) | Macro-F1 0,807; 168/197; 232 Alerts; FA eng 37 / weit 64; 0,465 Alerts/h (38,72 h); 2 Ziele unterdrückt; Falten 0,798 / 0,817 | `problem_b/dedup/klassen.csv`, `fehlalarme.csv`, `je_falte.csv`; `evaluation/ff1/ff1_stufen.csv` | E |
| A1 Stufen | Kandidat 197 (def. 1,0) → Klasse 169 → Nachverarbeitung 168 | `ff1_stufen_uebersicht.csv` | E |
| A3 (B+D) | 0,975; 114/117; 3 FA; Candidate Recall 0,983; 82 unknown; Latenz 0,248 s (q90 0,294, max 0,799) | `problem_b/a3/zusammenfassung.csv` | E |
| A2 | ohne App 0/118 gekoppelt; D G1 0,372 (176 FA) / G2 0,469 / G3 0,483 | `problem_b/a2/zusammenfassung.csv`, `ff1_positionen.csv` | E |
| Fusion A1+A3 (B+D) | strict 0,987 (0 FA, 3 Ziele ohne Alert); fallback 0,953 (14 FA, 117/117) | `problem_b/fusion_a1a3/zusammenfassung.csv` | E |
| Holdout GEN (10 Ziele) | A1 LR 6/10; A3 9/10; strict 9/9; fallback 10/10; 0 FA Fusion | `holdout/gen_technischer_rerun_rohdatenpfad/kennzahlen.csv` | U (klein) |
| Stresstest COMBI (11 Ziele) | A1 7/11 (4 Schließen → shock); A3 11/11; Fusion 11/11 | `holdout/combi/kennzahlen.csv` | U (klein) |
| Zustand × Haltezeit | close aktiv 9/27 vs. inaktiv 21/22; Signatur identisch 49/49/49 | `ff1_zustand_haltezeit.csv`, `ff1_primaersignatur.csv` | E |
| 5-s-Stufe | 9/10 durch Poll-Überlappung | `ff1_haltezeit5*.csv` | E (Hypothese) |
| Schwellen | B1 Untergrenze +0,2 s → 0,752; D6 0,45–0,75 s invariant | `ff1_sensitivitaet_*.csv` | E |
| Drift | −165,1 ppm; keine Aussage kippt (max Δ 0,022) | `qc/clock_drift/` | QC |
| Live | Replay identisch (0 Abweichungen); 3 Läufe nachspielbar | `problem_b/live/replay_vergleich.json`, `live_logs/` | T (kein Evaluationsnachweis) |
| **FF2 E0** | Stand OOF: Oracle×Oracle 117/117; LR×Detektor 143: 127 konsistent, 16 Alarme (14 A1-Fehlalarme + 2 unknown 1785/1818 B), IDS1 15 + 1 unbegründete Enthaltung, 0,515/h; Fehlerbilanz 97/16/2/2 | `03_IDS/output/e0_zusammenfassung.csv`, `e0_fehlerbilanz.csv` | I, T, E |
| FF2 Indikatoren | inaktiv nur Startphase; Fehlerschleife B-LONG 89,9 s (Latenz 3,0 s) + E-W-B run01 3,1 s; 11 Counter-Sprünge = GT; a1_funk-Lücke an 6 Entscheidungen ohne Wirkung | `e0_indikatoren.csv`, `e0_counter_spruenge.csv`, `e0_entscheidungen.csv` | E |
| G2 | 120→120→117→117→117→115→115 (113/2, OOF); Vierfelder 113/2/2/0; A3 ohne A1 185/314 | `03_IDS/output/g2/*` | I, T, E |
| G1 | 2 Betriebsepisoden/31,06 h; 143/143 Pfad aktiv; 16 = 14 + 2 (OOF) | `03_IDS/output/g1/*` | I, T, E |
| Phase 2 | Statusreport 7 201,3 s, Rückstellspur 66/67 vs. 0/20; +781 B bei Phase 1,035–1,048 s (28/28) | `03_IDS/output/phase2/*` | E (explorativ) |
| E7 | Lauf 1 läuft; keine Ergebnisse | – | G |

---

## 7. Ein Ereignis durch alle Stufen: E-W-B run02, Trial 2 (Öffnen und Schließen)

Vollständig nachverfolgt in `03_IDS/docs/FALLBEISPIELE.md` (Fall 1) und oben in D.5–D.11, E.4. Kurzfassung mit den echten Werten:

| Stufe | Öffnen (k00005 / _0005) | Schließen (k00007 / _0007) |
|---|---|---|
| Rohframe (Stufe 1/2) | Frame 217, 52 B, 0x748c → 0x0000, Counter 46498, `epoch_ns 1787673302771279000` | Frame ~310, 52 B, +29,97 s |
| Referenz (Stufe 3) | Zigbee OPEN (Frame 217), API OPEN +0,131 s, Label Trial 2 | Zigbee CLOSED, API CLOSED, Label Trial 2 (Haltezeit 28 s gemessen 29,46 s) |
| Ankertabelle | `E-W-B_run02_0005`, ok, Folgen: induziert +1,87 s (0006), restore +31,89 s (0008) | `_0007`, ok, Folgen: induziert (0009), restore (0010) |
| Problem A | Fenster w00003, 13 Merkmale (n_k2c_52 = 2, zweiter_52_abstand 1,871 s, n_polls 8, erster_poll 0,503 s), OOF LR window_open | OOF LR window_open (falsch; kein zweiter Frame wegen aktiven Erschütterungszustands) |
| Problem B A1 | Root, LR window_open p = 0,99998, B1 gemeldet | Root, LR window_open p ≈ 1,0 (falsche Klasse), **B1 fälschlich unterdrückt** (29,969 s nach k00005) |
| A3 | a3_0005, 1004 → window_open, Versatz −0,010 s, entscheidbar +0,272 s | a3_0007, 1006 → window_close, Versatz −0,016 s |
| Fusion | strict = fallback = window_open (Quelle A3, +0,272 s) | strict = fallback = window_close (A3 korrigiert A1) |
| FF2 (LR×Detektor) | gepaart a3_0005, t_dec = +4,6 s, Pfad aktiv, IDS0/naiv/IDS1 konsistent, Referenz ja/ja/verfügbar → richtig | keine Entscheidung (Root unterdrückt): Fehlerbilanz `a1_fehlen`; G2: A3+A1− (unterdrückt) |
| FF2 (Oracle×Oracle) | Root = Anker 0005, gepaart API +0,131 s, konsistent, richtig | Root = Anker 0007, konsistent, richtig |

Der Trial zeigt in einem Fall alle drei Mechanismen: Mehrdeutigkeit (Schließen ohne zweiten Frame → shock/open), Nachverarbeitungsfehler (B1 im Grenzbereich 29,97 s) und Positionsvorteil von A3 (Nutzlast benennt die Klasse).

---

## 8. Kritische Gesamtprüfung der Implementierung

### 8.1 Trennung von Eingabedaten und Bewertungsreferenz

**Sauber getrennt [Code, Tests].** Kein Merkmal und kein Indikator liest Labels, API-Klartext, entschlüsselten Zigbee oder den Schlüssel (`build_features.pruefe`, `test_verbotene_spalten`, `test_kandidatenstrom_ohne_referenz_und_adressen`, `test_b1_nur_beobachtbare_groessen`; `entscheider.py` nutzt nur `root_ns/alert/klasse` und `a3_ns/entscheidbar_ns/meldungsart`; `referenz.py` nutzt keine Indikatoren). Referenz wird überall **nachträglich** angehängt (`eval_candidates`, `eval_a3.haenge_referenz_an`, `eval_holdout` „Referenz zuletzt“). **Gewollte Ausnahmen:** Oracle-Eingaben (Referenz als Eingabevariante), Fensterlage in Problem A (Oracle-Segmentierung, als `offline_oracle_only` gekennzeichnet), Sperrintervalle aus der Referenz (bestimmen, welche Negativfenster existieren), Sonderintervall-Kennzeichen aus Systemmeldungen (nur Berichtsgruppe). G3 (A2) lernt mit D6-Zuordnung als Label.

### 8.2 Datenleckage und Abhängigkeiten

- **Design-Leakage Problem A (eingeräumt):** Merkmalsvariante `kern+abstand` und LR-Hauptmodell nach OOF-Ablationen am Entwicklungssatz gewählt; D7-Blätter am ganzen Satz entworfen. Deshalb sind 0,866 und alle davon abhängigen Zahlen Entwicklungskennzahlen (E).
- **B1-Fenster** 29,9–33,6 s aus den Rückstellungen des Entwicklungssatzes und dort bewertet; 45/118 Rückstellungen liegen 0,1 s über der Untergrenze. GEN/COMBI bestätigen 6/6 und 4/4 Unterdrückungen auf neuen Daten.
- **A3-Tabelle:** OOF je Falte korrekt (Test). Die finale Tabelle (18 B/D-Ereignisruns) ist für FF2 In-sample: die „Fehlerbilanz ok 98“ und „1 nur unknown“ sind In-sample-Größen; `konfig.py` behauptet „43 Entwicklungsruns“ (falsch).
- **FF2-Fenster und Schwellen** an E0 festgelegt (eingeräumt in `konfig.py`); das Fenster +1,5 s deckt genau den Maximalversatz 1,1145 s des 1785-B-Falls, der den einzigen Zustellungsalarm liefert.
- **Bezug je Falte:** nur aus Nicht-Test-Baselines (geprüft), aber aus Baselines aller Konfigurationen (dokumentiert); Blockpause tcp_443 schwankt 1,0 vs. 1,78 s (nur A2/Fusionsspalten betroffen).
- **Abhängigkeiten:** Ereignisse eines Runs teilen Bediener und Raster; Konfiguration und Aufnahmemonat konfundiert (B/D August); 16/30 FF1-Testruns mit Trainingsrun desselben Tages; Rückstellungen teilen die `gt_primaer_id` des Elternereignisses.
- **Holdout-Protokoll:** GEN dreimal berührt (Archivpipeline 17.09., Ad-hoc-Prüfung 29.09., COMBI in der Zigbee-Abnahme bis 14.10.), jetzt in `holdout_protokoll.md` nachgetragen; erste GEN-Öffnung abgebrochen, gültig ist der technische Rerun ohne Tag auf dem Commit (dokumentiert, SHA durch Test fixiert).

### 8.3 Abgrenzung Entwicklung / Modellauswahl / Test / unabhängige Prüfung

Entwicklung und Modellauswahl: 43 Runs (Problem A OOF, Problem B OOF, alle Regeln). Unabhängige Prüfung FF1: GEN (10 Ziele) und COMBI (11 Ziele), je einmal, Status U mit n klein. FF2: E0 ist Entwicklungssatz aller Schwellen; unabhängig wäre nur E7 (Lauf 1 läuft; E1/E2/E4 nicht aufgenommen). Die Spezifikation v1 wurde vor E7 eingefroren (Manifest, SHA der Hypothesen) — das ist die Vorab-Festlegung, die FF2 von einer Post-hoc-Auswertung unterscheidet.

### 8.4 Referenzpopulationen und Nenner

Konsistent und nachgerechnet: 197/339/232 (FF1), 117/143/804/27/31,06 h (FF2), 120→115 (G2). Bilanz je Run und je Referenzmeldung mit Zähler, Nenner und Bezugsmenge seit 27.10.2026 in `02_BL_events/pipeline_output/evaluation/ff1/ff1_referenzbilanz_*.csv` (390 Referenzmeldungen = 200 Primär + 120 Rückstellungen + 70 induziert; 388 Anker auf 387 Frames; 225/228 und 130/153 sind bedingte Koinzidenzquoten auf Ankern mit Status ok und vorhandener Sicht, kein Gesamtrecall der 200 physischen Ereignisse). Datensatzrollen zentral in `utils/configs.py`; `make_thesis_numbers.py` zählte E-COMBI bis 27.10. zur Entwicklung (44 statt 43 Runs). **Falsch in früheren Dokumenten:** „205 Entscheidungszeitpunkte“ (205 = Roots inkl. 62 ohne Entscheidung); „68 Folgeereignisse“ im Oracle (111); „2 + 59 unterdrückt“ (62, plus 1 ohne Referenz); „13 Kategorien“ (14); „79 Fehlerantworten 1630 B“ (74 × 1630 + 5 andere); „92,5 s Fehlerschleife“ (Zeit ab erster Fehlerantwort) neben „89,9 s“ (Indikatorzeit) ohne Abgrenzung; 16 vs. 17 Klassenkonflikte an Zielentscheidungen (17; die disjunkte Fehlerbilanz zählt den Alarmfall als `a3_nur_unknown`). Zwei Fehlalarm-Definitionen in FF1 (eng 37, weit 64) müssen in der Thesis benannt werden.

### 8.5 Datenbegründet vs. heuristisch

Datenbegründet (mit Rechnung im Repo): 52 B, D6, R1 (118/0), A3-Follow-up (Übergänge), Referenztoleranzen (15 s, 5 s), Fenster D1 (Nachlauf), B1-Fenster (Verteilung, In-sample), FF2-Takte (Baselines), 24 h (Hersteller + B-LONG). Heuristisch / unbegründet im Code: Vorlauf 45 s und Hold-Werte der Aufnahme, Sperre 150 s, 15 s statt 10 s Toleranz, `COUNTER_JUMP` 100, LR/RF-Parameter (fest), Funklücke 60 s, `verspaetet` 60 s, Pfadreferenz 40 s, Nachlieferung 120 s, Phasenrand 60 s, Fensterobergrenze 1,5 s. Per Prinzip gegen das bessere Entwicklungsergebnis: B1_trigger statt B1_previous_root; History-Merkmale verworfen.

### 8.6 Vorab-Festlegung vor der finalen Evaluation

FF1: Regeln eingefroren 02.–06.10.2026 vor GEN/COMBI (Manifest mit SHA, Trockenlauf bytegleich, Tags); Sensitivitäten (41 B1-Varianten, 11 D6-Werte, Seeds, nested CV) berichtet, nicht gewählt. FF2: Spezifikation v1 19.10., E7-Hypothesen 21.10. mit SHA; **nicht umgesetzt** trotz Spezifikation: Sensitivität der Schwellen ±1 Takt, E2 (`entferne_a3` ungenutzt), E1, E4 (die Fenster-Sensitivität ist seit 22.10. als explorative Obergrenzen-Prüfung umgesetzt, Abschnitt 4 E.12, mit anderem Raster als in v1 §5 genannt) — in der Thesis als „spezifiziert, nicht durchgeführt“ zu nennen oder aus v1.1 zu streichen (Nachtrag in `SPEZIFIKATION_v1.md`).

### 8.7 Vorstufenfehler im IDS

Berücksichtigt über die Oracle-Zellen (A1 Oracle/Classifier × A3 Oracle/Detektor), die Fehlerbilanz je Sensormeldung (97/16/2/2, OOF), die Herkunftsspalten (`bericht_2h`, `ohne_referenz`, `folge_restore`) und G2 (Vierfelder, A3 ohne A1). Nicht berücksichtigt: Klassenfehler ändern keine Entscheidung (klassenagnostischer Abgleich, nur Spalte `klassenkonflikt`); die FF2-Kette sieht die 62 unterdrückten Roots nicht (keine Entscheidung), die FF1-Fusion paart sie noch.

### 8.8 Kausalität vs. Korrelation

Als Koinzidenz geführt: Fehlerschleifen-Fehlauslösung E-W-B run01 (SYN-Burst, 3 Zustellungen davor), 5-s-Stufe (Poll-Überlappung, n = 2 Gegenprobe), Zustand × Haltezeit (konfundiert mit zweitem Frame). Als Mechanismus belegt: Verfall → Fehler −32001 → Fehlerschleife (Client-Log), Statusreport-Periode 7 201,3 s mit Zählerneustart (ein sauberer Fall B-LONG-A), +781-B-Verschmelzung bei Zyklusphase ≈ 1,04 s (28/28, 0/207). Nichtzustellung im Verfall ist bis E7 Hypothese.

### 8.9 Was die Daten belegen und was nicht; Workarounds

Belegt: Rekonstruktion im Normalbetrieb an drei Positionen mit Fehlerzerlegung; Positionsabhängigkeit (A2 nur mit App; A3 nur mit Client); Null-Ergebnis der Konsistenzprüfung im Normalbetrieb mit vollständig erklärten Alarmen; passive Erkennbarkeit des Verfalls in 3 s. Nicht belegt: Angriffserkennung; Erkennungsrate realer Nichtzustellungen; Nutzen der Enthaltung; Übertragbarkeit; Latenz bei Client-Stopp. **Künstlich verbessert:** nichts gefunden; jede Auswahl nach Ergebnis ist eingeräumt (Variante, Modell) oder ausdrücklich gegen das bessere Ergebnis getroffen (B1_trigger, History). **Workarounds:** Sonderfallbehandlung der E7-Bedingung in sieben Ausschlusslisten der eingefrorenen Kette (R3 Option A, durch Test gesichert); Pi-Wrapper um den unveränderten Client; Nachlieferung nur „potenziell“; `--alte-behalten` in `make_thesis_numbers` (archivierte Makros, in der Thesis unbenutzt); GEN-Rerun nach abgebrochener Öffnung.

### 8.10 Weitere sinnvolle, nicht durchgeführte Untersuchungen (nur Vorschlag, nichts gestartet)

Sensitivität FF2-Fenster/Schwellen (±1 Takt) als Tabelle (rein offline, Spezifikation sieht sie vor); E1 Client-Stopp (Latenz `inaktiv`, Enthaltung konstruktionsbedingt); alle 12 Funklücken mit Koordinator-Waisen und Zensierung (FF2.1 ohne E4); Rückstelltiming über alle Episoden (physikalische Begründung der B1-Randlage); Tabelle Runs × Datum × Firmware × Konfiguration (Konfundierung für Kap. 4). Keine davon ändert Regeln.

---

## 9. Abweichungen zwischen Code, Docstrings und Dokumenten (nicht korrigiert im Code)

| Stelle | Aussage | Befund |
|---|---|---|
| `konfig.py:13`, frühere Doku | Nutzlasttabelle „alle 43 Entwicklungsruns“ | 18 B/D-Ereignisruns, 225 Kandidaten [holdout/manifest.json] |
| frühere Doku, `SPEZIFIKATION_v1.md` §6 | „205 Entscheidungszeitpunkte“ | 205 Roots; 143 Entscheidungen |
| `SPEZIFIKATION_v1.md` §4, §8 | 68 Folgeereignisse; 2 + 59 unterdrückt; 13 Kategorien | 111; 62 (+1 ohne Referenz); 14 |
| `SPEZIFIKATION_v1.md` §5, §10 | Sensitivität ±0,5/+3,0 s, ±1 Takt; E2 (n = 20), E1, E4 | nicht implementiert; `entferne_a3` ungenutzt |
| `build_api_ground_truth.py:14` | „26 von 32 Runs“ | 29 von 45 |
| `build_eval_reference.py:24–28` | „28 Referenzruns, 251 von 254“; „im Mittel 0,107“ | 27 Runs, 231/234; Median |
| `build_zigbee_ground_truth.py:109` | „−0,020 bis 1,314 s“ | max 1,299 s |
| `build_eval_reference.py:7` | „46-mal“ induzierte Erschütterungen | 80 |
| `analyze_events.py:191` | Versatz „−0,43 bis +1,11 s“ | −0,356 s (−0,43 = Block minus API) |
| `build_features.py:60` | „4,5 s Fensterlänge“ | 5,0 s (4,5 s nach dem Anker) |
| `analyse_kern.py` | `GATEWAY_IP`, `fasse_ueber_runs_zusammen`, `LUECKE_EINGRENZEN=False` | toter Code |
| `analyze_traffic.py:87` vs. `helper_prepared_packets.py:49` | eth0-Pausenschwelle 12,0 s vs. 10,5 s | zwei Schwellen für denselben Detektor |
| `build_prepared_packets.py:89` vs. `build_zigbee_ground_truth.py:205` | Retransmissionsschlüssel Kurzadresse vs. EUI-64 | Zählungen nicht vergleichbar (73 vs. 16) |
| `capture_event_final.sh` | `labeled_events.csv`; GEN-Runs 2, E-S/E-M-GEN | Datei existiert nicht; Runs nie aufgenommen |
| `run_e7.py:43, :75` | `sys.path models`; „Readiness 1–5 und 9“ | wirkungslos; Labels sind A, 1a–1c, 2, 3a, 3b, 4, 4b, 4c, 6, 7a, 7b |
| `e7.py:5` | „Korrekturen 22.10.2026“ | Datum vor dem Prüfdatum |
| `e7_resubscribe.sh:49` | „nach 15 s“ | Schleife 10 × 1 s |
| `test_invarianten.py:278–280` | `VERBOTEN_ANGREIFER` für Sets „A-…“ | kein solches Set, toter Zweig |
| `make_thesis_numbers.py:742` | `evaluation/online_E-W-B-GEN_run01.json` | existiert nicht |
| `docs/problem_b_freeze.md` §5 | „an Hardware noch nicht gelaufen“ | drei Live-Läufe 02./04.10. (Nachtrag ergänzt) |
| `tab_fehlerbilanz.tex` Caption | Stufenreihenfolge | Code prüft `a3_fehlt/ausserhalb` vor `nur_unknown` (disjunkt, gleichwertig) |
| `ff1_faltenstabilitaet.py` R-5 Wirkung (bis 27.10.) | 15 217 / 7 Paketabstände „obere Schranke für geänderte Blockgrenzen“ | portweit statt je Verbindung gezählt; verbindungsbezogen 100 / 2; keine Schranke. Korrigiert, Wirkungsanalyse `ff1_blockpause_wirkung.py` (27.10.) |
| `make_thesis_numbers.py` (bis 27.10.) | `NRunsEntwicklung` 44, Raten „Entwicklungssatz“ | E-COMBI nicht herausgefiltert; korrigiert (43), Rollen zentral in `utils/configs.py` |
| `phase2_statusreports.py` (bis 27.10.) | „eigenständige Erschütterung (Ziel)“ 66/67 | Gruppe nach LR-Vorhersage, nicht Referenzklasse (46 shock, 17 close, 4 open); Suche immer beim Kontaktknoten; korrigiert |
| Prüfbericht 27.10. | `a3_detektor(r, "in_sample")` inkompatibel | nur im IDS-Stand vom 24.10.; im Repo seit 25.10. kompatibel |

---

## 10. Archiv, veraltet, experimentell

- **Alte Pipeline bis `freeze-angreifer-v2` (18.09.2026):** `_features/`, `_models/`, `analysis_pipeline/_analyze_*.py`, `pipeline_output/_*`; kein aktives Skript importiert daraus [Grep]. Quelle der veralteten Thesis-Abschnitte (40-s-Fenster, initiale/angepasste Segmentierung, LSTM, XAI, IDS-Regeln Replay/unbekannte Geräte); ihre Zahlen nur über `--alte-behalten` in `zahlen.tex` (dort unbenutzt). Dokumentation nur noch `docs/evt-old/IDS_Projekt_Anmerkungen.md` (Messbefunde, nie ungeprüft übernehmen).
- **Live-Läufe 02./04.10.** (`live_logs/`): Nachspielbarkeit, keine Evaluation.
- **Pilotaufnahmen** (`capture_pilot.sh`, Ordner `dataset_pilots/` existiert nicht).
- **Phase 2:** explorativ, ändert keine Regel.
- **Überholte Zwischenstände** (FF1-Festlegung, IDS-Planung, Literatursynthese v3, repo-analyse): `berichte/historie/`.
- **Datierte Prüfberichte** (Audits, Gegenprüfungen, Gesamtprüfung, Literaturprüfung): `berichte/`, unverändert; Zahlen dort können älter sein als die Ergebnisdateien.

---

## 11. Kurzreferenz: wo liegt was

| Frage | Datei |
|---|---|
| Runs, Dauer, Gültigkeit | `prepared/run_index.csv`, `03_IDS/output/e0_population.csv` |
| Alle Sensormeldungen mit Anker | `analysis_new/events/events_anker.csv` |
| Alle A1-Alerts (FF1, eingefroren) | `problem_b/dedup/meldungen.csv` (pooled, lr, B1_trigger) |
| A3-Kandidaten, Tabelle, Alerts | `problem_b/a3/kandidaten_roh.csv`, `tabelle*.csv`, `alerts.csv`; `holdout/artefakte/a3_tabelle_primary.csv` |
| Fusionsentscheidungen | `problem_b/fusion_a1a3/roots.csv` |
| Holdout/COMBI | `holdout/gen_technischer_rerun_rohdatenpfad/`, `holdout/combi/` |
| FF1-Nachauswertung | `evaluation/ff1/*.csv` |
| FF2-Entscheidungen, Zellen, Indikatoren | `03_IDS/output/e0_*.csv` |
| G1 / G2 / Phase 2 / Fenster-Sensitivität | `03_IDS/output/g1/`, `g2/`, `phase2/`, `sensitivitaet_fenster/` |
| Thesis-Tabellen FF2 | `03_IDS/output/thesis/*.tex`, `*.pdf` |
| Thesis-Zahlen FF1 (Stufen 0–4a) | `BA-latex/content/zahlen.tex` |
| Freeze-Entscheidungen | `02_BL_events/docs/problem_a_freeze.md`, `problem_b_freeze.md`, `03_IDS/docs/SPEZIFIKATION_v1.md` |
| Pipeline-Entwurfsregeln K1–K36 | `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` |
| E7-Protokoll und Checkliste | `03_IDS/docs/AUFNAHMEPLAN_E1_E7.md` |
