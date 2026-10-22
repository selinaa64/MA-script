# FF2-IDS: Spezifikation v1 (eingefroren 19.10.2026)

Versionsstand: v1, 19.10.2026. Änderungen nur mit neuer Versionsnummer und Begründung. Code: `03_IDS/ids/konfig.py` trägt dieselben Werte. Verbindliche Forschungsfragen: `BA-latex/content/01_einleitung.tex` (FF2, FF2.1–2.3, unverändert).

## 1. Untersuchungsziel

Ereignisweiser Abgleich zweier passiver Beobachtungen derselben Sensormeldung eines Bosch-Smart-Home-Controllers: Funkmeldung (A1, Zigbee-Metadaten ohne Schlüssel) gegen lokale Zustellung an einen authentifizierten Long-Poll-Client (A3, TLS-Metadaten auf tcp/8444). Untersucht wird, unter welchen Beobachtungsbedingungen eine ausbleibende lokale Zustellung feststellbar ist (FF2), welche Einschränkungen der Beobachtung passiv erkennbar sind (FF2.1), wie ein Qualitätsarm die Entscheidungen verschiebt (FF2.2) und wie Fehler der A1-Rekonstruktion durchschlagen (FF2.3). Kein Angriffsnachweis; „Inkonsistenz“ bedeutet ausbleibende lokale Zustellung bei beobachteter Funkmeldung.

## 2. Beobachterperspektive

Betreiber mit Zugriff auf Funk-Metadaten (Sniffer, Kanal 11) und eth0-Metadaten am Controller-Anschluss; ohne Zigbee-Netzwerkschlüssel, ohne TLS-Schlüssel, ohne Plattformlogs. Der lokale Client (Long-Poll) ist Voraussetzung für A3; seine Klartextantworten sind **nur Referenz**. Entscheidungen beruhen nur auf Daten bis zur Entscheidungszeit.

## 3. Eingaben (Schicht S) und Referenzen (Schicht R)

| Größe | Quelle | Schicht |
|---|---|---|
| A1-Classifier-Roots/Alerts | `02_BL_events/pipeline_output/problem_b/dedup/meldungen.csv`, Schema pooled, Modell lr (rf, d7 als Zusatz), Variante B1_trigger; Alert = `gemeldet` | S |
| A1-Oracle-Roots | `analysis_new/events/events_anker.csv`, `anchor_status = ok`; Alert nur `ereignisart = primaer` der vier Zielklassen; `folge_induziert` (≤ 4,5 s nach Fensterbewegung) und `folge_restore` sind Roots ohne Alert (Analog zu R1 und zur bekannten Rückstellung) | S aus R |
| A3-Detektor | `problem_b/a3/kandidaten_roh.csv` (Generator lp_zyklus, Auswertung „B+D combined“, Rolle test, je Run einmal); Meldungsart aus `holdout/artefakte/a3_tabelle_primary.csv` (8 Nutzlasten: 1004 open, 1006 close, 1037/1818 motion, 1054/1835 restore, 1060/1841 shock), sonst `unknown` | S |
| A3-Oracle | `prepared/ground_truth/api_events.csv`, `kind = sensor_report`, Dienste ShutterContact/VibrationSensor/LatestMotion, Zeit = `received_epoch_ns` | R als Eingabevariante |
| Zustellung (R) | dieselbe Datei | R |
| Pfadverfügbarkeit (R) | `dataset/**/longpoll_events*.jsonl`: je Antwort `received_epoch`, Fehlerantwort ja/nein | R |
| Sensormeldung (R) | `events_anker.csv` / `gt_typ` der Roots | R |
| Frames | `prepared/eth/*/ETH0.csv`, `prepared/zigbee/*/ZIGBEE.csv` (Profil ohne Schlüssel) | S |

Population E0: 27 Runs mit A3-Sicht (B: 12 Ereignisruns, 7 Baselines; D: 6 Ereignisruns, 2 Baselines), Exposition 31,06 h, Baseline 25,98 h. Ausgeschlossen: `E-W-B-GEN`, `E-COMBI`.

## 4. Ereignis- und Entscheidungseinheit

Entscheidungseinheit = Root mit A1-Alert. Oracle: 117 (29 open, 29 close, 29 motion, 30 shock). Classifier LR: 143 (115 Ziele, 3 zeitunsicher, 11 Rückstellungen, 12 2-h-Berichte, 2 Statusreports ohne Wechsel). Roots ohne Alert bleiben in der Population (Classifier: 2 unterdrückte Ziele = A1-Fehlen, 59 Rückstellungen; Oracle: 68 Folgeereignisse).

## 5. Zeitregeln

- Fenster A3: `[root − 0,5 s; root + 1,5 s]` (Herkunft: D6 ±0,5 s, A3-Latenz max. 0,80 s, +781-B-Blöcke bis 1,11 s, Drift ≤ 0,25 s/25 min; Entwicklungsdaten B/D).
- Paarung: Roots in Zeitfolge, eins zu eins, nächster freier A3-Eintrag im Fenster (`entscheider.paare_kausal_fenster`); Selbsttest: symmetrisch ±0,5 s ≡ `regeln_fusion.paare_kausal`.
- Entscheidungszeit `t_dec = max(root + 4,6 s, entscheidbar_ns)`; 4,6 s = Kontext 4,5 s + ACK-Frist 0,1 s des A1-Live-Trackers.
- Zustandsindikatoren bei `t_dec` nur aus Paketen ≤ `t_dec`.
- Sensitivität (zu berichten, nicht zu wählen): Fenster ±0,5 s und [−0,5; +3,0] s; Schwellen ±1 Takt (8444: 31,3 s; 443: 10 s).

## 6. Beobachtungsqualität (passiv)

| Indikator | Regel | Herkunft der Schwelle |
|---|---|---|
| `a3_pfad = aktiv` | 8444-SYN des Clients (192.168.4.1 → 192.168.4.25:8444) in den letzten 40 s | Taktkatalog: 8444-Zyklus 31,31 s in 100 % der 40-s-Fenster (B-Baselines) |
| `a3_pfad = fehlerschleife` | ≥ 4 Aufbauten in 10 s | B-LONG: Abonnementverfall nach 24 h, Fehlerantworten im 1,33-s-Takt |
| `a3_pfad = inaktiv` | sonst | – |
| `eth0_still` | kein eth0-Paket in 30 s | 443-Lebenszeichen 10,00 s (3 Takte) |
| `a2_luecke` (Kontext, nie Veto) | kein 443-Paket in 30 s | ebd. |
| `a1_funk = luecke` | Sprung des NWK-Security-Counters > 1 zwischen aufeinanderfolgenden Datenframes des Root-Knotens in den letzten 60 s | Counter nur in Datenframes; rückblickende Spur |

Fehlauslösung auf E0 (Entwicklungsdaten), Zeitanteile über die gesamte Laufzeit (`e0_indikatoren.csv`, Spalten `zeit_*`): `inaktiv` nur in der Startphase vor dem ersten 8444-Aufbau (≤ 30,4 s je Run), danach 0 s; `eth0_still`/`a2_luecke` nur vor dem ersten Paket (≤ 9,6 s); Fehlerschleife 89,9 s in B-LONG (Verfall) und **3,1 s in E-W-B run01 als Fehlauslösung** (Zustellburst: drei Meldungen in 7 s erzeugen vier Aufbauten). Bekannte Grenze der Regel „≥ 4 Aufbauten in 10 s“; sie wird in v1 nicht geändert (eine schärfere Schwelle wäre an E0 nachgestellt). 11 Counter-Sprünge = alle GT-Lücken der 27 Runs. An den 205 Entscheidungszeitpunkten von E0 war der Zustand stets `aktiv`.

## 7. Entscheider

| Variante | Zustellnachweis | Ohne Zustellnachweis |
|---|---|---|
| IDS0 | gepaarter Eintrag mit tabellenbekannter Meldungsart | Alarm |
| IDS0_naiv | jeder gepaarte Eintrag (auch `unknown`) | Alarm (Negativbeispiel für E7) |
| IDS1 | wie IDS0 | `nicht_entscheidbar` (Grund pfad), wenn `a3_pfad ≠ aktiv` oder `eth0_still`; (Grund funk), wenn `a1_funk = luecke`; sonst Alarm |

Klassenkonflikt (A1-Klasse ≠ A3-Meldungsart) wird mitgeführt; klassenbewusster Abgleich ist Zusatzauswertung.

## 8. Referenz- und Bewertungsmatrix

Referenzen je Entscheidung: `ref_sensormeldung` ∈ {ja, unsicher, restore, induziert, nein}; `ref_zustellung` ∈ {ja (im Fenster), verspaetet (bis +60 s), nein}; `ref_pfad` ∈ {verfuegbar, unzuverlaessig, gestoppt, unbekannt} aus dem Client-Log (Zyklus ohne/mit Fehlerantwort in den 40 s vor `t_dec`). Kategorien: `richtig`, `begruendet`, `uebersehen`, `uebersehen_durch_enthaltung`, `unbegruendet_a1_fehlalarm`, `unbegruendet_a1_fehlalarm_rueckstellung`, `unbegruendet_zustellung_vorhanden`, `alarm_bei_nicht_verfuegbarem_pfad`, `enthaltung_korrekt`, `enthaltung_unbegruendet`, `enthaltung_bei_a1_fehlalarm`, `a1_fehlen`, `folgeereignis_ohne_alert` (Logik: `ids/referenz.py`). Kein Indikator geht in die Bewertung ein (Nichtzirkularität).

## 9. Fehlerkategorien FF2.3 (disjunkt, Priorität)

`a1_fehlen` > `a1_klasse_falsch` > `a3_fehlt` (kein Eintrag in ±5 s) > `a3_nur_unknown` > `a3_ausserhalb_fenster` > `ok`; je Sensormeldung (117) und Zelle.

## 10. Experimente, Daten, Metriken

| Exp. | Daten | Rolle | Hauptmetriken |
|---|---|---|---|
| E0 | 27 B/D-Runs (vorhanden) | **Entwicklungsdaten** der Schwellen; Nullbaseline; Fehlauslösung | unbegründete Alarme je h (Exposition 31,06 h; Baseline 25,98 h), Kategorien je Zelle × Variante, Indikator-Fehlauslösung |
| FF2.3-Zellen | E0 | offline | Differenzen zwischen Zellen, Fehlerbilanz |
| E2 | E0-Ereignisruns, Entfernung von Detektor-Einträgen (n = 20, Seed fest) | Funktionskontrolle | Meldequote, Fenster-Sensitivität |
| E1 | neu, Client-Stopp (≥ 2 Läufe) | **Bestätigungsdaten** (nach Einfrieren) | Indikatorlatenz, Alarme je Phase, Enthaltungen korrekt/unbegründet |
| E7 | neu, Abonnementverfall (2 Läufe) | Bestätigungsdaten; Widerlegungstest für IDS1 | begründete Alarme, übersehene (reale) Inkonsistenzen, Enthaltungen |
| E4 (optional) | neu, Sniffer-Stopp | Bestätigungsdaten | Lückenlatenz, A3 ohne A1 |

Statistik: Zählungen mit festen Nennern; Wilson-Intervalle nur deskriptiv; Spanne je Run; Ereignisse eines Runs sind abhängig. Kein Test auf Signifikanz bei n ≤ 3 Läufen.

## 11. Einfrieren und Bestätigung

Vor E1/E7: Spezifikation v1, `manifest.json` (SHA-256 der Eingaben) und Code-Stand festhalten; danach keine Änderung von Schwellen, Fenstern, Tabelle oder Kategorien. E1/E7 werden mit denselben Skripten ausgewertet; Abweichungen von den Erwartungen (`03_IDS/docs/FF2_EVALUATIONSPROTOKOLL.md`) werden berichtet, nicht korrigiert.

---

## 12. Errata und Nachtrag v1.1 (22.10.2026; der Text der Abschnitte 1–11 bleibt eingefroren)

| Stelle | v1 sagt | Befund am Code / an den Ergebnisdateien |
|---|---|---|
| §4 | Oracle: 68 Folgeereignisse | 111 Folgeereignis-Roots (228 Oracle-Roots − 117) [`e0_zusammenfassung.csv`] |
| §4 | 2 unterdrückte Ziele, 59 Rückstellungen | 62 unterdrückte LR-Roots: 2 Ziele, 59 Rückstellungen, 1 ohne Referenz [`dedup/meldungen.csv`] |
| §5, §10 | Sensitivität Fenster ±0,5 s / +3,0 s, Schwellen ±1 Takt „zu berichten“ | nicht implementiert (kein Skript, keine Ausgabe) |
| §6 | „an allen 205 Entscheidungszeitpunkten aktiv“ | 205 = Roots inkl. 62 ohne Entscheidung; Indikatoren an 143 Entscheidungen; Pfadreferenz an 205 Roots. `a1_funk = luecke` an 6 Entscheidungen ohne Wirkung |
| §6, `konfig.py:13` | Nutzlasttabelle aus allen 43 Entwicklungsruns | 18 B/D-Ereignisruns, 225 Kandidaten [`holdout/manifest.json`] |
| §8 | 13 Kategorien | 14 (`konsistent_ohne_referenz` zusätzlich) [`metriken.py:21–24`] |
| §9 | Priorität `a3_fehlt > a3_nur_unknown > a3_ausserhalb_fenster` | Code prüft `a3_fehlt`/`a3_ausserhalb_fenster` gemeinsam vor `a3_nur_unknown` (disjunkt, gleichwertig) |
| §10 | E1 (≥ 2 Läufe) Bestätigungsdaten, E2 (n = 20), E4 optional | E1 zurückgestellt (in E7 mitausgewertet), E2/E4 verworfen; E7 als Bedingung `E-V-B` ergänzt |
| – | Zusatzkennzahl K-1, `potenziell_nachgeliefert`, E7-Phasenlogik | neu in v1.1 (`ids/e7.py`, `DOKU_FF2.md` H, `AUFNAHMEPLAN_E1_E7.md` 2) |
| §6 | Fehlauslösung E-W-B run01 „Zustellburst“ | SYN-Burst (4 Aufbauten in 7 s), zeitlich koinzident mit 3 Zustellungen; Kausalität nicht belegt |
