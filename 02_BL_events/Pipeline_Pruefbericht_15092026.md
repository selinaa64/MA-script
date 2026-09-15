# Prüfbericht Pipeline-Lauf vom 15.09.2026

Geprüft wurden alle Ausgaben der neun Skripte, jede Stufe einzeln und gegen die
unabhängig mit `capinfos`/`tshark` ermittelten Werte der sechs neuen Runs.

**Gesamtergebnis: kein Fehler. Alle Invarianten halten, alle 12 neuen Kanal-Dateien
stimmen auf Paket und auf 1 ms genau.**

Drei Beobachtungen sind unerwartet und stehen unten unter *Auffälligkeiten*. Keine
davon ist ein Pipeline-Fehler, zwei davon betreffen aber direkt den nächsten Schritt.

## Stufe für Stufe

| Stufe | Geprüft | Ergebnis |
|---|---|---|
| **0** `capture_meta.csv` | 76 Zeilen, keine `source_file`- oder `sha256`-Dublette, `group` 24/50/2, `capinfos_version` und `extracted_at` je ein einziger Wert | OK |
| | Kanal-Invarianten: ETH0 `pcapng`/`ether`/ns, ZIGBEE `pcap`/`wpan-nofcs`/µs, jeweils 38 von 38 | OK |
| | `Dumpcap 4.4.15` und `Linux 6.12.75+rpt-rpi-v8` auf **allen** 38 ETH0-Dateien | OK |
| | Summe `packet_count` = 368 745 = „Pakete eingelesen" aus Stufe 2 | OK |
| **1** `extraction_manifest.csv` | 170 Zeilen aus 4 Läufen, im neuesten 12 | OK |
| | `rows == expected_packets` in **allen 170** Zeilen | OK |
| | `TShark 4.6.6` in allen 170 Zeilen — auch in den Läufen vom 01.09. | OK |
| **2a** `run_index.csv` | 38 Runs, 38 `usable`, Paketzahlen identisch mit `capture_meta.csv` | OK |
| | `valid_from/to_ns` ist exakt die Schnittmenge beider Kanäle, `valid_duration_s` passt dazu, kein leeres Fenster | OK |
| | `loss_total_s` 0,00–7,51 s, Median 2,60 s, 5 Runs ohne Verlust | OK |
| **2b** `prepare_manifest.csv` | 76 Zeilen, `n_eingelesen == packet_count`, Bilanz `geschrieben + vor + nach == eingelesen` überall | OK |
| | `t_rel_s` aller Dateien innerhalb `[0, valid_duration_s]` | OK |
| | 368 745 → 368 254, 491 außerhalb des Fensters | OK |
| | Beschnitt der sechs neuen Runs deckungsgleich mit meiner Nachrechnung aus den pcap-Zeitstempeln (12 von 12) | OK |
| | `n_rueckwaertsschritte` > 0 in 5 Dateien — identisch mit `helper_analysis.py` und `analyze_traffic.py` | OK |
| **3a** `events.csv` / `run_gt.csv` | 186 Zeilen = 182 Sensorereignisse + 4 Kontextmarker, 38 Runs | OK |
| | 49 `window_open`, 49 `window_close`, 44 `motion`, 40 `shock` — Summen je Condition gehen auf | OK |
| | **`n_outside_window = 0` in allen 38 Runs** — kein Label fällt durch den Fensterbeschnitt heraus | OK |
| **3b** `api_events.csv` | 283 Zeilen = 276 `sensor_report` + 4 `system_message` + 3 `unknown` | OK |
| | `in_valid_window = True` in **allen 283** Zeilen | OK |
| | Die 8 Conditions ohne API-Client (`B-A`, `B-C`, `E-*-A`, `E-*-C`) haben **null** Zeilen | OK |
| **3c** `eval_events.csv` | 276 Zeilen, Klassen `window_open` 39, `window_close` 39, `motion` 34, `shock_standalone` 60, `shock_from_open` 68, `shock_from_close` 36 | OK |
| | Differenz zu den Labels ist überall genau 10 = die je zwei A/C-Runs des Typs | OK |
| | `event_role`: 112 `single`, 82 `onset`, 82 `restore` — onset und restore paarweise gleich | OK |
| **3d** `busy_intervals.csv` | 282 = 276 `sensor_report` + **6 `no_api_reference`** | OK |
| | Die 6 sind exakt `E-W-A`, `E-W-C`, `E-M-A`, `E-M-C`, `E-S-A`, `E-S-C` — je ein Intervall über den ganzen Run | OK |
| **4a** `traffic_volume.csv` | 76 Zeilen, `check_extract_delta` und `check_cut_delta` **überall 0**, keine `note` gesetzt | OK |
| | Byteraten der neuen Runs stimmen mit meinen Einzelanalysen | OK |
| | Zigbee-Verlust: 35 Frames, 16 betroffene Runs, größte Einzellücke 2 | OK |
| **4b** `zahlen.tex` | 47 Makros, `\NRuns` 38 | OK |

## Die wichtigsten Kennzahlen für die Merkmalsbildung

| Größe | Wert | Bedeutung für `build_features.py` |
|---|---|---|
| **ETH0-Byterate je Config** | A 76–113 · **C 252–280** · B 451–646 · D 605–776 B/s | Drei klar getrennte Bänder. Ein Volumenmerkmal auf eth0 trennt vor allem die **Config**, nicht das Ereignis. Bei gemischten Configs im Trainingssatz ist das ein Confounder. |
| **Zigbee-Paketrate je Typ** | Baseline 0,61–0,73 · Bewegung 0,82–0,88 · Erschütterung 1,00–1,22 · Fenster 1,05–1,10 /s | Zigbee trennt Baseline von Ereignisrun sauber, die drei Ereignistypen aber nur teilweise (S und W überlappen). |
| **Längste Funkstille** | ETH0 9,63–9,99 s · Zigbee 7,51–7,77 s (eine Ausnahme, s. u.) | Sehr enge Deckelung. Ein Fenster ab rund 12 s enthält garantiert Verkehr auf beiden Kanälen — die Untergrenze des Fensterbands ist damit datenseitig bestätigt. |
| **Mittlere Paketgröße ETH0** | A 128 B · C 174–178 B · B/D 250–254 B | Ebenfalls config-getrieben, nicht ereignisgetrieben. |
| **Gesamtzeit im Gültigkeitsfenster** | 34,1 h | |
| **Davon frei (nicht gesperrt)** | 27,8 h = 81 % | Quelle für Negativbeispiele |
| **Freie Zeit in Ereignisruns** | **1,06 h von 7,40 h = 14 %** | Ereignisruns liefern fast keine Negativbeispiele. |
| **Freie Zeit aus `B-LONG` allein** | **24,0 h von 27,8 h = 86 %** | Siehe Auffälligkeit 1 — der wichtigste Punkt. |
| **Label-Treue** | `n_outside_window = 0`, `in_valid_window` 283/283 | Kein Ereignis und keine Meldung geht beim Fensterbeschnitt verloren. Die Ground Truth ist vollständig. |
| **Verlust an gemeinsamer Dauer** | 0,00–7,51 s je Run, Median 2,60 s | Vernachlässigbar gegenüber Fenstern von 12–35 s, aber bei der Fensterbildung an den Rändern zu beachten. |

## Auffälligkeiten

### 1. Die Negativbeispiele hängen fast vollständig an einer einzigen Aufnahme

Von 27,8 h freier Zeit stammen **24,0 h aus `B-LONG/run01`** — einem einzigen Run. Der Rest verteilt sich so:

| Config | Fenster gesamt | frei | Anteil |
|---|---:|---:|---:|
| A | 1,29 h | 0,49 h | 38 % |
| B (ohne B-LONG) | 5,05 h | 1,74 h | 34 % |
| C | 1,10 h | 0,25 h | 23 % |
| D | 2,18 h | 0,81 h | 37 % |
| **B-LONG** | 24,00 h | **24,00 h** | 100 % |

Ohne `B-LONG` bleiben nur **3,8 h** freie Zeit übrig, davon in Config C ganze **15 Minuten**.

**Das ist ein doppelter Confounder.** Werden Negativfenster gleichverteilt aus der freien Zeit gezogen, stammen rund 86 % davon aus einer einzigen Aufnahme, und zwar in Config B. Die Positivbeispiele kommen dagegen aus allen vier Configs. Ein Modell kann dann „Negativ" lernen, indem es `B-LONG` wiedererkennt — an der Byterate, an der Tageszeit, an der Gegenstellenverteilung — statt das Ereignis zu erkennen.

Dazu kommt: `B-LONG` war als Aufnahme für die **Fehlalarmrate** vorgesehen (offener Punkt 169). Dieselbe Aufnahme kann nicht gleichzeitig Trainingsquelle für Negative und ungesehener Testsatz sein.

Mögliche Auswege, in der Reihenfolge, wie ich sie sehen würde:

1. **Zahl der Negativfenster je Run deckeln**, damit kein Run die Klasse dominiert.
2. **Nach Config schichten**, damit die Verteilung der Configs in Positiv- und Negativklasse gleich ist.
3. **Eine zweite lange Baseline aufnehmen**, möglichst in Config A. Kostet nur Wartezeit und löst beide Probleme gleichzeitig — das ist der Grund, warum ich sie heute schon vorgeschlagen hatte.

Was auch immer gewählt wird: es gehört ins `manifest.json` der Feature-Version.

### 2. Sieben Ereignisruns sind zu 100 Prozent gesperrt

| Run | Grund |
|---|---|
| `E-W-A/run01`, `E-W-C/run01`, `E-M-A/run01`, `E-M-C/run01`, `E-S-A/run01`, `E-S-C/run01` | kein API-Client, deshalb `no_api_reference` über den ganzen Run |
| `E-S-B/run01` | 10 Meldungen à 210 s Sperre überdecken das 480-s-Fenster vollständig |

Für die **Positivbeispiele** ist das kein Problem — die Labels sind vorhanden und liegen alle im Gültigkeitsfenster. Es heißt nur, dass aus diesen Runs **keine Negativfenster** gezogen werden dürfen, und genau das setzt die Sperrlogik korrekt um.

Der Fall `E-S-B/run01` ist der interessantere: bei 60-s-Abständen und 210 s Sperre je Meldung bleibt in einem Erschütterungsrun grundsätzlich nichts frei. Bei den neuen Runs mit gespreizten Pausen sind es immerhin 4–8 % (`run03` 3,8 %, `run04` 6,4 %).

### 3. Eine Zigbee-Funkstille von 9,58 s — ohne erkennbaren Frameverlust

Die längste Zigbee-Stille liegt in 37 von 38 Runs zwischen 7,51 und 7,77 s. **`E-S-B/run02` fällt mit 9,577 s heraus.**

Der naheliegende Verdacht wäre ein verlorener Frame. Er trifft nicht zu: `E-S-B/run02` hat in `traffic_volume.csv` **`loss_frames = 0`**, also keine einzige Lücke im NWK-Frame-Counter. Die Stille ist demnach echt und kein Aufzeichnungsartefakt.

Relevanz: die Aussage „die längste Funkstille ist gedeckelt" wird in der Arbeit als Argument für die Untergrenze der Fenstergröße verwendet. Sie stimmt weiterhin, aber der Deckel liegt bei **9,6 s und nicht bei 7,8 s**. Bei einer Fensteruntergrenze von 12 s ändert das nichts an der Entscheidung — die Zahl im Text sollte aber die richtige sein.

## Kleinere Punkte, kein Handlungsbedarf

- **`extraction_manifest.csv` ist ein Protokoll, keine Tabelle.** 170 Zeilen für 76 Dateien, 63 Dateien haben mehrere Einträge, eine bis zu drei. Das ist so gewollt und dokumentiert. Nur: wer später auf `(condition, run, channel)` joint, bekommt Dubletten. Aktuell liest kein Skript diese Datei.
- **Drei unbekannte Dienstkennungen** in `api_events.csv`, zwei in `B-LONG/run01`, eine in `B-SESSION/run01`. Sie sind als `kind = unknown` erhalten und nicht verworfen — genau richtig. Die Kennung `DA25297D-…` aus `B-SESSION/run01` ist der App-Client-Datensatz, der als offener Punkt schon geklärt wurde.
- **`capture_os` und `capture_application` sind bei allen 38 Zigbee-Dateien leer.** Kein Fehler: einfaches pcap hat keinen Optionsblock, in dem diese Angaben stehen könnten.
- **`snaplen` ist bei ETH0 `(not set)`.** Ebenfalls korrekt — pcapng führt keinen Snaplen im Dateikopf, die 262 144 stehen im Interface Description Block.

## Was vor `build_features.py` entschieden sein muss

1. **Woher kommen die Negativbeispiele**, und wie wird verhindert, dass `B-LONG` die Klasse dominiert. Siehe Auffälligkeit 1.
2. **Wird `B-LONG` als Trainingsquelle oder als Fehlalarm-Testsatz verwendet?** Beides gleichzeitig geht nicht.
3. **Wie werden die Configs behandelt** — als Merkmal, als Schichtungsvariable oder als etwas, das aus den Merkmalen herausgehalten wird. Die Byterate trennt die Configs deutlich schärfer als die Ereignisse.
4. **Verankerung und Länge der Fenster** stehen bereits in Abschnitt `sec:fensterrandbedingungen`: Anker statt Label, mindestens 34 s, keine reinen Zählmerkmale auf eth0.
5. **Der GEN-Run wird ab hier ausgeschlossen** und im `manifest.json` als Holdout vermerkt.
