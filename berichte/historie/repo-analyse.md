# FF1 – Technische Bestandsaufnahme der Ereigniserkennung

Stand: 16.10.2026. Zweck: Grundlage für eine unabhängige wissenschaftliche
Begutachtung der implementierten Ereigniserkennung aus verschlüsselten
Smart-Home-Metadaten. Das Dokument beschreibt ausschließlich den technischen und
experimentellen Ist-Stand. Es leitet keine Forschungslücken und keine neuen
Forschungsfragen ab und setzt die Forschungsfragen nicht als beantwortet voraus.

| Gegenstand | Stand |
|---|---|
| Implementierung | Repo `MA-script`, HEAD `d4482d1` (14.10.2026), aktiver Code in `02_BL_events/` |
| Abschluss des Ereignisklassifikators | Tag `event-classifier-abgeschlossen` = `4245648` (06.10.2026). Seitdem nur Pfadkonstanten umgestellt (`utils/configs.py`, gleiche Zielpfade) und E-COMBI aus der Abnahme der Zigbee-Referenz genommen (`prepare/build_zigbee_ground_truth.py` Z. 106–113); keine methodische Änderung (`git diff event-classifier-abgeschlossen HEAD`) |
| Thesis | `BA-latex/content/*.tex`, Arbeitskopie vom 15.10.2026 (letzter Commit `2987f31` vom 14.10.; `01_einleitung.tex` mit nicht committeten Änderungen) |
| Software | Python 3.12.9, scikit-learn 1.9.0, numpy 2.4.0, pandas 3.0.2; tshark 4.6.6 (Extraktion), dumpcap 4.4.15 (Aufnahme) (`02_BL_events/requirements.txt`) |

---

## 0. Vorgehen und Lesehilfe

### 0.1 Wie diese Bestandsaufnahme entstand

- Gelesen wurden Code, Ausgabedateien, Projektdokumentation und alle eingebundenen
  Thesis-Kapitel. Fünf getrennte Prüfläufe (Thesis, Datenbasis/Ground Truth,
  Problem A, Problem B/Holdout/Live, Leakage-Audit) haben unabhängig gezählt;
  zentrale Zahlen wurden anschließend direkt in den Ausgabedateien nachgeprüft.
- Zählungen stammen aus eigenen pandas-Skripten außerhalb des Repos. Kein
  Pipeline-, Trainings-, Holdout- oder Auswertungsskript wurde ausgeführt.
- **Einzige Ausführung im Repo:** die Invariantentests
  `python tests/test_invarianten.py` (aus `02_BL_events/`), heute
  **58/58 bestanden, 0 übersprungen, Exit 0, 100 s**. Der git-Status war vorher
  und nachher identisch (nur die untracked Datei
  `02_BL_events/docs/bestandsaufnahme_2026-10-15.md`); die Tests haben nichts
  geschrieben.
- **Holdout-Schutz:** Ground-Truth-Tabellen enthalten Zeilen der beiden
  zurückgehaltenen Aufnahmen E-W-B-GEN und E-COMBI. Sie wurden nur gefiltert auf
  den Entwicklungssatz gelesen. Für GEN und COMBI stehen hier nur Metadaten und
  die vorhandenen, eingefrorenen Aggregatkennzahlen; nichts wurde neu berechnet.
- Prüfsummen nachgerechnet: alle 15 md5-Summen in `docs/problem_a_freeze.md`
  stimmen (ohne Zeilenende-Normalisierung); Holdout-Manifest
  `pipeline_output/holdout/manifest.json` (SHA-256 `0773f261…`), alle Artefakte,
  das Live-Modell (`7125…`) und die GEN-/COMBI-Tabellen stimmen mit ihren
  Protokolldateien (mit der Zeilenende-Normalisierung aus
  `problem_b/eval_holdout.py` Z. 187–194).

### 0.2 Kennzeichnung

**Status einer Komponente**

| Kürzel | Bedeutung |
|---|---|
| **[I+E]** | implementiert und ausgeführt; Ausgabedatei vorhanden |
| **[I+T]** | zusätzlich durch einen heute bestandenen Invariantentest abgesichert |
| **[I]** | implementiert, aber ohne Ausgabe oder Prüfung |
| **[P]** | nur dokumentiert oder geplant, nicht implementiert |
| **[–]** | nicht vorhanden bzw. kein Beleg gefunden |

**Belegart:** *Code* (Datei + Zeile/Funktion), *Ausgabe* (Datei + Spalte),
*Doku* (Projektdokumentation), *Thesis* (LaTeX-Datei + Zeile).

**Einordnung von Befunden** (Abschnitt 5): *nachgewiesen* / *plausibel, aber
unbelegt* / *widerlegt*.

### 0.3 Pfadkürzel

| Kürzel | Pfad |
|---|---|
| `BL/` | `MA-script/02_BL_events/` |
| `PO/` | `MA-script/02_BL_events/pipeline_output/` |
| `TH/` | `BA-latex/content/` (Thesis) |
| `KERN` | `BL/NEW_analysis_captures/analyse_kern.py` |
| `BW`, `BF`, `MFS` | `BL/features/build_windows.py`, `build_features.py`, `make_feature_set.py` |
| `BFO`, `FB`, `TE`, `RB` | `BL/models/build_folds.py`, `fold_bezug.py`, `train_eval.py`, `robustheit.py` |
| `PB/` | `BL/problem_b/` |
| `FRZ-A`, `FRZ-B` | `BL/docs/problem_a_freeze.md`, `BL/docs/problem_b_freeze.md` |
| `PLAN` | `BL/docs/feature_sets_event_classifier_ids_aktualisiert_v3.md` (Arbeitsplan) |

Zeilennummern beziehen sich auf HEAD `d4482d1` bzw. die Thesis-Arbeitskopie vom
15.10.2026.

### 0.4 Begriffe

| Begriff | Bedeutung im Repo |
|---|---|
| Entwicklungssatz | 43 Aufnahmen: 13 Baselines + 30 Ereignisaufnahmen; alle Entwurfs- und Validierungsschritte |
| Run / Aufnahme | ein durchgehender, gleichzeitiger Mitschnitt von Zigbee und eth0 (Bedingung + Runnummer, z. B. `E-W-B/run02`) |
| Konfiguration A–D | Betriebszustand: App geschlossen/offen × lokaler API-Client aus/an |
| Anker | der Zigbee-Funkframe, der eine Referenzmeldung trägt (aus der entschlüsselten Referenz) |
| Problem A | Klassifikation von 5-s-Fenstern, deren Lage aus der Referenz stammt („Oracle-Segmentierung“), mit sauberer Negativklasse |
| Problem B | Erkennung im fortlaufenden Verkehr ohne bekannte Zeitpunkte: Kandidatengenerator → Regeln → Klassifikation → Meldung |
| Kandidat / Root | Kandidat = Ereignishinweis des Generators; Root = Kandidat, der nach R1 klassifiziert wird |
| R1 | Kandidat < 4,5 s nach dem letzten Root desselben Knotens ist Folgekandidat (`immediate_followup`) |
| B0 / B1_trigger | B0: jeder nicht-idle Root wird gemeldet; B1_trigger: zusätzlich Unterdrückung einer Rückstellung 29,9–33,6 s nach dem auslösenden Root |
| D6 | Kopplungstoleranz ±0,5 s zwischen Zigbee-Zeit und eth0-Zeit |
| D7 | feste Regelbaseline (Entscheidungsblätter, Blattklasse je Trainingsfalte) |
| OOF | out of fold: Vorhersage einer Aufnahme nur durch Modelle, die diese Aufnahme nicht gesehen haben |

---

## Kurzfassung

1. **Gegenstand:** Vier Zielaktionen (Fenster öffnen, Fenster schließen,
   Bewegung, eigenständige Erschütterung) an genau zwei Sensoren (ein
   Tür-/Fensterkontakt mit integrierter Erschütterungserkennung, ein
   Bewegungsmelder) einer einzigen Bosch-Smart-Home-Installation. Drei
   Beobachtungspositionen: A1 Zigbee-Funk, A2 Cloud-Verkehr (tcp_443), A3
   lokaler TLS-Long-Poll (tcp_8444, nur bei aktivem lokalem API-Client).
2. **Daten:** 45 Aufnahmen (13 Baselines mit 38,7 h, 30 Ereignisaufnahmen mit
   8,5 h, 2 zurückgehaltene Aufnahmen). Im Entwicklungssatz 200 protokollierte
   Handlungen, je 50 pro Klasse, aufgenommen nach festem Versuchsplan zwischen
   13.08. und 17.09.2026.
3. **Problem A** (bekannte Zeitpunkte, OOF, alle Konfigurationen gepoolt):
   logistische Regression mit 13 Zigbee-Merkmalen Macro-F1 **0,866** über fünf
   Klassen inklusive `idle`, **0,833** über die vier Ereignisklassen;
   Schließen-Recall 0,63. Regelbaseline 0,690.
4. **Problem B** (Strom, A1, OOF, gepoolt): Macro-F1 der vier Zielklassen
   **0,807** mit B1_trigger; 168 von 197 Zielen richtig gemeldet; rund
   **11 Fehlalarme je Tag** auf Baselines, alle durch den 2-h-Supervisionsbericht.
5. **Ethernet und Fusion** (OOF): A3 allein 0,975, A1+A3 strict 0,987 bzw.
   fallback 0,953 (nur B/D, 117 Ziele); A2 allein 0,21–0,45; A1+A2 verbessert A1
   nicht.
6. **Zurückgehaltene Aufnahmen** (je ein Run, Konfiguration B): GEN (10 Fenster-
   aktionen) A1 6/10, A3 9/10, A1+A3 fallback 10/10; COMBI (11 Ziele) A1 7/11
   mit Schließen 0/4, A3 11/11.
7. **Nachgewiesen eingehalten:** strikte Trennung nach Aufnahme in allen Falten;
   fold-lokales Lernen von Imputation, Skalierung, Gewichten, Bezug, Regeltabellen.
8. **Nachgewiesene Einschränkungen der OOF-Zahlen:** Merkmalsliste, Konstanten
   (52 B, ±0,5 s, 4,5 s, 29,9–33,6 s), Regelblätter **und die Wahl der
   Hauptvariante „Kern + Abstand“ sowie des Hauptmodells** wurden am gesamten
   Entwicklungssatz bzw. nach Sicht auf OOF-Ergebnisse festgelegt.
9. **Nachgewiesene Konfundierungen:** Bewegung ist gleichbedeutend mit
   Geräteerkennung (eigene Frame-Signatur des Bewegungsmelders). Öffnen/Schließen
   wird über einen zweiten 52-B-Frame getrennt, dessen Auftreten vom
   Vibrationszustand und damit von den Haltezeiten des Versuchsplans abhängt.
   Konfiguration ist mit dem Aufnahmemonat gekoppelt.
10. **In Problem A ist „Ereignis gegen Ruhe“ durch die Konstruktion der
    Negativklasse trivial trennbar:** alle Ereignisfenster enthalten einen
    52-B-Frame, alle Ruhefenster außer den 18 2-h-Berichten keinen.
11. **Holdout-Integrität eingeschränkt:** GEN wurde am 17.09.2026 in der
    archivierten Vorgänger-Pipeline ausgewertet; eine Ad-hoc-Prüfung vom
    29.09.2026 (Grundlage der A3-Idee) schloss GEN und COMBI ein; COMBI war bis
    14.10.2026 Teil der Abnahme der Zigbee-Referenz. Protokolliert ist nur ein
    weiterer Vorfall (eine COMBI-Zeile am 04.10.).
12. **Thesis:** Die Kapitel zu Entwicklung und Evaluation enthalten weder die
    aktuelle Methode noch eine Ergebniszahl zur Ereigniserkennung; ihre
    Stichpunkte beschreiben die archivierte Vorgänger-Pipeline.

---

## 1. Forschungsgegenstand

### 1.1 Forschungsfrage laut Thesis

`TH/01_einleitung.tex` Z. 78–95:

- **FF1:** Unter welchen Bedingungen und mit welcher Zuverlässigkeit lassen sich
  ausgewählte Smart-Home-Sensorereignisse anhand von Metadaten des
  verschlüsselten Zigbee- und Ethernet-Verkehrs erkennen?
- **FF1.1:** Ereignisspezifische Informationen aus Metadaten; Einfluss der
  Betriebsbedingungen.
- **FF1.2:** Regelbasierte gegen ML-basierte Verfahren, insbesondere beim
  Übergang von der Klassifikation lokalisierter Ereignisse zur kontinuierlichen
  Erkennung.
- **FF1.3:** Einfluss der Beobachtungsposition und der Kombination von Metadaten.

Zuordnung der Implementierung zu den Teilfragen (rein deskriptiv):

| Teilfrage | Implementierte Untersuchung | Abschnitt |
|---|---|---|
| FF1.1 | Baseline- und Ereignisanalyse des Verkehrs, Konfigurationsvergleich F2 | 4, V2 |
| FF1.2 | Problem A (D7 gegen LR/RF auf Oracle-Fenstern) und Problem B (Kandidatenstrom) | 4, V4–V8 |
| FF1.3 | Sichten A1, A2, A3, A1+A2, A1+A3 in Problem A und B | 4, V4, V9–V12 |

### 1.2 Unterschiedene Ereignisse

**Zielklassen.** Physische Handlungen, kontrolliert ausgelöst und manuell
protokolliert:

| Handlung | Gerät | Referenzklasse (`eval_events.csv`) | Ziel Problem A | Ziel Problem B | Labels im Entwicklungssatz | Problem-A-Fenster |
|---|---|---|---|---|---|---|
| Fenster öffnen | Kontakt (0x748c) | `window_open` | ja | ja | 50 | 49 |
| Fenster schließen | Kontakt | `window_close` | ja | ja | 50 | 48 |
| Bewegung | Bewegungsmelder (0x7995) | `motion` | ja | ja | 50 | 47 |
| gezielte Erschütterung | Kontakt (Erschütterungssensor im selben Gerät) | `shock_standalone` | ja (`shock`) | ja (`shock`) | 50 | 50 |
| keine Handlung | – | – | `idle` | keine Klasse (keine Meldung) | – | 27 964 |

Belege: Ausgabe `PO/prepared/ground_truth/events.csv`, `eval_events.csv`
(gefiltert), `PO/features/_windows/windows.csv`; Zielklassen Code `BW` Z. 170–171;
`FRZ-A` Z. 64; `FRZ-B` Z. 19–22.

Je 3 Labels fehlen als Problem-A-Fenster (3 `zeit_unsicher`, 3 Counter-Lücke;
`PO/qc/windows/windows_verworfen.csv`).

**Meldungen, die keine Zielklasse sind** (im Strom aber auftreten):

| Art | Entstehung | Anzahl im Entwicklungssatz | Behandlung |
|---|---|---|---|
| induzierte Erschütterung | Erschütterungsmeldung ≤ 5 s nach einem Kontaktwechsel (`shock_from_open`, `shock_from_close`) | 46 + 24 Episoden | Problem A: kein Fenster; Problem B: R1 |
| Rückstellung (`NO_VIBRATION`) | rund 30 s nach Ende einer Erschütterung | 120 | Problem B: B1 |
| zweiter Bewegungsaustausch | rund 3,83 s nach jeder Bewegungsmeldung, ohne Referenzmeldung | 49 | Problem B: R1 |
| 2-h-Supervisionsbericht | 52-B-Frame des Kontakts alle 7201 s, gleiche Länge und Signatur wie Ereignismeldungen | 18 (nur Langzeit-Baselines) | keine Regel; erzeugt Fehlalarme |
| System-/Batteriemeldung | API-seitig, z. B. SoftwareUpdate, BatteryLevel | 4 | Hard Negative |

Belege: `eval_events.csv` (gefiltert, Spalten `event_class`, `event_role`);
Kopplungsregel Code `BL/prepare/build_eval_reference.py` `COUPLING_WINDOW_S`
Z. 99, `classify_episodes` Z. 157–221; `PO/problem_b/kandidaten_gt.csv`.

Hinweis: Eigenständige Erschütterungen kommen ausschließlich in den E-S-Aufnahmen
vor, induzierte ausschließlich in den E-W-Aufnahmen (Abschnitt 5.5).

### 1.3 Beobachtungspositionen

| Position | Angreifermodell (Thesis) | Umsetzung im Code | Datengrundlage | Verfügbar in | Verfahren |
|---|---|---|---|---|---|
| **A1** | Funkreichweite, nur Zigbee-Merkmale (`TH/01_einleitung.tex` Z. 210–212) | 52-B-Datenframes Sensor → Koordinator; 13 Fenstermerkmale | `ZIGBEE.pcap`, Sniffer Kanal 11 | allen Konfigurationen | D7, LR, RF; Regeln R1, B1 |
| **A2** | privilegierte Position am Netzübergang, IP-Verkehr zu externen Diensten (Z. 214–217) | Blöcke auf tcp_443 außerhalb der Takt-Verbindungen (`cloud_block`) | `ETH0.pcap` (Raspberry Pi als Gateway, vor NAT) | technisch überall; ereignisgekoppelt nur bei geöffneter App (C/D) beobachtet | Problem A: 2 Merkmale; Problem B: G1, G2, G3 + RegelA2 |
| **A3** | zusätzlich lokaler Verkehr Controller ↔ lokale Integration; stärkere Annahme (Z. 219–223) | vollständige tcp_8444-Long-Poll-Verbindung, deren Blockfolge vom Leerlaufzyklus abweicht (`lp_zyklus`) | `ETH0.pcap` | nur B und D (lokaler API-Client aktiv) | Nutzlast-Nachschlagetabelle (RegelA3), Folge-Regel |
| **A1+A2** | kombinierte Sicht (Z. 225–231) | 13 A1-Merkmale + `fusion_a2_bei_fokus` | beide | alle | LR, RF, D7 |
| **A1+A3** | stärkere kombinierte Sicht | Paarung A1-Root ↔ A3-Kandidat ±0,5 s, eins zu eins | beide | B, D | Regel strict / fallback |

Belege: `KERN` Z. 3473–3531 (Generatoren), `PB/build_candidates.py` Z. 17–35,
`PB/build_candidates_a2.py` Z. 107–113, `PB/build_candidates_a3.py` Z. 98–122,
`PB/regeln_fusion.py` Z. 53–66, 122–131.

Technische Besonderheiten der Positionen:

- A2 und A3 stammen physisch aus **demselben** eth0-Mitschnitt auf dem
  Raspberry Pi. Der Pi ist zugleich Gateway, Aufnahmerechner und lokaler
  API-Client (`KERN` Z. 204; `PLAN` Z. 136–137). Die Trennung erfolgt über Port
  und Adresse.
- Der A3-Verkehr entsteht durch den Long-Poll-Client der Versuchsumgebung. Dieser
  Client liefert in B/D zugleich die Bewertungsreferenz (Abschnitt 1.5). Die
  A3-Auswertung wird deshalb gegen die Handlungsprotokolle über den Zigbee-Anker
  bewertet, nicht gegen die API-Zeit (`PB/eval_a3.py` `pruefe_label_zigbee`
  Z. 144–170, Abbruch Z. 289–296).
- Zigbee- und eth0-Zeitstempel teilen in der Versuchsumgebung denselben
  Ursprung (Pi-Systemzeit beim ersten Zigbee-Frame) und laufen danach mit rund
  −165 ppm auseinander (Abschnitt 2.1).

### 1.4 Was dem passiven Beobachter tatsächlich zur Verfügung steht

**Extrahierte Felder** (Profil `angreifer` ohne Netzwerkschlüssel; Code
`BL/utils/fields.py`, `BL/extract_fields/extract_packets.py` Z. 34–76):

- **eth0, 24 Felder:** `frame.number`, `frame.time_epoch`, `frame.len`,
  `frame.cap_len`, `eth.src`, `eth.dst`, `eth.type`, `ip.src`, `ip.dst`,
  `ip.proto`, `ip.len`, `tcp.srcport`, `tcp.dstport`, `tcp.stream`, `tcp.flags`,
  `tcp.len`, `tcp.seq`, `tcp.analysis.retransmission`,
  `tls.record.content_type`, `tls.record.opaque_type`, `tls.record.length`,
  `udp.srcport`, `udp.dstport`, `dns.qry.name`. TCP-Desegmentierung aus.
- **Zigbee, 28 Felder:** `frame.number`, `frame.time_epoch`, `frame.len`,
  `wpan.frame_length`, `wpan.frame_type`, `wpan.cmd`, `wpan.security`,
  `wpan.ack_request`, `wpan.pending`, `wpan.pan_id_compression`, `wpan.version`,
  `wpan.src_addr_mode`, `wpan.dst_addr_mode`, `wpan.seq_no`, `wpan.dst_pan`,
  `wpan.src16`, `wpan.dst16`, `wpan.src64`, `wpan.dst64`, `zbee_nwk.frame_type`,
  `zbee_nwk.cmd.id`, `zbee_nwk.radius`, `zbee_nwk.seqno`, `zbee_nwk.src`,
  `zbee_nwk.dst`, `zbee.sec.counter`, `zbee.sec.src64`, `zbee.sec.key_id`.
- **Nicht vorhanden:** Nutzlast (keine APS/ZCL-Felder), TLS-SNI und
  Handshake-Inhalte, RSSI/LQI (schon im pcap nicht enthalten: DLT 230 ohne
  Metadaten, `BL/sniffer_file/nrf802154_sniffer.py` Z. 452–459).
- `zbee_nwk.cmd.id` wäre nur mit Schlüssel befüllt: 0 von 120 159 Zigbee-Zeilen
  im Entwicklungssatz befüllt; Test `test_extraktion_ohne_schluessel` **[I+T]**.

**Tatsächlich im Erkennungspfad genutzt:**

| Sicht | Genutzte Größen | Beleg |
|---|---|---|
| A1 | Rahmenart, Frame-Länge, Richtung (Sensor ↔ Koordinator), Data Request (`wpan.cmd`), MAC-Sequenznummer und Pending-Bit des ACK, `zbee.sec.counter` (nur zur Markierung von Funkwiederholungen), Zeitstempel; Kurzadresse nur als Gruppierungsschlüssel im Run (`k1`, `k2`), nie als Wert | Code `BF` Z. 310–459; `PB/build_candidates.py` Z. 128–166, 201–205; `BL/prepare/build_prepared_packets.py` Z. 74–94 |
| A2 | Blöcke je TCP-Verbindung (Pakete, Nutzlastbytes je Richtung, Dauer, TLS-Typ-23-Bytes, Abstände), DNS-Name zur Erkennung der Takt-Verbindungen | Code `KERN` Z. 1485–1546, 3520–3531; `PB/regeln_a2.py` Z. 51–53 |
| A3 | Blockfolge je tcp_8444-Verbindung, Nutzlastbytes je Block (`klasse_robust`, Toleranz 1 B) | Code `KERN` Z. 3473–3518 |

**Vorwissen, das nicht aus dem beobachteten Verkehr stammt** (Annahme „baugleiches
System“, `TH/01_einleitung.tex` Z. 243–254):

- feste MAC/IP der Zentrale (`KERN` Z. 202–204, Versuchsumgebung);
- aus dem Entwicklungssatz abgeleitete Konstanten: Kandidatenlänge 52 B
  (`KERN` Z. 335–340), D6 ±0,5 s (Z. 342–356), ACK-Frist 100 ms (Z. 361–367),
  R1/Folge 4,5 s, B1 29,9–33,6 s (`PB/regeln.py` Z. 22–27);
- je Falte gelernte Bezüge (Baselineprofile für A2/A3: Blockpause,
  Klassenvertreter, wiederkehrende Klassen, Leerlaufzyklus; `FB`), trainierte
  Modelle, A3-Nutzlasttabelle.

### 1.5 Was ausschließlich aus privilegierter Ground Truth stammt

| Information | Quelle | Verwendung | Im Erkennungspfad? |
|---|---|---|---|
| Netzwerkschlüssel | Wireshark-Profil `zigbee_gt` außerhalb des Repos | nur `prepare/build_zigbee_ground_truth.py` | nein **[I+T]** |
| Entschlüsselte Zigbee-Meldungen (IAS-Zone-Status) | `zigbee_events.csv` | Referenzquelle in A/C; Anker; induziert/eigenständig; Counter-Lücken | nein (nur Referenz und Fensterlage in Problem A) |
| Long-Poll-API (Zustellzeit `time.time()` am Pi) | `api_events.csv` | Referenzquelle in B/D; Sonderintervalle der Baselines | nein |
| Manuelle Handlungsprotokolle | `labels.csv` → `events.csv` | Klassenlabel, Zuordnung ±15 s | nein |
| Anker (Zigbee-Frame je Referenzmeldung) | `PO/analysis_new/events/events_anker.csv` | **Lage der Problem-A-Fenster (Oracle)**, Bewertung Problem B | Problem A: ja, per Konstruktion; Problem B: nein |
| Sperrintervalle −60/+150 s | `busy_intervals.csv` | Auswahl der Problem-A-Negativfenster, auch in Testaufnahmen | Problem A: Zusammensetzung der Testmenge |
| Sonderintervalle (Update, App-Sitzung, Fehlerschleife, Counter-Lücke) | API, Labels, entschlüsselte Zähler | Kennzeichnung; Bezugsliste der A2-Baselineprofile wird „ohne Sonderintervalle“ gelernt | nur über Trainingsbaselines |
| Klassenlabels | alle Referenzen | Training LR/RF/D7, A3-Tabelle, RegelA2, G3 | nur Trainingsfalten |
| Konfiguration A–D | Aufnahmeplan | Zuschnitt konfigurationsspezifischer Modelle; nie Merkmal | ja, als Vorwissen bei Sets A/B/C/D; nicht bei `pooled` |

Durchsetzung: `BF` `pruefe()` Z. 531–563 (verbotene Spalten, keine
addr/src16/dst16), `MFS` Z. 163–165, `TE` Z. 121–122, 328–331; Tests
`test_verbotene_spalten`, `test_kandidatenstrom_ohne_referenz_und_adressen`,
`test_bewertung_aendert_den_kandidatenstrom_nicht`, `test_b1_nur_beobachtbare_groessen`
**[I+T]**. Einschränkungen dieser Tests: Abschnitt 5.9.

---

## 2. Datenbasis

### 2.1 Versuchsaufbau

| Komponente | Befund | Beleg |
|---|---|---|
| Zentrale | Bosch Smart Home Controller II, Zigbee-Koordinator 0x0000, IP 192.168.4.25 | `BL/prepare/build_zigbee_ground_truth.py` `DEVICES` Z. 86–96; `KERN` Z. 202–214 |
| Kontakt | Tür-/Fensterkontakt II Plus, 0x748c, ein Exemplar; Öffnen/Schließen (Bit 0) und Erschütterung (Bit 1) im selben IAS-Zone-Status | ebd.; `TH/03_Daten.tex` Z. 161–163 |
| Bewegungsmelder | 0x7995, ein Exemplar, `LatestMotion` | ebd. |
| Exemplare | genau 1 PAN, 3 Quell-Kurzadressen, 3 EUI-64 über 120 159 Frames; `n_unbekanntes_geraet = 0` | Ausgabe `PO/prepared/zigbee/*`, `zigbee_run_gt.csv` |
| Zigbee-Sniffer | nRF52840, Nordic-Extcap im Standalone-Modus, Kanal 11, ohne Metadaten (kein RSSI/LQI), µs-Auflösung | `BL/capture_baseline.sh` Z. 19–21, 209–216; `BL/capture_event_final.sh` Z. 66–68, 743–745 |
| eth0 | `tshark -i eth0` auf dem Pi ohne Filter, ns-Auflösung, Snaplen 262 144 | `capture_baseline.sh` Z. 203–206; `capture_meta.csv` |
| Raspberry Pi | Gateway 192.168.4.1, Aufnahmerechner, Long-Poll-Client; Kernel 6.12.75+rpt-rpi-v8; Modell nicht belegt | `KERN` Z. 204; `capture_meta.csv` |
| Long-Poll-Client | `BL/start_longpoll.sh`: `RE/subscribe` + `RE/longPoll` (Timeout 30 s) gegen Port 8444 mit Client-Zertifikat; in B/D-Ereignisruns vom Aufnahmeskript gestartet und gestoppt | `start_longpoll.sh` Z. 4–85; `capture_event_final.sh` Z. 587–659 |
| Firmware Zentrale | laut API in B-LONG (19.08.) installiert 10.35.5820-5158; Update auf 10.35.5876-5372 mit Aktivierungsdatum 26.08.2026; ob/wann installiert: nicht belegt | Ausgabe `api_events.csv` (SoftwareUpdate-Meldungen) |
| Firmware Sensoren, Sniffer | Sensoren: nicht belegt; Sniffer 0.7.2 nur aus Quelltext abgeleitet | `TH/03_Daten.tex` Z. 106–116 (Kommentar) |
| Aufnahmeskripte | erst am 15./16.09.2026 versioniert; die für die August-Aufnahmen verwendeten Fassungen sind nicht versioniert | `git log --follow` |

**Zeitbasen:**

| Quelle | Uhr | Auflösung |
|---|---|---|
| eth0 | Pi-Systemzeit je Paket | ns |
| Zigbee | Pi-Systemzeit beim ersten Frame, danach Timer des nRF (`correct_time`, `nrf802154_sniffer.py` Z. 102–145) | µs |
| Labels | `date +%s.%N` am Pi bei Tastendruck **nach** der Handlung (`capture_event_final.sh` `log_label` Z. 570–575) | ns |
| Long-Poll | `time.time()` am Pi bei Empfang (`start_longpoll.sh` Z. 75–78) | Float |

Uhrendrift Sniffer gegen Pi: Theil-Sen-Steigung aus Cross-Layer-Paaren, Median
−165,1 ppm aus 14 belastbaren Fits (Spanne −179,5 bis −155,8 ppm), rund
14 s/Tag; keine Korrektur im Pfad (Ausgabe `PO/qc/clock_drift/drift_je_run.csv`;
Doku `BL/docs/clock_drift_qc.md` Z. 36–59, 148). Zeitsynchronisierung des Pi
(NTP o. ä.): nicht belegt.

### 2.2 Konfigurationen

| Konf. | App | lokaler API-Client (Long-Poll) | Referenzquelle | Sonderaufnahmen |
|---|---|---|---|---|
| A | geschlossen | aus | entschlüsselter Zigbee-Verkehr | B-LONG-A (12 h) |
| B | geschlossen | an | Long-Poll-API | B-LONG (24 h), B-SESSION, GEN, COMBI |
| C | offen, Display wach | aus | entschlüsselter Zigbee-Verkehr | – |
| D | offen, Display wach | an | Long-Poll-API | – |

Belege: Code `capture_baseline.sh` Z. 43–49, 139–184, 373–413;
`capture_event_final.sh` `parse_id` Z. 209–217; `BW` Z. 178–179;
`BL/analysis_pipeline/prepare/helper_ground_truth.py` Z. 66–77. In
`BL/utils/configs.py` steht keine Definition (nur Pfade).

Prüfbarkeit: Der Client-Zustand wird vor der Aufnahme hart geprüft (35-s-Check
auf Port 8444) und nachträglich bestätigt (`qc.csv` `api8444_pkts`: A/C 0, B/D
> 0; Invariante I11). **Der App-Zustand wird nicht automatisch geprüft**, nur per
Bedieneranweisung (`capture_baseline.sh` `print_setup`;
`problem_b_combi.md` Anhang A (ehemals `problem_b_combi_plan.md`) Z. 130–133).

### 2.3 Aufnahmen und Durchgänge

Quelle: Ausgabe `PO/prepared/run_index.csv`, `PO/extracted/metadata/capture_meta.csv`.
Alle 45 Runs `usable = True`. Datum = Beginn des Gültigkeitsfensters (UTC).
Fenster = gemeinsamer Zeitbereich beider Kanäle. LP = Long-Poll-Referenz vorhanden.

| Gruppe | Bedingung/Run | Konf. | Datum UTC | Fenster s | eth0-Pakete | Zigbee-Frames | LP |
|---|---|---|---|---|---|---|---|
| Baseline | B-A/01 | A | 13.08. 23:51 | 891,5 | 907 | 554 | – |
| Baseline | B-A/02 | A | 14.08. 07:42 | 890,1 | 734 | 568 | – |
| Baseline | B-B/01 | B | 14.08. 00:13 | 894,4 | 1 919 | 655 | ja |
| Baseline | B-B/02 | B | 14.08. 08:07 | 893,4 | 1 921 | 548 | ja |
| Baseline | B-B/03 | B | 14.08. 08:27 | 887,7 | 1 757 | 592 | ja |
| Baseline | B-B/04 | B | 14.08. 08:47 | 887,6 | 1 783 | 598 | ja |
| Baseline | B-C/01 | C | 14.08. 00:49 | 891,6 | 1 532 | 616 | – |
| Baseline | B-D/01 | D | 14.08. 01:07 | 893,1 | 2 530 | 607 | ja |
| Baseline | B-D/02 | D | 14.08. 11:50 | 894,6 | 2 366 | 549 | ja |
| Baseline | B-LONG/01 | B | 19.08. 02:36 | 86 398,0 | 202 446 | 56 123 | ja |
| Baseline | B-LONG-A/01 | A | 16.09. 17:35 | 43 193,4 | 35 658 | 27 848 | – |
| Baseline | B-SESSION/01 | B | 14.08. 07:10 | 890,7 | 2 258 | 596 | ja |
| Baseline | B-SESSION/02 | B | 14.08. 12:14 | 891,4 | 2 283 | 598 | ja |
| Ereignis | E-M-A/01 | A | 17.08. 16:11 | 1 315,9 | 1 071 | 1 157 | – |
| Ereignis | E-M-A/02 | A | 16.09. 06:49 | 1 497,6 | 1 142 | 1 251 | – |
| Ereignis | E-M-B/01 | B | 16.08. 17:20 | 1 309,8 | 2 825 | 1 097 | ja |
| Ereignis | E-M-B/02 | B | 28.08. 06:25 | 1 498,3 | 2 938 | 1 246 | ja |
| Ereignis | E-M-B/03 | B | 28.08. 07:04 | 1 500,3 | 2 921 | 1 239 | ja |
| Ereignis | E-M-B/04 | B | 29.08. 19:41 | 1 498,5 | 3 084 | 1 265 | ja |
| Ereignis | E-M-C/01 | C | 15.09. 14:12 | 1 500,9 | 2 180 | 1 261 | – |
| Ereignis | E-M-C/02 | C | 16.09. 08:00 | 1 500,6 | 2 044 | 1 296 | – |
| Ereignis | E-M-D/01 | D | 17.08. 05:22 | 1 320,4 | 3 824 | 1 138 | ja |
| Ereignis | E-M-D/02 | D | 30.08. 13:16 | 1 500,7 | 4 300 | 1 275 | ja |
| Ereignis | E-S-A/01 | A | 17.08. 06:12 | 482,4 | 461 | 556 | – |
| Ereignis | E-S-A/02 | A | 16.09. 09:06 | 600,7 | 448 | 602 | – |
| Ereignis | E-S-B/01 | B | 17.08. 04:12 | 480,1 | 1 183 | 549 | ja |
| Ereignis | E-S-B/02 | B | 30.08. 12:36 | 598,1 | 1 380 | 600 | ja |
| Ereignis | E-S-B/03 | B | 15.09. 11:33 | 594,8 | 1 305 | 605 | ja |
| Ereignis | E-S-B/04 | B | 15.09. 12:05 | 604,1 | 1 309 | 627 | ja |
| Ereignis | E-S-C/01 | C | 17.08. 07:10 | 474,8 | 753 | 577 | – |
| Ereignis | E-S-C/02 | C | 16.09. 12:14 | 607,4 | 921 | 628 | – |
| Ereignis | E-S-D/01 | D | 16.08. 18:09 | 481,9 | 1 458 | 546 | ja |
| Ereignis | E-S-D/02 | D | 30.08. 12:58 | 602,4 | 1 812 | 674 | ja |
| Ereignis | E-W-A/01 | A | 15.09. 07:31 | 1 079,9 | 649 | 1 147 | – |
| Ereignis | E-W-A/02 | A | 16.09. 12:30 | 1 080,1 | 816 | 1 169 | – |
| Ereignis | E-W-B/01 | B | 24.08. 15:15 | 903,1 | 2 448 | 988 | ja |
| Ereignis | E-W-B/02 | B | 25.08. 15:52 | 1 078,7 | 2 634 | 1 192 | ja |
| Ereignis | E-W-B/03 | B | 26.08. 08:59 | 1 080,9 | 2 589 | 1 175 | ja |
| Ereignis | E-W-B/04 | B | 29.08. 20:20 | 1 078,4 | 2 624 | 1 163 | ja |
| Ereignis | E-W-C/01 | C | 15.09. 12:52 | 1 081,2 | 1 696 | 1 173 | – |
| Ereignis | E-W-C/02 | C | 16.09. 13:06 | 1 082,5 | 1 700 | 1 178 | – |
| Ereignis | E-W-D/01 | D | 26.08. 06:56 | 1 077,9 | 3 359 | 1 181 | ja |
| Ereignis | E-W-D/02 | D | 26.08. 13:15 | 1 087,3 | 3 217 | 1 152 | ja |
| Stresstest | E-COMBI/01 | B | 18.08. 05:23 | 1 314,6 | 3 090 | 1 373 | ja |
| Holdout | E-W-B-GEN/01 | B | 15.09. 10:58 | 1 080,6 | 2 498 | 1 141 | ja |

**Summen:**

| Teilmenge | Runs | Stunden | eth0 | Zigbee |
|---|---|---|---|---|
| Baselines A / B / C / D | 3 / 7 / 1 / 2 | 12,49 / 25,48 / 0,25 / 0,50 | – | – |
| Baselines gesamt | 13 | 38,72 | 258 094 | 90 452 |
| Ereignisaufnahmen A / B / C / D | 6 / 12 / 6 / 6 | 1,68 / 3,40 / 1,74 / 1,69 | – | – |
| Ereignisaufnahmen Entwicklungssatz | 30 | 8,50 | 59 091 | 29 707 |
| E-COMBI / E-W-B-GEN | 1 / 1 | 0,37 / 0,30 | 3 090 / 2 498 | 1 373 / 1 141 |
| Alle | 45 | 47,89 | 322 773 | 122 673 |

Nach Beschnitt auf das Gültigkeitsfenster: 444 914 Pakete insgesamt; im
Entwicklungssatz eth0 316 800, Zigbee 120 025 (`PO/prepared/prepare_manifest.csv`).

**Durchgänge (Trials).** Jede Ereignisaufnahme hat genau 5 Durchgänge:
E-M 5 Bewegungen, E-S 5 Erschütterungen, E-W 5 Paare Öffnen→Schließen in strenger
Folge O-C-O-C-O-C-O-C-O-C (Ausgabe `events.csv`; Code
`capture_event_final.sh` Z. 88–104, 243–444). Abstände aufeinanderfolgender
Handlungen (Min / Median / Max, s, aus den Labels):

| Bedingung | Paar | Min | Median | Max |
|---|---|---|---|---|
| E-M (A–D) | Bewegung → Bewegung | 222,5 | 224–232 | 295,6 |
| E-S (A–D) | Erschütterung → Erschütterung | 60,9 | 64–73 | 113,1 |
| E-W (A–D) | Öffnen → Schließen (Haltezeit) | 6,2 | 29,0–29,4 | 124,7 |
| E-W (A–D) | Schließen → Öffnen (Pause) | 91,5 | 109–125 | 152,4 |

Geplante Haltezeiten E-W stammen immer aus der Menge {5, 15, 28, 40, 120} s, je
Run umsortiert; Ist-Werte liegen stets +0,01 bis +4,74 s darüber (Rohdaten
`hold_plan.csv`). Die A- und C-Runs spiegeln die Pläne von B- bzw. D-Runs
(`capture_event_final.sh` Z. 243–325).

### 2.4 Stichproben und Klassenverteilung

**Labels und Referenz (Entwicklungssatz, gefiltert):**

| Größe | Wert | Beleg |
|---|---|---|
| Sensor-Labels | 200 (open 50, close 50, motion 50, shock 50) + 4 Kontextmarker (App öffnen/schließen in B-SESSION) | `events.csv` |
| Referenzmeldungen | 390 (API 234 in 18 B/D-Runs, Zigbee 156 in 12 A/C-Runs) | `eval_events.csv` |
| davon | window_open 50, window_close 50, motion 50, shock_standalone 50+50 (Onset+Restore), shock_from_open 46+46, shock_from_close 24+24 | ebd. |
| Anker | 390 Zeilen: 384 `ok`, 4 `zeit_unsicher`, 2 `kein_zigbee`; 388 Ankerzeilen bei 387 Frames | `events_anker.csv` |
| Zuordnung Label → Meldung | −2,94 bis +8,64 s (n = 200); Toleranz ±15 s | `eval_events.csv` `match_delta_s`; Code `build_eval_reference.py` Z. 84 |

**Problem A, Fenster** (`windows.csv`):

| Klasse | A | B | C | D | Σ | Runs je Konf. |
|---|---|---|---|---|---|---|
| window_open | 10 | 19 | 10 | 10 | 49 | 2/4/2/2 |
| window_close | 10 | 19 | 10 | 9 | 48 | 2/4/2/2 |
| motion | 10 | 19 | 10 | 8 | 47 | 2/4/2/2 |
| shock | 10 | 20 | 10 | 10 | 50 | 2/4/2/2 |
| idle | 8 987 | 18 004 | 419 | 554 | 27 964 | 8/18/6/7 |

idle nach Herkunft: `idle_raster` 27 309, `hn_austausch` 637, `hn_bericht_52b` 18;
224 davon zusätzlich als `sonderverkehr` gekennzeichnet. 90,0 % der idle-Fenster
stammen aus den beiden Langzeitaufnahmen. Verhältnis Ereignis : idle gepoolt
≈ 1 : 144.

**Problem B, Kandidaten** (`PO/problem_b/kandidaten_gt.csv`): 457 A1-Kandidaten
(439 in Ereignisaufnahmen ≈ 52/h, 18 in Baselines ≈ 0,5/h); nach R1 339 Roots:
197 Ziele mit sicherem Anker, 3 mit unsicherem Anker, 118 Rückstellungen,
18 2-h-Berichte, 3 ohne Referenz. A3: 117 Ziele in B/D (B 78, D 39). A2: 79 Ziele
in C/D.

### 2.5 Trennung von Training, Validierung und Test

| Ebene | Umsetzung | Beleg |
|---|---|---|
| Entwicklungssatz | 43 Aufnahmen; GEN und COMBI in allen Fenster-, Merkmals-, Falten- und Kandidatendateien mit 0 Zeilen | Ausgaben `windows.csv`, `merkmale_roh.csv`, `folds.csv`, `kandidaten_roh.csv`; Code `BW` Z. 174–175, 196–199 |
| Kreuzvalidierung | nach Aufnahme; je Schema jede Aufnahme genau einmal im Test | `BFO` `SCHEMATA` Z. 122–140; `folds.csv` |
| Validierungssatz | **keiner**; Hyperparameter fest. Verschachtelte Wahl nur als Sensitivität in `RB` (Schemata B und pooled) | `TE` Z. 33–35; `RB` Z. 85–87, 123–137 |
| Finale Modelle | auf allen 43 Entwicklungsaufnahmen trainiert; Anwendung auf diese ist ausdrücklich keine Evaluation | `PB/train_final.py`, `PB/train_final_holdout.py`; `FRZ-B` Z. 192–193 |
| Holdout E-W-B-GEN | einmalige Auswertung mit eingefrorenen Artefakten; Sperren über Manifest, Trockenlauf, Tag, sauberen Arbeitsstand | `PB/eval_holdout.py` Z. 219–253, 1060–1105 |
| Stresstest E-COMBI | wie GEN, eigenes Skript | `PB/eval_combi.py` Z. 46–110 |

**Faltenaufbau** (Testaufnahmen je Falte; `folds.csv`):

| Schema / Falte | Test: Ereignisaufnahmen | Test: Baselines |
|---|---|---|
| A/1, A/2 | E-{M,S,W}-A/run01 bzw. /run02 | B-A/01 + B-LONG-A bzw. B-A/02 |
| B/1 … B/4 | E-{M,S,W}-B/runXX | B/1: B-B/01, B-LONG; B/2: B-B/02, B-SESSION/01; B/3: B-B/03, B-SESSION/02; B/4: B-B/04 |
| C/1, C/2 | E-{M,S,W}-C/run01 bzw. /run02 | C/1: B-C/01; C/2: keine |
| D/1, D/2 | E-{M,S,W}-D/run01 bzw. /run02 | B-D/01 bzw. B-D/02 |
| pooled/1 | A/C/D run01 + B run01, run03 (15) | B-A/01, B-B/01, B-B/03, B-C/01, B-D/02, B-LONG-A, B-SESSION/02 |
| pooled/2 | A/C/D run02 + B run02, run04 (15) | B-A/02, B-B/02, B-B/04, B-D/01, B-LONG, B-SESSION/01 |
| pooled_BD/1, /2 | B run01/03 + D run01 bzw. B run02/04 + D run02 | aufgeteilt nach Herkunft |

Folge: In den Einzelschemata A, C, D steht je Klasse **genau ein Trainingsrun mit
3–5 Ereignisfenstern** zur Verfügung; im gepoolten Schema 5 Runs mit 22–25
Fenstern je Klasse. In Falte C/1 stammen alle Trainingsnegative aus
Ereignisaufnahmen. `hn_bericht_52b` fehlt im Training von A/1, B/1, pooled_BD/1.

### 2.6 Bekannte Besonderheiten und potenzielle Störvariablen

| Punkt | Befund | Beleg |
|---|---|---|
| Datum ↔ Konfiguration | Kurze Baselines alle am 14.08.; E-W in B/D 24.–29.08., in A/C 15.–16.09.; B-LONG 19.08., B-LONG-A 16.09. | `run_index.csv`; `PLAN` Z. 227–235 |
| Firmware | Update der Zentrale mit Aktivierungsdatum 26.08.; 20 der 43 Entwicklungsruns beginnen danach; tatsächliche Installation unbelegt | `api_events.csv` (B-LONG) |
| Netzwerkänderung | Gateway-Reparatur (Forwarding, NAT, dnsmasq) am 15.09. vor E-W-A/run01; erhöhte eth0-Wiederholungen in A-Runs am 16.09. notiert | Rohdaten `dataset/events/E-W-A/run01/Analyse_E-W-A_run01.md` Z. 7, 129; `Analyse_E-W-A_run02.md` Z. 61 |
| Uhrendrift | −165 ppm, unkorrigiert; in Langzeitaufnahmen nur Schranke (−147 bis −237 ppm) | Abschnitt 2.1 |
| Sniffer-Verluste | 11 Counter-Lücken (je 1 Frame) der Sensorknoten in 9 Runs, gesperrt; Lücken des Koordinators (14 Frames Baseline, 9 Ereignis) nicht gesperrt; B-B/run01 sperrt 689 s statt eingegrenzter 10,9 s | `zigbee_counter_gaps.csv` (gefiltert); `*_zigbee_zaehler.csv` |
| Unsichere Anker | 4 `zeit_unsicher`, 2 `kein_zigbee` | `events_anker.csv` |
| Sonderintervalle Baselines | 29: sniffer_loss 5, Systemmeldung 6, Update-Download 1 (≈ 13,5 MB in B-LONG), App-Sitzung 2, Client-Fehlerschleife 1 (B-LONG), Cloud-Neuaufbau 4 (u. a. B-B/run02 bei 683,9 s), Verbindung außer Takt 6, Verbindungsversuch 4 | `PO/analysis_new/baseline/baseline_sonderintervalle.csv` |
| 2-h-Supervisionsbericht | 52-B-Frame des Kontakts alle 7201,3 s, Signatur `K>C:52 C>K:43` wie Ereignismeldungen; nur in Langzeit-Baselines (12 + 6) | `prepared/zigbee`; `BL/docs/baseline_analyse_uebersicht.md` Z. 132–136 |
| Batteriemeldung | E-M-D/run02 bei 368,9 s | `events_beobachtungen.csv` |
| Fremdframes | 3 Beacon-Frames in E-W-C/run01 | `analysis_new/events/auffaelligkeiten.csv` |
| Bedienung | ein Bediener, ein Fenster, eine Montage; Labels per Tastendruck nach der Handlung | `PLAN` Z. 252–255; `capture_event_final.sh` Z. 570–575 |
| App-Zustand | nicht hart geprüft | Abschnitt 2.2 |
| Baselines mit App | C/D zusammen nur 0,74 h, kein 2-h-Bericht beobachtet | `run_index.csv`; `FRZ-B` Z. 624–626 |
| Aufnahmeskripte | August-Fassungen nicht versioniert; ältere Runs mit anderem `qc.csv`-Format, ohne `gap_plan.csv` | `git log`; Rohdaten-Dateiliste |

---

## 3. Implementierte Methoden

### 3.1 Pipeline im Überblick

| Stufe | Skript | Ausgabe | Prüfung | Status |
|---|---|---|---|---|
| 0 Metadaten | `extract_fields/extract_metadata.py` | `capture_meta.csv` (SHA-256 je pcap) | `check_capture_meta.py`, `helper_analysis.py` | [I+E] |
| 1 Extraktion ohne Schlüssel | `extract_fields/extract_packets.py` | Paket-CSVs, Manifest (90/90 `-C angreifer`) | `extract_fields/helper.py`; Tests | [I+T] |
| 2a Gültigkeitsfenster | `prepare/build_run_index.py` | `run_index.csv` | `helper_run_index.py` | [I+E] |
| 2b Aufbereitung | `prepare/build_prepared_packets.py` | sortiert, ns, beschnitten, `is_retransmission` | `helper_prepared_packets.py` P1–P15 | [I+E] |
| 3a–3d Referenz | `prepare/build_ground_truth.py`, `build_api_ground_truth.py`, `build_zigbee_ground_truth.py`, `build_eval_reference.py`, `build_busy_intervals.py` | `PO/prepared/ground_truth/*` | `helper_*` (I/J/Z/W/B-Invarianten); Tests | [I+T] |
| Analyse | `NEW_analysis_captures/analyze_baseline.py`, `analyze_events.py` (Kern `analyse_kern.py`) | `PO/analysis_new/*` | – | [I+E] |
| Drift-QC | `analyse_clock_drift.py`, `analyse_drift_sensitivitaet.py`, `models/drift_sensitivitaet_stufe2.py` | `PO/qc/clock_drift/*` | `helper_clock_drift.py` | [I+E] |
| Problem A | `BW`, `BF`, `MFS`, `BFO`, `FB`, `TE`, `RB` | `PO/features/*`, `PO/evaluation/problem_a/*` | md5 in `FRZ-A`; Tests | [I+T] |
| Problem B | `PB/build_candidates*.py`, `classify_candidates.py`, `dedup_eval.py`, `eval_a3.py`, `fusion_a1a3.py`, `fusion_a1a2.py`, `eval_a2.py` | `PO/problem_b/*` | Tests | [I+T] |
| Live | `PB/live_tracker.py`, `live_modell.py`, `live_pi.py`, `live_start.sh`, `replay_test.py` | `PO/problem_b/live*`, `BL/live_logs/*` | Replay; Tests | [I+T] |
| Holdout | `PB/train_final_holdout.py`, `eval_holdout.py`, `eval_combi.py` | `PO/holdout/*` | Manifest, Trockenlauf; Tests | [I+T] |

Ausgaben unter `PO/` sind versioniert (762 Dateien); der Inhalt entspricht dem
committeten Stand.

### 3.2 Vorverarbeitung

- **Gültigkeitsfenster:** Schnittmenge der Zeitbereiche beider Kanäle
  (`build_run_index.py` Z. 110–111); verworfen je Run 0–7,51 s.
- **Aufbereitung:** ganzzahlige ns-Zeitstempel, stabile Sortierung (20
  Rückwärtsschritte < 3,5 µs auf eth0), Beschnitt, Paketindex; Zigbee-Funkwiederholungen
  über (`wpan.src16`, `zbee.sec.counter`) markiert, nicht gelöscht
  (`build_prepared_packets.py` Z. 74–94).
- **eth0-Blöcke** (Analyse E2): Blöcke je TCP-Verbindung, getrennt durch eine
  dienstspezifische Pause aus dem Tal der Abstandsverteilung (443: 1,78 s;
  8444: 0,24 s; DNS 1,33 s); robuste Blockklasse = Nutzlast vom | zum Controller
  ohne Wiederholungen, Toleranz 1 B (`KERN`; Doku
  `BL/docs/baseline_analyse_uebersicht.md`). Je Falte wird die Blockpause neu
  aus Trainingsbaselines gelernt (`FB`).

### 3.3 Ground-Truth-Erzeugung und Ereignissegmentierung

**Referenz** (Stufe 3):

1. Labels aus `labels.csv`; Sensorereignisse und Kontextmarker getrennt.
2. API: `result`-Objekte der Long-Poll-JSONL; Sensordienste ShutterContact,
   VibrationSensor, LatestMotion; Zeit = Empfang am Pi.
3. Zigbee-Referenz: tshark mit Schlüsselprofil, IAS-Zone-Status (Cluster 0x0500);
   Meldung = Bitwechsel; Startannahme Ruhezustand (gekennzeichnet);
   Counter-Lücke = Sprung > 1; `zeit_unsicher` bei Lücke seit letztem Statusframe.
4. Bewertungsreferenz: je Run genau eine Quelle (API, sonst Zigbee); Label ↔
   Meldung gierig nach kleinstem Abstand, eins zu eins, ±15 s; Episoden
   Onset/Restore; induziert, wenn ≤ 5 s davor ein Kontaktwechsel.
5. Abnahme der Zigbee-Referenz gegen die API in 27 B/D-Runs: 234 API- gegen
   232 abgeleitete Meldungen, 231 eins zu eins; Verzug −0,020 / Median 0,107 /
   max. 1,299 s. Gültigkeit der Zigbee-Referenz in A/C wird daraus übertragen
   (in A/C gibt es keine unabhängige Zweitquelle).
6. Sperrintervalle: −60/+150 s um jede Referenzmeldung; volle Spanne jeder
   Counter-Lücke ±60/150 s (`build_busy_intervals.py` Z. 72–73, 131–146). Im
   Entwicklungssatz 401 Intervalle, frei 39,85 h.

**Anker** (`analyze_events.py` `a_ankertabelle` Z. 403–618): je Referenzmeldung
der zeitlich nächste freie Zigbee-Referenzframe gleichen Dienstes und Zustands
innerhalb ±10 s. Damit ist der Anker in allen Konfigurationen ein Funkframe.

**Segmentierung Problem A** (Oracle, `BW`):

- Ereignisfenster: [Anker − 0,5 s, Anker + 4,5 s), nur primäre Zielmeldungen
  (`BW` Z. 165–166, 279–305).
- Folgemeldungen (induzierte Erschütterung, Rückstellung, zweiter
  Bewegungsaustausch) bekommen kein Fenster und sind nie idle.
- Negativfenster nur außerhalb der Sperrintervalle, auch in Testaufnahmen:
  `hn_bericht_52b` (jeder nicht wiederholte 52-B-Frame), `hn_austausch` (erster
  Datenframe eines Austauschs anderer Länge), `idle_raster` (festes 5-s-Raster);
  Vorrang in dieser Reihenfolge, disjunkt, vollständiger Pool ohne Sampling
  (`BW` Z. 346–378, 431–475).
- Auswahlfluss (`PO/qc/windows/windows_auswahlfluss.csv`): Ereignisse 200 → 194
  (3 `zeit_unsicher`, 3 Counter-Lücke); `hn_bericht_52b` 457 → 18 (439 in
  Sperrintervallen der Ereignisaufnahmen); `hn_austausch` 755 → 637;
  `idle_raster` 33 979 → 27 309.

**Segmentierung Problem B** (Kandidatengeneratoren, ohne Referenz):

| Generator | Definition | Beleg |
|---|---|---|
| A1 | Datenframe, 52 B, Sensor → Koordinator, keine Funkwiederholung; Kontext −0,5 bis +4,5 s; Kandidat = Fokus | `PB/build_candidates.py` Z. 17–35, 128–137 |
| R1 | je Knoten: Kandidat < 4,5 s nach letztem Root → `immediate_followup` (verschiebt den Root nicht) | `PB/regeln.py` `R1Knoten` Z. 35–53 |
| B1_trigger | Zustand `shock_active` nach Vorhersage `shock` oder open/close mit `zweiter_52_vorhanden = 1`; ein späterer Root desselben Knotens 29,9–33,6 s nach dem Auslöser wird unterdrückt | `PB/regeln.py` `B1Knoten` Z. 56–109 |
| A3 `lp_zyklus` | vollständige tcp_8444-Verbindung (SYN und Ende), Blockfolge ≠ Leerlaufzyklus des Bezugs; Anker = erster abweichender Block | `KERN` Z. 3473–3518 |
| A3-Folge | `restore` nie Alert; `shock` < 4,5 s nach letztem open/close ist Folge | `PB/regeln_a3.py` `A3Folge` Z. 66–91 |
| A2 G1 `cloud_block` | tcp_443-Block außerhalb der Takt-Verbindungen, nicht angeschnitten, nicht reine Wiederholung, Nutzlast > 0 | `KERN` Z. 3520–3531; `PB/build_candidates_a2.py` Z. 107–113 |
| A2 G2 | G1 und Abstand zum Vorblock < 0,95 × Median der letzten ≤ 5 Abstände derselben Verbindung (ab 3 Abständen) | `PB/regeln_a2.py` Z. 46–93 |
| A2 G3 | G1 und binäre LR auf 6 relativen Merkmalen, p > 0,5 | `PB/eval_a2.py` Z. 122–138, 271 |
| Fusion A1+A3 | Root ↔ A3-Kandidat ±0,5 s, eins zu eins, engstes Paar zuerst; strict: ohne A3 kein Alert; fallback: dann A1 | `PB/regeln_fusion.py` Z. 53–66, 122–131 |

Die Referenz wird erst danach angehängt: A1 nur, wenn der Kandidat exakt der
Ankerframe ist (`PB/eval_candidates.py` Z. 107–137); A2/A3/Fusion über ±0,5 s um
den Zigbee-Anker (`PB/eval_a3.py` Z. 205–248). Test
`test_bewertung_aendert_den_kandidatenstrom_nicht` [I+T].

### 3.4 Merkmale

**Fokus-Regel** (für alle Problem-A-Fenster, ohne Label): Sender des ersten
nicht wiederholten Sensor-Datenframes im Fenster, sonst des ersten Data Requests,
sonst kein Fokus (`BF` Z. 397–406). In allen 849 frame-verankerten Fenstern ist
der Fokus der Ankerframe; in Rasterfenstern 21 589 Data-Request-Fokus, 5 719 ohne
Fokus. In Problem B liefert der Kandidat den Fokus.

**Alle Merkmale** (`BF` `MERKMALE` Z. 215–226; Ausgabe
`PO/features/_roh/merkmale_spalten.csv`). Abkürzungen: K = Kern, K+A = Kern +
Abstand (freigegebene A1-Hauptvariante), H = History.

| Merkmal | Gruppe | Definition (Code-Zeile `BF`) | NaN-Regel | Verfügbarkeit | im Modell | je Falte gelernt | genutzt in |
|---|---|---|---|---|---|---|---|
| `n_k2c_52` | a1_kern | Datenframes Fokus → Koordinator mit 52 B (409–412) | nie; 0 ohne Fokus | offline+live | ja | nein | alle A1-Varianten, Fusion; D7 |
| `n_k2c_51` | a1_kern | dto. 51 B (412) | dto. | offline+live | ja | nein | dto.; D7 |
| `n_k2c_43` | a1_kern | dto. 43 B (413) | dto. | offline+live | ja | nein | dto. |
| `n_k2c_sonst` | a1_kern | dto. andere Länge (414) | dto. | offline+live | ja | nein | dto. |
| `n_c2k_43`, `n_c2k_48`, `n_c2k_sonst` | a1_kern | Datenframes Koordinator → Fokus je Länge (424–427) | dto. | offline+live | ja | nein | dto. |
| `zweiter_52_vorhanden` | a1_kern | ≥ 2 52-B-Frames des Fokus im Fenster (415) | dto. | offline+live | ja | nein | dto.; B1 |
| `n_polls` | a1_kern | Data Requests des Fokus (430–432) | dto. | offline+live | ja | nein | dto. |
| `erster_poll_s` | a1_kern | Fokus bis erster Data Request danach (435–437) | NaN ohne Fokus/Poll | offline+live | ja | nein | dto. |
| `poll_abstand_median_s` | a1_kern | Median der Poll-Abstände, ab 2 Polls (433–434) | NaN bei < 2 Polls | offline+live | ja | nein | dto. |
| `n_ack_pending` | a1_kern | Polls, deren erster passender ACK (≤ 100 ms) das Pending-Bit trägt (329–337, 432) | nie | offline+live | ja | nein | dto. |
| `zweiter_52_abstand_s` | a1_ablation_abstand | Fokus bis zweiter 52-B-Frame (422–423) | NaN bei < 2 Frames | offline+live | ja | nein | K+A, K+A+H |
| `dt_voriger_52_s` | a1_history | Rückblick ≤ 65 s zum vorigen 52-B-Frame desselben Knotens (449–456) | NaN ohne Treffer | offline+live | ja | nein | nur Ablation |
| `voriger_52_im_rueckblick` | a1_history | 1/0, NaN bei unvollständigem Rückblick (452–458) | – | offline+live | ja | nein | nur Ablation |
| `nachlauf_ende_s`, `nachlauf_zensiert` | a1_nur_qc | Poll-Kette nach dem Fokus (438–447) | – | – | **nein** | nein | keine (im Fenster praktisch konstant) |
| `a2_n_kandidaten` | a2 | Cloud-Kandidaten mit Beginn im Fenster (473–475) | nie | offline_oracle_only | ja | **ja** | a2_* |
| `a2_kandidat_in_toleranz` | a2 | Cloud-Kandidat in Fensteranker ±0,5 s (476–480) | nie | offline_oracle_only | ja | ja | a2_*; D7 |
| `a2_nutzlast_vom`, `a2_nutzlast_zum` | a2_signatur | Nutzlast des nächsten Cloud-Kandidaten (478–480) | NaN ohne Kandidat | offline_oracle_only | **nein** | ja | nur D7-Signaturbaseline (1-NN) |
| `fusion_a2_bei_fokus` | fusion | Cloud-Kandidat in Fokus ±0,5 s (481–483) | NaN ohne Fokus | offline+live | ja | ja | fusion_a1a2_*; Problem B A1+A2 |
| `fusion_a3_bei_fokus` | fusion | Long-Poll-Kandidat in Fokus ±0,5 s (484–487) | NaN ohne Fokus/8444 | offline+live | ja | ja | fusion_a1a3_* |
| `a3_nutzlast_bei_fokus` | a3_regel | Nutzlast des nächsten Long-Poll-Kandidaten ±0,5 s (488–489) | NaN ohne Kandidat | offline+live | **nein** | ja | nur Regel d7_a3 |

**Freigegebene A1-Hauptvariante „Kern + Abstand“** (13 Merkmale, auch Problem B
und Live): die 12 Kernmerkmale + `zweiter_52_abstand_s` (`FRZ-A` Z. 80–84;
`PO/features/a1_pooled/manifest.json`).

**Problem B, A2-G3-Merkmale** (`PB/regeln_a2.py` Z. 51–53): `rel_abstand`,
`rel_nutzlast_vom`, `rel_nutzlast_zum`, `rel_pakete`, `rel_dauer`, `rel_tls23`
(jeweils relativ zum Median der Verbindungshistorie).

**Problem B, A3:** Nutzlast des abweichenden Blocks (Bytes vom | zum Controller)
→ exaktes Nachschlagen in der je Falte gelernten Tabelle. Tabelle aus allen
Entwicklungsruns: 1004 B open, 1006 B close, 1037/1818 B motion, 1060/1841 B
shock, 1054/1835 B restore (`PO/problem_b/a3/tabelle_alle_entwicklungsruns.csv`).

**Verboten und durchgesetzt:** Adressen, EUI, PAN, IP, Trial- und Runnummer,
Datum, Konfiguration, Ground-Truth-Zeiten, Referenzquelle, API-Inhalt
(`PLAN` Z. 155–175; `BF` Z. 556–561; `MFS` Z. 163–165; `TE` Z. 121–122).

### 3.5 Klassifikatoren und Baselines

| Verfahren | Typ | Parameter | Einsatz | Beleg |
|---|---|---|---|---|
| D7 Regelbaseline A1 | feste Blätter, Blattklasse = größtes Trainingsgewicht; Gleichstand/leer → idle | Blätter: 1 `n_k2c_52 = 0`; 2 `n_k2c_51 ≥ 1`; 3 `n_k2c_52 ≥ 2`; 4 sonst | Problem A und B | `TE` Z. 137–152 |
| D7 gelernt (alle 12 A1-Falten) | Blatt 1 → idle, 2 → motion, 3 → window_open, 4 → shock; **window_close wird nie vorhergesagt** | – | – | `PO/evaluation/problem_a/d7_blaetter.csv` |
| D7 A2 | 1-NN auf `a2_nutzlast_vom` | – | Problem A | `TE` Z. 193–219 |
| d7_a3 | exaktes Nachschlagen von `a3_nutzlast_bei_fokus`, unbekannt → idle | – | Problem A, Sicht A1+A3 | `TE` Z. 222–243 |
| Logistische Regression (Hauptmodell) | multinomial über Standardwerte (lbfgs, L2) | C = 1, max_iter 5000, `sample_weight`, Median-Imputation und Standardisierung je Trainingsfalte | Problem A, B, Live | `TE` Z. 127, 356–380 |
| Random Forest (sekundär) | – | 500 Bäume, min_samples_leaf 2, max_features sqrt, max_depth None, Seed 20261002, `sample_weight` | Problem A, B | `TE` Z. 124–126, 381–384 |
| RegelA3 | Nachschlagetabelle Nutzlast → Meldungsart, je Falte aus Trainingskandidaten, unbekannt → kein Alert | – | Problem B A3 | `PB/regeln_a3.py` Z. 42–63; `PB/eval_a3.py` Z. 306–315 |
| RegelA2 | Klassenstufe für A2-Kandidaten aus Problem-A-Fenstern der Falte | – | Problem B A2 | `PB/eval_a2.py` Z. 157–194 |
| G3 | binäre LR (L2, C = 1, balanciert) | Schwelle p > 0,5 | Problem B A2 | `PB/eval_a2.py` Z. 122–138 |
| Fusion A1+A3 | Regel strict / fallback | – | Problem B | `PB/regeln_fusion.py` |

**Gewichtung:** klassenbalanciert, Gewicht = 1 / (5 · Trainingsfenster der
Klasse); `w_fit = w · n_train` (`BFO` Z. 209–210; `TE` Z. 343–349). Rasterfenster
tragen 92–98 % des idle-Gewichts, Langzeitaufnahmen 86–97 %
(`PO/qc/folds/folds_idle_gewicht.csv`). Eine run-balancierte Gewichtung ist
berechnet, aber von keinem Modell verwendet [I].

**Schwellen:** Keine Schwelle auf Modellwahrscheinlichkeiten; `predict_proba`
gespeichert, nicht kalibriert (`PB/classify_candidates.py` Z. 27–30).

### 3.6 Hyperparameteroptimierung

- **Hauptlauf: keine.** Feste Werte, keine Auswahl über äußere Testfalten
  (`TE` Z. 33–35; `PLAN` Z. 684–691).
- **Sensitivität** (`RB`, nur Sicht A1, Variante K+A, Schemata B und pooled):
  LR C ∈ {0,1; 1; 10}, RF min_samples_leaf ∈ {1; 2; 5}; RF-Seeds 1–5.
- **Verschachtelte Wahl** (`RB` Z. 123–137, 243–247): innen Leave-one-group-out
  über Konfiguration × Runnummer in der äußeren Trainingsfalte; Ergebnis nur
  beschreibend, Hauptwerte nicht geändert (`FRZ-A` Z. 207–221).

### 3.7 Modellbewertung

| Kennzahl | Definition | Wo | Beleg |
|---|---|---|---|
| Macro-F1 (Problem A) | F1-Mittel über 5 Klassen **inkl. idle**, OOF | Problem A | `TE` Z. 261–276 |
| Recall/Precision je Klasse, Konfusion | OOF | Problem A, B | `metriken_klasse.csv`, `konfusion.csv` |
| idle je Herkunft | Anteil als idle erkannter Negativfenster je Herkunft | Problem A | `idle_gruppen.csv` |
| Candidate Recall A1 | Ziel (Anker ok) hat einen Kandidaten **am Ankerframe**; laut Code ausdrücklich keine Erkennungsrate | Problem B | `PB/eval_candidates.py` Z. 38–42 |
| Candidate Recall A2/A3 | Ziel hat Kandidat ±0,5 s um den Anker | Problem B | `PB/eval_a3.py` Z. 372–381 |
| Macro-F1 Ereignisebene | F1-Mittel über 4 Zielklassen; TP = Ziel-Root mit richtiger Klasse gemeldet; Precision-Nenner = alle Meldungen der Klasse; `ziel_unsicher` ausgenommen | Problem B | `PB/dedup_eval.py` Z. 42–50, 124–138 |
| Fehlalarm (Teil 1, A1-Dedup) | Meldung an einem Nicht-Ziel-Root; falsche Klasse am Ziel zählt **nicht** | A1 B0/B1 | `PB/dedup_eval.py` Z. 51 |
| Fehlalarm (übrige Teile, Holdout) | jeder Alert, der kein richtig gemeldetes Ziel ist; falsche Klasse zählt | A3, Fusion, A2, GEN, COMBI | `PB/eval_a3.py` Z. 408–416 |
| Fehlalarme je h / Tag | Meldungen auf Baselines / Baseline-Stunden | Problem B | `PB/dedup_eval.py` Z. 52–57 |
| Latenz | A1 fest 4,6 s (Kontext + ACK-Frist); A3/A2: Blockende + Blockpause − Zigbee-Anker, zwei Uhren, unkorrigiert | Problem B | `PB/live_tracker.py` Z. 70; `PB/eval_a3.py` Z. 59–68 |
| Macro-F1_observed | F1-Mittel nur über Klassen mit ≥ 1 Ziel im ausgewerteten Run | GEN, COMBI | `PB/eval_holdout.py` Z. 46–51 |
| Wilson 95 % | für Candidate Recall und Recall | GEN, COMBI | `PB/eval_holdout.py` Z. 202–212 |

Für A1 B1_trigger gepoolt ergeben die beiden Fehlalarmdefinitionen 37 bzw. 64
(`FRZ-B` Z. 575–577).

### 3.8 Beobachtungsmodalitäten

| Modalität | Problem A | Problem B | Konfigurationen mit Ereignisbezug | Verfahrensart |
|---|---|---|---|---|
| Zigbee (A1) | 13 Fenstermerkmale; D7, LR, RF | Kandidaten, R1, LR/RF/D7, B0/B1 | A, B, C, D | ML + Regeln |
| Ethernet Cloud tcp_443 (A2) | 2 Merkmale; D7, LR, RF | G1, G2, G3 + RegelA2 | nur C/D ereignisgekoppelt beobachtet | Regel + ML |
| Ethernet lokal tcp_8444 (A3) | d7_a3 (Sicht A1+A3) | lp_zyklus + RegelA3 + Folge-Regel | nur B/D | Regel |
| A1+A2 | 13 + 1 Merkmal; D7, LR, RF | dto. auf Roots | alle | ML |
| A1+A3 | 13 + 1 Merkmal; D7, d7_a3, LR, RF | strict/fallback | B/D | Regel |
| Live (Pi) | – | nur A1 (B0, B1_trigger) | Läufe in B | ML + Regeln |

---

## 4. Nachgewiesene Ergebnisse

Alle Entwicklungsergebnisse sind OOF auf dem Entwicklungssatz. Zahlen stammen
aus den genannten Ausgabedateien; die Doku-Angaben in `FRZ-A`, `FRZ-B` und den
Teil-Dokus stimmen damit überein, sofern nicht anders vermerkt.

### V1 Aufbereitung und Referenz

| | |
|---|---|
| **Zweck** | Belastbare, schlüssellose Beobachterdaten und unabhängige Bewertungsreferenz |
| **Daten** | alle 45 Aufnahmen (Referenz und Zählungen der Thesis beziehen GEN/COMBI ein) |
| **Verfahren** | Stufen 0–3d (Abschnitt 3.2, 3.3) |
| **Ergebnisse** | 444 914 Pakete nach Beschnitt; Abnahme Zigbee- gegen API-Referenz 231 von 234/232 eins zu eins, Verzug Median 0,107 s; 11 Counter-Lücken im Entwicklungssatz; je Run genau eine Referenzquelle; keine Sensormeldung in Baselines |
| **Nachweis** | `PO/prepared/*`; Helper-Skripte unter `BL/analysis_pipeline/prepare/` (heute nicht ausgeführt; laut Doku vom 15.10. Exit 0); Tests `test_rohdaten_vollstaendig`, `test_extraktion_ohne_schluessel`, `test_zigbee_gt_vollstaendig_entschluesselt`, `test_eval_reference_eine_quelle_je_run`, `test_counter_luecken_gesperrt`, `test_baselines_ereignisfrei` heute bestanden |
| **Status** | [I+T] |

### V2 Verkehrscharakterisierung (FF1.1)

| | |
|---|---|
| **Zweck** | Hintergrundverkehr und ereignisbezogenen Verkehr je Kanal und Konfiguration beschreiben; Grundlage der Merkmale |
| **Daten** | 13 Baselines (`analyze_baseline.py`), 30 Ereignisaufnahmen (`analyze_events.py`) |
| **Verfahren** | deskriptiv: Takte, Frame-Längen, Austauschsignaturen, Zählerkontinuität, Blockstruktur, Kandidatenraten, Kanalkopplung, Konfigurationsvergleich (F2) |
| **Ergebnisse** | Poll-Takt Kontakt 7,50 s, Bewegungsmelder 15,02 s, in allen Runs gleich; 443-Lebenszeichen 10,00 s; 8444-Long-Poll-Zyklus 31,31 s; 2-h-Bericht 7201,3 s. A1-Kandidaten (52 B) je h: Baseline 0,0–0,48, Ereignisaufnahmen 51–53. A3-Kandidaten mit Ereignisnutzlast: Baseline 0 von 79, Ereignis 156 von 156 (B) bzw. 78 von 79 (D). Kopplung A1 → A3 (±0,5 s): Baseline 0 von 12, Ereignis 0,88. A2-Kandidat am Anker (±0,5 s): A/B 0 von 231, C 0,81, D 0,89 (Zufallsniveau 0,05). Konfigurationsvergleich der kurzen Baselines (trennt = Wertebereiche disjunkt und Median-Unterschied ≥ 5 %): App-Achse Zigbee 0/9, A2 6/14, A3 (B gegen D) 2/8; Client-Achse Zigbee 0/9, A2 0/15 |
| **Nachweis** | `PO/analysis_new/baseline/baseline_takte.csv`, `baseline_koinzidenz.csv`, `baseline_konfiguration.csv`; `PO/analysis_new/events/events_vergleich.csv`; Doku `BL/docs/baseline_analyse_uebersicht.md`, `ereignis_analyse_uebersicht.md` |
| **Status** | [I+E]; Baseline C/D nur 0,74 h |

### V3 Uhrendrift und Sensitivität

| | |
|---|---|
| **Zweck** | Einfluss der unkorrigierten Zeitbasen auf Cross-Layer-Aussagen |
| **Verfahren** | Theil-Sen-Steigung je Run (Offset eth0/Pi − Zigbee gegen Zeit); Varianten V0–V3 und Schranken; Stufe 2: Problem-A-Sichten A2, A1+A2, A1+A3 mit driftkorrigierten eth0-Merkmalen neu bewertet (`models/drift_sensitivitaet_stufe2.py`, ~12,5 min) |
| **Ergebnisse** | 14 belastbare Fits, Median −165,1 ppm; Kopplung A3 ±0,5 s 225/228 in allen Varianten, A2 130/153 unverändert; größte Macro-F1-Änderung 0,022; „77 % der A3-Blöcke vor dem Funkframe“ war Drift (korrigiert Median +0,016 s) |
| **Nachweis** | `PO/qc/clock_drift/*`, `…/sensitivitaet/stufe2/*`; Doku `BL/docs/clock_drift_qc.md` |
| **Status** | [I+E]; lange Aufnahmen nur mit angenommener Drift |

### V4 Problem A – Hauptlauf (alle Sichten)

| | |
|---|---|
| **Zweck** | Separierbarkeit der Aktionen bei bekannten Zeitpunkten (keine Live-Raten, `FRZ-A` Z. 7–10) |
| **Daten** | 28 158 Fenster, 18 Sets (Abschnitt 2.4) |
| **Modelle/Merkmale** | D7, LR, RF; Variante „kern“ (12 A1-Merkmale bzw. Sichtmerkmale) |
| **Evaluation** | OOF nach Aufnahme; Macro-F1 über 5 Klassen |
| **Nachweis** | `PO/evaluation/problem_a/metriken_set.csv` (Dateizeile in Klammern), `metriken_klasse.csv`, `konfusion.csv`, `idle_gruppen.csv`, `vorhersagen.csv` (md5 wie `FRZ-A`) |
| **Status** | [I+T] |

Macro-F1 (5 Klassen):

| Sicht | Modell | A | B | C | D | pooled | pooled_BD |
|---|---|---|---|---|---|---|---|
| a1 | d7 | 0,675 | 0,685 | 0,721 | 0,693 | 0,690 (46) | – |
| a1 | lr | 0,751 | 0,753 | 0,737 | 0,762 | 0,768 (47) | – |
| a1 | rf | 0,681 | 0,804 | 0,609 | 0,668 | 0,749 (48) | – |
| a2 | d7 | 0,200 | 0,200 | 0,738 | 0,806 | 0,493 | – |
| a2 | lr | 0,203 | 0,015 | 0,346 | 0,414 | 0,300 | – |
| a2 | rf | 0,006 | 0,006 | 0,378 | 0,414 | 0,339 | – |
| fusion_a1a2 | lr | 0,751 | 0,753 | 0,747 | 0,762 | 0,773 | – |
| fusion_a1a2 | rf | 0,681 | 0,788 | 0,672 | 0,668 | 0,757 | – |
| fusion_a1a3 | d7_a3 | – | 0,995 | – | 0,989 | – | 0,986 |
| fusion_a1a3 | lr | – | 0,722 | – | 0,751 | – | 0,740 |
| fusion_a1a3 | rf | – | 0,813 | – | 0,668 | – | 0,772 |

A2-Modelle sind in A/B entartet (kein ereignisgekoppelter Folgeverkehr ohne App;
`FRZ-A` Z. 173–174). Negative je Herkunft, a1_pooled: `hn_bericht_52b` 0 von 18
als idle (alle Modelle), `hn_austausch` 630/630, `idle_raster` 27 092/27 092,
`sonderverkehr` 224/224. Nur d7_a3 erkennt die 12 2-h-Berichte in B/D als idle.

### V5 Problem A – Ablationen A1

| | |
|---|---|
| **Zweck** | Beitrag der Merkmalsgruppen Abstand und History |
| **Verfahren** | wie V4, Sicht a1, Varianten K, K+A, K+H, K+A+H |
| **Ergebnisse** (pooled, LR \| RF, Macro-F1 / CLOSE-Recall) | K 0,768/0,31 \| 0,749/0,38; K+A **0,866/0,63** \| 0,834/0,63; K+H 0,891/0,81 \| 0,873/0,75; K+A+H 0,933/1,00 \| 0,943/0,98 |
| **Per Klasse, LR pooled K+A** | open P/R 0,957/0,898; close 0,833/0,625; motion 1/1; shock 0,554/0,920; idle 1,000/0,999 |
| **Konfusion LR pooled K+A** (Zeile = wahr) | close → shock 16, close → open 2; open → shock 4, open → close 1; shock → close 4; idle → shock 17, idle → close 1 (alle 18 = 2-h-Berichte) |
| **Schließen nach zweitem 52-B-Frame** | ohne (26): 9 close, 16 shock, 1 open; mit (22): 21 close, 1 open |
| **Ohne idle gerechnet** (eigene Nachrechnung aus `vorhersagen.csv`) | LR pooled 0,833 (statt 0,866), RF 0,792 (0,834), D7 0,613 (0,690), LR B 0,801 (0,841), LR A 0,755 (0,804) |
| **Nachweis** | `PO/evaluation/problem_a/ablation_*/metriken_set.csv`, `metriken_klasse.csv` Z. 67–71, `konfusion.csv` Z. 117–128 |
| **Status** | [I+E]; Variante K+A danach als Hauptvariante freigegeben (`FRZ-A` Z. 14–16) |

Macro-F1 K+A je Set (LR | RF | D7): A 0,804 | 0,714 | 0,675; B 0,841 | 0,826 |
0,685; C 0,870 | 0,762 | 0,721; D 0,899 | 0,762 | 0,693; pooled 0,866 | 0,834 |
0,690.

### V6 Problem A – Robustheit

| | |
|---|---|
| **Zweck** | Stabilität von Modellwahl und Hyperparametern (nur K+A) |
| **Ergebnisse** | RF Seeds 1–5 pooled 0,838 (0,838–0,842), D 0,794 (0,762–0,817); LR pooled C = 0,1/1/10: 0,880/0,866/0,844; RF min_samples_leaf 1/2/5 pooled: 0,827/0,834/0,852; verschachtelt: LR B 0,839, pooled 0,872; RF B 0,826, pooled 0,852. CLOSE-Recall in kleinen Sets hängt an 5–10 Fenstern |
| **Nachweis** | `PO/evaluation/problem_a/robustheit/seeds_oof.csv`, `sensitivitaet.csv`, `nested_oof.csv`, `nested_aussen.csv` |
| **Status** | [I+E] |

### V7 Problem B – A1-Kandidaten und R1

| | |
|---|---|
| **Zweck** | Ereignisse im Strom ohne bekannte Zeitpunkte finden |
| **Daten** | 43 Runs, 120 025 Zigbee-Frames |
| **Ergebnisse** | 457 Kandidaten; Candidate Recall 200/200 (197 ok + 3 unsicher), **definitorisch, da Kandidat = Ankerframe**; R1: 118 Folgekandidaten (68 induziert, 49 zweiter Bewegungsaustausch, 1 Rückstellung, 0 Ziele) → 339 Roots; Rückstellungsabstand Median 30,012 s, max 33,52 s |
| **Nachweis** | `PO/problem_b/kandidaten_roh.csv`, `kandidaten_gt.csv`, `kandidaten_recall.csv`, `kandidaten_d2.csv`; Tests `test_r1_unterdrueckt_kein_zielereignis`, `test_kandidatenstrom_ohne_referenz_und_adressen` |
| **Status** | [I+T] |

### V8 Problem B – A1-Klassifikation und Deduplikation

| | |
|---|---|
| **Zweck** | Klasse der Roots bestimmen; Folgemeldungen ohne Referenz unterdrücken |
| **Modelle** | Training je Falte auf den **Problem-A-Fenstern** (inkl. sauberem idle) der Trainingsruns, Anwendung auf Roots der Testruns; Selbsttest reproduziert die eingefrorenen Problem-A-Vorhersagen |
| **Evaluation** | OOF mit Problem-A-Falten; Macro-F1 über 4 Zielklassen; Fehlalarme je Baselinestunde |
| **Nachweis** | `PO/problem_b/klassifikation/*`, `PO/problem_b/dedup/*`; `FRZ-B` Abschnitt 3 |
| **Status** | [I+T] |

Gepoolt, LR:

| Größe | B0 | B1_trigger | B1_previous_root (Sensitivität) |
|---|---|---|---|
| Rückstellungen unterdrückt (von 118) | 0 | 101 | 111 |
| Ziele fälschlich unterdrückt | 0 | 2 | 2 |
| Meldungen | 336 | 232 | 222 |
| Fehlalarme (Def. Teil 1) | 139 | 37 | 27 |
| davon 2-h-Bericht | 18 | 18 | 18 |
| Macro-F1 (4 Klassen) | 0,735 | 0,807 | 0,818 |
| Fehlalarme Baselines je h / Tag | 0,465 / 11,2 | 0,465 / 11,2 | 0,465 / 11,2 |

Recall | Precision je Klasse (B1_trigger): open 0,90 | 0,96; close 0,61 | 0,83;
motion 1,00 | 1,00; shock 0,90 | 0,45. Je Konfiguration (Macro-F1 B0 → B1_trigger):
A 0,665 → 0,728; B 0,714 → 0,790; C 0,769 → 0,859; D 0,752 → 0,815. RF
0,694 → 0,760; D7 0,537 → 0,610.

Von 339 Roots sagt das Modell nur 3 als `idle` voraus (336 Meldungen in B0):
Rückstellungen 0 von 118 als idle (110 shock), 2-h-Berichte 0 von 18. Die
Unterdrückung von Nicht-Zielen leisten damit fast ausschließlich die Regeln R1
und B1 (`klassifikation/nichtziele.csv`).

### V9 Problem B – A3 allein

| | |
|---|---|
| **Daten** | B (4 Falten), D (2), „B+D combined“ (Schema pooled_BD); 117 Ziele, 25,98 h Baseline |
| **Ergebnisse** | Candidate Recall 115/117; Macro-F1 B 0,974, D 0,987, B+D 0,975; 117 Alerts, 114 richtig, 3 Fehlalarme; 0 Alerts auf Baselines (79 Baseline-Kandidaten, 73 davon in der Client-Fehlerschleife, alle `unknown`); Latenz Median 0,248 s (0,30–0,31 s mit Driftvarianten), max. 0,80–0,85 s; induzierte Erschütterung 38/39 als Folge, Rückstellung 71/71 nie Alert |
| **Nachweis** | `PO/problem_b/a3/zusammenfassung.csv`, `generator.csv`, `klassen.csv`, `latenz_drift.csv`, `label_zigbee_pruefung.csv` (18/18 Runs identisch), `folge_zigbee_pruefung.csv`; `BL/docs/problem_b_a3.md`; Tests `test_a3_*` |
| **Status** | [I+T]; Abweichung Doku „höchstens 4,5 s“ ↔ Code `< 4,5 s` (`PB/regeln_a3.py` Z. 83–84). Nicht untersucht: ab wann die Bedingung „vollständige Verbindung (mit Ende)“ live erfüllt ist |

### V10 Problem B – Fusion A1+A3

| | |
|---|---|
| **Daten** | B+D: 117 Ziele, 202 Roots, 26,0 h Baseline |
| **Ergebnisse** | A1 B1_trigger 0,801 (99 richtig / 41 FA); **strict 0,987** (114 / 0 FA, 3 Ziele ohne Alert, 0 Alerts auf Baselines); **fallback 0,953** (117 / 14 FA = 12 2-h-Berichte + 2 ohne Referenz, 0,46 Alerts/h Baseline). B: 0,987 / 0,932; D: 0,987 / 1,000. A3 korrigiert 16 falsche A1-Klassen (u. a. 10 Schließen). Kausale Zuordnung = gierige Zuordnung, 0 Wettbewerb |
| **Nachweis** | `PO/problem_b/fusion_a1a3/zusammenfassung.csv`, `latenz.csv`, `zuordnung_qc.csv`, `wechsel.csv`; Tests `test_fusion_*` |
| **Status** | [I+T] |

### V11 Problem B – Fusion A1+A2

| | |
|---|---|
| **Ergebnisse** | `fusion_a2_bei_fokus` ist an allen Roots in A/B 0, in C/D fast überall 1 (auch an allen 47 Rückstellungen). LR B1_trigger Macro-F1 A1 → Fusion: A, B, C, D, C+D identisch; pooled 0,807 → 0,794 (168 → 166 richtig, 64 → 68 FA). RF D 0,679 → 0,741, pooled 0,760 → 0,782 |
| **Nachweis** | `PO/problem_b/fusion_a1a2/selbsttest.csv` (12/12 Falten, 424/424 Roots), `kontext.csv`, `zusammenfassung.csv`; `BL/docs/problem_b_a1a2.md` |
| **Status** | [I+T]; als Negativbefund eingefroren |

### V12 Problem B – A2 allein

| | |
|---|---|
| **Daten** | C+D: 79 Ziele, 0,74 h Baseline; G1 zusätzlich alle Konfigurationen |
| **Ergebnisse** | Candidate Recall G1/G2/G3: 75/57/58 von 79; Kandidaten ohne Referenz 533/17/35; Baseline-Kandidaten je h 176/2,7/5,4; Macro-F1 0,329/0,449/0,410; richtig 52/40/39, FA 289/73/86; G3 PR-AUC 0,80. G1 in A/B: 0 von 118 Zielen; G1 pooled Macro-F1 0,210. RegelA2: Rückstellungen und induzierte Erschütterungen werden shock |
| **Nachweis** | `PO/problem_b/a2/zusammenfassung.csv`, `g3_pr.csv`, `regel_a2.csv`, `verfehlt.csv`; `BL/docs/problem_b_a2.md` |
| **Status** | [I+T]; Offline-Replay, da `takt_verbindung` den häufigsten DNS-Namen der gesamten Aufnahme nutzt (nicht kausal, `FRZ-B` H.4) |

### V13 Finale Modelle, Live-Export, Replay

| | |
|---|---|
| **Zweck** | technische Übertragbarkeit in den Streaming-Betrieb (keine Evaluation) |
| **Ergebnisse** | LR K+A auf allen 28 158 Fenstern (SHA-256 `71251366…`); JSON-Parameterdatei mit numpy-Prädiktor; Replay 43 Runs, 120 025 Frames, 457 Kandidaten, 339 Roots: Kandidaten, R1, Merkmale, Vorhersagen, B0, B1 mit 0 Abweichungen gegen offline |
| **Nachweis** | `PO/problem_b/live_modell/manifest.json`, `lr_kern_abstand_parameter.json`; `PO/problem_b/live/replay_vergleich.json`; Tests `test_replay_streaming_gleich_offline`, `test_live_parameterdatei_ist_das_pickle` |
| **Status** | [I+T]; der Pickle-gegen-JSON-Vergleich auf 28 158 Fenstern ist nur als Konsolenausgabe belegt |

### V14 Live-Läufe auf dem Raspberry Pi (nur A1)

| Lauf (`BL/live_logs/`) | Zweck | Handlungen | Befund |
|---|---|---|---|
| `20261002_091552_funktion` | Kurzlauf, abgebrochen | – | 1 Root; in der Doku nicht aufgeführt |
| `20261002_091803_funktion` | Funktionstest | 11 (3 open, 3 close, 3 shock, 2 motion) | 11/11 richtig; 9 Rückstellungen: B0 meldet alle, B1 unterdrückt alle; alle 3 Schließen mit zweitem 52-B-Frame |
| `20261004_122733_smoke` | Kette mit Mitschnitt | 2 | open, close richtig; Nachspielen identisch |
| `20261004_132716_close_stress` | 4 × OPEN,10 s,CLOSE,10 s,OPEN,10 s,CLOSE | 16 | erstes Öffnen je Segment richtig (4/4); alle 12 Handlungen im aktiven Vibrationszustand (8 Schließen, 4 Öffnen) ohne zweiten 52-B-Frame als shock (0/12). Die Doku nennt hier fälschlich „6 Schließen und 6 Öffnen“ (`BL/docs/problem_b_live_beobachtungen.md`, Abschnitt Stresslauf); Plan `PB/testplaene/close_stress.csv` und `abgleich.csv` ergeben 8 + 4 |

Technisch: 0 Parserfehler, Entscheidungslatenz 4,65–5,05 s. Ausdrücklich keine
Evaluation (`BL/docs/problem_b_live_beobachtungen.md` Z. 4–6). **Nicht
durchgeführt:** normaler CLOSE-Test (`PB/testplaene/close_normal.csv`) und
12-h-Leerlauf; damit gibt es keine Live-Fehlalarmrate. Status: [I+E].

### V15 Holdout E-W-B-GEN (einmalig, 05.10.2026)

| | |
|---|---|
| **Daten** | 1 Run, Konfiguration B, 0,30 h, 10 Ziele (5 open, 5 close), keine Baseline; aufgenommen 15.09. |
| **Verfahren** | eingefrorene Artefakte (primary = pooled, secondary = B); Macro-F1_observed über {open, close}; erste Öffnung abgebrochen (Rohdatenpfad), technischer Rerun |
| **Ergebnisse** | A1 pooled LR B1_trigger 6/10 [Wilson 0,31–0,83], 4 FA, 0,750; RF 7/10, 0,820; B-LR 7/10; D7 3/10, 0,273; A1+A2 wie A1; A2 G1 0/10 (kein Kandidat); A3 9/10, 1 FA, 0,945; A1+A3 strict 9/10, 0 FA; fallback 10/10, 0 FA. Candidate Recall A1 10/10. Alle 4 A1-Fehler ohne zweiten 52-B-Frame |
| **Nachweis** | `PO/holdout/gen_technischer_rerun_rohdatenpfad/kennzahlen.csv`, `klassen.csv`, `lauf.json`; `BL/docs/problem_b_gen.md`; `BL/docs/holdout_protokoll.md`; Test `test_holdout_gen_eingefroren` |
| **Status** | [I+T]; Integrität siehe 5.8 |

### V16 Stresstest E-COMBI (einmalig, 06.10.2026)

| | |
|---|---|
| **Daten** | 1 Run, B, 0,37 h, 4 Durchgänge OPEN → MOTION → CLOSE in dichter Folge; 11 sichere Ziele (4 open, 4 close, 3 motion) + 1 unsicher; aufgenommen 18.08. |
| **Ergebnisse** | A1 alle 12 Modell-/Variantenkombinationen identisch: 7/11, Macro-F1_observed 0,667; open 4/4, motion 3/3, **close 0/4** (alle shock, 12,6–16,1 s nach dem Öffnen, im aktiven Vibrationszustand, kein zweiter 52-B-Frame); B1 unterdrückt 4/4 Rückstellungen; A2 0 Kandidaten; A3 und A1+A3 strict/fallback 11/11, 0 FA, Latenz Median 0,24 s |
| **Nachweis** | `PO/holdout/combi/kennzahlen.csv`, `klassen.csv`, `oeffnung.json`; `BL/docs/problem_b_combi.md`; Test `test_combi_eingefroren` |
| **Status** | [I+T] |

### V17 Invariantentests (heute)

`BL/tests/test_invarianten.py`: 58 Tests, heute 58 bestanden, Exit 0, 100 s
(Ausgabe nur in dieser Sitzung, keine Ergebnisdatei im Repo). Abgedeckt:
Rohdaten, schlüssellose Extraktion, Referenz, Sperren, Fenster, Kandidatenstrom,
R1/B1, OOF, A2/A3/Fusion, Live/Replay, Holdout-Sperren und -Einfrierung.
Lücken: Abschnitt 5.9.

---

## 5. Grenzen und Risiken

### 5.1 Übersicht

| Risiko | Befund | Beleg | Einordnung |
|---|---|---|---|
| Leakage zwischen Aufnahmen | jede Aufnahme je Schema genau einmal im Test; keine Fenster/Kandidaten einer Aufnahme in Training und Test; Abbruchprüfungen im Code | `folds.csv`, `gewichte.csv`, `klassifikation/vorhersagen.csv`; `BFO` Z. 185–189, 262–271; `TE` Z. 312–317 | **widerlegt** |
| Leakage beim Anpassen | Imputation, Skalierung, Gewichte, Bezug, A3-Tabelle, RegelA2, G3 je Trainingsfalte | `TE` Z. 342–384; `FB` Z. 186–199; `PB/eval_a2.py` Z. 157–251 | **widerlegt** |
| Design- und Auswahlleakage | Merkmalsliste, Fokus-Regel, D7-Blätter, 52 B, D6, R1, B1-Fenster am ganzen Entwicklungssatz; Hauptvariante K+A und LR nach Sicht auf OOF-Ergebnisse gewählt | 5.2 | **nachgewiesen**; Ausmaß unbelegt |
| Gleiche Sitzung in Train und Test | z. B. E-M-B run02/03 (14 min), E-S-B run03/04 (22 min) in verschiedenen Falten; pooled: 16 von 30 Test-Ereignisruns mit Trainingsrun am selben Tag | `run_index.csv` × `folds.csv` | **nachgewiesen**; Effekt unbelegt |
| Konfiguration ↔ Datum | E-W in A/C nur September, in B/D nur August | 2.6 | **nachgewiesen** |
| Gerät ↔ Klasse | Bewegung = Bewegungsmelder-Signatur | 5.5 | **nachgewiesen** |
| Versuchsraster ↔ Merkmal | zweiter 52-B-Frame beim Schließen hängt vom Vibrationszustand und damit von der Haltezeit ab | 5.5 | **nachgewiesen** |
| idle-Konstruktion | Problem-A-idle durch Sperrintervalle trivial trennbar | 5.4 | **nachgewiesen** |
| Definitorischer Candidate Recall A1 | Kandidat = Ankerframe | `PB/eval_candidates.py` Z. 38–42 | **nachgewiesen** |
| Ground-Truth-Fehler | 3 unsichere Ziele, 2 `kein_zigbee`, 11 Counter-Lücken; A/C-Referenz nur an B/D abgenommen | 5.6 | gering, **nachgewiesen**; A/C-Validität **plausibel, aber unbelegt** |
| Uhrendrift | −165 ppm, unkorrigiert | V3 | kurze Runs **widerlegt**; lange Aufnahmen/Live-Cross-Layer **plausibel, aber unbelegt** |
| Generalisierung | nur B, zwei Runs, n = 10/11; ein Gerät je Typ, eine Installation | 5.7 | eng **nachgewiesen** |
| Holdout-Integrität | GEN im Archiv ausgewertet; 29.09. Ad-hoc-Prüfung inkl. GEN/COMBI; COMBI bis 14.10. in der Referenzabnahme | 5.8 | **nachgewiesen**; Einfluss unbelegt |
| Testabdeckung | mehrere Leakage-Tests greifen nur teilweise | 5.9 | **nachgewiesen** |

### 5.2 Data Leakage und Train-Test-Abhängigkeiten

**Eingehalten (widerlegt als Risiko):**

- Strikte Trennung nach Aufnahme in allen Schemata; alle Vorhersagen liegen auf
  Testruns ihrer Falte.
- GEN und COMBI sind in keiner Entwicklungsdatei enthalten
  (`test_kandidaten_ohne_holdout_und_stresstest`,
  `test_problem_b_ohne_holdout_und_stresstest` [I+T]).
- Fold-lokales Lernen aller angepassten Größen. Der Bezug für A2/Fusion wird aus
  allen Baselines außerhalb des Testfolds gelernt, auch aus anderen
  Konfigurationen (`BFO` Z. 36–42) – Testdaten gehen nicht ein.

**Nachgewiesene Abhängigkeiten auf Designebene:**

| Entscheidung | Grundlage | Beleg |
|---|---|---|
| Merkmalsliste, Fokus-Regel, D7-Blätter | Analyse des gesamten Entwicklungssatzes | `FRZ-A` Z. 47–50 (selbst eingeräumt) |
| Kandidatenlänge 52 B | alle 388 Referenzframes | `KERN` Z. 335–340 |
| D6 ±0,5 s | 225 von 228 Ankern; Begründung teils Drift-Artefakt (am 02.10. festgelegt, Drift-QC 04.10.) | `KERN` Z. 342–356; `clock_drift_qc.md` Z. 86–88 |
| R1 / A3-Folge 4,5 s | Entwicklungssatz | `PB/regeln_a3.py` Z. 23–27 |
| B1 29,9–33,6 s | OOF-Restore-Analyse mit Ground Truth (`klassifikation/restore_analyse.csv`, Commit 50fc25f 08:24) vor `dedup_eval.py` (ab8997f 08:34) | `PB/regeln.py` Z. 22–25 |
| **Hauptvariante Kern + Abstand** | nach den OOF-Ablationen (pooled LR 0,768 → 0,866) freigegeben; Hauptlauf war auf „kern“ festgelegt; `TE` Z. 65: „Eine Ablation wählt kein Modell aus“ | git `2382551` (21:40) → `236c7e7` (22:19) → `7a9dc1e` (22:51), 01.10.2026; `FRZ-A` Z. 14–16 |
| **LR als Hauptmodell** | OOF-Vergleich mit RF über Seeds | `FRZ-A` Z. 223–225 |
| A2-Bereinigung | nach Sicht auf Ergebnisse; Werte sanken dadurch | `FRZ-A` Z. 139–179 |

Die Dokus nennen die Design-Leakage teilweise selbst (`FRZ-A` Z. 47–50;
`FRZ-B` Z. 58–59). Die Wahl von Kern + Abstand und von LR ist dort nicht als
Auswahl auf OOF-Ergebnissen gekennzeichnet. `problem_b_gen.md` Anhang A (ehemals `problem_b_gen_plan.md`) Z. 62
bezeichnet die OOF-Auswertungen als „Prüfung auf ungesehenen Runs“. Wie stark
die OOF-Zahlen dadurch überschätzt sind, ist **unbelegt**.

**Weitere globale, nicht kausale Größen:** `takt_verbindung` nutzt den häufigsten
DNS-Namen der gesamten Aufnahme (`KERN` Z. 1485–1546); Problem-A-Negativfenster
werden auch in Testaufnahmen mit Ground Truth ausgewählt (Oracle);
Kurzadress-Rollen werden über alle Runs gelernt (ohne Labels, `FB` Z. 100–105).

### 5.3 Trennung nach Durchgang, Session, Datum und Konfiguration

- **Durchgang:** Durchgänge einer Aufnahme liegen immer gemeinsam in einer
  Falte. Eine Trennung innerhalb einer Aufnahme gibt es nicht.
- **Session/Tag:** Aufnahmen desselben Tages, teils mit 14–37 min Abstand, liegen
  in verschiedenen Falten (5.1). Eine Trennung nach Tag ist nicht implementiert.
- **Datum:** Konfiguration und Aufnahmemonat sind gekoppelt. Eine Datums- oder
  Leave-one-configuration-out-Auswertung ist geplant (`PLAN` Z. 256, 268,
  745–748), aber **nicht implementiert** [P].
- **Konfiguration:** Die gepoolten Falten enthalten in Training und Test alle
  vier Konfigurationen (Trennung nach Runnummer). Eine Übertragung „Training auf
  Konfiguration X, Test auf Y“ gibt es nicht.

### 5.4 Klassenungleichgewicht und Konstruktion der Negativklasse

- 99,3 % aller Problem-A-Fenster sind idle; 89–90 % stammen aus zwei
  Langzeitaufnahmen. Je Testfalte 3–5 Ereignisfenster je Klasse (Einzelschemata)
  bzw. 22–25 (pooled).
- Gegenmaßnahme: Klassengewichte (3.5). Testfalten bleiben vollständig.
- Der 5-Klassen-Macro-F1 enthält idle mit F1 ≈ 1,0 und liegt 0,025–0,08 über dem
  4-Klassen-Wert (V5).
- **Konstruktionsbedingte Trennbarkeit (eigene Prüfung,
  `merkmale_roh.csv`):** alle 194 Ereignisfenster haben `n_k2c_52 ≥ 1`; alle
  27 946 idle-Fenster außer den 18 `hn_bericht_52b` haben `n_k2c_52 = 0`, weil
  alle 439 52-B-Frames der Ereignisaufnahmen in Sperrintervallen liegen. Die
  Aufgabe „Ereignis gegen Ruhe“ ist in Problem A damit bis auf die 18 2-h-Berichte
  durch die Sperrregel vorentschieden; alle 18 werden als Ereignis klassifiziert.
- In Problem B wird dasselbe Modell auf Kandidaten angewendet, die alle einen
  52-B-Frame tragen; idle wird dort an 3 von 339 Roots vorhergesagt (V8).
- Fehlalarmraten stammen aus 38,7 h Baseline, davon 36 h Langzeit (A und B);
  C/D-Baselines nur 0,74 h ohne 2-h-Bericht.

### 5.5 Konfundierung

**Gerät ↔ Klasse (nachgewiesen).** Es gibt genau ein Gerät je Typ. Der
Bewegungsmelder hat eine eigene Austauschsignatur:

| Merkmal (`merkmale_roh.csv`) | Bewegung (47) | Öffnen/Schließen/shock (147) | idle |
|---|---|---|---|
| `n_k2c_51` | 2 in 47/47 | 0 in 147/147 | ≥ 1 in 259 von 27 964 |
| `n_c2k_48` | ≥ 3 in 47/47 | 0 in 147/147 | ≥ 1 in 259 |
| `poll_abstand_median_s` (Median) | 0,243 s | 0,50 s | 0,50 s |

Die Trennung „Bewegung gegen Kontaktaktionen“ ist damit Geräteerkennung; Recall
1,00 für Bewegung in allen Sets. Der Arbeitsplan begründet die Merkmale
ausdrücklich so (`PLAN` Z. 849). Innerhalb des Kontaktgeräts trennen nur Zahl und
Lage der 52-B-Frames: shock 1 Frame (50/50), Öffnen 2 Frames (45/49), Schließen
2 Frames (22/48).

**Versuchsraster ↔ Merkmal (nachgewiesen).** Ob beim Schließen ein zweiter
52-B-Frame (induzierte Erschütterung) kommt, entscheidet der Vibrationszustand:
Schließen ≤ 34 s nach der letzten Erschütterungsmeldung 26 von 27 ohne zweiten
Frame; Schließen ohne aktive Erschütterung 21 von 21 mit zweitem Frame. Die
Öffnen-→-Schließen-Abstände (6,2–29,3 s ohne, 28,6–125,2 s mit zweitem Frame)
entsprechen den geplanten Haltezeiten {5, 15, 28, 40, 120} s. Der CLOSE-Recall
bildet damit die Haltezeit-Mischung des Versuchsplans ab. Bestätigt außerhalb des
Rasters: COMBI Schließen 0/4; Live-Stresslauf Schließen 0/8 und Öffnen im
Vibrationszustand 0/4; GEN 4 von 4 Fehlern ohne zweiten Frame.
`zweiter_52_abstand_s` (Öffnen 1,47–2,12 s, Schließen 1,92–2,50 s) kann laut
`FRZ-A` Z. 95–97 von Montage, Bedienung und Testaufbau abhängen. History-Merkmale
kodieren das Raster (`FRZ-A` Z. 88–91) und wurden verworfen.

**Aufnahme ↔ Klasse (nachgewiesen).** Jede Ereignisaufnahme enthält nur einen
Ereignistyp; eigenständige Erschütterung kommt nur in E-S vor.

**App-Zustand (teilweise).** Auf eth0 sichtbar (`fusion_a2_bei_fokus`,
A2-Bytes), aber nicht hart geprüft. Die Zigbee-Merkmale trennen die App-Achse
in den Baselines nicht (0/9, V2).

**Firmware (plausibel, unbelegt).** Ein Update war für den 26.08. aktiviert; 20
von 43 Entwicklungsruns liegen danach. Ein Vergleich vor/nach ist nicht
durchgeführt. Der 300-s-Cloud-Transfer ändert in B-LONG ab dem Update-Download
seine Blockform von 5644|4727 auf 5748|5705 B
(`PO/analysis_new/baseline/baseline_takte.csv`).

**Aufnahmebedingungen (plausibel, unbelegt).** Netzwerkänderung am 15.09.,
erhöhte eth0-Wiederholungen in den A-Runs am 16.09. (Rohdaten-Notiz, 2.6),
unversionierte Skriptfassungen.

**Referenzquelle ↔ Konfiguration (nachgewiesen, Wirkung unbelegt).** A/C:
entschlüsselter Zigbee-Verkehr, B/D: API. Die Anker sind in beiden Fällen
Funkframes.

### 5.6 Fehler der Ground Truth und der Ereignisfensterzuordnung

| Punkt | Befund |
|---|---|
| Unsichere Anker | 4 `zeit_unsicher` (3 Ziele), 2 `kein_zigbee`; aus allen Hauptkennzahlen ausgenommen (`test_ziel_unsicher_in_keiner_hauptmetrik`) |
| Counter-Lücken | 11 im Entwicklungssatz, je 1 Frame; Sperre über volle Spanne |
| Startannahme | 29 Fälle; in A/C 12 ohne zweite Quelle bestätigbar |
| Label-Zeitpunkt | Tastendruck nach der Handlung; Abstand zur Meldung −2,94 bis +8,64 s; Zuordnung ±15 s |
| A/C-Referenz | nur an B/D gegen die API abgenommen |
| Fensterzuordnung Problem A | Fenster am Funkframe der Referenz (Oracle); 1 Ereignisfenster mit fremder Rückstellung (`clean_positive = False`) |
| Candidate Recall A1 | 200/200 ist definitorisch (Kandidat = Ankerframe; Kandidatenregel aus denselben Frames) |
| Zuordnung Cross-Layer | ±0,5 s um den Zigbee-Anker; 2 A3-Blöcke 0,98/1,11 s spät fallen heraus; GEN: ein Block 0,523 s nach dem Anker |
| Nicht-Ziele | 2-h-Bericht hat dieselbe Länge und Signatur wie Ereignismeldungen; keine Regel; 0 von 18 in Problem A als idle |

### 5.7 Generalisierbarkeit

**Auf ungesehenen Aufnahmen getestet:** nur Konfiguration B, zwei Runs:

| Aufnahme | Klassen | n | A1 | A3 | A1+A3 fallback |
|---|---|---|---|---|---|
| E-W-B-GEN (15.09.) | open, close | 10 | 6/10 | 9/10 | 10/10 |
| E-COMBI (18.08.) | open, close, motion | 11 | 7/11 | 11/11 | 11/11 |

Wilson-Intervalle für A1 auf GEN: 0,31–0,83. Live-Läufe (n = 11, 2, 16) sind
ausdrücklich keine Evaluation.

**Nicht getestet:** Konfigurationen A, C, D auf ungesehenen Aufnahmen; Erschütterung
auf ungesehenen Aufnahmen; Fehlalarmrate je Stunde außerhalb des
Entwicklungssatzes; ein zweites Exemplar eines Gerätetyps, eine andere Montage,
ein anderer Bediener, eine andere Installation, andere Firmware; natürliche
Ereignisfolgen; LOCO- und Datumstests.

### 5.8 Integrität der zurückgehaltenen Aufnahmen

| Vorgang | Befund | Beleg | im Holdout-Protokoll |
|---|---|---|---|
| Archivierte Pipeline | E-W-B-GEN wurde am 17.09.2026 in der Vorgänger-Pipeline ausgewertet (Online-PoC); Ergebnisse als Makros `\GenOnline*` in `zahlen.tex` | `PO/_evaluation/online_E-W-B-GEN_run01.json` (17.09. 12:43); `BL/docs/evt-old/Gesamtdokumentation.md` Z. 354; `TH/zahlen.tex` Z. 236–240 | nein (Z. 20: „kein Vorfall bekannt“) |
| Ad-hoc-Prüfung 29.09. | 8444-Antwortlängen „in den 20 Ereignisruns mit API-Client (inkl. COMBI und GEN)“; Grundlage der A3-Seitenkanal-Idee. Die eingefrorene A3-Tabelle selbst stammt nur aus Entwicklungsfalten | `PLAN` Z. 434–444; `PB/eval_a3.py` Z. 306–342 | nein |
| Abnahme der Zigbee-Referenz | E-COMBI war bis 14.10. Referenzrun der Abnahme (QS, keine Modellentscheidung) | `BL/prepare/build_zigbee_ground_truth.py` Z. 106–113; Commit `d4482d1` | nein |
| Anzeige einer COMBI-Zeile | 04.10.2026, nicht verwendet | `BL/docs/holdout_protokoll.md` Z. 8–18 | ja |
| Abgebrochene GEN-Öffnung | technischer Rerun; 3 Arbeitstabellen ohne Labelspalten in `PO/holdout/gen/arbeit/` (Protokoll nennt nur `oeffnung.json`) | `holdout_protokoll.md` Z. 41–149; eee2cdb | teilweise |

Die Auswertung selbst ist durch Manifest-Prüfsummen, Trockenlauf, Tags und
Tests abgesichert; alle Prüfsummen stimmen heute. Ob die früheren Einsichten
Entwurfsentscheidungen beeinflusst haben, ist **unbelegt**.

### 5.9 Testabdeckung

- `test_gen_nie_in_feature_sets` kennt nur `HOLDOUT = {"E-W-B-GEN"}`
  (`BL/tests/test_invarianten.py` Z. 34), nicht E-COMBI.
- `feature_sets()` (Z. 264–269) prüft nur Sets mit `features.csv` (5 a1-Sets);
  a2/fusion-Sets, `windows.csv`, `merkmale_roh.csv`, Falten-Matrizen und
  Gewichte sind von diesem Test nicht erfasst (Laufzeitprüfungen im Code
  existieren).
- `test_verbotene_spalten` (Z. 272–279) prüft Betreiberspalten nur bei Sets mit
  dem alten Präfix `A-`; für die aktuellen Sets greift dieser Teil nie.
- Run-Disjunktheit der Falten ist nur zur Laufzeit geprüft, nicht als Test.
- `test_holdout_gen_eingefroren` (Z. 1231) sucht nicht rekursiv.
- Am Entwicklungssatz abgeleitete Konstanten (52 B, D6) sind nicht getestet;
  B1 ist nur festgeschrieben (Z. 421–425).

### 5.10 Nachgewiesenes Ergebnis und Annahme

| Aussage | Stand |
|---|---|
| Die vier Aktionen sind an diesem System aus Zigbee-Metadaten unterscheidbar | nachgewiesen für dieses System, diese zwei Geräte, dieses Versuchsraster (OOF; GEN/COMBI nur B) |
| Schließen ist zuverlässig erkennbar | widerlegt außerhalb ruhiger Bedienung (COMBI 0/4, Live-Stresslauf 0/8); abhängig vom Vibrationszustand; im Vibrationszustand betrifft das auch Öffnen (Live 0/4) |
| Bewegung ist aus Ereignismetadaten erkennbar | nachgewiesen; entspricht Geräteerkennung |
| A3 trennt die Meldungsarten über die Nutzlast | nachgewiesen für dieses System und diese Firmware (B/D); absolute Größen systemspezifisch |
| A2 trägt ereignisgekoppelte Information nur bei geöffneter App | im Entwicklungssatz beobachtet (A/B 0/118); C/D-Baseline 0,74 h |
| Fusion A1+A3 verbessert A1 | nachgewiesen OOF und auf GEN/COMBI (B, kleine n) |
| Fehlalarmrate ≈ 11–12 je Tag | nur aus zwei Langzeit-Baselines (A, B); Ursache ausschließlich 2-h-Bericht; C/D unbekannt; live nicht gemessen |
| Übertragbarkeit auf eine fremde, baugleiche Installation | Annahme; nicht getestet |
| Merkmale sind installationsunabhängig | Annahme; `zweiter_52_abstand_s` möglicherweise montageabhängig |
| OOF-Ergebnisse entsprechen ungesehenen Daten | eingeschränkt (Design- und Auswahlleakage, 5.2) |
| Live-Betrieb ist technisch möglich | nachgewiesen (Replay 0 Abweichungen, drei Läufe) |
| Live-Erkennungsleistung | nicht evaluiert |
| Uhrendrift ist unkritisch | für kurze Aufnahmen nachgewiesen; für lange und für Live-Cross-Layer unbelegt |

---

## 6. Vergleich Thesis und Implementierung

Bewertungen: **bestätigt** / **teilweise bestätigt** / **unbelegt** /
**widersprüchlich**. Grundlage für den Thesis-Status: Die Kapitel
`03_Daten.tex` und `03b_aufbereitung.tex` sind weitgehend ausformuliert;
`05_resultate.tex` (Entwicklung) und `05c_evaluation.tex` (Evaluation) bestehen
aus Stichpunkten und Kommentaren; der aktive Text enthält **keine** Ergebniszahl
zur Ereigniserkennung (`TH/05c_evaluation.tex` Z. 134, 142, 148: Platzhalter).
Alle 76 Ergebnis- und Analysemakros der Vorgänger-Pipeline in `TH/zahlen.tex`
Z. 159–240 sind als „NICHT NEU BERECHNET“ markiert und im aktiven Text
unbenutzt; `TH/zahlen.tex` ist identisch mit `PO/thesis/zahlen.tex`.

| # | Aussage in der Thesis | Implementierung / Auswertung | Tatsächlicher Befund | Bewertung | Belegstelle |
|---|---|---|---|---|---|
| 1 | Regelbasierte und ML-Verfahren werden bei bekannten Zeitpunkten verglichen und von der kontinuierlichen Erkennung abgegrenzt (FF1.2) | Problem A (D7/LR/RF), Problem B | implementiert und ausgewertet (V4–V8); in der Thesis nicht beschrieben | bestätigt (Implementierung), Text fehlt | `TH/01_einleitung.tex` Z. 59, 88; `TE`; `PB/` |
| 2 | Positionen A1, A2, A3 und Kombinationen A1+A2, A1+A3 (FF1.3) | Sichten a1, a2, fusion_a1a2, fusion_a1a3; Problem-B-Teile 1–5 | implementiert | bestätigt | `TH/01_einleitung.tex` Z. 203–232; `MFS` Z. 96–116 |
| 3 | Kombinierte Sicht ohne gemeinsame Zeitbasis für den Angreifer | Fusion nutzt Zigbee- und eth0-Zeitstempel mit gemeinsamem Ursprung (Pi-Uhr beim Sniffer-Start), Toleranz ±0,5 s an diesen Daten festgelegt | Versuchsumgebung hat de facto eine gemeinsame Zeitbasis mit 165 ppm Drift; getrennte Uhren nicht modelliert | teilweise bestätigt | `TH/01_einleitung.tex` Z. 229–231; `nrf802154_sniffer.py` Z. 102–145; `KERN` Z. 342–356 |
| 4 | A3 nur bei aktivem lokalem API-Client | A3 nur B/D | bestätigt | bestätigt | `TH/01_einleitung.tex` Z. 63 (Kommentar); `PB/build_candidates_a3.py` |
| 5 | Merkmale nur aus ohne Schlüssel extrahierten Paketdaten; entschlüsselte Daten nie Merkmal | Profil `angreifer`, Manifest 90/90, Tests | bestätigt | bestätigt | `TH/01_einleitung.tex` Z. 149–151, 246–248; `TH/03b_aufbereitung.tex` Z. 282–298; `extract_packets.py` Z. 34–41; Test `test_extraktion_ohne_schluessel` |
| 6 | Kurzadresse, EUI-64, PAN-ID, IP nicht als Merkmale | Adressverbot in `pruefe()`; Kurzadresse nur Gruppierung; Zentrale über feste MAC/IP erkannt | als Merkmal bestätigt; Adressen als Vorwissen genutzt | bestätigt | `TH/01_einleitung.tex` Z. 252–254; `BF` Z. 556–561; `KERN` Z. 202–204 |
| 7 | Betriebsbedingungen (App, Integration) nicht als Merkmal vorgegeben | Konfiguration kein Merkmal; Modelle aber je Konfiguration trainiert (Sets A–D), daneben pooled | teilweise | teilweise bestätigt | `TH/01_einleitung.tex` Z. 255–256; `MFS` |
| 8 | Single-Hop anhand der Adressinformation geprüft | 1 PAN, 3 Quelladressen im Entwicklungssatz | bestätigt | bestätigt | `TH/01_einleitung.tex` Z. 123–125; `extract_fields/helper.py`; `prepared/zigbee` |
| 9 | Ein Tür-/Fensterkontakt mit Erschütterung und ein Bewegungsmelder | `DEVICES`, 3 EUI-64 | bestätigt; je ein Exemplar (im Text nur als TODO) | bestätigt | `TH/01_einleitung.tex` Z. 129–131; `build_zigbee_ground_truth.py` Z. 86–96 |
| 10 | Zigbee-Kanal 11, PAN 0x3dda; Sniffer nRF52840 | Aufnahmeskripte, Daten | bestätigt | bestätigt | `TH/03_Daten.tex` Z. 92–103; `capture_event_final.sh` Z. 66–68 |
| 11 | Sniffer-Firmware 0.7.2 | nur aus Quelltext abgeleitet, nicht vom Gerät ausgelesen | kein Beleg | unbelegt | `TH/03_Daten.tex` Z. 93–116; `TH/definitions.tex` Z. 26 |
| 12 | Controller-Software 10.35.5876-5372 | API-Meldungen in B-LONG: installiert 10.35.5820-5158, Update mit Aktivierung 26.08. | gilt höchstens für Aufnahmen nach dem 26.08.; Installation unbelegt | widersprüchlich | `TH/03_Daten.tex` Z. 150–151; `api_events.csv` |
| 13 | Konfigurationen A–D aus App × API-Client | Skripte, Zuordnung in drei Dateien; App-Zustand nicht geprüft | teilweise | teilweise bestätigt | `TH/03_Daten.tex` Z. 302–320; `capture_baseline.sh` Z. 139–184 |
| 14 | Mind. zwei Aufnahmen je Ereignisart und Konfiguration; Trennung auf Ebene vollständiger Aufnahmen | 2/4/2/2 Runs; Falten nach Run | bestätigt | bestätigt | `TH/03_Daten.tex` Z. 47–49; `BFO` |
| 15 | 45 Aufnahmen; Entwicklungssatz 43 = 13 Baselines + 30 Ereignisaufnahmen; alle Entscheidungen nur darauf | Code nutzt 43; Ausnahmen siehe Zeile 17 | Zahl bestätigt | teilweise bestätigt | `TH/03_Daten.tex` Z. 408–414; `BW` Z. 174–175 |
| 16 | Entwicklungssatz „ohne Generalisierungsaufnahme“ = 44 Aufnahmen, 441 282 Pakete | `make_thesis_numbers.py` Z. 46: `HOLDOUT = {"E-W-B-GEN"}`, E-COMBI zählt mit | 44 widerspricht 43 (Zeile 15); auch Raten- und Pausenmakros enthalten E-COMBI | widersprüchlich | `TH/04_implementierung.tex` Z. 62–65, 87–89, 116; `BL/analysis_pipeline/make_thesis_numbers.py` Z. 46, 103–104 |
| 17 | Die zwei zurückgehaltenen Aufnahmen wurden während der Entwicklung nicht verwendet | eingefrorene Pipeline schließt beide aus (Tests); aber Archiv-Auswertung GEN 17.09., Ad-hoc 29.09. inkl. GEN/COMBI, COMBI in der Referenzabnahme bis 14.10. | für die Artefakte bestätigt, im Wortlaut nicht | widersprüchlich | `TH/03_Daten.tex` Z. 51–54, 444–446; 5.8 |
| 18 | GEN: Konfiguration B, 18 min, 5 Durchgänge | `run_index.csv` 1080,6 s; 10 Ziele (5 open, 5 close) | bestätigt | bestätigt | `TH/03_Daten.tex` Z. 395, 418–424 |
| 19 | COMBI: Konfiguration B, 22 min, 4 Durchgänge Öffnen-Bewegung-Schließen | `run_index.csv` 1314,6 s; 4 Trials | bestätigt | bestätigt | `TH/03_Daten.tex` Z. 396, 426–441 |
| 20 | Je Aufnahme genau eine Referenzquelle (API bei aktivem Client, sonst Zigbee) | `build_eval_reference.py` `load_reports` Z. 224–257 | bestätigt | bestätigt | `TH/03b_aufbereitung.tex` Z. 917–923; Test `test_eval_reference_eine_quelle_je_run` |
| 21 | Zuordnung Label ↔ Meldung < 15 s | `MATCH_TOLERANCE_S = 15` | bestätigt | bestätigt | `TH/03b_aufbereitung.tex` Z. 1418–1428; `build_eval_reference.py` Z. 84 |
| 22 | Herkunft der Erschütterung über 5-s-Kopplung; 130 Episoden (50/53/27) | `COUPLING_WINDOW_S = 5`; Zahlen über alle 45 Aufnahmen (Entwicklungssatz 120: 50/46/24) | bestätigt (Bezugsmenge 45 wie im Text angegeben) | bestätigt | `TH/03b_aufbereitung.tex` Z. 1452–1484; `build_eval_reference.py` Z. 99 |
| 23 | Abnahme der Zigbee-Referenz auf 27 Aufnahmen ohne Holdouts: 234/232/231, Median 0,107 s | seit 14.10. so im Code; vorher 28 Runs inkl. COMBI | bestätigt (Stand 14.10.) | bestätigt | `TH/03b_aufbereitung.tex` Z. 1213–1230; `build_zigbee_ground_truth.py` Z. 106–113 |
| 24 | Sperre −60/+150 s um jede Meldung; Counter-Lücken gesperrt | `build_busy_intervals.py` Z. 72–73, 131–146 | bestätigt | bestätigt | `TH/03b_aufbereitung.tex` Z. 1569–1614 |
| 25 | Retransmissions werden markiert, nicht gelöscht | `build_prepared_packets.py` Z. 74–94; Merkmale nutzen `is_retransmission` | bestätigt | bestätigt | `TH/03b_aufbereitung.tex` Z. 542–553 |
| 26 | Uhrendrift 165 ppm aus 14 belastbaren Fällen; keine Korrektur; feste Toleranz | `PO/qc/clock_drift/` | bestätigt | bestätigt | `TH/03b_aufbereitung.tex` Z. 782–803 |
| 27 | Robustheit der festen Toleranz wird im Analysekapitel geprüft | Sensitivität implementiert (V3); im Analysekapitel kein Abschnitt | Prüfung vorhanden, Verweisziel fehlt | teilweise bestätigt | `TH/03b_aufbereitung.tex` Z. 800–801; `TH/04_implementierung.tex` |
| 28 | Ereignisframes heben sich in 40-s-Beobachtungsfenstern ab | aktuelle Pipeline hat 5-s-Fenster; Kandidatenraten 0,5/h gegen 52/h belegen den Unterschied anders | Fenstergröße entspricht der Vorgänger-Pipeline (TODO im Text) | widersprüchlich | `TH/04_implementierung.tex` Z. 106–113; `events_vergleich.csv` |
| 29 | Zigbee-Rate Baseline 0,61–0,73 gegen Ereignisaufnahmen 0,82–1,22 Pakete/s | aus `make_thesis_numbers.py`; Ereigniswerte enthalten E-COMBI | Zahlen aus Artefakt, Bezugsmenge abweichend vom deklarierten Entwicklungssatz | teilweise bestätigt | `TH/04_implementierung.tex` Z. 83–89 |
| 30 | Größte eth0-Pause 9,99 s „entspricht dem 10-s-Takt“ (Kap. 3) bzw. „deutet hin“ (Kap. 4) | 443-Lebenszeichen 10,00 s taktfest (`baseline_takte.csv`) | Takt belegt; Formulierungen widersprechen sich | teilweise bestätigt | `TH/03b_aufbereitung.tex` Z. 678–684; `TH/04_implementierung.tex` Z. 115–124 |
| 31 | Finaler Klassifikator = Zigbee-Pfad ohne TLS-Merkmale; Ethernet-Variante nutzt Typ-23-Längensumme je Block | A1-LR mit 13 Zigbee-Merkmalen; A3 nutzt Nutzlastbytes je Block, A2-G3 u. a. `rel_tls23` | Zigbee-Teil bestätigt; Ethernet anders umgesetzt | teilweise bestätigt | `TH/03b_aufbereitung.tex` Z. 393–398; `KERN` Z. 3473–3518; `PB/regeln_a2.py` Z. 51–53 |
| 32 | Fenster [−5; +35] s; Label-Anker offline, 52-B-Anker online (Kommentar) | [−0,5; +4,5) s am Zigbee-Referenzframe bzw. am Kandidaten | Beschreibung der Vorgänger-Pipeline | widersprüchlich | `TH/05_resultate.tex` Z. 55–92; `BW` Z. 165–166 |
| 33 | Random Forest mit `class_weight balanced`; Begrenzung der Negativfenster je Run | LR Hauptmodell, RF sekundär mit Klassengewichten über `sample_weight`; vollständiger Negativpool ohne Begrenzung | Vorgänger-Pipeline | widersprüchlich | `TH/05_resultate.tex` Z. 205–210; `TE` Z. 124–127; `FRZ-A` Z. 67 |
| 34 | Merkmalsstufen und Merkmalssätze (Kontext-, Null-, Adresssatz) | 8 Merkmalsgruppen, Sets a1/a2/fusion | Vorgänger-Pipeline | widersprüchlich | `TH/05_resultate.tex` Z. 141–160; `BF` Z. 215–226 |
| 35 | Online-Erkennung über Kandidaten; Initialsegmentierung aus 40-s-Bereichen (Notiz) | Kandidatengeneratoren A1/A2/A3; keine 40-s-Segmentierung | Kandidatenansatz bestätigt, Rest Vorgänger-Pipeline | teilweise bestätigt | `TH/05_resultate.tex` Z. 212–250; `PB/build_candidates.py` |
| 36 | Metriken: Precision, Recall, F1, FPR, Konfusionsmatrix | zusätzlich Macro-F1 (5 bzw. 4 Klassen), Candidate Recall, Fehlalarme je h/Tag, Latenz, Macro-F1_observed, Wilson; zwei Fehlalarmdefinitionen | Teilmenge | teilweise bestätigt | `TH/05c_evaluation.tex` Z. 25–31; Abschnitt 3.7 |
| 37 | Ergebnisse der Ereigniserkennung (Platzhalter „222 Events“, „66-%-Zahl“) | Ergebnisse liegen in `PO/evaluation/`, `PO/problem_b/`, `PO/holdout/` | keine Zahl im Text | unbelegt | `TH/05c_evaluation.tex` Z. 134–181 |
| 38 | Rückstellung der Erschütterung nach 30 s (Herstellerangabe) | gemessen 29,9–33,5 s (Median 30,012 s) | bestätigt durch Messung; Zitat `bosch_hilfe_tfk2plus` undefiniert | bestätigt | `TH/03_Daten.tex` Z. 161–164; `kandidaten_d2.csv` |
| 39 | Herkunft (induziert/eigenständig) ist kein Merkmal | Herkunft nur in der Referenz; beobachtbare Entsprechung ist R1 (4,5 s) | bestätigt | bestätigt | `TH/03b_aufbereitung.tex` Z. 1533–1535; `PB/regeln.py` |
| 40 | App und API-Client beeinflussen den Verkehr; WLAN, Mobilfunk, Flugmodus, Bluetooth nicht | App/Client: Konfigurationsvergleich F2 (A2 6/14, Client 0/15, Zigbee 0/9); übrige Faktoren nur in einer Archivnotiz | teilweise | teilweise bestätigt | `TH/04_implementierung.tex` Z. 182–191; `baseline_konfiguration.csv`; `BL/docs/evt-old/IDS_Projekt_Anmerkungen.md` |
| 41 | Kontrollierte Auslösung, keine natürliche Verteilung | fester Versuchsplan, 5 Durchgänge je Run | bestätigt | bestätigt | `TH/01_einleitung.tex` Z. 161–162; `capture_event_final.sh` Z. 243–444 |
| 42 | Holdout-Verfahren in `sec:evaldesign` | Abschnitt besteht aus Stichpunkten; Verfahren implementiert (V15, V16) | Text fehlt | unbelegt | `TH/03_Daten.tex` Z. 446; `TH/05c_evaluation.tex` |

Weitere formale Befunde der Thesis mit FF1-Bezug: defekte Verweise
`\ref{ch:ids}` (01:281), `\ref{ch:ereigniserkennung}` (01:296) und
`\ref{fig:join}` (02:334); undefinierte Zitate `bosch_hilfe_tfk2plus` (03:163)
und `bosch_local_api` (03:137); Verweise auf `sec:merkmalssaetze` und
`sec:merkmalsstufen` führen zu Kommentaren der Vorgänger-Pipeline
(01:241, 01:256).

---

## 7. Anhang

### 7.1 Wichtigste Belegdateien

| Inhalt | Datei |
|---|---|
| Aufnahmen | `PO/prepared/run_index.csv`, `PO/extracted/metadata/capture_meta.csv` |
| Referenz (nur gefiltert lesen) | `PO/prepared/ground_truth/{events,eval_events,api_events,zigbee_events,busy_intervals}.csv` |
| Anker | `PO/analysis_new/events/events_anker.csv` |
| Verkehrsanalyse | `PO/analysis_new/{baseline,events}/*.csv` |
| Problem-A-Fenster und Merkmale | `PO/features/_windows/windows.csv`, `PO/features/_roh/merkmale_roh.csv`, `merkmale_spalten.csv` |
| Falten | `PO/features/_folds/folds.csv`, `gewichte.csv` |
| Problem-A-Ergebnisse | `PO/evaluation/problem_a/{metriken_set,metriken_klasse,konfusion,idle_gruppen,vorhersagen,d7_blaetter}.csv`, `ablation_*/`, `robustheit/` |
| Problem-B-Ergebnisse | `PO/problem_b/{kandidaten_*.csv,klassifikation/,dedup/,a3/,fusion_a1a3/,fusion_a1a2/,a2/,live_modell/,live/}` |
| Holdout | `PO/holdout/manifest.json`, `gen_technischer_rerun_rohdatenpfad/`, `combi/` |
| Live | `BL/live_logs/*` |
| Freeze-Dokumente | `BL/docs/problem_a_freeze.md`, `problem_b_freeze.md`, `problem_b_a3.md`, `problem_b_a1a3.md`, `problem_b_a1a2.md`, `problem_b_a2.md`, `problem_b_gen.md`, `problem_b_combi.md`, `holdout_protokoll.md`, `clock_drift_qc.md` |
| Tests | `BL/tests/test_invarianten.py` |

### 7.2 Nachprüfbare Befehle (rein lesend)

```bash
cd 02_BL_events && python tests/test_invarianten.py
```

```bash
git diff --stat event-classifier-abgeschlossen HEAD
```

```bash
md5sum 02_BL_events/pipeline_output/features/_windows/windows.csv
```

Die erwartete md5-Summe von `windows.csv` ist `938a7788c300981ac2019810feeb52b2`
(`FRZ-A` Z. 237).

### 7.3 Nicht Gegenstand dieser Bestandsaufnahme

IDS (FF2), Join-/Schlüsselanalyse (`04_anlernen_key/`),
Bewegungsmelder-Sperrphase (`01_motion_detection/`) und die archivierte
Vorgänger-Pipeline (`_features/`, `_models/`, `docs/evt-old/`) außer dort, wo sie
die zurückgehaltenen Aufnahmen berührt.
