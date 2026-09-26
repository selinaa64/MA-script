# Arbeitsplan: Analyse der Aufnahmen und Aufbau der Feature-Sets

Stand: 26.09.2026. **Arbeitsplan, kein Endstand.** Das Vorgehen darf sich im
Verlauf ändern; Änderungen werden hier nachgetragen.

Kennzeichnung im Dokument:

- **[belegt]**: durch aktuellen Code und aktuelle Pipeline-Ausgaben nachgerechnet
- **[geplant]**: festgelegter nächster Schritt
- **[offen]**: Entscheidung steht noch aus, mit aktuellem Vorschlag

Leitregel: Wenn Konzept und reproduzierbarer Pipeline-Stand sich widersprechen,
gilt der Pipeline-Stand. Archivergebnisse sind nur historische Hinweise.

---

## 1. Ausgangslage

### 1.1 Pipeline-Stand [belegt]

- Stufen 0–3 (Extraktion, Aufbereitung, Ground Truth, Sperrintervalle) sind
  aktuell und geprüft. `python run_pipeline.py --pruefen` läuft durch.
  - alle Prepare-Helper grün
  - `python tests/test_invarianten.py`: 9 bestanden, 6 übersprungen; die
    übersprungenen betreffen die noch nicht neu gebauten Fenster und
    Feature-Sets
- Stufe 1 ist schlüssellos (Wireshark-Profil `angreifer`). Einziger
  Unterschied zur früheren Extraktion: `zbee_nwk_cmd_id` ist leer. Die Spalte
  ist als Merkmal verboten.
- **Ground Truth:** je Run genau eine Meldungsquelle, Long-Poll (API), wo
  vorhanden, sonst entschlüsselter Zigbee-Verkehr (Profil `zigbee_gt`, nur im
  Ground-Truth-Schritt).
  - 432 Referenzzeilen (276 API, 156 Zigbee aus 12 A/C-Runs)
  - alle 222 Labels zugeordnet
  - 80 induzierte Erschütterungen
  - Abnahme gegen die API: 251 von 254 1:1, Rest durch Counter-Lücken erklärt
- **Sperrintervalle:** um jede Meldung (−60/+150 s) und um jede Counter-Lücke
  der Sensorknoten (`sniffer_loss`). Kein Run ist mehr ganz gesperrt.
- **Baselines nachweislich ereignisfrei:** 0 entschlüsselte Meldungen in allen
  13 Baselines.

### 1.2 Archiv ist nicht mehr gültig [belegt]

`_features/`, `_models/` und `pipeline_output/_*` sind Archiv. Deren
Ergebnisse werden **nicht** übernommen:

| Archivergebnis | Warum ungültig |
|---|---|
| Zigbee-Klassifikation ~0,93 (40-s-Fenster) | 30 von 50 OPEN-Fenstern enthalten das CLOSE → der Halteplan wird mitgelernt |
| Ende-zu-Ende-Typgenauigkeit | dieselben 40-s-Fenster am Anker |
| Invarianzexperiment B+D → A+C | für Fensterereignisse zugleich August → September (Datum nicht getrennt) |
| IDS-Fehlalarmmessung (Einklassenmodell) | Holdout-Drittel von B-LONG enthält die Client-Fehlerschleife; Trainingsteil enthält den Update-Download; 22 Negativfenster überlappten Counter-Lücken; B-SESSION-App-Phasen als Normalverkehr |
| eth0-Ergebnisse allgemein | 8444/RST nicht nach Beobachtungsposition getrennt |

Als historische Referenz bleibt nur die Zigbee-Kandidatensegmentierung
(Ereignispräzision 0,986, Recall 0,995). Ihre Typgenauigkeit ist aus demselben
Grund wie oben zu hoch.

In `zahlen.tex` stehen noch 82 übernommene Archivmakros (Block
„NICHT NEU BERECHNET“). Sie müssen vor der Abgabe ersetzt oder entfernt werden.

---

## 2. Feste Rahmenbedingungen

### 2.1 Beobachtungspositionen des Angreifers

| Sicht | Position | sieht | Merkmale |
|---|---|---|---|
| **Zigbee-only** | A1, Funkreichweite | Zigbee-/IEEE-802.15.4-Metadaten ohne Schlüssel | Zigbee |
| **eth0 (WAN)** | A2, Netzübergang | Verkehr, der das Gateway passiert: Cloud (443), DNS, NTP, Broadcasts | eth0 ohne lokalen Clientpfad |
| **eth0 (LAN)** | A3, lokales Netzsegment | zusätzlich Verkehr zwischen Controller und lokaler Integration (8444) | eth0 inkl. 8444 und dessen RST |
| **Fusion** | A1 + A2, Variante A1 + A3 | beide Ebenen | Einzelkanal- plus Cross-Layer-Merkmale |

Begründung der Trennung A2/A3 [belegt]:
- In B und D sind 43–56 % der Pakete des Controllers LAN-intern, fast nur
  8444 zum Client.
- In A und C ist es rund 1 %, und das ist DNS zum Gateway.
- Ein Router sieht LAN-internen Unicast normalerweise nicht; im Testbed war
  der Pi Gateway, Capture-Host und Client zugleich.
- Folge: Unter A2 gilt für eth0 praktisch B ≈ A und D ≈ C.

Hauptsicht für eth0 ist A2. A3 ist eine Variante für B/D, die ausdrücklich
als stärkere Position gekennzeichnet wird.

### 2.2 Verbotene Merkmale

- Zigbee-Kurzadressen, EUI-64, PAN-ID, konkrete IP-Adressen
- Trial-, Run-Nummer, Aufnahmedatum
- Konfiguration A/B/C/D als Merkmal. Indirektes Erschließen aus
  beobachtbarem Verkehr ist erlaubt.
- Ground-Truth-Zeitpunkte, `reference_source`, Long-Poll-Inhalt,
  entschlüsselter Inhalt, `zbee_nwk_cmd_id`
- experimentell geplante Hold- und Gap-Zeiten, auch nicht indirekt über
  Fensterinhalte

Relative Rollen sind erlaubt, wenn sie aus dem Verkehr ableitbar sind:
`candidate_node`, `coordinator` (0x0000 ist per Spezifikation fest),
`other_node`, Controller ↔ extern, Controller ↔ lokaler Client (nur A3).

Zwei Einschränkungen dazu:
- ACKs tragen keine Adressen; ihre Richtung ist nicht beobachtbar.
- Rollen auf MAC-Ebene gelten, weil das Testbed Single-Hop ist. Belegt: In
  allen 27 444 Frames mit Netzwerk-Header ist der Netzwerk-Absender gleich dem
  Funk-Absender.

### 2.3 Zielgröße und die zwei Probleme

- **Klassen:** `window_open`, `window_close`, `motion`, `shock` (nur
  eigenständig), `idle`.
- **Induzierte Erschütterungen** gehören zur Fensteraktion. In Problem B
  werden sie der vorausgehenden Fensteraktion zugeordnet bzw. dedupliziert.
- **Problem A:** Separierbarkeit auf vorsegmentierten Fenstern. Die Fenster
  werden aus der Referenz gebildet (**Oracle-Segmentierung**, siehe 4.1).
  Das Ergebnis heißt „Separierbarkeit bei bekanntem Ereigniszeitpunkt“.
- **Problem B:** kontinuierliche Live-Erkennung ohne Ground Truth. Das ist das
  **eigentliche Endergebnis** des Angreiferzweigs.

### 2.4 Datensatzrollen [belegt]

- **Entwicklungssatz:** isolierte Ereignisaufnahmen ohne GEN und ohne COMBI,
  plus Baselines.

  | Config | Ereignisse je Klasse | Runs je Klasse |
  |---|---:|---:|
  | A | 10 | 2 |
  | B | 20 | 4 |
  | C | 10 | 2 |
  | D | 10 | 2 |

- **E-COMBI:** Stresstest für Überlagerungen, nicht in die Merkmalsfindung.
- **E-W-B-GEN:** Holdout, genau einmal am Ende. Er ist der einzige
  B-Fensterrun aus dem September und testet damit Zeitabstände **und** Datum
  zugleich.

### 2.5 Bekannte Einschränkungen [belegt]

**Datum und Konfiguration sind gekoppelt:**

| Klasse | A | B | C | D |
|---|---|---|---|---|
| Fenster | Sep. | Aug. | Sep. | Aug. |
| Motion | Aug.+Sep. | Aug. | Sep. | Aug. |
| Erschütterung | Aug.+Sep. | Aug.+Sep. | Aug.+Sep. | Aug. |

Die Baselines stammen aus dem August, nur B-LONG-A aus dem September. Bei
Fensterereignissen ist ein Unterschied A/C gegen B/D nie rein
konfigurationsbedingt.

**Zeitbasis:**
- Der Zigbee-Sniffer übernimmt die Systemzeit nur beim ersten Frame, danach
  läuft sein eigener Zeitgeber.
- Die Richtung der Drift ist belegt (11 von 13 Runs: die Sniffer-Uhr läuft
  schneller).
- Größenordnung: Median 161 ppm, Interquartilsband 51–309 ppm,
  Einzelruns −807 bis +256 ppm. Je Run ist sie nicht präzise schätzbar.
- Der Anfangsoffset ist per Konstruktion nahezu null.
- Die aufsummierte Abweichung beträgt 0,1–0,3 s am Ende eines 15–25-min-Runs
  und rund 14 s pro Tag. Das ist so groß wie die Zustelllatenz selbst
  (Median 0,107 s).

**Übertragbarkeit:**
- Nur eine Installation, ein Gerät je Typ, Single-Hop, ein Bediener, eine
  Montage.
- Kontakt und Erschütterung sitzen in einem Gerät.
- Rahmen- und JSON-Größen hängen von der Firmware ab.
- Übertragbarkeit wird nur **angenähert** (Run-Splits, LOCO, Datumstests),
  nicht bewiesen.

---

## 3. Arbeitsplan im Überblick

```text
Phase 1  Baseline-Analyse            NEW_analysis_captures/analyze_baseline.py
Phase 2  Ereignisanalyse             analyze_events.py (gleiche Funktionen)
Phase 3  Entscheidungen vor Stufe 5  Fenster, Negativklasse, Sichten, Featureliste
Phase 4  Stufe 5 neu bauen           features/, models/ (neu)
Phase 5  Evaluation Problem A        je Config, pooled, LOCO, Datum, Regelbaseline
Phase 6  Problem B End-to-End        Kandidaten, Deduplizierung, Live-Metriken, GEN
Phase 7  IDS (später)                Normalinvarianten → eigene Angriffsdaten
```

Grundregel für Phase 1 und 2: dieselben Funktionen und Definitionen für
Baseline und Ereignisse. Jede Kennzahl hat einen benannten Abnehmer (Thesis,
Merkmal oder IDS).

---

## 4. Die Phasen im Einzelnen

### Phase 1 – Baseline-Analyse [geplant]

Skript: `NEW_analysis_captures/analyze_baseline.py`; Einlesen und Inventar
sind fertig.

| Schritt | Inhalt | Ergebnis | entscheidet über |
|---|---|---|---|
| S2 | Ereignisfreiheit | **erledigt** über die Zigbee-GT (0 Meldungen); nur übernehmen | Gültigkeit der Referenz |
| S3 | Sonderintervalle markieren und **in die Pipeline** übernehmen (Sperre oder Sampling-Regel) | `baseline_sonderintervalle.csv` | Negativklasse |
| S4 | August gegen September (B-A gegen B-LONG-A) | Stabilitätstabelle | Deutung von Datum/Firmware |
| T | Taktkatalog: Periode, Streuung, Anteil der Fenster, in die der Takt fällt | `baseline_takte.csv` | Hard Negatives, IDS-Regeln |
| Z1–Z4 | Zigbee: Frame-Arten, Größen, Poll-Takte und Pausen je Knoten, Counter und Sequenznummern | CSV je Knoten/Run | Merkmale, IDS-Normalbasis |
| E1–E3 | eth0: Dienste, Blockstruktur (Bytes **und** Pakete), Verbindungsverhalten (SYN, RST je Pfad, TLS, TCP-Wiederholungen) | CSV je Config/Run | A2/A3-Merkmale |
| K1 | Zufallskoinzidenz Zigbee ↔ eth0 (Kontrollfenster mit zufälliger Phase) | Rate je Toleranz | Cross-Layer-Merkmale |
| KR | Kandidatenrate je Generator (Zigbee 52 B, 8444, 443) | Kandidaten/h, Fehlkandidaten/h | Problem B |

**Sonderintervalle, die markiert werden müssen [belegt]:**
- **B-SESSION ist ein eigener Zustand „App-Sitzung“, kein Ersatz für C:**
  - 443 während der offenen App: rund 41 kB/min (C: 15,5, B: 6,3)
  - 0–2 min nach dem Schließen: 11 kB/min
  - run02 schon vor dem Öffnen: 15 kB/min

  Aus B-IDLE ausschließen: App-Phase, 2 min Nachlauf, Vorlauf von run02. Als
  App-Hard-Negatives getrennt führen.
- B-LONG: Update-Download (+7,76 h, 13,6 MB in 3 min).
- B-LONG: Client-Fehlerschleife in den letzten rund 108 s. Das ist ein
  Artefakt und wird ausgeschlossen.

**Hard-Negative-Katalog Zigbee [belegt]** (Baselines, Sensorknoten). Die
Bedeutung stammt aus der Entschlüsselung und dient nur der Beschreibung, nie
als Merkmal:

| Länge | Bedeutung | Anzahl |
|---|---|---:|
| 52 B | Supervisionsbericht ohne Zustandswechsel (2-h-Takt) | 18 |
| 51 B | Zonenstatus-Attributbericht des Bewegungsmelders (begleitet den Check-in 46/48 B) | 260 |
| 50 B / 53 B | Batteriebericht | 23 / 6 |
| 55 B / 57 B | OTA-Abfrage | 2 / 5 |
| – | Fast-Poll-artige Folgen ohne Ereignis | ~17 pro Stunde (neu messen) |

**Hard-Negative-Katalog eth0:** Cloud- und Keepalive-Takte (u. a. 300-s-Transfer
von rund 13 kB auf 443), App-Sitzung, DNS/NTP, TLS-Reconnects,
TCP-Wiederholungen, leere Long-Poll-Antworten, Update, Client-Fehlerschleife.
Alle Perioden werden neu im Skript gemessen, keine Werte aus alten Notizen.

**Fertig, wenn:** alle Tabellen reproduzierbar erzeugt sind, S3 in der Pipeline
wirkt und die Kennzahlen für Kapitel 6 als Makros vorliegen.

### Phase 2 – Ereignisanalyse [geplant]

Gleiche Funktionen wie Phase 1, angewendet auf den Entwicklungssatz.

| Schritt | Inhalt | Stand |
|---|---|---|
| E-a | Versatz Label → Meldung je Klasse, Run und Config | [belegt, Tabelle unten] |
| E-b | Primärsignatur (kurz, am Funkanker) getrennt von der Episode (lang) | [geplant] |
| E-c | Motion: Paar 52 → 51 B, Abstand, Sequenz inkl. Data Requests, Rückstellung nach 3,8 s | [geplant] |
| E-d | OPEN/CLOSE: primärer Kontaktframe, induzierte Erschütterung, nächster Zustandswechsel getrennt | [geplant] |
| E-e | Erschütterung: Auslösung, Signatur, Rückstellung; Vergleich mit 52-B-Supervisionsberichten | [geplant] |
| E-f | eth0 je Config und Sicht (A2/A3): Fenstermerkmale, Teilfensterprofil, 443 gegen Hard Negatives, 8444 als Längen-Seitenkanal | [geplant] |
| E-g | Cross-Layer: Follow-up vorhanden innerhalb einer Toleranz; Vergleich mit der Zufallsrate aus K1 | [geplant] |
| E-h | Problem-B-Vorbereitung: Candidate Recall, Latenz, Mehrfachkandidaten je Generator | [geplant] |
| E-i | Merkmalseffekte je Run, Config und Datum; ist der Klasseneffekt größer als der Config-/Datumseffekt? | [geplant] |

**Versatz Meldung minus Label [belegt]** (Entwicklungssatz):

| Klasse | min | Median | max |
|---|---:|---:|---:|
| window_open | −1,16 s | +0,12 s | +3,26 s |
| window_close | −0,29 s | −0,10 s | +2,51 s |
| motion | −2,94 s | −0,29 s | +7,46 s |
| shock (eigenständig) | −0,20 s | +2,55 s | +8,64 s |

**Induzierte Erschütterung [belegt]:** nach OPEN 46/50 (92 %), nach CLOSE 24/50
(48 %), stabil über Config und Monat:

| Config, Monat | nach OPEN | nach CLOSE |
|---|---|---|
| A, Sep. | 9/10 | 5/10 |
| B, Aug. | 19/20 | 9/20 |
| C, Sep. | 10/10 | 4/10 |
| D, Aug. | 8/10 | 6/10 |

Das ist ein physischer Hinweis, der von Montage und Bediener abhängen kann.
n = 10–20 je Zelle.

**8444-Seitenkanal [belegt, nur A3]:** Die Antwortgröße ist je Dienst fast
deterministisch (Close ≈ 6013 B, Motion ≈ 6044 B, eigenständige Erschütterung
≈ 6067 B, Open 11–12 kB wegen der gekoppelten Meldung). Sie hängt von
JSON-Format und Firmware ab.

**Fertig, wenn:** für jede Merkmalsfamilie ein Baseline-/Ereignis-Vergleich je
Config und Run vorliegt und die Entscheidungen aus Phase 3 begründet werden
können.

### Phase 3 – Entscheidungen vor Stufe 5 [offen]

| Nr. | Entscheidung | aktueller Vorschlag | Begründung |
|---|---|---|---|
| D1 | Anker und Länge des Primärfensters | am **Funk-/Referenzzeitpunkt** verankert, bis ca. **4,5 s** danach; als Oracle-Segmentierung deklariert | Label-Versatz bis +8,64 s; kürzester Abstand zweier unabhängiger Ereignisse 5,60 s (nach Meldungen; nach Labels 6,2 s); induzierte Erschütterung 1,25–3,25 s und Motion-Rückstellung 3,8 s liegen innerhalb |
| D2 | Episodenfenster | länger, getrennt ausgewertet; darf den nächsten Zustandswechsel enthalten, dann aber nur in Episodenmerkmalen | Restore bis ~33,5 s, Fast Poll 5,5–7 s |
| D3 | Anker in eth0-only unter A/C | Oracle-Anker aus der Referenz, ausdrücklich als Informationsvorsprung gegenüber A2 gekennzeichnet; realistische Zahl nur aus Problem B | auf 443 gibt es in A/C keinen eigenen Ereignisanker |
| D4 | Negativklasse (IDLE) | gleiche Länge und **gleiche Verankerung** wie die Ereignisfenster, zusätzlich frame-verankerte Hard Negatives (52/51/50/53/57 B); Deckelung je Run; B-SESSION-Regel (Phase 1); je Config und Run bilanziert | verhindert das Anker-Artefakt: Ereignisfenster beginnen immer an einem 52-B-Frame, zufällige IDLE-Fenster fast nie |
| D5 | eth0-Merkmale je Sicht | A2: nur Verkehr, der das Gateway passiert; A3: zusätzlich 8444 und **RST auf dem 8444-Pfad**; RST immer **je Pfad** berechnen | RST/h: B 347, D 358 (8444, vom Client); A 0,6, C 1,0 (443, Gegenstelle) |
| D6 | Cross-Layer-Merkmale | nur Koinzidenz mit Toleranz (z. B. Follow-up in ±1–2 s), keine Latenzwerte als Merkmal | Drift je Run nicht korrigierbar; realer Fusions-Angreifer hat zwei unabhängige Uhren |
| D7 | Regelbaseline je Sicht | Zigbee: 52 → 51 B = Motion usw.; A3: Größentabelle 8444; Problem B: Kandidatenregel. Je Trainingsfalte festgelegt, nie am Testteil nachjustiert | zeigt, was ML über offensichtliche Signaturen hinaus leistet |
| D8 | Zustand in Problem B | ob der beobachtete Wechsel OPEN/CLOSE als Live-Zustand genutzt wird; dann Anfangszustand als Annahme deklarieren | wahrscheinlich wichtigster Hinweis für OPEN gegen CLOSE im kurzen Fenster |
| D9 | endgültige Merkmalsliste | Familien vorab aus Mechanismus und Literatur (Tabelle in 5.2); datengetriebene Auswahl nur innerhalb der Falten | vermeidet Auswahl-Leakage |

**Neu zu berechnen, sobald D1–D4 feststehen:** IDLE-Zahlen je Config und Run.
Die folgende Tabelle gilt **nur für die alten 40-s-Kacheln** und dient als
Orientierung; in B ist B-SESSION enthalten.

| Config | kurze Baselines | lange Baselines | Ereignisruns | Runs mit IDLE |
|---|---:|---:|---:|---:|
| A | 44 | 1079 | 22 | 8 |
| B | 107 | 2139 | 44 (+7 COMBI) | 17 |
| C | 22 | – | 27 | 6 |
| D | 44 | – | 22 | 7 |

### Phase 4 – Stufe 5 neu bauen [geplant]

```text
build_windows   (Primär- und Episodenfenster, IDLE, Hard Negatives)
      ↓
build_features  (eine gemeinsame Merkmalsmatrix, jedes Merkmal genau einmal definiert)
      ↓
make_feature_set (Auswahl von Zeilen und Spalten, rechnet selbst nichts)
```

Feature-Sets:

| | A | B | C | D | pooled |
|---|---|---|---|---|---|
| Zigbee-only (A1) | ✓ | ✓ | ✓ | ✓ | ✓ |
| eth0 (A2) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fusion (A1+A2) | ✓ | ✓ | ✓ | ✓ | ✓ |
| eth0 (A3), Fusion (A1+A3) | – | Variante | – | Variante | Variante |

Das ergibt 12 konfigurationsspezifische und 3 gepoolte Hauptmodelle; A3 kommt
als gekennzeichnete Variante hinzu. In A und C sind A2 und A3 gleich, weil es
keinen lokalen Client gibt.

**Tests ergänzen** (in `tests/test_invarianten.py`):
- keine B-SESSION-App-Phase und keine Sonderintervalle in IDLE
- IDLE und Ereignisse gleich verankert
- A2-Sets enthalten keine lokalen Pakete und kein RST des 8444-Pfads
- verbotene Spalten
- GEN nie in Sets

### Phase 5 – Evaluation Problem A [geplant]

- Splits immer nach Run; GEN nie; COMBI getrennt.
- **Je Config:** A, C und D sind explorativ (2 Runs je Klasse); Ergebnisse je
  Falte berichten.
- **Pooled:** Leistung zusätzlich je Config; prüfen, ob die Konfiguration statt
  des Ereignisses gelernt wird.
- **LOCO:** eigener Transfertest. Bei Fensterereignissen trennt LOCO
  Konfiguration und Datum **nicht**.
- **Datumstests** nur, wo möglich: Motion in A, Erschütterung in A/B/C, B-A
  gegen B-LONG-A.
- Jeder Wert steht neben der Regelbaseline (D7).
- Metriken: Macro-F1, Precision/Recall/F1 je Klasse, Konfusionsmatrix.

### Phase 6 – Problem B End-to-End [geplant]

- Kandidatengeneratoren je Sicht:
  - Zigbee: 52-B-Kandidat mit Kontext
  - A3: 8444-Transaktion außerhalb des Leerlaufmusters
  - A2 unter A/C: bisher kein Generator belegt; wenn keiner gefunden wird,
    ist das selbst ein Ergebnis
  - Fusion: Zigbee-Kandidat plus eth0-Kontext
- Deduplizierung: induzierte Erschütterungen, Motion-Rückstellung,
  Wiederholungen.
- Metriken: Ereignis-Precision/Recall/F1, Fehlalarme pro Stunde/Tag, Latenz,
  Deduplizierungsfehler, je Klasse und Config.
- Am Ende einmalig GEN, mit Hinweis auf den gleichzeitigen Datumseffekt.

### Phase 7 – IDS [später]

- Das IDS baut auf dem metadatenbasierten Ereigniserkenner auf; es vergleicht
  **keine** entschlüsselten Zustände. Die entschlüsselte Referenz dient nur der
  Bewertung.
- Aus Phase 1/2 wird die Normalbasis vorbereitet:
  - Counter- und Sequenznummernfortschritt, legitime Wiederholungen
  - Poll-Takte, Long-Poll-Zyklus, Cloud-Takte, TCP-Wiederholungsrate
  - normale Abweichungen zwischen Funk- und Meldeebene in **beiden** Richtungen:
    - Funk ohne Meldung: Supervisionsberichte, Motion-Rückstellung,
      Statusframes aus K30
    - Meldung ohne Funk: System- und Client-Meldungen, Sniffer-Verluste
  - Uhrendrift bei langer Laufzeit (~14 s pro Tag) → periodische
    Neusynchronisation nötig
- Angriffsszenarien erst aufnehmen, wenn Definition, reproduzierbare Daten,
  erwarteter Effekt und Fehlalarmquelle feststehen. Ein physisch blinder Sensor
  ist passiv nicht erkennbar (Grenze).
- Die zentrale Forschungsfrage spricht von einem ML-basierten IDS. Die
  Formulierung ist an den geplanten, teils regelbasierten Aufbau anzupassen
  (in der Einleitung erledigt).

---

## 5. Merkmalskandidaten (Kurzfassung)

### 5.1 Je Sicht

**Zigbee (A1):**
- Volumen, Längenhistogramm, beobachtbare Frame-Typen (ohne
  `zbee_nwk_cmd_id`)
- Rollen auf adressierbaren Frames
- Data Requests und Poll-IAT, Fast-Poll-Episoden
- Sequenzen aus Größe, Rolle und Data Requests (z. B. Motion:
  `K>C:52 K>C:51 K>C:req10 C>K:43 …`, 40 von 50)
- Bursts, Paar 52 → 51 B
- Episode: Restore, Fast-Poll-Nachlauf

**eth0 (A2):**
- Pakete, Bytes, IAT, Bursts, Teilfensterprofil (Anzahl/Breite neu
  festlegen)
- 443 je Richtung, Gegenstellenzahl (Klassen, keine IPs)
- RST und Flags nur auf WAN-Pfaden

**eth0 (A3):** zusätzlich 8444-Transaktion, Payload je Richtung,
Transaktionsdauer, Abweichung vom Long-Poll-Zyklus, RST des 8444-Pfads.
Fensterübergreifende Größen nur mit definiertem Rückblick (Problem A) oder als
Live-Zustand (Problem B).

**Fusion:** Einzelkanalmerkmale plus Koinzidenz „Zigbee-Kandidat → eth0-Follow-up
innerhalb einer Toleranz“, verglichen mit der Zufallsrate. Kein Follow-up-Merkmal
dort, wo der Pfad unter der Sicht nicht existiert.

### 5.2 Literaturbezug

Die Literatur begründet die **Familie**, die Daten die **Operationalisierung**.

| Familie | Entscheidung | Literatur |
|---|---|---|
| gemeinsame Featureberechnung, danach Set-Auswahl | übernehmen | Pipeline-Entscheidung |
| Regelbaseline je Sicht | übernehmen als Vergleichswert | methodisch |
| Paketlängen, Längenmuster | übernehmen | ZPA, ZLeaks, PINGPONG |
| Frame-Typ-Anteile (nur ohne Schlüssel sichtbar) | übernehmen | Analyzing Zigbee Traffic |
| Periodizität, Poll-Timing | übernehmen | ZLeaks, BehavIoT |
| Burstsegmentierung | übernehmen, Gap-Schwelle datenbasiert | Ahsan et al. |
| Sequenzen aus Größe und Richtung, inkl. Data Requests | übernehmen | IoTEvent, PINGPONG |
| Teilfensterprofil | übernehmen, Parameter neu | Peek-a-Boo, Smart Home is No Castle |
| 52 B als Kandidat, nicht als Detektor | übernehmen | PINGPONG |
| Poll/ACK pauschal filtern | nicht übernehmen | IoTAthena |
| Normalprofil, Ursache-Wirkung (IDS) | übernehmen, später | CP-IoT |
| periodisch gegen ereignisgetrieben trennen | übernehmen | BehavIoT |

Aus dem Archiv werden **keine** Ein- oder Ausschlüsse übernommen (u. a.
`len_std`, IAT-Histogramm, Richtungsaufteilung, Längensequenz, GRU/RNN,
klassenabhängige Fensterlängen).

---

## 6. Offene Punkte außerhalb der Phasen

- Netzwerkschlüssel in zehn versionierten JSON-Exporten
  (`01_motion_detection/…`, `04_anlernen_key/files/…`): Entfernen oder
  History-Bereinigung entscheiden.
- `zahlen.tex`: 82 übernommene Archivmakros ersetzen oder entfernen.
- `analysis_pipeline/analyze_*` (Punkt 5 der Pipeline-Umstellung):
  - `analyze_eth_structure` [4]/[5] auf `reference_source = api` filtern
  - `analyze_eth_structure` [3] (300-s-Takt) korrigieren
  - `analyze_event_structure` für die 28 neuen induzierten Erschütterungen
    anpassen
  - `analyze_signatures` ohne die Kategorie „nicht bewertbar“
- Thesis 03b: Stichpunkte `ANPASSEN (Pipeline 26.09.)` ausformulieren.
