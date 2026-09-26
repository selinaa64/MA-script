# Merkmale: was der Prototyp benutzt, und was aus den Papern dazugehört

Stand 16.09.2026. Alle Zahlen unten sind **gemessen**, nicht geschätzt — Leave-one-run-out über 36 Runs, 499 Fenster, Random Forest, MacroF1 gemittelt über 5 Seeds.

---

## 1. Kurze Antwort auf „soll mein `build_features.py` so aussehen"

**Ja, die Struktur übernehmen. Die Merkmalsliste um genau eine Familie erweitern (Teilfensterprofil), den Rest nicht.**

Die Struktur ist das Wichtigere von beidem:

```
build_windows.py    -> windows.csv           welche Intervalle, welches Label
build_features.py   -> window_features.csv   ALLE Merkmale, BEIDE Kanaele, JEDES Fenster
make_feature_set.py -> features/<ID>/…       Spalten waehlen, Zeilen waehlen, Label setzen
```

Der Punkt ist Stufe B: die Zigbee-Merkmale werden **einmal** berechnet, für alle sechs Sets. Rechnest du sie je Set neu, ist der Vergleich `A-ZB` gegen `B-ZB` wertlos, sobald jemand eines der Skripte anfasst. Das ist der einzige Teil der Architektur, bei dem ich auf „genau so" bestehen würde.

---

## 2. Die Merkmale, die ich benutzt habe (61 Spalten)

Alles aus `prepared/`, alles testbedunabhängig. Keine festen Kurzadressen, keine feste IP, keine PAN-ID, kein entschlüsselter Inhalt.

### Beide Kanäle — je 15 Spalten, Präfix `zb_` bzw. `eth_`

`n` · `bytes` · `rate` · `byterate` · `len_mean` · `len_max` · `iat_mean` · `iat_med` · `iat_max` · `iat_std` · `burst_n` · `burst_size_mean` · `burst_size_max` · `burst_gap_min` · `burst_gap_max`

Block = Paketgruppe mit Lücke ≤ 2 s. Die Blockmerkmale tragen laut K41/K47 die Information auf eth0.

### Nur Zigbee — 20 Spalten

| Präfix | Spalten | Gedanke |
|---|---|---|
| `zbREL_` (6) | `n_sender`, `top_sender_n`, `evsrc_n`, `evsrc_share`, `evsrc_iat_med`, `evsrc_iat_max` | **relativ statt absolut.** „Der Knoten, der das 52-B-Frame geschickt hat" statt `0x748c`. Kurzadressen werden beim Join vergeben und wären beim baugleichen Opfersystem andere. |
| `zbLEN_` (4) | `len43`, `len45`, `len49`, `len52` | Längenhistogramm. Nur in der Variante *mit* Längen. |
| `zbEV_` (10) | `n`, `t1`–`t3`, `d1`, `d2`, `d_min`, `d_max`, `paar_1_5s`, `restore_30s` | **Ereignisrelative Zeitstruktur** der 52-B-Frames. Das ist die Familie, die alles trägt. |
| `zb_` (4) | `share_ack`, `share_cmd`, `share_data`, `sec_frames` | Grundrauschen gegen Nutzlast. |

### Nur eth0 — 7 Spalten zusätzlich

`p443` · `p8444` · `rst` · `syn` · `psh` · `peers` · `top_peer_n`

Gegenstellen über RFC1918 („privat/öffentlich") bestimmt, nicht über `192.168.4.x`. `p8444` nur im Betreiber-Set, weil der Angreifer keinen API-Client beim Opfer voraussetzen darf.

---

## 3. Was mir beim Rechnen aufgefallen ist — vier Dinge

### a) Die zeitliche Struktur ist alles, die Volumina sind nichts

Ohne die zehn `zbEV_`-Spalten: **MacroF1 0,723**. Mit ihnen: **0,900**. Das ist der ganze Unterschied zwischen einem mittelmäßigen und einem guten Ergebnis, und es kostet zehn Spalten.

Warum, sieht man an einer einzigen Spalte. `zbEV_d1` ist der Abstand zwischen dem ersten und zweiten Ereignisframe im Fenster:

| Klasse | Median `d1` | Spanne |
|---|---:|---|
| `window_open` | **1,74 s** | 1,49 – 29,52 |
| `window_close` | **4,69 s** | 0,00 – 32,67 |
| `motion` | **3,82 s** | 2,03 – 3,89 |
| `shock` | **30,01 s** | 0,00 – 33,52 |

Das ist keine Statistik, das ist Physik: 30 s ist die Haltezeit des Erschütterungssensors, 3,8 s das Bewegungsmelderpaar. **Das Modell lernt die Zeitkonstanten des Geräts.** Genau so würde ich es in der Arbeit auch schreiben — es macht das Ergebnis erklärbar und übertragbar statt magisch.

### b) Eine Handregel auf `zbEV_d1` allein schafft schon 0,68

Ich habe das gegengerechnet: `3,5 ≤ d1 ≤ 4,2 → motion`, `d1 ≥ 25 → shock`, `d1 < 2,5 → window_open`, sonst `window_close`. Ergebnis **124 von 182 = 0,681**.

Der Random Forest holt 0,900. Der Unterschied liegt fast vollständig bei **`window_close`**: die Regel trifft dort 6 von 49, das Modell trennt sie sauber. Fenster-auf und Fenster-zu unterscheiden sich nur in der Reihenfolge und Dichte der Frames, nicht in einer einzelnen Zahl.

**Diese Baseline gehört in die Arbeit.** Sie beantwortet vorweg die Frage „braucht es dafür überhaupt ein Modell" mit einer Zahl statt mit einer Behauptung, und sie zeigt, welche Klasse die eigentliche Arbeit ist.

### c) Die wichtigsten Spalten sind alle ereignisrelativ

| Merkmal | Wichtigkeit |
|---|---:|
| `zbEV_d1` | 0,104 |
| `zbEV_d_min` | 0,098 |
| `zbEV_d_max` | 0,075 |
| `zb_share_cmd` | 0,066 |
| `zbREL_evsrc_iat_med` | 0,048 |
| `zb_share_data` | 0,045 |
| `zbLEN_len43` | 0,041 |

Bemerkenswert: `zbREL_evsrc_iat_med` ist die Spalte, die nach dem Entfernen der festen Kurzadressen deren Rolle übernommen hat. Sie misst die Pollrate des meldenden Knotens — 15,01 s beim Bewegungsmelder, 7,49 s beim Kontakt. Das ist eine **Firmwareeigenschaft**, keine Testbedeigenschaft, und damit auf ein baugleiches Opfersystem übertragbar. Der Austausch hat 0,906 → 0,900 gekostet, also praktisch nichts.

### d) Detektion ist gelöst, Klassifikation ist die Aufgabe

Detektion auf Zigbee: **1,000 über alle 36 Runs, mit jeder Merkmalsmenge.** Das 52-Byte-Frame reicht. Die Konsequenz für den Aufbau der Arbeit: Detektion als Schwellwertregel berichten (kein Modell, keine Kreuzvalidierung nötig), und die Modellarbeit ganz auf die Klassifikation legen.

---

## 4. Die 14 Papervorschläge — gemessen, nicht gemutmaßt

Ich habe fünf der Vorschläge eingebaut und einzeln dazugeschaltet, statt sie nur zu diskutieren.

### Zigbee, Klassifikation, 172 Ereignisfenster, 5 Seeds

| Merkmalsmenge | MacroF1 | ± |
|---|---:|---:|
| v1 (Prototyp) | **0,900** | 0,009 |
| + `len_std` (ZPA) | 0,896 | 0,005 |
| + IAT-Histogramm, 9 Bins (Z-IoT) | 0,901 | 0,002 |
| + Richtungsaufteilung | 0,901 | 0,004 |
| + Teilfensterprofil 8 × 5 s (Peek-a-Boo) | 0,889 | 0,006 |
| + Längensequenz, 6 Frames (IoTEvent) | 0,897 | 0,005 |
| v2 (alles zusammen) | 0,894 | 0,005 |

**Auf Zigbee bringt keine der Zusätze etwas.** Alle Unterschiede sind kleiner als die Streuung über die Seeds — das sind ein bis zwei Fenster von 172. Der Grund ist klar: `zbEV_` misst dieselbe Information bereits direkt und in der geeigneteren Form. Ein Histogramm über 40 Frames ist eine schlechtere Darstellung derselben Abstände als `d1, d2, d_min, d_max`.

### eth0, Detektion, 106 Fenster (nur A/C), 5 Seeds

| Merkmalsmenge | MacroF1 | ± |
|---|---:|---:|
| Trivialregel „immer `none`" | 0,384 | — |
| v1 (Prototyp) | 0,364 | 0,019 |
| + `len_std` + IAT-Histogramm | 0,341 | 0,011 |
| + Richtungsaufteilung | 0,234 | 0,012 |
| **+ Teilfensterprofil 8 × 5 s** | **0,504** | 0,009 |
| v2 (alles) | 0,432 | 0,013 |

**Hier ist der eine echte Fund.** Das Teilfensterprofil ist die **erste eth0-Merkmalsmenge, die überhaupt über der Trivialregel liegt** — von 0,364 auf 0,504. Die wichtigsten Spalten sind `ethSW_sw6_bytes` und `ethSW_sw2_bytes`, also *wann im Fenster* die Bytes kommen, nicht wie viele. Das passt exakt zu K47: in Config C trennt die Blockgröße, und die Blöcke liegen ereignisrelativ.

Bei `A-ZB-strikt` (nur A/C, 40 Ereignisfenster) hebt das Teilfensterprofil ebenfalls: 0,629 → 0,750. Das sind allerdings nur 40 Fenster, ich würde darauf nichts bauen, bevor die zweiten A/C-Runs aufgenommen sind.

### Bewertung je Paper

| Paper | Vorschlag | Urteil |
|---|---|---|
| **ZPA** | Längenstatistik inkl. Standardabweichung | **gemessen, bringt nichts** (−0,004). Die Länge ist bei uns diskret: 43/45/49/52. Das Histogramm ist die bessere Darstellung, die Standardabweichung eine schlechtere. |
| **Analyzing Zigbee Traffic** | Richtungsaufteilung, Rahmentypanteile | Rahmentypanteile **drin** (`zb_share_*`, unter den Top 6). Richtungsaufteilung **gemessen, bringt nichts** — bei uns ist die Richtung fast deckungsgleich mit „Koordinator ja/nein", und das steckt schon in `zbREL_top_sender_n`. |
| **ZLeaks** | Periodizität, wiederkehrende Längenmuster | Periodizität **drin und zentral** (`zbREL_evsrc_iat_med` = Pollrate). Längenmuster **gemessen als Sequenz, bringt nichts**. |
| **Z-IoT** | IAT-Histogramm, 300 Bins | Die 300 Bins sind bei ~40 Frames je Fenster **sinnlos** — 260 leere Spalten. Ich habe die Idee mit 9 log-verteilten Bins getestet: ±0,001. **Nicht übernehmen.** |
| **PINGPONG** | Paar-Signaturen fester Länge | Unsere 52-B-Regel **ist** eine PINGPONG-Signatur der Länge 1, mit perfekter Detektion. Das ist die Stelle, an der du das Paper zitieren solltest — als Bestätigung, nicht als Erweiterung. |
| **Ahsan et al.** | Burstsegmentierung | **drin** (`burst_*`, Lücke > 2 s). |
| **IoTAthena** | Signaturen aus Aktivitätssequenzen, Hintergrundverkehr vorher herausfiltern | **Das Filtern ist einen Versuch wert und noch offen.** Nicht als Merkmal, sondern als Vorverarbeitung: Poll und ACK aus dem Fenster nehmen und alle Merkmale auf dem Rest rechnen. Auf eth0 hätte das mehr Aussicht als auf Zigbee. |
| **IoTEvent** | Sequenz signierter Paketlängen | **gemessen, bringt nichts** (−0,003). |
| **Peek-a-Boo** | zeitlich aufgelöstes Profil über das Fenster | **Übernehmen.** Der einzige Zusatz mit Wirkung, und zwar auf eth0: +0,14. |
| **BehavIoT** | Trennung periodisch / ereignisgetrieben, Zustandsmodell | Die Trennung machen wir implizit (`zbEV_*` = ereignisgetrieben, `zbREL_evsrc_iat_*` = periodisch). Ein explizites Zustandsmodell ist für vier Ereignistypen überdimensioniert. |
| **CP-IoT** | Abstand zum Normalprofil; Ursache-Wirkung zwischen Geräten | Der Abstand zum Normalprofil **ist** unsere IDS-Schicht 2 — dort zitieren. Ursache-Wirkung ist bei uns die Kopplung Kontakt → induzierte Erschütterung, bereits in `zbEV_paar_1_5s`. |
| **DÏoT** | GRU über Paketsymbole | **Nicht machen.** 182 Positivbeispiele. Ein rekurrentes Netz darauf wäre im Kolloquium nicht zu verteidigen, und der Random Forest ist ohnehin schon bei 0,90. |
| **Smart Home is No Castle** | zeitaufgelöste Verkehrsprofile | Deckungsgleich mit Peek-a-Boo, **mit übernommen.** |
| **WiFinger** | ereignisspezifische Fingerabdruckdauer | Die Idee — jedes Ereignis hat seine eigene charakteristische Dauer — steckt bei uns in `zbEV_d1` (1,7 / 3,8 / 4,7 / 30,0 s). Eine **explizite** klassenabhängige Fensterlänge würde die einheitliche Fensterdefinition brechen, auf der alle sechs Set-Vergleiche beruhen. **Nicht machen.** |

---

## 5. Was ich konkret ändern würde

**Aufnehmen (+16 Spalten):**

```python
def feat_teilfenster(pref, pk, s, e, k=8):
    """Byte- und Paketprofil ueber k Teilfenster (Peek-a-Boo)."""
    f = {}
    br = (e - s) / k
    for i in range(k):
        a, b = s + i*br, s + (i+1)*br
        sel = [r for r in pk if a <= float(r["frame_time_epoch"]) < b]
        f[f"{pref}sw{i}_n"] = len(sel)
        f[f"{pref}sw{i}_bytes"] = sum(int(r["frame_len"]) for r in sel)
    return f
```

Für **beide** Kanäle rechnen (Stufe B rechnet immer alles), aber in Stufe C nur den eth0-Sets zuschalten. Auf Zigbee schadet es leicht (−0,011), auf eth0 hilft es deutlich (+0,140).

**Offen lassen und später prüfen:** die IoTAthena-Vorverarbeitung (Poll/ACK filtern). Das ist ein Experiment, kein Merkmal — erst nach den zweiten A/C-Runs sinnvoll.

**Nicht aufnehmen:** `len_std`, IAT-Histogramm, Richtungsaufteilung, Längensequenz, GRU, klassenabhängige Fensterlängen.

---

## 6. Zwei Dinge, die vor dem nächsten Modelllauf zu klären sind

1. ~~**`B-LONG/run01` fehlt im Merkmalslauf.**~~ **KORREKTUR 16.09.2026:** Das war mein Fehler. `prepared/zigbee/B-LONG/` und `prepared/eth/B-LONG/` existieren (14 MB bzw. 54 MB) — die Dateien waren nur nicht in meine Arbeitsumgebung übertragen. Nachgeholt: **2658 Fenster statt 499.** Die Messwerte in Abschnitt 4 ändern sich dadurch nicht (Klassifikation nutzt nur Ereignisfenster, `A-ETH` filtert auf A/C und B-LONG ist Config B). Was sich ändert, steht in Kapitel 62 der Anmerkungen — unter anderem, dass die 52-Byte-Regel **nicht** fehlalarmfrei ist.
2. **40 Ereignisfenster in Config A/C.** `A-ETH`, `A-BOTH` und `A-ZB-strikt` stehen alle auf dieser einen kleinen Zahl, und genau dort schwanken die Ergebnisse. Die sechs zweiten A/C-Runs (Skript ist fertig, ~107 min) verdoppeln sie. Das ist momentan der größte Hebel im ganzen Angreiferteil — größer als jede Merkmalsidee aus den Papern.
