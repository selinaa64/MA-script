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
| E-f | eth0 je Config und Sicht (A2/A3): Folgeverkehr am Anker, 443 gegen Hard Negatives; 8444 als Längen-Seitenkanal | [belegt] Schritt F. A3: 228/228 Anker mit Kandidat, Nutzlast des abweichenden Blocks 1004/1006/1037/1054/1060 B je Meldung (in 26 Fällen +781 B); stimmt mit der Record-Tabelle unten überein. A2: nur mit App (C, D), Blockgröße streut, 509 Kandidaten ohne Anker. Fenstermerkmale und Teilfensterprofil: nicht gerechnet, gehört zu Phase 4 |
| E-g | Cross-Layer: Kandidat der anderen Sicht innerhalb der Toleranz; Vergleich mit K1 | [belegt] Toleranz ±0,5 s symmetrisch (D6). Ereignis: A3 99,1 %, A2 (C, D) 85,0 % der Anker. Baseline-K1 bei ±0,5 s: irgendein A2-Block zufällig 21–32 %, A2-Kandidat 0 % in A/B und rund 5 % in C/D, irgendein 8444-Block 7 %, A3-Kandidat 0 %; 2-h-Berichte mit A3-Kandidat 0 von 12 |
| E-h | Problem-B-Vorbereitung: Candidate Recall, Latenz, Mehrfachkandidaten je Generator; Gegenstück zu den Fehlkandidaten aus KR | [belegt] A1: Recall 388/388, 58 Kandidaten ohne Referenz (51 zweiter Bewegungsaustausch, 6 Wiederholungen, 1 Rückstellung ohne Referenz). A3: 2 Kandidaten ohne Anker. Versatz A3 minus Funkanker: Median −0,033 s |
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

### Phase 3 – Entscheidungen vor Stufe 5 [offen]

| Nr. | Entscheidung | aktueller Vorschlag | Begründung |
|---|---|---|---|
| D1 | Anker und Länge des Primärfensters | am **Funk-/Referenzzeitpunkt** verankert, bis ca. **4,5 s** danach; als Oracle-Segmentierung deklariert | Label-Versatz bis +8,64 s; kürzester Abstand zweier unabhängiger Ereignisse 5,60 s (nach Meldungen; nach Labels 6,2 s); induzierte Erschütterung 1,25–3,25 s und Motion-Rückstellung 3,8 s liegen innerhalb. Aus dem Taktkatalog: Ein Fenster von 5 s enthält keinen Hintergrundmechanismus sicher (Poll Kontaktknoten 67 %, 443-Lebenszeichen 50 %, 8444-Zyklus 16 %); Zählmerkmale schwanken dann mit der Phasenlage |
| D2 | Episodenfenster | länger, getrennt ausgewertet; darf den nächsten Zustandswechsel enthalten, dann aber nur in Episodenmerkmalen | Restore bis ~33,5 s; Pollfolge nach einem Datenframe: rund 7 s beim Kontaktknoten, rund 3 s beim Bewegungsmelder (Baseline). Ab 40 s liegt der Aufbau der Takt-Verbindung (12–15 kB) in 14 % der Fenster |
| D3 | Anker in eth0-only unter A/C | Oracle-Anker aus der Referenz, ausdrücklich als Informationsvorsprung gegenüber A2 gekennzeichnet; realistische Zahl nur aus Problem B | auf 443 gibt es in A/C keinen eigenen Ereignisanker |
| D4 | Negativklasse (IDLE) | gleiche Länge und **gleiche Verankerung** wie die Ereignisfenster, zusätzlich frame-verankerte Hard Negatives (52/51/50/53/57 B); Deckelung je Run; Sonderintervalle aus Phase 1 ausschließen und als eigene Hard Negatives führen; je Config und Run bilanziert | verhindert das Anker-Artefakt: Ereignisfenster beginnen immer an einem 52-B-Frame, zufällige IDLE-Fenster fast nie. Gemessen: Der 52-B-Bericht liegt selbst bei 60 s nur in 1 % der Zufallsfenster. Die Zeitpunkte liegen bereit (`baseline_kandidaten_zeitpunkte.csv`, `baseline_zigbee_austausch.csv`) |
| D5 | eth0-Merkmale je Sicht | A2: nur Verkehr, der das Gateway passiert; RST immer **je Pfad** berechnen. A3: keine zusätzlichen Modellmerkmale, sondern die Längentabelle der 8444-Antwort (Phase 2) | RST auf 8444 stammen ausnahmslos vom Client: 253–286 je Stunde in den kurzen Runs, 341 in B-LONG (2 bis 3 je Verbindung, abhängig vom Zeitverhalten). Auf 443 sind RST selten (0 bis 4 je Stunde). RST und Verbindungsaufbau auf 8444 sind Verhalten des eigenen Referenz-Clients; die Recordlänge bestimmt die Meldung bereits vollständig. Für A2 zusätzlich: absolute Bytes und TLS-Datenrecords verraten die Konfiguration (Faktor 2,5 bzw. 3,1 zwischen A/B und C/D); TCP-Wiederholungen hängen an der Laufzeit zur Cloud am Aufnahmetag und sind als Merkmal ungeeignet |
| D6 | Cross-Layer-Merkmale | **festgelegt (02.10.2026):** Koinzidenz mit Toleranz **±0,5 s, symmetrisch um den Zigbee-Anker** (`KOPPLUNG_TOLERANZ_S` im Kern); gezählt werden nur Kandidaten der anderen Sicht, nicht irgendein Block; keine Latenzwerte als Merkmal | Gemessen (Schritt F): Versatz A3-Block minus Funkanker −0,36 bis +0,98 s, rund 80 % negativ (zwei Uhren). ±0,5 s: 99,1 % der Anker, ±1 s: 99,6 %, ±2 s: 100 %; nur nach dem Anker: 22 %. Weiter nicht, weil der Cloud-Hintergrund in C/D dann zufällig trifft. Der frühere Vorschlag ±1–2 s ist damit ersetzt. Aus K1 (symmetrisch): „irgendein eth0-Block“ ist wertlos (Zufall 21–32 % auf A2); „A3-Kandidat“ hat im Ruhezustand die Rate null (0 von 449 Austauschen, 0 von 12 2-h-Berichten) |
| D7 | Regelbaseline je Sicht | Zigbee: 52 → 51 B = Motion usw.; A3: Nachschlagen der Länge des 2. Records (56/273/275/305/328/322 B), trifft alle 276 API-Meldungen; Problem B: Kandidatenregel. Je Trainingsfalte festgelegt, nie am Testteil nachjustiert | zeigt, was ML über offensichtliche Signaturen hinaus leistet |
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

### 5.1 Je Sicht

**Zigbee (A1):**
- Volumen, Längenhistogramm, beobachtbare Frame-Typen (ohne
  `zbee_nwk_cmd_id`)
- Rollen auf adressierbaren Frames
- Data Requests und Poll-IAT, Fast-Poll-Episoden. Baseline: Eine Pollfolge
  allein ist kein Ereigniszeichen, sie folgt auf jeden Datenframe des Knotens.
  Tragfähig sind Abstand (0,50 s), Zahl der Polls und Dauer.
- Austausch-Signatur am Anker (Folge aus Richtung und Länge der Datenframes);
  aufeinanderfolgende gleiche Tokens zusammenfassen, sonst erzeugt jede
  Wiederholung eine neue Klasse
- Pending-Bit im ACK (noch nicht als Spalte aufgenommen)
- Sequenzen aus Größe, Rolle und Data Requests (z. B. Motion:
  `K>C:52 K>C:51 K>C:req10 C>K:43 …`, 40 von 50)
- Bursts, Paar 52 → 51 B
- Episode: Restore, Fast-Poll-Nachlauf

**eth0 (A2):**
- Pakete, Bytes, IAT, Bursts, Teilfensterprofil (Anzahl/Breite neu
  festlegen)
- 443 je Richtung, Gegenstellenzahl (Klassen, keine IPs)
- RST und Flags nur auf WAN-Pfaden
- Blöcke innerhalb der Verbindung, beschrieben über die Nutzlast je Richtung
  (robust gegen einzelne ACKs und RST); Bezug ist die Grundlast des Runs,
  nicht der absolute Wert

**eth0 (A3):** nur die Länge des 2. Records der 8444-Antwort als Regeltabelle
(Phase 2). Payload je Richtung, Transaktionsdauer, Abweichung vom
Long-Poll-Zyklus und RST des 8444-Pfads entfallen: Die Länge bestimmt die
Meldung bereits, und die übrigen Größen beschreiben den eigenen Referenz-Client.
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
