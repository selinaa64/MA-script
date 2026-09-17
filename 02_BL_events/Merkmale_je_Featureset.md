# Welche Merkmale in welches Feature-Set

Stand 16.09.2026. Grundlage: `window_features_v2.csv`, 499 Fenster aus 36 Runs (ohne GEN), Leave-one-run-out, Random Forest.

## Wie die Belegspalte zu lesen ist

Ich habe die Merkmale **nicht einzeln** ablatiert — das wären 61 Durchläufe gewesen. Gemessen habe ich Familien und Wichtigkeiten. Die Belegspalte sagt deshalb jedes Mal dazu, **wie stark der Beleg ist**:

| Kürzel | Bedeutung |
|---|---|
| **[M]** | in diesem Datensatz gemessen, Zahl steht dabei |
| **[F]** | die *Familie* wurde als Ganzes ablatiert, die einzelne Spalte nicht |
| **[K]** | folgt aus einem Befund der deskriptiven Analyse (K39, K47, K50 …) |
| **[P]** | aus einem Paper übernommen, bei uns nicht gegengemessen |
| **[?]** | **Plausibilität, nicht geprüft** — hier rate ich, und das soll man sehen |

Wichtigkeiten stammen aus einem Random Forest über *alle* Ereignisfenster (A-ZB, Klassifikation) bzw. alle A/C-Fenster (A-ETH, Detektion). Sie sagen, **wie viel eine Spalte im fertigen Modell trägt** — nicht, wie viel ohne sie fehlen würde. Bei korrelierten Spalten unterschätzt das den Wert einzelner Spalten.

---

## Vorbemerkung: ein Namenskonflikt, den wir auflösen sollten

In `Feature_Sets_Entwurf.md` heißt `A-ZB-strikt` das Set **ohne die Invarianzannahme** (nur A/C-Runs). Im Prototyp hatte ich zusätzlich eine Variante **ohne Längenmerkmale** gebaut und ebenfalls so genannt. Das sind zwei verschiedene Dinge.

Vorschlag: es bleiben die **sechs Sets** aus dem Entwurf. Die Variante ohne Längenmerkmale ist eine **Ablation innerhalb von `A-ZB`**, kein siebtes Set — sie beantwortet nur „hat das Modell mehr gelernt als 52-Byte-Frames zu zählen".

Und ein zweiter Punkt, der die Tabellen kürzer macht: **die Spaltenauswahl unterscheidet die Sets kaum.** Was sie unterscheidet, sind *Zeilen* (Config-Filter), *Label* und *Aufgabe*. Echte Spaltenunterschiede gibt es nur an drei Stellen: `eth_p8444`, `eth_rst` und das Teilfensterprofil.

---

## Tabelle 1 — Zigbee-Merkmale

Spalten: A-ZB · A-ZB-strikt · A-BOTH · B-ZB · B-ALL. ● = aufnehmen, ○ = weglassen.

| Merkmal | A-ZB | strikt | BOTH | B-ZB | B-ALL | Begründung | Beleg |
|---|:-:|:-:|:-:|:-:|:-:|---|---|
| `zbEV_d1` | ● | ● | ● | ● | ● | Wichtigstes Einzelmerkmal. Median je Klasse: `window_open` 1,74 s · `window_close` 4,69 s · `motion` 3,82 s · `shock` 30,01 s. Das sind die Haltezeit des Erschütterungssensors und das Bewegungsmelderpaar. | **[M]** Wichtigkeit 0,104 |
| `zbEV_d_min`, `zbEV_d_max` | ● | ● | ● | ● | ● | dito, robustere Varianten desselben Abstands | **[M]** 0,098 / 0,078 |
| `zbEV_t1`–`t3` | ● | ● | ● | ● | ● | Lage der Ereignisframes im Fenster | **[M]** je 0,026–0,028 |
| `zbEV_d2` | ● | ● | ● | ● | ● | zweiter Abstand, trennt 3-Frame- von 2-Frame-Mustern | **[M]** 0,026 |
| `zbEV_paar_1_5s` | ● | ● | ● | ● | ● | zählt Bewegungspaare und die induzierte Erschütterung nach Kontakt | **[M]** 0,038 |
| `zbEV_restore_30s` | ● | ● | ● | ● | ● | zählt Rückstellungen (30-s-Haltezeit) | **[M]** 0,020 |
| `zbEV_n` | ● | ● | ● | ● | ● | Zahl der Ereignisframes | **[M]** 0,016 |
| `zbREL_evsrc_iat_med` | ● | ● | ● | ● | ● | Pollrate des meldenden Knotens: 15,01 s Bewegungsmelder, 7,49 s Kontakt. **Firmwareeigenschaft, keine Testbedeigenschaft** — hat nach dem Entfernen der festen Kurzadressen deren Rolle übernommen. | **[M]** 0,051; Ersatz kostete 0,906 → 0,900 |
| `zbREL_evsrc_iat_max` | ● | ● | ● | ● | ● | dito | **[M]** 0,036 |
| `zbREL_evsrc_n`, `_share` | ● | ● | ● | ● | ● | Anteil des meldenden Knotens am Fensterverkehr | **[M]** 0,016 / 0,008 — trägt wenig |
| `zbREL_top_sender_n` | ● | ● | ● | ● | ● | Dominanz des aktivsten Senders | **[M]** 0,017 |
| `zbREL_n_sender` | ○ | ○ | ○ | ○ | ○ | **Konstant 3 in allen 499 Fenstern.** Keine Information. Höchstens als Plausibilitätsprüfung behalten, nicht als Merkmal. | **[M]** Wichtigkeit 0,000 |
| `zb_share_cmd` | ● | ● | ● | ● | ● | Anteil Command-Frames (Poll). Viertwichtigstes Merkmal — misst, wie stark das Grundrauschen im Fenster gegenüber der Nutzlast überwiegt. | **[M]** 0,068 |
| `zb_share_data` | ● | ● | ● | ● | ● | dito, Gegenstück | **[M]** 0,044 |
| `zb_share_ack` | ● | ● | ● | ● | ● | dritter Anteil; trägt kaum, ist aber die Ergänzung auf 1 | **[M]** 0,007 |
| `zb_sec_frames` | ● | ● | ● | ● | ● | Für den Angreifer: Zahl gesicherter Frames. **Für das IDS zusätzlich Regelmerkmal** — ein Datenframe ohne Sicherheitsheader ist im Normalbetrieb nie vorgekommen. | **[M]** 0,025 (Angreifer) · **[K]** Schicht-1-Regel |
| `zbLEN_len43` | ● | ● | ● | ● | ● | trägt überraschend viel — 43 B ist die häufigste Poll-Länge | **[M]** 0,043 |
| `zbLEN_len52` | ● | ● | ● | ● | ● | **die Ereignissignatur.** Null Vorkommen in allen vier Baselines; Zahl = Zahl der Long-Poll-Meldungen in jedem Ereignisrun. Detektion damit ohne Modell gelöst. | **[M]** 0 / 0 / 0 / 0 in B-A…B-D |
| `zbLEN_len45`, `len49` | ● | ● | ● | ● | ● | nehmen nur wenige diskrete Werte an, tragen fast nichts — kosten aber auch nichts | **[M]** 0,001 / 0,002 |
| `zb_n`, `bytes`, `rate`, `byterate` | ● | ● | ● | ● | ● | Grundvolumen. Trennt Baseline (0,61–0,73 /s) sauber von Ereignisruns, die Ereignistypen aber nur teilweise (S und W überlappen). | **[M]** je 0,016–0,018 · **[K]** K50 |
| `zb_len_mean` | ● | ● | ● | ● | ● | mittlere Rahmenlänge | **[M]** 0,028 |
| `zb_len_max` | ○ | ○ | ○ | ● | ● | Im Ereignisfenster praktisch konstant 52 (181 von 182), also redundant zu `zbLEN_len52`. **Für das IDS behalten:** ein Rahmen über 52 B wäre dort gerade das Auffällige. | **[M]** Wichtigkeit 0,000 (Angreifer) · **[?]** Nutzen fürs IDS nicht geprüft |
| `zb_iat_mean` | ● | ● | ● | ● | ● | | **[M]** 0,024 |
| `zb_iat_med`, `iat_std` | ● | ● | ● | ● | ● | | **[M]** 0,012 / 0,009 |
| `zb_iat_max` | ● | ● | ● | ● | ● | Für den Angreifer schwach. **Für das IDS die zentrale Größe:** Maximum über alle 499 Fenster = 7,77 s, Watchdog-Schwelle 30 s → null Fehlalarme. | **[M]** 0,007 (Angreifer) · **[M]** 7,77 s Maximum |
| `zb_burst_size_max` | ● | ● | ● | ● | ● | | **[M]** 0,031 |
| `zb_burst_gap_min` | ● | ● | ● | ● | ● | | **[M]** 0,013 |
| `zb_burst_n`, `burst_size_mean`, `burst_gap_max` | ● | ● | ● | ● | ● | Burstsegmentierung nach Ahsan et al.; auf Zigbee tragen sie kaum, auf eth0 deutlich mehr | **[M]** 0,003–0,008 · **[P]** Ahsan et al. |
| `zbSW_*` (Teilfenster) | ○ | ○ | ○ | ○ | ○ | Auf Zigbee **schadet** das Teilfensterprofil leicht: 0,900 → 0,889. `zbEV_*` misst dieselbe Zeitinformation direkt und besser. | **[M]** −0,011 über 5 Seeds |
| `zb_len_std`, `zb_iathist*`, `zbDIR_*`, `zbSEQ_*` | ○ | ○ | ○ | ○ | ○ | Alle vier Papervorschläge einzeln zugeschaltet, alle Differenzen unter der Seed-Streuung (−0,004 bis +0,001). | **[M]** siehe Kapitel 61 der Anmerkungen |

### Ablation innerhalb von `A-ZB`

| Variante | Spalten | Beantwortet |
|---|---|---|
| `A-ZB` vollständig | alle ● oben | die eigentliche Leistung |
| `A-ZB` ohne `zbLEN_*` | ohne Längenhistogramm | „Hat das Modell mehr gelernt als 52er zu zählen?" |
| `A-ZB` ohne `zbEV_*` | ohne Ereigniszeitstruktur | **gemessen: 0,900 → 0,723.** Das ist der Beleg, dass die Zeitstruktur die Arbeit macht. |

---

## Tabelle 2 — eth0-Merkmale

Spalten: A-ETH · A-BOTH · B-ALL. (`A-ZB`, `A-ZB-strikt` und `B-ZB` enthalten keine eth0-Spalten.)

| Merkmal | A-ETH | BOTH | B-ALL | Begründung | Beleg |
|---|:-:|:-:|:-:|---|---|
| `ethSW_sw0..7_n`, `_bytes` | ● | ● | ● | **Der einzige Zusatz aus den Papern mit Wirkung.** Erste eth0-Merkmalsmenge über der Trivialregel: Detektion 0,364 → 0,504 (Trivialregel 0,384). Entscheidend ist *wann* im Fenster die Bytes kommen, nicht wie viele. | **[M]** +0,140 über 5 Seeds · **[P]** Peek-a-Boo, Smart Home is No Castle |
| `eth_top_peer_n` | ● | ● | ● | Wichtigstes eth0-Merkmal. In Config C liegt das Signal beim dominanten Gegenüber. | **[M]** 0,082 |
| `eth_psh` | ● | ● | ● | PSH markiert Nutzdatenübergaben statt reiner ACKs | **[M]** 0,048 |
| `eth_len_mean` | ● | ● | ● | | **[M]** 0,048 |
| `eth_bytes`, `byterate` | ● | ● | ● | **Achtung Confounder.** Byterate trennt nach K50 die Config, nicht das Ereignis: A 76–113 · C 252–280 · B 451–646 · D 605–776 B/s, ohne Überlappung. In `A-ETH` sind A und C gepoolt, das Merkmal trennt dort also zuerst die Config. **Ob das der Aufgabe schadet oder hilft, habe ich nicht gemessen** — es ist kein Label-Leck (beide Configs enthalten Ereignisse und Nichtereignisse), aber es ist Varianz, die nichts mit dem Ereignis zu tun hat. | **[K]** K50 gemessen · **[?]** Wirkung auf A-ETH ungeprüft |
| `eth_burst_n`, `burst_size_max`, `burst_gap_min/max`, `burst_size_mean` | ● | ● | ● | In Config B trennt der Blockabstand (K41), in Config C die Blockgröße (K47). | **[M]** 0,015–0,029 · **[K]** K41, K47 |
| `eth_iat_std`, `iat_med`, `iat_mean`, `iat_max` | ● | ● | ● | | **[M]** 0,017–0,031 |
| `eth_n`, `rate`, `len_max` | ● | ● | ● | | **[M]** 0,013–0,019 |
| `eth_p443` | ● | ● | ● | Cloud-Verkehr des Controllers | **[M]** 0,019 |
| `eth_peers` | ● | ● | ● | Zahl öffentlicher Gegenstellen, über RFC1918 bestimmt statt über `192.168.4.x` — damit testbedunabhängig | **[M]** 0,011 |
| `eth_syn` | ● | ● | ● | Verbindungsaufbauten | **[M]** 0,007 |
| **`eth_rst`** | ○ | ○ | ● | **Reiner Config-Indikator, gemessen:** A 0–1 (Mittel 0,02) · C **exakt 0** · B 1–11 (4,63) · D 2–11 (4,58). In A/C also ohne jede Information (Wichtigkeit 0,0001) — dort weglassen. Für den Betreiber dagegen der Fingerabdruck des API-Clients. | **[M]** Wertebereiche je Config · **[K]** K39 |
| **`eth_p8444`** | ○ | ○ | ● | **Nicht aus Messgründen, sondern aus dem Bedrohungsmodell:** der Angreifer darf beim Opfer keinen laufenden API-Client voraussetzen. Für den Betreiber ausdrücklich zulässig — aber nur die **Metadaten** des Port-8444-Verkehrs, nie der Long-Poll-Inhalt. | **[K]** Festlegung aus `Feature_Sets_Entwurf.md`, Abschnitt 4 |
| `eth_len_std`, `eth_iathist*`, `ethDIR_*` | ○ | ○ | ○ | Gemessen und verworfen: `len_std`+Histogramm 0,364 → 0,341, Richtungsaufteilung 0,364 → **0,234**. Die Richtungsaufteilung schadet deutlich. | **[M]** über 5 Seeds |

---

## Tabelle 3 — was die Sets wirklich unterscheidet

Weil die Spaltenauswahl so ähnlich ist, hier die Unterschiede, auf die es tatsächlich ankommt:

| Set | Spalten | Zeilen (Runs) | Label | Begründung | Beleg |
|---|---|---|---|---|---|
| **A-ZB** | Tabelle 1 | **alle Configs**, GEN ausgeschlossen | `event_class` | Zigbee ist config-invariant: Paketraten je Ereignistyp streuen zwischen den Configs so stark wie innerhalb. Damit stehen 182 statt 40 Positivbeispiele zur Verfügung. **Die Invarianz muss noch durch das Experiment „auf B/D trainieren, auf A/C testen" belegt werden.** | **[K]** Befund 1 · **[?]** Invarianzexperiment steht aus |
| **A-ZB-strikt** | Tabelle 1 | **nur A/C** | `event_class` | Rückfallvariante ohne die Invarianzannahme. Gemessen deutlich schwächer: 0,629 gegen 0,900 — aber auf nur 40 Ereignisfenstern. | **[M]** 0,629 ± 0,035 |
| **A-ETH** | Tabelle 2 ohne `rst`, `p8444` | **nur A/C** | `event_class` | eth0 ist vollständig config-bestimmt (vier Bänder ohne Überlappung), ein auf B/D trainiertes Modell sähe beim Opfer nie gesehenen Verkehr. | **[K]** Befund 2 / K50 |
| **A-BOTH** | Tabelle 1 + Tabelle 2 | **nur A/C** | `event_class` | **Gemessen schlechter als A-ZB-strikt: 0,455 gegen 0,659.** Vierzehn wenig tragende eth0-Spalten auf 40 Beispiele kosten zwanzig Punkte. Das Set gehört trotzdem dazu — dass die Kombination bei so wenig Daten *schadet*, ist selbst ein Ergebnis. | **[M]** 0,455 gegen 0,659 |
| **B-ZB** | Tabelle 1 | **alle Runs** | `is_attack` | Was der Betreiber funkseitig sieht. | **[?]** keine Messung — siehe unten |
| **B-ALL** | Tabelle 1 + Tabelle 2 **inkl. `rst`, `p8444`** | **alle Runs** | `is_attack` | Bestmögliches Modell mit allen Rechten. Der Vergleich gegen `B-ZB` beziffert, was der Zugang zum lokalen API-Verkehr bringt. | **[?]** keine Messung — siehe unten |

---

## Was ich für die Betreiber-Sets **nicht** belegen kann

Das ist der Teil, bei dem ich ausdrücklich rate, und das soll so dastehen:

1. **Es gibt keine Merkmalswichtigkeiten für B-ZB und B-ALL.** Ein Einklassenmodell (Isolation Forest) liefert keine, und ich habe keine Ersatzmessung gemacht. Die Spaltenauswahl oben ist für die Betreiber-Sets **aus Plausibilität übernommen**, nicht gemessen.

2. **Es gibt keine Angriffsaufnahmen.** Im `dataset` liegen nur `baselines`, `events` und `generalization`. Ohne Positivklasse lässt sich kein einziges Merkmal danach beurteilen, ob es Angriffe erkennt. Alles, was bisher zum IDS gemessen ist, ist die **Fehlalarmseite**.

3. **Gemessen ist genau zweierlei:**
   - Die Normalklasse muss die Ereignisruns enthalten. Nur auf Baselines trainiert schlägt das Modell bei **59,3 %** aller normalen Sensorereignisse an; mit Ereignisruns in der Normalklasse sind es 3,5 % bei 1,4 % Fehlalarmrate.
   - Der Watchdog schlägt die Modelle deutlich: Maximum der Funkstille über alle 499 Fenster **7,77 s**, Schwelle 30 s, **null** Fehlalarme — gegen 31 Alarme am Tag beim besten Einklassenmodell.

4. **Eine Vermutung, die ich nicht geprüft habe:** für das IDS könnten die config-bestimmten Merkmale (`eth_byterate`, `eth_rst`, `eth_p8444`) zweischneidig sein. Einerseits ist eine Änderung im Verkehrsbild genau das, was eine Anomalie ausmacht. Andererseits ändert sich die Config auch **legitim**, sobald der Betreiber seine App öffnet — und dann würde das Modell alarmieren. Ob das passiert und wie stark, ist offen. Es wäre mit den vorhandenen Daten messbar: auf Config-A-Runs trainieren, auf Config-C-Runs die Alarmrate messen.

5. **Schicht 1 braucht die Merkmalsmatrix gar nicht.** Watchdog, Frame-Counter-Monotonie, Beitrittserkennung und Sicherheitsheader laufen direkt auf `prepared/`. Die Tabellen oben betreffen nur Schicht 2.
