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
| Fehlerschleife | ≥ 4 Aufbauten / 10 s (gleitend) | Abonnement verfallen (Fehlerantworten 1,33 s) | B-LONG ab 86 305 s | ebd. | E0: B-LONG 89,9 s (Verfall) **und E-W-B run01 3,1 s (Fehlauslösung: 4 Aufbauten in 7 s, zeitlich koinzident mit Öffnen, Erschütterung, Schließen; Kausalität nicht belegt)**; keine Entscheidung betroffen [V] |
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
- **E7 (Bedingung `E-V-B`; Lauf 1 am 22.10. aufgenommen und ausgewertet, Abschnitt E.8; Lauf 2 nur nach Freigabe):** eingefrorenes Protokoll und Hypothesen in `AUFNAHMEPLAN_E1_E7.md` Abschnitt 2 und `e7_hypothesen.csv`; Auswertung `scripts/run_e7.py` (Holdout-Pfad, Referenz aus Zigbee, Phasen gültig/verfallen/gestoppt/erneuert, Zusatzkennzahl `enthaltung_bei_nichtzustellung`, `nachgeliefert`). Kontrollierte Bestätigungstests; Nichtzustellung bei verfallener Subscription ist ein legitimer Mechanismus, kein Angriff.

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

**Analyse 1: Statusreports ohne Zustandswechsel.** Frage: Welche 52-B-Frames des Kontaktsensors entsprechen keinem Statuswechsel, woher kommen sie, kann ein passiver Beobachter sie trennen? Daten: alle Datenframes beider Sensoren in den 43 Entwicklungsruns, Statuswechsel aus `zigbee_events.csv`, LR-Vorhersagen (Train und Test gemischt, explorativ). Ergebnisse [V]: 358 52-B-Frames des Kontaktsensors, 337 mit Wechsel, **21 ohne**; davon 16 in den Langzeit-Baselines mit Abstand exakt **7 201,3 s** zum vorherigen 52-B-Frame (Periode über 24 h stabil ±0,1 s), 3 in Ereignisruns (E-M-B run03/run04; E-W-D run01 ist ein Rückstellreport nach einem verlorenen Erschütterungsframe); erster 2-h-Bericht in B-LONG-A 2,9997 Perioden nach dem letzten Statuswechsel des Sensors (Zählerneustart bei jedem Statusreport); 46-B-Frames (Check-in alle 1 620,3 s) nie Kandidat; Rückstellspur bei LR-Alert `shock`: eigenständige Erschütterungen 66/67 mit 52-B-Frame 29–35 s später, 2-h-Berichte 0/17, Statusreports ohne Wechsel 0/3, Rückstellungen 11/110. Interpretation: ein periodischer Bericht nach 2 h Sensorruhe mit Neustart des Zählers bei jedem Statusreport; trägt die Primärsignatur einer Ereignismeldung, im Merkmalsraum nicht trennbar, passiv nur rückblickend über die fehlende Rückstellung. Limitationen: Cluster/Attribut ohne Schlüssel nicht bestimmbar (ZCL erlaubt periodische Zone-Status-Meldungen); Zählerneustart mit einem sauberen Fall belegt. Folgen: FF1.1 Hintergrund als ein Mechanismus (Fehlalarmrate = 1 je 2 h Sensorruhe); FF2.3 alle A1-Fehlalarme auf E0 sind dieser Mechanismus; E7-Vorlauf 24 h erzeugt 11–12 Berichte (getrennt von Verfallsentscheidungen zählen). Eine rückblickende Entwertung ohne Rückstellung wäre mechanistisch begründet, bleibt aber Vorschlag (Regel eingefroren; würde 1/67 echte Erschütterungen kosten).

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
