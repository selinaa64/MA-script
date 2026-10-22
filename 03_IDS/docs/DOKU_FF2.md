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
- **E7 (Bedingung `E-V-B`; Lauf 1 seit 21.10., Lauf 2 nur nach Freigabe):** eingefrorenes Protokoll und Hypothesen in `AUFNAHMEPLAN_E1_E7.md` Abschnitt 2 und `e7_hypothesen.csv`; Auswertung `scripts/run_e7.py` (Holdout-Pfad, Referenz aus Zigbee, Phasen gültig/verfallen/gestoppt/erneuert, Zusatzkennzahl `enthaltung_bei_nichtzustellung`, `nachgeliefert`). Kontrollierte Bestätigungstests; Nichtzustellung bei verfallener Subscription ist ein legitimer Mechanismus, kein Angriff.

---

## E. Bisherige Evaluation und Ergebnisse (E0, FF2.3) – beobachtet, nicht erwartet

**Skript:** `scripts/run_e0_ff23.py`; Tests `tests/test_ids.py` (6/6); Material `scripts/make_thesis_material.py`.

| Zelle | Entsch. | konsistent | Alarm IDS0 / naiv | n. entsch. IDS1 | richtig | unbegr. A1-Fehlalarm | unbegr. Zustellung vorh. | A1-Fehlen | unbegr. je h |
|---|---|---|---|---|---|---|---|---|---|
| Oracle × Oracle | 117 | 117 | 0 / 0 | 0 | 117 | 0 | 0 | 0 | 0,000 |
| Classifier LR × Oracle | 143 | 129 | 14 / 14 | 0 | 129 | 14 | 0 | 2 | 0,451 |
| Oracle × Detektor | 117 | 116 | 1 / 0 | 0 | 116 | 0 | 1 | 0 | 0,032 |
| Classifier LR × Detektor | 143 | 128 | 15 / 14 | 0 | 128 | 14 | 1 | 2 | 0,483 |
| Classifier RF × Detektor | 150 | 135 | 15 / 14 | 0 | 135 | 14 | 1 | 3 | 0,483 |
| Classifier D7 × Detektor | 134 | 119 | 15 / 14 | 0 | 119 | 14 | 1 | 1 | 0,483 |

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
| E7 | Aufnahmeplan 2.1–2.7 | Lauf 1 seit 21.10. 17:53:44 (Client), Aufnahme 22.10.; Auswertung nach Checkliste 2.7 | – | – | – | `AUFNAHMEPLAN_E1_E7.md`, `scripts/run_e7.py` |

---

## H. Nachtrag zur Spezifikation v1 (v1.1, 22.10.2026; v1 selbst bleibt unverändert, siehe `SPEZIFIKATION_v1.md` Abschnitt „Errata und Nachtrag v1.1“)

- **Zusatzkennzahl K-1** `enthaltung_bei_nichtzustellung` (Nenner: Entscheidungen mit Sensormeldung ja, Zustellung nein, Client-Log verlässlich), v1-Kategorien unverändert (`ids/e7.py`).
- **Bedingung `E-V-B`** (E7) in allen Ausschlusslisten der eingefrorenen FF1-Kette; Referenz aus Zigbee (`build_eval_reference.ZIGBEE_REFERENZ`); Test `test_e7_bedingungen_ausgeschlossen`.
- **`potenziell_nachgeliefert`** (Spaltenname im Code; frühere Doku „nachgeliefert“): dieselbe Meldungsart ≤ 120 s nach bestätigter Erneuerung ohne eigenen Funkframe; nie eine Zustellung des Ereignisses.
- **Experimentstatus:** E0 ausgewertet; E7 Lauf 1 läuft; **E1 zurückgestellt** (Stopp/Neustart-Phase in E7 wird mit ausgewertet, ersetzt E1 nicht); **E2 und E4 verworfen** (`entferne_a3` ungenutzt); die in v1 §5/§10 genannten Sensitivitätsberichte (Fenster ±0,5 s / +3,0 s, Schwellen ±1 Takt) sind nicht implementiert.
- **Zahlenkorrekturen gegenüber v1:** Oracle-Roots 228 = 117 Alerts + 111 Folgeereignisse (nicht 68); unterdrückte LR-Roots 62 (2 Ziele, 59 Rückstellungen, 1 ohne Referenz); 14 Bewertungskategorien (zusätzlich `konsistent_ohne_referenz`); „205 Entscheidungszeitpunkte“ → 143 Entscheidungen, 205 Roots; Nutzlasttabelle aus 18 B/D-Ereignisruns.
- **G1/G2** als Diagnosen (E.5, E.6) ergänzt; IDS0 ≈ Residuum der FF1-Fusion strict (141/143 gleiche Paarungen; alle 15 Alarme = strict ohne Alert).
