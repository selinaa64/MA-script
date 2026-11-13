# FF2 / IDS – Zentrale Dokumentationsbasis (Stand 22.10.2026)

Diese Datei ist der Einstieg für die Thesis-Kapitel zu FF2. Sie fasst Motivation, Architektur, Methodik, Daten, bisherige Ergebnisse und Thesis-Material zusammen und verlinkt auf die Detaildokumente; sie wiederholt deren Inhalt nicht. Alles Verifizierte ist mit Datei und Skript belegt; Erwartungen für E1/E7 sind als solche gekennzeichnet.

| Detaildokument | Inhalt |
|---|---|
| `SPEZIFIKATION_v1.md` | eingefrorene Regeln, Schwellen, Zeitfenster, Kategorien (v1, 19.10.2026) |
| `03_IDS/docs/FF2_EVALUATIONSPROTOKOLL.md` | Lücke → FF → Experiment → Metrik, Nenner, Kontrollen, Kriterien „beantwortet“ |
| `AUFNAHMEPLAN_E1_E7.md` | E7-Protokoll (Abschnitt 2 eingefroren 21.10.2026, Lauf 1 läuft; Checkliste 2.7); E1 zurückgestellt |
| `FALLBEISPIELE.md` | vier reale Fälle durch die gesamte Kette |
| Abschnitt E.7 (unten) | explorative Datenanalysen Phase 2 (Statusreports ohne Wechsel, +781-B-Verschmelzung; ehemals `PHASE2_ANALYSEN.md`) |
| Abschnitt E.9 (unten) | explorative Sensitivität des Paarungsfensters (`scripts/sensitivitaet_paarungsfenster.py`, `../output/sensitivitaet_fenster/`) |
| `../../MASTERARBEIT_RESTPLAN.md` C | Korrekturliste Thesis ↔ Implementierung (ehemals `MASTERARBEIT_RESTPLAN.md`) Abschnitt C (ehemals `THESIS_ABGLEICH_KAP45.md`) |
| `../../MASTERARBEIT_PIPELINE_VERSTEHEN.md` 4 E | Implementierung je Schritt (Zweck, Input, Umsetzung, Output, Beispiel, Entscheidungen, FF-Bezug, Grenzen, Thesis, Nachweis) |
| `../../berichte/FF2_METHODISCHE_SCHLUSSPRUEFUNG.md`, `../../berichte/FF2_KRITISCHE_GEGENPRUEFUNG_UND_FINALER_PLAN.md`, `../../berichte/FF2_FORSCHUNGSDESIGN_ENTSCHEIDUNG.md`, `../../berichte/METHODIK_AUDIT_FF1_FF2_2026-10-19.md`, `../../berichte/GESAMTPRUEFUNG_FF1_FF2_2026-10-21.md` | Prüfberichte (Entscheidungshistorie; Zahlen dort können älter sein als hier) |
| `../output/` | Ergebnisse (`e0_*.csv`, `manifest.json`), `thesis/` (Tabellen `.tex`, Abbildungen `.pdf/.png`) |

---

## A. Wissenschaftliche Motivation und Zielsetzung

**Problem.** FF1 hat gezeigt, dass physische Sensorereignisse aus Zigbee-Metadaten (A1) und aus dem lokalen Long-Poll-Verkehr (A3) rekonstruierbar sind, mit unterschiedlichen Fehlern: A1 verwechselt Schließen und Erschütterung bei aktivem Erschütterungszustand und meldet Statusreports ohne Wechsel als Ereignis; A3 ist nahezu fehlerfrei, setzt aber einen authentifizierten Client voraus. FF2 fragt, ob der Abgleich beider Beobachtungen derselben Sensormeldung ausbleibende lokale Zustellungen feststellen kann, unter welchen Beobachtungsbedingungen das möglich ist, und wie Fehler der Vorstufe durchschlagen.

**Zuordnung (Forschungsfragen wörtlich in `01_einleitung.tex`):**

| FF | Untersuchung im IDS-Teil | Empirisch ermöglichte Aussage | Außerhalb des Geltungsbereichs |
|---|---|---|---|
| FF2.1 | passive Indikatoren für Pfad (8444-Aufbau, Fehlerschleife, eth0-Stille) und Funk (Security-Counter-Sprung); Fehlauslösung auf E0; Latenz in E1/E7; natürliche Funklücken | „Client-Stopp und Abonnementverfall sind an eth0 mit Latenz x erkennbar; Funkverlust nur rückblickend; Blockade ≡ Upstream, Stopp ≡ OUTPUT-DROP“ | Angriffserkennung; Erkennung fehlender Sensormeldungen (kein Frame = unsichtbar) |
| FF2.2 | IDS0 (fehlend = Alarm, tabellenbekannte Zustellung) vs. IDS1 (zusätzlich „nicht entscheidbar“) vs. IDS0_naiv (jeder Block zählt) auf E0, E1, E7, E2 | Lage im Dreieck Alarm – korrekte Enthaltung – Übersehen; Null-Ergebnis im Normalbetrieb; Kosten der Enthaltung bei realer Nichtzustellung (E7) | Erkennung von Unterdrückung zwischen Controller und Client (Beobachter = Empfänger) |
| FF2.3 | vier Eingabezellen (A1 Oracle/Classifier × A3 Oracle/Detektor) mit disjunkter Fehlerbilanz | „Der Wechsel genau einer Eingabe verändert die Entscheidungen um …“; Oracle×Oracle als Nullbaseline | Aussagen über Erkennung realer Inkonsistenzen außerhalb E7 |

**Baselines und Vergleiche:** IDS0 ist die Standardregel „fehlend = Alarm“ (Literatur: Jiang, Sadikin, Lara, HAWatcher; Lückenmatrix G8a, am Original geprüft); IDS0_naiv ist die Minimalregel „irgendein Verkehr = Zustellung“, die in E7 versagen sollte; Oracle×Oracle ist die Nullbaseline ohne Rekonstruktionsfehler. Literaturpositionierung und Beitragsformulierung: `../../MASTERARBEIT_FF_NACHWEISE.md` Abschnitte 1b und 4.

---

## B. Architektur (Abbildung: `../output/thesis/abb_architektur.pdf`, erzeugt von `scripts/make_thesis_material.py`)

**Testbed [V, `FF2_MACHBARKEIT` A, Rohdaten]:** Sensoren (Kontakt + Erschütterung in einem Gerät, Bewegungsmelder) → Controller (Zigbee-Koordinator, lokale API tcp/8444, Cloud tcp/443) → Raspberry Pi (Router/NAT, Messpunkt eth0 vor NAT, Long-Poll-Client `02_BL_events/start_longpoll.sh`: ein `RE/subscribe`, dann `RE/longPoll` mit 30 s Timeout, kein Retry).

**Datenfluss:**
1. **A1 (passiv, Angreifer- und Betreiberperspektive):** Sniffer-Frames ohne Schlüssel → 52-B-Kandidaten (R1) → 13 Merkmale → LR (eingefroren) → B1_trigger → A1-Alerts (`dedup/meldungen.csv`). FF1 liefert sie unverändert.
2. **A3 (passiv, Betreiberperspektive, Client als Voraussetzung):** eth0-Frames auf tcp/8444 → Blockfolgen je Verbindung → Kandidat = Abweichung vom Leerlaufzyklus (`lp_zyklus`, `a3/kandidaten_roh.csv`) → Nutzlasttabelle (8 Werte, `holdout/artefakte/a3_tabelle_primary.csv`) → Meldungsart oder `unknown`.
3. **Beobachtungsqualität (passiv):** `ids/zustand.py` aus eth0 (8444-SYN-Alter, Aufbauten je 10 s, Paketstille, 443-Lücke) und Zigbee-Kopffeldern (Security-Counter-Sprung je Knoten), kausal bei `t_dec`.
4. **A2 (Cloud):** nur Kontextindikator `a2_luecke`, nie Veto; ereignisweise unbrauchbar (FF1.2: 0/118 ohne App).
5. **Entscheider (`ids/entscheider.py`):** kausale Paarung im Fenster, `t_dec`, IDS0 / IDS0_naiv / IDS1, Klassenkonflikt als Spalte, E2-Entfernung.
6. **Referenz (privilegiert, nur Bewertung, `ids/referenz.py`):** Labels, entschlüsselte Zigbee-Reports, Long-Poll-Klartext (Zustellung, Pfad je Zyklus), Zeitlinien → Kategorien der Matrix.
7. **Metriken (`ids/metriken.py`):** feste Nenner (Entscheidungen, 117 Sensormeldungen, Exposition 31,06 h / Baseline 25,98 h), disjunkte Fehlerbilanz.

**Entscheidungspunkte in der Zeit:** Root `t0` (Funkframe) → Kontextende `t0 + 4,5 s` → A1-Entscheidung `t0 + 4,6 s` (ACK-Frist) → `t_dec = max(t0 + 4,6 s, entscheidbar_ns des A3-Blocks)`; A3-Blöcke beginnen −0,43 bis +1,11 s, `entscheidbar_ns` liegt 0,075–0,175 s nach dem Klartext-Empfang [V]. Indikatorlatenz 8444: 31–40 s [C].

**Ausgaben:** `e0_entscheidungen.csv` (je Root: Eingaben, Paarung, Indikatoren, drei Ausgänge, drei Referenzgrößen, drei Bewertungen), `e0_zusammenfassung.csv`, `e0_fehlerbilanz.csv`, `e0_indikatoren.csv`, `e0_counter_spruenge.csv`, `e0_population.csv`, `manifest.json`.

**Grenzen der Architektur [V/C]:** Beobachter = Empfänger am lokalen Pfad; nur Konfigurationen B/D; ein Client, dessen Takt die Schwellen bestimmt; Funkverlust nur rückblickend; fehlende Sensormeldung unsichtbar; Zeitbasen Sniffer/Pi unkorrigiert (≤ 0,25 s je 25-min-Run; ≈ 14 s je 24 h).

**Perspektiven:** A1-Merkmale sind für einen Angreifer ohne Schlüssel verfügbar (FF1); A3 nur für den Betreiber mit Client (FF1.2, FF2); Referenzen (Schlüssel, Klartext, Labels) nur für die Evaluation.

---

## C. Methodische Einzelheiten (Parameter)

| Parameter | Wert | Bedeutung | Entstehung / Entwicklungsdaten | Code | Wirkung / Sensitivität |
|---|---|---|---|---|---|
| Fenster | [−0,5; +1,5] s um den Root | A3-Block muss hier beginnen | D6 ±0,5 s (225/228 Anker), A3-Latenz max 0,80 s, +781-B-Blöcke bis 1,11 s, Drift ≤ 0,25 s; B/D-Entwicklungsruns; der Maximalversatz auf E0 (1,1145 s) ist genau der 1785-B-Fall | `konfig.FENSTER_VOR_NS/NACH_NS` | Sensitivität (±0,5 s, +3,0 s) laut Spezifikation zu berichten, **nicht als Skript implementiert**; Zahlen früherer Dokumentstände ohne Quelle im Repo |
| Paarung | kausal, eins zu eins, nächster freier Eintrag | keine Zukunftsinformation, kein Doppelgebrauch | wie `regeln_fusion.paare_kausal`, asymmetrisch erweitert | `entscheider.paare_kausal_fenster` | Selbsttest ≡ `paare_kausal` bei ±0,5 s [V] |
| `t_dec` | max(root + 4,6 s, entscheidbar) | frühester Zeitpunkt der Entscheidung | A1-Live-Tracker (4,5 + 0,1 s) | `konfig.ENTSCHEIDUNG_NACH_NS` | bestimmt, welche Indikatorwerte gelten |
| `a3_pfad` aktiv | 8444-SYN ≤ 40 s | Client baut Zyklen auf | Taktkatalog 31,31 s (B-Baselines) | `zustand.a3_pfad` | E0 (Zeitanteile über die gesamte Laufzeit): `inaktiv` nur in der Startphase vor dem ersten Aufbau (≤ 30,4 s je Run), danach 0 s; max. Lücke 31,6 s [V]; Latenz 31–40 s |
| Fehlerschleife | ≥ 4 Aufbauten / 10 s (gleitend) | Abonnement verfallen (Fehlerantworten alle 1,25 s, Median; B-LONG 73 Aufbauten in 92,5 s, E7 run01/run03 ebenso 1,252 s; berichtigt 05.11.2026, vorher 1,33 s) | B-LONG ab 86 305 s | ebd. | E0: B-LONG 89,9 s (Verfall) **und E-W-B run01 3,1 s (Fehlauslösung: 4 Aufbauten in 7 s, zeitlich koinzident mit Öffnen, Erschütterung, Schließen; Kausalität nicht belegt)**; keine Entscheidung betroffen [V] |
| `eth0_still` | > 30 s kein Paket | Link/Capture tot | 443-Takt 10 s | `zustand.eth0_still` | E0: nur vor dem ersten Paket eines Runs (≤ 9,6 s) [V] |
| `a2_luecke` | > 30 s kein 443-Paket | Cloud-Kontext | ebd. | `zustand.a2_luecke` | nie Veto; E0: nur Startphase [V] |
| `a1_funk` | Counter-Sprung ≤ 60 s | Funkverlust rückblickend | GT-Lücken; Counter nur in Datenframes | `zustand.a1_funk` | 11 Sprünge = GT [V]; Abstand letzter→nächster Frame 0,5–479 s = obere Schranke der Latenz; im einzigen Fall mit bekanntem Verlustzeitpunkt (E-W-D run01) Latenz 30,0 s |
| Nutzlasttabelle | 1004 open, 1006 close, 1037/1818 motion, 1054/1835 restore, 1060/1841 shock | tabellenbekannte A3-Signatur (kein Empfangsnachweis) | RegelA3 auf den 18 B/D-Ereignisruns (225 Kandidaten; Holdout-Artefakt `a3_tabelle_primary.csv`, `holdout/manifest.json`); das sind genau die Ereignisruns von E0 | `eingaben.a3_tabelle` | In-sample auf E0; +781-B-Variante 1785 unbekannt → 1 Alarm [V] |
| Oracle-Roots | Anker ok, `primaer` der vier Klassen = Alert; Folgeereignisse Roots ohne Alert | Referenzeingabe A1 | `events_anker.csv` | `eingaben.a1_oracle` | 117 Alerts; 111 Folgeereignis-Roots (228 Roots) |
| A3-Oracle | API-Sensormeldung, Empfangszeit | Referenzeingabe A3 | `api_events.csv` | `eingaben.a3_oracle` | 234 Meldungen B/D |
| Pfadreferenz | Client-Zyklus ≤ 40 s vor `t_dec`; Fehlerantwort → unzuverlässig | nichtzirkuläre Referenz | `longpoll_events*.jsonl` | `referenz._pfad` | E0: an allen 205 Roots (143 Entscheidungen + 62 ohne) verfügbar [V] |
| Zustellreferenz | API im Fenster; bis +60 s `verspaetet` | – | `api_events.csv` | `referenz._zustellung` | E0: 0 Ziele ohne Zustellung [V] |

Pseudocode Entscheider (je Root mit Alert, Zeitfolge):
```
k = nächster freier A3-Eintrag mit  root−0,5 s ≤ k.start ≤ root+1,5 s
t_dec = max(root + 4,6 s, k.entscheidbar if k else root + 4,6 s)
bekannt = k and k.meldungsart in {open, close, motion, shock, restore}
IDS0      = konsistent if bekannt else alarm
IDS0_naiv = konsistent if k else alarm
IDS1      = konsistent if bekannt
            else nicht_entscheidbar(pfad)  if a3_pfad(t_dec) ≠ aktiv or eth0_still(t_dec)
            else nicht_entscheidbar(funk)  if a1_funk(t_dec, knoten) = lücke
            else alarm
```

---

## D. Daten und experimentelle Grundlage

- **Runs:** 27 mit A3-Sicht (`e0_population.csv`): B: E-W-B run01–04, E-S-B run01–04, E-M-B run01–04, B-B run01–04, B-LONG, B-SESSION run01–02; D: E-W-D, E-S-D, E-M-D je run01–02, B-D run01–02. Exposition 31,06 h, davon Baseline 25,98 h (B-LONG 24 h). Ausgeschlossen: A/C (kein Client, kein A3), `E-W-B-GEN` (Holdout), `E-COMBI` (Stresstest).
- **Beobachtungsbedingungen:** B = Client an, App aus; D = Client an, App an. Konfiguration ist mit Monat gekoppelt (B/D August; Firmware-Aktivierung 26.08.).
- **Ereignisklassen:** window_open, window_close, motion, shock (eigenständig); Folgeereignisse: induzierte Erschütterung (≤ 4,5 s nach Fensterbewegung), Rückstellung (≈ 30 s nach Erschütterung).
- **Populationen:** 117 Sensormeldungen der Zielklassen mit sicherem Anker (29/29/29/30); 3 zeitunsicher; Classifier-LR-Alerts 143 (115 Ziele, 3 unsicher, 11 Rückstellungen, 12 2-h-Berichte, 2 Statusreports); Oracle-Alerts 117; A3-Kandidaten 314 (235 Ereignisruns, 79 Baselines: 74 × 1630 B Fehlerschleife B-LONG und 5 andere unknown-Nutzlasten; 73 der 74 liegen im Sonderintervall `client_fehlerschleife`); API-Sensormeldungen 234; Client-Zyklen je Run in `e0_population.csv`.
- **Ground Truth:** Labels (Taster), entschlüsselte Zigbee-Reports (Profil `zigbee_gt`, Schlüssel außerhalb des Repos), Long-Poll-Klartext; je Run eine Bewertungsreferenz (API in B/D).
- **Entwicklungs- vs. Bestätigungsdaten:** E0 ist Entwicklungsdatensatz aller Schwellen und der Nutzlasttabelle (In-sample); Bestätigung nur durch E1/E7 nach Einfrieren. FF1-Alerts sind OOF, aber mit Design-Leakage (`05c_evaluation.tex` Z. 227–247).
- **Abhängigkeiten:** Ereignisse eines Runs (ein Bediener, festes Raster); 16 von 30 FF1-Testruns mit Trainingsrun desselben Tages; Rückstellungen teilen die `gt_primaer_id` ihres Elternereignisses (in der Fehlerbilanz berücksichtigt).
- **Hinweis:** Die veraltete Vorabdatei `output/e0_indikatoren_zeitanteile.csv` (20.10., Fehlerschleife E-W-B run01 fälschlich 21,3 s) wurde am 22.10. gelöscht; maßgeblich sind die Spalten `zeit_*` in `e0_indikatoren.csv` (3,1 s), G1 reproduziert sie.
- **Drift:** −165 ppm Sniffer gegen Pi; Ereignisruns ≤ 25 min → ≤ 0,25 s; B-LONG ≈ 14 s (betrifft nur Roots ohne Zustellung).
- **E7 (Bedingung `E-V-B`; Lauf 1 = run01 am 22.10. aufgenommen und ausgewertet, Abschnitt E.8; Lauf 2 = run03 am 29.10. aufgenommen (Commit 6170f33, `capture_e7.sh` mit 60/70 s statt 30/30 s Wartezeit vor und nach der Verfallsphase), am 01.11.2026 regulär ausgewertet, Abschnitt E.19; E1 `E-C-B` vorbereitet, Abschnitt E.20):** eingefrorenes Protokoll und Hypothesen in `AUFNAHMEPLAN_E1_E7.md` Abschnitt 2 und `e7_hypothesen.csv`; Auswertung `scripts/run_e7.py` (Holdout-Pfad, Referenz aus Zigbee, Phasen gültig/verfallen/gestoppt/erneuert, Zusatzkennzahl `enthaltung_bei_nichtzustellung`, `nachgeliefert`). Kontrollierte Bestätigungstests; Nichtzustellung bei verfallener Subscription ist ein legitimer Mechanismus, kein Angriff.

---

## E. Bisherige Evaluation und Ergebnisse (E0, FF2.3) – beobachtet, nicht erwartet

**Skript:** `scripts/run_e0_ff23.py`; Tests `tests/test_ids.py` (6/6); Material `scripts/make_thesis_material.py`.

**Seit 25.10.2026 (Protokoll v2, Abschnitt 14.5; Umsetzung E.10):** „Detektor“ bedeutet in E0 die **Out-of-fold-Meldungsart** (Tabelle der Testfalte je Run). Die Zahlen unten sind die primären. Die frühere Detektorzelle mit der finalen Tabelle aus denselben Runs heißt jetzt `…xdetektor_insample`, ist nur Diagnose und in der letzten Tabellenzeile zum Vergleich aufgeführt. Wo die Punkte 5–7 und die Abschnitte E.5/E.6 ältere Zahlen nennen (15 Alarme, IDS0 = IDS1 überall), gelten diese nur für die Diagnosezelle; maßgeblich ist E.10.

| Zelle | Entsch. | konsistent | Alarm IDS0 / naiv | n. entsch. IDS1 | richtig | unbegr. A1-Fehlalarm (Typ 1) | unbegr. Zustellung vorh. (Typ 2), IDS0 | A1-Fehlen | unbegr. je h (IDS0) |
|---|---|---|---|---|---|---|---|---|---|
| Oracle × Oracle | 117 | 117 | 0 / 0 | 0 | 117 | 0 | 0 | 0 | 0,000 |
| Classifier LR × Oracle | 143 | 129 | 14 / 14 | 0 | 129 | 14 | 0 | 2 | 0,451 |
| Oracle × Detektor (OOF) | 117 | 115 | 2 / 0 | 1 | 115 | 0 | 2 | 0 | 0,064 |
| Classifier LR × Detektor (OOF) | 143 | 127 | 16 / 14 | 1 | 127 | 14 | 2 | 2 | 0,515 |
| Classifier RF × Detektor (OOF) | 150 | 134 | 16 / 14 | 1 | 134 | 14 | 2 | 3 | 0,515 |
| Classifier D7 × Detektor (OOF) | 134 | 118 | 16 / 14 | 1 | 118 | 14 | 2 | 1 | 0,515 |
| *Diagnose: Classifier LR × Detektor in-sample* | 143 | 128 | 15 / 14 | 0 | 128 | 14 | 1 | 2 | 0,483 |

1. **FF:** FF2.2 (Normalbetrieb), FF2.3 (Zellen), FF2.1 (Fehlauslösung).
2. **Vergleichsfragen:** Entscheiden IDS0 und IDS1 im Normalbetrieb unterschiedlich? Welche Eingabe erzeugt welche Fehler?
3. **Daten:** 27 B/D-Runs, 31,06 h (Entwicklungsdaten).
4. **Regeln/Metriken:** Spezifikation v1; Kategorien nach Matrix; Nenner Entscheidungen und 117 Sensormeldungen.
5. **Ergebnisse:** IDS0 = IDS1 in allen 804 Entscheidungen; an keiner der 143 Entscheidungen (LR×Detektor; 804 über alle Zellen) meldete ein Pfadindikator einen nicht tragfähigen Pfad (`a1_funk = luecke` an 6 LR-Entscheidungen ohne Wirkung, Zustellnachweis vorrangig); Client-Log an allen 205 Roots verfügbar. Oracle×Oracle 117/117 richtig. Alle 14 Classifier-Alarme sind A1-Fehlalarme (12 2-h-Berichte, 2 Kontaktsensor-Statusreports = derselbe periodische Bericht, siehe `03_IDS/docs/DOKU_FF2.md` Abschnitt E.7 (ehemals `PHASE2_ANALYSEN.md`); der 15. Alarm ist der 1785-B-Fall. Fehlerbilanz LR×Detektor: 98 ok, 16 Klasse falsch, 2 A1-Fehlen, 1 A3 nur unknown; 0 A3 fehlt, 0 außerhalb Fenster. Indikatoren über die gesamte Laufzeit: `inaktiv`/`eth0_still`/`a2_luecke` nur in der Startphase vor dem ersten Paket; Fehlerschleife in B-LONG (Verfall, 89,9 s) und einmal als Fehlauslösung bei einem SYN-Burst, zeitlich koinzident mit Zustellungen (E-W-B run01, 3,1 s); 11 Counter-Sprünge = GT. (`e0_zusammenfassung.csv`, `e0_fehlerbilanz.csv`, `e0_indikatoren.csv`)
6. **Fehlerursachen:** A1-Fehlalarme durch den periodischen Statusreport nach 2 h ohne Zustandswechsel (identische Primärsignatur; Analyse 1); A1-Fehlen durch B1-Unterdrückung (2); Klassenverwechslung close→shock (Erschütterungszustand); A3: Verschmelzung der Antwort mit dem 781-B-Block, wenn die Meldung ≈ 1,0 s nach dem Zyklusbeginn eintrifft (Analyse 2; nicht an den Abonnementbeginn gebunden).
7. **Zulässige Schlüsse:** Im Normalbetrieb ohne Störung trägt der Qualitätsarm nichts bei (Null-Ergebnis, Entwicklungsdaten). Die Fehlalarmrate der Kette entspricht der A1-Fehlalarmrate; A3 ergänzt auf E0 nur einen Nutzlastfehler. Ohne Rekonstruktionsfehler (Oracle×Oracle) gibt es auf E0 keine Inkonsistenz.
8. **Limitationen:** E0 ist Entwicklungsdatensatz (Indikatorschwellen, Tabelle); keine reale Nichtzustellung; ein Client; B/D; Abhängigkeit innerhalb der Runs; Zeitunsicherheit bei 3 Ankern.

**Erwartungen (nicht beobachtet):** E1: `a3_pfad` inaktiv 31–40 s nach dem letzten Aufbau; IDS1 enthält sich nach der Latenz; SYN-Bursts bei dichten Zustellungen können die Fehlerschleifen-Regel kurz auslösen (bekannt aus E-W-B run01, Koinzidenz). E7: Fehlerschleife ≈ 24 h nach Subscribe (Hersteller: maximale Abonnementdauer 24 h; B-LONG 23,99 h). **Belegt ist bisher nur der Fehlerzustand** (Fehlerantworten, 1,33-s-Takt); dass Sensormeldungen in dieser Phase nicht zugestellt werden, ist Hypothese H7-b. Falls bestätigt: IDS0 Alarm, IDS0_naiv konsistent (falsch), IDS1 nicht entscheidbar (übersehene reale Inkonsistenz).

**Phase-2-Befunde (explorativ, Abschnitt E.7):** (1) Der Statusreport ohne Wechsel ist ein periodischer Bericht alle 7 201,3 s, dessen Zähler bei jedem Statusreport neu startet (B-LONG-A: erster Bericht 3,000 Perioden nach dem letzten Schließen); passiv nur rückblickend trennbar: echte Erschütterungen werden nach ≈ 30 s zurückgesetzt (66/67), Berichte nie (0/20). (2) +781-B-Nutzlasten entstehen genau dann, wenn die Meldung ≈ 1,04 s nach dem Zyklusbeginn eintrifft (28/28 bei Phase 1,035–1,048 s; 0/207 sonst), nicht im ersten Zyklus nach dem Subscribe.

---

### E.5 G2: Populations- und Ausschlussbilanz (21.10.2026, `scripts/g2_abdeckung.py`, `output/g2/`)

Drei Nenner, nie vermischt: 120 gelabelte Zielhandlungen in den 27 B/D-Runs; 120 referenzierte Sensormeldungen der Zielklassen (jede mit Funkframe, 0 ohne); 143 A1-Alerts (Entscheidungen). Kette: 120 Handlungen → 120 Zigbee-Meldungen → 117 sichere Anker (3 zeitunsicher) → 117 52-B-Kandidaten (0 immediate_followup) → 117 R1-Roots (0 idle, 2 durch B1_trigger unterdrückt) → 115 Alerts → 115 Entscheidungen (114 konsistent, 1 Alarm mit tabellenfremdem Block 1785 B; 17 Klassenkonflikte, davon 16 bei konsistenten Entscheidungen und 1 beim 1785-B-Alarm, den die disjunkte Fehlerbilanz als `a3_nur_unknown` zählt, daher dort 16). Die übrigen 28 Alerts sind nicht am sicheren Ziel: 3 zeitunsichere Ziele, 11 Rückstellungen, 12 2-h-Berichte, 2 Statusreports ohne Wechsel. Vierfeldertafel (`tab_g2_vierfelder.tex`; **Revision 21.10.:** eine Definition für alle Felder: A1+ = Alert der A1-Quelle an der Meldung, A3+ = tabellenbekannter Eintrag der A3-Quelle der Zelle im Fenster [−0,5; +1,5] s um den Zigbee-Anker; `unknown` zählt in keinem Feld als A3+ und wird getrennt ausgewiesen; A3+ bedeutet in Oracle-Zellen eine Klartext-Zustellung, in Detektor-Zellen eine Metadatensignatur ohne Empfangsnachweis; vorher war A3+ bei fehlendem A1-Alert als „irgendein A3-Eintrag“ gezählt): LR × Detektor A1+A3+ 114, A1+A3− 1 (nur unknown im Fenster), A3+A1− 2 (beide B1-Unterdrückung, bekannter A3-Eintrag im Fenster), A1−A3− 0, A1− nur unknown 0; Oracle × Oracle 117/0/0/0. Die Zahlen sind durch die Revision unverändert, weil beide A3+A1−-Fälle bekannte Einträge haben. Konsistenzprüfung: bei A1+ ist IDS0 `konsistent` genau dann, wenn A3+ (0 Abweichungen in allen Zellen). Anker und A1-Root sind auf E0 in allen 117 Fällen derselbe Frame (Abstand 0 s), das Ankerfenster ist also das Entscheiderfenster; läge ein Root auf einem Folgeframe, wichen die Fenster ab (wird je Lauf ausgewiesen, Spalte `anker_root_abstand_max_s`). A3-Einträge ohne A1-Alert (185 von 314): 79 Fehlerantworten 1630 B in B-LONG, 60 Rückstellungen, 39 induzierte Erschütterungen, 6 ohne Referenz, 1 unknown; die 79 „baseline unknown“ sind 74 × 1630 B plus 5 andere Nutzlasten; kein Alarmfall. Grenze: Candidate Recall von A1 ist tautologisch 1,0 (Anker = 52-B-Frame); Funkverlust an Zielen ist in E0 nicht beobachtbar.

### E.6 G1: Path-only-Vergleich als Ablation (21.10.2026, `scripts/g1_pfadbaseline.py`, `output/g1/`)

**Einordnung (Revision 21.10.):** Der „Pfadmonitor“ besteht aus denselben Pfadindikatoren (`a3_pfad`, `eth0_still`), die IDS1 als Qualitätsarm verwendet. G1 ist deshalb kein Vergleich mit einem unabhängigen Konkurrenzdetektor, sondern ein Informations-/Ablationsvergleich: was die Pfadindikatoren allein wissen (Aufgabe 1) und was der A1-getriggerte Abgleich IDS0 bzw. IDS1 auf denselben Zeitpunkten hinzufügt (Aufgabe 2). Keine gemeinsame Kennzahl.

Aufgabe 1 (Pfadstörung erkennen, ereignisunabhängig): Über 31,06 h ist `a3_pfad` außerhalb der Startphase in genau zwei Episoden nicht `aktiv`: B-LONG Fehlerschleife 89,9 s mit 74 Fehlerantworten des Codes −32001 im Intervall (Ursache `verfall_fehlerantworten_im_log`; nur dieser Code belegt den Verfall, andere Codes würden als `unbelegt` geführt; auf E0 hat nur B-LONG Fehlerantworten, alle −32001; Latenz erste Fehlerantwort → `fehlerschleife` 3,0 s) und E-W-B run01 3,1 s (Ursache `syn_burst_koinzident_zustellungen`: die Fehlerschleife ist per Definition ein SYN-Burst, 4 Aufbauten in 7 s; in den 10 s davor liegen 3 Klartext-Zustellungen. Das ist eine zeitliche Koinzidenz, keine aus der Referenz bewiesene Kausalität); 0,064 Episoden je Stunde; `eth0_still` nur vor dem ersten Paket. Aufgabe 2 (ereignisbezogene Zuordnung, IDS0 und IDS1 getrennt): an allen 143 Entscheidungszeitpunkten ist der Pfad `aktiv`; die 15 IDS0-Alarme (= 15 IDS1-Alarme, 0 Enthaltungen) sind reine Ereignisaussagen: 14 A1-Fehlalarme (12 2-h-Berichte, 2 ohne Referenz; keine Zustellung) und 1 Alarm am referenzierten Ziel mit A3-Signatur `unknown` (1785 B; Zustellung laut Referenz vorhanden). Die Abgleichaussage wird als beobachtetes Metadatenmuster geführt (`a3_signatur`: tabellenbekannte Signatur / unknown / keine Signatur im Fenster), nie als „Zustellnachweis“; der tatsächliche Empfang steht getrennt in `ref_zustellung`. Auf E0 liefert die Korrelation damit keine Pfadinformation über die Pfadindikatoren hinaus und keine reale Inkonsistenz; der Verfall in B-LONG wird von den Pfadindikatoren ohne jedes Sensorereignis erkannt. Was nur der Abgleich leisten kann (eine konkrete Meldung ohne tabellenbekannte A3-Signatur zu benennen), ist auf E0 nicht prüfbar und wird in E7 je Phase ergänzt: `g1_e7_phasen.csv` (Zeitanteile je Phase; grenzüberschreitende Episoden gehen anteilig in beide Phasen ein, `episoden_beginnend` / `episoden_ueberlappend` / `episoden_grenzueberschreitend` getrennt) und `g1_e7_ereignisbezug.csv` (je Entscheidung: Pfadzustand, A1-Meldung, A3-Signatur, IDS0, IDS1, Empfangsreferenz `ref_zustellung`, `ref_subscription`, `nichtzustellung_bestaetigt`; keine Accuracy).

### E.7 Phase-2-Analysen (explorativ, 20.10.2026; Skripte `scripts/phase2_statusreports.py`, `scripts/phase2_a3_nutzlast.py`; Ausgaben `output/phase2/`)

Explorativ: diese Befunde dürfen Regeln, Merkmale oder Schwellen nur mit neuer Spezifikationsversion beeinflussen; keine eingefrorene Regel wurde geändert. Beide Analysen erklären die beiden Fehlalarmquellen von E0.

**Korrekturprotokoll zu Phase 1 (fünf geprüfte Hinweise, alle bestätigt):** (1) Abonnementverfall ist bis E7 nur als Fehlerzustand belegt, Nichtzustellung Hypothese H7-b; (2) „92,5 s Fehlerschleife“ = Zeit ab erster Fehlerantwort im Fenster, Indikatorzeit 89,9 s, 74 Fehlerantworten im Fenster, 2 939 im 62 min längeren Log; (3) `abb_counter_latenz` zeigt eine obere Schranke, keine Latenz (einziger Fall mit bekanntem Verlustzeitpunkt E-W-D run01: Latenz 30,0 s bei Schranke 32,2 s); (4) `abb_e0_bewertung` in zwei Tafeln getrennt (Entscheidungen vs. Sensormeldungen); (5) Fehlauslösung über die gesamte Laufzeit gemessen (Zeitanteile `zeit_*`): `inaktiv` nur Startphase, Fehlerschleife 89,9 s B-LONG und 3,1 s E-W-B run01.

**Analyse 1: Statusreports ohne Zustandswechsel.** Frage: Welche 52-B-Frames des Kontaktsensors entsprechen keinem Statuswechsel, woher kommen sie, kann ein passiver Beobachter sie trennen? Daten: alle Datenframes beider Sensoren in den 43 Entwicklungsruns, Statuswechsel aus `zigbee_events.csv`, LR-Vorhersagen (Train und Test gemischt, explorativ). Ergebnisse [V]: 358 52-B-Frames des Kontaktsensors, 337 mit Wechsel, **21 ohne**; davon 16 in den Langzeit-Baselines mit Abstand exakt **7 201,3 s** zum vorherigen 52-B-Frame (Periode über 24 h stabil ±0,1 s), 3 in Ereignisruns (E-M-B run03/run04; E-W-D run01 ist ein Rückstellreport nach einem verlorenen Erschütterungsframe); erster 2-h-Bericht in B-LONG-A 2,9997 Perioden nach dem letzten Statuswechsel des Sensors (Zählerneustart bei jedem Statusreport); 46-B-Frames (Check-in alle 1 620,3 s) nie Kandidat; Rückstellspur bei LR-Alert `shock` (korrigiert 27.10.2026: Suche beim Sender des Root-Frames, Aufschlüsselung nach Referenzklasse): als `shock` gemeldete Zielereignisse 66/67 mit 52-B-Frame 29–35 s später, davon eigenständige Erschütterungen 46/46, Schließen 17/17 und Öffnen 3/4 (bei Schließen/Öffnen ist der Frame die Rückstellung der kontaktinduzierten Erschütterung, kein Beleg für einen eigenständigen Stoß); 52-B-Frames ohne zugeordneten Statuswechsel 0/20 (17 2-h-Berichte, 3 ohne Referenz), Rückstellungen 11/110. Alle 197 shock-Roots stammen vom Kontaktknoten und haben ≥ 127 s Nachlauf; 11 haben einen weiteren 52-B-Frame vor dem Suchfenster (Überlagerung). Die Spur ist eine rückblickende Beobachtung mit ≥ 35 s Verzögerung, keine validierte Regel. Interpretation: ein periodischer Bericht nach 2 h Sensorruhe mit Neustart des Zählers bei jedem Statusreport; trägt die Primärsignatur einer Ereignismeldung, im Merkmalsraum nicht trennbar, passiv nur rückblickend über die fehlende Rückstellung. Limitationen: Cluster/Attribut ohne Schlüssel nicht bestimmbar (ZCL erlaubt periodische Zone-Status-Meldungen); Zählerneustart mit einem sauberen Fall belegt. Folgen: FF1.1 Hintergrund als ein Mechanismus (Fehlalarmrate = 1 je 2 h Sensorruhe); FF2.3 alle A1-Fehlalarme auf E0 sind dieser Mechanismus; E7-Vorlauf 24 h erzeugt 11–12 Berichte (getrennt von Verfallsentscheidungen zählen). Eine rückblickende Entwertung ohne Rückstellung wäre mechanistisch begründet, bleibt aber Vorschlag (Regel eingefroren; würde 1/67 echte Erschütterungen kosten).

**Analyse 2: +781-B-Verschmelzung der A3-Nutzlast.** Frage: Wann ist die Nutzlast eines Zustellblocks um 781 B größer (1785 = 1004 + 781)? Daten: 314 A3-Kandidaten der 27 B/D-Runs, Blockfolge, Zyklusphase = Blockbeginn minus letzter 8444-SYN. Ergebnisse [V]: 28 Kandidaten mit zwei Blöcken (`4226|1551 > neu X|1488`), alle Nutzlast = Basis + 781 (18 restore 1835, 8 shock 1841, 1 motion 1818, 1 open 1785), Zyklusphase **1,035–1,048 s**; 207 Dreiblock-Fälle mit Basisnutzlast, Phase 1,39–31,1 s (Median 14,6 s), keiner unter 1,2 s; 0 von 9 Kandidaten des ersten Zyklus nach Client-Start betroffen; Anteil je Art restore 25 %, shock 11 %, motion/open je 1/30, close 0/30. Interpretation: trifft eine Meldung ein, bevor der Client ≈ 1,04 s nach dem SYN seine Anfrage/781-B-Antwort ausgetauscht hat, verschmilzt die Antwort mit dem 781-B-Block; hängt an der Zyklusphase, nicht am Abonnementbeginn; Rückstellungen überproportional, weil sie ≈ 30,0 s nach der Erschütterung kommen (Long-Poll-Timeout 30 s). Limitationen: Blockbedeutung aus Metadaten abgeleitet; Aufbaufenster aus 28 Fällen; anderer Client-Takt verschiebt alles. Folgen: `a3_nur_unknown` ist ein Nutzlast-/Zuordnungsfehler mit bekanntem Mechanismus (Kosten auf E0: 1 von 117 Zielen); E7 selbst erzeugt keine +781-Fälle; die Fehlerschleife (1630 B) ist eine andere Blockfolge; Tabellenerweiterung um Basis + 781 für open/close wäre v2 (E0 dann Entwicklungsdaten).

**Beispiele.** B-LONG 7 053,1 s: 52-B-Frame, 43-B-Antwort, 9 Polls, kein API-Eintrag, nächster Frame 7 201,4 s später, kein Rückstellframe. E-W-B run01 Öffnen 45,0 s, Zyklus-SYN 45,1 s, Zustellblock 46,1 s (Phase 1,035 s) mit 1785 B und zwei Blöcken; E-W-B run02 Öffnen 160,9 s in Phase 14 s: drei Blöcke, 1004 B.

### E.8 E7 Lauf 1: Abonnementverfall (Bedingung `E-V-B`, run01; Aufnahme 22.10.2026; Auswertung `scripts/run_e7.py`, `../output/e7/E-V-B/`; G1-Phasen `../output/g1/g1_e7_*.csv`)

**Abgrenzung.** E7 ist ein legitimer Mechanismus (Abonnement der lokalen API verfällt nach 24 h, der unveränderte Client erneuert nicht), kein durchgeführter Angriff; Aussagen zur Angriffserkennung sind daraus nicht ableitbar. Hypothesen und Kennzahlen wurden vor der Aufnahme eingefroren (`AUFNAHMEPLAN_E1_E7.md` 2.1–2.2, `e7_hypothesen.csv` SHA 84b87411…); Spezifikation v1 unverändert. Kennzeichnung: [E] experimentell belegt (Rohdaten/Referenz), [V] aus Code und Ergebnisdatei nachvollzogen, [I] Interpretation, [O] offen.

**Gültigkeit des Experiments [V, E].** Readiness 13/13 (`e7_readiness.csv`). Client gestartet 21.10. 17:53:44 (Prozesslog, Subscription ID protokolliert), Aufnahme 22.10. ab 17:39:19 (`e7_timeline.csv`). Erste Fehlerantwort −32001 um 17:53:46,01, das sind **24 h + 1,4 s** nach dem Subscribe (H7-a, Toleranzband ± 5 min); 247 Fehlerantworten im 1,33-s-Takt bis zum Stopp, 0 Parse-Fehler, kein unbeabsichtigter Exit, 3 023 Zyklen (`e7_phasen.csv`; unabhängig aus `longpoll_events.jsonl` nachgerechnet: 3 014 Zeilen, 247 × −32001, 13 Ergebnisobjekte). Stopp bestätigt (`client_stop_completed`, kein Prozess mehr), Erneuerung bestätigt (zweite Subscription ID im erneuerten Prozesslog, 9 Zyklen, 0 Fehler). Phasen (Pi-Uhr): gültig 866,5 s → verfallen 312,5 s → gestoppt 7,1 s → erneuert 185,3 s. 0 Counter-Lücken, alle 21 Zigbee-Referenzmeldungen mit sicherem Anker (`zigbee_events.csv`, Referenz ausschließlich aus dem entschlüsselten Funk, Quelle `zigbee`). Zustellreferenz getrennt aus den beiden Klartext-Logs: 12 Sensormeldungen im Capture (`api_events.csv`), **davon 0 in der Verfallsphase** [E].

**Referenzbilanz je Phase (LR×Detektor, `e7_referenzbilanz.csv`) [V].** Labels → Zigbee-Meldungen → sichere Anker → A1-Roots → A1-Alerts → Entscheidungen: gültig 2→2→2→2→2→2 (Öffnen, Schließen), verfallen 4→4→4→4→4→4 (Öffnen, Schließen, Erschütterung, Bewegung), gestoppt 0, erneuert 2→2→2→2→2→2. Keine Handlung ohne Funkframe, kein Ziel ohne Alert, keine Entscheidung fehlt. Folgeereignisse (induzierte Erschütterungen, Rückstellungen) sind Roots ohne Alert.

**Entscheidungen (`e7_entscheidungen.csv`, 72 Zeilen = 4 Zellen × 18 Roots; 8 Entscheidungen je Zelle) [V].**

| Phase | Sensormeldung (Root) | Zigbee-Frame | Klartext-Zustellung | A3-Metadatensignatur (Detektor) | IDS0 | IDS0_naiv | IDS1 | Bewertung IDS0 / IDS1 (v1) |
|---|---|---|---|---|---|---|---|---|
| gültig | k00001 Öffnen | ja | ja (+0,12 s) | 1004 → window_open (+0,01 s) | konsistent | konsistent | konsistent | richtig / richtig |
| gültig | k00004 Schließen | ja | ja (+0,15 s) | 1006 → window_close (−0,00 s) | konsistent | konsistent | konsistent | richtig / richtig |
| verfallen | k00007 Öffnen (35 s nach Verfall, Phasenrand) | ja | **nein** | 1630 B → unknown (Fehlerantwortblock, +0,52 s) | **alarm** | konsistent | nicht_entscheidbar (`pfad:fehlerschleife`) | begründet / enthaltung_korrekt |
| verfallen | k00010 Schließen | ja | **nein** | 1630 B → unknown (+0,15 s) | **alarm** | konsistent | nicht_entscheidbar | begründet / enthaltung_korrekt |
| verfallen | k00013 Erschütterung | ja | **nein** | 1630 B → unknown (+0,32 s) | **alarm** | konsistent | nicht_entscheidbar | begründet / enthaltung_korrekt |
| verfallen | k00015 Bewegung (31 s vor Stopp, Phasenrand) | ja | **nein** (Log-Verlässlichkeit nach dem strengen Kriterium unbelegt, s. u.) | 1630 B → unknown (+0,65 s) | **alarm** | konsistent | nicht_entscheidbar | begründet / enthaltung_korrekt |
| erneuert | k00017 Öffnen | ja | ja (−0,09 s) | 1004 → window_open (−0,19 s) | konsistent | konsistent | konsistent | richtig / richtig |
| erneuert | k00020 Schließen | ja | ja (−0,04 s) | 1006 → window_close (−0,20 s) | konsistent | konsistent | konsistent | richtig / richtig |

Oracle×Oracle (A3 = Klartext): identische Ausgänge, nur ohne gepaarten Block in der Verfallsphase (`kein_block`); `ref_pfad = unzuverlaessig` (Fehlerantworten im Client-Log). `t_dec` = root + 4,6 s in allen Fällen; Pfadindikator bei `t_dec`: gültig/erneuert `aktiv`, verfallen `fehlerschleife`; `a1_funk` überall `ok`. Zusammenfassung je Zelle (`e7_zusammenfassung.csv`, Phase „alle“): IDS0 4 konsistent / 4 Alarme (alle `begruendet`), IDS1 4 konsistent / 4 `nicht_entscheidbar` (`enthaltung_korrekt`), IDS0_naiv in den Detektor-Zellen 8 konsistent (4 `uebersehen`), in den Oracle-A3-Zellen 4 Alarme (dort gibt es ohne Klartext keinen Block). 0 unbegründete Alarme, 0 A1-Fehlen; keine 2-h-Berichte im Capture. Spalte `klassenkonflikt`: 4 in den Detektor-Zellen (gepaarter `unknown`-Block ≠ A1-Klasse), 0 Konflikte mit bekannter A3-Meldungsart (korrigiert 25.10.2026; vorher „0 Klassenkonflikte“).

**Belegtabelle der Verfallsphase (Prüfung 25.10.2026 direkt gegen `labels.csv`, `e7_timeline.csv`, `longpoll_events.jsonl`, `longpoll_events_erneuert.jsonl` und `zigbee_events.csv`; Skript außerhalb des Repos, Ergebnis identisch mit `e7_entscheidungen.csv`) [E].** Belegstufen nach `FF2_EVALUATIONSPROTOKOLL.md` 14.4. Zeiten relativ zum Root (= Zigbee-Ankerframe, in allen vier Fällen exakt der A1-Root); erste Fehlerantwort −32001 bei 426,0 s, Client-Stopp 738,5 s, neue Subscription 745,5 s (Pi-Zeit, letzte drei Stellen der Epoche).

| Event | Label (physisch) | A1-Nachweis | A3 (Detektor) | Klartext-Zustellung | Client-Log [−40; +60] s | Pfad bei `t_dec` / `ref_pfad` | Phase, Abstand zur Phasengrenze | Nachlieferung | Belegstufe |
|---|---|---|---|---|---|---|---|---|---|
| k00007 | window_open (Anker −0,43 s ab Label) | Root = Anker, Klasse window_open | 1630 B → unknown (+0,52 s) | nein | 76 Antworten, 75 × −32001, 0 Meldungen; nach Root 47 bis +58,9 s | fehlerschleife / unzuverlässig | verfallen, 34,7 s nach Verfall | nein | **Rand** (bestätigt, Phasenrand) |
| k00010 | window_close (−0,15 s) | Root = Anker, window_close | 1630 B → unknown (+0,15 s) | nein | 79, 79 × −32001; nach Root bis +59,9 s | fehlerschleife / unzuverlässig | verfallen, 97,0 s | nein | **streng** |
| k00013 | shock (+0,13 s) | Root = Anker, shock | 1630 B → unknown (+0,32 s) | nein | 79, 79 × −32001; nach Root bis +59,8 s | fehlerschleife / unzuverlässig | verfallen, 123,1 s | nein | **streng** |
| k00015 | motion (−0,46 s) | Root = Anker, motion | 1630 B → unknown (+0,65 s) | nein | 56, 56 × −32001; nach Root nur 29,9 s (Client-Stopp), erster Zyklus des erneuerten Clients +65,7 s | fehlerschleife / unzuverlässig | verfallen, 31,1 s vor Stopp | nein | **unbelegt** (`log_verlaesslich` verfehlt; sachlich: bis Aufnahmeende keine LatestMotion-Meldung in beiden Logs) |

Nachlieferung geprüft: Der erneuerte Client erhielt genau 6 Meldungen (OPEN, VIBRATION_DETECTED, NO_VIBRATION, CLOSED, VIBRATION_DETECTED, NO_VIBRATION bei 808,44 / 810,56 / 840,56 / 870,39 / 872,78 / 902,83 s); jede hat einen Zigbee-Statuswechsel derselben Art 0,03–0,10 s danach (Klartext vor Funk wegen der Sniffer-Uhrendrift) (Trial 5: 808,53 / 810,60 / 840,61 / 870,43 / 872,87 / 902,88 s). Keine Meldung der Verfallsphase wurde nachgeliefert. In den Phasen gültig und erneuert sind alle vier Ziele zugestellt (Klartext +0,12 / +0,15 / −0,09 / −0,04 s) und konsistent.

**Zusatzkennzahl K-1 (`e7_enthaltung.csv`) [V].** Nenner `nichtzustellung_mit_alert` = Entscheidungen mit Sensormeldung ja, Klartext-Zustellung nein, Client-Log verlässlich: **3** (Öffnen, Schließen, Erschütterung der Verfallsphase); die Bewegung k00015 zählt als `nichtzustellung_mit_alert_unbelegt` (1), weil das vorab festgelegte Kriterium `log_verlaesslich` nach einem `CLIENT_EXIT` innerhalb von 60 s nach dem Root noch einen Zyklus verlangt und der erneuerte Client erst 65 s nach dem Root (773,0 s) den ersten Zyklus schreibt. Sachlich ist auch diese Nichtzustellung belegt: beide Klartext-Logs enthalten keine LatestMotion-Meldung, der erste Client antwortete bis zum Stopp nur mit −32001 [E]. Ergebnis: IDS0 Alarm bei 3/3 (Anteil 1,0), IDS1 Enthaltung bei 3/3 (1,0), IDS1 Alarm 0/3; `nichtzustellung_ohne_alert` 0.

**Nachlieferung (`e7_nachlieferung.csv`) [V, I].** Eine Zeile `potenziell_nachgeliefert`: Erschütterung k00013, Klartext VIBRATION_DETECTED 195,2 s später (18:00:10,56 Pi-Zeit; korrigiert 25.10.2026). Prüfung gegen die Referenz: 33 ms danach liegt der Zigbee-Frame der **induzierten Erschütterung des Öffnens in der erneuerten Phase** (`E-V-B_run01_0017`, `shock_from_open`); die Heuristik schließt eigene Frames nur über die Spalte `klasse` aus, die für Folgeereignisse leer ist (`e7.py:362–366`, `anker.csv`). Die Zeile ist damit ein **falsch-positiver Hinweis**, keine Nachlieferung; die Verfallsmeldungen wurden nach der Erneuerung nicht nachgeliefert [E: in `longpoll_events_erneuert.jsonl` nur die 6 Meldungen des Trials 5]. Kein Einfluss auf Entscheidungen, Kategorien oder K-1 (die Spalte ist ausdrücklich „potenziell“); Korrektur (Klasse aus `event_class` auch für Folgeereignisse) nur als v1.1-Hinweis, nicht umgesetzt.

**Indikatorlatenz (`e7_indikator_latenz.csv`, `g1_e7_*.csv`) [V].** Verfall → `fehlerschleife` **3,0 s** (erste −32001 17:53:46,0; Indikator ab 17:53:48,5; Suchraster 0,5 s); Stopp → `inaktiv` innerhalb der 7,1-s-Stoppphase **nicht erreicht** (die 40-s-Regel braucht 40 s ohne Aufbau; konstruktionsbedingt, kein Fehler); Erneuerung → `aktiv` **0,5 s** nach `client_restart_ready`. G1: eine Betriebsepisode `fehlerschleife` von 317,5 s (verfallen 309,9 s + gestoppt 7,1 s + 0,5 s erneuert), Ursache `verfall_fehlerantworten_im_log` (247 × −32001); `inaktiv` nur in der Startphase (8,1 s); `eth0_still` 1,8 s in der Startphase.

**H7-Hypothesen (`e7_hypothesen_pruefung.csv`, 96 Prüfungen) [V].** H7-a (Verfall ≈ 24 h ± 5 min): bestätigt, 1,4 s. H7-b (verfallen: IDS0 Alarm, IDS0_naiv konsistent, kein Klartext): bestätigt, 4/4 in den Detektor-Zellen; die Hypothesentabelle erwartet IDS0_naiv „konsistent“ auch für Oracle-A3-Zellen, wo es ohne Klartext keinen Block gibt (8 Fehltreffer, Tabellenartefakt, keine Widerlegung). H7-c (verfallen: IDS1 `nicht_entscheidbar`, Bewertung `enthaltung_korrekt`): bestätigt 4/4; der Preis steht in K-1. H7-d (gestoppt): keine Sensormeldung in der 7,1-s-Phase → **nicht beurteilbar**; Indikator `inaktiv` nicht erreichbar. H7-e (erneuert: konsistent, richtig): bestätigt 2/2; Erneuerung über Subscription ID belegt. Gesamt: IDS0 und IDS1 32/32 Treffer, IDS0_naiv 24/32 (die 8 Oracle-A3-Artefakte).

**Forschungsfragen (Phase verfallen; n = 4 Sensormeldungen, 1 Lauf) [I].**
- *FF2.1:* Der Verfall ist passiv am eth0-Metadatenmuster (≥ 4 Aufbauten in 10 s, 1630-B-Blöcke) in 3,0 s erkennbar; der Stopp ist mit der 40-s-Regel in 7 s nicht erkennbar (Grenze des Indikators bei kurzen Stopps); die Erneuerung ist in 0,5 s sichtbar. Funkseitig keine Einschränkung (0 Lücken).
- *FF2.2:* IDS0 alarmiert bei allen 4 realen Nichtzustellungen (begründet); IDS0_naiv übersieht alle 4 (Fehlerantwortblöcke zählen als „Verkehr“); IDS1 enthält sich bei allen 4 (`enthaltung_korrekt` nach v1). **Preis der Enthaltung (K-1): 3 von 3 bestätigten Nichtzustellungen ohne Alarm.** In den störungsfreien Phasen sind alle drei Varianten identisch (4/4 richtig). Null-Ergebnis von E0 bleibt; erst E7 trennt die Varianten.
- *FF2.3:* In E7 keine Vorstufenfehler (A1 8/8 richtig klassifiziert und gemeldet, A3-Signatur in allen zugestellten Fällen tabellenbekannt); Oracle- und Classifier-Zellen sind identisch. Ergänzung zu E0/G2: der Fall A1+ ohne tabellenbekannte A3-Signatur **mit** bestätigter Nichtzustellung (A1+A3− begründet) ist jetzt 4-mal belegt; die Fehlerantwortblöcke (1630 B) sind die erwartete `unknown`-Signatur des Verfalls.
- *FF2 gesamt, Mehrwert gegenüber G1:* Der Pfadmonitor allein erkennt und datiert den Verfall (3,0 s) und seine Dauer; nur der ereignisbezogene Abgleich benennt die vier konkreten Sensormeldungen, die nicht zugestellt wurden (IDS0 `begruendet`). IDS1 liefert in dieser Phase nichts über G1 hinaus (es enthält sich genau dann, wenn der Pfadmonitor `fehlerschleife` sagt). Unbelegt bleiben: Erkennung bei kurzen Stopps, Verhalten bei Funkverlust während einer Störung, Wiederholbarkeit (ein Lauf), jede Angriffsaussage.

**Grenzen [I/O].** Ein Lauf, 8 Sensormeldungen, 4 in der Verfallsphase; Stoppphase 7,1 s ohne Ereignis (H7-d offen); Schwellen und Fenster an E0 entwickelt (E7 ist der erste Lauf außerhalb des Entwicklungssatzes; Indikatorlatenz 3,0 s entspricht B-LONG); zwei der vier Verfallsroots liegen im 60-s-Phasenrand (k00007 35 s nach Verfall, k00015 31 s vor Stopp), beide eindeutig zugeordnet; das strenge `log_verlaesslich`-Kriterium schließt k00015 aus dem K-1-Nenner aus, obwohl die Nichtzustellung belegt ist; die Nachlieferungsheuristik erzeugt einen falsch-positiven Hinweis; Zigbee-Zeiten auf Sniffer-Uhr ohne Driftkorrektur (Versätze −0,20 … +0,65 s, unkritisch für das Fenster). **E0 unverändert:** `e0_*.csv` byteidentisch zum Stand vor der E7-Verarbeitung, `manifest.json` mit gültigen Eingabehashes [V].

**Darstellung in Kapitel 8.** Eine Tabelle je Phase (Sensormeldungen, Klartext-Zustellung, A3-Signatur, IDS0/naiv/IDS1, Bewertung) wie oben; die Latenzen als drei Zahlen im Text; K-1 als Satz („3 von 3“); G1-Episode als Verweis auf `tab_g1_pfadmonitor`-Logik. `tab_sens_fenster` kann nach `python scripts/sensitivitaet_paarungsfenster.py --bedingung E-V-B` ergänzt werden (nicht ausgeführt).

### E.10 A3 out of fold in E0 (Protokoll v2, Phase 2 der finalen Evaluation, 25.10.2026)

**Zweck (FF2.3, FF2.2).** Die A3-Stufe darf den bewerteten Run nicht beim Lernen gesehen haben. Bis 24.10. ordnete E0 die Nutzlast mit der finalen Tabelle zu, die aus denselben B/D-Runs gelernt war (in-sample). Jetzt kommt die Meldungsart aus der vorhandenen Out-of-fold-Auswertung von FF1 (`02_BL_events/pipeline_output/problem_b/a3/alerts.csv`, Auswertung „B+D combined“, Tabelle der Testfalte). Nichts wurde neu gelernt; Entscheider, Fenster, Indikatoren, Schwellen und Kategorien sind unverändert. E7 ist nicht betroffen (dort ist die finale Tabelle korrekt: gelernt auf allen Entwicklungsruns, angewandt auf einen späteren Lauf).

**Zuordnung und Leakage-Prüfung** (`ids/eingaben.a3_oof_zuordnung`, Ausgabe `output/e0_a3_oof_zuordnung.csv`, bricht bei jeder Abweichung ab): Jeder der 27 Runs liegt in genau einer Testfalte und ist dort kein Trainingsrun (Falte 1: 14 Testruns, 13 Trainingsruns; Falte 2: 13 / 14; Bezug `pooled_BD_f1.json` bzw. `_f2.json`). Beide Faltentabellen lassen sich aus den Trainingskandidaten mit Zielreferenz exakt nachrechnen; kein Trainingskandidat stammt aus einem Testrun. Die 314 Testkandidaten in `alerts.csv` sind genau die Kandidaten in `kandidaten_roh.csv`, ihre Meldungsart ist die der Faltentabelle. Tabelle Falte 1: 1004, 1006, 1037, 1054, 1060, 1835, 1841 B; Falte 2 zusätzlich 1818 B.

**Ergebnis.** Gegenüber der finalen Tabelle weicht genau ein Kandidat ab: `E-M-B_run01_a3_0001`, Nutzlast 1818 B (= 1037 + 781 B), Bewegung; out of fold `unknown`, weil 1818 B nur einmal vorkommt und dieser Kandidat in Falte 1 im Test liegt. Folge in jeder der vier Detektorzellen (Oracle, LR, RF, D7) an genau diesem Root (`E-M-B_run01_k00001` bzw. `_0001`), sonst zeilengleich:

| | in-sample (Diagnose) | out of fold (primär) |
|---|---|---|
| A3-Meldungsart | motion | unknown |
| IDS0 | konsistent (richtig) | Alarm, **Fehlalarm Typ 2** (`unbegruendet_zustellung_vorhanden`; Klartext-Zustellung +0,64 s) |
| IDS0_naiv | konsistent | konsistent |
| IDS1 | konsistent | **nicht entscheidbar**, Grund `funk:luecke` (Counter-Lücke am Bewegungsmelder in den 60 s davor), Zustellung vorhanden → `enthaltung_unbegruendet` |
| Klassenkonflikt-Spalte | nein | ja (unknown ≠ motion) |

Damit gilt auf E0 nicht mehr „IDS0 = IDS1 überall“: Out of fold unterscheiden sich die Varianten an genau einem Root je Detektorzelle, und zwar so, dass IDS1 statt eines nachweisbedingten Fehlalarms eine **unbegründete Enthaltung** ausgibt (Zustellung belegt, Enthaltung wegen einer Funklücke ohne Bezug zur A3-Seite). Eine vermiedene Fehlentscheidung im Sinne von FF2.2 ist das nicht; eine Fehlentscheidung wird gegen eine Nicht-Entscheidung getauscht. Die in-sample-Tabelle hatte diesen einzigen Fall verdeckt. LR × Detektor: IDS0 16 Alarme (14 Typ 1, 2 Typ 2), IDS1 15 Alarme (14 Typ 1, 1 Typ 2) + 1 unbegründete Enthaltung; Fehlerbilanz 97 ok, 16 A1-Klasse falsch, 2 A1-Fehlen, 2 A3 nur unknown (1785 B, 1818 B). G2 LR × Detektor: A1+A3+ 113, A1+A3− 2 (beide unknown), Klassenkonflikt bei A1+A3+ unverändert 16. Fenstersensitivität: Referenzfall +1,5 s reproduziert E0 exakt (866 Entscheidungen); die Änderungen je Fenster (`sens_aenderungen.csv`) sind byteidentisch zum Stand vor v2, weil der 1818-B-Fall in allen Fenstern gleich entschieden wird.

**Änderungsprotokoll Phase 2.**

| Datei | Zweck | vorher | nachher |
|---|---|---|---|
| `ids/konfig.py` | Pfade der OOF-Eingaben; Docstring korrigiert | finale Tabelle als einzige A3-Quelle, Docstring „43 Runs“ | `A3_TABELLE_FALTEN`, `A3_ALERTS_OOF`, `A3_KANDIDATEN_GT`; Docstring „18 B/D-Ereignisruns“, Rolle der Tabellen |
| `ids/eingaben.py` | A3-Detektor wahlweise OOF/in-sample; Leakage-Prüfung | `a3_detektor(r)` mit finaler Tabelle | `a3_detektor(r, tabelle="oof"\|"in_sample")`, Standard `oof`; neu `a3_oof_zuordnung(r)`; drei neue Eingabedateien im Manifest |
| `scripts/run_e0_ff23.py` | primäre OOF-Zellen, zwei Diagnosezellen | 6 Zellen, Detektor in-sample | 6 primäre Zellen (Detektor OOF) + `oraclexdetektor_insample`, `classifier_lrxdetektor_insample`; Ausgabe `e0_a3_oof_zuordnung.csv`; Manifest `zellen_rolle` |
| `scripts/make_thesis_material.py` | nur primäre Zellen in Thesis-Tabellen | alle Zellen | Diagnosezellen ausgeschlossen, Beschriftung „Detektor (OOF)“, Architekturbild „Nutzlasttabelle (E0: Testfalte, E7: final)“ |
| `scripts/g1_pfadbaseline.py`, `ids/g1.py` | Beschriftung der Kennzahl | „unknown (1785 B)“ | „unknown (Nutzlast nicht in der Tabelle der Testfalte)“; Docstring mit beiden Zählungen |
| `scripts/phase2_a3_nutzlast.py` | beschreibt die finale Tabelle | `a3_detektor(r)` | `a3_detektor(r, "in_sample")`; Ausgabe inhaltlich gleich, nur Spalte `quelle` = `detektor_insample` |
| `tests/test_ids.py`, `test_g1g2.py`, `test_sensitivitaet_fenster.py` | erwartete Werte | in-sample-Zahlen | OOF-Zahlen; in-sample-Werte als Diagnoseprüfung erhalten; Leakage-Prüfung im Test |
| `tests/test_e7.py` | Mechaniktest Holdout-Pfad gegen E0 | Vergleich mit `oraclexdetektor` | Vergleich mit `oraclexdetektor_insample` (dieselbe finale Tabelle wie der Holdout-Pfad) |

**Neu erzeugt** (Befehle aus `03_IDS/`): `python scripts/run_e0_ff23.py` (alle `e0_*`, `manifest.json`, neu `e0_a3_oof_zuordnung.csv`), `python scripts/g2_abdeckung.py` (`g2/*`), `python scripts/g1_pfadbaseline.py` (`g1/*`; E7-Dateien `g1_e7_*` unverändert), `python scripts/sensitivitaet_paarungsfenster.py` (`sensitivitaet_fenster/*`), `python scripts/phase2_a3_nutzlast.py`, `python scripts/make_thesis_material.py` (`thesis/*`). Unverändert: `e0_indikatoren.csv`, `e0_counter_spruenge.csv`, `output/e7/*`, alles in `02_BL_events`. Prüfung: Die beiden Diagnosezellen sind zeilengleich mit den früheren Detektorzellen (228 bzw. 205 Zeilen); Oracle-A3-Zellen unverändert; in den OOF-Zellen weicht je genau der eine Root ab. SHA-256 (Anfang): `e0_entscheidungen.csv` 571bd5e65b569f88, `e0_zusammenfassung.csv` 7ef6c59ba170d7fb, `e0_fehlerbilanz.csv` 3c28ce7f491f3ab1, `e0_a3_oof_zuordnung.csv` bcceb6feee3bc736.

**Tests (25.10.2026):** `test_ids` 6/6, `test_g1g2` 7/7, `test_sensitivitaet_fenster` 4/4, `test_e7` 8/8; `02_BL_events/tests/test_invarianten.py` 59/59, `ff1_auswertung` 14/14. Nicht committet.

### E.11 FF2.3: Konflikt- und Fehlerursachenanalyse (Protokoll v2, Phase 3 der finalen Evaluation, 25.10.2026)

**Zweck (FF2.3).** Für jede vorhandene Entscheidung (und jedes unterdrückte Ziel) wird getrennt festgehalten, was physisch passiert ist, ob A1 und A3 richtig lagen, ob die Funk-IP-Kette laut Referenz konsistent war, ob ein Klassenkonflikt vorlag, wie IDS0/IDS1 entschieden haben, und daraus eine Hauptursache. Es ist eine reine Zerlegung: keine neue Regel, kein Lernen, keine Änderung an Entscheidungen, Fenstern, Schwellen, Tabellen oder Kategorien. Insbesondere ist der Klassenabgleich „A1-Klasse ≠ A3-Meldungsart → Alarm“ **kein** Entscheider, sondern wird nur gezählt.

**Definitionen** (`ids/ursachen.py`):

| Spalte | Bedeutung |
|---|---|
| `referenz_klasse` | Zielklasse oder Art des Nicht-Ziels (`bericht_2h`, `ohne_referenz`, `folge_restore`, `folge_induziert`) |
| `a1` | `korrekt` · `klasse_falsch` · `fehlalarm` (kein physisches Zielereignis) · `fehlen` (Ziel unterdrückt, keine Entscheidung) |
| `a3` | Oracle: `klartext`. Detektor: Vergleich der gepaarten Meldungsart mit der **tatsächlich zugestellten** Meldung an diesen Root (`api_events`, Paarungsfenster [−0,5; +1,5] s, sonst erste späte Zustellung bei `ref_zustellung = verspaetet`): `korrekt` · `korrekt_kein_nachweis` (unknown, keine Zustellung) · `unknown` (Zustellung vorhanden) · `falsch` · `fremder_block` · `kein_eintrag` |
| `kette_konsistent` | nein nur bei Sensormeldung (ja/unsicher) ohne Zustellung; ein A1-Fehler macht die Kette nicht inkonsistent |
| `klassenkonflikt_art` | `bekannt` (bekannte A3-Meldungsart ≠ A1-Klasse) · `unknown` · `nein`; zerlegt die v1-Spalte `klassenkonflikt = ja` |
| `ursache` | feste Priorität: reale fehlende Korrespondenz > Referenz zeitunsicher > A1 (unterdrückt, Fehlalarm Statusbericht/Rückstellung/induziert, Klassenverwechslung) > A3 (unknown, kein Eintrag, falsch, fremder Block) > IDS1-Enthaltung > keine |

**Maßstab für A3 (Änderung während der Umsetzung, vor Fertigstellung).** Der erste Lauf verglich mit der zeitlichen Block-Referenz `kandidaten_gt.gt_typ` (±0,5 s um den Anker). Das war falsch: Sie kennt späte Zustellungen (bis +1,5 s) nicht (E-S-D run01 k00007, E-W-D run01 k00017, E-W-B run04 a3_0004 erschienen dadurch als „A3 falsch“) und ordnet in E7 den 1630-B-Fehlerantwortblöcken ein Ereignis zu (k00010, k00013 erschienen als „A3 unknown“, obwohl nichts zugestellt wurde). Danach wurde mit der physischen Klasse verglichen; auch das passt nicht, weil A3 die verschickte Meldung erkennen soll, nicht das physische Ereignis. Maßstab ist jetzt die zugestellte Klartextmeldung; die Block-Referenz steht nur noch als Spalte `a3_block_referenz` daneben. Keine IDS-Entscheidung und keine Kennzahl aus E0/E7 hängt davon ab; betroffen ist nur die Zuordnung „A3 richtig/falsch“ in dieser Zerlegung.

**Ergebnis E0 (primäre OOF-Zellen):**

| Zelle | Entsch. | Kette inkons. | A1 korrekt / Klasse falsch / Fehlalarm / Fehlen | A3 unknown / falsch | Konflikt bekannt (davon A1 falsch & A3 korrekt / Referenz zeitunsicher) | Konflikt unknown |
|---|---|---|---|---|---|---|
| Oracle × Oracle | 117 | 0 | 117 / 0 / 0 / 0 | 0 / 0 | 0 | 0 |
| Oracle × Detektor | 117 | 0 | 117 / 0 / 0 / 0 | 2 / 0 | 0 | 2 |
| LR × Oracle | 143 | 0 | 102 / 16 / 25 / 2 | 0 / 0 | 28 (27 / 1) | 0 |
| LR × Detektor | 143 | 0 | 102 / 16 / 25 / 2 | 2 / 0 | 28 (27 / 1) | 2 |
| RF × Detektor | 150 | 0 | 95 / 22 / 33 / 3 | 2 / 0 | 42 (41 / 1) | 2 |
| D7 × Detektor | 134 | 0 | 87 / 32 / 15 / 1 | 2 / 0 | 32 (32 / 0) | 2 |

Befunde:
1. **Keine reale Kettenabweichung in E0**, in keiner Zelle. Alle Abweichungen von „richtig“ stammen aus A1, aus A3-unknown oder aus zeitunsicheren Referenzen.
2. **A3 (OOF) liegt nie falsch.** Er sagt nie eine bekannte Meldungsart, die nicht zugestellt wurde. Er ist zweimal `unknown` bei vorhandener Zustellung (1785 B in E-W-B run01, 1818 B in E-M-B run01; in-sample nur 1785 B).
3. **Jeder Klassenkonflikt mit bekannter A3-Meldungsart liegt bei konsistenter Kette.** In LR × Detektor sind es 28: 16 A1-Klassenverwechslungen, 11 A1-Fehlalarme an Rückstellungen (A1 `shock`, A3 `restore`), 1 Fall mit zeitunsicherer Referenz (E-W-B run04 k00004). Rohverkehr (geprüft 25.10.): Handlung „Schließen“ −4,9 s (Protokoll), Klartext **ShutterContact CLOSED −2,38 s**, Root 0 s (A1: `window_close`), Klartext VIBRATION_DETECTED +0,11 s, NO_VIBRATION +30,2 s; zwischen −10 s und 0 s kein Root. Der Controller hat das Schließen also korrekt gemeldet; der Root ist das Nachschwingen des Erschütterungssensors, A1 hat es als Schließen erkannt, das eigentliche Schließen hat keinen eigenen Root, und die zeitunsichere Referenz hat das Schließen diesem Root zugeordnet. **Ursache: verlorenes Funkpaket im Mitschnitt** (entschlüsselt in `zigbee_events.csv` und in Wireshark geprüft, Sensor 0x748c): Paket 76 (−10,27 s) ZoneStatus 0x0031 (offen, keine Erschütterung), Paket 114 (Root) 0x0032 (zu + Erschütterung); dazwischen fehlt genau ein Anwendungspaket des Sensors, belegt durch vier unabhängige Zähler, die je um 2 springen: Sicherheitszähler 47298 → 47300, NWK-Sequenz 168 → 170, APS-Zähler 77 → 79, ZCL-Sequenz 151 → 153. Das fehlende Paket (vermutlich 0x0030, zu ohne Erschütterung; gefolgert, nicht gesehen) hat der Controller empfangen (Klartext CLOSED −2,38 s). Sensor, Controller und A3 arbeiteten korrekt; A1 konnte das Schließen nicht sehen und hat Paket 114, das den Zustand „zu“ mitträgt, als Schließen eingeordnet. A3 (`shock`) ist korrekt. **Indikator `a1_funk`** (geprüft 25.10.): Die Lücke ist einer der 11 passiv erkannten Counter-Sprünge (`e0_counter_spruenge.csv`: 0x748c, 47298 → 47300, sichtbar erst mit Paket 114 = Root, 10,27 s nach dem vorigen Datenframe); an k00004 (und k00005) steht `a1_funk = luecke`. IDS1 bleibt trotzdem `konsistent`, wie spezifiziert: Der Funkindikator ersetzt nur einen Alarm durch „nicht entscheidbar“, eine Entscheidung mit tabellenbekanntem Zustellnachweis bleibt bestehen (`ids/entscheider.py`). Der Indikator zeigt, *dass* am Knoten ein Frame fehlt, nicht *welcher*. Dasselbe Muster (Sprung genau am Root, Referenz zeitunsicher) hat E-W-B run03 k00001 (0x748c, Öffnen). Keine Fenster­anpassung: das Paarungsfenster ist fest (Protokoll v2), und ein Fenster ab −2,5 s würde die CLOSED-Meldung an den falschen Root hängen. Ein klassenbasierter Abgleich würde in E0 also 27 Rekonstruktionsfehler und 1 Fall mit unsicherer Referenz melden, aber keine Kettenabweichung.
4. **Ursachen der IDS0-Alarme** (LR, RF und D7 je 16): 14 A1-Fehlalarme durch den 2-h-Statusbericht (kein A3-Eintrag) und 2 A3-unknown an zugestellten Zielen (Fehlalarm Typ 2). Ursachen insgesamt bei LR × Detektor (143 Entscheidungen + 2 unterdrückte Ziele): keine 97, Klassenverwechslung 16, Statusbericht 14, Rückstellung 11, Referenz zeitunsicher 3, A3 unknown 2, Ziel unterdrückt 2.
5. Mit 1 IDS1-Enthaltung je Detektorzelle (`funk:luecke` am 1818-B-Root, E.10) wird die Ursache dort als `a3_unknown` geführt (Priorität A3 vor Enthaltung).

**Ergebnis E7 (Fallstudie, 8 Entscheidungen je Zelle):** In jeder Zelle sind genau die 4 Entscheidungen der Verfallsphase (k00007, k00010, k00013, k00015) `kette_fehlende_korrespondenz_real`, alle anderen `keine`. A1 ist überall korrekt. In den Detektorzellen sind die gepaarten Blöcke der 4 Fälle Fehlerantworten (`unknown`, als `korrekt_kein_nachweis` gewertet), der Klassenkonflikt ist `unknown`, nie `bekannt`. **Ein klassenbasierter Abgleich hätte also keine der 4 realen Nichtzustellungen als bekannten Konflikt gesehen;** IDS0 erkennt sie über das Fehlen eines tabellenbekannten Blocks. Belegstufen der vier Fälle: E.8.

**Änderungsprotokoll Phase 3.**

| Datei | Zweck | vorher | nachher |
|---|---|---|---|
| `ids/ursachen.py` (neu) | Zerlegung je Entscheidung, Ursachenpriorität, Zusammenfassung je Zelle | – | `a1_status`, `zugestellt`, `a3_status`, `konflikt`, `kette_konsistent`, `ursache`, `analysiere(ent, a3_gt, api)`, `zusammenfassung` |
| `scripts/ff23_ursachen.py` (neu) | liest E0/E7-Entscheidungen und Klartext-Zustellungen, schreibt Ergebnisse und Tabelle | – | `output/ff23/*`, `output/thesis/tab_ff23_ursachen.tex` |
| `tests/test_ff23.py` (neu) | 7 Tests | – | Blockdistanz (jeder als korrekt gewertete Detektorblock ≤ 0,5 s neben einer Klartextzustellung derselben Meldungsart, E0 und E7; Absicherung Protokoll v2 14.2), A3-Status synthetisch (zwei Zustellungen, Fehlerantwortblock, späte Zustellung, fremder Block), Kette vs. A1 und Priorität, Abgleich mit `e0_entscheidungen.csv` (Nenner, IDS0-Alarm ⇔ kein tabellenbekannter Block, Zerlegung `klassenkonflikt = ja`), E0- und E7-Befunde, byteidentische Wiederholung mit unveränderten Eingaben |

**Eingaben** (SHA-256, Anfang): `03_IDS/output/e0_entscheidungen.csv` 571bd5e65b569f88, `problem_b/a3/kandidaten_gt.csv` 176d29e0e9eb05c6 (nur Spalte `a3_block_referenz`), `prepared/ground_truth/api_events.csv` d4811d0b438a3882 (nur E0-Runs über `eingaben.a3_oracle` bzw. `E-V-B` über `e7.api_zustellungen`), `output/e7/E-V-B/e7_entscheidungen.csv` 2557ce5471a8f4cf, `output/e7/E-V-B/holdoutpfad/a3_kandidaten.csv` 67c84a579c0df0aa.
**Ausgaben:** `output/ff23/ff23_e0_ursachen.csv` (1074 Zeilen, Spalte `rolle` primaer/diagnose) eee3632ce8106bd2, `ff23_e0_zusammenfassung.csv` 8808dad53df8354b, `ff23_e7_ursachen.csv` (32) 2a3d0038b73c773a, `ff23_e7_zusammenfassung.csv` 9f75253fedd3a0ed, `manifest.json`, `output/thesis/tab_ff23_ursachen.tex` 9cab3007772298f6 (nur primäre Zellen).
**Befehl** (aus `03_IDS/`): `python scripts/ff23_ursachen.py`. Keine bestehende Ausgabe verändert.
**Nachtrag (25.10.2026, nach Rücksprache):** A3-Maßstab in Protokoll v2 Abschnitt 14.2 festgeschrieben; beschreibende Spalten `a1_funk`, `root_ns`, `a3_ns` in `ff23_*_ursachen.csv`; Zählungen `funkluecke` und `funkluecke_a1_abweichend_oder_unsicher` je Zelle (LR × Detektor 6 bzw. 4; Oracle-A1 3 bzw. 0; E7 0), Tabellenspalte „Funklücke am Root“. Keine Ursache, keine Regel; Entscheidungen unverändert.
**Tests (25.10.2026):** `test_ff23` 7/7, `test_ids` 6/6, `test_g1g2` 7/7, `test_e7` 8/8, `test_sensitivitaet_fenster` 4/4. `02_BL_events` unberührt (Invarianten/FF1-Tests daher nicht erneut gelaufen). Nicht committet.

### E.12 FF2.2: Kennzahlen nach Protokoll v2 (Phase 4 der finalen Evaluation, 25.10.2026)

**Zweck (FF2.2).** Die vorhandenen Entscheidungen von IDS0, IDS0_naiv und IDS1 werden in die Berichtsbegriffe von Protokoll v2 Abschnitt 14.2/14.3 übersetzt. E0 wird als Normalbetrieb und Entwicklung berichtet, E7 als Fallstudie ohne Raten (14.4). Keine Regel, kein Fenster, keine Schwelle, kein Modell und keine v1-Kategorie wird geändert; die Begriffe werden nur aus Ausgang und Referenzspalten abgeleitet (`ids/kennzahlen_v2.py`).

**Berichtsbegriffe je Entscheidung** („Zielereignis“ = `ref_sensormeldung` ja/unsicher; „zugestellt“ = `ref_zustellung` ja/verspätet):

| Ausgang | Referenz | Berichtsbegriff |
|---|---|---|
| konsistent | zugestellt, Zielereignis, A1-Klasse = Referenz | korrekt konsistent (A1 korrekt) |
| konsistent | zugestellt, Zielereignis, A1-Klasse ≠ Referenz | korrekt konsistent (A1-Klasse falsch; Kette richtig, Rekonstruktion falsch) |
| konsistent | zugestellt, kein Zielereignis (z. B. Rückstellung) | korrekt konsistent (A1-Fehlalarm mit zugestellter Folgemeldung) |
| konsistent | nicht zugestellt, Zielereignis | übersehen |
| alarm | kein Zielereignis | Fehlalarm Typ 1 (A1-bedingt) |
| alarm | Zielereignis, zugestellt | Fehlalarm Typ 2 (nachweisbedingt) |
| alarm | Zielereignis, nicht zugestellt | fehlende Korrespondenz erkannt (Pfad gestoppt getrennt) |
| nicht entscheidbar | kein Zielereignis / zugestellt / Pfadstörung / Pfad verfügbar | n. e. bei A1-Fehlalarm / bei Zustellung / **bei Pfadstörung (Kosten, K-1)** / bei verfügbarem Pfad |

Abdeckung = (konsistent + Alarm) / Entscheidungen; Fehlerrate = (Typ 1 + Typ 2 + übersehen) / (konsistent + Alarm); Wilson-95-%-Intervalle nur deskriptiv (Ereignisse eines Runs sind abhängig); Fehlalarme je Stunde Exposition (31,06 h) und je Baseline-Stunde (25,98 h); Spanne je Run (`runs_mit_fehlalarm`, `fehlalarme_max_je_run`). Vollständigkeit: Jede Entscheidung hat genau einen Begriff, und jeder Begriff folgt aus der v1-Kategorie (`abweichung_v1` = 0 auf E0 und E7). Einzige gewollte Abweichung, in den Daten nicht vorkommend: Alarm an einer induzierten Erschütterung mit Zustellung ist nach 14.2 Typ 1 (v1: `unbegruendet_zustellung_vorhanden`).

**Ergebnis E0** (primäre Zellen; `tab_ff22_e0.tex`):

| Zelle | Variante | Entsch. | konsistent korrekt (davon A1-Klasse falsch) | Typ 1 | Typ 2 | übersehen | n. e. (bei Zustellung) | Abdeckung | Fehlerrate [Wilson] | Fehlalarme/h |
|---|---|---|---|---|---|---|---|---|---|---|
| Oracle × Oracle | alle drei | 117 | 117 (0) | 0 | 0 | 0 | 0 | 100 % | 0 % [0; 3,2] | 0 |
| Oracle × Detektor | IDS0 | 117 | 115 (0) | 0 | 2 | 0 | 0 | 100 % | 1,7 % [0,5; 6,0] | 0,064 |
| Oracle × Detektor | IDS0_naiv | 117 | 117 (0) | 0 | 0 | 0 | 0 | 100 % | 0 % | 0 |
| Oracle × Detektor | IDS1 | 117 | 115 (0) | 0 | 1 | 0 | 1 (1) | 99,1 % | 0,9 % | 0,032 |
| LR × Oracle | alle drei | 143 | 129 (16) | 14 | 0 | 0 | 0 | 100 % | 9,8 % [5,9; 15,8] | 0,451 |
| LR × Detektor | IDS0 | 143 | 127 (16) | 14 | 2 | 0 | 0 | 100 % | 11,2 % [7,0; 17,4] | 0,515 |
| LR × Detektor | IDS0_naiv | 143 | 129 (16) | 14 | 0 | 0 | 0 | 100 % | 9,8 % | 0,451 |
| LR × Detektor | IDS1 | 143 | 127 (16) | 14 | 1 | 0 | 1 (1) | 99,3 % | 10,6 % [6,5; 16,7] | 0,483 |
| RF × Detektor | IDS0 / IDS1 | 150 | 134 (22) | 14 | 2 / 1 | 0 | 0 / 1 (1) | 100 / 99,3 % | 10,7 / 10,1 % | 0,515 / 0,483 |
| D7 × Detektor | IDS0 / IDS1 | 134 | 118 (32) | 14 | 2 / 1 | 0 | 0 / 1 (1) | 100 / 99,2 % | 11,9 / 11,3 % | 0,515 / 0,483 |

Befunde E0:
1. **E0 misst nur Fehlalarme, keine Erkennung.** Es gibt keine reale Nichtzustellung; „fehlende Korrespondenz erkannt“, „übersehen“ und „n. e. bei Pfadstörung“ sind überall 0.
2. **Die Fehlerrate wird von A1 bestimmt.** Alle 14 Typ-1-Fehlalarme der Classifier-Zellen sind 2-h-Statusberichte ohne Zustandswechsel (12 davon in Baselines, bis zu 12 in einem Run; 3 bzw. 5 Runs mit Fehlalarm). Mit Oracle-A1 gibt es keinen Typ 1.
3. **Typ 2 kommt nur vom Detektor**: die 2 tabellenfremden Nutzlasten (1785 B, 1818 B; E.10); mit Klartext-A3 0.
4. **IDS1 tauscht genau einen Typ-2-Fehlalarm gegen eine Enthaltung bei Zustellung** (1818 B, `funk:luecke`): Fehlerrate sinkt um einen Fall, Abdeckung um einen Fall. Das ist keine vermiedene Fehlentscheidung im Sinne einer richtigen Entscheidung.
5. **IDS0_naiv** hat auf E0 die niedrigste Fehlerrate (kein Typ 2), weil jeder Block als Nachweis zählt; der Preis zeigt sich in E7.
6. Die Diagnosezellen (in-sample) liegen um genau den 1818-B-Fall günstiger (CSV, `rolle = diagnose`).

**Ergebnis E7 (Fallstudie, ein Lauf, 8 Entscheidungen je Zelle, keine Raten; `tab_ff22_e7.tex`, `ff22_e7_ereignisse.csv`):**

| Root | Phase | Klasse | Belegstufe | IDS0 | IDS0_naiv | IDS1 |
|---|---|---|---|---|---|---|
| k00001, k00004 | gültig | Öffnen, Schließen | – | konsistent, korrekt | konsistent, korrekt | konsistent, korrekt |
| k00007 | verfallen | Öffnen | Rand | fehlende Korrespondenz erkannt | übersehen (Detektor) / erkannt (Klartext-A3) | n. e. bei Pfadstörung |
| k00010 | verfallen | Schließen | streng | erkannt | übersehen / erkannt | n. e. bei Pfadstörung |
| k00013 | verfallen | Erschütterung | streng | erkannt | übersehen / erkannt | n. e. bei Pfadstörung |
| k00015 | verfallen | Bewegung | unbelegt | erkannt | übersehen / erkannt | n. e. bei Pfadstörung |
| k00017, k00020 | erneuert | Öffnen, Schließen | – | konsistent, korrekt | konsistent, korrekt | konsistent, korrekt |

Die vier Zellen stimmen je Root (Abgleich über `root_ns`, da Oracle- und Classifier-Roots verschiedene IDs tragen) überein, bis auf IDS0_naiv in den Verfallsfällen. Befunde: IDS0 meldet alle 4 Nichtzustellungen (2 streng, 1 Rand, 1 unbelegt) und hat keinen Fehlalarm; IDS0_naiv übersieht mit Detektor alle 4, weil der 1630-B-Fehlerantwortblock als Eintrag zählt; IDS1 enthält sich an allen 4 mit Grund `pfad:fehlerschleife`. Nach 14.3 ist das **Kosten** (4 reale fehlende Korrespondenzen ohne Alarm, K-1), kein Erfolg: IDS1 zeigt die Pfadstörung an, trifft aber keine Aussage über das einzelne Ereignis. Die Frage „Enthaltung vs. begründeter Alarm bei realer Nichtzustellung“ (Protokoll 13) ist damit für diesen Lauf zugunsten des begründeten Alarms (IDS0) entschieden; als Belegbasis zählen nur die zwei strengen Fälle.

**Nicht abgedeckt** (Protokoll 13 nennt sie für FF2.2): E1 (Client-Stopp) und E2 (synthetische Nichtbeobachtung) sind nicht aufgenommen bzw. nicht umgesetzt (Nachtrag v1.1); „Pfad gestoppt“ ist daher überall 0.

**Änderungsprotokoll Phase 4.**

| Datei | Zweck | vorher | nachher |
|---|---|---|---|
| `ids/kennzahlen_v2.py` (neu) | Berichtsbegriffe, Abgleich mit v1, Kennzahlen, Wilson, Belegstufe | – | `begriff`, `abweichung_v1`, `begriffe`, `kennzahlen`, `wilson`, `belegstufe` |
| `scripts/ff22_kennzahlen.py` (neu) | E0-Kennzahlen und E7-Fallstudie | – | `output/ff22/*`, `output/thesis/tab_ff22_e0.tex`, `tab_ff22_e7.tex` |
| `tests/test_ff22.py` (neu) | 6 Tests | – | alle Zweige synthetisch mit v1-Kategorie, Wilson-Grenzen, Vollständigkeit gegen `e0_zusammenfassung.csv` (Summen je Zelle und Variante), E0-Befunde, E7-Fallstudie (Belegstufen, Begriffe, keine Raten, Zellen über `root_ns`), byteidentische Wiederholung mit unveränderten Eingaben |

**Eingaben** (SHA-256, Anfang): `output/e0_entscheidungen.csv` 571bd5e65b569f88, `output/e0_zusammenfassung.csv` 7ef6c59ba170d7fb (Exposition), `output/e7/E-V-B/e7_entscheidungen.csv` 2557ce5471a8f4cf.
**Ausgaben:** `output/ff22/ff22_e0_begriffe.csv` (1064 Zeilen) d7d39e986cf42da3, `ff22_e0_kennzahlen.csv` (24) a075b7dc653ed628, `ff22_e7_ereignisse.csv` (32) 00b57ce1c0f137ca, `ff22_e7_zaehlungen.csv` (12) 98e1cda9790e1a65, `manifest.json`, `output/thesis/tab_ff22_e0.tex` f8662ae0dbd06e21, `tab_ff22_e7.tex` a46bc0d8bab551f1.
**Befehl** (aus `03_IDS/`): `python scripts/ff22_kennzahlen.py`. Keine bestehende Ausgabe verändert.
**Nachtrag (25.10.2026, nach Besprechung):** Berichtsgrenzen in Protokoll v2 Abschnitt 14.6 (FF2.2 nur für E0/E7 beantwortet, Kriterium 13 nicht erfüllt; keine Fehlerrate „ohne A1“; Streuung über Runs statt Wilson im Text; IDS1-Enthaltung auf Ereignis- und Systemebene; IDS0_naiv nur in Detektorzellen deuten). Neue Haupttabelle `output/thesis/tab_ff22_e0_haupt.tex` (58a3bcfbe5cf707b): vier Zellen × drei Varianten mit Runs mit Fehlalarm und Maximum je Run; `tab_ff22_e0.tex` wird Anhang. Keine Zahl geändert.
**Tests (25.10.2026):** `test_ff22` 6/6, `test_ff23` 7/7, `test_ids` 6/6, `test_g1g2` 7/7, `test_e7` 8/8, `test_sensitivitaet_fenster` 4/4 (IDS gesamt 38/38). `02_BL_events` unberührt. Nicht committet.

### E.13 E1-Pilot: Client-Stopp an der Aufnahme A3-PILOT (explorativ, 25.10.2026; ersetzt E1 nicht)

**Zweck.** Abschätzen, ob ein richtiges E1 (Aufnahmeplan Abschnitt 1) für FF2.1/FF2.2 Neues brächte, bevor es aufgenommen wird. Grundlage ist die vorhandene Aufnahme `A3-PILOT run01` vom 22.08.2026 (`analysis/02_baseline_event_aufnahmen/dataset/attacks/A-PILOT.zip`, SHA-256 c75e58b786dadfd7…; Inhalt identisch mit dem entpackten Ordner daneben). **Kein E1:**
- vor der Spezifikation aufgenommen und im alten IDS-Projekt bereits angesehen (`02_BL_events/docs/evt-old/IDS_Projekt_Anmerkungen.md`);
- nicht nach dem E1-Ablauf: Stopp 107 s statt etwa 5 min, zwei statt drei Ereignisse im Stopp, keine eigenständige Erschütterung, Haltezeiten 17 s statt ≥ 60 s;
- Stopp und Neustart von Hand (`client_stop_cmd_set=no`), kein Prozess-Log, Neustart-Label 4,9 s zu spät;
- QC des Aufnahmeskripts `FEHLER`, ein Lauf, SIGTERM/SIGKILL unbekannt.

**Auswertungsweg** (`scripts/pilot_e1.py`, Ausgaben `output/pilot_e1/`; Regeln, Fenster, Indikatoren, Nutzlasttabelle und Modelle wie E7, nichts angepasst; `02_BL_events` unverändert):
- Stufe 1 und 2 der FF1-Pipeline mit deren Funktionen (Profil „angreifer“), nur in den Arbeitsordner.
- Zigbee-Referenz mit `build_zigbee_ground_truth.read_frames/analyse_run` (Profil „zigbee_gt“) und `build_eval_reference.classify_episodes`; jedes der 6 Labels hat seinen Anker (−0,06 bis −0,43 s), keine Counter-Lücke.
- A1: Holdout-Pfad (`eval_holdout.a1_strom`, finales Artefakt A1/primary, LR, B1_trigger).
- A3: Holdout-Pfad (U1, S, Bezug aller Baselines, `build_candidates_a3`, finale Tabelle).
- Phasen: Stopp ab Label `client_stop_requested`, Neustart beim ersten 8444-SYN danach (+107,05 s).

**Ergebnis** (in allen vier Zellen gleich; 6 Entscheidungen je Zelle):

| Phase | Ereignis | t rel. Stopp | Pfad bei t_dec | IDS0 | IDS0_naiv | IDS1 | Referenz | Berichtsbegriff (IDS0 / IDS1) |
|---|---|---|---|---|---|---|---|---|
| vor Stopp | Öffnen, Schließen | −52,5 / −35,5 s | aktiv | konsistent | konsistent | konsistent | zugestellt | korrekt konsistent |
| Stopp | Öffnen | +23,0 s | aktiv (30,3 s nach letztem SYN) | Alarm | Alarm | Alarm | nicht zugestellt, Client-Log-Pfad noch „verfügbar“ | fehlende Korrespondenz erkannt / ebenso |
| Stopp | Schließen | +40,3 s | inaktiv (47,6 s) | Alarm | Alarm | nicht entscheidbar (`pfad:inaktiv`) | nicht zugestellt, Pfad gestoppt | erkannt (Pfad gestoppt) / n. e. bei Pfadstörung (Kosten) |
| nach Neustart | Öffnen, Schließen | +155,2 / +171,5 s | aktiv | konsistent | konsistent | konsistent | zugestellt | korrekt konsistent |

Hypothesen des Aufnahmeplans, soweit am Piloten prüfbar:
- **H1-a bestätigt:** `a3_pfad` wird 40,1 s nach dem letzten 8444-Aufbau `inaktiv`, also 37,4 s nach dem Stopp, und beim ersten Aufbau nach dem Neustart sofort wieder `aktiv`.
- **H1-b bestätigt:** IDS0 meldet im Stopp beide Ereignisse; IDS1 meldet innerhalb der Latenz und enthält sich danach.
- **H1-c bestätigt:** Außerhalb des Stopps gibt es weder Enthaltung noch Fehlauslösung.
- **H1-d nicht prüfbar.**

A1 (LR) hält beide Schließen außerhalb des Stopps für Erschütterung: aktiver Erschütterungszustand bei 17 s Haltezeit, bekannte FF1-Schwäche. Das ändert an der Konsistenzentscheidung nichts.

**Beobachtung am Pfad (FF2.1).** Der Client schließt seine Long-Poll-Verbindung 0,81 s nach dem Stopp-Label (FIN). Der Controller hält die halb geschlossene Verbindung offen und sendet die Öffnen-Meldung 22,2 s später doch noch hinein (597 + 407 B = 1004 B, Größe von `window_open`); der Pi antwortet mit RST, im Client-Log fehlt die Meldung. Der A3-Kandidatenbau macht daraus **keinen** Eintrag: Er bildet nur bei +0,81 s einen leeren Block (0 B, `unknown`). Deshalb gibt es hier keinen falschen Zustellnachweis. Die Vermutung aus der Sichtung, IDS0 könnte die Sendung als Zustellung werten, ist damit für diesen Fall widerlegt. Die Sendung bleibt aber sichtbar und würde bei einer anderen Blockbildung zur Falle. Zugleich zeigt der Pilot, dass der Stopp passiv nach 0,8 s am FIN ohne neuen Aufbau sichtbar wäre, der Indikator `a3_pfad` aber erst nach 40 s anschlägt. Diese Lücke ist für FF2.1 relevant; ein neuer Indikator wird daraus nicht abgeleitet.

**Was ein richtiges E1 noch bringen würde.** Die Ausgänge im Stopp folgen fast vollständig aus der Definition: ohne 8444-Verkehr gibt es keinen Zustellnachweis, also meldet IDS0 immer; IDS1 meldet bis 40 s nach dem letzten Aufbau und enthält sich danach. Der Pilot bestätigt das. Neu wären nur:
- mehr Ereignisse, darunter eine eigenständige Erschütterung und Ereignisse weit außerhalb der Latenz;
- die SIGKILL-Variante (H1-d: sendet der Controller dann auch in die tote Verbindung?);
- ein Prozess-Log als unabhängige Referenz;
- eine Wiederholung der Sendung nach FIN.

Für die Kernaussage von FF2.2 („IDS0 meldet fehlende Korrespondenz, IDS1 tauscht sie nach der Latenz gegen Enthaltung“) ist ein vollständiges E1 **nicht notwendig**; der Pilot belegt die Mechanik an zwei Ereignissen. **E1 bleibt als richtige Aufnahme vorgesehen**, wenn Zeit bleibt (Aufnahmeplan Abschnitt 1, mindestens zwei Läufe, einer mit SIGKILL), und würde den Piloten dann ersetzen. Bis dahin gilt Protokoll v2 Abschnitt 14.6: FF2.2 ist für Client-Stopp nicht bestätigt; der Pilot wird nur als explorativer Fall berichtet.

**Dateien.**

| Datei | SHA-256 (Anfang) |
|---|---|
| `scripts/pilot_e1.py` (neu) | – |
| `tests/test_pilot_e1.py` (neu, 4 Tests: Herkunft und Referenz, Entscheidungen je Phase und Zelle, Indikatorverlauf und Sendung nach FIN, Wiederholung byteidentisch bei unveränderten eingefrorenen Eingaben) | – |
| `output/pilot_e1/pilot_entscheidungen.csv` | 5cc58556ff3ce4f9 |
| `pilot_anker.csv` | a88c7cf73bddbb6f |
| `pilot_label_gegenprobe.csv` | 7507ee5d13ae2344 |
| `pilot_a3_kandidaten.csv` | 78e48365ac0581e2 |
| `pilot_a3_pfad_wechsel.csv` | 3c52169b23d6409b |
| `pilot_sendung_nach_fin.csv` | 02119411b8df7844 |
| `manifest.json` | – |

Arbeitsdateien (extrahierte und aufbereitete Kanäle) liegen unter `output/pilot_e1/arbeit/`. Befehl aus `03_IDS/`: `python scripts/pilot_e1.py`. Nicht committet.

### E.14 FF2.1: Beobachtbarkeit von Störungen (Phase 6 der finalen Evaluation, 25.10.2026)

**Zweck (FF2.1).** Welche Einschränkungen der Funk- und der lokalen IP-Beobachtung sind aus passiven Metadaten erkennbar, mit welcher Latenz und welcher Fehlauslösung, und was bleibt unsichtbar? `scripts/ff21_beobachtbarkeit.py` führt die Befunde aus E0, E7, B-LONG, dem E1-Piloten (E.13) und der Frame-Drop-Ablation (FF1.1) zu einer Matrix zusammen. Jede Zeile trägt einen Belegtyp:
- **A empirisch:** an eigenen Aufnahmen gemessen.
- **B ablativ:** kontrollierter Eingriff in vorhandene Daten.
- **C analytisch:** aus Protokoll, Indikatordefinition oder Topologie abgeleitet, nicht gemessen.

Neu und reproduzierbar gerechnet werden drei Größen, die bisher nur explorativ gezählt waren: Lücken der MAC-Sequenznummer, Orphan-ACKs und die Drop-Zähler des eth0-Mitschnitts. Kein Indikator, keine Regel und keine Schwelle wurde geändert oder ergänzt; MAC-Lücken und Orphan-ACKs sind keine Eingabe des IDS.

**Neu gerechnete Größen (E0, 27 Runs):**

| Größe | Ergebnis |
|---|---|
| Lücken der MAC-Sequenz (je Absender, ohne direkte Wiederholungen) | Kontaktsensor 0x748c 34 Lücken / 36 fehlende Nummern von 18 105; Bewegungsmelder 0x7995 14 / 14 von 12 260; Koordinator 18 / 19. Sensorknoten zusammen 50 fehlende von 30 365 Nummern (0,16 %). Sichtbar mit dem nächsten Frame des Knotens: Median 10,1 s, höchstens 30 s. |
| Security-Counter-Sprünge | 11 (= `e0_counter_spruenge.csv` = GT-Lücken), sichtbar erst mit dem nächsten Datenframe: 0,5 bis 479 s |
| Orphan-ACKs (ACK ohne sichtbaren Frame gleicher MAC-Sequenz in 50 ms davor) | 45. Der verlorene Frame war: 11 gesicherte Datenframes (genau die 11 Counter-Sprünge), 20 vermutlich MAC-Kommandos (z. B. Data Request; Counter springt nicht), 10 Absender bekannt, Counter nicht prüfbar, 2 Koordinator, 2 nicht bestimmbar. Typisierung heuristisch (Absender über die ausgelassene MAC-Sequenz). |
| Verluste im Kontext eines Ziel-Ereignisses | 3 von 117: E-M-B run01 k00001 (Bewegung, A1 richtig; der 1818-B-Fall mit `funk:luecke`), E-M-D run01 k00005 (Bewegung, A1 richtig), **E-W-D run01 k00016** (Schließen) |
| eth0-Mitschnitt (pcapng-ISB, alle Aufnahmen außer GEN/COMBI) | ifdrop = 0 in 44 von 44 Dateien; osdrop nicht protokolliert |

**E-W-D run01 k00016 als natürlicher Gegenfall zur Ablation.**
- 2,0–2,5 s nach dem Schließen fehlt beim Sniffer genau ein Frame des Kontaktsensors.
- Die MAC-Sequenzlücke ist mit dem nächsten Frame bei +2,5 s sichtbar, also **vor** der Entscheidung bei +4,6 s. Der Security-Counter-Sprung wird dagegen erst bei +32 s sichtbar; deshalb steht an der Entscheidung `a1_funk = ok`.
- A1 meldet Erschütterung statt Schließen. Das ist genau die Wirkung, die die Frame-Drop-Ablation für einen fehlenden zweiten 52-B-Frame beim Schließen vorhersagt: 20 von 23 Einzelverlusten werden zu einer anderen Meldung, überwiegend Erschütterung.
- Die Konsistenzentscheidung bleibt richtig (Zustellung vorhanden), der Fehler liegt in der Rekonstruktion.
- Daraus folgt für FF2.1: Die MAC-Sequenz wäre ein **schnelleres** Verlustsignal als der Security-Counter. Sie wird nur als Befund berichtet und nicht nachträglich als Indikator eingeführt.

**Matrix** (`output/ff21/ff21_matrix.csv`, Tabelle `tab_ff21_beobachtbarkeit.tex`):

| Störart | Messpunkt | Indikator | Latenz | Normalbetrieb / Befund | Beleg |
|---|---|---|---|---|---|
| Client-Stopp | A3 (8444) | `a3_pfad = inaktiv` | Pilot 37,4 s nach Stopp (40,1 s nach letztem SYN); E7: Stopp von 7,1 s nicht erkannt; analytisch 8,7–40 s | 0 im Betrieb | A (Pilot, E7) + C |
| Neustart/Erneuerung | A3 | `a3_pfad = aktiv` | Pilot ≤ 0,1 s; E7 0,5 s | – | A |
| Abonnementverfall | A3 | `fehlerschleife` | E7 3,0 s; B-LONG 3,0 s | 1 Fehlauslösung (3,1 s), 0,064 Episoden/h | A |
| Sendung des Controllers in geschlossene Verbindung | A3 | keiner | Pilot 22,2 s nach FIN, 1004 B | nicht als Zustellung gewertet | A (1 Fall) |
| Sniffer-Verlust eines gesicherten Frames | A1 | `a1_funk` (Counter) | 0,5–479 s, nur rückblickend | 11 = 11 GT-Lücken | A |
| Sniffer-Verlust beliebiger Frames | A1 | keiner (MAC-Sequenz) | Median 10,1 s, max. 30 s | 0,16 % der Nummern der Sensorknoten; 3 Ziele betroffen | A |
| Verlust, nur ACK sichtbar | A1 | keiner (Orphan-ACK) | sofort | 45, davon 11 = Counter-Sprünge | A (heuristisch) |
| Wirkung eines Verlusts auf A1 | A1 | – | – | Kandidat fehlt 77 %, zweiter 52-B 79 %, einzelner MAC-Frame 2–11 % geändert | B |
| eth0-Mitschnittverlust | eth0 | `eth0_still` | 30 s | 0 im Betrieb; ifdrop = 0 (44 Dateien) | A + C |
| Cloud-/Uplink-Lücke | A2 (443) | `a2_luecke` (nur Kontext) | 30 s | 0 Episoden | C |
| Ausbleibende Sensormeldung | A1 | keiner möglich | – | ohne Frame kein Ereignis, kein Abgleich | C |
| Zustellung fehlt bei angezeigtem Pfad | A1 ↔ A3 | IDS0 | 4,6 s | E0 0 reale Fälle; E7 4/4; Pilot 2/2 | A |

**Antwort auf FF2.1, mit Grenzen.**
1. **Pfadstörungen am lokalen Pfad sind passiv erkennbar.** Ein Verfall zeigt sich nach 3,0 s an der Fehlerschleife, ein Neustart sofort. Ein Client-Stopp wird erst nach bis zu 40 s erkannt; Stopps unter etwa 9–40 s bleiben je nach Takt-Lage unentdeckt (E7, 7,1 s). Der FIN des Clients wäre schon nach 0,8 s sichtbar, wird aber nicht genutzt.
2. **Funkverluste beim Sniffer sind nur nachträglich und nur teilweise erkennbar.**
   - Der Security-Counter zeigt den Verlust eines gesicherten Frames erst mit dem nächsten Datenframe (bis 479 s).
   - Die MAC-Sequenz zeigt jeden Verlust nach Sekunden, ohne Aussage über den Inhalt.
   - Orphan-ACKs zeigen Verluste sofort, aber ohne Absender.
   - Im Normalbetrieb ist die Verlustrate klein (0,16 %). Trifft ein Verlust aber den Folgeverkehr eines Ereignisses, ändert er die A1-Meldung mit hoher Wahrscheinlichkeit (B; natürlicher Fall E-W-D run01 k00016).
3. **Am Messpunkt verliert der Mitschnitt nichts** (ifdrop = 0). Weil der Pi zugleich Router, Client und Messpunkt ist, gibt es zwischen Messpunkt und Client keinen Weg, auf dem etwas verloren gehen könnte. Was im Client selbst passiert, bleibt unsichtbar (C).
4. **Unsichtbar oder ununterscheidbar (C):**
   - Ein Sensor, der nicht sendet: Es gibt kein A1-Ereignis.
   - Ein Uplink-Ausfall ist von einer Blockade upstream nicht zu unterscheiden.
   - Ein Client-Stopp ist an eth0 nicht von einem OUTPUT-DROP am Pi zu unterscheiden.
   - Ob der Client eine gesendete Meldung angenommen hat, ist nicht sichtbar (Pilot: Sendung in eine geschlossene Verbindung).

Nicht abgedeckt: reale Uplink-Störung, Störung des Funkkanals mit Verlust am Controller (nicht nur beim Sniffer), E1 als richtige Aufnahme.

**Nachtrag 25.10.2026 abends: Einzelunterdrückung bei normalem Pfad (statt E2).** E2 wird nicht durchgeführt (Protokoll v2 Abschnitt 15: E2a ist aus E0 ablesbar, E2b würde ein unrealistisches Verkehrsbild testen). Stattdessen zählt `ff21_beobachtbarkeit.py` für jede konsistente Zielentscheidung der Detektorzellen, was ohne ihren A3-Nachweis im Fenster läge (`ff21_einzelunterdrueckung.csv`, neue Matrixzeile, Belegtyp C).
- **LR × Detektor, 113 Entscheidungen:** IDS0 und IDS0_naiv hätten 110 gemeldet. 3 Öffnen werden von der Zustellung der induzierten Erschütterung 1,19–1,26 s danach gedeckt, weil der Abgleich klassenagnostisch ist. IDS1 hätte 108 gemeldet und sich 2-mal wegen `funk:luecke` enthalten.
- **Oracle × Detektor, 115 Entscheidungen:** dieselben 3 Maskierungen und 2 Enthaltungen.
- **Analytisch:** Eine Unterdrückung hinter dem Messpunkt (am Client) ist unsichtbar, weil eth0 den Block sieht (Pilot).

Das ist eine hergeleitete Schranke, keine Erkennungsrate realer Unterdrückung. `test_ff21` 6/6 (neu: `test_einzelunterdrueckung`).

**Dateien.** Neu: `scripts/ff21_beobachtbarkeit.py` und `tests/test_ff21.py`. Die 5 Tests prüfen: Funkverlust gegen `e0_counter_spruenge.csv`, MAC-Lücken je Knoten, Ziele im Kontext; Orphan-ACKs und Typisierung; ISB; Vollständigkeit der Matrix (Belegtyp und Quelle je Zeile); Wiederholung byteidentisch.

| Ausgabe | SHA-256 (Anfang) |
|---|---|
| `output/ff21/ff21_funkverlust.csv` | 7362ad44ef290e97 |
| `ff21_mac_luecken.csv` | ba462a44f93dbde3 |
| `ff21_orphan_acks.csv` | e5abf33a708cb048 |
| `ff21_eth0_isb.csv` | 26903550cd030a6b |
| `ff21_matrix.csv` (13 Zeilen, Stand 25.10. abends) | 200d3facc60a2b96 |
| `ff21_einzelunterdrueckung.csv` | 1b70700facce5bfe |
| `tab_ff21_beobachtbarkeit.tex` | f586be7368fe8d23 |

Befehl aus `03_IDS/`: `python scripts/ff21_beobachtbarkeit.py`. **Tests (25.10.2026):** `test_ff21` 5/5, `test_pilot_e1` 4/4, `test_ff22` 6/6, `test_ff23` 7/7, `test_ids` 6/6, `test_g1g2` 7/7, `test_e7` 8/8, `test_sensitivitaet_fenster` 4/4 (IDS gesamt 47/47). Nicht committet.

### E.9 Sensitivität des Paarungsfensters (explorativ, 22.10.2026; `scripts/sensitivitaet_paarungsfenster.py`, `../output/sensitivitaet_fenster/`, Test `tests/test_sensitivitaet_fenster.py`)

**Abgrenzung.** Die Hauptauswertung E0 (Abschnitt E) bleibt die eingefrorene Auswertung mit dem Fenster [−0,5; +1,5] s (Spezifikation v1). Dieser Abschnitt ist eine ergänzende Sensitivitätsprüfung: Er fragt, wie empfindlich die Korrespondenzentscheidungen gegenüber der **oberen** Fenstergrenze sind und ob die zentralen Schlussfolgerungen stabil bleiben. Es wird kein besseres Fenster gesucht; keine Konstante, kein Modul, keine produktive Ausgabe wurde verändert (Hashprüfung im Test).

**Fragestellung und Zweck (FF2, Robustheit).** Das Fenster wurde an E0 festgelegt (Abschnitt C); sein Maximalwert deckt genau den 1785-B-Fall. Die Prüfung zeigt, welche Entscheidungen an der Fenstergrenze hängen und ob größere Fenster fehlerhafte Paarungen zwischen benachbarten Ereignissen erzeugen (induzierte Erschütterung ab 1,24 s, Rückstellung ab 30 s).

**Daten und Parameter.** Dieselben Eingaben wie E0 (27 B/D-Runs; A1 Oracle/Classifier-LR, A3 Oracle/Detektor; vier Hauptzellen); Untergrenze fest −0,5 s (D6); Obergrenze im **vorab festgelegten Raster** +0,5 / +1,0 / +1,25 / +1,5 / +1,75 / +2,0 s (Begründung: +0,5 s = symmetrisches D6 der FF1-Fusion; +1,0 s unterhalb der +781-B-Fälle bis 1,11 s; +1,25 s zwischen +781-B-Fällen und Referenz; +1,5 s eingefroren; +1,75/+2,0 s ins Umfeld der Folgeereignisse). Unverändert: `entscheider.entscheide` (Paarung eins zu eins, nächster freier Eintrag, `t_dec`, IDS0/IDS0_naiv/IDS1), `referenz.bewerte` (Zustellreferenz mit dem eingefrorenen Fenster, `verspaetet` bis +60 s, Pfadreferenz, 14 Kategorien), `metriken.zusammenfassung`. Nur die Modulkonstante `entscheider.FENSTER_NACH_NS` wird im Skript je Fenster gesetzt und zurückgesetzt. Zusätzlich je Entscheidung: Zahl der A3-Einträge im Fenster (Mehrdeutigkeit) und, über die A3-Referenz (`problem_b/a3/kandidaten_gt.csv` bzw. `eval_events`/`events_anker`), ob der gepaarte Eintrag zu einem anderen Primärereignis gehört (fremde Paarung). Detektor-Zellen: A3 = Metadatensignatur (kein Empfangsnachweis); Oracle-Zellen: A3 = Klartext-Zustellung.

**Aufruf (aus `03_IDS/`):** `python scripts/sensitivitaet_paarungsfenster.py`; nach E7: `python scripts/sensitivitaet_paarungsfenster.py --bedingung E-V-B` (gleiches Raster, Holdout-Pfad wie `run_e7.py`, Phasen aus der Zeitlinie; Reproduktionsprüfung gegen `e7_entscheidungen.csv`). Test: `python tests/test_sensitivitaet_fenster.py` (4 Tests, führt das Skript aus).

**Ausgaben (`../output/sensitivitaet_fenster/`):** `sens_zusammenfassung.csv` (je Fenster × Zelle × Variante: Entscheidungen, Paarungen bekannt/unknown, konsistent, Alarm, nicht entscheidbar, 14 Kategorien, unbegründete Alarme je h, Roots mit ≥ 2 Kandidaten, fremde Paarungen, `t_dec` durch `entscheidbar`, Änderungen gegenüber +1,5 s), `sens_aenderungen.csv` (jede Entscheidung mit veränderter Paarung oder verändertem Ausgang, mit Referenzwerten), `sens_mehrdeutig.csv`, `sens_entscheidungen.csv` (alle Fenster), `manifest.json` (Fenster, Quellen, Spezifikation, SHA-256 der Eingaben und der Referenzdatei, Reproduktionsprüfung), `thesis/tab_sens_fenster.tex`.

**Zentrale Ergebnisse (E0) [V].** Der Referenzfall +1,5 s reproduziert `e0_entscheidungen.csv` in allen 866 Entscheidungen der vier Zellen exakt (alle Vergleichsspalten). **Ab +1,5 s ändert sich nichts:** bei +1,75 s und +2,0 s sind Paarungen, IDS0, IDS0_naiv, IDS1 und alle Bewertungen in allen vier Zellen identisch mit dem Referenzfall; 0 fremde Paarungen bei jedem Fenster. Nur die Mehrdeutigkeit wächst (LR×Detektor: Roots mit ≥ 2 Einträgen im Fenster 3 bei +1,5 s, 17 bei +1,75 s, 22 bei +2,0 s; alle 22 sind Öffnen-Roots, deren induzierte Erschütterung ab 1,24 s in das Fenster rückt); die Regel „nächster freier Eintrag“ wählt weiterhin den richtigen Block (Versatz −0,11 … +0,02 s). **Unterhalb von +1,5 s gehen Paarungen verloren,** und zwar genau die Fälle mit Zustellung spät im Fenster: LR×Detektor +0,5 s: 127 konsistent / 16 Alarme (statt 128/15; `E-S-D_run01_k00007`, A3-Block +0,976 s → Alarm mit Zustellung vorhanden; `E-W-B_run01_k00001`, 1785 B bei +1,115 s, verliert die Paarung, bleibt Alarm); +1,0 s: 128/15 wie Referenz, nur die 1785-B-Paarung entfällt (Alarm unverändert); +1,25 s: identisch mit der Referenz. Oracle×Oracle (Klartext): +0,5 s 4 Alarme (API-Empfang +0,62 s `E-S-B_run04_0007`, +0,64 s `E-M-B_run01_0001`, +1,18 s `E-S-D_run01_0007`, +1,30 s `E-W-B_run01_0001`), +1,0 s 2, +1,25 s 1 (`E-W-B_run01_0001`, +1,299 s), +1,5 s 0. Alle durch kleinere Fenster neu entstehenden Alarme sind `unbegruendet_zustellung_vorhanden` (bei LR×Oracle zusätzlich eine Rückstellung bei +0,5 s als `…_rueckstellung`); keine Entscheidung wird durch ein anderes Fenster richtiger. IDS1 erhält bei +0,5 s in den Oracle-A1-Zellen genau eine Enthaltung (`E-M-B_run01_0001`, Grund `funk:luecke`: der Funkindikator wirkt erst, wenn der Zustellnachweis fehlt), sonst 0. `t_dec` wird bei keinem Fenster durch `entscheidbar_ns` bestimmt. IDS0_naiv LR×Detektor: 127/128/129/129/129/129 konsistent.

**Betroffene Ereignisse (vollständig, `sens_aenderungen.csv`):** `E-W-B_run01_0001` (Öffnen, 1785 B bei +1,115 s, Klartext +1,299 s), `E-S-D_run01_0007` (Erschütterung, A3 +0,976 s, Klartext +1,176 s), `E-S-B_run04_0007` (Erschütterung, Klartext +0,624 s), `E-M-B_run01_0001` (Bewegung, Klartext +0,637 s), `E-W-D_run02_k00004` (Rückstellung, Klartext +0,508 s; nur LR×Oracle, +0,5 s). Das sind die vier langsamsten Zustellungen von E0 und eine Rückstellung an der 0,5-s-Grenze.

**Zulässige Aussage.** Auf E0 ist die Korrespondenzentscheidung gegenüber einer Vergrößerung des Fensters bis +2,0 s vollständig stabil (keine fehlerhafte oder fremde Paarung, kein geänderter Ausgang), obwohl die Mehrdeutigkeit zunimmt; die Eins-zu-eins-Regel mit nächstem Eintrag trägt. Gegenüber einer Verkleinerung ist sie empfindlich an genau den Zustellungen mit Versatz 0,5–1,3 s; die Obergrenze +1,5 s ist damit nicht beliebig, sondern die kleinste Grenze im Raster, die alle beobachteten Zustellungen von E0 einschließt. Das stützt die Robustheit der E0-Schlussfolgerungen (Null-Ergebnis, 15 erklärte Alarme), ersetzt aber keine unabhängige Festlegung des Fensters.

**Einschränkungen.** E0 ist Entwicklungsdatensatz des Fensters (In-sample); das Raster prüft nur die Obergrenze; die Zustellreferenz bleibt beim eingefrorenen Fenster (bei Fenstern > +1,5 s könnte eine Klartext-Zustellung zwischen 1,5 und 2,0 s als `verspaetet` zählen, was auf E0 nicht vorkommt: max. Versatz 1,299 s); Mehrdeutigkeit misst nur, dass ein zweiter Eintrag im Fenster liegt, nicht dessen Nähe zum Root; keine Angriffs- oder Störungsszenarien; fremde Paarungen sind nur dort prüfbar, wo A3-Einträge eine Referenz haben (Detektor: `kandidaten_gt`; Oracle: Klartext; in E7 nur Mehrdeutigkeit).

**Darstellung in Kapitel 8.** Ein Absatz in der Diskussion („Robustheit des Paarungsfensters“) mit `tab_sens_fenster.tex` (LR×Detektor und Oracle×Detektor, IDS0 je Fenster, Spalten mehrdeutig/fremd/geändert); die fünf betroffenen Ereignisse als Satz, nicht als Tabelle. Nach E7 dieselbe Tabelle je Phase als Ergänzung.

### E.15 FF2-Stärkung: Referenzstatus, Ursachenklassen, Zielgrößen T1–T3 und kontrafaktische Messlücke (29.10.2026)

**Zweck.** FF2 wird methodisch gestärkt, ohne das IDS zu verändern. Drei Fragen werden getrennt, die Protokoll v2 vermischt hatte:
- Wie belastbar war die Beobachtungsgrundlage einer Entscheidung (FF2.1)?
- Stimmt die Aussage in der Sache, und wie ist sie sicherheitsorientiert einzuordnen (FF2.2)?
- Stimmt bei einer Enthaltung von IDS1 der genannte Grund?

Spezifikation v1, Regeln, Schwellen, Paarungsfenster und Konstanten bleiben unverändert. Ausgewertet werden die eingefrorenen Entscheidungstabellen; nur das kontrafaktische Experiment ruft dieselben Funktionen auf ausgedünnten Daten auf.

**Präregistrierung.** `output/ff2_staerkung/praeregistrierung.json`, SHA-256 `235ec4e45968657289779cfa81df8d9b4b2870a1937f01e6de50bfd31e325472` (`praeregistrierung.sha256`, 29.10.2026 10:36). Jedes Skript prüft diesen Hash und bricht bei Abweichung ab.
- **Erarbeitet** am 28.10.2026 in drei Prüfrunden mit Selina, **eingefroren** am 29.10.2026 auf ihre Freigabe.
- **Bekannt beim Einfrieren:** alle Entscheidungen und Kennzahlen von E0, E7 und Pilot nach Protokoll v2 sowie eine lesende Vorprüfung der V2/V3-Regeln an echten Daten (4 091 Ströme ohne Bytelücke; Ströme ohne SYN bzw. ohne Ende nur am Aufnahmerand; Selbstbezug bei 10 von 228 Oracle-Roots). Die Definitionen sind also **in Kenntnis der Ergebnisse** entstanden, wie schon Protokoll v2. Dagegen spricht: kein neuer Zahlenwert, alle Fenster sind eingefrorene Konstanten, und die einzige Regel, die IDS1 begünstigt hätte, wurde vor dem Einfrieren gestrichen.
- **Nicht bekannt:** V1–V4, R1, U, T1–T3 je Entscheidung, das Messlückenexperiment und der Realversuch.

**Abweichungen von Protokoll v2** (alle vorab festgelegt):
1. R1 ist meldungsbezogen. `ref_zustellung` zählte jede Zustellung irgendeines Sensordienstes im Fenster.
2. V3 ersetzt `ref_pfad`. `ref_pfad` war selbstbezüglich (die Antwort der eigenen Zustellung lag im Fenster) und lief durch das 40-s-Fenster vor `t_dec` nach.
3. Ein Alarm bei verspäteter Zustellung ist kein Fehlalarm Typ 2 mehr. Das betrifft 0 Fälle in E0, E7 und Pilot.
4. Neu sind T1, T3 und der Beobachtungsstatus.

**Definitionen (Kurzfassung; maßgeblich ist die Präregistrierung).**

| Größe | Bedeutung | Werte |
|---|---|---|
| Korrespondenzaussage | „Konsistent“ = Block mit tabellenbekannter Meldungsart im Paarungsfenster an den Client-Host übertragen, über eine vom Client nicht beendete Verbindung. Nicht behauptet: TCP-Annahme, Empfang oder Verarbeitung durch die Anwendung | – |
| Lokalisierung | Jeder Befund hat eine Klammer (die beiden mitgeschnittenen Pakete um den Verlust). Klammer ganz im Fenster → nachgewiesen; schneidet sie das Fenster oder liegt das Fenster nicht ganz in der Aufnahme → nicht prüfbar | – |
| V1 Funk, W1 = [Root − 60 s; `t_dec`] | am Knoten des Roots, alle Ziele: F-a Zählersprung, F-b MAC-Sequenzsprung, F-c API-Meldung des Geräts ohne Funkmeldung | nachgewiesen / ohne Befund / nicht prüfbar |
| V2 eth0, W2 = [`t_dec` − 40 s; `t_dec`] | je 8444-Strom über die ganze Lebensdauer: P-a Bytelücke, P-b fehlender SYN bzw. fehlendes Ende (nur, wenn ein früherer bzw. späterer Strom existiert), P-c Antwort im Aufnahmeintervall ohne zuordenbaren Strom | wie V1 |
| V3 Empfangsbereitschaft | fünf Regeln in fester Reihenfolge; Belege nur aus [Root − 40 s; Root − 0,5 s], spätere Information stuft nur herab | bereit / nicht bereit / unbestimmt |
| V4 Identität (nur T1) | Block → Strom → zugeordnete Antwort → API-Meldungen → Funkmeldung; „gleiche Meldung“ nur ohne FIN/RST des Clients vor dem Block | gleiche Meldung / gleiche Handlung, andere Meldung / andere oder keine / nicht prüfbar |
| Beobachtungsstatus (= Belastbarkeit) | V1 und V2 ohne Befund → geprüft ohne Befund; V1 oder V2 nachgewiesen → eingeschränkt; sonst ungeprüft. Gilt für jeden Ausgang gleich | – |
| R1 Übertragung dieser Meldung | Empfang bzw. Transportbeleg im Fenster; verspätet bis +60 s; nicht übertragen nur, wenn das Client-Log [Root − 0,5 s; Root + 60 s] abdeckt (Antwortfolge desselben Prozesses oder nachweislich gestoppter Client) | im Fenster / verspätet / nicht übertragen / unbestimmt |
| U0–U5 | U0 kein Zielereignis (Vorrang); sonst nach R1: U1 fristgerecht, U2 verspätet, U3 nicht übertragen und V3 nicht bereit, U4 nicht übertragen sonst, U5 unbestimmt | disjunkt und vollständig |
| T1 Sachaussage | konsistent richtig ⇔ V4 = gleiche Meldung; Alarm richtig ⇔ R1 ≠ im Fenster | richtig / falsch / nicht bewertet |
| T2 sicherheitsorientiert | Alarm ist genau dann Fehlalarm, wenn U0 (Typ 1) oder U1 (Typ 2). Konsistent in U2–U4 = übersehen. Enthaltung in U2/U4 ohne Anlass = übersehen durch Enthaltung | Fehler = Typ 1 + Typ 2 + übersehen + übersehen durch Enthaltung |
| T3 Grund von IDS1 | T3a zutreffend (bewertet), T3b ursächlich (nur beschreibend), T3c Erkennung bei nachgewiesener Einschränkung | – |

**Umsetzungsdetails ohne Wirkung auf die Definition.**
- `api_events.csv` und das Client-Log stellen denselben Gleitkomma-Zeitstempel verschieden dar (Abweichung < 1 µs, z. B. …807500 gegenüber …807360 ns). API-Meldungen werden deshalb der Client-Antwort zugeordnet, die weniger als 1 µs entfernt liegt; das ist die Auflösung des Logs. Ohne diese Zuordnung waren im ersten Lauf 10 Blöcke fälschlich „andere Meldung“ (Berichtigung 1, nachgeprüft in E.16).
- F-a/F-b werden auch für den Koordinator gerechnet; kein Root liegt dort, sie gehen in keinen Status ein.
- T3c wird zusätzlich nach Ausgang getrennt ausgewiesen (`T3c_keine_reaktion_konsistent/_alarm`), nur zur Darstellung.

**Dateien.** Neu: `ids/referenzstatus.py` (reine Bewertungsfunktionen, nie von `entscheider` oder `zustand` importiert), `scripts/ff2s_gemeinsam.py` (Präregistrierungs-SHA, SHA-256-Schnappschuss aller Dateien unter `02_BL_events/pipeline_output` und `03_IDS/output` außerhalb von `ff2_staerkung` vor und nach jedem Lauf), `scripts/ff2s_referenzstatus.py`, `scripts/ff2s_fallakte.py`, `scripts/ff2s_wiederverwendung.py`, `scripts/ff2s_messluecke.py`, `tests/test_ff2s_referenzstatus.py` (9 konstruierte Fälle) und `tests/test_ff2s_ausgaben.py`. Ausgaben unter `output/ff2_staerkung/`: `empirisch/` (Referenzstatus je Satz, Befunde, Zielgrößen, Statusverteilung, Verknüpfungsprüfung, Fallakte, Manifest), `kontrafaktisch/messluecke/`, `wiederverwendung.csv`.

**Verknüpfung Meldung ↔ API.** In E0 exakt über `events_anker`; in E7 und Pilot über Regel M (früheste freie API-Meldung gleichen Dienstes und gleicher Art in [Anker − 0,5 s; Anker + 60 s]). Regel M stimmt auf E0 in **231 von 232** Meldungen mit der exakten Verknüpfung überein. Die eine Abweichung ist der zeitunsichere Anker E-W-B run04 0004: Dort liegt die API-Meldung 2,38 s *vor* dem Funkrahmen (Rahmen nach einer Sniffer-Lücke, vgl. 27.10.2026, Befund D).

**Ergebnisse, empirisch (Stand v1.1 nach Berichtigung 2, siehe E.16; Hauptzellen; alle Zellen in `zielgroessen.csv`).** Geänderte Werte gegenüber dem ersten Bericht (v1.0, archiviert) sind mit † markiert.

| | E0 LR × Det | E0 Oracle × Det | E7 LR × Det | Pilot LR × Det |
|---|---|---|---|---|
| Entscheidungen | 143 | 117 | 8 | 6 |
| Beobachtungsstatus: ohne Befund / eingeschränkt / ungeprüft | 114 / 10 / 19 | 92 / 6 / 19 | 8 / 0 / 0 | 5 / 0 / 1 |
| V2 (eth0) | 143 ohne Befund | 117 ohne Befund | 8 ohne Befund | 6 ohne Befund |
| V3 | 143 bereit | 117 bereit | 4 bereit, 4 nicht bereit | 4 bereit, 2 nicht bereit |
| R1 | 128† im Fenster, 15† nicht übertragen (14 keine Meldung zu erwarten, 1 Empfang vor dem Fenster) | 117 im Fenster | 4 im Fenster, 3 nicht übertragen (nicht gesendet), 1 unbestimmt | 4 im Fenster, 2 nicht übertragen |
| U | U0 25, U1 117†, U4 1† | U1 117 | U1 4, U3 3, U5 1 | U1 4, U3 2 |
| T1 IDS0 richtig / falsch / n. b. | 140† / 3† / 0 | 115 / 2 / 0 | 7 / 0 / 1 | 6 / 0 / 0 |
| T2-Fehler IDS0 / IDS0_naiv / IDS1 | 17† / 15† / 16† | 2 / 0 / 1 | 0 / 3 / 0 | 0 / 0 / 0 |
| Protokoll v2 (Fehler entschieden) | 16 / 14 / 15 | 2 / 0 / 1 | 0 / 4 / 0 | 0 / 0 / 0 |
| T3a IDS1 zutreffend | 1 von 1 | 1 von 1 | 4 von 4 | 1 von 1 |
| T3c IDS1 passend / keine Reaktion | 1 / 9 (alle konsistent) | 1 / 5 (alle konsistent) | 4 / 0 | 1 / 1 (Alarm, K1) |

Lesart:
- **Fehlerzahlen (berichtigt, E.16).** In den Oracle-Zellen von E0 und im Pilot sind sie für alle Varianten gleich wie in Protokoll v2. In den fünf Classifier-Zellen von E0 hat jede Variante genau einen Fehler mehr: E-W-B run04 k00004 ist nach den eingefrorenen Regeln U4, und „konsistent“ zählt dort als übersehen. Das ist ein Referenzartefakt: Der Funkanker ist zeitunsicher, und die API hat das Schließen 2,38 s *vor* dem Rahmen zugestellt. Die Entscheidung ist zugleich „eingeschränkt“ (V1: Funklücke vor dem Rahmen). Die Regel wird nicht angepasst; der Fall wird einzeln benannt. Im ersten Bericht stand hier „gleich wie in Protokoll v2“; das beruhte auf Berichtigung 2. In E7 hat IDS0_naiv 3 statt 4 Fehler, weil k00015 jetzt U5 ist. Der Empfang ist dort nicht belegbar: Die letzte Antwort des ersten Clients kam bei Root + 29,9 s, der Stopp bei + 30,6 s, und die erste Antwort des erneuerten Clients erst bei + 65,7 s. Das Client-Log deckt [Root − 0,5 s; Root + 60 s] also nicht ab.
- **R1 gegen `ref_zustellung`.** In E0 stimmen beide in jeder Entscheidung überein bis auf k00004 (`ref_zustellung` ja, weil die induzierte Erschütterung im Fenster zugestellt wurde; R1 meldungsbezogen „nicht übertragen“). Genau dort zeigt sich der Unterschied zwischen beiden Fassungen.
- **V2 ist in allen Entscheidungen „ohne Befund“.** Mit den Randregeln erzeugen die 28 Ströme am Aufnahmeanfang bzw. -ende und die jeweils offene Abfrage keinen Fehlbefund.
- **V1 ist nicht prüfbar bei 19 Entscheidungen**, davon 16 jeweils das erste Ereignis eines Runs (W1 beginnt vor dem Funkmitschnitt). **Nachgewiesen ist es bei 10 bzw. 6**, darunter F1 und die Kontaktsensor-Fälle mit Zähler- oder MAC-Sequenzlücke, z. B. E-W-D run01 k00016 und k00018 mit F-c, weil zwei API-Meldungen dort keinen Funkrahmen haben.
- **Belastbarkeit der Alarme in E0 LR × Det.** 14 der 16 Alarme sind belastbar: die 14 Statusberichte, Typ 1, deren Fehler in A1 liegt. F1 ist eingeschränkt, K2 ungeprüft. Die beiden Typ-2-Fälle (F1, K2) sind also gerade die nicht belastbaren Entscheidungen.
- **T3c „keine Reaktion“** gibt es in E0 nur bei konsistenten Entscheidungen. IDS1 fragt seine Indikatoren nur ohne Zustellnachweis ab, das ist also kein Erkennungsmangel. Die einzige Nichterkennung mit Alarm ist K1 (Pilot z005: Stopp 23 s vor dem Root, letzter SYN unter 40 s).

**Fallakte** (`empirisch/fallakte.csv`, je Sensormeldung; Langform je Zelle `fallakte_zellen.csv`):

| Fall | Meldung | R1 | V3 | U | Beobachtung | IDS0 (T2) | IDS0_naiv (T2) | IDS1 (T2; T3a/T3b/T3c) |
|---|---|---|---|---|---|---|---|---|
| F1 E-M-B run01 0001 | Bewegung | im Fenster (+0,64 s) | bereit | U1 | eingeschränkt (V1: F-a, F-b) | Alarm, Typ 2 | konsistent, richtig | Enthaltung, kostet Abdeckung; zutreffend / nicht ursächlich / passend |
| F2 E-V-B 0007 (rand) | Öffnen | nicht übertragen (nicht gesendet) | nicht bereit (Fehlerantwort) | U3 | ohne Befund | Alarm, zutreffend | konsistent (Fehlerantwort), übersehen; T1 falsch | Enthaltung begründet; zutreffend / möglich / passend |
| F3 E-V-B 0010 (streng) | Schließen | wie F2 | wie F2 | U3 | ohne Befund | wie F2 | wie F2 | wie F2 |
| F4 E-V-B 0013 (streng) | Erschütterung | wie F2 | wie F2 | U3 | ohne Befund | wie F2 | wie F2 | wie F2 |
| F5 E-V-B 0015 (unbelegt) | Bewegung | unbestimmt | nicht bereit | U5 | ohne Befund | nicht bewertet | nicht bewertet | nicht bewertet; zutreffend / unbestimmt / passend |
| F6 Pilot z007 | Schließen (+40,3 s nach Stopp) | nicht übertragen | nicht bereit (Stoppmarke) | U3 | ohne Befund | Alarm, zutreffend | Alarm, zutreffend | Enthaltung begründet; zutreffend / möglich / passend |
| K1 Pilot z005 | Öffnen (+23 s nach Stopp) | nicht übertragen (in beendete Verbindung gesendet) | nicht bereit | U3 | ohne Befund | Alarm, zutreffend | Alarm, zutreffend | Alarm, zutreffend; T3c keine Reaktion |
| K2 E-W-B run01 0001 | Öffnen (1785 B) | im Fenster (+1,30 s) | bereit | U1 | ungeprüft (V1 vor Funkmitschnitt) | Alarm, Typ 2 | konsistent, richtig | Alarm, Typ 2 |

Pilot und E7 bleiben Einzelfälle; aus ihnen wird keine Quote gebildet.

**Wiederverwendung** (`wiederverwendung.csv`). Alle 96 in den Manifesten von E0, G1, G2, FF2.1 (mit Einzelunterdrückung), FF2.2, FF2.3, E7, Pilot und der Sensitivität festgehaltenen SHA-256 stimmen mit den heutigen Dateien überein. Diese Ergebnisse gelten unverändert und werden nicht neu gerechnet.

**Kontrafaktische Messlücke** (Belegtyp C, `kontrafaktisch/messluecke/`; getrennt von allen empirischen Zahlen).
- **Ablauf.** Je Alert-Root der Zellen Oracle × Det (117, primär) und LR × Det (143, sekundär) werden 7 Lückenlängen und 2 Positionen gerechnet, zusammen 3 640 Szenarien in 19 Runs. Dafür werden alle eth0-Zeilen in [a; b) entfernt; P1: a = Root − 1 s, P2: b = `t_dec`. Danach folgt der volle A3-Neuaufbau mit den eingefrorenen Funktionen (U1, S, Z3, `fold_bezug.wende_an` mit dem Bezug der Testfalte, `kandidaten_der_aufnahmen`, Tabelle der Testfalte) und anschließend `Zustand` und `entscheide` für alle Roots des Runs.
- **Selbsttest L = 0** (Pflicht vor dem Lauf, `selbsttest.csv`): bestanden in **19 von 19 Runs**. Kandidaten (Zeit, Nutzlast, Blockende, Sonderintervall), OOF-Meldungsart und alle Entscheidungen beider Zellen sind bitgleich, auch B-LONG. Die Bezugsanwendung je Run reicht, der Rückfall „über alle Runs“ wurde nicht gebraucht.
- **Referenz.** R1, U, V1 und V3 bleiben wie empirisch; V2 wird auf den ausgedünnten Daten neu bestimmt.

**Ergebnis (berichtigte Darstellung, E.16 Punkt A2/A3).** Einträge sind **Anzahlen der 117 Zielmeldungen** aus 18 Runs (4–10 je Run). Je Zeile wird für jede Meldung genau eine Lücke konstruiert; dieselben 117 Meldungen kehren in jeder Zeile wieder. Die Zahlen sind eine deterministische Sensitivitätsanalyse über die Lückenlänge, keine Häufigkeiten unabhängiger Störungen und darum ohne Konfidenzintervalle.

| Lücke | IDS1 Alarm | IDS1 Enthaltung `inaktiv` / `eth0_still` | IDS1 `funk` (schon vorher) | V2 rückblickend nachgewiesen (Klammer trifft die Lücke) | V2 kausal-passiv bei `t_dec` | weitere Meldungen ohne Korrespondenz (Verbindungsanfang / eigener Block) |
|---|---|---|---|---|---|---|
| P1, L = 2 | 114 | 0 / 0 | 3 | 117 (115) | 117 | 2 (2 / 0) |
| P1, L = 5 | 114 | 0 / 0 | 3 | 100 (44) | 1 | 17 (17 / 0) |
| P1, L = 10–45 | 114 | 0 / 0 | 3 | 100 (44) | 0 | 17–23 (0–11 / 6–21) |
| P2, L = 2 | 1 (K2, schon vorher) | 0 / 0 | 1 | 0 | 0 | 1 (1 / 0) |
| P2, L = 5 | 114 | 0 / 0 | 3 | 100 (41) | 0 | 17 (17 / 0) |
| P2, L = 10 | 110 | 4 / 0 | 3 | 105 (65) | 0 | 17 (17 / 0) |
| P2, L = 20 | 75 | 39 / 0 | 3 | 113 (93) | 0 | 23 (17 / 6) |
| P2, L = 29 | 23 | 10 / 82 | 2 | 113 (100) | 0 | 29 (17 / 12) |
| P2, L = 31 und 45 | 0 | 0 / 117 | 0 | 107 bzw. 113 (101 bzw. 113) | 0 | 29 bzw. 34 |

Die drei P1-Enthaltungen mit `funk:luecke` (darunter F1) bestehen schon ohne eth0-Lücke. Von den 114 P1-Alarmen war einer (K2) schon empirisch ein Typ-2-Fehlalarm; 113 entstehen erst durch die konstruierte Lücke. In P1 ist es bei jeder Länge dieselbe Menge von 114 Meldungen. LR × Det verhält sich gleich (`zusammenfassung.csv`).

**Vergleich mit der Vorhersage** (`vorhersage_vs_beobachtet.csv`; Abweichungen werden nur berichtet, nichts wird nachgestellt):
- **P1 trifft zu.** IDS1 meldet bei jeder Länge Alarm. Die Begründung der Präregistrierung für L ≥ 31 („die Lücke endet vor `t_dec`“) war ungenau: Die Lücke reicht dann über `t_dec` hinaus. Der Alarm entsteht, weil sie bei `t_dec` erst 5,6 s alt ist, also unter beiden Schwellen liegt.
- **P2 trifft zu für L = 2, 5, 10, 20, 31 und 45.** Vorhergesagt waren 4 % bzw. 36 % `inaktiv`, beobachtet 4 bzw. 39 von 117.
- **P2 weicht ab für L = 29.** Vorhergesagt waren etwa 65 % `inaktiv`. Beobachtet sind 10 `inaktiv` und 82 `eth0_still`, zusammen 92 Enthaltungen. Ursache: Die natürliche eth0-Stille vor der Lücke ergänzt die 29 s oft auf über 30 s, und `eth0_still` steht im Grund vor `a3_pfad`. Das Problem war in Phase 1 qualitativ benannt, aber nicht in die Vorhersage übernommen.
- **Nicht vorhergesagt:** der Verlust der Korrespondenz späterer Meldungen (Befund 4).

**Befunde aus dem Experiment** (berichtigt nach Prüfung Teil A, E.16).
1. **Blinder Fleck.** Eine Lücke über der Meldung (P1) ist für IDS1 bei jeder Länge nicht von gezielter Unterdrückung zu unterscheiden. Es gibt 114 Alarme; kontrafaktisch sind das Fehlalarme Typ 2, weil die Meldung real zugestellt wurde.
   - **Zum Entscheidungszeitpunkt:** Eine kausal-passive Prüfung der 8444-Ströme sieht nur bei L = 2 etwas. Dort endet die Lücke vor `t_dec`, und der nächste Strom ohne SYN ist schon sichtbar. Bei L ≥ 5 ist die Lücke bis `t_dec` aus eth0 allein nicht erkennbar.
   - **Rückblickend:** Die Referenz V2 findet bei L ≥ 5 in 100 von 117 Fällen einen Befund im Fenster, aber nur 44 davon klammern die tatsächliche Lücke. Die übrigen sind P-b-Befunde, deren Klammer nach der eingefrorenen Regel („erstes eth0-Paket danach“) vor der Lücke endet. V2 erkennt also eine Unregelmäßigkeit, verortet sie aber oft zu früh.
   - **Berichtigung:** Die frühere Aussage „V2 erkennt die Lücke in 85–100 %, übersieht sie nie“ war in diesem Sinn zu weit.
2. **Falsche Komponente.** Bei P2 mit 10–29 s nennt IDS1 `pfad:inaktiv` für eine Mitschnittlücke. T3a ist dann „nicht zutreffend“ (L = 20: 39 von 42 Enthaltungen), weil das Client-Log einen funktionierenden Pfad zeigt. Erst ab etwa 30 s nennt IDS1 die richtige Komponente (`eth0_still`, T3a zutreffend 107 von 117 bei L = 31).
3. **Kandidatenbildung am Lückenrand.** Ein in der Lücke liegender Block wird nicht zu „unknown“, er verschwindet. In allen 3 640 Szenarien ändert sich kein fortbestehender Kandidat (Nutzlast, Blockende), und nur einmal entsteht ein neuer (unknown, beim ohnehin alarmierten K2, ohne Wirkung).
4. **Verlust der Korrespondenz späterer Meldungen (Mechanismus nachgewiesen, E.16 A1).** Liegt der Anfang einer Long-Poll-Verbindung in der Lücke, verliert die nächste Meldung, die über diese Verbindung kommt, ihre A3-Korrespondenz. Das gilt, obwohl ihr Block 0,3–28,5 s nach der Lücke vollständig mitgeschnitten ist.
   - **Ursache:** der eingefrorene Generator `lp_zyklus` (`analyse_kern.kr_kandidatenrate`). Er wertet nur Verbindungen mit SYN und Ende aus, und er verankert den Kandidaten am ersten Block, der vom Leerlaufzyklus abweicht.
   - **Umfang:** In Oracle × Det sind 19 verschiedene Meldungen betroffen, in P1 bei L = 5 schon 17. IDS1 meldet in allen diesen Fällen Alarm.
   - **Reichweite:** begrenzt durch die Dauer einer Abfrageverbindung, also ein Abfragezyklus (etwa 31 s) nach dem Lückenende.

**Einordnung (berichtigt, E.16).**
- **FF2.1.** Die Beobachtungsgrundlage lässt sich je Entscheidung nachprüfbar einstufen. In E0 sind 80 % (LR × Det) bzw. 79 % (Oracle × Det) der Entscheidungen „geprüft ohne Befund“. Nicht prüfbar ist vor allem das erste Ereignis eines Runs (Funkfenster vor dem Mitschnitt).
  - IDS1 erkennt nachgewiesene Einschränkungen nur dort, wo sie seine Indikatoren treffen: bei F1, E7 und z007 ja, beim Stopp vor z005 nicht. Mitschnittlücken unter 30 s erkennt es gar nicht oder mit falscher Komponente.
  - Eine Mitschnittlücke wirkt außerdem bis zu einen Abfragezyklus über ihr Ende hinaus, weil die A3-Signaturerkennung angeschnittene Verbindungen verwirft. Auch das bleibt für IDS1 unsichtbar.
  - Rückblickend, mit späteren Paketen und dem Client-Log, ist die Lücke meist als Unregelmäßigkeit der 8444-Ströme erkennbar. Zum Entscheidungszeitpunkt aus eth0 allein ist sie dagegen fast nie erkennbar. Ein Indikator daraus gehört in den Ausblick; die Regeln bleiben unverändert.
- **FF2.2.**
  - Gegenüber Protokoll v2 ändert sich keine Fehlerzahl in den Oracle-Zellen und im Pilot. In den Classifier-Zellen kommt in jeder Variante genau ein Fehler hinzu: der einzige U4-Fall (Referenzartefakt, zeitunsicherer Anker).
  - Neu ist die Sachaussage T1: Beide Systeme treffen dieselbe richtige Aussage, außer bei den zwei Typ-2-Fällen und bei k00004. Neu ist auch, dass genau diese drei Entscheidungen nicht belastbar sind (eingeschränkt oder ungeprüft).
  - IDS1 vermeidet einen Typ-2-Fall (F1) mit zutreffendem, aber nicht ursächlichem Grund und bekommt dafür keinen Mechanismusnutzen gutgeschrieben.
  - Bei erklärter Nichtübertragung (U3) sind Alarm und begründete Enthaltung beide fehlerfrei; der Unterschied liegt in Abdeckung und Grund.
- **FF2.3.** Der Folgeschaden aus Befund 4 entsteht in der IP-Signaturerkennung, nicht in A1 und nicht in der Konsistenzregel. In den Zellen mit A3-Referenz (Klartext-Zustellung) tritt er nicht auf. Er zeigt also, wie ein Beobachtungsverlust über einen Fehler der Signaturerkennung zu einer Fehlentscheidung wird.
- **Grenzen.**
  - E0 ist Entwicklungsdatensatz. E7 ist eine Episode, der Pilot ist explorativ.
  - Echte U4-Fälle (Nichtübertragung ohne nachgewiesene Erklärung) kommen empirisch nicht vor; der einzige U4-Fall in E0 ist das Referenzartefakt k00004. Sonst ist U4 nur kontrafaktisch belegt (Einzelunterdrückung, Messlücke).
  - Die Messlücke modelliert nur zusammenhängende Totallücken, je Szenario eine.
  - V2 prüft nur tcp/8444 und ist nicht kausal; eine Lücke ohne 8444-Verkehr bleibt „ohne Befund“ (P2, L = 2).
  - Zeitliche Kausalität der Entscheidungen selbst: abgesichert durch den Präfixlauf (E.17, 832/832 Entscheidungen mit Daten nur bis `t_dec` gleich).

**Offen.** Der Realversuch Inaktivitätsablauf (Bedingung E-I-B) ist präregistriert, aber nicht aufgenommen. Er braucht Selina am Testbett, die Vorabkontrolle der Nutzlasten (Firmware 29.10.2026) und neue Halt-/Fortsetzungsmarken in `ids/e7.py` sowie die Bedingung in `utils/configs.py`.

**Befehle** (aus `03_IDS/`): `python scripts/ff2s_referenzstatus.py`, `python scripts/ff2s_fallakte.py`, `python scripts/ff2s_wiederverwendung.py`, `python scripts/ff2s_messluecke.py --selbsttest`, dann `python scripts/ff2s_messluecke.py` (80 min, davon B-LONG gut die Hälfte). Tests: `test_ff2s_referenzstatus` 9/9, `test_ff2s_ausgaben` 7/7. Bei jedem Lauf blieben alle geschützten Dateien unverändert (SHA-Schnappschuss). Nicht committet.

### E.16 Prüfung Teil A und Berichtigungen (29.10.2026; `scripts/ff2s_pruefung_a.py`, `output/ff2_staerkung/pruefung_a/`)

**Zweck und Abgrenzung.** Selina hat vier Punkte der Phase 2 zur Nachprüfung gestellt (A1 Nebenwirkungen der Mitschnittlücken, A2 Nenner und Aussagekraft, A3 V2 und kausale Erkennung, A4 Zeitstempelkorrektur).
- Die Prüfung ist reine Diagnose. Sie erzeugt keine neue FF2-Größe und ändert keine Regel, keine Definition und kein eingefrorenes Ergebnis.
- Ihre Ausgaben liegen getrennt unter `pruefung_a/`.
- Vor und nach jedem Lauf werden per SHA-256 verglichen: die geschützten Ausgaben (1 010 Dateien) und alle übrigen Dateien unter `ff2_staerkung` (169).
- Dabei kamen zwei Implementierungsfehler der Phase 2 ans Licht (Berichtigungen 1 und 2). Ihre Wirkung ist vollständig ausgewiesen.
- Der ursprüngliche Ergebnisstand v1.0 ist samt Code unverändert archiviert: `archiv/v1.0_2026-10-29/`, `ARCHIV.json` mit SHA-256 von 22 Ergebnis- und 8 Codedateien.

**Berichtigungen** (auch in `STAND_v1.1.json`):

| Nr. | Art | Inhalt | Wirkung |
|---|---|---|---|
| 1 | Implementierungsberichtigung (schon im Phase-2-Lauf, hier nachgeprüft) | Zuordnung API-Meldung → Client-Antwort: Dieselbe Gleitkommazeit ist in `api_events.csv` und im Client-Log bis 192 ns verschieden dargestellt. Zugeordnet wird die einzige Antwort < 1 µs | nur V4 und T1; E0 je Oracle-Zelle 10, je Classifier-Zelle 11 Entscheidungen; E7 und Pilot keine |
| 2 | Implementierungsberichtigung (neu) | Eigene Meldung des Roots, wenn ein Funkrahmen zwei Meldungen trägt (E0 nur einmal: E-W-B run04, Schließen 0004 und induzierte Erschütterung 0005). Ein Wörterbuch nach Rahmenzeit behielt nur die letzte; Root k00004 wurde gegen 0005 bewertet. Jetzt entscheidet die Referenz der Entscheidung (Oracle: `event_id`, Ziel: `gt_primaer_id`, Folge: `ereignisart`) | k00004 in 5 Classifier-Zellen: R1 nicht übertragen, U4, V4 gleiche Handlung/andere Meldung, T1 falsch, T2 übersehen; je Variante +1 Fehler. Messlücke: 14 Zeilen (R1, U, T2), keine Entscheidung |
| 3 | Robustheit ohne Ergebniswirkung | `stroeme()` bei leerer Eingabe | `referenzstatus_e0.csv` bitgleich (SHA `afde87f5…`) |
| 4 | Infrastruktur ohne Ergebniswirkung | Wegwerftabellen der Kernschritte im lokalen Temp-Ordner statt unter OneDrive (Abbruch `OSError 22` im ersten v1.1-Lauf) | Selbsttest L = 0 19/19 bitgleich |
| 5 | Protokollierung | Der Selbsttest der Messlücke schreibt `manifest_selbsttest.json` und überschreibt das Laufmanifest nicht mehr | – |

**A4 – Zeitstempelzuordnung** (`pruefung_a/zeitstempel/`).
- **Eindeutigkeit.** In E0 und E7 hat jede der 246 API-Meldungen genau eine Client-Antwort im Abstand < 1 µs (höchstens 192 ns). Aufeinanderfolgende Antworten liegen mindestens 1,25 s auseinander, eine Verwechslung naher Antworten ist also ausgeschlossen. Ohne Zuordnung fielen 16 von 246 Meldungen in eine andere Mikrosekunde. Im Pilot sind beide Zeiten dieselbe Darstellung.
- **Die zehn Blöcke.** Für alle zehn (Oracle × Det) führt die Kette Block → Strom → Antwort → API-Meldung (|Δ| ≤ 140 ns) → Funkmeldung auf die Meldung des Roots.
  - **Unabhängige Gegenprobe:** die A3-Referenz `kandidaten_gt.csv`, die Blöcke nur über die Zeit (±0,5 s um den Anker) zuordnet, ohne API. Sie stimmt bei 115 von 117 (Oracle × Det) bzw. 126 von 129 (LR × Det) Paarungen überein.
  - **Abweichungen:** E-S-D run01 0007 (Block +0,98 s) und K2 (+1,12 s) liegen außerhalb der ±0,5 s der A3-Referenz. E-W-B run04 k00004 ist der Doppelrahmen aus Berichtigung 2, und dort ist V4 genauer als die rein zeitliche A3-Referenz.
- **Vorher/nachher** (`zeitstempel_unterschiede.csv`). Ohne die Zuordnung wären 10 bzw. 11 Blöcke „andere Meldung“ und ihre konsistenten Entscheidungen in T1 „falsch“. R1, U, T2 und der Beobachtungsstatus hängen davon nicht ab und ändern sich nicht. Die im ersten Lauf kurz erzeugte, falsche Fassung wurde überschrieben, bevor über sie berichtet wurde; sie ist hier rekonstruiert.
- **Selbsttest L = 0** erneut bestanden: 19/19 in `pruefung_a/selbsttest_l0/` und 19/19 im v1.1-Lauf der Messlücke.
- **Unverändert:** die eingefrorenen IDS0/IDS1-Entscheidungen (alle Manifest-Hashes gleich) und die Präregistrierung (SHA `235ec4e4…`).

**A1 – Nebenwirkungen der Mitschnittlücken** (`pruefung_a/nebenwirkungen/`).
- **Was die 597 Zeilen sind.** Kombinationen aus Zelle, Szenario (Ziel-Root, L, P) und betroffener *anderer* Entscheidung; Duplikate gibt es keine.

  | | Zeilen | Szenarien mit Nebenwirkung | verschiedene betroffene Entscheidungen |
  |---|---|---|---|
  | Oracle × Det | 260 | 260 | 40 |
  | LR × Det | 337 | 324 | 57 |

  Die Aussage im ersten Bericht, in Oracle × Det wechselten „80 Entscheidungen“ (P1) von konsistent zu Alarm, ist zu berichtigen: Es sind 80 Kombinationen. Betroffen sind in P1 23 verschiedene Meldungen, davon 19 über den Verbindungsanfang (siehe unten).
- **Repräsentativer Fall auf Paketebene** (E-W-D run01, Lücke 2 s, P1 um Root 0015, Öffnen; betroffen ist 0016, Schließen).
  1. Die Lücke [Root − 1 s; Root + 1 s) entfernt den Antwortblock von 0015 und dessen FIN/RST (Strom 34, −0,09 bis −0,04 s).
  2. Sie entfernt außerdem SYN, Handshake und Anfrage der nächsten Abfrageverbindung (Strom 35, +0,12 bis +0,14 s).
  3. Der Block von 0016 liegt in Strom 35 bei +29,43 s, also 28 s nach der Lücke, und ist vollständig mitgeschnitten.
  4. **Generatorebene:** Original hat Strom 35 SYN und Ende, Blockfolge `4226|1551 > 781|1457 > neu 1006|31`. Sie weicht am dritten Block vom Leerlaufzyklus `… > 787|31` ab, daraus entsteht der Kandidat bei +29,43 s mit 1006 B (window_close). Mit Lücke fehlt der SYN; `lp_zyklus` nimmt nur Verbindungen mit `mit_syn & mit_ende` (`analyse_kern.py`, `kr_kandidatenrate`), also gibt es keinen Kandidaten.
  5. **Entscheidungsebene:** Root 0016 hat keinen Eintrag im Paarungsfenster; IDS0 und IDS1 melden Alarm (`a3_pfad` aktiv, `eth0_still` falsch).
- **Diagnoseeingriffe.** Belegt ist der Mechanismus, nicht nur vermutet.

  | Eingriff | Oracle × Det | LR × Det |
  |---|---|---|
  | (i) Lücke, aber alle Pakete der Verbindung des betroffenen Blocks bleiben erhalten | ursprüngliche Entscheidung in 260/260 Fällen zurück | 336/336 (eine Zeile ohne gepaarten Block, siehe unten) |
  | (ii) keine Lücke, nur der Anfang dieser Verbindung (Pakete vor dem Block, die in der Lücke lagen) wird entfernt | reproduziert die Entscheidung mit Lücke in 146/146 Verbindungsanfangsfällen | 188/188 |
  | (iii) keine Lücke, **nur der SYN des Clients** dieser Verbindung wird entfernt | reproduziert sie ebenfalls, 146/146 | 188/188 |
  | (vorab) Lücke, aber SYN/FIN/RST auf tcp/8444 bleiben erhalten | stellt **keinen** Fall wieder her (0/145) | 0/187 |

  Warum der Vorab-Eingriff nichts wiederherstellt: Dann fehlt der erste Block der Verbindung (TLS-Handshake und Anfrage), die Blockfolge beginnt mit `leer 2|74|74`, und der Kandidat wird am leeren Block bei +0,12 s verankert statt bei +29,43 s. Es gibt also zwei Wege, beide durch den Verlust des Verbindungsanfangs: Der fehlende SYN schließt die Verbindung aus, der fehlende erste Block verschiebt den Anker. Diese Vorab-Diagnose stand in der ersten Fassung dieses Abschnitts nicht und hat die Aussage „wahrscheinlich der SYN“ zunächst *nicht* bestätigt. Erst (i)–(iii) belegen den Mechanismus.
- **Zwei Klassen von Nebenwirkungen** (Oracle × Det):
  - **„Eigener Block in der Lücke“:** 114 Zeilen, 38 Entscheidungen. Eine lange Lücke überdeckt eine weitere Meldung direkt (P2 frühere, P1 bei L ≥ 10 spätere). Ein naheliegender Effekt der Lückenlänge, kein eigener Mechanismus.
  - **„Verbindungsanfang in der Lücke“:** 146 Zeilen, 19 Entscheidungen. Die betroffene Meldung liegt 0,3–28,5 s *nach* dem Lückenende. Begrenzt ist das durch die Dauer einer Abfrageverbindung, also höchstens etwa einen Abfragezyklus (31,3 s) nach dem Lückenende. Bei langen Lücken kann ein weiterer Zyklus betroffen sein, wenn auch der nächste Verbindungsanfang in der Lücke liegt.
- **Weitere Fälle.** Eine Zeile in LR × Det (E-M-B run04 k00005, L = 45, P1) hatte schon vorher keinen gepaarten Block. Dort ändert sich nur der IDS1-Grund (Alarm → `pfad:eth0_still`), weil die Lücke bis an `t_dec` reicht.
- **Implementierungsartefakt ausgeschlossen.**
  - Der Selbsttest L = 0 ist bitgleich.
  - Eingriff (i) stellt jede Kandidaten-Nebenwirkung wieder her, und (iii) erzeugt sie ohne jede Lücke allein durch das Fehlen eines SYN.
  - Das Verhalten steht im eingefrorenen Generatorcode, nicht in der neuen Auswertung.
  - Nur die Oracle-A3-Zellen (Klartext-Zustellung) sind davon unberührt; dort gibt es keine Kandidatenbildung.
- **Erkenntnisgewinn.**
  - FF2.1: Eine Beobachtungslücke wirkt über ihr Ende hinaus, für IDS1 unsichtbar.
  - FF2.2: Die Folge sind Fehlalarme Typ 2 bei Meldungen, deren eigener Verkehr vollständig beobachtet ist; Belastbarkeit muss deshalb die Verbindung einschließen, nicht nur das Fenster.
  - FF2.3: Der Fehler entsteht in der IP-Signaturerkennung (Kandidatenbildung). Er ist ein Beispiel für einen Rekonstruktionsfehler, der erst durch eine Beobachtungseinschränkung ausgelöst wird.

**A2 – Zähler, Nenner, Aussagekraft.**
- **Nenner.** Oracle × Det: die 117 Alert-Roots (Zielmeldungen mit sicherem Anker) aus 18 Runs, 4–10 je Run. LR × Det: 143 Entscheidungen aus 19 Runs, mit B-LONG.
- **Wiederverwendung.** Jede Meldung geht in alle 14 Konfigurationen (7 L × 2 P) ein. 3 640 = (117 + 143) × 14 Zeilen beruhen auf 2 030 verschiedenen konstruierten Lücken, weil Oracle- und LR-Zelle dieselben Roots teilen. Es gibt keine 3 640 unabhängigen Experimente.
- **„114 von 117 Fehlalarme Typ 2“.**
  - **Zähler:** IDS1-Alarme in Oracle × Det bei Lücke über der Meldung (P1), bei jeder Länge 2–45 s dieselben 114 Meldungen.
  - **Nenner:** 117 Meldungen.
  - **Zusammensetzung:** 113 entstehen erst durch die Lücke, 1 (K2) war schon empirisch Typ 2. 3 Enthaltungen kommen vom schon vorher gesetzten Funkindikator.
  - „Typ 2“ heißt hier: kontrafaktisch, weil die Meldung real zugestellt wurde (U1). Es ist keine beobachtete Fehlalarmrate.
  - Für IDS0 sind es 117 Alarme, 115 neu.
- **Deterministisch vs. empirisch.**
  - Die Lückenszenarien sind deterministisch: gleiche Eingabe, gleiches Ergebnis, kein Zufall. Ihre Anteile beschreiben, bei wie vielen der 117 realen Meldungen eine solche Lücke zu einem Ausgang *führen würde*.
  - Empirisch daran ist nur der Hintergrund jeder Meldung (Abfragetakt, Lage im Zyklus, Folgeereignisse). Er erklärt die Streuung, etwa bei P2 L = 20 (`inaktiv` je nach SYN-Lage).
  - Meldungen desselben Runs teilen diesen Hintergrund und sind nicht unabhängig.
  - Empirische Beobachtungen im engen Sinn sind nur der Selbsttest (L = 0) und die realen Entscheidungen in E0, E7 und Pilot.
- **Darstellung (Empfehlung).**
  1. Eine Tabelle: die Ergebnistabelle in E.15, Anzahlen von 117, P1 in einer Zeile zusammengefasst, weil sie von L nicht abhängt.
  2. Höchstens eine Abbildung: P2, IDS1-Ausgang über L als gestapelte Balken, mit der Vorhersage als Marke.
  3. Ein Satz zu LR × Det.
  4. Ein Absatz zum Mechanismus der Folgeschäden mit dem Paketbeispiel.
  - Keine Prozentangaben über 3 640 Szenarien, keine Konfidenzintervalle, kein Vergleich mit empirischen Fehlalarmraten.

**A3 – V2 rückblickend, kausal-passiv und IDS1** (`pruefung_a/kausal/v2_kausal_oraclexdetektor.csv`). Drei Ebenen werden getrennt:
1. **Der Eingriff.** Die Lücke ist bekannt und liegt in jedem Szenario vor (117/117). Ob sie die Entscheidung berühren kann, hängt von P und L ab.
2. **Rückblickende Erkennbarkeit durch V2.** So ist V2 präregistriert: ganze Stromlebensdauer, Pakete nach `t_dec` und das Client-Log (P-c). V2 meldet in P1 bei L ≥ 5 100 von 117 „nachgewiesen“, aber nur 44 Klammern treffen die tatsächliche Lücke. Die übrigen sind P-b-Befunde mit der eingefrorenen Klammer „erstes eth0-Paket danach“, die vor der Lücke endet, wenn anderer Verkehr folgt. In P2 beruhen bis zu 75 von 117 Befunden allein auf dem Client-Log (P-c), das einem passiven IDS nicht zur Verfügung steht.
3. **Kausal-passive Erkennbarkeit bei `t_dec`.** Diagnosevariante: nur eth0-Pakete ≤ `t_dec`, kein Client-Log, also nur P-a und P-b. Nachweisbar nur bei P1 L = 2 (117/117, 115 treffen die Lücke), sonst 0–1 von 117.

**IDS1 selbst** reagiert bei P1 nie, bei P2 ab L = 10 mit falscher Komponente und ab L = 29 mit `eth0_still`.

**Berichtigte Lesart:** Die frühere Aussage, V2 erkenne die Lücke „in 85–100 %“ und Mitschnittlücken seien „aus den 8444-Strömen passiv nachweisbar“, vermischte Ebene 2 mit Ebene 3.
- Richtig ist: Rückblickend ist eine Unregelmäßigkeit fast immer erkennbar, teils nur über das Client-Log und teils zu früh verortet.
- Zum Entscheidungszeitpunkt ist sie aus eth0 allein fast nie erkennbar.

Die eingefrorenen Definitionen bleiben, wie sie sind: V2 ist als nicht kausale Referenz festgelegt. Die Präzisierung betrifft nur die Interpretation.

**Sicherung.** Der vollständige Stand wird mit `python scripts/ff2s_sicherung.py --stand v1.1` in `output/ff2_staerkung/STAND_v1.1.json` festgehalten. Darin stehen Git-HEAD, Python- und Bibliotheksversionen, SHA-256 aller beteiligten Code-, Bezugs- und Ergebnisdateien, das Archiv v1.0 und die Berichtigungen; ein bestehender Stand wird nie überschrieben. Tests: `test_ff2s_referenzstatus` 10/10 (neu: gemeinsamer Rahmen), `test_ff2s_ausgaben` 9/9 (neu: Eingriffe, Zeitstempel, Selbsttest). Nicht committet.

### E.17 Zeitliche Kausalität der FF2-Evaluation (29.10.2026; `scripts/ff2s_praefix.py`, `output/ff2_staerkung/pruefung_kausal/`)

**Frage.** Nutzt die Offline-Auswertung Information, die bei `t_dec` noch nicht vorlag? Anlass ist, dass `lp_zyklus` Kandidaten nur aus Verbindungen mit SYN *und* Ende bildet (`analyse_kern.py:3482`, `mit_syn & mit_ende`). Die Prüfung ist reine Diagnose; Regeln, Schwellen, Tabellen, Definitionen und eingefrorene Ergebnisse bleiben unverändert.

**Analytische Prüfung des Verarbeitungspfads.**

| Schritt | Spätere Information? | Ergebnis |
|---|---|---|
| tshark-Extraktion | nein (kein Zwei-Durchgangs-Modus; Wiederholungen aus früheren Paketen) | – |
| U1 Einordnen | nein, je Paket | – |
| E2 Blockbildung | Blockende erst nach der Blockpause (0,237 s) | abgedeckt durch `entscheidbar_ns = bis_ns + Blockpause` |
| `angeschnitten`, `im_sonderintervall`, `sonderintervall` | ja (Gültigkeitsfenster, Referenzen) | nur Kennzeichnung; weder `lp_zyklus` noch `entscheider`/`zustand` nutzen sie |
| `lp_zyklus` Verbindungsende | **formal ja** | in allen 585 Kandidaten (E0 314, E7 261, Pilot 10) liegt das erste FIN/RST im Ankerblock, 0,238 s **vor** `entscheidbar_ns`; Anker nie vorletzter Block, kein Leerlauf-Präfix |
| Paarung in Root-Reihenfolge | nur, wenn `t_dec` > Root + 4,6 s | in 1 120 Entscheidungen nie |
| Indikatoren (`zustand.at`) | nein, nur Pakete ≤ t | – |
| A1 | nein | Replay Streaming gegen Offline (`problem_b/live/replay_vergleich.json`): 43 Entwicklungsruns, 457 Kandidaten, 339 Roots, 0 Abweichungen; in E7 Entscheidung genau 4,6 s nach dem Kandidaten (90/90) |
| Referenzen (R1, V1–V4, Client-Log, `ref_*`) | ja, absichtlich | nur Bewertung |

**Präfixlauf (unabhängige Bestätigung).** Für jede eindeutige Root aus E0 (6 Detektorzellen), E7 und Pilot werden eth0 und Zigbee bei ihrem `t_dec` abgeschnitten. Danach laufen erneut:
- der A3-Neuaufbau mit den eingefrorenen Funktionen (E0: Bezug und Tabelle der Testfalte, für `*_insample` die finale Tabelle; E7 und Pilot: Holdout-Pfad wie `eval_holdout.lade/werte_aus` bzw. `pilot_e1.py`);
- `Zustand` aus den abgeschnittenen Daten;
- `entscheide` für die Roots der Zelle.

Die A1-Roots kommen unverändert aus den eingefrorenen Tabellen.

| Prüfung | Ergebnis |
|---|---|
| Selbsttest volle Länge (Kandidaten und alle Entscheidungen bitgleich) | 21/21 Runs (584 Kandidaten in Runs mit Entscheidungen, 1 333 Entscheidungszeilen) |
| Entscheidungen mit Präfix bis `t_dec` gleich (IDS0, IDS0_naiv, IDS1, Grund, gepaarter Kandidat, Meldungsart, `t_dec`, `a3_pfad`, `eth0_still`, `a1_funk`) | **832/832**, 168/168 eindeutige Roots (E0 154, E7 8, Pilot 6) |
| Kandidaten bis `t_dec` entscheidbar: fehlend, neu, geändert | 0 / 0 / 0 |
| Schnittartefakt | 2 E7-Blöcke der Fehlerschleife (1630 B), deren Blockpause am Schnitt noch lief (entscheidbar 0,06 und 0,15 s danach). Sie sind identisch mit den eingefrorenen Kandidaten, liegen 3 s außerhalb des Fensters ihrer Root und sind ohne Wirkung. Im ersten Probelauf hatte der einseitige Vergleich sie als „neu“ gezählt; der Vergleich ist jetzt symmetrisch. |
| Reproduzierbarkeit | Lauf 1 = Lauf 2, alle vier Ergebnisdateien hashgleich (`reproduzierbarkeit.csv`) |
| Geschützte Ausgaben | 1 010 Dateien unverändert, Laufzeit 430 s je Lauf |

**Bewertung: unproblematisch.**
- Die bisherigen Entscheidungen aus E0, E7 und Pilot sind mit genau den bis `t_dec` vorliegenden Paketen reproduzierbar, im Ergebnis und im Zeitpunkt.
- Zukunftsinformation ist nicht nachgewiesen. Der Präfixlauf bestätigt die analytische Prüfung.

**Weiter geltende Einschränkungen.**
1. Die Vollständigkeitsbedingung von `lp_zyklus` hält nur unter dem beobachteten Verbindungsmuster: Der Client schließt im Ereignisblock. Bleibt eine Verbindung nach dem Ereignisblock offen (angehaltener Client, Keep-alive, geänderte API), gibt es bei `t_dec` keinen Kandidaten. Rückblickend entstünde er.
2. Die A1-Kausalität ist per Replay für die 43 Entwicklungsruns belegt. Für E7 und den Pilot läuft derselbe Code offline; die Entscheidungszeit ist dort genau 4,6 s, ein eigener Replay fehlt.
3. Die Offline-Auswertung bleibt eine Auswertung mit eingefrorenen, an anderen Runs gelernten Komponenten. Kausal heißt hier: zeitlich ausführbar, nicht unabhängig vom Entwicklungsdatensatz.

**Formulierung für die Arbeit (Vorschlag).** „Die Konsistenzentscheidungen wurden offline mit eingefrorenen Komponenten berechnet. Eine Kontrollauswertung, die für jede Entscheidung nur die bis zum Entscheidungszeitpunkt aufgezeichneten Pakete verwendet, reproduziert alle 832 Entscheidungen der Detektorzellen (168 Ereignisse) unverändert; für die Funkseite belegt ein Replay des fortlaufenden Trackers die Übereinstimmung mit der Offline-Auswertung. Die IP-Signaturerkennung setzt dabei voraus, dass die Abfrageverbindung mit dem Ereignisblock endet; das war in allen Aufnahmen der Fall.“

**Folgerung für den geplanten SIGSTOP-Versuch** (in Nachtrag 1.1 festzulegen):
- Im Halt bleibt die Verbindung nach dem Ereignisblock offen, bis SIGCONT kommt oder der Server sie schließt.
- **Primäres IDS-Ergebnis ist deshalb das Präfixergebnis bei `t_dec`.** Das entspricht der Festlegung der Einleitung („ausschließlich auf den bis zum jeweiligen Entscheidungszeitpunkt verfügbaren Beobachtungen“).
- Ein nur in der Gesamtauswertung entstehendes „konsistent“ wird als „rückblickend konsistent, Verbindungsende nach `t_dec`“ ausgewiesen, mit dem Zeitpunkt, zu dem der Kandidat vollständig war. Es wird nie als Echtzeitentscheidung dargestellt.
- **Vermutung, im Probelauf zu prüfen:**
  - Schließt erst der Client nach SIGCONT, meldet das IDS in Echtzeit Alarm.
  - Schließt der Server die Verbindung vorher, entsteht der Kandidat zu diesem Zeitpunkt. Die Bedingung „Verbindungsende“ wirkt dann wie eine indirekte Empfangsquittung.

### E.18 Halt-Probelauf: Nachtrag 1.1, Vorbereitung und Anleitung (29.10.2026; explorativ, noch nicht aufgenommen)

**Nachtrag 1.1.** `output/ff2_staerkung/nachtrag_1_1.json`, SHA-256 `c21f90ab232c3f24297dd36ea912df8aaf67fb70bec6e0c4a9fb6ea2324ac9db` (`nachtrag_1_1.sha256`, 29.10.2026 18:52), festgelegt vor jeder Probe- oder Evaluationsaufnahme. Er ändert nur den Ablauf des Realversuchs und legt Folgendes fest:
- **Primär** gilt das IDS-Ergebnis aus den bis `t_dec` verfügbaren Daten (Präfixverfahren, E.17). Ein erst in der Gesamtauswertung entstehendes Ergebnis wird als „rückblickend“ mit dem Zeitpunkt ausgewiesen, ab dem der Kandidat vollständig war.
- **Marken:** `client_halt` = Halt, `client_continue` = Fortsetzung. Das klärt die Unschärfe in 1.0, wo die Fortsetzung unter „Neustart“ stand; maßgeblich ist die R1-Regel, nach der Haltmarken die Abdeckung (a) nicht unterbrechen.
- **Zustellkette** je Meldung: IP-Übertragung, Kernel-ACK, Verbindungsende (wer), Eintrag im Client-Log. Nachlieferungen nach mehr als 60 s werden beschrieben, R1 bleibt eingefroren.
- **Erwartungen** für E1 und E2 mit beiden zulässigen Ausgängen, dazu Go/No-Go G1–G5 mit Zweigen.
- **Abgrenzung:** keine Regel, Schwelle, Tabelle oder Definition geändert; der Probelauf ist nie Evaluationsergebnis.

**Kritische Prüfung vor der Umsetzung.**
- **Situation 1 (Übertragung im Halt).** Der Halt kommt 3 s nach Beginn einer Abfrage. Nach 1 s läge er im Normalzyklus womöglich *vor* der Long-Poll-Anfrage, denn der Block `781|1457` kommt erst etwa 1,04 s nach dem SYN. E1 bei +8 s findet damit sicher die offene Abfrage, die noch etwa 27 s läuft.
- **Situation 2 (Pufferung).** Nach der Antwort auf E1 (bzw. spätestens nach dem 30-s-Ablauf) ist keine Abfrage mehr offen. E2 bei +45 s trifft also sicher den gewünschten Zustand.
- **Interpretierbar sind beide Ausgänge:**
  - Für E1 entscheidet, wer die Verbindung im Halt beendet. Der Server: Kandidat in Echtzeit. Der Client erst nach SIGCONT: Echtzeitalarm, nur rückblickend konsistent.
  - Für E2: Nachlieferung (U2) oder keine (Pufferung widerlegt).
- **Grenzen:** je Mechanismus n = 1, explorativ; Firmware möglicherweise 10.36; Bewegungsmelder-Sperre (~180 s) im Ablauf berücksichtigt.

**Prozessstruktur (aus dem Code).**
- `e7_client_start` startet den Client mit `setsid bash -c …` in einer eigenen Prozessgruppe (PGID = `client.pid`). Dazu gehören: Wrapper-bash, `start_longpoll.sh`, die Befehlssubstitution mit `curl` (hält die offene Abfrage, ohne Zeitgrenze), die Protokollschleife sowie `python3` und `tee` je Antwort.
- `kill -STOP/-CONT -- -PGID` wirkt auf alle diese Prozesse.
- `curl` liest nach SIGCONT die im Kernel gepufferte Antwort zu Ende. `set -e` greift nur bei einem Transportfehler.
- `start_longpoll.sh` bleibt unverändert.

**Neue und geänderte Dateien.**

| Datei | Zweck |
|---|---|
| `scripts/pi/e7_lib.sh` (ergänzt) | `e7_client_pgid`, `e7_gruppe`, `e7_alle_gestoppt`, `e7_keiner_gestoppt`, `e7_verbindungen`, `e7_monitor_start/stop` (je Sekunde Prozesszustände und `ss`-Zustände in `monitor.log`), `e7_warte_auf_antwort`, `e7_client_halt`, `e7_client_weiter` |
| `scripts/pi/capture_halt_probe.sh` | Trockenlauf (`--trocken`, ohne Sensoren und Zigbee) und Probelauf (`--probe`). Rohdaten unter `02_BL_events/dataset/attacks/A3-HALT-{TROCKEN,PROBE}/runNN/`, nie überschrieben. Zeitleiste, Labels, Momentaufnahmen, Kurzprüfung. Bei Abbruch setzt `cleanup()` einen gestoppten Client fort und beendet ihn sowie die Mitschnitte. |
| `scripts/pi/halt_notfall.sh` | Notfall: fortsetzen, beenden, Restprozesse und Mitschnitte anzeigen |
| `scripts/ff2s_haltprobe.py` | Auswertung (`--trocken`, `--probe`, `--selbsttest-pilot`) mit denselben Pipeline-Funktionen wie `pilot_e1.py`. Primär Präfix, zusätzlich rückblickend, Referenzstatus, Zustellkette, Kontrollnutzlasten, Technik, Go/No-Go wörtlich nach Nachtrag 1.1 (nicht vorgesehene Kombinationen: `nicht_geregelt`). Ausgaben unter `output/ff2_staerkung/real/`. |
| `tests/test_ff2s_haltprobe.py` | Monitorauswertung, Go/No-Go-Zweige, Nachtrag-SHA, Pilot-Selbsttest (5/5) |

**Selbsttest der Auswertung am Pilot** (`real/selbsttest_pilot/run01/`):
- Kandidaten und alle 24 Entscheidungen bitgleich zu `pilot_e1`, Präfix = Gesamtauswertung (24/24).
- Referenzstatus gleich `empirisch/referenzstatus_pilot.csv` (0 Abweichungen).
- Zustellkette plausibel: Daten der Zentrale, Kernel-ACK nach etwa 40 ms, der Client schließt, Eintrag im Log nach 110–170 ms; Rückstellungen als `1835` (+781) erkannt.

**Trockenlauf.** Er läuft nur auf dem Pi und ist Pflicht vor dem Probelauf (das Skript verweigert `--probe` ohne Trockenlauf). Auf dem Entwicklungsrechner war er nicht ausführbar (kein `setsid`/`ss`/Pi-Prozessbaum); geprüft sind hier nur die Shell-Syntax und die Auswertelogik.

**Anleitung (Pi).**
1. **Vorher:**
   - Firmware in der App ablesen.
   - Die drei Skripte nach `03_IDS/scripts/pi/` auf den Pi kopieren.
   - `bash 03_IDS/scripts/pi/pi_iststand.sh` ausführen.
   - `pgrep -af start_longpoll` und `ss -tn state established '( dport = :8444 )'` müssen leer sein.
   - Fenster geschlossen, niemand im Bereich des Bewegungsmelders, Sniffer eingesteckt.
2. **Trockenlauf:** `bash 03_IDS/scripts/pi/capture_halt_probe.sh --trocken 1`
   - Firmware eingeben, mit `j` bestätigen, etwa 5 min nichts tun.
   - Erwartete Ausgaben: „OK: alle Prozesse der Gruppe gestoppt (Zustand T)“, „OK: Client fortgesetzt“ und am Ende „TECHNISCH BESTANDEN“.
3. **Probelauf** (nur nach bestandenem Trockenlauf): `bash 03_IDS/scripts/pi/capture_halt_probe.sh --probe 1`, Dauer etwa 15–20 min. Jede Aktion erst auf Ansage, danach sofort ENTER. Ansagen in dieser Reihenfolge:
   1. Bewegung (gehen);
   2. Fenster öffnen, 60 s warten, Fenster schließen;
   3. Wartezeit (nichts tun);
   4. HALT;
   5. E1: Bewegung (Countdown);
   6. E2: am Fenster klopfen (Countdown);
   7. Fortsetzung (automatisch);
   8. Fenster öffnen, 60 s warten, Fenster schließen;
   9. Nachlauf.

   Zwischen den Ansagen keine Sensoren berühren und nicht in den Bereich des Bewegungsmelders gehen.
4. **Halt prüfen** (optional, zweites Terminal): `ps -eo pid,pgid,stat,comm | awk -v g=$(cat <RUN_DIR>/client.pid) '$2==g'` zeigt im Halt nur `T`, danach `S`/`R`.
5. **Abbruch und Wiederherstellung:**
   - Strg+C setzt automatisch fort und beendet.
   - Ist das Terminal verloren: `bash 03_IDS/scripts/pi/halt_notfall.sh <RUN_DIR>`.
   - Danach müssen leer sein: `pgrep -af start_longpoll`, gestoppte Prozesse und `pgrep -af tshark`.
   - Ein normaler Client wird nur wie bisher gestartet, wenn er gebraucht wird.
6. **Für die Auswertung:**
   - Den ganzen Run-Ordner `02_BL_events/dataset/attacks/A3-HALT-…/run01/` an dieselbe Stelle des Entwicklungsrechners kopieren: pcaps, `labels.csv`, `e7_timeline.csv`, `longpoll_events.jsonl`, `longpoll_prozess.log`, `monitor.log`, `momentaufnahmen.txt`, `kurzpruefung.txt`, `client.pid`. Dazu die `pi_iststand`-Ausgabe.
   - Auswertung aus `03_IDS/`: `python scripts/ff2s_haltprobe.py --trocken` bzw. `--probe`. Ergebnis und Zweig in `real/…/go_nogo.csv`.

### E.19 E7 Lauf 2: Abonnementverfall (Bedingung `E-V-B`, run03; Aufnahme 29.10.2026; Auswertung 01.11.2026, `scripts/run_e7.py --runs run03 --aus output/e7/E-V-B_run03`)

**Gültigkeit [V, E].** Readiness 13/13. Client gestartet 28.10. 09:10:39 (Subscription ID im Prozesslog), Aufnahme 29.10. ab 09:09:34 UTC. Erste Fehlerantwort −32001 **24 h + 1,3 s** nach dem Subscribe (H7-a); 308 Fehlerantworten im 1,33-s-Takt bis zum Stopp (SIGTERM, `CLIENT_EXIT code=143`), 0 Parse-Fehler; Erneuerung mit Subscription ID bestätigt. Phasen gültig 867,2 s, verfallen 389,0 s (Protokollabweichung 60/70 s Wartezeit, festgelegt 26.10.), gestoppt 7,1 s, erneuert 184,5 s. Eine Counter-Lücke des Bewegungsmelders in der gültigen Phase (09:15:55–09:17:24, kein Ziel in 60 s), keine in der Verfallsphase.

**Nachgetragene Labels [V].** Das Klopfen für `shock` (09:27:48,8) löste den Fensterkontakt mit aus: OPEN 09:27:50,7 und CLOSED 09:27:52,2 im Zigbee-Verkehr ohne Tastendruck. Ohne diese Labels bricht der Selbsttest des Holdout-Pfads ab (`eval_holdout.pruefe_label_zigbee`: 10 Zielereignisse, 8 Labels). Die beiden Kontaktwechsel wurden am 01.11.2026 in `labels.csv` nachgetragen (trial 3, Zeit = Zigbee-Frame, Spalte `notes`); Rohdaten und Archivkopie (`03_IDS/aufnahmen/E-V-B/run03`) sind unverändert. Die beiden Ereignisse sind R1-Follow-ups des Klopfens (1,9 s und 3,4 s danach) und erzeugen keinen eigenen A1-Root; sie erscheinen in der Referenzbilanz (verfallen: 6 Ziele, 4 mit Alert), nicht in K-1. Aufnahmeplan-Konsequenz für E1: beim Klopfen das Fenster nicht bewegen.

**Entscheidungen (LR × Detektor, `e7_entscheidungen.csv`, 76 Zeilen = 4 Zellen × 19 Roots) [V].** gültig k00001 Öffnen, k00004 Schließen: konsistent/richtig in allen Varianten. verfallen k00007 Öffnen, k00010 Schließen, k00013 Erschütterung (A1-Klasse `window_close`, Klassenkonflikt `unknown`), k00017 Bewegung: IDS0 Alarm/begründet 4/4, IDS0_naiv konsistent/übersehen 4/4 (1630-B-Fehlerantwortblöcke), IDS1 nicht_entscheidbar `pfad:fehlerschleife` 4/4; alle `log_verlaesslich`, kein Phasenrand → **K-1 4/4 streng belegt**. Zusätzlich k00016 (Rückstellung mit A1-Alert `shock` im Verfall): IDS0 Alarm `unbegruendet_a1_fehlalarm_rueckstellung`, IDS1 Enthaltung (in v2: Fehlalarm Typ 1 bzw. n. e. bei A1-Fehlalarm). erneuert k00019 Öffnen, k00022 Schließen: konsistent/richtig. Oracle-A1-Zellen zählen 6 Verfallsziele (inkl. der beiden nachgetragenen): IDS0 6/6 Alarm, IDS1 6/6 Enthaltung.

**Indikatorlatenzen [V].** Verfall → `fehlerschleife` 3,0 s; Stopp (7,1 s) → `inaktiv` nicht erreicht (40-s-Regel); Erneuerung → `aktiv` 1,5 s. Hypothesen 103/114 Ausgänge und 100/114 Bewertungen wie erwartet; Abweichungen nur in den Oracle-A3-Zellen (IDS0_naiv ohne Klartexteintrag alarmiert statt zu übersehen, dasselbe Tabellenartefakt wie in E.8) und am Root k00016 (Hypothesentabelle kennt keinen A1-Fehlalarm im Verfall). Nachlieferung: eine `potenziell_nachgeliefert`-Zeile (k00013, +233,6 s) ist wie in run01 ein falsch-positiver Hinweis (induzierte Erschütterung der erneuerten Phase).

**Gemeinsamer Stand beider Läufe.** Nichtzustellungen 8 (run01 4, run03 4), alle vom tabellenbasierten Abgleich (IDS0) benannt, vom naiven Abgleich alle übersehen, von IDS1 alle als Enthaltung mit Pfadbegründung ausgegeben; K-1 streng belegt 6 von 8 (run01 2 streng, 1 Rand, 1 unbelegt; run03 4 streng). Verfall-Latenz 3,0 s in beiden Läufen und in B-LONG. Die FF2.2-/FF2.3-/G1-Skripte lesen seit 01.11.2026 alle Ordner `output/e7/E-V-B*` (`ff22_e7_zaehlungen.csv` Spalte `laeufe`, `tab_ff22_e7.tex` mit Spalte „Lauf“). Reproduktion: run01 mit den eingefrorenen `*_erneuert`-Logs (Git 9e621c5, CRLF) byteidentisch; `run_e7.py --runs run01` führt in `e7_fehlerbilanz.csv` die Meldungen aller geladenen Runs mit, deshalb bleibt `output/e7/E-V-B/` der Stand vom 22.10.

### E.20 E1 Client-Stopp (Bedingung `E-C-B`; vorbereitet 01.11.2026, Aufnahme und Auswertung 02.11.2026; `scripts/pi/capture_e1.sh`, `scripts/run_e1.py`, `docs/e1_hypothesen.csv`, Ausgaben `../output/e1/E-C-B/`, Tests `tests/test_e1.py`)

**Vorbereitung.** Bedingung `E-C-B` in `utils/configs.py` (`E1_BEDINGUNGEN`, `FF2_BEDINGUNGEN`; wie E7 nur Stufen 0–3, Zigbee-Referenz, aus allen FF1-Auswertungen ausgeschlossen). Ablauf nach `AUFNAHMEPLAN_E1_E7.md` Abschnitt 1 (Durchführungstabelle dort): Client ≥ 5 min vorher mit `e7_start_client.sh <RUN> E-C-B`, Aufnahme mit `capture_e1.sh <RUN> TERM|KILL` (Vorlauf 60 s; Fenster vor dem Stopp; Stopp; nach 15 s Öffnen, nach 60 s Schließen, nach 60 s Erschütterung; Stopp ≥ 300 s; Neustart mit neuer Subscription; Fenster nach dem Neustart; Nachlauf 60 s). Hypothesen H1-a bis H1-c je Phase in `e1_hypothesen.csv` (vor der Aufnahme eingefroren). Auswertung `run_e1.py`: Readiness (Stopp bestätigt, Neustart mit Subscription ID, Stoppdauer ≥ 240 s, keine Fehlerantwort vor dem Stopp, keine Counter-Lücke in der Stoppphase, Ereignisse in der Stoppphase), Phasen `vor_stopp` / `gestoppt` / `nach_neustart`, dieselben Zellen und Varianten wie E0/E7, `e1_stopp_signatur.csv` (letzter SYN vor dem Stopp, FIN/RST nach TERM bzw. KILL für H1-d, Latenz bis `a3_pfad = inaktiv`, Sendungen des Controllers in die geschlossene Verbindung), `e1_enthaltung.csv` (K-1 mit dem bestätigten Stopp als Beleg). FF2.2/FF2.3/G1 lesen `output/e1/E-C-B*` automatisch (`ff22_e1_*`, `ff23_e1_*`, `g1_e1_*`, `tab_ff22_e1.tex`). Mechanik am 01.11.2026 in einer Kopie mit umbenannten E7-Daten durchgespielt (48/48 Hypothesenzeilen), kein Ergebnis.

**Erwartung (vor der Aufnahme).** Je Lauf 3 Ziele in der Stoppphase: IDS0 Alarm (fehlende Korrespondenz, Pfad gestoppt), IDS0_naiv Alarm, IDS1 Alarm innerhalb der 40-s-Latenz nach dem letzten SYN und danach Enthaltung `pfad:inaktiv`; vor dem Stopp und nach dem Neustart konsistent.

**Aufnahme (02.11.2026, Pi, Konfiguration B).** Drei Läufe: run01 und run02 mit SIGTERM, run03 mit SIGKILL; je Lauf Fenster vor dem Stopp, Stopp, nach 15 s Öffnen, nach 60 s Schließen, nach 60 s Klopfen (diesmal ohne Kontaktwechsel), Stopp 305,0–305,7 s, Neustart mit neuer Subscription, Fenster nach dem Neustart; Aufnahmen 704–708 s. Pipeline Stufen 0–4a im Repo (Run-Index 51), Zigbee-Referenz je Lauf 20 Meldungen, API-Zustellreferenz je Lauf 12 (6 erster Client, 6 erneuerter Client; im Stopp nichts, keine Nachlieferung). Zuerst in einer Kopie außerhalb des Repos ausgewertet (`C:\Users\selin\AppData\Local\Temp\e1_auswertung`), dann im Repo: alle 20 E1-Ausgabedateien byteidentisch, E7- und E0-Ausgaben unverändert (36/36 Hashes).

**Readiness.** 31/31 bestanden (Stopp bestätigt, Neustart mit Subscription ID, keine Fehlerantwort vor dem Stopp, keine Counter-Lücke, je 3 Ereignisse im Stopp).

**Ergebnis Stoppphase (9 Nichtzustellungen aus drei Läufen, alle vier Zellen gleich).** IDS0 9/9 Alarm (`alarm_bei_nicht_verfuegbarem_pfad`), IDS0_naiv 9/9 Alarm, IDS1 9/9 Enthaltung (`pfad:inaktiv` 8, `pfad:eth0_still` 1: im Stopp ist der Client der einzige eth0-Sender), K-1 (E1-Definition) Enthaltung 9/9, Beleg durch die Zeitlinie 9/9. H1-a: `a3_pfad` wird 13,0–13,5 s nach `client_stop_completed` inaktiv = 40,4 s nach dem letzten 8444-SYN (letzter SYN 26,3–26,8 s vor dem Stoppsignal; Raster 0,5 s); Neustart → aktiv 0,0 s. Der Fall „Alarm innerhalb der Latenz“ aus H1-b trat nicht auf, weil das erste Ereignis erst 17 s nach dem Stopp lag (Indikator schon inaktiv). H1-c: keine Enthaltung außerhalb des Stopps. H1-d: TERM und KILL an eth0 identisch (je 1 FIN + 2 RST des Clients in den 10 s nach dem Signal; 21 Sendungen des Controllers in die geschlossene Verbindung je Lauf).

**Befund außerhalb des Stopps (nicht vorhergesagt).** In den Detektorzellen (`oraclexdetektor`, `classifier_lrxdetektor`) sind alle 12 Zielentscheidungen vor dem Stopp und nach dem Neustart Fehlalarm Typ 2: `a3_meldungsart = unknown` bei vorhandener Klartext-Zustellung (`unbegruendet_zustellung_vorhanden`), IDS0 und IDS1 Alarm, IDS0_naiv konsistent 12/12; Oracle-A3-Zellen konsistent 12/12. Ursache: alle 8444-Nutzlasten des Controllers sind seit dem 29.10. um 27 B kleiner als in der eingefrorenen A3-Tabelle (`a3_tabelle_primary.csv`): Öffnen 1004 → 977, Schließen 1006 → 979, Rückstellung 1057 → 1030, induzierte Erschütterung 1063 → 1036, Startblock 1580 → 1552. Der entschlüsselte JSON-Körper der Meldungen ist unverändert (gleiche Felder, gleiche Länge), die Änderung liegt in der HTTP-Hülle; Subscription-Präfix g5ika84md (22.–29.10.) → g6nieim25 (02.11.), am 22.10. hatte der Controller `UPDATE_AVAILABLE`/`DOWNLOADING` gemeldet. Keine Anpassung der Tabelle oder Regeln (Präregistrierung); Befund als zeitgebundene Grenze der Signaturtabelle berichten (FF2.1: kein Indikator zeigt sie an; FF2.3: mit Referenz-A3 alles richtig, mit Detektor-A3 außerhalb des Stopps alles falsch). Hypothesen: 168/216 Ausgänge und Bewertungen wie erwartet; alle 48 Abweichungen sind genau diese Tabellenlücke (Detektorzellen, IDS0/IDS1, außerhalb des Stopps). FF2.3 (`ff23_e1_zusammenfassung.csv`, LR × Detektor): `a3_unknown` 12, `ursache_a3_unknown` 11, `ursache_a1_klassenverwechslung` 1 (ein Fenster als andere Klasse, Entscheidung unverändert), `kette_inkonsistent_real` 9.

**Zweiter Zusatzbefund: Cloud-Hintergrundverkehr des Controllers verändert.** In allen Aufnahmen bis zum 29.10. sendet der Controller auf Port 443 im strengen 10-s-Takt (größte 443-Lücke 10,0 s, 38–58 Pakete/min; Invariante K10/P11 „größte eth0-Sendepause ≤ 10,5 s“). In den drei E1-Läufen sind es nur noch 2,4–4,7 Pakete/min mit 443-Lücken bis 95 s; im Stopp bleibt eth0 bis 60 s ganz still (`zeit_eth0_still_s` 81–96 s je Stoppphase, Indikator `eth0_still` an einer Stoppentscheidung in run02). Folgen: `a2_luecke` (30 s ohne 443-Paket) ist an 8 von 12 Zielentscheidungen außerhalb des Stopps wahr (5/6 vor dem Stopp, 3/6 nach dem Neustart) und damit im Normalbetrieb dieser Firmware kein Kontextsignal mehr (v1: nur Kontext, nie Veto, daher ohne Wirkung auf die Entscheidungen); die FF2.1-Matrixzeile „Cloud-/Uplink-Lücke: 0 Episoden im Betrieb“ gilt nur bis zum 29.10.; für die vorbereitete EU-Aufnahme ist H-U-a (`a2_luecke` zeigt die Trennung an) mit dieser Firmware nicht mehr prüfbar, weil die Lücke schon im verbundenen Zustand auftritt (`AUFNAHMEPLAN_E1_E7.md` 1b). `helper_prepared_packets.py` P11 nimmt die FF2-Läufe seit 02.11.2026 aus (Client-Stopp) und berichtet ihre Pause getrennt; `tests/test_invarianten.py` liest `FF2_BEDINGUNGEN` statt `E7_BEDINGUNGEN`.

### E.20a Sensitivität E1: A3-Tabelle v1 mit kalibriertem Versatz (02.11.2026; `scripts/e1_sensitivitaet_tabelle.py`, `tests/test_e1_sensitivitaet.py`, Ausgaben `../output/e1_sensitivitaet/E-C-B/`, Präfix `e1s_`) – kein Hauptergebnis

**Zweck.** Prüfen, ob die Methode nach der Controller-Änderung (E.20: alle 8444-Blöcke 27 B kleiner) mit einer einzigen Kalibrierung wieder so arbeitet wie in E7, ohne Tabelle v1, Regeln, Fenster, Indikatoren oder Hypothesen zu ändern. Hauptauswertung `output/e1/E-C-B/` (präregistriert) bleibt unverändert und ist das Ergebnis; E.20a ist eine Sensitivitätsanalyse, in der Thesis mit Status [A].

**Verfahren.** (1) Versatz nur am Kalibrierungslauf run01: Tabellenwert minus beobachtete Nutzlast an den vier Zielmeldungen Öffnen/Schließen (Referenzklasse aus dem Zigbee-Verkehr): 1004 − 977 = 27, 1006 − 979 = 27, eindeutig (`e1s_kalibrierung.csv`). (2) Versatztabelle = jeder Eintrag von v1 minus 27 (`a3_tabelle_versatz.csv`, mit SHA-256 der Tabelle v1 im Manifest); Rückstellung 1054 → 1027 und Erschütterung 1060 → 1033 treffen die beobachteten 1030/1036 absichtlich nicht, so wie in E7 1054/1060 die beobachteten 1057/1063 nicht trafen (Folgeblöcke in E7 und hier „unknown“, Konflikt nur unknown). (3) Dieselbe Kette wie `run_e1.py` (`run_e1.auswerten`, Hook `a3_umsetzung`), run02 und run03 out-of-sample, run01 in-sample gekennzeichnet (`kalibrierungslauf`). Zuordnung der 106 A3-Kandidaten: v1 alles unknown → Versatz 12 window_open, 12 window_close, 82 unknown.

**Ergebnis.** Stoppphase byteidentisch zur Hauptauswertung (9 Alarm IDS0/naiv, 9 Enthaltung IDS1, Latenzen gleich). Außerhalb des Stopps in allen vier Zellen und allen drei Varianten 12/12 konsistent und richtig, davon 8/8 out-of-sample (run02, run03). Hypothesen 216/216. FF2.2 (`ff22_e1s_zaehlungen.csv`, LR × Detektor): korrekt_konsistent 12 (11 + 1 mit A1-Klassenfehler ohne Wirkung), fehlalarm_typ2 0, fehlende Korrespondenz bei gestopptem Pfad 9, IDS1 Enthaltung bei Pfadstörung 9. FF2.3 (`ff23_e1s_zusammenfassung.csv`): a3_korrekt 12, a3_unknown 0. Lesart: Der E.20-Befund ist vollständig durch den konstanten Versatz erklärt; die Erkennung selbst ist nach der Kalibrierung mit E7 vergleichbar. Grenze: der Versatz ist aus denselben Aufnahmen bestimmt (ein Tag, drei Läufe); ob er über weitere Firmwarestände konstant bleibt, ist offen.

### E.21 EU Cloud-/Uplink-Trennung (Bedingung `E-U-B`; vorbereitet 01.11.2026, Aufnahme 02.11.2026, Auswertung im Repo 10.11.2026; `scripts/pi/capture_eu.sh`, `scripts/run_eu.py`, `docs/eu_hypothesen.csv`, Ausgaben `../output/eu/E-U-B/`)

**Vorbereitung.** Bedingung `E-U-B` in `utils/configs.py` (`EU_BEDINGUNGEN`, `FF2_BEDINGUNGEN`; wie E7/E1 nur Stufen 0–3, Zigbee-Referenz, aus allen FF1-Auswertungen ausgeschlossen; Rolle `eu`). Ablauf, Hypothesen H-U-a bis H-U-d, Durchführungstabelle und Ausschlusskriterien in `AUFNAHMEPLAN_E1_E7.md` Abschnitt 1b. Trennung = zwei FORWARD-DROP-Regeln am Pi (Router des Controllers) zwischen eth0 und wlan0 für ≥ 300 s; der lokale Client läuft durch. Auswertung `run_eu.py`: Readiness (Trennung und Wiederherstellung bestätigt, Trenndauer ≥ 240 s, Client die ganze Aufnahme ohne Fehlerantwort/Exit, keine Counter-Lücke in der Trennung, Ereignisse in der Trennung, Trennung wirksam = kein 443-Paket der Cloud im Mitschnitt), Phasen `vor_trennung` / `getrennt` / `nach_wiederherstellung`, Zustellungserwartung in allen Phasen „ja“, Zusatzausgaben `eu_uplink_signatur.csv` (443-Pakete je Richtung, Latenz `a2_luecke`, `a3_pfad`-Zustände, Nachholverkehr) und `eu_zustellung.csv` (H-U-b). `ff22_kennzahlen.py`, `ff23_ursachen.py` und `g1_pfadbaseline.py` lesen `output/eu/E-U-B*` als Fallstudie `eu` (Platzhalter leer, bis der Lauf vorliegt). Mechanik am 01.11.2026 in einer Kopie auf E-V-B run01 mit synthetischen Uplink-Marken geprüft (`--probelauf`, nie ein Ergebnis).

**Erwartung (vor der Aufnahme).** `getrennt`: alle Varianten `konsistent` (lokale Zustellung läuft weiter, H-U-b), keine Enthaltung (H-U-c); `a2_luecke` zeigt die Trennung an oder bleibt wegen controllerseitiger SYN-Wiederholungen aus (H-U-a, beides wird berichtet); nach der Wiederherstellung kein Nachlauf (H-U-d). Gegenbefund zu H-U-b (Alarm begründet) wäre ein dritter Fall von Nichtzustellung.

**Aufnahme (02.11.2026, Pi, Konfiguration B).** Ein Lauf (run01): Vorlauf, Fenster vor der Trennung, FORWARD-DROP eth0↔wlan0 für 301,0 s (iptables, per `iptables -C` bestätigt), in der Trennung Öffnen, Schließen und Erschütterung, Wiederherstellung, Fenster danach; Aufnahme 703 s. Client 44 Zyklen ohne Fehlerantwort (18 vor, 26 in der Trennung laut `client_check`), Exit 143 erst nach `capture_end`. Pipeline Stufen 0–4a am 10.11.2026 im Repo (Run-Index 52; `capture_meta.csv` nur Spalte `extracted_at` neu, alle übrigen bestehenden Ausgaben nur um E-U-B-Zeilen ergänzt), Zigbee-Referenz 20 Meldungen, API-Zustellreferenz 20 Meldungen, 7 Zielhandlungen (2 vor, 3 in, 2 nach der Trennung). Readiness 16/16 (Trennung und Wiederherstellung bestätigt, Trenndauer 301 s ≥ 240 s, keine Fehlerantwort, keine Counter-Lücke in der Trennung, 3 Ereignisse in der Trennung, 0 Cloud-Pakete auf 443 in der Trennung bei 4 davor). Danach `ff22_kennzahlen.py`, `ff23_ursachen.py`, `g1_pfadbaseline.py`, `firmware_vergleich.py` (Gruppe `eu`), `ff21_beobachtbarkeit.py`, `make_thesis_material.py`; E0-, E7- und E1-Ergebnisdateien byteidentisch, nur Manifeste (Eingabe-SHA von `run_index.csv`, `api_events.csv`, `events.csv`) und die FF2.1-Matrix (ifdrop-Zählung 44 → 49 pcapng-Dateien) verändert.

**Ergebnis (`eu_zustellung.csv`, `eu_zusammenfassung.csv`, `eu_uplink_signatur.csv`, `eu_hypothesen_pruefung.csv`).** H-U-b bestätigt: alle 7 Zielmeldungen lokal zugestellt, auch die 3 in der Trennung (Öffnen 16,6 s, Schließen 77,5 s, Erschütterung 139,9 s nach Trennungsbeginn); Oracle-A3-Zellen und IDS0_naiv 7/7 `konsistent`, keine Nichtzustellung, kein K-1-Fall (`eu_enthaltung_e7definition.csv` leer). H-U-c bestätigt: `a3_pfad` in der Trennung durchgehend `aktiv` (603 Abtastungen), keine Enthaltung in keiner Zelle. H-U-a nicht prüfbar: `a2_luecke` war schon beim Setzen der Sperre wahr (Latenz 0,0 s) und in der Trennung nur 11,4 % der Zeit, weil der Controller 40 Pakete Richtung Cloud sendet (29 SYN-Wiederholungen, größte 443-Lücke 31,2 s); der Indikator trennt verbundenen und getrennten Zustand mit dieser Firmware nicht (vgl. E.20: 443-Lücken bis 95 s im verbundenen Zustand). H-U-d: erstes Cloud-Paket 1,9 s nach der Wiederherstellung, `a2_luecke` sofort falsch, Nachholverkehr 30 231 B in 60 s (vorher 62 B in 60 s); kein Fehlalarm an den beiden Fensterereignissen danach. Detektorzellen (`oraclexdetektor`, `classifier_lrxdetektor`) mit Tabelle v1: alle 7 Entscheidungen Fehlalarm Typ 2 (`a3_meldungsart = unknown` bei vorhandener Zustellung) in IDS0 und IDS1, wie in E1 (E.20: Nutzlasten 27 B kleiner); FF2.3 (`ff23_eu_zusammenfassung.csv`): LR × Detektor `a3_unknown` 7, `ursache_a3_unknown` 7, A1 7/7 korrekt, LR × Oracle und Oracle × Oracle `a3_korrekt` 7. Hypothesen: 48/72 Ausgänge und Bewertungen außerhalb des Phasenrands wie erwartet, alle 24 Abweichungen sind die Typ-2-Zeilen der Detektorzellen (IDS0/IDS1); 12 Zeilen am Phasenrand getrennt ausgewiesen. Firmware (E.22, Gruppe `eu`): 16,7 Pakete/min auf 443, größte Lücke 91,0 s, leere Long-Poll-Antwort 760 B, Präfix g6nieim25, wie E1.

**Einordnung.** Für FF2.1 wird die Matrixzeile „Cloud-/Uplink-Lücke“ von Belegtyp C auf A (EU, 1 Lauf) + C gehoben, Befund „real geprüft, aber nicht indiziert“: Der lokale Pfad ist vom Uplink unabhängig, eine Cloud-Störung erzeugt am lokalen Pfad weder Indikator noch Nichtzustellung; `a2_luecke` ist als Kontextindikator mit dieser Firmware wertlos (schon im verbundenen Zustand wahr). Für FF2.2 gibt es keinen dritten Störfall mit Nichtzustellung: Die 17 realen Nichtzustellungen bleiben Abonnementverfall (E7, 8) und Client-Stopp (E1, 9); EU grenzt ab, dass nur Störungen des lokalen Clients Nichtzustellungen erzeugen. Für FF2.3 bestätigt EU zum dritten Mal, dass der Typ-2-Befund allein an der Signaturtabelle hängt (Tabelle und Regeln unverändert, Präregistrierung). Thesis: Stichpunkte in `04d_methodik_ff2.tex` (Evaluationsdesign, Status) und `05_resultate.tex` (9.4.1–9.4.3), Tabelle `tab_ff22_eu.tex`. Nacharbeit 10.11.2026: `ff21_beobachtbarkeit.py` liest jetzt E1 (`e1_stopp_signatur.csv`, `e1_indikator_latenz.csv`, `ff22_e1_zaehlungen.csv`) und EU (`eu_uplink_signatur.csv`, `eu_zustellung.csv`) für die Zeilen Client-Stopp, Neustart, Cloud-/Uplink-Lücke und „Zustellung fehlt bei angezeigtem Pfad“; `ff22_kennzahlen.py` eigene Caption für `tab_ff22_eu.tex`; `tests/test_ff21.py` ifdrop-Zählung 49; `02_BL_events/analysis_pipeline/extract_fields/helper.py` überspringt beim Archivvergleich alle `FF2_BEDINGUNGEN` statt nur E7.

### E.22 Veränderung des Controller-Verkehrs über die Aufnahmezeiträume (03.11.2026; `scripts/firmware_vergleich.py` → `../output/firmware/`, Tests `tests/test_firmware_vergleich.py`)

**Zweck.** Die in E.20 beobachteten Änderungen (Zustellblöcke kleiner, 443-Hintergrund dünner) reproduzierbar und mit Datum belegen, getrennt nach drei Zeiträumen: Entwicklung (B/D, 14.08.–15.09.2026), E7 (22./29.10.) und E1 (02.11.); EU (E-U-B) wird gelesen, sobald der Lauf im Run-Index steht. Beschreibende Messung aus den aufbereiteten eth0-Paketen, den A3-Kandidatentabellen und den Client-Logs; keine Regel, Tabelle oder Schwelle wird geändert. Holdout/Stresstest werden nicht gelesen.

**Ergebnis (vier Dateien).**
- `fw_nutzlast_vergleich.csv` (häufigste Nutzlast vom Controller je Referenzklasse): Öffnen 1004 / 1004 / 977 B, Schließen 1006 / 1006 / 979 B, Rückstellung 1054 / 1057 / 1030 B, induzierte Erschütterung 1060 / 1063 / 1036 B (Entwicklung / E7 / E1). Zwei getrennte Änderungen: **+3 B bei E7** nur bei VibrationSensor-Meldungen, **−27 B bei E1** bei allen Long-Poll-Antworten.
- `fw_leere_antwort_8444.csv` (Blöcke vom Controller je 8444-Verbindung, Blockpause 0,237 s aus `baseline_bezug.json`): Leerlaufzyklus laut Bezug 4226 (Handshake) → 781 (Subscribe-Antwort) → 787 (leere Long-Poll-Antwort). Entwicklung und E7: 787 in jeder Aufnahme; E1: 787 kommt nicht mehr vor, stattdessen 760 (= −27 B), während 4226 und 781 unverändert in jedem Zyklus stehen. Die Änderung betrifft also die Long-Poll-Antworten (leer und mit Meldung), nicht Handshake und Subscribe. E7: zusätzlich 247 bzw. 308 Fehlerantwortblöcke 1630 (Verfall). Ergänzt 04.11.2026: Spalten `leerzyklus_n`, `leerzyklus_median_s` (Abstand zweier Aufbaublöcke mit genau Subscribe-Antwort und leerer Antwort dazwischen): 31,3 s in Entwicklung, E7 und E1, die Periode des Leerlaufzyklus ist unverändert.
- `fw_hintergrund_443.csv`: Entwicklung (B+D) 55 Pakete/min (Median), größte 443-Lücke 9,98 s in jeder Aufnahme (10-s-Takt), 12 Verbindungsaufbauten/h; E7 38–41 Pakete/min, Lücke 9,98 s (Takt intakt); E1 2,3–4,7 Pakete/min, größte Lücke 92–95 s, 6–7 Lücken > 30 s je 11-min-Aufnahme, 0–5,4 Aufbauten/h. Der 10-s-Takt ist nach der Aktualisierung verschwunden. Berichtigung 04.11.2026: Der Vergleich 55 gegen 38–41 war ein Konfigurationseffekt. Nur Konfiguration B des Entwicklungssatzes (19 Läufe, wie E7/E1): Median 45,7, Spanne 38,6–80,6 Pakete/min; sechs B-Läufe liegen ≤ 41,1 (E-M-B run02/03, E-S-B run03/04, E-W-B run02/03), die D-Läufe mit App bei 75–95. E7 ist damit unauffällig; erst E1 weicht ab. Thesis und Test entsprechend auf den B-Vergleich umgestellt.
- `fw_clientlog.csv` / `fw_zusammenfassung.csv`: Subscription-Präfix g5891k2l2 (bis 26.08.) → g5ika84md (26.08.–29.10., umfasst späte Entwicklung und E7) → g6nieim25 (02.11.): Controller-Neustarts am 26.08. und zwischen 29.10. und 02.11. ShutterContact-Objekte unverändert (217/219 Zeichen). VibrationSensor-Objekte 266/272 → 269/275 Zeichen ab E7: einziges geändertes Feld `/state/sensitivity` MEDIUM → VERY_HIGH (6 → 9 Zeichen); das erklärt die +3 B der Rückstellungs- und Erschütterungsblöcke in E7 ohne Neustart und ohne Firmwarewechsel. SoftwareUpdate-Meldungen: B-LONG (19.08.) und E-V-B run01 (22.10.) je UPDATE_AVAILABLE/DOWNLOADING.

**Einordnung.** (1) Die A3-Nutzlasttabelle v1 ist an drei Dinge gebunden: Firmware (−27 B), Sensorkonfiguration (Empfindlichkeit, +3 B) und Blockdefinition; die FF1-Tabelle kannte 1054/1060 für Rückstellung/Erschütterung, E7 lieferte 1057/1063 → dort waren Folgeblöcke bereits „unknown“ (Konflikt nur unknown, E.12/E.19). (2) Der Indikator `a2_luecke` und die Invariante P11 (10-s-Takt) sind an die Firmware vor dem 02.11. gebunden. (3) Empfindlichkeit: laut Selina (03.11.2026) nicht bewusst umgestellt. Der Wechsel MEDIUM → VERY_HIGH liegt zwischen der letzten Entwicklungsaufnahme mit Client (E-S-B run04, 15.09.) und dem Client-Start für E7 (21.10.), ohne Controller-Neustart (Präfix g5ika84md durchgehend) und ohne Aufnahme in diesem Zeitraum; die Ursache (Cloud-/App-seitige Konfigurationsänderung oder Firmwareverhalten) ist aus den Daten nicht bestimmbar und wird als unbekannt berichtet. Versionszeitlinie aus den SoftwareUpdate-Meldungen (`fw_clientlog.csv`, Spalten `sw_*`): B-LONG (19.08.) meldet installiert 10.35.5820-5158, Update 10.35.5876-5372 empfangen 19.08. 10:24 UTC, Aktivierung 26.08. 10:24 UTC = der Neustart am 26.08. (Präfixwechsel). Die Entwicklungsaufnahmen bis 26.08. liefen also mit 10.35.5820-5158, danach mit 10.35.5876-5372; die Zustellblöcke (1004/1006/1037/1054/1060) und der 443-Takt sind vor und nach diesem Update identisch. E-V-B run01 (22.10.) meldet installiert 10.35.5876-5372, Update 10.36.6123-5928 empfangen 22.10. 11:11 UTC, activationDate 29.10. 11:11 UTC. Berichtigung 04.11.2026: activationDate ist eine Ankündigung, kein protokollierter Aktivierungszeitpunkt (dasselbe Log meldet 10.36.6098-5807 mit activationDate 13.10., das am 22.10. nachweislich nicht installiert war). Belegt sind nur: E-V-B run03 (Ende 29.10. 09:34 UTC, Run-Index 09:33:38) zeigt den alten Verkehr, E-C-B/E-U-B (02.11.) den neuen, dazwischen ein Präfixwechsel (g5ika84md → g6nieim25), Version bei E1 laut App-Anzeige. Entsprechend auch die Aktivierung am 26.08. 10:24 UTC: angekündigt, der Präfixwechsel liegt zwischen E-W-B run03 (bis 09:17 UTC) und E-W-D run02 (ab 13:15 UTC), E-V-B run01 meldet 10.35.5876-5372 als installiert. `FW_VERSION`-Strings in `firmware_vergleich.py` und `fw_zusammenfassung.csv` am 04.11.2026 angepasst; Doppelzählung von E-V-B run01 in `fw_nutzlast_klassen.csv` (lag in `output/e7/E-V-B/` und `output/e7/E-V-B_run03/`) behoben, die Vergleichswerte ändern sich dadurch nicht. Damit geklärt (früher offen): ob der Neustart am 26.08. (nach der Update-Meldung in B-LONG am 19.08.) ein Update war, also ob die Fußnote „10.35.5876-5372“ für den gesamten Entwicklungszeitraum gilt. Thesis: Kap. Analyse, eigene Section „Veränderungen des Controller-Verkehrs nach der Softwareaktualisierung“ (Beobachtung, datiert, mit Vorverweis auf FF2-Ergebnisse); Fußnote in Kap. 4 entsprechend präzisieren.

### E.23 Bereinigung nach dem Methodik-Audit (13.11.2026; `scripts/ff21_beobachtbarkeit.py`, `scripts/run_e1.py`, `scripts/e1_sensitivitaet_tabelle.py`)

**Anlass.** Audit des Methodikkapitels FF2 gegen Code und Daten (Reproduktion aller 14 Auswertungsskripte in einer getrennten Kopie: 183 von 206 Ausgabedateien byteidentisch, 23 erklärte Abweichungen, 58/58 Tests). Zwei Artefakte waren veraltet, die FF2.1-Matrix trug noch Pilotwerte.

**Änderungen (keine Regel, kein Fenster, keine Schwelle, keine Entscheidung geändert).**
- `run_e1.py` und `e1_sensitivitaet_tabelle.py` im Repo wiederholt: `e1_phasen.csv`, `e1_readiness.csv`, `manifest.json` (und die e1s-Gegenstücke) tragen jetzt die erweiterten run03-Client-Logs (`zyklen_erneuert` 12 → 354, zwei Eingabe-Prüfsummen); alle Entscheidungs-, Enthaltungs-, Signatur-, Latenz- und Hypothesendateien byteidentisch.
- `ff21_beobachtbarkeit.py`: der E1-Pilot (A3-PILOT, explorativ, E.13) wird nicht mehr gelesen; seine Werte sind in den Zeilen Client-Stopp, Neustart, „Sendung des Controllers in geschlossene Verbindung“ und „Zustellung fehlt“ durch E1 ersetzt (Latenz 13,0–13,5 s nach Stopp = 40,4 s nach letztem SYN, 3/3; FIN/RST 11–16 ms nach dem Signal; 21 Sendungen je Lauf, 11 545 B, erste 3,7–4,2 s nach Stopp; E7 8/8 statt 4/4 nach zwei Läufen). Zeile „eth0-Mitschnittverlust“ um den E1-Befund ergänzt (eth0_still im Stopp 81,5–95,9 s je Lauf wahr, Firmware ohne 10-s-Takt, nicht von „kein Verkehr“ unterscheidbar; Quelle `g1/g1_e1_phasen.csv`). Zeile „Einzelne Zustellung fehlt“ von Belegtyp C auf B (Wegfall des A3-Nachweises gezählt, nicht simuliert; Zuordnung nicht neu ausgeführt, obere Schranke). Caption ohne Pilot. `ff21_matrix.csv`, `ff21/manifest.json`, `thesis/tab_ff21_beobachtbarkeit.tex` neu erzeugt; übrige ff21-Dateien unverändert.
- Tests `test_ff21`, `test_e1`, `test_e1_sensitivitaet`, `test_ff22`, `test_ff23` bestanden. `output/pilot_e1/` und `tests/test_pilot_e1.py` bleiben unverändert liegen (FF2-Stärkung liest sie), gehen aber in keine Thesis-Ausgabe mehr ein.
- Bewusst nicht geändert: `output/e7/E-V-B/` (run01) bleibt der Stand vom 22.10. (Readiness 21 Meldungen, Fehlerbilanz 32 Zeilen, Holdout-Dateien ohne run03); eine Wiederholung würde nur diese Dateien ändern, nicht die Entscheidungen (geprüft 13.11.).

## F. Fallbeispiele

Siehe `FALLBEISPIELE.md`: korrekt zugestelltes Öffnen (E-W-B run02 k00005), Statusreport ohne Wechsel als A1-Fehlalarm (E-M-B run03 k00007), tabellenfremde Zustellnutzlast 1785 B (E-W-B run01 k00001), 2-h-Bericht und Fehlerschleife in B-LONG.

---

## G. Thesis-Material (Entwurfsgrundlage, nicht freigegebener Text)

| Baustein | Methode (Kurz) | Ergebnis | Tabelle/Abbildung | Interpretation | Limitation | Dateien |
|---|---|---|---|---|---|---|
| IDS-Architektur und Beobachterperspektiven | Abschnitt B | – | `abb_architektur.pdf` | passive Eingaben S vs. privilegierte Referenz R | Beobachter = Empfänger | `ids/*.py`, `SPEZIFIKATION_v1.md` |
| Kausale Paarung und Entscheidungszeit | Abschnitt C, Pseudocode | Selbsttest ≡ `paare_kausal` | – | asymmetrisches Fenster aus A3-Latenz | Fenster an E0 festgelegt | `entscheider.py`, `tests/test_ids.py` |
| Beobachtungsqualität | Indikatoren Abschnitt C | `inaktiv` nur Startphase; Fehlerschleife: Verfall erkannt, 1 Fehlauslösung (SYN-Burst, koinzident mit Zustellungen); 11 Counter-Sprünge | `tab_indikatoren.tex` (Zeitanteile), `abb_counter_latenz.pdf` (obere Schranke der Latenz) | Pfadzustand passiv zuverlässig im Normalbetrieb, Fehlerschleifen-Regel nicht burstfest; Funk nur rückblickend | Schwellen = Takte dieses Clients; Startphase undefiniert | `zustand.py`, `e0_indikatoren.csv`, `e0_counter_spruenge.csv` |
| E0 / FF2.3 | Zellen × Varianten | Tabelle oben | `tab_e0_zellen.tex`, `tab_fehlerbilanz.tex`, `abb_e0_bewertung.pdf` (zwei Tafeln: Entscheidungen / Sensormeldungen) | Null-Ergebnis; Fehler stammen aus A1; ein A3-Nutzlastfall | Entwicklungsdaten | `run_e0_ff23.py`, `e0_*.csv` |
| Phase 2: Statusreports, +781-B | Abschnitt E.7 | 7 201,3-s-Bericht mit Zählerneustart; Rückstellspur 66/67 vs. 0/20; Verschmelzung bei Phase 1,04 s | `abb_statusreports.pdf`, `abb_a3_phase.pdf` | Mechanismen der beiden Fehlerquellen | explorativ (E0 = Entwicklungsdaten) | `phase2_*.py`, `output/phase2/` |
| Bewertungsmodell | Matrix (Spezifikation Abschn. 8); 14 Kategorien im Code | – | – | drei getrennte Referenzen, nichtzirkulär | Definition G-1 (Alarm bei nicht verfügbarem Pfad); 9 von 14 Kategorien auf E0 nie belegt | `referenz.py`, `03_IDS/docs/FF2_EVALUATIONSPROTOKOLL.md` |
| G2: Populations- und Ausschlussbilanz | Abschnitt E.5 | 120 → 120 → 117 → 117 → 117 → 115 → 115 (114/1); Vierfelder LR×Detektor 114/1/2/0 (A3+ = tabellenbekannter Eintrag im Ankerfenster; unknown nie A3+); A3 ohne A1 185 von 314, nie Alarm | `tab_g2_kette.tex`, `tab_g2_vierfelder.tex` | Abgleich verliert an referenzierten Zielen nur die 2 Vorstufenausfälle; A3-ohne-A1 sind Folgemeldungen/Fehlerantworten | Candidate Recall tautologisch; Funkverlust an Zielen in E0 unbeobachtbar; A3+ in Detektor-Zellen ist kein Empfangsnachweis | `scripts/g2_abdeckung.py`, `ids/g2.py`, `output/g2/` |
| G1: Ablationsvergleich Pfadindikatoren vs. Abgleich | Abschnitt E.6 | 2 Betriebsepisoden in 31,06 h (Verfall 3,0 s Latenz; 1 Fehlauslösung 3,1 s, SYN-Burst koinzident mit Zustellungen); alle 143 Entscheidungen bei aktivem Pfad; 15 Alarme = 14 A1-Fehlalarme + 1 A3-unknown am Ziel; IDS0 = IDS1 | `tab_g1_pfadmonitor.tex` | auf E0 keine Pfadinformation über die Pfadindikatoren hinaus; Mehrwert des Abgleichs erst in E7 prüfbar | kein unabhängiger Konkurrenzdetektor (gleiche Indikatoren wie IDS1); nur Normalbetrieb; E7-Phasen und ereignisbezogener Vergleich folgen (`g1_e7_*.csv`) | `scripts/g1_pfadbaseline.py`, `ids/g1.py`, `output/g1/` |
| Sensitivität Paarungsfenster (explorativ) | Abschnitt E.9 | +1,5 s exakt reproduziert; ab +1,5 s keine Änderung, 0 fremde Paarungen, Mehrdeutigkeit 3 → 22 Roots; unterhalb verlieren 1–4 späte Zustellungen (0,62–1,30 s) den Nachweis | `tab_sens_fenster.tex` | Obergrenze ist die kleinste im Raster, die alle E0-Zustellungen einschließt; Eins-zu-eins-Regel trägt bis +2,0 s | In-sample; nur Obergrenze; Zustellreferenz fest | `scripts/sensitivitaet_paarungsfenster.py`, `output/sensitivitaet_fenster/` |
| E7 Lauf 1 (Abonnementverfall) | Abschnitt E.8 | Verfall 24 h + 1,4 s; 4 Nichtzustellungen in der Verfallsphase: IDS0 4/4 Alarm begründet, IDS0_naiv 0/4, IDS1 4/4 Enthaltung (K-1: 3/3 ohne Alarm); Latenz Verfall 3,0 s, Erneuerung 0,5 s, Stopp nicht erkennbar (7 s) | Tabelle je Phase (E.8) | erster realer Nichtzustellungsfall; Abgleich benennt die vier Meldungen, Pfadmonitor nur die Phase | 1 Lauf, n = 4; H7-d offen; keine Angriffsaussage | `AUFNAHMEPLAN_E1_E7.md`, `scripts/run_e7.py`, `output/e7/E-V-B/`, `output/g1/g1_e7_*.csv` |

---

## H. Nachtrag zur Spezifikation v1 (v1.1, 22.10.2026; v1 selbst bleibt unverändert, siehe `SPEZIFIKATION_v1.md` Abschnitt „Errata und Nachtrag v1.1“)

- **Zusatzkennzahl K-1** `enthaltung_bei_nichtzustellung` (Nenner: Entscheidungen mit Sensormeldung ja, Zustellung nein, Client-Log verlässlich), v1-Kategorien unverändert (`ids/e7.py`).
- **Bedingung `E-V-B`** (E7) in allen Ausschlusslisten der eingefrorenen FF1-Kette; Referenz aus Zigbee (`build_eval_reference.ZIGBEE_REFERENZ`); Test `test_e7_bedingungen_ausgeschlossen`.
- **`potenziell_nachgeliefert`** (Spaltenname im Code; frühere Doku „nachgeliefert“): dieselbe Meldungsart ≤ 120 s nach bestätigter Erneuerung ohne eigenen Funkframe; nie eine Zustellung des Ereignisses.
- **Experimentstatus:** E0 ausgewertet; E7 Lauf 1 läuft; **E1 zurückgestellt** (Stopp/Neustart-Phase in E7 wird mit ausgewertet, ersetzt E1 nicht); **E2 und E4 verworfen** (`entferne_a3` ungenutzt); die in v1 §5/§10 genannten Sensitivitätsberichte (Fenster ±0,5 s / +3,0 s, Schwellen ±1 Takt) sind nicht implementiert.
- **Zahlenkorrekturen gegenüber v1:** Oracle-Roots 228 = 117 Alerts + 111 Folgeereignisse (nicht 68); unterdrückte LR-Roots 62 (2 Ziele, 59 Rückstellungen, 1 ohne Referenz); 14 Bewertungskategorien (zusätzlich `konsistent_ohne_referenz`); „205 Entscheidungszeitpunkte“ → 143 Entscheidungen, 205 Roots; Nutzlasttabelle aus 18 B/D-Ereignisruns.
- **G1/G2** als Diagnosen (E.5, E.6) ergänzt; IDS0 ≈ Residuum der FF1-Fusion strict (141/143 gleiche Paarungen; alle 15 Alarme = strict ohne Alert).
