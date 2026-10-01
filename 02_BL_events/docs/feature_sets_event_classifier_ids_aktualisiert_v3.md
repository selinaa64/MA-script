# Arbeitsplan: Analyse der Aufnahmen und Aufbau der Feature-Sets

Stand: 26.09.2026. **Arbeitsplan, kein Endstand.** Das Vorgehen darf sich im
Verlauf ändern; Änderungen werden hier nachgetragen.

Nachträge:

- 29.09.2026: 8444-Seitenkanal korrigiert (Abschnitt 2.1, Phase 2, D5, D7,
  Phase 4, Phase 6, 5.1). Die Antwort auf ein Ereignis ist exakt je Meldung
  bestimmt; OPEN ist nicht 11–12 kB. A3 wird Regeltabelle statt Modell.
- 02.10.2026: Phase 1 (Baseline-Analyse) abgeschlossen und eingetragen
  (Abschnitte 1.1, 2.1, 3, Phase 1, Phase 2, D1–D6, Phase 6, Phase 7, 5.1, 6).
  Überholt und korrigiert: Vor- und Nachlauf der App-Sitzung, „Fast-Poll-Folgen
  ohne Ereignis“ als eigene Erscheinung, RST-Raten auf 8444, Dauer des Fast
  Poll. Neu: Schritt U1, drei Sonderintervall-Arten ohne Referenz,
  gemeinsames Modul `analyse_kern.py`. Einzelheiten und alle Zahlen:
  `docs/baseline_analyse_uebersicht.md`.
- 02.10.2026 (2): Phase 2 (Ereignisanalyse) umgesetzt und eingetragen
  (Abschnitt 3, Phase 2, D6). **D6 festgelegt:** Kopplung der Kanäle mit
  ±0,5 s symmetrisch um den Zigbee-Anker (vorher Vorschlag ±1–2 s). Baseline-K1
  rechnet seitdem symmetrisch; die K1-Zahlen in diesem Dokument sind
  nachgezogen. Einzelheiten und alle Zahlen:
  `docs/ereignis_analyse_uebersicht.md`.
- 02.10.2026 (3): Audit der Ereignisanalyse. Die Zuordnung der
  Long-Poll-Blöcke (Schritt F) läuft jetzt über die API als Prüfreferenz;
  korrigiert: ±0,5 s deckt 225 von 228 Ankern (98,7 %, vorher 99,1 %), Spanne
  des Versatzes bis +1,11 s, kein ungeklärter A3-Kandidat (vorher „2 ohne
  Anker“). D6 bleibt bei ±0,5 s. Systemmeldungen sind bekanntes
  Nicht-Zielereignis (Hard Negative) statt Störintervall.
- 02.10.2026 (4): **Phase 3 entschieden:** D1 (Primärfenster −0,5 bis +4,5 s),
  D2 (Verknüpfungsregel statt Episodenfenster), D8 (Live-Zustand nur in
  Problem B), D9 (Merkmalsliste, Abschnitt 5.1 neu). Abschnitt 2.2 um die
  Regel zur Kurzadresse als Gruppierungsschlüssel ergänzt.
- 02.10.2026 (5): Folgemeldungen in Problem A entschieden (2.3),
  `zweiter_52_abstand_s` als Ablationsmerkmal (5.1), Phase 4 ohne
  Episodenfenster. `features/build_windows.py` umgesetzt und geprüft
  (Phase 4).
- 02.10.2026 (6): **D4 entschieden.** `build_windows` erzeugt den
  vollständigen Fensterpool ohne Deckel; Auswahl und Ausgleich erst in
  `make_feature_set` bzw. im Training. Die 60/150-s-Sperren bleiben als
  „clean idle“ für Problem A. Auswahlfluss je Run und Herkunft als QC.
- 02.10.2026 (7): **Fokus-Knoten-Regel entschieden** (5.1): eine
  labelunabhängige Regel für alle Fenster statt des Oracle-Knotens.
  Undefinierte Merkmale bleiben NaN; Imputation erst in den Falten.
  Negative werden je Herkunft getrennt ausgewertet.
- 02.10.2026 (8): `build_features` und `make_feature_set` umgesetzt (Phase 4).
- 02.10.2026 (10): Hauptlauf, Ablationen und Robustheit gelaufen;
  A1-Hauptkonfiguration freigegeben (logistische Regression, Kern + Abstand,
  C = 1). **A2 bereinigt:** `a2_nutzlast_vom/zum` sind nicht mehr Merkmal für
  LR/RF (Gruppe `a2_signatur`), wie D5 es verlangt. Stand und Zahlen:
  `docs/problem_a_freeze.md`.
- 02.10.2026 (9): Faltenschema, Gewichtung, Modelle des Hauptlaufs,
  Hyperparameterstrategie und Regelbaseline D7 festgelegt (Phase 5).
  Merkmale als `offline_and_live` bzw. `offline_oracle_only` gekennzeichnet
  (2.3, 5.1).
  Nachlauf-Merkmale aus dem A1-Kern genommen; A2- und Fusionsspalten mit
  `requires_fold_fit`; kein globales Sampling, Ausgleich über Gewichte je
  Falte.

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
  - `python tests/test_invarianten.py`: 10 bestanden, 6 übersprungen (Stand
    29.09.); die übersprungenen betreffen die noch nicht neu gebauten Fenster
    und Feature-Sets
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
- **Baseline-Analyse (Phase 1) abgeschlossen:** alle Schritte umgesetzt,
  Ausgaben unter `pipeline_output/analysis_new/baseline/`. Zurückgestellt sind
  S4 und F1. Die Sonderintervalle sind noch nicht in die Pipeline übernommen.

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
| **eth0 (LAN)** | A3, lokales Netzsegment | zusätzlich Verkehr zwischen Controller und lokaler Integration (8444) | A2 plus Längentabelle der 8444-Antwort (Regel, kein Modell) |
| **Fusion** | A1 + A2, Variante A1 + A3 | beide Ebenen | Einzelkanal- plus Cross-Layer-Merkmale |

Begründung der Trennung A2/A3 [belegt]:
- In B und D sind 43–56 % der Pakete des Controllers LAN-intern, fast nur
  8444 zum Client.
- In A und C ist es rund 1 %, und das ist DNS zum Gateway.
- Ein Router sieht LAN-internen Unicast normalerweise nicht; im Testbed war
  der Pi Gateway, Capture-Host und Client zugleich.
- Folge: Unter A2 gilt für eth0 praktisch B ≈ A und D ≈ C. Im
  Konfigurationstest (F2) bestätigt: Unter A2 trennt keine von 15 Kenngrößen
  die Runs mit lokalem Client von denen ohne; 6 von 14 trennen A/B von C/D.
  Der Funkverkehr trennt auf keiner der beiden Achsen (0 von 9).

Hauptsicht für eth0 ist A2. A3 ist eine Variante für B/D, die ausdrücklich
als stärkere Position gekennzeichnet wird.

Einschränkung zu A3 [belegt]: Der 8444-Verkehr stammt vom eigenen
Referenz-Client, der die Long-Poll-Ground-Truth aufzeichnet. A3 beobachtet
also das Messinstrument. Das Szenario gilt nur für Installationen mit einer
lokalen Integration, die dieselbe Schnittstelle abfragt, und wird so
gekennzeichnet. Auch das Verbindungsverhalten auf diesem Pfad (neue
TLS-Verbindung je Abfrage, RST durch den Client) ist Verhalten des Clients,
nicht der Zentrale. In E3 bestätigt: Auf 8444 öffnet immer der Client, der
Abbau beginnt mit seinem FIN, und alle RST stammen von ihm.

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

**Kurzadresse als Gruppierungsschlüssel [entschieden 02.10.2026]:** Die
beobachtbare Zigbee-Kurzadresse darf ausschließlich als ephemerer Schlüssel
innerhalb eines Runs bzw. des aktuellen Zusammenhangs dienen, um Frames
demselben Sender zuzuordnen (`same_node_as_candidate`). Der Adresswert selbst
ist nie Merkmal und wird nicht über Runs hinweg als Geräteidentität verwendet.
EUI-64 und jede absolute Geräte-ID bleiben verboten.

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
- **Folgemeldungen in Problem A [entschieden 02.10.2026]:** Induzierte
  Erschütterung, Rückstellung (auch die einer eigenständigen Erschütterung)
  und der zweite Bewegungsaustausch bekommen kein eigenes Fenster und keine
  Zielklasse. Sie dürfen auch nicht als `idle` gesampelt werden. Sie bleiben
  als beobachtbarer Kontext im Primärfenster ihres Zielereignisses, wenn sie
  hineinfallen. In Problem B dürfen sie als Low-Level-Kandidaten erkannt und
  über die D2-Regel einem vorherigen Ereignis zugeordnet werden.
- **Problem A und Problem B bleiben strikt getrennt [bekräftigt 02.10.2026].**
  Problem A beantwortet mit Oracle-segmentierten Fenstern: „Sind die
  Aktionen anhand dieser Metadaten separierbar?“ Problem B beantwortet später
  im kontinuierlichen Verkehr: „Kann der Angreifer selbst Kandidaten finden,
  daraus live-taugliche Merkmale bilden, Aktionen klassifizieren und Folgen
  deduplizieren?“ Aus Problem A folgt keine Aussage über den Live-Betrieb.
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
Phase 1  Baseline-Analyse            analyze_baseline.py + analyse_kern.py   erledigt
Phase 2  Ereignisanalyse             analyze_events.py + analyse_kern.py     erledigt
Phase 3  Entscheidungen vor Stufe 5  Fenster, Negativklasse, Sichten, Featureliste
Phase 4  Stufe 5 neu bauen           features/, models/ (neu)
Phase 5  Evaluation Problem A        je Config, pooled, LOCO, Datum, Regelbaseline
Phase 6  Problem B End-to-End        Kandidaten, Deduplizierung, Live-Metriken, GEN
Phase 7  IDS (später)                Normalinvarianten → eigene Angriffsdaten
```

Grundregel für Phase 1 und 2: dieselben Funktionen und Definitionen für
Baseline und Ereignisse. Jede Kennzahl hat einen benannten Abnehmer (Thesis,
Merkmal oder IDS). Umgesetzt [belegt]: Die Schritte, das Einordnen, die
Hilfsfunktionen und alle Suchparameter stehen in
`NEW_analysis_captures/analyse_kern.py`; `analyze_baseline.py` enthält nur,
was die Baseline betrifft (Laden, S2, S3, F2, Durchlauf).

---

## 4. Die Phasen im Einzelnen

### Phase 1 – Baseline-Analyse [belegt]

Skripte: `NEW_analysis_captures/analyze_baseline.py` und `analyse_kern.py`.
Alle Zahlen dieses Abschnitts stammen aus `pipeline_output/analysis_new/baseline/`.
Ausführliche Fassung mit Problemen und Folgerungen:
`docs/baseline_analyse_uebersicht.md`.

| Schritt | Inhalt | Ergebnis | entscheidet über |
|---|---|---|---|
| S2 | Ereignisfreiheit, übernommen aus der Referenz | Prüfung mit Abbruch | Gültigkeit der Referenz |
| U1 | Überblick: Einordnen (Rolle, Rahmenart, Dienst, Sicht), Inventar je Kanal, Zeitverlauf, Auffälligkeiten. Ersetzt Z1, E1 und das frühere Einordnen | `zigbee_inventar.csv`, `eth_inventar.csv`, `zeitverlauf/`, `auffaelligkeiten.csv` | Grenzen der Sonderintervalle |
| S3 | Sonderintervalle markieren | `baseline_sonderintervalle.csv` | Negativklasse |
| Z2–Z4 | Zigbee: Poll-Takte und Pollfolgen je Knoten; Längen und Austausch-Signaturen; Zähler und Wiederholungen | sechs CSVs | Merkmale, IDS-Normalbasis |
| E2, E3 | eth0: Blöcke und Blockklassen; Verbindungsverhalten | drei CSVs | A2/A3-Merkmale |
| T | Taktkatalog: Periode, Streuung, Anteil der Fenster je Fensterlänge | `baseline_takte.csv` | Hard Negatives, IDS-Regeln, D1 |
| KR | Kandidatenrate je Generator | `baseline_kandidaten.csv`, `…_zeitpunkte.csv` | Problem B, Negativklasse |
| K1 | Zufallskoinzidenz Zigbee ↔ eth0, exakt gerechnet | `baseline_koinzidenz.csv` | Cross-Layer-Merkmale |
| F2 | Konfigurationstest | `baseline_konfiguration.csv` | Merkmalsauswahl, Leckage |
| S4, F1 | August gegen September; Fensterprofil | zurückgestellt | – |

**Sonderintervalle [belegt]** (29 in den 13 Baselines):

| Art | Grenze aus | Fundstellen |
|---|---|---|
| `app_sitzung` | Kontextmarker `app_open` bis `app_close` | B-SESSION, je 185 s |
| `update_download` | SoftwareUpdate-Meldungen; Beginn am ersten Paket der Update-Verbindung (0,9 s vor der ersten Meldung) | B-LONG ab 27 953 s (+7,76 h), 93 s, 13,4 MB |
| `client_fehlerschleife` | Fehlerantworten im Long-Poll-Mitschnitt | B-LONG, letzte 92,5 s |
| `systemmeldung` | API-Meldung ohne Sensorbezug | 5 in B-LONG, 1 in B-SESSION run01 |
| `sniffer_loss` | Counter-Lücke, eingegrenzt über die MAC-Sequenznummer | 5, alle am Bewegungsmelder |
| `cloud_neuaufbau` | nur am Verkehr: Abbau und Aufbau einer 443-Verbindung in einem Vorgang | B-B run02, zweimal B-LONG, B-LONG-A |
| `verbindung_ausser_takt` | nur am Verkehr | 6 |
| `verbindungsversuch` | nur am Verkehr: 11 SYN ohne Antwort über 69 s | je 2 in B-LONG und B-LONG-A |

- **B-SESSION ist ein eigener Zustand „App-Sitzung“, kein Ersatz für C.** 443
  während der offenen App: rund 41 kB/min. Der App-Verkehr läuft über eine
  bestehende Verbindung (die mit dem 90-s-Takt), nicht über eine neue.
- **Überholt:** „0–2 min nach dem Schließen 11 kB/min“ und „run02 vor dem
  Öffnen 15 kB/min“. Diese Werte waren der normale Aufbau der Takt-Verbindung
  (rund 13 kB alle 300 s), der zufällig in das Messfenster fiel. Der echte
  Nachlauf beträgt rund 30 s. Aus B-IDLE auszuschließen ist die App-Phase
  selbst.
- **Überholt:** Die Fehlerschleife dauert 92,5 s im Gültigkeitsfenster, nicht
  rund 108 s (das war der Abstand zum Aufnahmeende).
- **Abweichung von der Pipeline:** Die Analyse grenzt Counter-Lücken ein (in
  B-B run01 10,9 s); `build_busy_intervals.py` sperrt weiter die ganze Spanne
  plus Rand (689 s). Die Abweichung geht in die sichere Richtung und ist in der
  Thesis zu nennen.
- Sonderintervalle gelten in der Analyse für beide Kanäle zugleich.

**Hard-Negative-Katalog Zigbee [belegt]** (Baselines, Sensorknoten). Die
Bedeutung stammt aus der Entschlüsselung und dient nur der Beschreibung, nie
als Merkmal. Signatur = Folge der Datenframes zwischen Knoten (K) und
Koordinator (C):

| Vorgang | Knoten | Signatur | Periode | Anzahl |
|---|---|---|---:|---:|
| Check-in | Bewegung | `K>C:51 C>K:43 C>K:48 K>C:43` | 540,8 s | 253 |
| Check-in | Bewegung | `K>C:46 C>K:43 C>K:49 K>C:48 K>C:43 C>K:43` | 540,8 s | 248 |
| Check-in | Kontakt | `K>C:46 C>K:43 C>K:49 K>C:43` | 1620,3 s | 82 |
| Supervisionsbericht ohne Zustandswechsel | Kontakt | `K>C:52 C>K:43` | 7201,3 s | 18 |
| Batteriebericht | Kontakt | `K>C:50 C>K:43` | 7201,4 s | 19 |
| OTA-Abfrage | Kontakt | `K>C:57 C>K:43 C>K:47 K>C:43` | 28 807 s | 4 |
| 53 B | beide | `K>C:53 C>K:43` | rund 65 600 s | je 3 |

- 52 B kommt in der Baseline nur vom Kontaktknoten und nur als Bericht vor;
  51 B nie allein; das Paar 52 → 51 B in keiner Baseline.
- **Überholt:** „Fast-Poll-artige Folgen ohne Ereignis“ sind keine eigene
  Erscheinung. 657 von 658 schnellen Pollfolgen folgen auf einen Datenframe
  desselben Knotens, also auf einen der Vorgänge oben. Raten: 13,4 je Stunde
  (Bewegung), 3,4 je Stunde (Kontakt).
- Der Supervisionsbericht ist der härteste Hard Negative: Ereignislänge plus
  Pollfolge. Er löst keinen Folgeverkehr auf eth0 aus (0 von 18).

**Hard-Negative-Katalog eth0 [belegt]:**

| Vorgang | Dienst | Periode | Größe |
|---|---|---:|---|
| Lebenszeichen der Dauerverbindung | 443 | 10,00 s | 35 B / 31 B Nutzlast |
| leere Bestätigungen je Dauerverbindung | 443 | 20,48 s | ohne Nutzlast |
| Aufbau der Takt-Verbindung, mit DNS davor | 443 | 300,3 s | 12–15 kB, mehrere Größenformen |
| Long-Poll-Zyklus, leere Antwort | 8444 | 31,31 s | drei Blöcke, bytegenau |
| DNS | 53 | 300,3 s | 4 Pakete |
| selten | 443 | – | Cloud-Neuaufbau, Verbindungsversuch, Update, App-Sitzung |

Der Aufbau der Takt-Verbindung wird am DNS-Namen vor dem SYN erkannt, nicht an
Dauer oder Größe.

**Stand gegenüber „Fertig, wenn“:** Alle Tabellen werden reproduzierbar
erzeugt. Offen sind die Übernahme von S3 in die Pipeline und die Makros für
Kapitel 6.

### Phase 2 – Ereignisanalyse [belegt]

Gleiche Funktionen wie Phase 1 (aus `analyse_kern.py`), angewendet auf den
Entwicklungssatz (30 Runs). Umgesetzt in `analyze_events.py` mit den Schritten
U1, S, A, Z2–Z4, E2, E3, KR, P, N, F, V; Ausgaben unter
`pipeline_output/analysis_new/events/`. Blockpause, Klassenvertreter,
Bezugsliste und Leerlaufzyklus stammen eingefroren aus der Baseline
(`baseline_bezug.json`). Anker ist der Zigbee-Ereignisframe; die Referenz
liefert nur Metadaten. Alle Zahlen: `docs/ereignis_analyse_uebersicht.md`.

**Fragen, die die Baseline hinterlassen hatte, und die Antworten [belegt]:**
- Hat ein Kontaktereignis eine andere Austausch-Signatur als der
  Supervisionsbericht `K>C:52 C>K:43`? **Nein.** Öffnen, Schließen,
  Erschütterung und Rückstellung haben genau diese Signatur (334 von 335
  Ankern). Zigbee allein trennt ein Kontaktereignis nicht über die Signatur
  vom 2-h-Bericht und OPEN nicht von CLOSE.
- Unterscheidet sich die Pollfolge nach einem Ereignis von der nach einem
  Check-in? **Beim Bewegungsmelder ja** (18 Polls in 6,9 s gegen 8 in rund
  3 s), **beim Kontaktknoten kaum** (11 Polls in 5,5 s gegen 13 in rund 7 s).
- Ist die Länge des Ereignisframes immer 52 B? **Ja,** 388 von 388, gemessen
  in Schritt P.
- Was sind die Beacons eines unbekannten Senders? **Offen.** Dazu drei Frames
  ohne Sequenznummer in E-W-C/run01.
- Trägt das Pending-Bit? **Am Anker nicht** (immer nicht gesetzt). Im
  Nachlauf trägt beim Kontaktknoten ein ACK je Ereignis das Bit.

| Schritt | Inhalt | Stand |
|---|---|---|
| E-a | Versatz Label → Meldung je Klasse, Run und Config | [belegt, Tabelle unten] |
| E-b | Primärsignatur (kurz, am Funkanker) getrennt von der Episode (lang) | [belegt] Schritte P und N; getrennte Bereiche `p_bis_ns` und `episode_bis_ns` |
| E-c | Motion: Paar 52 → 51 B, Abstand, Sequenz inkl. Data Requests, zweiter Austausch nach 3,8 s | [belegt] Signatur in 47 von 49 Fällen gleich, nie in der Baseline; zweiter 52-B-Austausch nach 3,77–3,89 s in 49 von 49 Fällen, ohne Referenzmeldung und ohne Long-Poll-Block |
| E-d | OPEN/CLOSE: primärer Kontaktframe, induzierte Erschütterung, nächster Zustandswechsel getrennt | [belegt] induzierte Erschütterung nach OPEN 45/49 bei 1,72 s (1,47–2,12), nach CLOSE 23/49 bei 2,35 s (2,20–2,50), gemessen zwischen den Funkframes |
| E-e | Erschütterung: Auslösung, Signatur, Rückstellung; Vergleich mit 52-B-Supervisionsberichten | [belegt] gleiche Signatur wie der Supervisionsbericht; Rückstellung 30,0 s nach der **letzten** Erschütterung: schließt das Fenster währenddessen, kommt keine neue Beginn-Meldung und die Rückstellung 32,2–32,5 s nach dem Schließen (26 Fälle, bis 59,8 s nach Beginn) |
| E-f | eth0 je Config und Sicht (A2/A3): Folgeverkehr am Anker, 443 gegen Hard Negatives; 8444 als Längen-Seitenkanal | [belegt] Schritt F. A3: Zuordnung über die API-Referenz (235 Kandidaten, 235 API-Meldungen, alle eindeutig gepaart); 228/228 Anker mit Block; Nutzlast 1004/1006/1037/1054/1060 B je Meldung, in 28 Fällen +781 B (1785/1818/1835/1841); stimmt mit der Record-Tabelle unten überein. A2: nur mit App (C, D), Blockgröße streut, 509 Kandidaten ohne Anker in der Nähe. Fenstermerkmale und Teilfensterprofil: nicht gerechnet, gehört zu Phase 4 |
| E-g | Cross-Layer: Kandidat der anderen Sicht innerhalb der Toleranz; Vergleich mit K1 | [belegt] Toleranz ±0,5 s symmetrisch (D6). Ereignis: A3 225/228 (98,7 %), A2 (C, D) 130/153 (85,0 %) der Anker. Baseline-K1 bei ±0,5 s: irgendein A2-Block zufällig 21–32 %, A2-Kandidat 0 % in A/B und rund 5 % in C/D, irgendein 8444-Block 7 %, A3-Kandidat 0 %; 2-h-Berichte mit A3-Kandidat 0 von 12. Bei A2 erhöht ±2 s die Abdeckung nur scheinbar (151, davon 136 eigene) |
| E-h | Problem-B-Vorbereitung: Candidate Recall, Latenz, Mehrfachkandidaten je Generator; Gegenstück zu den Fehlkandidaten aus KR | [belegt] A1: Recall 388/388 (387 verschiedene Frames), 58 Kandidaten ohne Referenz (51 zweiter Bewegungsaustausch, 6 Wiederholungen, 1 Rückstellung ohne Referenz). A3: kein ungeklärter Kandidat; 3 ohne Zigbee-Anker, alle durch API-Meldungen erklärt (Batteriestand; Beginn und Rückstellung einer Erschütterung ohne Funkframe). Versatz A3 minus Funkanker: Median −0,033 s. Zuordnung nur über die Zeit: 1 von 228 falsch |
| E-i | Merkmalseffekte je Run, Config und Datum; ist der Klasseneffekt größer als der Config-/Datumseffekt? | [teilweise] Schritt V stellt Baseline und Ereignis je Config nebeneinander; die Werte sind in A–D praktisch gleich. Datum zurückgestellt |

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

**8444-Seitenkanal [belegt, nur A3]** (Ad-hoc-Prüfung 29.09.; wird in E-f als
Funktion übernommen):

Aufbau: Jede Long-Poll-Abfrage ist eine eigene TLS-Verbindung mit
Client-Zertifikat. Die Zentrale sendet je Verbindung den Handshake, einen
Application-Data-Record von 592 B und dann ein Paket mit vier
Application-Data-Records. Dessen **zweiter Record** trägt die Meldung. Der
Handshake ist konstant, deshalb ist auch die Summe je Verbindung eindeutig.

Sensormeldungen in den 20 Ereignisruns mit API-Client (inkl. COMBI und GEN):

| Meldung | Länge 2. Record | Summe je Verbindung (Zentrale → Client) | n |
|---|---:|---:|---:|
| OPEN | 273 B | 6011 B | 39 |
| CLOSED | 275 B | 6013 B | 39 |
| MOTION | 305 B | 6044 B | 34 |
| Erschütterung erkannt | 328 B | 6067 B | 82 |
| Erschütterung zurückgesetzt | 322 B | 6061 B | 82 |

Alle übrigen Antworten auf 8444, über alle B-/D-Runs einschließlich Baselines:

| Antwort | Länge 2. Record | n |
|---|---:|---:|
| leer (Zeitablauf, keine Meldung; Summe je Verbindung 5794 B) | 56 B | alle übrigen |
| Batteriestand (Systemmeldung, E-M-D run02) | 214 B | 1 |
| Software-Update und zwei unbekannte Meldungen (B-LONG) | 492–644 B | 4 |
| unbekannte Meldung (B-SESSION run01) | 818 B | 1 |
| Client-Fehlerschleife, letzte ~92 s von B-LONG | 118 B | 74 |

- Alle 276 API-Sensormeldungen haben genau die Länge ihrer Meldung, ohne
  Ausnahme. Die Tabelle ist ein Nachschlagewerk, kein Klassifikationsproblem.
- Die kurzen Baselines B-B und B-D enthalten nur leere Antworten; dort
  entsteht also kein einziger Fehlkandidat.
- OPEN und CLOSED unterscheiden sich um 2 B (Zustandstext „OPEN“ gegen
  „CLOSED“). Die Recordlängen sind nicht auf eine Blockgröße gerundet; die
  Verschlüsselung polstert hier also nicht auf, und die Länge des Klartexts
  ist bytegenau sichtbar.
- Induzierte Erschütterungen kommen in eigenen Verbindungen. Die früher
  notierten „11–12 kB für OPEN“ entstanden, weil zwei Verbindungen (OPEN und
  induzierte Erschütterung) in einem Fenster summiert wurden.
- Gilt für diese Firmware und dieses JSON-Format. Zwischen August und
  September sind die Längen gleich; das Format hat sich also nicht geändert.
- Einschränkung aus 2.1: Der Client ist das eigene Messinstrument.

**Fertig, wenn:** für jede Merkmalsfamilie ein Baseline-/Ereignis-Vergleich je
Config und Run vorliegt und die Entscheidungen aus Phase 3 begründet werden
können.

### Phase 3 – Entscheidungen vor Stufe 5 [D1, D2, D4, D6, D8, D9 entschieden; D3, D5, D7 Vorschlag]

| Nr. | Entscheidung | aktueller Vorschlag | Begründung |
|---|---|---|---|
| D1 | Anker und Länge des Primärfensters | **entschieden (02.10.2026):** am Zigbee-Anker verankert, **−0,5 s bis +4,5 s**; als Oracle-Segmentierung deklariert | Enthält die diskreten Primärfolgen: Primärsignatur (nach rund 0,5 s vollständig), induzierte Erschütterung (67 von 67 bis 2,5 s), zweiter Bewegungsaustausch (3,77–3,89 s). Die 0,5 s vor dem Anker entsprechen D6 (77 % der A3-Blöcke liegen wegen der zwei Uhren scheinbar vor dem Funkframe). **Gegen +6 s:** gewinnt nur Poll-Nachlauf des Kontaktknotens (5,51 s), erfasst den der Bewegung (6,9 s) trotzdem nicht und hat nur 0,17 s Reserve zum kürzesten Abstand Öffnen → Schließen (6,17 s). Poll-Nachlauf deshalb nur als im Fenster abgeschnittene (zensierte) Merkmale; vollständige Nachläufe gehören zu Problem B. Aus dem Taktkatalog: Ein Fenster von 5 s enthält keinen Hintergrundmechanismus sicher (Poll Kontaktknoten 67 %, 443-Lebenszeichen 50 %, 8444-Zyklus 16 %); Zählmerkmale schwanken dann mit der Phasenlage |
| D2 | Episode | **entschieden (02.10.2026):** kein festes Episodenfenster, sondern eine **Verknüpfungsregel in Problem B**. Jeder Kandidat wird einzeln mit dem Primärfenster klassifiziert; danach werden Folgen zugeordnet (Rückstellung → letzte Erschütterung desselben Knotens, induzierte Erschütterung → Fensteraktion davor, zweiter Bewegungsaustausch → Bewegung davor). Die Online-Regel benutzt **ausschließlich beobachtbare Kandidaten und Klassifikatorausgaben**, nie Referenzfelder wie `event_role`. Zeitgrenzen aus Daten werden im Training gelernt bzw. vor dem Holdout eingefroren. Der Fall „vorheriges Ereignis verpasst“ ist zu behandeln: eine Folge ohne passenden Vorgänger darf nicht stillschweigend zum Primärereignis werden und nicht stillschweigend verschwinden | Rückstellung 30,0 s nach der **letzten** Erschütterung, also bis 62 s nach dem Anker: ein Fenster von 35 s enthält 92 von 117, eines von 40 s 102. Schon bei 35 s liegt in 56 von 197 Fenstern ein konkurrierendes Ereignis. Ab 40 s liegt zudem der Aufbau der Takt-Verbindung (12–15 kB) in 14 % der Fenster |
| D3 | Anker in eth0-only unter A/C | Oracle-Anker aus der Referenz, ausdrücklich als Informationsvorsprung gegenüber A2 gekennzeichnet; realistische Zahl nur aus Problem B | auf 443 gibt es in A/C keinen eigenen Ereignisanker |
| D4 | Negativklasse (IDLE) | **entschieden (02.10.2026):** gleiche Länge und gleiche Verankerung wie die Ereignisfenster. `build_windows` erzeugt den **vollständigen Pool** gültiger Negativfenster in drei Herkünften (`hn_bericht_52b`, `hn_austausch`, `idle_raster`), ohne Deckel und ohne Ziehung. Deckelung und Ausgleich erst in `make_feature_set` bzw. im Training, reproduzierbar mit festem Seed oder zeitlich geschichtet. Sperren 60 s vor bis 150 s nach jeder Meldung bleiben als bewusst konservative Definition **„clean idle“ für Problem A**; in Problem B muss ereignisnaher Idle-Verkehr wieder enthalten sein, und aus Problem A wird keine Live-Fehlalarmrate abgeleitet. Sonderverkehr wird nur markiert und bleibt im Pool; ob er als gewöhnliches idle oder als eigenes Hard Negative dient, entscheidet `make_feature_set`. Funkwiederholungen sind nie Anker. QC: Auswahlfluss roh → busy → Rand → Überlappung → gültig je Run und Herkunft | verhindert das Anker-Artefakt: Ereignisfenster beginnen immer 0,5 s vor einem Datenframe eines Sensors, zufällige IDLE-Fenster fast nie. Gemessen: Der 52-B-Bericht liegt selbst bei 60 s nur in 1 % der Zufallsfenster. Ohne Deckel bleibt die Auswahl eine dokumentierte Entscheidung des Feature-Sets statt einer versteckten der Fensterbildung |
| D5 | eth0-Merkmale je Sicht | A2: nur Verkehr, der das Gateway passiert; RST immer **je Pfad** berechnen. A3: keine zusätzlichen Modellmerkmale, sondern die Längentabelle der 8444-Antwort (Phase 2) | RST auf 8444 stammen ausnahmslos vom Client: 253–286 je Stunde in den kurzen Runs, 341 in B-LONG (2 bis 3 je Verbindung, abhängig vom Zeitverhalten). Auf 443 sind RST selten (0 bis 4 je Stunde). RST und Verbindungsaufbau auf 8444 sind Verhalten des eigenen Referenz-Clients; die Recordlänge bestimmt die Meldung bereits vollständig. Für A2 zusätzlich: absolute Bytes und TLS-Datenrecords verraten die Konfiguration (Faktor 2,5 bzw. 3,1 zwischen A/B und C/D); TCP-Wiederholungen hängen an der Laufzeit zur Cloud am Aufnahmetag und sind als Merkmal ungeeignet |
| D6 | Cross-Layer-Merkmale | **festgelegt (02.10.2026):** Koinzidenz mit Toleranz **±0,5 s, symmetrisch um den Zigbee-Anker** (`KOPPLUNG_TOLERANZ_S` im Kern); gezählt werden nur Kandidaten der anderen Sicht, nicht irgendein Block; keine Latenzwerte als Merkmal | Gemessen (Schritt F, Zuordnung über die API-Referenz geprüft): Versatz A3-Block minus Funkanker −0,36 bis +1,11 s, 77 % negativ (zwei Uhren). ±0,5 s: 225/228 (98,7 %), ±1 s: 227, ±2 s: 228; nur nach dem Anker: rund 22 %. Weiter nicht: auf A2 steigt die Abdeckung ab ±2 s nur scheinbar (151 statt 130 von 153, aber nur 136 mit eigenem Block), und der Cloud-Hintergrund trifft dann zufällig (rund 5 % schon bei ±0,5 s). Die Fehlzuordnung bei dichten Ereignissen löst keine Toleranz. Der frühere Vorschlag ±1–2 s ist damit ersetzt. Aus K1 (symmetrisch): „irgendein eth0-Block“ ist wertlos (Zufall 21–32 % auf A2); „A3-Kandidat“ hat im Ruhezustand die Rate null (0 von 449 Austauschen, 0 von 12 2-h-Berichten) |
| D7 | Regelbaseline je Sicht | **entschieden (02.10.2026):** Entscheidungsliste mit fester Blattstruktur und je Trainingsfalte gelernten Blattklassen; vollständige Spezifikation in Phase 5. Nie am Testteil nachjustiert | zeigt, was ML über offensichtliche Signaturen hinaus leistet |
| D8 | Zustand OPEN/CLOSE | **entschieden (02.10.2026):** nur in **Problem B** als zustandsbehaftete Zusatzvariante, **nicht** als Merkmal von Problem A. Problem A klassifiziert OPEN/CLOSE allein aus dem aktuellen Fenster. In Problem B werden Varianten mit und ohne Live-Zustand verglichen. Anfangszustand `unknown`; bei Verlust, Rejoin oder unsicherer Kette wird der Zustand zurückgesetzt bzw. die Unsicherheit weitergegeben | Auf A1 haben Öffnen und Schließen dieselbe Primärsignatur (`K>C:52 C>K:43`, 98 von 98); im Fenster unterscheidet nur die Verzögerung der induzierten Erschütterung (1,72 gegen 2,35 s), und die gibt es nur, wenn eine folgt (45 bzw. 23 von 49). Der Zustand ist deshalb der wahrscheinlich wichtigste Hinweis, aber ein Live-Zustand und kein Fenstermerkmal |
| D9 | endgültige Merkmalsliste | **entschieden (02.10.2026):** Liste in Abschnitt 5.1. Zielklassen unverändert (2.3). Historienmerkmale sind als State/History gekennzeichnet und werden per Ablation geprüft. A3 bleibt Regeltabelle/Seitenkanal, kein ML-Feature-Set. Fusion nutzt nur die beobachtbare Koinzidenz A1↔A2 bzw., getrennt berichtet, A1↔A3. Datengetriebene Auswahl nur innerhalb der Falten | Familien aus Mechanismus und Messung (Schritte P, N, F, V); vermeidet Auswahl-Leakage. Historienmerkmale könnten sonst Versuchsablauf und Trial-Abstände kodieren |

**Neu zu berechnen, sobald D1–D4 feststehen:** IDLE-Zahlen je Config und Run.
Die folgende Tabelle gilt **nur für die alten 40-s-Kacheln** und dient als
Orientierung; in B ist B-SESSION enthalten.

| Config | kurze Baselines | lange Baselines | Ereignisruns | Runs mit IDLE |
|---|---:|---:|---:|---:|
| A | 44 | 1079 | 22 | 8 |
| B | 107 | 2139 | 44 (+7 COMBI) | 17 |
| C | 22 | – | 27 | 6 |
| D | 44 | – | 22 | 7 |

### Phase 4 – Stufe 5 neu bauen [build_windows, build_features, make_feature_set belegt; Training geplant]

```text
build_windows   (Primärfenster −0,5 bis +4,5 s, IDLE, Hard Negatives)    erledigt
      ↓
build_features  (eine gemeinsame Merkmalsmatrix, jedes Merkmal genau einmal definiert)   erledigt
      ↓
make_feature_set (Auswahl von Zeilen und Spalten, rechnet selbst nichts)   erledigt
```

Problem A erzeugt nur Primärfenster und dazu passende IDLE- und
Hard-Negative-Fenster gleicher Länge. Es gibt keinen Episode-Datensatz für
den Klassifikator; die längere zeitliche Verknüpfung gehört zu Problem B und
wird dort zustandsbehaftet bzw. regelbasiert behandelt (D2).

**`features/build_windows.py` [belegt, 02.10.2026].** Ausgabe
`pipeline_output/features/_windows/windows.csv`, QC unter
`pipeline_output/qc/windows/`. Nur Entwicklungssatz; GEN und COMBI werden
nicht gelesen (0 Fenster, Abbruch bei Verstoß).

| | A | B | C | D |
|---|---:|---:|---:|---:|
| window_open | 10 | 19 | 10 | 10 |
| window_close | 10 | 19 | 10 | 9 |
| motion | 10 | 19 | 10 | 8 |
| shock | 10 | 20 | 10 | 10 |
| idle (Pool) | 8987 | 18 004 | 419 | 554 |

- **Ereignisfenster:** 194 von 200 Zielereignissen. Verworfen: 3 mit
  zeitlich unsicherem Anker, 3 mit einer Counter-Lücke im Fenster. Kein
  Ereignisfenster schneidet ein anderes oder enthält den Anker eines anderen
  Zielereignisses.
- **Folgemeldungen im Fenster:** bei `window_open` 45 von 49 (eigene
  induzierte Erschütterung, 1,47–2,12 s), bei `window_close` 22 von 48
  (2,20–2,50 s) und in einem Fenster eine fremde Rückstellung
  (`clean_positive = False`, behalten und gekennzeichnet); bei `motion` und
  `shock` keine.
- **Negativfenster (idle), Pool von 27 964:** außerhalb aller Sperrintervalle
  aus `busy_intervals.csv` (60 s vor bis 150 s nach jeder bekannten Meldung,
  Ziel- wie Folgemeldung, und um jede Counter-Lücke) und einzeln gegen alle
  bekannten Meldungen geprüft.

| Herkunft | roh | busy | Rand | Überlappung | gültig |
|---|---:|---:|---:|---:|---:|
| `hn_bericht_52b` (52-B-Frame ohne Meldung; 2-h-Bericht) | 457 | 439 | 0 | 0 | 18 |
| `hn_austausch` (erster Datenframe eines Knotens in einem Austausch) | 755 | 107 | 5 | 6 | 637 |
| `idle_raster` (festes 5-s-Raster) | 33 979 | 5365 | 0 | 1305 | 27 309 |

  Die 439 gesperrten 52-B-Kandidaten in den Ereignisaufnahmen sind die 445
  52-B-Sensorframes ohne die 6 Funkwiederholungen; sie liegen alle in
  Sperrintervallen. Davon sind 387 verschiedene Referenzanker und 52
  weitere 52-B-Frames ohne Referenzanker (vor allem der zweite
  Bewegungsaustausch). 90 % des
  Pools stammen aus den beiden Langzeitaufnahmen; in C und D kommt rund die
  Hälfte aus Ereignisaufnahmen.
- **Sonderverkehr:** 224 Negativfenster berühren App-Sitzung, Cloud-Neuaufbau,
  Verbindungsversuch, Update, Fehlerschleife des Clients oder eine
  Systemmeldung. Sie bleiben im Pool und sind gekennzeichnet.
- Die vier Fenstertests in `tests/test_invarianten.py` laufen und bestehen.

**`features/build_features.py` [belegt, 02.10.2026].** Ausgabe
`pipeline_output/features/_roh/merkmale_roh.csv` (28 158 Fenster, 23 Merkmale)
und `merkmale_spalten.csv` (Gruppe je Spalte), QC unter
`pipeline_output/qc/features/`. Kein Sampling, keine Imputation, kein
Training. Gruppen: `a1_kern` (12), `a1_nur_qc` (2), `a1_ablation_abstand`
(1), `a1_history` (2), `a2` (4), `fusion` (2); Metadaten, QC-Spalten und
`a1_nur_qc` sind als nicht modellfähig gekennzeichnet. Die Gruppen `a2` und
`fusion` tragen `requires_fold_fit`: ihre Kandidaten stammen hier aus dem an
allen Baselines gelernten Bezug und müssen für eine Kreuzvalidierung je
Trainingsfalte neu gebildet werden.

- **Fokus:** In allen 849 frame-verankerten Fenstern ist das Fokusereignis
  der Ankerframe. Rasterfenster: 21 589 mit Fokus aus einem Data Request,
  5719 ohne Fokus, 1 mit Datenframe.
- **A2 ohne Zigbee:** `a2_kandidat_in_toleranz` bezieht sich auf den
  Fensteranker (Fensterbeginn + 0,5 s), nicht auf einen Funkframe; die
  Koinzidenz am beobachteten Fokusereignis steht getrennt in
  `fusion_a2_bei_fokus` und `fusion_a3_bei_fokus`.
- **Beobachtungen aus der Matrix (beschreibend):** Der 2-h-Bericht
  (`hn_bericht_52b`) ist im A1-Kern nicht von `shock` oder einem Schließen
  ohne Erschütterung zu unterscheiden (je ein 52-B- und ein 43-B-Frame, rund
  8 Polls, ein Pending-ACK); er unterscheidet sich nur in der Koinzidenz
  (0 gegen rund 1). `nachlauf_zensiert` ist in allen Ereignis- und
  `hn_*`-Fenstern 1: bei 4,5 s endet kein Nachlauf im Fenster. Deshalb sind
  `nachlauf_ende_s` und `nachlauf_zensiert` nicht im Kern, sondern nur QC
  (entschieden 02.10.2026).
- **ACK-Zuordnung:** von 44 016 Data Requests der Sensorknoten haben 43 923
  genau einen passenden ACK, 11 keinen und 82 mehrere; bei 10 davon
  unterscheiden sich die Pending-Bits, und der gezählte erste ACK trägt dort
  immer das Bit.

**`features/make_feature_set.py` [belegt, 02.10.2026].** Reine Definition:
18 Sets unter `pipeline_output/features/<name>/` mit `manifest.json`
(Zeilenregel, Spaltenvarianten Kern / +Abstand / +History, Spalten mit
`requires_fold_fit`) und `fenster.csv` (Zeilenpool). `features.csv` gibt es
nur für die fünf A1-Sets; für A2 und Fusion bildet die Trainingspipeline die
Werte je Falte. Keine Stichprobe: Ausgleich über Gewichte je Trainingsfalte,
Testfalten vollständig, Aufteilen nach Run. Negative mit Sonderverkehr
bilden eine eigene Auswertungsgruppe (224 Fenster); idle wird getrennt nach
`hn_bericht_52b`, `hn_austausch`, `idle_raster` und `sonderverkehr`
berichtet. Konfigurationsspezifische Sets enthalten nur Fenster ihrer
Konfiguration.
  `dt_voriger_52_s` ist bei 79 % der Schließ-Fenster definiert und bei den
  Negativen fast nie; das bestätigt die Einstufung als State/History.

Feature-Sets:

| | A | B | C | D | pooled |
|---|---|---|---|---|---|
| Zigbee-only (A1) | ✓ | ✓ | ✓ | ✓ | ✓ |
| eth0 (A2) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fusion (A1+A2) | ✓ | ✓ | ✓ | ✓ | ✓ |
| eth0 (A3), Fusion (A1+A3) | – | Regeltabelle | – | Regeltabelle | – |

Das ergibt 12 konfigurationsspezifische und 3 gepoolte Hauptmodelle. A3 wird
**nicht** als Modell trainiert: Die Länge der 8444-Antwort bestimmt die Meldung
bereits vollständig (Phase 2). Ein Modell auf A3 würde nur diese Tabelle
nachlernen. A3 wird als eigenes Seitenkanal-Ergebnis berichtet, mit der
Einschränkung aus 2.1. In A und C sind A2 und A3 gleich, weil es keinen
lokalen Client gibt.

**Tests ergänzen** (in `tests/test_invarianten.py`):
- keine B-SESSION-App-Phase und keine Sonderintervalle in IDLE
- IDLE und Ereignisse gleich verankert
- A2-Sets enthalten keine lokalen Pakete und kein RST des 8444-Pfads
- verbotene Spalten
- GEN nie in Sets

### Phase 5 – Evaluation Problem A [Falten belegt, Modelle geplant]

**Faltenschema und Trainingsvorbereitung [entschieden und belegt,
02.10.2026]** (`models/build_folds.py`; Ausgabe
`pipeline_output/features/_folds/`, QC unter `pipeline_output/qc/folds/`).
Es wird noch kein Modell angepasst.

- **Hauptauswertung: 15 Modelle** – A1, A2 und A1+A2 je A, B, C, D und
  pooled. Die 18 Set-Ordner sind nicht 18 Hauptmodelle:
  `fusion_a1a3_{B, D, pooled_BD}` sind getrennt berichtete
  A3-/Seitenkanal-Varianten.
- **Falten der Ereignisruns:** A, C, D je 2 Falten (Falte 1 hält
  `E-W-X/run01`, `E-M-X/run01`, `E-S-X/run01` ganz zurück, Falte 2 `run02`);
  B 4 Falten über run01–run04; pooled 2 Falten (A/C/D run01 + B run01, run03
  gegen A/C/D run02 + B run02, run04); pooled_BD entsprechend für B und D.
- **Baselines:** jeder Run ganz in genau einer Testfalte, reihum nach Herkunft
  (kurz, lang, session) verteilt. Kein Run hat Fenster in Training und Test;
  jede Ereignisaufnahme und jeder Baseline-Run liegt genau einmal out of fold
  (geprüft, Verstoß ist Abbruch).
- **`fit_bezug` (A2, Fusion):** je Falte aus allen Baseline-Runs, die nicht im
  Test dieser Falte liegen, gleich welcher Konfiguration (gemeinsames
  Preprocessing); danach unverändert auf Training und Test. Nie Testdaten.
- **Gewichte (Hauptlauf, geändert 02.10.2026):** nur klassenbalanciert,
  `gewicht = 1 / (5 · Trainingsfenster der Klasse)`. Jede Klasse hat das
  Gesamtgewicht 0,2, alle Fenster einer Klasse wiegen gleich. Keine
  Gewichtung nach Run oder idle-Herkunft; die idle-Gruppen werden getrennt
  ausgewertet, aber nicht künstlich gleichgestellt. Testfalten bleiben
  vollständig. Die zuerst erwogene Gleichgewichtung der Runs innerhalb der
  Klasse führte zu Einzelgewichten, die sich um mehr als das 5000-Fache
  unterschieden; sie steht nur als `gewicht_run_balanciert` für eine spätere
  Sensitivitätsanalyse bereit.
  Folge der Hauptgewichtung: im idle-Training tragen die Rasterfenster 92 bis
  98 % des Gewichts, `hn_austausch` rund 2 %, `hn_bericht_52b` höchstens
  0,07 %; wo eine Langzeitaufnahme im Training liegt, stellt sie 86 bis 97 %
  des idle-Gewichts.
- **Imputation:** nur in der Trainingsfalte, numerische NaN per
  Trainingsmedian, keine Missing-Indikatoren im Kern.
- **`sonderverkehr`** bleibt Label `idle`, ist aber eigene Auswertungsgruppe.
  `hn_bericht_52b` wird über alle Out-of-fold-Vorhersagen zusammengefasst;
  nicht jede Falte enthält die Gruppe.
- **Modelle des Hauptlaufs [entschieden 02.10.2026]:** Regelbaseline D7;
  multinomiale logistische Regression mit L2, `C = 1`, Merkmale an der
  Trainingsfalte standardisiert; Random Forest mit 500 Bäumen,
  `min_samples_leaf = 2`, `max_features = sqrt`, ohne Tiefenbegrenzung. Keine
  weitere Modellfamilie. Hauptlauf mit **einem** vorab festgelegten RF-Seed
  (`20261002`; Stabilitätsanalyse mit den Seeds 1 bis 5).
  Fünf Seeds nur als getrennte Stabilitätsanalyse; die Seed-Spanne ist keine
  unabhängige Generalisierungsunsicherheit.
- **Hyperparameter [entschieden 02.10.2026]:** im Hauptlauf fest, keine
  Suche. Begründung: In A, C und D hat jede Ereignisklasse im Training genau
  einen Run; eine innere Aufteilung nach Run ist dort unmöglich, und eine
  Suche nur in B und pooled machte die 15 Modelle unvergleichbar. Keine
  Auswahl von Hyperparametern oder Modellen anhand der äußeren Testfalten.
  Verschachtelte Suche (innen Leave-one-run-out) nur als getrennte
  Sensitivitätsanalyse in B und pooled; ihre Ergebnisse werden nicht
  rückwirkend zur Verbesserung der Hauptläufe benutzt.
- **Regelbaseline D7 [entschieden 02.10.2026].** Eine Entscheidungsliste: die
  **Blätter** (welche beobachtbare Bedingung) stehen vorab fest, die **Klasse
  je Blatt** wird in der Trainingsfalte gelernt und danach nicht mehr
  geändert.
  - *Lernen der Blattklasse:* die Klasse mit dem größten summierten
    Trainingsgewicht (Hauptgewichtung) unter den Trainingsfenstern des
    Blatts.
  - *Mehrdeutigkeit:* teilen sich mehrere Klassen das größte Gewicht exakt,
    entscheidet die Regel nicht und sagt `idle`.
  - *Fallback:* hat ein Blatt in der Trainingsfalte kein Fenster, gilt die
    Klasse des nächstgröberen Blatts (in der Tabelle unten angegeben), sonst
    `idle`. Ein fehlender Wert (NaN) in einer Koinzidenzspalte zählt als 0.

  | Sicht | Blätter (in dieser Reihenfolge geprüft) | Fallback bei leerem Blatt |
  |---|---|---|
  | A1 | (1) kein 52-B-Frame des Fokus-Knotens (`n_k2c_52 = 0`); (2) 52-B-Frame und 51-B-Frame (`n_k2c_51 ≥ 1`); (3) zwei oder mehr 52-B-Frames ohne 51-B-Frame; (4) genau ein 52-B-Frame ohne 51-B-Frame | `idle` |
  | A2 (eindimensionale Signaturbaseline, 1-NN) | (1) kein Cloud-Kandidat in der Toleranz; (2) Kandidat in der Toleranz: Klasse des Trainingsfensters mit Kandidat, dessen `a2_nutzlast_vom` am nächsten liegt (gleich weit entfernte Werte verschiedener Klassen: größtes summiertes Gewicht, bei Gleichstand `idle`) | kein Trainingsfenster mit Kandidat: `idle` |
  | A1+A2 | jedes A1-Blatt geteilt nach `fusion_a2_bei_fokus` (0 oder 1) | Klasse des ungeteilten A1-Blatts, sonst `idle` |
  | A1+A3 (getrennt berichtet) | jedes A1-Blatt geteilt nach `fusion_a3_bei_fokus` | wie A1+A2 |
  | A3-Seitenkanal (getrennt berichtet) | (1) kein Long-Poll-Kandidat am Fokusereignis; (2) Kandidat: exaktes Nachschlagen von `a3_nutzlast_bei_fokus` in der Tabelle der Trainingsfalte | unbekannte Nutzlast: `idle` |

  Gemessen im ganzen Pool (beschreibend, kein Ergebnis): A1-Blatt 1 enthält
  nur Negative; Blatt 2 mit 52 B alle 47 Bewegungen; Blatt 3 45 × Öffnen und
  22 × Schließen; Blatt 4 50 × `shock`, 26 × Schließen, 4 × Öffnen und alle
  18 2-h-Berichte. Die A1-Regel kann also Schließen nie vorhersagen, solange
  Öffnen in Blatt 3 und `shock` in Blatt 4 überwiegen; genau das soll sie
  als untere Messlatte zeigen.
  **Einschränkung, die in den Methodenteil gehört:** Die Blattstruktur wurde
  explorativ aus dem gesamten Entwicklungssatz abgeleitet (Ereignisanalyse P,
  N, F) und danach eingefroren; sie wird nicht je Falte neu konstruiert.
  Je Falte gelernt wird nur die Zuordnung Blatt → Klasse. Dasselbe gilt für
  die Merkmalsliste. Die äußere Kreuzvalidierung ist deshalb eine
  **Cross-Run-Evaluation innerhalb des Entwicklungssatzes** und keine
  vollständig unabhängige Evaluation des Merkmals- und Regeldesigns. Der
  Holdout `E-W-B-GEN` ist davon unberührt.
  Die A2-Regel ist keine vollständig handkodierte Regel, sondern eine
  **eindimensionale Signaturbaseline (1-NN auf `a2_nutzlast_vom`)**. Ein
  Distanzschwellwert wird nicht nachträglich anhand der Testfalten
  eingeführt.
  Gleichstände der summierten Gewichte werden numerisch tolerant geprüft
  (`np.isclose`), nicht per exaktem Vergleich; ein Gleichstand bleibt `idle`.
- **Grenzen, die die QC zeigt:** In A, C und D hat jede Ereignisklasse im
  Training genau einen Run (5 Fenster). In C liegt die einzige Baseline nur
  in Falte 1 im Test; dort stammen die Trainingsnegative allein aus
  Ereignisaufnahmen. Der 2-h-Bericht liegt in A und B nur in je einem Run
  (Langzeitaufnahme): in dessen Testfalte fehlt er im Training.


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
  - A3: jede 8444-Antwort, deren 2. Record genau eine der fünf
    Meldungslängen hat (273/275/305/322/328 B); die Länge liefert zugleich
    die Klasse. „Alles außer 56 B“ reicht nicht: Systemmeldungen und die
    Client-Fehlerschleife hätten 80 Fehlkandidaten erzeugt (Tabelle Phase 2).
  - A2 unter A/C: bisher kein Generator belegt; wenn keiner gefunden wird,
    ist das selbst ein Ergebnis. Baseline [belegt]: „Block auf 443 außerhalb
    des wiederkehrenden Hintergrunds“ erzeugt in A und B 0,3–0,4 Fehlkandidaten
    je Stunde, in C und D aber 165–182, weil der Verkehr der App-Verbindung
    nicht taktfest ist. In C und D reicht diese Regel nicht.
  - Fehlkandidaten der beiden anderen Generatoren in der Baseline [belegt]:
    Zigbee 52 B 0,50 je Stunde (nur der Supervisionsbericht); 8444 „alles
    außer Leerlauf“ 79, davon 73 Fehlerschleife und 5 Systemmeldungen.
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
    [belegt]: Der Security-Counter läuft nie rückwärts; derselbe Wert kommt
    höchstens 48 ms später noch einmal (Wiederholung auf der MAC-Schicht).
    Rundrufe des Koordinators werden mit **neuem** Counter wiederholt. Die
    NWK-Sequenznummer ist ungeeignet (Reihenfolge-Artefakt).
  - Poll-Takte, Long-Poll-Zyklus, Cloud-Takte [belegt]: 15,02 s und 7,50 s
    (längste Pause zwei Takte), 31,31 s, 10,00 s und 300,3 s. Die
    TCP-Wiederholungsrate taugt nicht als feste Schwelle (0 im August, bis
    64 je Stunde im September).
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

### 5.1 Merkmalsliste je Sicht [entschieden 02.10.2026, D9]

Alle Merkmale beziehen sich auf das Primärfenster (D1: Anker −0,5 s bis
+4,5 s). Funkwiederholungen (`is_retransmission`) zählen nicht mit; gleiche
Tokens hintereinander werden **nicht** zusammengefasst (beim Bewegungsmelder
sind das verschiedene Frames).

**Fokus-Knoten-Regel [entschieden 02.10.2026].** Die A1-Merkmale beziehen
sich auf einen Knoten. Er wird für **alle** Fenster mit derselben Regel
bestimmt, ohne Label, API oder Ground Truth:

1. Sender des ersten nicht wiederholten Sensor-Datenframes im Fenster;
2. sonst Sender des ersten Data Requests;
3. sonst kein Fokus.

Die Kurzadresse dient dabei nur intern zum Gruppieren (2.2) und wird nicht
gespeichert. Gemessen: Stufe 1 trifft in allen 194 Ereignisfenstern und allen
655 frame-verankerten Negativfenstern den Ankerknoten; ein Oracle-Knoten ist
nicht nötig. Rasterfenster enthalten praktisch nie einen Sensor-Datenframe
(1 von 27 309); bei ihnen greifen Stufe 2 oder 3.

- **Fokusquelle ist nur QC:** `focus_source` und `focus_defined` stehen als
  Metadaten in der Matrix und gelangen in kein Modell.
- **Zeitmerkmale** beziehen sich auf das tatsächlich beobachtete
  Fokusereignis, nicht auf den Fensteranker. Ist ein Merkmal nicht definiert
  (kein Fokus, kein Folgeereignis), bleibt es in `build_features` **NaN**:
  keine Imputation und kein Sentinelwert. Imputiert wird später innerhalb der
  Trainingspipeline bzw. der Falten. Zählmerkmale sind 0, wenn nichts
  beobachtet wurde. „Nicht vollständig im Fenster beobachtet“
  (`nachlauf_zensiert`) und „nicht definiert“ sind verschiedene Fälle.
- **Negative werden je Herkunft getrennt ausgewertet:** `hn_bericht_52b`,
  `hn_austausch`, `idle_raster`. Für A1 ist die Leistung gegen die
  frame-verankerten `hn_*` die wichtigere Aussage; `idle_raster` bildet
  ruhigen Hintergrund ab und darf sie nicht dominieren.
- **Keine Negative aus A/B in ein konfigurationsspezifisches C- oder
  D-Modell.** Im gepoolten Modell dürfen alle Konfigurationen verwendet
  werden. Das Sampling wird in `make_feature_set` entschieden.

**Zigbee (A1), Kern:**

| Merkmal | Inhalt | Beleg |
|---|---|---|
| `n_k2c_52`, `n_k2c_51`, `n_k2c_43`, `n_k2c_sonst` | Datenframes Knoten → Koordinator je Länge | P: Bewegung hat 52 + 51 + 2 × 43, Kontaktknoten nur 52 |
| `n_c2k_43`, `n_c2k_48`, `n_c2k_sonst` | Datenframes Koordinator → Knoten je Länge | P: Bewegung 2 × 43 + 2 × 48, Kontaktknoten 1 × 43 |
| `zweiter_52_vorhanden` | weiterer 52-B-Frame des Knotens im Fenster | N: induzierte Erschütterung, zweiter Bewegungsaustausch |
| `n_polls` | Data Requests des Knotens im Fenster | N: Nachlauf im 0,5-s-Raster |
| `erster_poll_s` | Abstand Anker → erster Data Request | N: Median 0,50 s |
| `poll_abstand_median_s` | Median der Pollabstände im Fenster | N/Z2: 0,50 s im Nachlauf |
| `nachlauf_ende_s`, `nachlauf_zensiert` | **nicht im Kern, nur QC (entschieden 02.10.2026):** letzter Data Request des Nachlaufs im Fenster; Kennzeichen, wenn er bis ans Fensterende reicht | in allen Ereignis- und `hn_*`-Fenstern praktisch konstant; würde vor allem Raster gegen frame-verankert kodieren |
| `n_ack_pending` | ACKs auf Data Requests des Knotens mit Pending-Bit (Zuordnung über MAC-Sequenznummer und Zeit) | N: Kontaktknoten 1 je Ereignis |

**Zigbee (A1), Ablation „Abstand“ – getrennt gekennzeichnet:**

| Merkmal | Inhalt | Risiko |
|---|---|---|
| `zweiter_52_abstand_s` | Abstand Anker → zweiter 52-B-Frame des Knotens im Fenster | vollständig beobachtbar und im Fenster, aber der Unterschied OPEN/CLOSE (1,72 gegen 2,35 s) kann von Bedienung, Montage und Testaufbau abhängen. Es soll zeigbar sein, ob die Leistung daran hängt |

**Zigbee (A1), State/History – getrennt gekennzeichnet, per Ablation zu prüfen:**

| Merkmal | Inhalt | Risiko |
|---|---|---|
| `dt_voriger_52_s` (gedeckelt), `voriger_52_im_rueckblick` | Zeit seit dem vorigen 52-B-Frame desselben Knotens | kann Versuchsablauf und Trial-Abstände kodieren; Rückblick überschreitet das Fenster |

**eth0 (A2):**

| Merkmal | Inhalt | Beleg |
|---|---|---|
| `a2_kandidat_in_toleranz` | Cloud-Kandidat (Block außerhalb des eingefrorenen Hintergrunds) in ±0,5 s um den Anker | F/V: 85 % der Anker gegen rund 5 % Zufall, nur mit verbundener App |
| `a2_n_kandidaten` | Zahl der Cloud-Kandidaten im Fenster | F: induzierte Erschütterung teilt sich meist den Block des Öffnens |


**eth0 (A2), Signatur – nicht für LR/RF freigegeben (Gruppe `a2_signatur`):**

| Spalte | Inhalt | Verwendung |
|---|---|---|
| `a2_nutzlast_vom`, `a2_nutzlast_zum` | Nutzlast des Kandidaten in der Toleranz je Richtung, absolut in Byte | nur QC und die eindimensionale Signaturbaseline D7 (1-NN auf `a2_nutzlast_vom`). Absolute Größen auf A2 sind konfigurationsabhängig (D5) und kein robustes Hauptmerkmal |

Bezug für „Kandidat“ ist der an der Baseline eingefrorene Hintergrund
(`baseline_bezug.json`); für ein Modell wird er je Trainingsfalte gebildet.

**eth0 (A3):** kein ML-Feature-Set. Regeltabelle/Seitenkanal (D7): die
Nutzlast des abweichenden Long-Poll-Blocks bestimmt den Zustand der Meldung
(Schritt F), gelernt am Trainingsteil. Einschränkung: der Client ist das
eigene Messinstrument (2.1).

**Fusion:** A1-Kern plus die beobachtbare Koinzidenz
`a2_kandidat_in_toleranz`. Getrennt berichtet: A1-Kern plus
`a3_kandidat_in_toleranz`. Keine Nutzlast des A3-Blocks als Fusionsmerkmal:
die Zuordnung Block → Funkframe allein über die Zeit ist bei dichten
Ereignissen nicht sicher (1 von 228 falsch). Kein Koinzidenzmerkmal dort, wo
der Pfad unter der Sicht nicht existiert.

**Verfügbarkeit [entschieden 02.10.2026]** (Spalte `verfuegbarkeit` in
`merkmale_spalten.csv`):

| Gruppe | Verfügbarkeit | modellfähig |
|---|---|---|
| `a1_kern`, `a1_ablation_abstand`, `a1_history` | `offline_and_live` | ja |
| `a1_nur_qc` | `offline_and_live` | nein |
| `a2` (`a2_n_kandidaten`, `a2_kandidat_in_toleranz`) | `offline_oracle_only` | ja |
| `a2_signatur` (`a2_nutzlast_vom`, `a2_nutzlast_zum`) | `offline_oracle_only` | nein, nur QC und Signaturbaseline D7 |
| `fusion_a2_bei_fokus`, `fusion_a3_bei_fokus` | `offline_and_live` | ja |
| `a3_nutzlast_bei_fokus` (A3-Längentabelle) | `offline_and_live` **nur für die Fusion A1+A3** | nein, nur Regel/Seitenkanal |

Zu `a3_nutzlast_bei_fokus`: Der Fokus kommt vom beobachteten Zigbee-Kandidaten.
Für einen Beobachter, der nur A3 sieht, reicht diese Fokusdefinition nicht;
die jetzige Operationalisierung ist also **nicht** A3-only-livefähig. In
Problem B wird A3 allein am beobachtbaren 8444-Kandidaten verankert:
A3-Kandidat → Nutzlastgröße → Regeltabelle.

`offline_oracle_only` heißt nur, dass die jetzige Operationalisierung von
Problem A einen bekannten Fensteranker braucht: In der Sicht A2 gibt es keinen
Funkframe, an dem sich das Fenster ausrichten ließe. Es heißt **nicht**, dass
A2 im Live-Betrieb nichts sieht. Für Problem B bekommt A2 einen eigenen
Kandidatengenerator und daraus gegebenenfalls eigene live-taugliche Merkmale.

**Nicht als Merkmal:** absolute Bytes und Paketzahlen auf eth0 (verraten die
Konfiguration), „irgendein eth0-Block in der Toleranz“ (Zufall 21–32 %),
Latenz- und Versatzwerte zwischen den Kanälen (D6), Adresswerte, Zähler und
Sequenznummern, alles aus der API, der Live-Zustand OPEN/CLOSE (D8, nur
Problem B), vollständige Nachlaufdauer (nur Problem B).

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
- Aus Phase 1:
  - Sonderintervalle in die Pipeline übernehmen (`prepare/`), sobald beim
    Fensterbau IDLE-Fenster knapp werden; bis dahin sperrt die Pipeline
    konservativer als die Analyse.
  - Thesis: Abweichung bei Counter-Lücken nennen (Analyse grenzt ein, Pipeline
    sperrt die ganze Spanne).
  - S3: Grenze der Fehlerschleife liegt 0,18 s nach dem ersten abweichenden
    Block.
  - Taktkatalog: Langsame Takte verlieren im Umfang ohne Sonderintervalle ihre
    Periode; vorerst gilt für sie der Umfang „alles“.
  - Makros für Kapitel 6 aus den Baseline-Tabellen erzeugen.
