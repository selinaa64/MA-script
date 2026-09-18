# Gesamtdokumentation — Erkennung von Smart-Home-Ereignissen und Kommunikationsanomalien in verschlüsselter IoT-Kommunikation

Stand 17.09.2026. Dieses Dokument fasst den bisherigen Stand zusammen: Ziele, Testbed, Aufnahmen, Pipeline, Feature-Sets, Modelle, was belegt ist und was noch fehlt.

> **Zur Validierung:** Alle mit **[gemessen]** markierten Zahlen wurden für dieses Dokument an den echten Aufnahmen nachgerechnet. Mit **[früher]** markierte Zahlen stammen aus vorheriger Analyse und wurden hier *nicht* erneut unabhängig validiert — das ist jeweils vermerkt. Nichts ist geschätzt.

---

## 1. Die zwei Hauptziele

Zwei Rollen mit verschiedenen Fragen, Datenzugängen und Labels:

| | **Angreifer — Event-Classifier** | **Betreiber — IDS** |
|---|---|---|
| Wer | fremde Person in Funkreichweite | Admin des eigenen Systems |
| Frage | *Welches Ereignis ist passiert?* | *Ist der Verkehr normal?* |
| Positivklasse | Sensorereignisse (Fenster/Bewegung/Erschütterung) | Angriffe / Störungen |
| Sensorereignis ist für ihn | das Ziel | **Normalbetrieb** |
| Zugang API-Client | **nein** | ja |
| Stand | **weitgehend fertig und validiert** | **Konzept steht, Umsetzung offen** |

**Forschungsfragen** (Arbeitsstand, Formulierung noch nicht endgültig): RQ1–RQ3 betreffen den Angreifer (ist Ereigniserkennung/-klassifikation aus verschlüsselten Metadaten möglich, wie gut, unter welchen Bedingungen), RQ4 den Betreiber (kann er Anomalien/Angriffe erkennen). Die genauen Formulierungen können sich noch ändern; die Struktur „Angreifer vs. Betreiber" bleibt.

---

## 2. Bedrohungs-/Angreifermodell (passiver Angreifer, mehrere Zugangsvarianten)

Die Arbeit betrachtet **nicht einen** Angreifer, sondern ein **Spektrum von Zugangsvarianten** — welcher Zugang genügt und wie gut er ist, ist selbst eine Forschungsfrage, keine Vorannahme. Allen gemeinsam: **rein passiv**, kein Netzwerkschlüssel, kein Beitritt, kein Senden, kein physischer Zutritt, kein App-/Cloud-Zugang. Sie unterscheiden sich nur darin, **welchen Verkehr** der Angreifer mitschneiden kann:

| Variante | benötigter Zugang | Feature-Set |
|---|---|---|
| **Funk-Angreifer** | in Zigbee-Funkreichweite (~10–30 m), passiver Sniffer | A-ZB, A-ZB-strikt |
| **Netz-Angreifer** | Zugang zum lokalen Netzsegment (kompromittiertes Gerät, LAN-Tap, Rogue-AP, ARP-Spoofing) | A-ETH |
| **Kombinierter Angreifer** | beides gleichzeitig, zeitlich korreliert | A-BOTH |

**Gemeinsame Fähigkeiten je nach Variante:**
- Funk: Kanal finden (Zigbee 11–26; Testbed fest auf 11, Kanalsuche als gegeben angenommen), Opfernetz über PAN-ID identifizieren, passiv mitschneiden.
- Netz: sich Zugang zum lokalen Segment verschaffen und den eth0-Verkehr des Controllers mitschneiden.

**Wichtig — „Funknähe reicht" ist ein Ergebnis, keine Prämisse.** Erst die Auswertung zeigt (§15): der Angreifer mit dem **geringsten** Zugang — nur Funk, ohne jeden Netzzugang — erzielt die **besten** Ergebnisse (A-ZB 0,93). Der zusätzliche Netzzugang hilft nicht (A-BOTH < A-ZB-strikt), und reiner Netzzugang ist allein fast nutzlos (A-ETH 0,35, weil eth0 in Config A kein Ereignissignal trägt). Die Kernaussage lautet also: **der schwächste, am leichtesten herzustellende Angreifer ist der wirksamste** — deshalb steht am Ende „Funkreichweite genügt", am Anfang aber die offene Frage über alle Varianten.

Der Angreifer **trainiert an einem eigenen, baugleichen Gerät** (mit Ground Truth) und wendet das Modell auf das Opfersystem an. Die Übertragbarkeit beruht darauf, dass die tragenden Merkmale Firmware-Eigenschaften sind (siehe §11, §17).

---

## 3. Testbed (für Reproduzierbarkeit)

| Komponente | Wert |
|---|---|
| Controller | Bosch Smart Home Controller II, Software **10.35.5876-5372** (Release 19.08.2026) |
| Sniffer | nRF52840-Dongle, Firmware „nRF Sniffer for 802.15.4" v0.7.2 (passiv, nur Empfang) |
| Gateway/AP/Capture-Host | Raspberry Pi (192.168.4.1), dnsmasq/NAT, tshark |
| Controller-IP | 192.168.4.25 |
| Zigbee-PAN | 0x3dda, Kanal 11 |
| Knoten | `0x748c` = ShutterContact **und** VibrationSensor (ein Gerät), `0x7995` = Bewegungsmelder, `0x0000` = Koordinator (Spec-fest, daher übertragbar) |
| Sensoren | Tür-/Fensterkontakt, Erschütterung, Bewegung |

**Firmware-Grenze:** Die August-Runs (~17.08.) liefen ggf. auf einer Vorversion, die September-Runs (16.09.) auf 10.35 (Release 19.08.). Die Pollrate ist über diese Grenze hinweg **stabil** (0x748c 7,50 s an B-A 13.08., E-M-A run01 17.08., B-LONG 19.08., E-M-A/C run02 16.09.) **[gemessen]** — das Update hat das für den Ansatz relevante Metadatenverhalten nicht verändert.

---

## 4. Ethik & Rechtslage

Alle Aufnahmen und Angriffe finden **ausschließlich am eigenen Testbed** statt, rein passiv (Empfang) bzw. an selbst betriebenen Geräten. Kein fremdes System wird angegriffen oder abgehört. Die „Anwendung auf ein Opfer" wird am eigenen Aufbau bzw. an einer zurückgehaltenen eigenen Aufnahme (GEN-Holdout) demonstriert. Der Netzwerkschlüssel wird nur zur Erstellung der Ground Truth verwendet, nie im Erkennungspfad.

---

## 5. Die vier Konfigurationen A/B/C/D

Jede Aufnahme läuft in einer von vier Konfigurationen, das 2×2 aus **App (zu/offen)** × **API-Client (aus/an)**:

| Config | App | API-Client | Rolle |
|---|---|---|---|
| **A** | zu | aus | angreifer-realistisch (Opfer ohne Client), „ruhigster" eth0 |
| **B** | zu | an | Betreiber mit Client, App zu |
| **C** | offen | aus | angreifer-realistisch, App-Verkehr auf eth0 sichtbar |
| **D** | offen | an | Betreiber mit Client, App offen (maximaler eth0-Verkehr) |

**Warum variieren:** Der App- und der API-Client-Zustand verändern den **eth0**-Verkehr massiv (siehe Byteraten-Bänder §11), aber **nicht** den Zigbee-Verkehr. Der Angreifer kennt und steuert den Opferzustand nicht und darf beim Opfer keinen API-Client voraussetzen → für ihn sind nur **A und C** zulässig. Der Betreiber hat den Client → für ihn sind **B und D** (und der Port-8444-Verkehr) verfügbar. Die Variation erlaubt genau diese Trennung der Datenzugänge und den Nachweis, dass Zigbee config-invariant ist.

---

## 6. Ground-Truth-Methodik (der zentrale Sauberkeitspunkt)

Drei Dinge werden strikt getrennt:

| | Was | Verwendung |
|---|---|---|
| **Manuelles Label** | Zeitstempel der ausgelösten Handlung (Skript-`read`) | Wahrheit + Fensteranker im Training |
| **Long-Poll / API (Port 8444)** | Klartext-Meldung des Controllers | **nur Ground Truth**, nie Merkmal |
| **Netzwerkschlüssel** | Zigbee-Entschlüsselung | **nur Ground Truth**, nie im Erkennungspfad |

Der Erkennungspfad sieht ausschließlich **Metadaten** (Rahmenlänge, Zeit, Kurzadresse, Frame-Typ, Ports, TCP-Flags) — nie entschlüsselten Inhalt und nie die Long-Poll-Meldung. Das ist die Voraussetzung dafür, dass das Ergebnis „Erkennung aus verschlüsselter Kommunikation" überhaupt trägt.

---

## 7. Die Aufnahmen

Insgesamt **45 Runs**: 13 Baselines, 31 Event-Runs, 1 Generalisierungs-Run. Namensschema `E-<Typ>-<Config>` mit `W`=Fenster, `S`=Erschütterung (Shock), `M`=Bewegung (Motion).

### 7a. Baselines (Normalverkehr, keine Ereignisse) — für den Betreiber/IDS und als Negativklasse

| Run(s) | Config | Dauer | Zweck |
|---|---|---|---|
| B-A run01/02 | A | 15 min | Normalverkehr App zu/Client aus |
| B-B run01–04 | B | 15 min | Normalverkehr App zu/Client an |
| B-C run01 | C | 15 min | Normalverkehr App offen/Client aus |
| B-D run01/02 | D | 15 min | Normalverkehr App offen/Client an |
| B-SESSION run01/02 | B | 15 min | App wird während des Runs geöffnet/geschlossen (Übergang) |
| **B-LONG run01** | B | **24 h** | Langzeit-Normalverkehr → **Hauptquelle der Negativklasse** und der IDS-Fehlalarmmessung |
| **B-LONG-A run01** | A | **12 h** | zweite Langzeit-Baseline: Config-A-Normalverkehr → verbessert die IDS-Fehlalarmauflösung und löst den Ein-Config-Confounder von B-LONG (Config B); ergänzt Config-A-`none` für den Angreifer |

Baselines liefern die `none`-Klasse (Angreifer) bzw. den Normalverkehr (IDS). Die vier Kurz-Baselines A/B/C/D belegen die Byteraten-Bänder je Config. B-LONG (Config B) und B-LONG-A (Config A) decken beide Langzeit-Configs ab.

### 7b. Event-Runs — für den Angreifer/Event-Classifier

Je Ereignistyp × Config, mit Wiederholungen. Fünf Ereignisse (Trials) je Run (E-COMBI: 4).

| Typ | Runs | Ereignisse gesamt |
|---|---|---|
| Fenster (W) | E-W-A ×2, E-W-B ×4, E-W-C ×2, E-W-D ×2 | 59 open + 59 close **[gemessen]** |
| Erschütterung (S) | E-S-A ×2, E-S-B ×4, E-S-C ×2, E-S-D ×2 | 50 shock **[gemessen]** |
| Bewegung (M) | E-M-A ×2, E-M-B ×4, E-M-C ×2, E-M-D ×2 | 54 motion **[gemessen]** |
| kombiniert | E-COMBI run01 (Config B) | Fenster+Bewegung gemischt |

Summe **222 Sensorereignisse [gemessen]** (59/59/54/50).

### 7c. Generalisierungs-Run — Holdout, wird genau einmal am Ende angefasst

| Run | Config | Zweck |
|---|---|---|
| E-W-B-GEN run01 | B | Fenster-Run mit **bewusst anderen** Gap/Hold-Zeiten als alle Trainings-Runs → prüft, ob das Modell auf ungesehene Zeitmuster generalisiert. In allen Modell-/Feature-Schritten ausgeschlossen. |

Der GEN-Run erfüllt **zwei** Zwecke: (1) Generalisierungs-Holdout (das Modell hat ihn nie gesehen), und (2) **Live-Verkehr-Stellvertreter** für den Online-PoC (§17) — er wird durch `online_klassifikator.py` verarbeitet, als käme er live herein (52-Byte-Detektion → Frame-Anker → Klassifikation, ohne Label). Bisher gibt es **nur einen** GEN-Run, und der ist ein Fenster-Run; für stärkere Generalisierungsaussagen zu Bewegung/Erschütterung wären zusätzliche GEN-Runs dieser Typen sinnvoll (optional, nicht zwingend).

---

## 8. Gap- und Hold-Zeiten je Run, und warum variiert

- **Hold** (nur Fenster): wie lange das Fenster offen bleibt (Abstand open→close).
- **Gap**: Pause zwischen zwei Trials.

**Warum variieren:** Feste Zeiten würden dem Modell erlauben, den **Takt** statt das **Ereignis** zu lernen (z. B. „alle 90 s ein Fenster"). Variable Zeiten erzwingen, dass die Klassifikation aus der Ereignisstruktur selbst kommt. Der GEN-Run treibt das auf die Spitze mit völlig anderen Zeiten. Gleichzeitig sind die Hold-Multimengen über die Runs eines Typs so gewählt, dass alle dieselben Werte in unterschiedlicher Reihenfolge durchlaufen (Vergleichbarkeit).

### Fenster (Hold / Gap in s)

| Run | Holds | Gaps |
|---|---|---|
| E-W-B run01 | 5 15 28 40 120 | 90 90 90 90 |
| E-W-B run02 | 15 28 40 120 5 | 90 130 105 150 |
| E-W-B run03 | 28 40 120 5 15 | 140 95 150 115 |
| E-W-B run04 | 40 120 5 15 28 | 110 150 90 135 |
| E-W-A run01 (=B run02) | 15 28 40 120 5 | 90 130 105 150 |
| E-W-A run02 (=B run03) | 28 40 120 5 15 | 140 95 150 115 |
| E-W-C run01 (=D run02) | 5 28 120 15 40 | 100 145 120 95 |
| E-W-C run02 (=D run01) | 120 5 15 28 40 | 150 105 135 90 |
| E-W-D run01 | 120 5 15 28 40 | 150 105 135 90 |
| E-W-D run02 | 5 28 120 15 40 | 100 145 120 95 |
| **E-W-B-GEN run01** | 11 67 36 93 18 | 72 168 78 185 |

Die Hold-Multimenge {5,15,28,40,120} ist überall dieselbe, nur permutiert — außer beim GEN-Run, der bewusst abweicht.

### Erschütterung (Gap in s; kein Hold, aber feste 30-s-Rückstellung)

| Run | Gaps |
|---|---|
| E-S-B/D/A/C run01 | 60 60 60 60 (fest) |
| E-S-B run02 = E-S-D run02 = E-S-A run02 = E-S-C run02 | 60 80 70 100 |
| E-S-B run03 | 90 65 110 75 |
| E-S-B run04 | 70 105 60 90 |

A und C run02 teilen bewusst das Timing von B/D run02 → sauberes A/B/C/D-Quartett bei identischen Zeiten.

### Bewegung (Gap in s)

| Run | Gaps |
|---|---|
| E-M-B/A/C/D run01 | 220 220 220 220 (fest) |
| E-M-B run03 = E-M-D run02 = E-M-C run02 | 220 250 280 230 |
| E-M-B run04 = E-M-A run02 | 270 225 245 290 |

Muster: jeweils **run01 fest, run02 gespreizt** — damit sich Runs derselben Zelle in der Zeitstruktur unterscheiden.

---

## 9. Welche Aufnahme für welches Ziel

| Aufnahme | Angreifer (Classifier) | Betreiber (IDS) |
|---|---|---|
| Event-Runs Config A/C | **Positivklasse** (`A-ETH`, `A-BOTH`, `A-ZB-strikt`) | — |
| Event-Runs Config B/D | Positivklasse für `A-ZB` (Config-Invarianz) | Normalklasse (Ereignis = Normalbetrieb) |
| Baselines (kurz) | `none`-Klasse | Normalklasse |
| B-LONG (24 h, Config B) | `none`-Quelle | **Normalklasse + Fehlalarmmessung** |
| B-LONG-A (12 h, Config A) | Config-A-`none`-Quelle | **Normalklasse + Fehlalarmauflösung (Config A)** |
| GEN-Run | **Holdout** (einmalige Endprüfung) | — |
| **Angriffs-Runs** | — | **Positivklasse — fehlt noch** |

---

## 10. Gemessene System-Invarianten (eigenständige Ergebnisse)

Alle an den echten Aufnahmen nachgerechnet, außer wo als **[früher]** markiert.

| Größe | Wert | Beleg |
|---|---|---|
| Polling `0x748c` | **7,50 s** (45 Runs inkl. B-LONG-A, Spanne 7,50–7,50) | **[gemessen]** |
| Polling `0x7995` | **15,02 s** (45 Runs, Spanne 15,01–15,03) | **[gemessen]** |
| Long-Poll-Zyklus (Port 8444) | **31,31 s** (B-LONG 24 h, n=2755; B-D 31,32 s) | **[gemessen]** |
| App-Cloud-Takt | 20,14 s | **[früher, in Nachprüfung nicht bestätigt]** — ein ~20-s-Rhythmus im 443-Verkehr ist da (median 20,0 s), tritt aber **auch in Config A (App zu)** auf, ist also nicht app-spezifisch. Zuordnung fraglich; für die Arbeit gezielt nachmessen. |
| Cloud-Kontakt Controller | 300 s | **[früher, in Nachprüfung nicht bestätigt]** — der eth0-Verkehr ist quasi durchgehend (längste Stille ~10 s), ein 300-s-Burst-Muster ist nicht sichtbar. Für die Arbeit gezielt nachmessen. |
| Erschütterungs-Haltezeit | **30,0 s** (Spanne 30,00–33,52 s, **kein** Wert > 35 s) | **[gemessen]**, nach Dedup über Sicherheitszähler |
| Bewegungspaar | **3,83 s** (3,78–3,89) | **[gemessen]** |
| **52-Byte-Ereignissignatur** | 0 in allen vier Kurz-Baselines; 12 in B-LONG (24 h) und 6 in B-LONG-A (12 h) — der 2-h-Heartbeat von `0x748c` (auch in Config A bestätigt) | **[gemessen]** |
| ETH0-Byteraten je Config | A 76–113 · C 247–285 · B 451–645 · D 605–776 B/s (keine Überlappung) | **[gemessen]** |
| Zigbee-Byteraten je Config | ~10–16 B/s, config-**invariant** | **[gemessen]** |
| Längste Zigbee-Funkstille | **9,88 s** (B-LONG-A, 12 h Config A; vorher 9,58 s E-S-B run02), weiterhin < 10 s | **[gemessen]** |

**Wichtige Nuance zur 52-Byte-Signatur:** In den kurzen Baselines (15 min) kommt sie nie vor. In der 24-h-Baseline treten aber **12** 52-Byte-Frames auf — ein periodischer Statusbericht von `0x748c` alle **7201 s (≈ 2 h)** **[gemessen]**, kein Ereignis. Eine reine Längenregel hat dadurch ~12 Fehlalarme/Tag; der 2-h-Takt lässt sich herausrechnen. (Lehre: eine 15-min-Baseline kann periodische Prozesse mit Periode > 15 min gar nicht sehen.)

---

## 11. Fensterdefinition & Anker

**Fenster: `[Anker − 5 s, Anker + 35 s]` = 40 s.** Begründung, an den Daten geprüft:

- Nach hinten +35 s: die längste **echte** Erschütterungs-Rückstellung liegt bei **33,52 s [gemessen]** (nach Zähler-Dedup; scheinbar größere Werte waren Paarungsartefakte durch Retransmissions). +35 s deckt sie ab.
- Nach vorn −5 s: der ETH-Block beginnt teils vor dem Label. **[früher: bis 3,6 s]**
- Alle 222 Ereignisse passen ins Gültigkeitsfenster — `build_windows` verwarf **keines** wegen Randnähe **[gemessen]**.

**Anker = manuelles Label** (im Training), nicht der Zigbee-Frame — kanalneutral, damit der eth0-Angreifer kein Fenster bekommt, dessen Lage aus dem Funkkanal stammt. **Validiert:** am 52-Byte-Frame verankert (wie im realen Angriff ohne Label) ergibt 0,926 gegen 0,934 am Label (Δ 0,009, Stand 17.09.) — Differenz im Rauschen, und für alle 212 Ereignisse wurde ein Frame-Anker gefunden **[gemessen]**.

---

## 12. Negativklassen-Methodik

Negativ-/`none`-Fenster sind nicht überlappende 40-s-Fenster aus der **freien Zeit** (was in `busy_intervals.csv` nicht gesperrt ist). Zwei Regeln:

- **`no_api_reference`:** Runs mit Labels, aber ohne Long-Poll-Referenz (die A/C-Event-Runs ohne Client) werden ganz gesperrt — aus ihnen darf kein Negativfenster gezogen werden, weil unklar ist, ob der Sensor zusätzlich ungelabelt auslöste. Deshalb liefern die A/C-Event-Runs Positiv-, aber null Negativfenster.
- **B-LONG-Deckelung & Zeitschnitt:** ohne Regel dominieren die beiden Langzeit-Baselines die Negativmenge (von insgesamt **3555** freien Fenstern **[gemessen, 45 Runs]** stammt der Großteil aus B-LONG und B-LONG-A). Daher: erste zwei Drittel Training, letztes Drittel Fehlalarmmessung, Schutzabstand dazwischen, Deckelung je Run.

---

## 13. Die Pipeline Schritt für Schritt

Aufruf aus `02_BL_events/`. Wichtig: `capture_meta.csv` **vor** dem Lauf löschen (Append-Bug, siehe Anhang).

| # | Skript | liest | schreibt |
|---|---|---|---|
| 0 | `extract_fields/extract_metadata.py` | `dataset/` | `capture_meta.csv` (Datei-Metadaten je pcap) |
| 1 | `extract_fields/extract_packets.py` | `dataset/`, `capture_meta.csv` | `extracted/{eth,zigbee}/…` (Paket-CSVs), `extraction_manifest.csv` |
| 2a | `prepare/build_run_index.py` | `extracted/` | `run_index.csv` (Gültigkeitsfenster je Run) |
| 2b | `prepare/build_prepared_packets.py` | `extracted/`, `run_index.csv` | `prepared/{eth,zigbee}/…`, `prepare_manifest.csv` |
| 3a | `prepare/build_ground_truth.py` | `dataset/*/labels.csv`, `run_index.csv` | `ground_truth/events.csv`, `run_gt.csv` |
| 3b | `prepare/build_api_ground_truth.py` | `dataset/*/longpoll*.jsonl` | `api_events.csv`, `api_run_gt.csv` |
| 3c | `prepare/build_eval_reference.py` | `events.csv`, `api_events.csv` | `eval_events.csv` (abgeglichene Referenz) |
| 3d | `prepare/build_busy_intervals.py` | `run_index.csv`, `eval_events.csv`, `run_gt.csv` | `busy_intervals.csv` (Sperrintervalle) |
| 4a | `analysis/analyze_traffic.py` | `prepared/`, Manifeste, `capture_meta.csv` | `traffic_volume.csv` (Volumen/Raten/Verlust je Run) |
| 4b | `analysis/make_thesis_numbers.py` | `ground_truth/` | `thesis/zahlen.tex` (LaTeX-Makros) |

**Merkmals-/Modellstufe (Angreifer):**

| # | Skript | liest | schreibt |
|---|---|---|---|
| 5a | `features/build_windows.py` | `run_index`, `events`, `busy_intervals` | `features/_windows/windows.csv` (Fensterliste, beide Labelräume) |
| 5b | `features/build_features.py` | `windows.csv`, `prepared/` | `features/_windows/window_features.csv` (alle Merkmale, jedes Fenster) |
| 5c | `features/make_feature_set.py` | `window_features.csv` | `features/<ID>_v01/features.csv` + `manifest.json` (sechs Sets) |
| 6 | `models/train_eval.py` | die Feature-Sets | `evaluation/metrics_v01.csv`, Konfusionsmatrizen |

**Zusatz-/Validierungsskripte:** `models/invarianz_experiment.py`, `models/anker_validierung.py`, `models/klassifikator_5klassen.py` (Variante B), `models/train_final_model.py` + `models/online_klassifikator.py` (Live-PoC).

Letzter Pipeline-Lauf: **45 Runs** (inkl. B-LONG-A), 222 Ereignisse unverändert, 3555 freie/`none`-Fenster (vorher 2476 bei 44 Runs), keine Auffälligkeiten **[gemessen, Konsolenlauf]**. Die A/C-Feature-Sets gewinnen durch die Config-A-Negative aus B-LONG-A zusätzliche Negativfenster.

---

## 14. Die sechs Feature-Sets

**Architektur:** einmal rechnen (Stufe 5b berechnet alle Merkmale für alle Fenster), sechsmal zusammenstellen (Stufe 5c wählt Spalten/Zeilen/Label). Nur so ist der Vergleich zwischen Sets aussagekräftig.

| Set | Kanäle | Configs | Label | Zweck |
|---|---|---|---|---|
| **A-ZB** | Zigbee | alle | event_class | Angreifer, reicht Funk allein? (nutzt Config-Invarianz → 212 statt 80 Beispiele) |
| **A-ZB-strikt** | Zigbee | nur A/C | event_class | Kontrolle ohne Invarianzannahme |
| **A-ETH** | eth0 (ohne 8444, ohne RST) | nur A/C | event_class | reicht IP-Verkehr allein? |
| **A-BOTH** | Zigbee + eth0 | nur A/C | event_class | bringt die Kombination etwas über Zigbee hinaus? |
| **B-ZB** | Zigbee | alle | is_attack | Betreiber, funkseitig |
| **B-ALL** | Zigbee + eth0 **inkl. 8444, RST** | alle | is_attack | Betreiber, bestmöglich mit API-Zugang |

**Warum variieren:** Die Vergleiche sind selbst Ergebnisse — `A-ZB` vs `B-ZB` (was verliert der Angreifer gegenüber dem Betreiber bei gleichem Kanal), `B-ZB` vs `B-ALL` (was bringt der API-Zugang), `A-ETH` vs `A-ZB` (reicht IP oder braucht es Funk). `eth_p8444` und `eth_rst` fehlen beim Angreifer, weil sie den API-Client voraussetzen bzw. gemessen reine Config-Indikatoren sind (RST: A 0–1, C≈0, B/D 1–11 **[gemessen]**).

### Merkmale je Kanal (aus `build_features.py`)

**Beide Kanäle (je 15):** Paketzahl, Byte-Summe, Paket-/Byterate, mittlere/max Paketgröße, IAT (Mittel/Median/Max/Std), Burst-Zahl, Burst-Größe (mittel/max), Burst-Abstand (min/max).

**Nur Zigbee (zusätzlich):**
- `zbREL_*` (adressunabhängig): Senderzahl, dominanter Sender, „meldender Knoten"-Anteil, **Paketabstand des meldenden Knotens im Fenster** (`zbREL_evsrc_iat_med`). **Korrektur 17.09. [gemessen, Audit]:** In Ereignisfenstern dominiert die *Fast-Poll-Phase* nach dem Ereignis — Median je Klasse: motion 0,46 s, shock/window je 0,50 s. Das Merkmal misst also NICHT die Basis-Pollraten 7,5/15 s (die existieren als eigene Systeminvariante, §10). Beides ist Firmwareverhalten und damit übertragbar; die frühere Beschreibung „15 s Bewegung vs. 7,5 s Kontakt" war falsch.
- `zbLEN_*`: Längenhistogramm 43/45/49/**52**.
- `zbEV_*` (**tragen die Klassifikation**): ereignisrelative Zeitstruktur der 52-Byte-Frames — `d1/d2/d_min/d_max` (Abstände), `t1–t3` (Lage), `paar_1_5s` (Bewegungspaar/induzierte Erschütterung), `restore_30s` (Rückstellung).
- Frame-Typ-Anteile (ACK/Command/Data), Zahl gesicherter Frames.

**Nur eth0 (zusätzlich):** Pakete auf Port 443 / 8444, TCP-Flags RST/SYN/PSH, Zahl öffentlicher Gegenstellen (RFC1918 statt festem Subnetz), Pakete zur dominanten Gegenstelle.

**Teilfensterprofil (8 × 5 s):** wird für beide Kanäle gerechnet, aber nur den eth0-Sets zugeschaltet — auf eth0 gemessen +0,14 MacroF1 bei der Detektion, auf Zigbee leicht schädlich.

Weggelassen (`zbREL_n_sender`, konstant 3 über alle Fenster — bei 44 Runs über 2698 geprüft **[gemessen]**; mit B-LONG-A wächst die Fenstermenge auf 222 Ereignis + 3555 frei, die Konstanz bleibt). Paper-Vorschläge (Längen-Std, IAT-Histogramm, Richtungsaufteilung, Längensequenz) wurden getestet und verworfen (kein Gewinn über die Seed-Streuung); nur das Teilfensterprofil half.

---

## 15. Modelle: was trainiert, wie getestet, Ergebnisse

**Modell:** Random Forest (300–400 Bäume, `class_weight=balanced`). **Kreuzvalidierung: Leave-one-run-out** (Gruppe = Run) — nicht k-fold, weil Fenster desselben Runs Uhrzeit/Umgebung teilen und k-fold über Fenster zu optimistisch wäre. Berichtet über 5 Seeds mit Streuung.

**Angreifer-Ergebnisse [gemessen, train_eval.py, Stand 17.09. — Artefakt `evaluation/metrics_v01.csv`]:**

| Set | Detektion (Ereignis ja/nein) | Klassifikation (welcher Typ) |
|---|---|---|
| A-ZB | 0,992 ± 0,001 | **0,934 ± 0,004** |
| A-ZB-strikt | 0,983 | 0,950 |
| A-ETH | 0,473 | 0,350 |
| A-BOTH | 0,983 | 0,917 |

*(Alle Werte 45-Run-Stand mit B-LONG-A, MacroF1 über 5 Seeds, kanonisches Merkmalsmodul. Klassifikation nutzt nur Ereignisfenster, ist von B-LONG-A also unberührt; Detektion nutzt zusätzlich die Config-A-Negative aus B-LONG-A. Frühere Doku-Werte 0,929/0,315/0,912 stammten aus älteren Skriptständen — maßgeblich ist das Artefakt.)*

- **A-ZB ist das Kernergebnis:** ein passiver Funk-Sniffer klassifiziert das Ereignis mit **0,93** MacroF1, allein aus Metadaten.
- **A-ETH bricht mit realistischem Config-A-Hintergrund weiter ein:** Detektion 0,473, Klassifikation 0,350. Die Detektion liegt damit sogar knapp **unter** der Trivialregel „immer none" (0,477 **[gemessen]**) — mit der 12-h-Config-A-Baseline zeigt sich, dass eth0 in Config A schlicht **kein** Ereignissignal trägt. Ein Ergebnis, kein Fehler: der eth0-Angreifer ist auf offene App angewiesen. (Vor B-LONG-A war die Detektion mit nur 66 Negativen scheinbar 0,591 — die realistischere Negativmenge deckt die Schwäche erst auf.)
- Die wichtigsten Merkmale sind alle ereignisrelativ (`zbEV_d_min/d1/d_max`, Importance 0,116/0,102/0,075) plus der Paketabstand des meldenden Knotens (Fast-Poll, §14) — testbedunabhängige Firmwarephysik **[gemessen, Feature-Importance]**.

**Betreiber/IDS-Ergebnisse [gemessen, jetzt über 5 Seeds], Einklassenmodell (IsolationForest), da noch keine Angriffsklasse:**

| Set | Fehlalarme (contam 0,005) | Alarme/Tag |
|---|---|---|
| B-ZB | **0,00 %** | **0** (0 über contamination 0,02–0,001; bei 0,05 im Seed-Mittel 0,09 % ≈ 2/Tag) |
| B-ALL | 0,09 % | 2 |

B-ZB schlägt B-ALL — die eth0-Merkmale erzeugen im Einklassenmodell Fehlalarme. **Mit der zweiten Langzeit-Baseline (B-LONG-A) ist die Fehlalarm-Auflösung auf 0,093 % verbessert** (12-h-Holdout, 1076 Fenster; vorher 0,139 % / 8 h) und der Ein-Config-Confounder gelöst. Die frühere Aussage „0 Fehlalarme über den *gesamten* contamination-Bereich" beruhte auf einem einzelnen Seed; über 5 Seeds gilt sie für contamination ≤ 0,02.

**Variante B (einstufig, 5 Klassen inkl. `none`) [gemessen, 45 Runs, Stand 17.09.]:** MacroF1 **0,955 ± 0,002** (212 Ereignis + 395 `none`), `none` perfekt getrennt (inkl. Config-A-Normalverkehr aus B-LONG-A), **0/212 verpasst, 0/395 Fehlalarme** — die Baseline-Vorhersage funktioniert, weil `zbLEN_len52` die Detektionsregel implizit lernt. **Wichtige Einschränkung [gemessen, Audit]:** in der 2-Klassen-Detektion auf der *vollen* Negativmenge (2191 Fenster) gibt es genau 7 Fehlalarme — **alle 7 sind 2-h-Heartbeat-Fenster**. Die korrekte Aussage lautet daher: Fehlalarme ausschließlich auf dem bekannten Statustakt (≈ 12/Tag ohne Phasenfilter, §17), sonst null.

---

## 16. Validierungsexperimente

| Experiment | Ergebnis | Aussage |
|---|---|---|
| **Invarianz** (train B/D → test A/C, kein A/C im Training) | Klassifikation **0,937**, Detektion 0,995 ± 0,002 **[gemessen, 45 Runs, Artefakt `evaluation/invarianz_experiment.csv`]** | Zigbee-Modell config-unabhängig; bester verfügbarer Übertragbarkeitsbeleg |
| **Anker** (Label vs. 52-B-Frame) | 0,934 vs **0,926** (Δ 0,009), alle 212 Anker gefunden **[gemessen, Artefakt `evaluation/anker_validierung.csv`]** | Merkmalsrechnung verträgt den Ankerversatz; End-to-End ohne Label zeigt der Online-PoC (§17) |
| **Variante B** (5 Klassen mit `none`) | **0,955 ± 0,002**, 0/212 verpasst, 0/395 `none`-Fehlalarme **[gemessen, 45 Runs, Artefakt `evaluation/klassifikator_5klassen.csv`]** — Einschränkung: in der 2-Klassen-Detektion auf der vollen Negativmenge sind **alle 7 Fehlalarme 2-h-Heartbeat-Fenster** (7/2191); „0 %" gilt für heartbeat-freie Stichproben | „nichts passiert" als echte Vorhersageklasse |

*(Zahlen aktualisiert 17.09. nach dem Audit-Refactoring: alle Experimente rechnen jetzt mit derselben kanonischen Merkmalsimplementierung (`features/zigbee_merkmale.py`) und schreiben versionierte Artefakte. Frühere Doku-Werte 0,942/0,929–0,923/0,946 stammten aus eigenständigen Skriptkopien.)*

---

## 17. Live-PoC & Segmentierungsgrenze

`train_final_model.py` speichert das finale Modell; `online_klassifikator.py` wendet es „live" an (Frame-Strom → 52-Byte-Detektion → Frame-Anker → Merkmale → Vorhersage). Am **GEN-Holdout** (nie gesehen), Stand 17.09. mit kanonischem Merkmalsmodul **[gemessen, Artefakt `evaluation/online_E-W-B-GEN_run01.json`]**: label-verankert **8/10** korrekt (zwei Verwechslungen mit `shock`; der frühere Wert 9/10 stammte aus einem älteren Modellstand); voll online 6 Anker, 0 Fehldetektionen, 5/6 typkorrekt, 8/10 Ereignisse erfasst.

Der voll-online-Lauf deckte drei getrennte Teilprobleme auf: **Detektion** (robust, 52-Byte-Regel; der 2-h-Statustakt wird seit 17.09. mit gelernter Phase gefiltert, siehe unten) — **Klassifikation** (funktioniert: 0,926 MacroF1 frame-verankert über 212 Ereignisse; am kleinen GEN-Holdout 8/10) — **Segmentierung** (die Live-Grenze: bei kurzer Haltezeit verschmelzen open/close des Fensters zu einer Episode; zwischen Trials sauber). Das ist ein ehrlicher Diskussionspunkt: der Angreifer erkennt zuverlässig *dass* und *ungefähr wann*, aber die exakte Zählung dicht aufeinanderfolgender Zustandswechsel ist eine prinzipielle Grenze der passiven Metadatensicht.

**Eingefroren 18.09.2026, Stand v2 (Git-Tag `freeze-angreifer-v2`, ersetzt v1):** Kandidaten-Segmentierung ist der Standard des Live-Tools (`online_klassifikator.py`, `--segmentierung baseline40` nur noch für Vergleiche), Modell `event_classifier_A-ZB.joblib` (212 Fenster, ohne GEN), 38 kanonische Merkmalsspalten. **v2-Ergänzung:** K29-Retransmission-Dedup im Erkennungspfad — ein erster Live-Lauf fand einen Geister-Kandidaten durch eine doppelt gesendete Rückstellung (identischer Sicherheitszähler, 13 ms); Details und pcap-Beleg in `E2E_Angreifer_Evaluation.md`. E2E-Kennzahlen dadurch unverändert. Ab diesem Stand keine Anpassung von Schwellen, Merkmalen oder Modell mehr; der nächste Schritt ist ausschließlich der finale, nie gesehene E-FINAL-Holdout.

**End-to-End auf Ereignisebene (neu 17.09., `models/e2e_angreifer_eval.py` — Details in `E2E_Angreifer_Evaluation.md`):** LORO-saubere Bewertung über alle 31 Event-Runs (8,8 h, 212 Ereignisse, 154 Trials), Erkennungspfad ohne jede Ground Truth. Die unveränderte 40-s-Segmentierung erreicht Event-Precision 0,993 bei Recall nur **0,675** (Close bei Hold < 90 s und Folge-Shocks verschmelzen; Match-Quote bei Ereignisabstand < 40 s: 0 %). Die **kandidatenbasierte Segmentierung** (Begleitframe ≤ 4,5 s, einmal konsumierbares Rückstellband [28; 38,5] s je Onset, je Quellknoten; Konstanten = gemessene Firmware-Eigenschaften, GEN unbenutzt) hebt das auf **Precision 0,986 / Recall 0,995 / F1 0,991**, 100 % Episoden-Erkennung (154/154, Aktivitätstyp 95,5 %), 0,34 Fehldetektionen/h, Entscheidungsverzug ~35 s **[gemessen, Artefakte `evaluation/e2e_baseline40/`, `evaluation/e2e_kandidaten/`]**. Typkorrekt erkannte Zustandswechsel steigen netto von 64 % auf **92 %**. Verbleibende Grenze: genau ein physisch ambiger Fall (Zustandswechsel im Rückstellband, 1/212).

**2-h-Statustakt im Online-Betrieb (korrigiert 17.09., Audit P0-1):** Die ursprüngliche Filterung nahm die Taktphase relativ zum Aufnahmebeginn an und war wirkungslos (0 von 18 Heartbeats erkannt). Neu: die Phase wird aus dem Strom gelernt (Anker ≈ n·7201,35 s nach einem früheren Anker). Validiert **[gemessen]**: B-LONG 11/12, B-LONG-A 5/6 gefiltert — nur das jeweils erste Vorkommen ist prinzipiell nicht erkennbar (eine Fehldetektion je Strom statt ~12/Tag). Für die Arbeit: der Angreifer braucht bis zu ~2 h Beobachtung, bevor der Takt gefiltert ist.

---

## 18. Wissenschaftliche Einordnung (Master-Niveau)

Stärken: metadaten-only mit sauberer Ground-Truth-Trennung, testbedunabhängige Merkmale (belegt via Feature-Importance), Leave-one-run-out statt k-fold (vermeidet die übliche Leakage-Falle), Mehr-Seed-Berichte mit Streuung, ehrliche Negativergebnisse (A-ETH schwach, A-BOTH < A-ZB-strikt, B-ALL < B-ZB), und zwei Validierungsexperimente, die Annahmen zu Messungen machen.

**Rahmung, die alles trägt:** Fallstudie an *einem* repräsentativen kommerziellen System; die Gerät-zu-Gerät-Übertragung ist eine durch Invarianz-Evidenz **gestützte Annahme**, nicht bewiesen.

---

## 19. Stand IDS: was noch fehlt

Der IDS-Teil (RQ4) ist konzeptionell fertig, aber nicht umgesetzt:

1. **Angriffsaufnahmen** — die einzige Positivklasse. Ohne sie nur die Fehlalarmseite messbar. Vorschlag Gruppe A (ohne Sende-Hardware): Sensor-Maskierung, Rogue-Join, Batterie ziehen; optional „Sensor blind gemacht" als der Fall, den Regeln nicht sehen.
2. **Schicht 1 (spezifikationsbasiert)** — Watchdog (Schwelle 30 s gegen gemessenes Maximum 9,88 s → Faktor > 3, null Fehlalarme), Frame-Counter-Monotonie, Beitrittserkennung, Sicherheitsheader. Als Code noch zu bauen.
3. **Schicht 2 (Einklassenmodell)** — steht als Prototyp, braucht die Angriffe zur Bewertung.
4. **Metrik/Bewertung:** Alarme pro Tag, Bewertung je Episode, Verzögerung bis erster Alarm; Vergleich Schicht 1 vs. Schicht 2.

Die zweite Langzeit-Baseline (`B-LONG-A`, Config A, 12 h) ist **aufgenommen und in der Pipeline verarbeitet** (verbessert die Fehlalarm-Auflösung auf 0,093 %, löst den Ein-Config-Confounder — siehe §15).

---

## 20. Grenzen & Ausblick

- **Ein Testbed / ein Geräteexemplar** — Gerät-zu-Gerät-Übertragung nicht bewiesen (nur Invarianz-Proxy). Zweites baugleiches Gerät wäre der stärkste Zusatz, ist aber außerhalb des Rahmens.
- **Kleine Positivklasse** (212 Ereignisfenster) — Leave-one-run-out mildert, N bleibt zweistellig je Klasse.
- **App-Takt (20,14 s) und Cloud-Takt (300 s)** — in der Nachprüfung **nicht bestätigt**: der 300-s-Cloud-Burst ist im (quasi durchgehenden) eth0-Verkehr nicht sichtbar, und der ~20-s-Rhythmus tritt auch in Config A (App zu) auf, ist also nicht app-spezifisch. Beide gehören für die Arbeit gezielt nachgemessen (feinere Isolierung über Peer-IPs/TLS-Records), bevor sie als Ergebnis stehen.
- **Segmentierung** im Live-Betrieb (§17).
- **IDS-Angriffsklasse** fehlt (§19).

---

## Anhang A — Datenhygiene-Lehren

- **OneDrive-Teilsync:** Eine Aufnahme (E-M-C run02) sah zunächst wie ein 7-min-SHC-Ausfall aus — tatsächlich war die pcap-Datei noch nicht fertig hochgeladen. Lehre: Dateien erst analysieren, wenn die Synchronisation abgeschlossen ist (Größe stabil).
- **`extract_metadata.py` Append-Bug:** öffnet `capture_meta.csv` im Anhängemodus, Skip-Logik auskommentiert → zweiter Lauf verdoppelt alle Zeilen. Immer vorher löschen.
- **Retransmissions:** Zigbee-MAC-Retransmissions (identischer Sicherheitszähler, ms-Abstand) müssen bei der Ereignis-Paarung über den Zähler dedupliziert werden — sonst entstehen scheinbare Haltezeit-Ausreißer (z. B. 38,5 s statt echter 33,5 s). Die Pipeline markiert sie via `is_retransmission`.

## Anhang B — Reproduzierbarkeit / Skript-Inventar

Aufnahme: `capture_event_final_v13.sh` (Events), `capture_baseline.sh` (Baselines, inkl. `B-LONG-A`), `start_longpoll.sh` (Ground Truth). Pipeline: `extract_fields/`, `prepare/`, `analysis/`. Merkmale/Modelle: `features/`, `models/`. Prüf-/Validierungsskripte: `check_capture_meta.py`, `models/invarianz_experiment.py`, `models/anker_validierung.py`, `models/klassifikator_5klassen.py`. Live-PoC: `models/train_final_model.py`, `models/online_klassifikator.py`.
