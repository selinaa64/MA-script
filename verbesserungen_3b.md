# Prüfbericht Kapitel 5 (`03b_aufbereitung.tex`) – Stand 05.11.2026

Prüfung des gesamten Kapitels „Datenaufbereitung und Bewertungsreferenz“ gegen Code, CSV-Dateien, Rohdaten und die übrigen Kapitel. Teil 1 = technische Verifikation (Code und Daten), Teil 2 = Struktur, Vollständigkeit, Begriffe (Textvergleich mit 01, 02, 03_Daten, 04, 04c, 04d, 05, 06). Zeilenangaben beziehen sich auf `03b_aufbereitung.tex` am 05.11.2026, Abschnittsnummern auf die Nummerierung in der gesetzten Thesis (Kapitel 5). Nichts wurde geändert.

Legende Priorität: **K** = kritisch (falsch oder unbelegt), **W** = wichtig (Reproduzierbarkeit, Vollständigkeit, Verständlichkeit), **O** = optional.
Legende Status: *nachgewiesen* = selbst aus Daten/Code reproduziert, *plausibel* = durch Code/Artefakt gestützt, nicht neu gerechnet, *nicht verifizierbar* = kein Artefakt vorhanden.

---

## 0. Prüfumfang und Reproduktion

Selbst ausgeführt beziehungsweise nachgerechnet:

| Was | Wie | Ergebnis |
|---|---|---|
| SHA-256 aller 90 Rohdateien | eigenes Skript gegen `capture_meta.csv` | 90/90 identisch |
| Prüfskript Paketpfad | `python analysis_pipeline/prepare/helper_prepared_packets.py` | P1–P15 alle bestanden |
| Makros | `content/zahlen.tex` gegen `pipeline_output/thesis/zahlen.tex` | identisch; alle 37 im Fließtext benutzten Makros definiert |
| Paketbilanz, Zeitverlust | `prepare_manifest.csv`, `traffic_volume.csv`, `run_index.csv` | 445 446 / 532 / 444 914; Median 0,23 %, max 1,33 % |
| Framelängen | alle extrahierten CSV | ETH0 max 2962 B, Zigbee max 57 B; Zeitrücksprünge in 5 ETH0-Dateien |
| Abgleich API gegen Zigbee | eigene 1:1-Zuordnung, Fenster −0,1/+1,5 s | 234 / 232 / 231; Median 0,107 s, −0,02 bis 1,30 s; spätester Zeitpunkt 18,1 min |
| Drift | `qc/clock_drift/drift_je_run.csv` | 13 + 1 belastbar, 11 nicht (10 Konfidenzintervall, 1 vier Punkte), 19 ohne Referenz; Median −165,1 ppm, alle negativ |
| Referenz 45 Aufnahmen | `eval_events.csv` | 432 = 276 API (20) + 156 Zigbee (12); 222 mit Label = 222 Handlungen; 210 ohne |
| Episoden | `eval_events.csv` | 130 = 50 / 53 / 27; Kopplungsabstände 1,25–3,25 s; 80 ohne Label |
| Anker | `events_anker.csv` | 390: 384 ok, 4 zeitlich unsicher, 2 fehlend; höchstens 1 Kandidat je Meldung |
| Sperrintervalle | `busy_intervals.csv`, `run_index.csv` | 43 Entwicklungsaufnahmen: 39,85 h von 47,22 h frei = 84,4 % |
| Retransmissionen | aufbereitete Zigbee-Dateien | 73 Fälle, Abstand Median 4,3 ms, max 18,8 ms, höchstens 3 je Frame |
| Funkverlust | `traffic_volume.csv`, `zigbee_counter_gaps.csv` | 35 Frames in 16 Aufnahmen, größte Lücke 2; 9 Bewegungsmelder, 3 Kontakt, 23 Koordinator |

Alle Zahlen des Kapitels stimmen mit den aktuellen Daten überein. Keine reproduzierte Abweichung.

---

## 1. Technische Verifikation je Section

### 5.2.1 Technische Eigenschaften der Rohaufzeichnungen

| Fundstelle | Problem | Nachweis | Empfehlung | Prio |
|---|---|---|---|---|
| Z. 246–250 „Auf der Schnittstelle eth0 sind GRO und GSO aktiviert“ | Als Tatsache formuliert, nicht belegt | Kein Artefakt im Repo; `docs/selina_notes_pipeline.md` Z. 141 und 160: `ethtool -k eth0` wurde nicht erfasst, Offloading ist eine Deutung | „Die Paketgrößen lassen sich durch Kernel-Offloading (GRO/GSO) erklären; die Schnittstelleneinstellungen des Raspberry Pi wurden nicht gesichert.“ | **K** |
| Tabelle, „Snaplen 262144 Byte“ | `capture_meta.csv` meldet für pcapng auf Dateiebene „(not set)“; 262144 ist der Snaplen der Schnittstelle (Spalte `snaplen_interface`) | `capture_meta.csv` | Fußnote oder „Snaplen der Aufzeichnungsschnittstelle“ | O |
| „gespeicherte = ursprüngliche Länge“ | nur plausibel | Prüfkonstante `helper_analysis.py` Z. 47; Skript nicht erneut ausgeführt | – | O |
| Bestätigt | pcapng/pcap, ether/wpan-nofcs, ns/µs, 2962 B, 57 B, „einzelne“ Zeitrücksprünge (5 Dateien) | `capture_meta.csv`, extrahierte CSV | – | – |

### 5.2.2 Paketextraktion

Bestätigt: Profil „angreifer“, TCP-Desegmentierung aus (`extract_fields/extract_packets.py` Z. 63), tshark 4.6.6, ein Extraktionslauf 28.09.2026 (`extraction_manifest.csv`), Anhang A.1 vorhanden. Keine Befunde.

### 5.2.3 Gemeinsames Gültigkeitsfenster

Bestätigt: Regel max/min (`prepare/build_run_index.py` Z. 110–111), 45/45 usable, Zeitverlust 0,2 % / 1,3 %, Paketbilanz. Keine Befunde.

### 5.2.4 Zeitliche Normalisierung

Bestätigt: ganzzahlige ns, stabile Sortierung, Beschnitt (K1/K2/K12 in `prepare/build_prepared_packets.py`); Retransmission = Kurzadresse + Security-Frame-Counter (Z. 85–92).
Nur Code: Docstring Z. 30 spricht von „NWK-Frame-Counter“, der Code nutzt `zbee_sec_counter` (O, Kommentar im Code).

### 5.2.5 Vollständigkeits- und Plausibilitätsprüfung

Bestätigt: Zeilenzahl = capinfos in 90/90; Schlüsseltrennung reproduzierbar (Archiv `pipeline_output/_archiv/extracted_zigbee_mit_schluessel`, Prüfung 5 in `extract_fields/helper.py`); P5/P7/P10 bestanden; Retransmissionsabstände; Funkverlust 35/16/2. Keine Befunde.

### 5.3 Zeitbasis und Drift

| Fundstelle | Problem | Nachweis | Empfehlung | Prio |
|---|---|---|---|---|
| Z. 935–936 „ein separater technischer Kontrolllauf“ | Es gibt zwei Live-Läufe vom 02.10.2026; der zweite hat nur zwei Vergleichspunkte und ist nicht belastbar | `drift_je_run.csv`, art = live | „zwei Kontrollläufe, von denen einer die Kriterien erfüllt“ | O |
| Z. 978–981 „werden bei den entsprechenden Auswertungen untersucht“ | In Kapitel 6 nur für den lokalen Pfad belegt (225/228 unverändert), nicht für den externen Pfad | `qc/clock_drift/sensitivitaet/urteil.csv`, Kap. 6.4.1 | Vorverweis präzisieren oder in 6.4.2 ergänzen | W |
| Z. 931–936 Vergleichspunkte | „zugehörige Verkehrsblöcke“ setzen Blockbildung (6.1) und Zuordnung (6.4) voraus; Rangfolge der Vergleichsquelle (8444-Block, 443-Block, API-Zustellung) nur im Kommentar; Kontrolllauf undatiert; „Driftkorrektur“ als Sensitivitätsvariante (6.4) nirgends definiert | `NEW_analysis_captures/analyse_clock_drift.py`, `sensitivitaet/urteil.csv` (V0–V3) | Vergleichspunkt-Definition mit Vorverweis, Rangfolge, Kontrolllauf mit Datum, Varianten benennen | W |
| Z. 905–911 Zeitmechanismus des Sniffers | Verweis auf sec:testumgebung, dort steht nur Hardware | `sniffer_file/nrf802154_sniffer.py` Z. 102 (`correct_time`) | Mechanismus nach Kap. 4.2 oder Verweis anpassen | O |
| Bestätigt | Kriterien, 13 + 1 = 14, 11 nicht belastbar, 19 ohne Referenz, −165 ppm, gleiche Richtung | `drift_je_run.csv` | – | – |

### 5.4.1 Handlungsprotokoll

Bestätigt: `labels.csv` (id, run, trial, action, epoch, config), app_open/app_close als Kontextmarker (`prepare/build_ground_truth.py` CONTEXT_MARKERS).
Nicht verifizierbar: Zeitstempel durch Tastendruck (Verfahrensangabe ohne Artefakt; als Angabe akzeptabel).

### 5.4.2 Sensormeldungen der lokalen API

Bestätigt: Dienste und Systemdienste (SoftwareUpdate, BatteryLevel, featureToggles in `build_api_ground_truth.py`).

| Fundstelle | Problem | Nachweis | Empfehlung | Prio |
|---|---|---|---|---|
| Z. 1414–1420 Systemmeldungen „gehen nicht ein“ | Kapitel 8 nennt drei Referenzschichten (Sensormeldung, Klartext-Zustellung, Pfadzustand aus dem Client-Log); Kapitel 6 bildet Sonderintervalle aus Fehlerschleife, Software-Download, App-Sitzung; 03_Daten Z. 53 belegt die Softwareversion über die Systemmeldungen und verweist auf 5.4.2 | `build_api_ground_truth.py` SYSTEM_SERVICES; `analyze_baseline.py` Schritt S3; `03_IDS/output/firmware/fw_clientlog.csv` | Absatz zu Client-Zustand (Abonnement, Fehlerschleife, Neustart) und Systemmeldungen als Referenzdaten; Herkunft der Sonderintervalle als Verfahren (hier oder 6.1) | W |

### 5.4.3 Sensormeldungen aus dem Zigbee-Verkehr

| Fundstelle | Problem | Nachweis | Empfehlung | Prio |
|---|---|---|---|---|
| Z. 1665–1668 „In den übrigen Ereignisaufnahmen wird die Annahme anhand der protokollierten Handlungen auf Plausibilität geprüft“ | Eine solche Prüfung gibt es im Code nicht. `helper_zigbee_ground_truth.py` Z7 prüft nur in API-Aufnahmen; in `helper_eval_reference.py` und `build_eval_reference.py` kommt „startannahme“ nicht vor. Indirekt gilt nur: alle 222 Handlungen erhalten eine Meldung | Code-Grep | Satz auf „indirekt dadurch gestützt, dass jede protokollierte Handlung eine Meldung erhält“ ändern oder Prüfung ergänzen | **K** |
| Z. 1596–1598 Abgleich „aus 27 Aufnahmen, in denen der Client aktiv war“ | Zutreffend (has_longpoll_gt ohne Holdout/FF2 = 18 Ereignis + 9 Baseline), aber nur die 18 Ereignisaufnahmen tragen Meldungen bei | `make_thesis_numbers.py` Z. 338–361, `run_gt.csv` | „27 Aufnahmen mit aktivem Client, davon 18 Ereignisaufnahmen mit Sensormeldungen“ | O |
| Z. 1542–1543 Startannahme „werden gekennzeichnet“ | Nicht gesagt, ob sie als zeitlich unsicher gelten oder in Ziele eingehen | `zigbee_events.csv` Spalte startannahme (32 Meldungen in 45 Aufnahmen); Ankerstatus davon unabhängig | ein Satz | W |
| nicht beschrieben | Counter-Sprünge über 100 gelten als Neustart, nicht als Lücke; in den 45 Aufnahmen nie ausgelöst | `build_zigbee_ground_truth.py` Z. 104, 218; `zigbee_counter_gaps.csv` nur art = luecke (12) | Halbsatz oder weglassen | O |
| Z. 1521–1552 „Statusframe“ | Nicht definiert, welcher ZCL-Befehl/welches Attribut gilt (Kap. 2 sec:zcl noch leer) | – | Rückgriff auf Kap. 2, sobald vorhanden | O |
| Z. 1693–1700 „18,1 Minuten“ | Grenze mitten in Prüfergebnissen; betrifft nur Langzeit-Baselines ohne Meldungen | eigene Rechnung | in den Grenzen-Absatz, ein Satz | O |
| Bestätigt | Zonenbits, Dedup EUI-64 + Counter, zeit_unsicher (5), Startannahme (32), 234/232/231, 0,107 s, −0,02 bis 1,30 s, die drei Fälle (E-W-D run01: Auslösung ohne Frame und Rückstellung nicht als Wechsel erkannt; E-W-B run04 CLOSED: späterer Frame), keine Counter-Lücke der Sensorknoten in den 12 Zigbee-Quelle-Aufnahmen | `zigbee_events.csv`, `api_events.csv`, `zigbee_counter_gaps.csv` | – | – |

### 5.4.4 Zuordnung von Handlungen, Meldungen und Funkankern

| Fundstelle | Problem | Nachweis | Empfehlung | Prio |
|---|---|---|---|---|
| Z. 1996–2004, Tabelle Z. 2056–2075 | Rollen (primär, induzierte Folge, Rückstellung) und Begriff „Zielereignis“ sind nirgends definiert; Kapitel 6/7 rechnen mit „197 primären Referenzmeldungen“, „117 in B+D“, „Folgemeldungen“ | `eval_events.csv` Spalten event_role, origin; `build_eval_reference.py` Schritt 2 | In „Ergebnis der Zusammenführung“ die drei Rollen und Zielereignis (= primäre Referenzmeldung einer der vier Klassen) definieren | **K** |
| Z. 1843–1848 Ankertoleranz ±10 s, „%%todo 10 sek erklären“ | Begründung fehlt | `analyze_events.py` Z. 166–171: größte gemessene Abweichung 2,38 s (ein zeitlich unsicherer Anker), kleinster Abstand gleichartiger Meldungen 60,9 s; `events_anker.csv` anker_kandidaten höchstens 1 | „Die Toleranz liegt deutlich über der größten beobachteten Abweichung (2,4 s) und deutlich unter dem kleinsten Abstand gleichartiger Meldungen (60,9 s); in keinem Fall liegt mehr als ein Kandidat im Fenster.“ Zusätzlich in den Grenzen-Absatz aufnehmen | W |
| Tabelle Z. 2056–2075 | Bezugsmengen je Konfiguration fehlen: 228 belastbare Anker B/D (117 primär + 111 Folgen), 153 C/D, 231 A/B; 46/24 induzierte Episoden im Entwicklungsdatensatz (6.3 verweist dafür hierher, hier stehen 53/27 für 45 Aufnahmen) | `events_anker.csv` | tab:analyse_anker um Konfiguration gliedern oder zweite Tabelle | W |
| Z. 1729–1733 Zeitbezug | Bei API-Quelle zählt der Zustellzeitpunkt; ob Sperrintervalle (5.4.5) und das 5-s-Kopplungsfenster auf diesem Zeitpunkt oder dem Funkanker liegen, bleibt offen; Kap. 6 rechnet auf dem Anker | `build_busy_intervals.py` (event_epoch_ns der Referenz), `build_eval_reference.py` (prev_contact_delta_s) | je Regel den Zeitstempel benennen | W |
| Z. 1888–1896 Episoden | Paarungsregel fehlt (nächste NO_VIBRATION desselben Geräts; Verhalten bei fehlender Rückstellung, vgl. Z. 2048–2051) | `build_eval_reference.py` Schritt 2 | ein Satz | O |
| Z. 2000–2004, 2043–2047, 1876–1878, 2203–2206 | Bewertungsregeln (Folgemeldungen = Fehlalarm, zeitlich unsichere ausgeschlossen, nur belastbare Anker, Fehlalarmrate ohne gesperrte Bereiche) sind Methodik, nicht Referenzeigenschaft | – | nach Kapitel 7; hier nur Status kennzeichnen | W |
| Z. 2077–2087 Gegenprobe Quellenwahl | Nachauswertung mit Begriffen aus Kapitel 7 (Ereignis-/Negativfenster); nur plausibel, Zahlen heute nicht neu gerechnet | `evaluation/ff1/referenzquellen/` (`ff1_referenzquellen.py`) | Verfahren nach Kap. 7, Ergebnis nach Kap. 9 | W |
| Z. 2105–2120 Grenzen | „Erkennungsleistung zu günstig“ und E-COMBI-Bewertung sind Diskussion; der E-COMBI-Fakt ist nur durch einen Code-Kommentar gestützt (`build_zigbee_ground_truth.py` Z. 111) | – | Fakt bleibt, Bewertung nach Kap. 10 | O |
| Z. 1981–1990 „durch das Versuchsdesign begünstigt“ | Interpretation mitten im Verfahren | – | in den Grenzen-Absatz | O |
| Bestätigt | Toleranz 15 s, 8,6 s, 60,9 s, 1:1 nach kleinstem Abstand, Dienst/Zustand-Bedingung, kein API-Ersatzanker, 130 = 50/53/27, Kopplungsfenster 5 s, 1,25–3,25 s, alle 50 eigenständigen Episoden in den E-S-Aufnahmen, 432/276/20/156/12, 222/222/210, 390/200, Ankertabelle 197/3/0, 68/1/1, 119/0/1, 3 unsicher + 2 ohne Anker | `build_eval_reference.py`, `events.csv`, `eval_events.csv`, `events_anker.csv` | – | – |

### 5.4.5 Ausschlussbereiche für Negativbeispiele

| Fundstelle | Problem | Nachweis | Empfehlung | Prio |
|---|---|---|---|---|
| Z. 2184–2191 „43 Aufnahmen … 39,9 h / 84 %“ | Negativfensterbildung ist Methodik (Kap. 7); Zahlen hart kodiert (Makros gibt es nur für 45 Aufnahmen: 40,0 h / 83 %); korrekt nachgerechnet 39,85 h / 84,4 % | eigene Rechnung | Verschieben oder Makro für 43 Aufnahmen | O |
| nicht beschrieben | Regel „no_reference“ (ganze Aufnahme gesperrt, wenn Labels ohne Referenz); betrifft keine Aufnahme | `build_busy_intervals.py` Docstring | weglassen oder Halbsatz | O |
| Z. 2165–2182 Counter-Lücken | Anzahl und Spanne der Sensorknoten-Lücken (12 Sperrintervalle, Spanne bis 479 s) fehlen; Kapitel 7 und 9 brauchen sie; Makros `NSperrenSnifferLoss`, `SnifferLossSpanneMax` liegen ungenutzt in zahlen.tex | `busy_intervals.csv` reason = sniffer_loss | ergänzen | O |
| Bestätigt | 60 s / 150 s, Arten sensor_report/sniffer_loss (432 + 12 in 45 Aufnahmen), Systemmeldungen ohne Sperre | `build_busy_intervals.py` Z. 72–73, `busy_intervals.csv` | – | – |

### 5.5 Pipelineweite Prüfungen und Invarianten

| Fundstelle | Problem | Nachweis | Empfehlung | Prio |
|---|---|---|---|---|
| ganze Section | 5.2.5 verweist für „die automatisierte Ausführung dieser Prüfungen“ hierher; die Section nennt nur Hashes und Extraktionsprotokoll. Prüfskripte je Stufe und Leakage-Tests fehlen | `analysis_pipeline/extract_metadata/helper_analysis.py`, `helper_run_index.py`, `helper_prepared_packets.py` (P1–P15), `helper_ground_truth.py`, `helper_zigbee_ground_truth.py` (Z-Prüfungen), `helper_eval_reference.py`, `helper_busy_intervals.py`, `tests/test_invarianten.py` (Extraktion ohne Schlüssel, verbotene Spalten) | Absatz mit Liste der Prüfstufen; Satz, dass alle Prüfungen nur lesen und vor der Fensterbildung bestehen müssen; Stand des letzten Laufs (05.11.2026: alle Invarianten erfüllt) | W |
| Z. 2276–2279 „90“ | hart kodiert statt `\NCaptureDateien` | – | Makro | O |
| Bestätigt | SHA-256 90/90 (selbst nachgerechnet), Extraktionsprotokoll (Kommandozeile, Version, Zeilen, Paketzahl), Übernahmeregel beim Neulauf (`extract_packets.py` reextract_reason; Kopfzeile und Zeilenzahl geprüft, Profil/Version nicht im Detail gelesen); Neuextraktion auf Zweitsystem zu Recht auskommentiert (kein Artefakt) | – | – | – |

### 5.1 und 5.6

Keine technischen Befunde. Quellenwahl je Konfiguration und FF2-Sonderregel stimmen mit `build_eval_reference.py` (ZIGBEE_REFERENZ = FF2-Bedingungen, api_events als getrennte Zustellreferenz) überein. 5.6 ist eine Wiederholung von 5.1 und 5.4.4 (siehe Teil 2).

---

## 2. Struktur, Vollständigkeit, Begriffe (kapitelübergreifend)

### 2.1 Fehlende Festlegungen (Reproduzierbarkeit)

| Nr. | Was fehlt | Wo vorausgesetzt | Wohin in Kap. 5 | Prio |
|---|---|---|---|---|
| 1 | Rollen und Zielereignis (siehe 5.4.4) | Kap. 6 (197, 117, Folgemeldungen), Kap. 7 (Ziele) | 5.4.4 Ergebnis | **K** |
| 2 | Bezugsmengen je Konfiguration (228/153/231, 46/24) | Kap. 6.3/6.4, Kap. 7, Kap. 9 | tab:analyse_anker | W |
| 3 | Behandlung der sieben Zusatzaufnahmen: Paketpfad ja (nur Kommentar Z. 81–82), Handlungszuordnung, Episoden, Anker, Sperrintervalle? Welche erhalten eine Referenz? Nachtrag zweier Kontaktwechsel in E-V-B run03 nur im Kommentar Z. 1390–1394 | Kap. 6.5, 04d (Referenzbildung „steht in Kap. 5“, Phasen), Kap. 9 | eigener Unterabschnitt „Referenz der Zusatzaufnahmen“ (Code: FF2_BEDINGUNGEN laufen durch alle Stufen; `build_eval_reference.py` Z. 59; labels.csv von E-V-B run03 mit Spalte notes) | W |
| 4 | Client-Log als dritte Referenzquelle, Systemmeldungen als Beleg (siehe 5.4.2) | 04d (drei Referenzschichten), Kap. 6 (Sonderintervalle), 03_Daten Z. 53 | 5.4.2 | W |
| 5 | Herkunft der Sonderintervalle (API-Systemmeldungen, Client-Log, Counter-Lücken, app_open/app_close) als Verfahren; Abgrenzung zu Sperrintervallen | Kap. 6 (29 Sonderintervalle, „störungsfrei“), Kap. 7 | 5.4.5 oder 6.1 | W |
| 6 | Drift: Vergleichspunkte, Rangfolge, Kontrolllauf, „Driftkorrektur“-Varianten (siehe 5.3) | Kap. 6.4, Kap. 9 | 5.3 | W |
| 7 | Zeitbezug der API-Referenzmeldungen je Regel (siehe 5.4.4) | Kap. 6 | 5.4.4/5.4.5 | W |
| 8 | Ankerstatus der 22 Holdout-Meldungen (Kap. 9 rechnet mit 10 + 11 Zielen) | Kap. 9 | 5.4.4 Ergebnis, ein Satz ohne inhaltliche Öffnung | O |
| 9 | Statusframe-Definition, Episodenpaarung, Startannahme-Status | Kap. 7 | 5.4.3/5.4.4 | O–W |
| 10 | Counter-Lücken der Sensorknoten quantifiziert | Kap. 7, 9 | 5.2.5 oder 5.4.5 | O |
| 11 | Harte Zahlen statt Makros: 39,9 h/84 % (Z. 2188–2191), 13/11/19 und −165 ppm (Z. 951–962, Makros UhrDrift* vorhanden), „90“ (Z. 2279), „45/43“ (Z. 73–74) | – | – | O |

### 2.2 Wiederholungen

**Mit 03_Daten (auf je einen Satz mit Verweis kürzen, W):**
- Datensatzrollen 45 = 43 + 2 + 7: Z. 73–87, 951–960, 2033, 2184–2187, 2343–2351 gegen 03_Daten Z. 354–414.
- shock nur eigenständig: Z. 1787–1790, 1996–1999 gegen 03_Daten Z. 177–180.
- Zweck der Referenzdaten: Z. 100–106, 1304–1316 gegen 03_Daten Z. 22–28.

**Innerhalb Kapitel 5 (W für Lesbarkeit):**
- „kein Schlüssel im Paketpfad / nicht als Merkmal“ fünfmal: Z. 108–120, 325–327, 663–672, 1439–1442, 1532–1533, 1992–1995, 2193–2197. Einmal als Prinzip in 5.1, einmal als Prüfung in 5.2.5.
- Ankerzuordnung dreimal angekündigt: Z. 1444–1449, 1720–1724, 1817–1823.
- Counter-Lücken dreimal vorangekündigt (Z. 738–740, 1585–1589) vor der Ausführung (1873–1878, 2165–2182).
- Quellenwahl dreimal: Z. 1318–1327, 1729–1733, 2008–2014.
- Zweck der Sperrung zweimal: Z. 2129–2133, 2199–2202.
- Fehlende Anker „bereits beim Abgleich festgestellt“: Z. 1641–1656 und 2048–2054.
- 5.6 (Z. 2343–2353) wiederholt Z. 73–79 und 2008–2019.

**Protokollwissen, das nach Kapitel 2 gehört, sobald es dort steht (O):** 127 Byte, FCS, Offloading, IAS-Bits (Z. 246–267, 1455–1466); macMaxFrameRetries-Standardwert (Z. 710–711; in Kap. 2 nur TODO); Security-Frame-Counter nur bei gesicherten Frames (Z. 628–632, 736–737).

### 2.3 Fehlplatzierung

| Fundstelle | Inhalt | Gehört nach | Prio |
|---|---|---|---|
| Z. 2000–2004, 2043–2047, 1876–1878, 2203–2206 | Bewertungsregeln | Kap. 7 | W |
| Z. 2077–2087 | Gegenprobe Quellenwahl mit Ereignis-/Negativfenstern | Verfahren Kap. 7, Ergebnis Kap. 9 | W |
| Z. 2184–2191 | Negativfensterbildung 43 Aufnahmen | Kap. 7 | O |
| Z. 2105–2111, 2114–2120, 1981–1990 | Validitätsbewertungen | Kap. 10 bzw. Grenzen-Absatz | O |
| Z. 931–981 | Driftmessung nutzt Referenzmeldungen (5.4.3) und Blockzuordnungen (6.4) | hinter 5.4 oder nach 6.4 (offener Punkt M6); in 5.3 nur Mechanismus und Festlegung „keine Korrektur, feste Toleranz“ | W |
| Z. 446–448, 905–911, 1367–1373, 1407–1427 | Erhebungsfakten (getrennte Prozesse, Sniffer-Zeitmechanismus, Tastendruck, Client-Log) | Kap. 4 | O |
| Kap. 6 Z. 91–101, 6.1 Sonderintervalle, 6.4.1 „Klartextempfang 0,11 s“; 03_Daten Z. 52–72, 335–337 | Ankerbilanz, Herkunft Sonderintervalle, Abnahmeverzug, Versionsbeleg, Fehlerschleife | nach Kap. 5 (Rückgriff statt Neunennung) | O |

### 2.4 Begriffe

| Begriff | Varianten (Fundstellen) | Vorschlag | Prio |
|---|---|---|---|
| Meldungshierarchie | Sensormeldung, Referenzmeldung, Meldung, API-Meldung, Zigbee-Meldung, abgeleitete Sensormeldung, Sensorhandlung, Meldungsklasse (Kap. 6, fünf Werte), Ereignisklasse (vier Werte), Zielereignis, primäre Meldung, Folgemeldung | Einmal in 5.4 festlegen: Sensorereignis (physisch) → Sensormeldung (API- oder Zigbee-Meldung) → Referenzmeldung (Eintrag mit Rolle primär/induzierte Folge/Rückstellung) → Zielereignis (primäre Referenzmeldung einer der vier Ereignisklassen); „Meldungsklasse“ gegen „Ereignisklasse“ abgrenzen; „Sensorhandlung“ → „protokollierte Handlung“ | W |
| „belastbar“ | Driftschätzung (Z. 946–968), Ankerstatus (Z. 1877, 2066; Kap. 6/7), Konsistenzentscheidung (Kap. 1); daneben „sicherer Anker“ (04d), „zeitunsicher“ (05), namenlose Startannahme-Kennzeichnung | Ankerstatus fest: belastbar / zeitlich unsicher / fehlend; Driftschätzung „kriteriengerecht“; 04d/05 angleichen; Startannahme einem Status zuordnen | W |
| Sperr- gegen Sonderintervall | Kap. 5: Ausschlussbereich, Sperrintervall, gesperrter Bereich, Sperrzeiten; Kap. 6: Sonderintervall, „störungsfrei“ (Störintervalle nur Kommentar); 04c: Sperrintervalle, Sonderverkehr | Kap. 5 durchgehend „Sperrintervall“ (Überschrift „Sperrintervalle für Negativbeispiele“); Kap. 6 „Sonderintervall“; ein Abgrenzungssatz | W |
| Fenster und Toleranzen | Zuordnungsfenster (−0,1/+1,5 s), Zuordnungstoleranz (±15 s), Ankertoleranz (±10 s), Zeitfenster (5 s, namenlos), Kopplungstoleranz ±0,5 s, Korrespondenzfenster, Kontext 4,5 s (Kap. 6) | symmetrisch = Toleranz, asymmetrisch = Fenster; jedes benennen (Abgleichfenster, Zuordnungstoleranz, Ankertoleranz, Kopplungsfenster); ein Abgrenzungssatz zu 15 s / 8,6 s gegenüber 4,5 s | W |
| Funkanker | Funkanker, Anker, Anker-Frame, sicherer Anker; Objekt: Funkframe, Zigbee-Frame, Frame | „Funkanker“ als Terminus, „Anker“ nur als Kurzform; „belastbarer Funkanker“; Objekt einheitlich „Zigbee-Frame“ | O |
| Referenz | Bewertungsreferenz, Referenz, Referenzdaten, Zustellreferenz, Referenzschichten, Meldungsquelle, Quelle der Bewertungsreferenz, Quellenwahl, Referenzquellen-Gegenprobe | Referenzdaten = Rohquellen; Bewertungsreferenz = Produkt; Meldungsquelle = Wahl API/Zigbee; Zustellreferenz in 5.4.1 definieren | O |
| Counter-Lücke | Lücke im Security-Frame-Counter, Counter-Lücke, Counter-Sprung, GT-Lücke, Aufzeichnungslücke, Mitschnittverlust, Sniffer-Verlust | „Counter-Lücke“ (Befund), „Mitschnittverlust“ (Phänomen) | O |
| Datensatz | Entwicklungsdatensatz, Entwicklungssatz, Entwicklungsaufnahmen, FF1-Aufnahmen, 45 Aufnahmen der Ereignisrekonstruktion, zurückgehaltene FF1-/Evaluationsaufnahmen, Zusatzaufnahmen/zusätzliche Aufnahmen; Codes E7/E1/EU erst in Kap. 6 ohne Einführung | „Entwicklungsdatensatz (43)“, „zurückgehaltene Evaluationsaufnahmen (2)“, „Zusatzaufnahmen der Konsistenzprüfung (7)“; „FF1-Aufnahmen“ in 5.1 als Kurzform für 43 + 2 einführen; Codes in Kap. 4 einführen | O |
| Sonstiges | Controller/Koordinator; Controller-IP-Kommunikation/-Pfad; Aufnahmeprotokoll (03_Daten, Ablaufplan) gegen Handlungsprotokoll (Log); Erschütterungsepisode / aktiver Erschütterungszustand / Vibrationszustand | in 5.4.1 bzw. 5.4.4 abgrenzen | O |

### 2.5 Trennung Verfahren / Prüfergebnis / Interpretation

Verletzt in: 5.2.1 (Z. 243–270: Tabelle, Befund, Deutung GRO/GSO und Festlegungen in einem Block), 5.2.4 (Z. 609–612: Sortierung mit einem nie ausgewiesenen Befund begründet), 5.4.3 Prüfung (Z. 1594–1700: Verfahren, Ergebnis, zweites Verfahren, Ergebnis, Grenze), 5.4.4 Handlungen (Z. 1797–1814: Verfahren, Prüfergebnis, Verfahren), 5.4.4 Funkanker (Z. 1817–1884: Regeln und Ergebnis dreimal abwechselnd), Episoden (Z. 1886–2004: Regel, Tabelle, Prüfung, Regelergänzung, Prüfung, Grenze, Bewertungsregel), Ergebnis der Zusammenführung (Z. 2008–2087), 5.4-Einleitung (Z. 1304–1343: Zweck, Regel, Ankündigung).
Empfehlung (W): je Unterabschnitt feste Folge Verfahren → Ergebnis → Grenze; Grenzen gesammelt im Absatz Z. 2088; Bewertungsregeln nach Kap. 7.

### 2.6 Verweise

Alle `\ref`-Ziele existieren. Inhaltlich leer oder schief (W):
- Z. 749 → sec:invarianten („automatisierte Ausführung“): dort nicht beschrieben.
- Z. 907 → sec:testumgebung: Zeitmechanismus steht dort nicht.
- Z. 630 → sec:retransmission: macMaxFrameRetries = 3 dort nur als TODO.
- Z. 2003 „Kapitel 7“ hart kodiert statt `\ref`.
- 03_Daten Z. 53 → sec:api_meldungen (Versionsbeleg): fehlt dort.
- Kap. 6.3 → sec:eval_reference (46/24): dort nicht ausgewiesen.
- 04d → „Referenzbildung der E-V-B-Aufnahmen in Kap. 5“: nur Z. 1329–1337, ohne Spezifika/Nachtrag.
- Doppel-Label sec:prepared/sec:zeitordnung (Z. 558/560); tab:herkunft nie referenziert; sec:aufbereitung_ueberblick, sec:aufbereitung_ergebnis, sec:zeitordnung nie referenziert.

Anschlussprobleme zwischen Kapiteln (W):
- 234 API-Meldungen in 27 Aufnahmen (5.4.3) gegen 235 Zustellungen in 18 Aufnahmen (6.4.1): Differenz = eine Systemmeldung (bestätigt); in Kap. 5 sagen, dass alle 234 Sensormeldungen in den 18 Ereignisaufnahmen liegen; in Kap. 6 „234 Sensormeldungen und eine Systemmeldung“ (steht bereits).
- 1,25–3,25 s (5.4.4, Meldungszeitpunkt, 45 Aufnahmen) gegen „spätestens 2,50 s“ (6.3, Funkanker, 43 Aufnahmen): verschiedene Basis ohne Hinweis.
- Toleranz 15 s / 8,6 s (Handlung–Meldung) gegen Kontext 4,5 s (Anker–Folge): ein Abgrenzungssatz fehlt.

### 2.7 Entbehrliches (nichts greift darauf zurück)

57-Byte-Frame (Z. 257); Provenienzspalten und Pipe-Trennung (Z. 313–321, 414–417; stehen im Anhang); Retransmissionszahlen 19 ms/4 ms/dreimal (Z. 709–711; Kriterium wird genutzt, Zahlen nicht); Aufschlüsselung 10 CI/1 vier Punkte (Z. 954); 18,1 Minuten (Z. 1693–1700); 60,9 s (Z. 1803–1807); Erläuterung „Ankerzuordnung unterscheidet sich vom Abgleich“ (Z. 1853–1859); 45er-Kennzahlenreihe 432/276/156/222/210 (Z. 2008–2031; Kap. 6–9 rechnen mit 390/200/197); 5.5 in jetziger Form; 5.6 als Wiederholung (besser: Liste der Übergabeartefakte je Aufnahme mit Verwendung in Kap. 6–8). Ungenutzte Makros in zahlen.tex (u. a. NSperrintervalle, NSperrenSnifferLoss, SnifferLoss*, FreieZeitStunden, AnteilFreieZeit, UhrDrift*, NFunkverlust{Koordinator,Bewegung,Kontakt}, NRunsEntwicklung) entweder verwenden oder ignorieren.

---

## 3. Priorisierte Gesamtliste

**Kritisch**
1. Rollen (primär / induzierte Folge / Rückstellung) und Zielereignis in 5.4.4 definieren.
2. GRO/GSO in 5.2.1 als Deutung formulieren (Schnittstelleneinstellungen nicht gesichert).
3. Startannahme-Plausibilitätsprüfung in A/C-Aufnahmen (5.4.3) streichen, umformulieren oder im Code ergänzen.

**Wichtig**
4. Bezugsmengen je Konfiguration und 46/24 ausweisen (tab:analyse_anker).
5. Unterabschnitt zu den sieben Zusatzaufnahmen inkl. Nachtrag E-V-B run03.
6. Client-Log und Systemmeldungen als Referenzdaten (5.4.2); Herkunft der Sonderintervalle als Verfahren.
7. Begründung der 10-s-Ankertoleranz; Ankertoleranz und Sperrzeiten in den Grenzen-Absatz.
8. 5.5 mit den Prüfstufen und Tests füllen (oder Verweis in 5.2.5 streichen).
9. Driftmessung umplatzieren, Vergleichspunkte, Rangfolge, Kontrolllauf, Varianten definieren; Driftwirkung extern (6.4.2) ergänzen.
10. Zeitbezug der API-Referenz je Regel benennen.
11. Bewertungsregeln und Gegenprobe nach Kapitel 7/9 verschieben.
12. Begriffshierarchie, „belastbar“, Sperr- gegen Sonderintervall, Fensternamen festlegen.
13. Verfahren → Ergebnis → Grenze je Unterabschnitt; Dopplungen mit 03_Daten auf Verweise kürzen; interne Wiederholungen entfernen.
14. Verweise reparieren (Z. 749, 907, 630, 2003; 03_Daten Z. 53).

**Optional**
15. Snaplen-Fußnote; zwei Kontrollläufe; 27 gegen 18 Abnahme-Aufnahmen; Counter-Sprung-Regel; no_reference-Regel; harte Zahlen durch Makros; Entbehrliches streichen; Protokollwissen nach Kapitel 2, sobald es steht; Holdout-Ankerstatus; Episodenpaarung; Statusframe.

---

## 4. Nachweisdateien (zum Selbstprüfen)

Pfade relativ zu `02_BL_events/`, sofern nicht anders angegeben.

| Aussage | Datei / Skript |
|---|---|
| Dateiformate, Snaplen, Zeitauflösung, Hashes | `pipeline_output/extracted/metadata/capture_meta.csv`; Hash-Prüfung `analysis_pipeline/extract_metadata/helper_analysis.py` (Prüfung 6) |
| Zeilen = Paketzahl, tshark-Version, Extraktionslauf | `pipeline_output/extracted/metadata/extraction_manifest.csv` |
| Gültigkeitsfenster, Zeitverlust | `pipeline_output/prepared/run_index.csv` (valid_from_ns, valid_to_ns, loss_total_s, eth_duration_s); `prepare/build_run_index.py` |
| Paketbilanz | `pipeline_output/prepared/prepare_manifest.csv`, `pipeline_output/analysis/traffic_volume.csv` (cut_total) |
| Sortierung, ns, Retransmission | `prepare/build_prepared_packets.py`; Prüfung `analysis_pipeline/prepare/helper_prepared_packets.py` |
| Schlüsseltrennung | `analysis_pipeline/extract_fields/helper.py` (Prüfung 5), Archiv `pipeline_output/_archiv/extracted_zigbee_mit_schluessel`, `tests/test_invarianten.py` |
| Funkverlust | `traffic_volume.csv` (loss_frames, loss_max_gap), `pipeline_output/prepared/ground_truth/zigbee_counter_gaps.csv` |
| Drift | `pipeline_output/qc/clock_drift/drift_je_run.csv` (hauptquelle, belastbar, grund, drift_theilsen_ppm); `NEW_analysis_captures/analyse_clock_drift.py`; Sensitivität `qc/clock_drift/sensitivitaet/urteil.csv` |
| Handlungsprotokoll | `dataset/<group>/<cond>/<run>/labels.csv`; `prepare/build_ground_truth.py` |
| API-Meldungen | `pipeline_output/prepared/ground_truth/api_events.csv`; `prepare/build_api_ground_truth.py` |
| Zigbee-Referenz, Abnahme | `ground_truth/zigbee_events.csv`, `zigbee_run_gt.csv`; `prepare/build_zigbee_ground_truth.py` (ABNAHME_DT_MIN/MAX, COUNTER_JUMP); Makros in `analysis_pipeline/make_thesis_numbers.py` Z. 335–376 |
| Zuordnung, Episoden, Quellenwahl | `ground_truth/eval_events.csv` (reference_source, origin, event_role, event_class, prev_contact_delta_s, match_delta_s); `prepare/build_eval_reference.py` (MATCH_TOLERANCE_S, COUPLING_WINDOW_S, ZIGBEE_REFERENZ) |
| Funkanker | `pipeline_output/analysis_new/events/events_anker.csv` (anchor_status, anker_kandidaten); `NEW_analysis_captures/analyze_events.py` (ANKER_TOLERANZ_NS, Schritt A) |
| Sperrintervalle | `ground_truth/busy_intervals.csv`; `prepare/build_busy_intervals.py` (PRE_ROLL_S, POST_ROLL_S) |
| Quellen-Gegenprobe | `pipeline_output/evaluation/ff1/referenzquellen/`; `ff1_auswertung/ff1_referenzquellen.py` |
| Makros | `content/zahlen.tex` = `pipeline_output/thesis/zahlen.tex`; `analysis_pipeline/make_thesis_numbers.py` |
