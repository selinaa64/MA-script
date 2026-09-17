# Anmerkungen zum IDS-Projekt (Bosch Smart Home Testbed)

**Stand:** 22.08.2026 · **Pflege:** laufend aktualisiert, Änderungsprotokoll am Ende.

Dieses Dokument sammelt alle Prüfergebnisse, Messbefunde, offenen Punkte und
korrigierten Aussagen aus der Verifikation der Extraktions- und IDS-Pipeline.
Es ist als Nachschlagewerk beim Schreiben der Methodik gedacht — jede Zahl
darin ist aus den Aufnahmen nachgerechnet, nicht geschätzt.

**Zuverlässigkeitshinweis:** Für die Schritte 3, 4B und 5 liegen alle
Prüfzahlen im Detail vor. Für die Schritte 1, 2A und 2B sind Spaltensätze,
gefundene Fehler und Korrekturen dokumentiert, aber nicht jede einzelne
Verifikationszahl. Was dort zitiert werden soll, vorher neu nachrechnen.

---

## 1. Testbed-Eckdaten

| Komponente | Kennung |
|---|---|
| Bosch Smart Home Controller (SHC) | `192.168.4.25` / `64:da:a0:41:89:d0` |
| Messhost (Raspberry Pi) | `192.168.4.1` / `e4:5f:01:8e:40:2b` |
| Capture-Segment | Punkt-zu-Punkt, nur 2 reale MACs / 2 LAN-IPs beobachtet |
| Zigbee PAN | `0x3dda` |
| Koordinator | `0x0000` (Silicon Labs `f0:82:c0:ff:fe:25:21:17`) |
| Knoten `0x748c` | `18:fc:26:00:00:0e:1c:50` — ShutterContact + VibrationSensor |
| Knoten `0x7995` | `00:0d:6f:00:13:66:cb:e4` — LatestMotion |

**Zigbee-Netzwerkschlüssel:** liegt in `E-M-C/run01/zigbee_ebtschluesselt.json`,
installiert unter `/root/.config/wireshark/zigbee_pc_keys`.
→ **Nur für Ground Truth verwenden, niemals als Feature. Den Schlüsselwert
nicht in die Arbeit drucken** — er identifiziert das Testbed eindeutig.

---

## 2. Status der Pipeline

| Schritt | Artefakt | Status | Geprüft an |
|---|---|---|---|
| 1 | `zigbee_frames.csv`, `eth_packets.csv` | abgeschlossen | E-W-B run01, A3-PILOT |
| 2A | `zigbee_enriched.csv` | abgeschlossen | E-W-B run01, A3-PILOT |
| 2B | `zigbee_event_candidates.csv`, `zigbee_event_features.csv` | abgeschlossen | E-W-B run01, A3-PILOT |
| 3 | `eth8444_streams.csv` | abgeschlossen | E-W-B run01, A3-PILOT |
| 4B | `eth8444_features.csv` | abgeschlossen | E-W-B run01, A3-PILOT |
| 5 | `crosslayer_events.csv`, `crosslayer_alignment.csv`, `crosslayer_eth_unmatched.csv` | abgeschlossen | E-W-B run01, A3-PILOT |
| 6 | `labeled_events.csv`, `ground_truth_unmatched_*.csv` | **abgeschlossen** | E-W-B run01, A3-PILOT |
| 7 | `ml_feature_manifest.csv`, `ML_dataset_v4/` | abgeschlossen | E-W-B run01, A3-PILOT |
| 8 | Event-Classifier (Smoke-Test) | **durchgeführt, transferiert nicht** | E-W-B run01 → A3-PILOT |

### Finale Spaltensätze

**`zigbee_frames.csv`**
`timestamp, frame_number, frame_len, wpan_seq, wpan_src16, wpan_dst16,
wpan_dst_pan, frame_type, frame_pending, wpan_cmd, wpan_fcs_ok, zbee_nwk_src,
zbee_nwk_dst, frame_counter`

**`eth_packets.csv`**
`timestamp, frame_number, frame_len, eth_src, eth_dst, ip_src, ip_dst,
protocols, tcp_stream, tcp_srcport, tcp_dstport, tcp_len, tcp_flags,
tcp_retransmission, udp_srcport, udp_dstport, direction`

**`zigbee_enriched.csv`** ergänzt
`is_ack, is_poll, ack_match_frame_number, ack_match_src16, ack_match_dst16,
ack_match_wpan_cmd, ack_match_delta_s, pending_poll_node, event_candidate_node,
is_event_candidate_52, is_probable_retransmission`

**`zigbee_event_features.csv`** — 47 Spalten pro Anker, u. a.
`dt_to_prev_52B_s`, `dt_to_next_52B_s`, Längenbins (`len_3_count` …
`len_52_count`), Poll-IAT-Statistiken, `frame_iat_min_no_ack_s`,
`node_iat_min_no_ack_s`, `retransmission_count`, `bad_fcs_count`,
`non_poll_mac_command_count`, `counter_backward_count_node`

---

## 3. Messbefunde (Referenzwerte)

### 3.1 Long-Poll über TCP/8444

| Größe | Wert |
|---|---|
| Zykluslänge | 31,309 s |
| Verbindung offen | 31,153 s |
| Lücke zwischen Zyklen | 0,156 s |
| Kanal offen | 99,5 % der Zeit |
| Server-Datensequenz (regulär) | `90;1448;1448;1240;561;169;6;45;597;SIG;31` |

**TLS-Längenseitenkanal:** `resp_bytes = 1,002 × json_len + 5792,1`, r = 1,0000
über 3321 Zyklen.

### 3.2 Signaturtabelle (Paket direkt nach dem 597-B-Marker)

| Länge | Delta zum Leerzyklus | Bedeutung |
|---|---|---|
| 159 | 0 | leer (kein Ereignis) |
| 171 | 12 | Subscription-Setup |
| 221 | — | Fehlerantwort |
| 376 | 217 | ShutterContact OPEN (Fenster_Auf) |
| 378 | 219 | ShutterContact CLOSED (Fenster_Zu) |
| 409 | — | LatestMotion |
| 426 | 267 | NO_VIBRATION (Erschütterung_Aus) |
| 432 | 273 | VIBRATION_DETECTED (Erschütterung_An) |
| 596/604/748/612/922 | — | Systemnachrichten |

### 3.3 Zigbee: Framelänge ↔ Semantik (nahezu bijektiv)

| Länge | Bedeutung |
|---|---|
| 3 B | MAC-Ack |
| 10 B | MAC Data Request / Poll |
| 43 B | APS-Ack (97 %) |
| 45 B | Link Status |
| 46 B | Poll Control Check-in |
| 48 B | ZCL Default Response |
| 49 B | Route Request (96 %) |
| 50 B | Power Config Report |
| 51 B | IAS Report Attributes |
| 52 B | IAS Zone Status Change ← **Ereignisanker** |

**Die Länge allein reicht nicht — der Schlüssel ist (Länge, `wpan_dst16`).**
Im neuen E-W-B-Run: 49 B kommt 60 × als Broadcast `0x0000 → 0xffff`
(Route Request) und **1 × als Unicast `0x0000 → 0x7995`** vor. Der Unicast
wird korrekt MAC-beackt, der Broadcast nie. Ebenso ist 48 B beidseitig
(2 × abwärts an `0x7995`, 1 × aufwärts) und 43 B ebenfalls
(26 × abwärts, 3 × aufwärts). Regeln, die nur auf `frame_len` prüfen, sind
deshalb angreifbar; Richtung mitführen.

**IAS-Zone-Statusbits:** bit0 alarm_1 (Kontakt offen / Bewegung),
bit1 alarm_2 (Vibration), bit4 supervision, bit5 restore.
Beobachtet: `0x0030/0x0031/0x0032/0x0033` (0x748c), `0x0020/0x0021` (0x7995).

### 3.4 Periodische Grundmuster

| Signal | Periode | SD |
|---|---|---|
| ETH0 Keepalive `139.15.9.199` | 10,001 s | 0,000 s |
| App-Kanal `3.75.46.97` (App geschlossen) | 90,024 s | — |
| NTP `185.51.192.61` | 2048,25 s | — |
| Zigbee Route Request | 61,175 s | 0,003 s |
| Zigbee Link Status | 15,949 s | — |
| Poll Control Check-in | 540,28 s | — |
| IAS Supervision | 7201,34 s (exakt 2,000 h) | 0,023 s |

### 3.5 Ereignisdynamik

- **Kontakt → Vibration — Öffnen und Schließen sind trennbar (26.08.2026):**
  nach `Fenster_Auf` **1,549 – 2,123 s** (n = 15, Mittel 1,851), nach
  `Fenster_Zu` **2,250 – 2,468 s** (n = 7, Mittel 2,346). Die beiden
  Bereiche **überlappen nicht** — der Schließstoß hat systematisch
  ~0,5 s längere Latenz. Daraus folgt der Zu→Aus-Bereich
  30,01 + [2,250; 2,468] = **[32,26; 32,48] s**.
  Ältere, nicht getrennte Messung: 1,32 – 2,64 s (Neuaufnahme 24.08.: Öffnen→An
  1,631 – 1,880 s, Schließen→An 2,248 / 2,458 s)
- **Auto-Restore (Vibration aus):** **30,006 s ab der zuletzt gemeldeten
  Vibration** — gemessen auf der Zigbee-Uhr (An-Anker → Aus-Anker):
  30,006 / 30,005 / 30,006 s, Streuung 1 ms. Das ist der maßgebliche Wert.
  Auf der API-Uhr erscheint dieselbe Größe als 30,054 / 30,050 / 30,051 s;
  die ~45 ms Differenz sind Zustelllatenz, kein Sensorverhalten.
  Im 4-Nachrichten-Regime erscheint der Restore als Zu→Aus = 32,36 – 32,43 s
  (Zigbee), weil das Schließen eine neue, stumme (zustandsgleiche) Vibration
  auslöst und den Timer neu startet; Schließen→Vibration = 2,29 / 2,47 s.
  Ältere Messungen: E-W-B 29,997 – 30,012 s (n=8) An→Aus — konsistent.
  run02 (Zigbee-Uhr, n=6 Paare): 30,0088 / 30,0100 / 30,0107 / 30,0145 /
  30,0152 / 30,0201 s, Mittel **30,013 s**. Über beide Läufe also
  30,005 – 30,020 s; die Konstante ist auf ±8 ms (0,03 %) stabil. Für die
  Regimegrenze genügt das, weil das δ-Unschärfeband (±0,7 s) zwei
  Größenordnungen breiter ist.
- **Fast-Poll:** nach einem Ereignis fällt die Poll-IAT des betroffenen Knotens
  von 7,501 s / 15,022 s auf ~0,50 s, der unbetroffene Knoten bleibt unverändert.
- **Nachrichtenregime — Regel korrigiert (E-W-B run02, 25.08.2026).**
  Die frühere Formulierung („Schließen **vor** Öffnungs-Vibration + 30,0 s →
  4 Nachrichten") ist **falsch** und wurde von run02 Trial 2 widerlegt (dort
  lag das Schließen 1,91 s **vor** dem fälligen Restore und es kamen trotzdem
  6 Nachrichten). Maßgeblich ist nicht der Kontakt, sondern der **Schließ-Stoß**:

  > Der Vibrationssensor meldet `NO_VIBRATION` exakt 30,01 s nach der zuletzt
  > gemeldeten Vibration und meldet `VIBRATION_DETECTED` nur bei echtem
  > Zustandswechsel. Trifft der Schließ-Stoß (Zu + 1,7 – 2,4 s) **vor** dem
  > fälligen Restore ein, ist der Sensor noch in `VIBRATION`: keine neue
  > Meldung, der Timer wird stumm neu gestartet → **4 Nachrichten**, `Aus`
  > erscheint bei Zu + 32,3 – 32,4 s. Trifft er **danach** ein →
  > `Aus` (Öffnung), `An` (Schließen), `Aus` → **6 Nachrichten**.

  In Hold-Zeit ausgedrückt (ereignisbasiert, `SC:OPEN`→`SC:CLOSED` auf der
  Zigbee-Uhr):

  > 6 Nachrichten ⟺ `hold_event > 30,01 s + (δ_auf − δ_zu)`

  mit δ = Kontakt→Vibration ∈ [1,72; 2,41] s. Die Grenze liegt damit bei
  **30,0 s ± 0,7 s** — nicht bei 31,7 – 32,3 s. Belege: run01 Trial 3
  (29,36 s → 4), run02 Trial 2 (29,97 s → 6, Grenze rechnerisch 29,56 s),
  run02 Trial 1 (19,73 s → 4), Trial 5 (6,37 s → 4), Trials 3/4
  (44,29 / 122,52 s → 6), alle Altaufnahmen (33 – 53 s → 6).

  **Konsequenz für die Aufnahmematrix:** der 28-s-Hold liegt exakt auf der
  Bifurkation. Ist-Holds fallen 1,5 – 4 s über Plan aus, also 29,4 – 30,0 s
  — mitten im ±0,7-s-Unschärfeband. Der 28-s-Trial kippt von Lauf zu Lauf.
  Das ist **kein Fehler** und beschädigt die Labels nicht (gelabelt werden
  Ereignisse, nicht Trials); es macht nur `expected_events` aus dem Sollplan
  unbrauchbar (siehe Punkt 39).

  **Für die Arbeit verwertbar:** eine diskrete Bifurkation des beobachtbaren
  Musters (4 vs. 6 Signaturstreams) bei einer Hold-Zeit von ≈ 30 s, allein
  verursacht durch den internen 30-s-Restore-Timer des Sensors — sichtbar
  ausschließlich aus verschlüsselten Metadaten.
- **Fünfte Ausprägung (run02 Trial 2):** `Auf → An → Zu → Aus → An → Aus`.
  Unterscheidet sich von der Standard-6er-Folge `Auf → An → Aus → Zu → An → Aus`
  dadurch, dass der Öffnungs-Restore **nach** dem Schließkontakt liegt. Tritt
  im schmalen Fenster `30,01 − δ_zu < hold_event < 30,01 + δ_auf` auf.
- **Vierte, ungeplante Ausprägung (Neuaufnahme, Trial 5):** Auf **ohne**
  Erschütterungsmeldung → Auf … Zu → An → Aus. Tritt auf, wenn das Öffnen zu
  sanft für den Vibrationssensor ist. Muster ist real, kein Messfehler
  (drei leere Long-Poll-Zyklen während des Holds).

### 3.6 Cross-Layer

- **Paarung:** 100 % für `0x748c`; Median 0,022 s, p95 0,552 s, max 1,251 s.
  13 ungepaarte Anker über alle Runs = ausnahmslos `Bewegung_Aus`.
- **Uhrendrift zwischen Zigbee- und ETH-Capture:**

  | Run | Skew | SE | 95 %-KI | Fit-Punkte |
  |---|---|---|---|---|
  | E-W-B_run01 | −150,92 ppm | 4,96 ppm | [−160,6; −141,2] | 25 |
  | A3-PILOT_run01 | −169,86 ppm | 6,95 ppm | [−183,5; −156,2] | 6 |

  Die Intervalle überlappen **nicht**. Der Skew ist also keine feste Konstante
  der Aufnahmekette (siehe §7, korrigierte Aussage). Wahrscheinlichste Ursache:
  eth0-Uhr NTP-diszipliniert, Zigbee-Sniffer frei laufend.

  Akkumulierte Drift: 10 min → 0,09 s · 1 h → 0,54 s · 24 h → 13,0 s · 7 d → 91,3 s.

- **Long-Poll-Readiness:** der SHC stellt auf einem frisch geöffneten Stream
  **nicht vor `stream_start + 1,149 s`** zu. Ereignisse davor werden gepuffert
  und exakt zu diesem Zeitpunkt ausgeliefert.

  | Run | Stream | Anker nach Streambeginn | Residuum | Summe C |
  |---|---|---|---|---|
  | A3 | 14 | 0,964829 s | +0,183577 s | **1,148407** |
  | E-W-B | 15 | 0,630930 s | +0,518612 s | **1,149542** |
  | A3 | 22 | 0,967874 s | +0,183099 s | **1,150973** |

  Über beide Runs: **0 von 35** gepaarten Ereignissen unterschreiten 1,148 s;
  3 liegen im Band [1,148; 1,155]; der nächsthöhere Wert ist 1,196538 s.
  Die 31 nicht gedeckelten Paare haben ein Residuum mit |median| = 2,19 ms.

  Vermuteter Mechanismus (nicht bewiesen): TCP- und TLS-Handshake plus
  Subscription-Setup müssen durch sein, bevor der 597-Marker rausgeht.

  **Wichtig:** `eth_signature_since_stream_start_s` ist eine rein ETH-interne
  Differenz und damit **unabhängig vom Uhrenmodell** — die 1,149 s sind eine
  direkt beobachtete Größe, keine aus der Kalibrierung abgeleitete.

---

## 4. Verifizierte Regeln und Definitionen

### 4.1 Signaturbestimmung (Schritt 3)

1. Signatur = Server-Datenpaket **direkt nach dem 597-B-Marker**
   (nicht Index −2 — Stream 20 in E-W-B zeigt eine zu 2896 verschmolzene
   Sequenz, bei der ein fester Index scheitern würde)
2. Ist dieses Paket zugleich das letzte und > 31 → **minus 31**, Stream als
   `abnormal_termination` markieren (`signature_method = after_597_minus_31_fin`)
3. Kein 597 im Stream → `end_incomplete`, keine Signatur
4. `signature_delta` = Signatur minus Modalwert der Leerzyklen des Runs (159)

**Wichtig:** RST ist die *normale* Terminierung. 33 von 34 E-W-B-Streams enden
mit Client-RST nach dem 31-B-close_notify. RST allein ist **kein** Alarmkriterium.

### 4.2 Empty-Baseline (Schritt 4B)

Pro Run zu bestimmen, **ohne trunkierte Streams**.
E-W-B: 31,156448 s / 36 Pakete · A3: 31,152339 s / 38 Pakete.
Die Paketzahl unterscheidet sich zwischen den Runs — deshalb pro Run, nicht global.

### 4.3 Verwendbarkeit (Schritt 4B)

```
usable_for_ids = not start_truncated
                 and not end_incomplete
                 and signature_ts vorhanden
```
`abnormal_termination` wird **nicht** ausgeschlossen — solche Streams sind die
Anomalie und müssen im IDS-Pfad erhalten bleiben.
Für `usable_for_event_classifier` werden sie ausgeschlossen.

### 4.4 Cross-Layer-Alignment (Schritt 5)

- Modell `robust_affine_ransac_ols`: `t_aligned = a + (1+b)·t_raw`,
  robust geschätzt, Inlier-Toleranz 0,05 s
- **Abnormale ETH-Streams gehen nicht in den Fit ein** — die Referenz, gegen
  die detektiert wird, darf nicht vom zu detektierenden Ereignis mitbestimmt
  werden
- Paarungsfenster **[−0,15 s; +1,40 s]**. Obergrenze über dem gemessenen Maximum
  von 1,251 s, aber unter dem minimalen Ereignisabstand von 1,72 s — sonst
  greift ein Anker mit fehlender Antwort die Antwort des *nächsten* Ereignisses
  und wird fälschlich als NORMAL gewertet
- `min_eth_signature_abs_delta = 100` schließt Leerzyklen (Δ 0) und
  Subscription (Δ 12) als Kandidaten aus
- `clock_offset_at_reference_s` ist **kein** gemessener Verarbeitungsdelay —
  Uhrenoffset und mittlere SHC-Latenz sind darin untrennbar. Berichtbar ist die
  Jitterbreite, nicht „die Latenz beträgt X ms". Deshalb heißt die Spalte
  `crosslayer_residual_s` und nicht `delay`.

### 4.5 Anomalie-Diskriminatoren (aus A3-PILOT)

| Indikator | Normal | A3 Stream 15 |
|---|---|---|
| `server_non31_after_client_fin_count > 0` | 0 von 34 (E-W-B) | 1 von 16 |
| `first_server_after_client_fin_delta_s` | ≤ 1,3 ms | **22,167 s** |
| Inter-Stream-Gap | 0,037 – 0,228 s | **84,075 s** |
| `eth_window_packet_count` | 40 – 129 | **10** |
| `eth_8444_packet_count` (Fenster) | 36 – 110 | **4** |
| `eth_frame_len_max` (Fenster) | 1514 | **663** (= 597 + 66) |

Die letzten drei sind **nicht unabhängig** vom Kanal-Gap: das Post-Fenster
(+7 s) liegt vollständig im Ausfall. Korroborierend, nicht als zweiter Beweis
verwendbar.

---

## 5. Ergebnisse der Abnahmetests

### Schritt 3 — `eth8444_streams.csv`

| | E-W-B | A3-PILOT |
|---|---|---|
| Streams | 34 | 16 |
| kurz (< 31 s) | 28 | 12 |
| `end_incomplete` | 1 | 1 |
| `abnormal_termination` | 0 | 1 (Stream 15) |
| Auf / Zu / An / Aus | 5 / 4 / 9 / 8 | 3 / 2 / 2 / 2 |
| leer / Subscription | 7 / 0 | 5 / 1 |

### Schritt 5 — Cross-Layer

| | E-W-B | A3-PILOT |
|---|---|---|
| Zigbee-Anker | 26 | 12 |
| ETH-Kandidaten | 26 | 9 |
| `matched_regular` | 26 | 8 |
| `matched_abnormal` | 0 | 1 |
| `missing_eth_followup` | 0 | 3 |
| ETH ohne Zigbee | 0 | 0 |
| Fit-Paare / Inlier | 25 / 25 | 8 / 6 |
| Fit-Residuum \|median\| | 2,35 ms | 1,29 ms |

**Negativtest bestanden** (26/26 ohne Fehlalarm), **Positivtest bestanden**
(8/8 NORMAL, 4/4 ALERT, keine Fehlklassifikation).

### Schritt 6 — Ground Truth / Labels

Zwei Prüfrunden. Erste Runde: **ein falsches Gold-Label** in E-W-B
(`evt002`, Signatur 432 = Erschuetterung_An, gelabelt Fenster_Auf). Ursache war
die Vorrangregel `manual_direct` vor `api_longpoll`: der manuelle
`Window_Open`-Eintrag lag wegen Erfassungslatenz 1,235 s hinter dem Anker von
`evt001` und damit näher an `evt002`. Der passende API-Eintrag
(`VIBRATION_DETECTED`, 0,122 s Abstand) wurde dadurch verwaist — sichtbar als
einziger verwaister Ground-Truth-Eintrag **innerhalb** des Aufnahmefensters,
während alle anderen dahinter lagen.

Nach Umstellung auf **API-first** behoben. Zweite Runde:

| | E-W-B | A3-PILOT |
|---|---|---|
| Events | 26 | 12 |
| mit ETH-Signatur | 26 | 9 |
| Label ≠ Signaturklasse | **0** | **0** |
| verwaist API / manual | 4 / 1 (alle nach Capture-Ende) | 0 / 0 |
| trainingsgültig | 26 | 4 |

**Warum manual allein nicht als Matcher taugen kann** (empirisch):
die manuellen Deltas spannen nach der Korrektur −1,235 bis +0,554 s,
also **1,790 s** — mehr als der kleinste Ereignisabstand von 1,72 s.
Die API-Deltas spannen 0,066–0,598 s und sind durchgehend vorzeichenrichtig.

**Unabhängige Bestätigung der Readiness-Schranke durch die API:**
`gt_api_epoch − matched_eth_signature_ts` über 25 E-W-B-Ereignisse ergibt
0,067–0,150 s, Median 0,111 s, σ 0,023 s. `evt007` — das readiness-gedeckelte
mit Residuum +0,5186 s — liegt mit 0,079 s mitten in dieser Verteilung. Der
API-Client hat das Ereignis also tatsächlich 0,52 s verspätet empfangen,
gemessen auf einer **dritten, von Zigbee- und ETH-Capture unabhängigen Uhr**.

**A3, Trial 2 (Ausfallphase):** die drei Anker ohne ETH-Signatur haben Labels
bekommen, und die Sequenz bestätigt sie ohne Signatur:
Auf → An (+1,777 s) → Zu (+15,562 s) → Aus (+32,440 s) — exakt das
4-Nachrichten-Regime mit den gemessenen Gerätekonstanten.

**Die API-Ground-Truth dokumentiert den Angriff selbst.** Nach Nachreichen des
Long-Poll-JSONL hat A3 8 API-Labels — und zwar **exakt die 8 Kontrollereignisse**:

| Phase | Events | mit API | ohne API |
|---|---|---|---|
| `control_pre` | 4 | 4 | 0 |
| `failure` | 4 | **0** | **4** |
| `control_post` | 4 | 4 | 0 |

Beide Unmatched-Dateien sind leer: jeder API- und jeder manuelle Eintrag wurde
verbraucht, keiner verwaist. Dass ausgerechnet die vier Ausfallereignisse keinen
API-Eintrag haben, ist kein Datenmangel — der Client hat sie nie empfangen.
Damit ist der Ausfall unabhängig vom Netzwerk-Capture belegt.

**Dritte unabhängige Bestätigung der Readiness-Schranke.** In A3 haben `evt004`
und `evt012` ein `gt_api_delta_s` von −0,249 s gegenüber −0,064 s bei den
übrigen Vibrationsereignissen. Ihr Abstand zur **ETH-Signatur** beträgt aber
0,0655 bzw. 0,0658 s — identisch zu den anderen. Die zusätzlichen 0,184 s sind
also reine Zustellverzögerung, gemessen auf der Uhr des API-Clients. Dasselbe
Muster wie bei `evt007` in E-W-B. Damit in zwei Runs und an drei Ereignissen
bestätigt.

**Nebenbeobachtung (unerklärt, nicht blockierend):** in A3 ist der Abstand
API-Empfang ↔ ETH-Signatur nach Gerätetyp gespalten — ShutterContact 0,118 s
(σ 4,6 ms), VibrationSensor 0,066 s (σ 0,3 ms), Differenz 52 ms. In E-W-B
existiert diese Spaltung nicht (beide ~0,111 s, σ ~22 ms). Der A3-API-Client
scheint also anders zu protokollieren. Für das Labeling irrelevant
(Toleranz 0,2 s), aber der API-Zeitstempel taugt damit nicht als präzise
Ereigniszeit.

**Trial-5-Trunkierung (E-W-B):** ETH-Capture endet 1786711892,291, Zigbee
1786711913,053 — die beiden Aufnahmen stoppen **20,8 s versetzt**. Die vier
späten API-Einträge und der manuelle Eintrag liegen 9–44 s hinter dem
Zigbee-Ende. Trial 5 ist also am Ende abgeschnitten, kein Fehler. Für
Trial-/Sequenzmetriken darf Trial 5 nicht als vollständig zählen.
Konsequenz für die Aufnahmeanleitung: der geforderte Nachlauf muss sich am
**früher endenden** Capture orientieren (hier ETH).

### Schritt 7 — Feature-Sets und ML-Dataset

Gefundenes Leck: `eth_server_data_len_mean` und `eth_server_data_len_std` sind
algebraische Ableitungen des ausgeschlossenen `eth_server_payload_sum`
(mean = payload_sum / server_data_packet_count, Nenner ≈ 11) und reproduzieren
die Signatur. Behoben. Ausschlussliste jetzt 15 Spalten.

Weiterer Befund: `group_id` war zunächst die Run-ID, wodurch der Trainingssatz
eine einzige Gruppe bildete und LeaveOneGroupOut nur einen Fold ergab. Behoben
durch `trial_group_id = run_id#trialN`.

**Endstand `ML_dataset_v4` (geprüft):**

| Rolle | n | Run |
|---|---|---|
| `train_candidate` | 26 | E-W-B_run01 |
| `holdout_control` | 8 | A3-PILOT_run01 (control_pre/post) |
| `attack_eval` | 4 | A3-PILOT_run01 (failure) |

- 5 Trial-Folds im Training (6/6/6/6/**2** — Trial 5 ist trunkiert)
- keine Überschneidung auf Event-, Trial- oder Run-Ebene
- Leckagetest über die Set-Dateien: sauber
- Setgrößen: zigbee 43 / ohne dt 41 / eth_signature_baseline 1 /
  eth_ablated 33 / crosslayer_with_dt 79 / crosslayer_no_dt 77 / ids 20 /
  readiness_diagnostic 1

**Zwei Nutzungsregeln, die aus der Struktur folgen:**

1. **`ml_master.csv` darf nie direkt in ein Modell.** Der Master enthält
   bewusst auch die 12 ausgeschlossenen Signaturspalten (u. a.
   `eth_signature_len`); ein Training darauf ergibt trivial 100 %. Die
   Set-Dateien sind das sichere Interface — sie stimmen exakt mit dem Manifest
   überein.
2. **In `attack_eval` nicht imputieren.** Drei der vier Zeilen haben 66 von 68
   ETH-Features leer, weil es keinen gepaarten Stream gibt. Genau diese
   Fehlstellen **sind** die Anomalie. Auffüllen zerstört das Signal; die
   Fehlstellen gehören in die Regelebene, nicht in einen Imputer.

**Vorfestlegungen für den Modellvergleich** (vor dem ersten Blick auf den
Holdout getroffen):

- Modellwahl **vorab** festlegen (RandomForest), die übrigen Verfahren nur in
  der Kreuzvalidierung vergleichen. Vier Modelle gegen 8 Holdout-Events
  auszuwählen verbrennt den Holdout.
- Skalierung für LR/SVM **innerhalb** des CV-Folds fitten, nicht auf dem
  gesamten Trainingssatz.
- Konfusionsmatrix über die **gepoolten Out-of-Fold-Vorhersagen**, nicht als
  Mittelwert der Fold-Genauigkeiten (Fold 5 hat nur 2 Events und 2 Klassen).
- Für alle Feature-Sets **dieselben Folds**, sonst ist die dt-Ablationsdifferenz
  von der Split-Varianz überlagert.
- `eth_signature_baseline` ist eine Nachschlagetabelle (376→Auf 5, 378→Zu 4,
  426→Aus 8, 432→An 9, perfekte Diagonale). Als Messung berichten, nicht als
  Klassifikator-Score.
- Der Holdout unterscheidet sich in **zwei** Dingen gleichzeitig: Hold-Zeit
  (15 s gegen 37 s) und Nachrichtenregime (4 gegen 6). Ein schlechtes Ergebnis
  trennt „generalisiert nicht" nicht von „anderes Regime".
- Auf `attack_eval` **keine Klassifikationsgenauigkeit** rechnen — zwei der vier
  Labels sind `derived_sequence`.

### Schritt 8 — Event-Classifier Smoke-Test

Methodisch sauber: identische Folds über alle Sets, Preprocessing im Fold,
Holdout ohne Einfluss auf CV und Scaler.

**RandomForest (vorregistriert), CV gegen Holdout:**

| Feature-Set | CV (OOF, 26) | Holdout (8) | Δ |
|---|---|---|---|
| zigbee | 0,962 | 0,750 | −0,212 |
| zigbee_no_event_dt | 0,846 | 0,750 | −0,096 |
| crosslayer_with_dt | 1,000 | 0,500 | −0,500 |
| crosslayer_no_dt | 0,962 | 0,500 | −0,462 |
| eth_ablated | 0,923 | 0,500 | −0,423 |
| signature_baseline | 1,000 | **1,000** | 0 |

**Der Einbruch ist eine einzige Klasse.** Trefferquote je wahrer Klasse über
alle 20 Modell/Set-Kombinationen:

| Klasse | richtig |
|---|---|
| Erschuetterung_An | 41/42 = 0,976 |
| Fenster_Auf | 20/42 = 0,476 |
| Erschuetterung_Aus | 15/42 = 0,357 |
| **Fenster_Zu** | **2/42 = 0,048** |

`Fenster_Zu` wird über alle Modelle nur 3-mal von 167 überhaupt vorhergesagt.
Häufigster Einzelfehler: `Fenster_Zu → Erschuetterung_Aus`, 27-mal.

Ursache ist das Nachrichtenregime. `Erschuetterung_An` liegt in beiden Runs bei
~2 s nach dem Vorgänger und transferiert sauber; `Fenster_Zu` springt von
3–5 s (E-W-B, 6-Nachrichten-Regime) auf 14,5–14,9 s (A3, 4-Nachrichten-Regime)
und fällt komplett aus. Das Modell hat die Zeitstruktur der Session gelernt.

**Wichtigster methodischer Befund: die dt-Ablation entfernt den Confounder
nicht.** `zigbee` und `zigbee_no_event_dt` machen auf dem Holdout *exakt
dieselben zwei Fehler*. Die Fensteraggregate (−3/+7 s) tragen die
Regime-Information implizit weiter. Die Ablation misst also, wie viel
**explizite** Zeitinformation beiträgt — sie belegt nicht, dass das Modell
zeitunabhängig ist. Die einzige belastbare Kontrolle ist sitzungsübergreifende
Validierung, nicht Feature-Ablation.

Cross-Layer ist auf dem Holdout **schlechter** als Zigbee allein (0,500 gegen
0,750), obwohl in der CV besser (1,000 gegen 0,962) — 79 Features auf 26 Zeilen,
klassische Überanpassung. Kein Argument gegen den Ansatz, aber der Beleg, dass
die CV-Zahl bei p ≫ n nichts über Transfer aussagt.

Einschränkung: die Klassenquoten beruhen auf je **zwei tatsächlichen
Ereignissen** pro Klasse. Dass das Muster über alle Modelle identisch auftritt,
macht es glaubwürdig, ersetzt aber keine Stichprobe.

**Folge für die Aufnahmen:** es braucht Runs, in denen `Fenster_Zu` mit
unterschiedlichem `dt_prev` vorkommt — genau das 5 / 15 / 60 s-Design. Der
Smoke-Test liefert diesem Aufnahmeplan eine empirische statt nur einer
methodischen Begründung.

---

### Neuaufnahme E-W-B run01 mit festgelegten Hold-Zeiten (24.08.2026)

Aufgenommen mit `capture_event_final_v3.sh`, Hold-Plan `5 / 15 / 28 / 40 / 120`.

**Formal sauber:**

| Prüfung | Ergebnis |
|---|---|
| `labels.csv` | vollständig: `capture_start`, 5 × `window_open`/`window_close`, `capture_end` |
| `window_trial_qc.csv` | 5/5 Trials OK/OK/OK, Anker-Delta 0,039 – 0,615 s (Toleranz 1,5 s) |
| Nachlauf `zigbee_after_close` | 264 – 851 s, reichlich |
| Roh-52-B-Anker vs. API-Events | 22 = 22, keine Retransmit-Inflation, kein Frameverlust |
| Long-Poll-Zyklus | n = 20 leer terminierte Intervalle, 31,286 – 31,348 s, Median 31,304 s |
| Regime-Vorhersage | 5/15/28 s → 4 Nachrichten, 40 s → 6 Nachrichten, wie vorhergesagt |

**Ist-Hold-Zeiten** (ereignisbasiert, `SC:OPEN` → `SC:CLOSED`):
5,599 / 16,726 / 29,356 / 43,284 / 125,143 s. Der **ereignisbasierte** Wert
ist der richtige Regressor, nicht der labelbasierte — beide unterscheiden sich
um bis zu 1,5 s (Trial 1).

**Ein echter Defekt: Trial 5 hat keine Öffnungs-Erschütterung.**
22 statt 24 nominal erwarteter Events. Beweis, dass es kein verlorenes
Telegramm ist: während des 120-s-Holds liegen bei +31,5 / +62,8 / +94,1 s
**drei aufeinanderfolgende leere Long-Poll-Zyklen**. Ein zugestelltes und
später verlorenes Event hätte einen dieser Zyklen gefüllt. Der Sensor hat also
tatsächlich nicht ausgelöst. Trial 5 ist damit die vierte Ausprägung
(§3.5) und muss beim Feature-Bau als solche markiert werden — sonst
verunreinigt er die `dt_prev`-Statistik von `Fenster_Zu`
(`dt_prev` ≈ 125 s statt ~2 s).

**Zwei Nebenbefunde:**

1. **Trial 1 bestätigt die Readiness-Schranke ein viertes Mal.** `SC:OPEN`
   wurde erst 1,552 s nach dem Label zugestellt, `VS:VIB` weitere 1,251 s
   später. Beides sind Re-Arm-Artefakte: der vorherige Zyklus endete 549,606,
   Zustellung ab 549,606 + 1,149 = 550,755, tatsächlich 550,861. Bestätigt,
   dass **API-Zeitstempel niemals der Anker sein dürfen** — nur Zigbee.
2. **Trial 3 hatte nur 2,57 s Sicherheitsabstand zur Regimegrenze.**
   Öffnungs-Vibration bei +2,165 s, Restore also bei +32,22 s, geschlossen bei
   +29,64 s. Bei 4 s Bedienverzögerung wäre Trial 3 ins 6-Nachrichten-Regime
   gekippt — mit stillschweigend anderem Label-Muster. Für die restlichen Runs:
   28-s-Trials möglichst pünktlich schließen, Überschreitung < 2 s halten, und
   die Ist-Hold-Zeit protokollieren.

**Bewertung: Run behalten.** Er ist technisch fehlerfrei; die 22 Events haben
vollständige Ground Truth. Trial 5 ist kein Aufnahmefehler, sondern ein
realistischer Fall, der in der Arbeit ohnehin vorkommen kann. Wenn ein
sauberer 120-s-Trial im Standardmuster gebraucht wird, reicht ein einzelner
Zusatz-Trial; eine Wiederholung des ganzen Runs ist nicht nötig.

#### Pipelinelauf 2 — Schritt 1/2 `extract_raw` (E-W-B run01, neu)

Geprüft: `zigbee_frames.csv` (988 Zeilen) und `eth_packets.csv` (2448 Zeilen).
Beide stimmen exakt mit `qc.csv` überein (988 / 2448 / 1553 auf 8444).

**Zeitabdeckung**

| | Start rel. `capture_start` | Ende rel. `capture_end` | Dauer |
|---|---|---|---|
| eth0 | +4,436 s | −2,247 s | 904,8 s |
| Zigbee | +5,930 s | −2,440 s | 903,1 s |

Erster Anker liegt bei +50,9 s, letzter bei +678,3 s — beide Aufnahmen
umschließen alle fünf Trials mit großem Rand.
**Deutliche Verbesserung gegenüber dem alten Run:** der Startversatz zwischen
eth0 und Zigbee beträgt jetzt 1,49 s statt 20,8 s.

**Zigbee-Integrität — fehlerfrei**

- 988/988 FCS ok, PAN durchgängig `0x3dda`, `frame_number` lückenlos,
  Zeitstempel monoton.
- Nur bekannte Framelängen: 3 / 10 / 43 / 45 / 46 / 48 / 49 / 51 / 52.
  Länge 50 (Power-Config-Report) fehlt — erwartbar, das ist ein langsamer
  periodischer Report, in 15 min nicht zwingend enthalten.
- **`frame_counter` streng monoton mit Schrittweite 1 bei allen drei Quellen**
  (`0x0000` 1828672→1828818, `0x748c` 46331→46352 bei 22 Frames,
  `0x7995` 109489→109495 bei 7 Frames). Es ging also **kein einziger
  NWK-Frame der beiden Sensoren verloren** — die stärkste verfügbare Aussage
  zur Sniffer-Qualität.
- 22 × 52 B, alle `0x748c` → `0x0000`. `0x7995` liefert keinen Anker — korrekt,
  in E-W-B gibt es keine Bewegung.
- Fast-Poll-Regel bestätigt: `0x748c` Poll-IAT Median 0,506 s (Maximum 7,873 s
  ≈ Grundrhythmus), `0x7995` bleibt bei Median 15,015 s.

**ETH-Integrität — fehlerfrei**

- 1553 Pakete auf 8444, 43 TCP-Streams, 43 verschiedene Client-Quellports.
- Genau 2 Retransmissions in der gesamten Aufnahme, beide Cloud→SHC,
  **keine auf 8444**.
- Kanal offen 99,35 % (Referenz 99,5 %), Lücke zwischen Streams Median
  0,1463 s (Referenz 0,156 s), maximale Zykluslänge 31,340 s.

**Signaturtabelle unverändert** (vorgezogene Schritt-3-Prüfung)

42 × 597-B-Marker, danach: 159 = leer (20×), 376 = Fenster_Auf (5),
378 = Fenster_Zu (5), 426 = Erschütterung_Aus (6), 432 = Erschütterung_An (6).
Deltas 217 / 219 / 267 / 273 identisch zu allen früheren Runs.
**22 Event-Signaturen = 22 Zigbee-Anker = 22 API-Events** — drei unabhängige
Quellen stimmen ohne Rest überein.

Zwei Streams sind wie erwartet nicht verwertbar:
`stream 4` = `start_truncated` (der Long-Poll lief schon vor Aufnahmebeginn,
nur 3 Server-Datenpakete im Capture), `stream 52` = `end_incomplete`
(kein 597er mehr, Aufnahme endete mitten im Zyklus).

**Cross-Layer-Vorschau**

- Naiver OLS über alle 22 Paare: −825 ppm, Residuum 112 ms → unbrauchbar.
- Robust (Theil-Sen, dann OLS auf 17 Inliern):
  **Skew −167,41 ppm, Offset +0,0478 s, σ = 1,74 ms, max |r| = 4,56 ms.**
- Die 5 ausgeschlossenen Paare sind **exakt** die Events mit
  `since_stream_start` = 1,1489 – 1,1535 s. Das sind keine Uhr-Ausreißer,
  sondern durch die Readiness-Schranke verzögerte Zustellungen.
- Minimum `since_stream_start` über alle 22 Events: **1,148877 s**, 0 von 22
  darunter → **fünfte unabhängige Bestätigung der 1,149-s-Schranke**.
- Skew-Vergleich: E-W-B alt −150,9 ppm, A3 −169,9 ppm, E-W-B neu −167,4 ppm.
  Bestätigt erneut: **der Skew ist keine feste Eigenschaft der Aufnahmekette**
  und muss pro Run geschätzt werden.

#### Pipelinelauf 2 — Schritt 3 `prepare_zigbee.py`

Geprüft: `zigbee_enriched.csv` (988 × 25) und `zigbee_event_candidates.csv` (22).
Ergebnis **fehlerfrei**, alle Konsolenzahlen unabhängig nachvollzogen.

**Aufbau korrekt.** Die Rohspalten bleiben unangetastet, es werden nur
`is_ack`, `is_poll`, `ack_match_*`, `pending_poll_node`,
`event_candidate_node`, `is_event_candidate_52`,
`is_probable_retransmission` angehängt. Insbesondere wird `wpan_src16` auf
ACK-Zeilen **nicht** mit dem Zielwert überschrieben — das wäre ein stiller
Fehler bei jeder knotenweisen Aggregation gewesen.

**ACK-Zuordnung 435/435, nachgeprüft:**

- jede ACK trägt dieselbe `wpan_seq` wie ihr Ziel, jedes Ziel liegt **vor**
  der ACK, kein Zielframe wird doppelt zugeordnet;
- kein einziger Fall hat mehr als einen sequenzgleichen Kandidaten im
  20-ms-Fenster — die Zuordnung ist also nicht nur plausibel, sondern
  **eindeutig**;
- `ack_match_delta_s` ist praktisch eine Hardwarekonstante:
  **Median 543 µs, σ = 15 µs, Maximum 847 µs, kein Wert über 1 ms.**
  Taugt als QC-Invariante: jede Zuordnung über ~1 ms ist verdächtig.

**Ackbare Frames gehen genau auf:** 377 Polls + 29 APS-Acks + 1 Check-in
+ 3 ZCL Default Response + 2 IAS Reports + 22 Anker + 1 Unicast-49er = 435.
Unbeackt bleiben nur die 58 Link-Status- und 60 Route-Request-Broadcasts —
korrekt, Broadcasts werden auf MAC-Ebene nicht bestätigt.

**Zwei starke Querchecks, die die Konsole nicht ausgibt:**

1. **Pending-ACKs = Downstream-Frames.** 29 Poll-ACKs mit `frame_pending`
   (22 × `0x748c`, 7 × `0x7995`) stehen exakt 29 Frames gegenüber, die an
   Endgeräte adressiert sind (22 × `0x748c`, 7 × `0x7995`). Perfekte 1:1.
2. **Jeder Anker bekommt seinen APS-Ack.** Genau 22 Frames der Länge 43
   gehen abwärts an `0x748c` — einer je Ereignismeldung.

**Retransmissions = 0, unabhängig bestätigt:** keine doppelten
`(zbee_nwk_src, frame_counter)`, keine wiederholten `(wpan_src16, wpan_seq)`
innerhalb von 2 s. Deckt beide Ebenen ab — NWK-Frames über den Counter,
Polls und ACKs über die Sequenznummer.

**Eventkandidaten:** 22, alle `0x748c → 0x0000`, `frame_counter` 46331–46352
lückenlos, Zeitstempel identisch mit den 52-B-Ankern der Rohdatei.
`0x7995` liefert erwartungsgemäß keinen Kandidaten. Damit ist der
Kandidatenpfad für Bewegungsruns (E-M-*) in diesem Run **nicht mitgetestet** —
das muss beim ersten Motion-Run nachgeholt werden.

#### Pipelinelauf 2 — Schritt 4 `build_zigbee_features.py` (Fenster [−3 s, +7 s])

22 Zeilen, eine je Anker. **Alle Aggregate exakt nachgerechnet und korrekt:**
`frame_count`, `byte_count`, `ack_count`, `poll_count`, `poll_count_node`,
`node_related_frame_count/byte_count`, `frames_gt40_count`,
`node_frames_gt40_count`, `pending_ack_count_node`, `pending_rate_node`,
sämtliche `len_*_count` (Summe = `frame_count`, `len_other_count` durchgehend 0),
alle `frame_iat_*` und `node_iat_*`, `dt_to_prev/next_52B_s`.
Keine doppelten Featurezeilen. `node_related` = Frames mit `wpan_src16`,
`wpan_dst16`, `ack_match_src16` oder `ack_match_dst16` == Knoten.

**Definition der Poll-IAT-Größen** (war beim ersten Nachrechnen nicht
offensichtlich, ist aber konsistent): eine IAT wird dem **späteren** der
beiden Polls zugeordnet, gezählt werden alle Polls des Knotens im Fenster.
Bei 13 Polls gibt es deshalb 13 IATs — die erste reicht über die
Fenstergrenze zurück. Unter dieser Definition stimmen
`poll_iat_min/median/mean_window_s` und `poll_iat_lt2_fraction` exakt.

`poll_iat_after_anchor_s` ist folgerichtig die IAT des ersten Polls **nach**
dem Anker, also **die Lücke, die den Anker überspannt** — nicht die
Pollrate danach. Beispiel Anker 1: 7,644 s, obwohl der Knoten die folgenden
6,5 s durchgehend mit 0,5 s pollt. Die Größe ist wohldefiniert, der Name
führt in die Irre; die tatsächliche Fast-Poll-Evidenz steckt in
`poll_iat_lt2_fraction` und `poll_iat_min_window_s`.

**Der eigentliche Befund: `dt_to_prev_52B_s` trennt in diesem Run alle vier
Klassen überschneidungsfrei.**

| Klasse | `dt_to_prev_52B_s` |
|---|---|
| Erschütterung_An | 1,68 – 2,47 s |
| Fenster_Zu | 4,77 – 125,18 s (5 Werte, keiner in 30–32 s) |
| Erschütterung_Aus | 30,00 – 32,43 s |
| Fenster_Auf | 59,31 – 65,65 s |

Ein einziges Feature erreicht damit 100 % Trainingsgenauigkeit — genau das
Muster, das im Smoke-Test beim Holdout zusammengebrochen ist.
**Für `Fenster_Auf` misst `dt_to_prev` die Pause zwischen den Trials, also das
Aufnahmeprotokoll, nicht das Gerät.** Gemessen: Pause Schließen → nächstes
Öffnen 92,19 / 97,65 / 91,51 / 91,69 s — Spannweite 6,1 s bei ~94 s Mittel,
praktisch konstant. Im Realbetrieb hat ein Fensteröffnen ein beliebiges
`dt_to_prev`.

`len_52_count` im Fenster (An 2–3, Auf 1–3, Aus konstant 1, Zu 1–2) ist
derselbe Konfundierer in anderer Verpackung: er kodiert die Position im
Ereignisburst.

**Neun konstante Spalten** in diesem Run: `retransmission_count`,
`retransmission_count_node`, `retransmission_rate`, `bad_fcs_count`,
`non_poll_mac_command_count`, `len_46_count`, `len_50_count`,
`len_other_count`, `counter_backward_count_node`. Diagnostisch wertvoll,
aber als `constant_in_train_reference` zu markieren statt still zu entfernen.

**Zwei NaN**, beide korrekt: `dt_to_prev` der ersten und `dt_to_next` der
letzten Zeile. Beim Zusammenführen mehrerer Runs **pro Run** behandeln, sonst
wird die Lücke mit einem Wert aus einem anderen Run gefüllt.

#### Pipelinelauf 2 — Schritt 5 `build_eth8444_streams_v3.py`

43 Streams, davon 41 regulär, 1 `start_truncated_regular_end` (Stream 4),
1 `end_incomplete` (Stream 52), 0 abnormal. Leersignatur 159.
**Sämtliche Spalten unabhängig aus `eth_packets.csv` nachgerechnet — null
Abweichungen**: Paket- und Datenpaketzahlen je Richtung, `client_payload_sum`,
`server_payload_sum`, `server_payload_sequence`, `raw_server_pos_minus2_len`,
`signature_after_597_raw`, `server_last_data_len`, `has_syn`, sowie der
komplette Close-Block (`first_client_fin_ts`, `first_client_rst_ts`,
`first_server_31_ts`, `rst_before_server31`,
`server_data_after_client_fin_count`, `server_non31_after_client_fin_count`,
`first_server_after_client_fin_delta_s`, `regular_end_31`).

**Signaturverteilung:** 159 × 20, 376 × 5, 378 × 5, 426 × 6, 432 × 6 = 42.
Identisch zu den 22 Zigbee-Ankern und den 22 API-Events; die 20 Leerzyklen
passen zu den 21 leeren Long-Poll-Antworten minus der einen vor Aufnahmebeginn.

**Neuer, wichtiger Befund für Schritt 7: die Server-Payload-Sequenz ist bis
auf eine einzige Zahl konstant.**

```
90;1448;1448;1240;561;169;6;45;597;X;31
```

Nur 7 verschiedene Sequenzen im ganzen Run — fünf Klassen plus die zwei
abgeschnittenen Streams. Daraus folgt exakt (nachgerechnet, keine Näherung):

```
server_payload_sum = 5635 + signature_len
client_payload_sum = 3039   (konstant, null Information)
```

Damit sind **sechs Spalten wechselseitig bestimmt**: `signature_len`,
`signature_delta`, `signature_after_597_raw`, `raw_server_pos_minus2_len`,
`server_pos_minus2_len` und `server_payload_sum`. Für jede Ablation, die
`signature_len` entfernt, müssen **alle sechs** raus — sonst ist es dieselbe
Art Leck wie damals bei `eth_server_data_len_mean`. `server_payload_sequence`
gehört ebenfalls dazu.

**Close-Muster sauber.** 42 × `regular_end_31`, 0 × `rst_before_server31`,
0 Nicht-31-Bytes nach dem Client-FIN, Verzögerung Client-FIN → Server-31
zwischen 0,30 und 1,41 ms. Das ist genau die Referenz, gegen die der
A3-Diskriminator (fehlendes separates 31-B-close_notify) gemessen wird.

**Kein Leck über `packet_count`.** Die Werte 34/36/38 verteilen sich über alle
Klassen; 34 tritt genau dann auf, wenn die Antwort an der Readiness-Schranke
zugestellt wurde (Dauer 1,151–1,155 s). Die Spalte kodiert Zustellzeitpunkt,
nicht Klasse.

**Regressionslücke.** Weil dieser Run keine koaleszierten Server-Pakete und
keine abnormale Terminierung enthält, sind der `−2`-Fallback und die Regel
`after_597_minus_31_fin` hier **nicht durchlaufen**. Beide sind nur am alten
E-W-B (Stream 20, koaleszierte 2896) und an A3 (Stream 15) getestet — die
beiden Fälle als Regressionstest aufbewahren.

#### Pipelinelauf 2 — Schritt 6 `build_eth8444_features.py` (Fenster [−3 s, +7 s])

43 Zeilen, 42 mit Signaturanker, 41 nutzbar für Event-Classifier **und** IDS,
0 abnormal. Nicht nutzbar sind genau Stream 4 (`start_truncated`, hat zwar
eine Signatur) und Stream 52 (`end_incomplete`). Regel korrekt angewandt.

**Empty-Baseline korrekt aus 19 Streams**, Stream 4 sauber ausgeschlossen.
Alle vier Kennwerte reproduziert: Dauer-Median 31,153422832 s,
`server_payload` 5794, `server_data_packets` 11, `packet_count` 38.
Der Ausschluss ist nicht kosmetisch: mit Stream 4 läge der Dauer-Median bei
31,153165 s.

**Alle Fensterfeatures gegen `eth_packets.csv` nachgerechnet — null
Abweichungen**: Paket- und Bytezahlen je Richtung, `eth_frame_len_mean/
median/max/std`, `eth_iat_mean/median/std`, `eth_tcp_payload_*`,
`eth_8444_*`, `eth_tcp_retransmission_count`. Alle Standardabweichungen
verwenden durchgängig `ddof = 0` (auch `server_data_len_std`).

**Die Leckage-Gruppe ist hier größer als in Schritt 5 — zehn Spalten sind
deterministische Funktionen von `signature_len`:**

| Spalte | Beziehung |
|---|---|
| `signature_packet_len`, `signature_after_597_raw` | = `signature_len` |
| `signature_delta`, `signature_abs_delta` | = `signature_len − 159` |
| `server_payload_sum` | = `5635 + signature_len` |
| `server_payload_delta_from_empty` | = `signature_len − 159` (reguläre Streams) |
| `server_bytes_after_last_597` | = `signature_len + 31` |
| `server_data_len_mean` | = `(5635 + signature_len) / 11` |
| `server_data_len_std` | 1:1 auf die fünf Klassen abgebildet |

**`server_data_len_mean` / `_std` sind exakt das Paar, das wir im alten Run
schon als Leck identifiziert und aus dem Manifest geworfen hatten.** Sie sind
in dieser Datei wieder da. Auf Feature-Dateiebene ist das in Ordnung — im
Manifest müssen sie erneut raus, zusammen mit den anderen acht.

**Nur noch ein Duplikat statt fünf.** Von 42 Fensterblöcken sind 41
verschieden; einzig Streams 8 und 9 sind praktisch identisch
(150 Pakete / 45 951 B) und tragen **verschiedene Klassen**
(376 = Fenster_Auf, 432 = Erschütterung_An). Sie unterscheiden sich nur noch
über `duration_s` um 2,9 ms. Für das ablatierte ETH-Set bedeutet das einen
irreduziblen Fehler von mindestens einem Event — aber deutlich besser als im
alten Run mit 5 betroffenen Zeilen. Die variierten Hold-Zeiten wirken.

**`eth_tcp_retransmission_count`** ist jetzt nicht mehr konstant: Streams 32
und 33 haben je 1, das sind die beiden Cloud→SHC-Retransmissions, die in ihre
Fenster fallen. Die Spalte funktioniert also als Diagnostikum.

**35 der Spalten sind über die 41 nutzbaren Zeilen konstant** (u. a.
`regular_end_31`, `rst_before_server31`, `server_non31_after_client_fin_count`,
`count_597`, `count_31`, `client_payload_sum`, `server_data_packet_count`).
Das ist erwartet — es sind die Anomalie-Diskriminatoren, die sich erst bei
einem Angriff bewegen. Als `constant_in_train_reference` markieren, **nicht**
entfernen.

Stream 52 hat leere `eth_window_*`-Werte, weil das Fenster an `signature_ts`
verankert ist und die Zeile keine Signatur hat. Konsistent, und die Zeile ist
ohnehin ausgeschlossen.

#### Pipelinelauf 2 — Schritt 7 `build_crosslayer_features_v3.py`

**22 Paare, 0 Zigbee ohne ETH, 0 ETH ohne Zigbee, `crosslayer_eth_unmatched.csv`
leer.** Alle 22 ETH-Streams sind eindeutig zugeordnet und decken exakt die
22 Event-Streams aus Schritt 6 ab.

**Der Skew stimmt auf drei Nachkommastellen mit meiner unabhängigen Schätzung
überein: −167,408 ppm** (meine Theil-Sen + OLS: −167,41 ppm). Auch die
Inliermenge ist dieselbe: 17 von 22.

Rechnerisch nachgeprüft und exakt:

```
zigbee_anchor_ts_aligned = raw + offset + skew · (raw − reference)   (max. Abw. 2,4e-07 s)
crosslayer_residual_s    = eth_signature_ts − zigbee_anchor_ts_aligned
raw_eth_minus_zigbee_s   = eth_signature_ts − zigbee_anchor_ts_raw
since_stream_start_s     = zigbee_anchor_ts_aligned − eth_stream_start_ts
```

**Die fünf großen Residuen sind vollständig durch die Readiness-Schranke
erklärt** — und zwar identisch:

| ETH-Stream | Signatur | Residuum | `since_stream_start_s` | `eth_signature_since_stream_start_s` |
|---|---|---|---|---|
| 8 | 376 | 1,185166 | **−0,031639** | 1,153527 |
| 9 | 432 | 0,475760 | 0,674885 | 1,150645 |
| 13 | 426 | 0,232309 | 0,916568 | 1,148877 |
| 20 | 426 | 0,269377 | 0,883082 | 1,152459 |
| 27 | 426 | 0,221913 | 0,930759 | 1,152672 |

Bei Stream 8 ist `since_stream_start_s` **negativ**: der Sensor meldete 31,6 ms
**bevor** die Long-Poll-Verbindung überhaupt offen war. Der SHC konnte daher
frühestens ab `stream_start + 1,149 s` zustellen. Das ist die physikalisch
sauberste Darstellung der Schranke, die wir bisher haben.

Die übrigen 17 Paare: |Residuum| ≤ 4,56 ms, σ = 1,79 ms, Median 0,13 ms.
Minimum `eth_signature_since_stream_start_s` über alle 22: **1,148877 s**.

**Ein Risiko zum Mitschreiben.** Das Paarungsfenster endet bei +1,40 s, das
größte beobachtete Residuum liegt bei 1,185 s → 0,215 s Reserve. Der
theoretische Worst Case ist Lücke zwischen zwei Streams (0,146 s) plus
Readiness (1,149 s) ≈ **1,295 s**, also nur noch ~0,105 s Reserve. Der kleinste
Ereignisabstand in diesem Run beträgt 1,684 s, das Fenster ließe sich also
gefahrlos auf ~1,50 s öffnen.
**Diagnoseregel:** Taucht in einem künftigen Run `zigbee_without_eth_count > 0`
auf, zuerst `since_stream_start_s` des betroffenen Ankers ansehen — liegt der
nahe 0 oder negativ, ist es eine Readiness-Verzögerung knapp über 1,40 s und
kein echter Fehltreffer.

**`min_eth_signature_abs_delta = 100`** trennt sauber: Events haben Δ ≥ 217,
Leerzyklen Δ = 0. Für spätere Runs relevant: `409` (LatestMotion, Δ = 250)
fällt korrekt in die Kandidatenmenge, `171` (Subscription, Δ = 12) und `221`
(Fehler, Δ = 62) bleiben korrekt draußen.

Kosmetisch weiterhin der Doppelpräfix `eth_eth_window_*` aus dem Merge —
unverändert gegenüber dem alten Manifest, also kein neuer Punkt.

#### Pipelinelauf 2 — Schritt 8 `attach_ground_truth_v5.py`

**22/22 Gold, beide `*_unmatched`-Dateien leer**, 10 manuelle Trigger alle
direkt gematcht, 12 Vibrationsevents rein `api_longpoll`, 0 `derived_sequence`,
0 Angriffsphase. Alle Zuordnungen unabhängig nachgeprüft:

- Signatur ↔ Klasse bijektiv: 376→Fenster_Auf (5), 378→Fenster_Zu (5),
  426→Erschütterung_Aus (6), 432→Erschütterung_An (6).
- API-Wert ↔ Klasse konsistent für alle 22, API-Epochen und manuelle Epochen
  jeweils eindeutig (kein Doppelverbrauch).
- Trialzuordnung stimmt bei allen 22 mit den `labels.csv`-Fenstern überein.
- Sequenzen exakt wie vorhergesagt:
  T1–T3 `Auf → An → Zu → Aus`, T4 `Auf → An → Aus → Zu → An → Aus`,
  T5 `Auf → Zu → An → Aus` (fehlende Öffnungs-Erschütterung korrekt erhalten).

**Der Punkt, der Aufmerksamkeit verdient: reines Nearest-Neighbour hätte
`evt001` wieder falsch gelabelt.** Das API-Ereignis `ShutterContact OPEN`
(1787584550,861) liegt **0,710 s** vom Anker des `evt002` entfernt, aber
**1,251 s** von seinem eigenen Anker `evt001` — weil `evt001` genau der
readiness-verzögerte Fall ist. Ein Nächster-Nachbar-Matcher hätte es an
`evt002` gehängt; das ist dasselbe Fehlermuster wie beim alten Run, nur mit
vertauschten Rollen.

Nachgeprüft: **eine reine Rangpaarung (i-tes API-Ereignis ↔ i-ter Anker)
reproduziert die Datei exakt.** Und die Reihenfolgetreue ist strukturell
garantiert, weil alle API-Ereignisse über **einen** FIFO-Long-Poll-Kanal
kommen. Konsequenz für die Dokumentation:

> Die Zuordnung ist **reihenfolgeerhaltend**, nicht abstandsbasiert.

Falls der Matcher intern über die aus der **ETH-Signatur** abgeleitete Klasse
disambiguiert, wäre das eine weiche Zirkularität für den ETH-Zweig: welches
API-Ereignis an welches Traffic-Ereignis geht, hinge dann am Seitenkanal, den
man später bewerten will. Die Rangregel liefert dasselbe Ergebnis, ohne die
ETH-Seite anzufassen. Als Zusicherung einbauen:
`rang_i(API) == rang_i(Anker)` für alle i.

**Manuelle Zuordnung ist jetzt selbst allein eindeutig.** Spanne der
`gt_manual_delta_s`: −0,133 … +0,563 s = **0,696 s**, kleinster
Ereignisabstand 1,684 s. Im alten Run betrug die Spanne 1,790 s und lag damit
**über** dem Mindestabstand — genau die Ursache des damaligen
`evt002`-Fehllabels. `gt_api_delta_s` spannt −1,251 … −0,063 s = 1,187 s,
ebenfalls unter 1,684 s.

**Einordnung fürs Modell.** Weil Signatur und Klasse bijektiv sind, ist ein
Event-Classifier auf dem ETH-Signaturfeature trivial perfekt — das ist eine
Nachschlagetabelle, kein gelerntes Modell. Die eigentliche ML-Arbeit steckt in
`zigbee`, `zigbee_no_event_dt` und `eth_ablated`. In der Arbeit entsprechend
formulieren, sonst liest sich 100 % Accuracy wie ein Ergebnis.

**QC-Lücke im Script.** Die 80-%-Schwelle ließ den Fehlbetrag durchgehen:
22 / 24 = 91,7 % → `OK`. Da Retransmits die Roh-52-B-Zahl nur **erhöhen**
können, ist die richtige Bedingung

```bash
[ "${raw}" -lt "${expected_events}" ] && QC="WARN"
```

statt eines Prozentanteils. Nur so wird ein fehlendes Ereignispaar sichtbar.

---

## 4b. Verschlüsselung: was das Modell sieht und was nicht

Drei Ebenen, die in der Arbeit getrennt formuliert werden müssen.

**1. Die Features sind schlüsselfrei.** Alle 97 verwendeten Merkmale sind auf
einer verschlüsselten Aufzeichnung ohne Schlüsselkenntnis berechenbar. Kein
Featurename verweist auf ein entschlüsseltes Feld.

| Rohfeld | warum ohne Schlüssel lesbar |
|---|---|
| `frame_len` | physikalische Größe |
| `wpan_seq`, `wpan_src16`, `wpan_dst16`, `wpan_dst_pan` | IEEE-802.15.4-MAC-Header, unverschlüsselt |
| `frame_type`, `frame_pending` | MAC Frame Control Field |
| `wpan_cmd` | MAC-Kommandos haben keine NWK-Schicht, also keine NWK-Verschlüsselung |
| `zbee_nwk_src`, `zbee_nwk_dst` | Zigbee verschlüsselt die NWK-*Nutzlast*; der Header dient als AAD und ist Klartext |
| `frame_counter` | Auxiliary Security Header, Klartext (gegen die Aufnahmen geprüft) |
| TCP/IP-Header, `tcp_len`, Zeitstempel | TLS verschlüsselt nur die Nutzlast |

`eth_signature_len` ist die Länge eines **verschlüsselten** TLS-Records — kein
Entschlüsseln, sondern der Seitenkanal, also der Gegenstand der Arbeit.

**2. Die Labels stammen aus entschlüsselten Quellen** (`api_longpoll` = JSON
beim Client, `manual_direct` = Handprotokoll). Das ist korrekt und Standard:
das Orakel ist privilegiert, das Modell nicht. Zur Inferenzzeit hat ein IDS
keine Labels. Entscheidend ist allein, dass kein Feature eine deterministische
Funktion des Labels ist — geprüft, und einmal repariert
(`eth_server_data_len_mean` / `_std`).

Das muss ausdrücklich dastehen, sonst liest jemand „Ground Truth kam aus dem
entschlüsselten Kanal" als „das Modell sah entschlüsselte Daten".

**3. Die Interpretation nutzte den Schlüssel.** Dass 52 B = IAS Zone Status
Change und 376 B = ShutterContact OPEN ist, wurde mit dem Zigbee-Schlüssel und
dem entschlüsselten API-Log ermittelt. Formulierung für die Arbeit:

> Der Netzwerkschlüssel wurde ausschließlich zur **Validierung und
> Interpretation** der Merkmale verwendet, nicht zu ihrer **Berechnung**.

Ehrlich dazugehört: die **Ankerauswahl** (52-Byte-Frames) kodiert Wissen aus
der Entschlüsselung. Zur Laufzeit braucht sie keinen Schlüssel, aber *dass* 52
der richtige Wert ist, wurde mit einem gewonnen. Verteidigbar — ein Betreiber
könnte dieselbe Zuordnung an einem instrumentierten Gerät lernen und dann
schlüsselfrei anwenden —, aber als Satz in die Methodik, nicht als stille
Annahme. Geprüft: die Länge 52 verrät die Klasse *nicht*, alle vier Klassen
erzeugen 52-Byte-Frames.

---

## 6. Offene Punkte

| # | Punkt | Auslöser | Status |
|---|---|---|---|
| 1 | `run_id` beim Dataset-Merge ergänzen. Schlüssel muss `(run_id, tcp_stream)` sein — `tcp_stream` kollidiert zwischen den Runs (beide haben 5, 6, 9, 14, 15, 16). Gleiches gilt Zigbee-seitig für `frame_number`. | Schritt 6 | offen |
| 2 | Kein zufälliger Zeilensplit. Gruppierung nach Trial als Hauptzahl, zusätzlich Run-Holdout als Generalisierungszahl. Die `eth_window_*`-Blöcke sind innerhalb eines Trials teils byte-identisch. | Training | offen |
| 3 | 1,149-s-Readiness bewusst **nicht** als Regel verdrahtet. Evidenz sammelt sich über `since_stream_start_s` und `eth_signature_since_stream_start_s`. | nach Wiederholungssessions | bewusst offen |
| 4 | Skew aus sauberer Baseline fixieren als Fallback für ereignisarme Runs. Gilt nur für kurze Aufnahmen (≤ ~15 min): 19 ppm Fehler sind über 10 min 12 ms, über 24 h aber 1,7 s. | Angriffsaufnahmen mit starker Unterdrückung | offen |
| 5 | Bootstrap für Aufnahmen > 1 h. `initial_alignment_tolerance_s = 0,2 s` findet bei 0,54 s Drift pro Stunde keine konsistente Paarmenge. Fix: Konstante auf führendem 10-min-Fenster schätzen, dann affinen Fit iterativ ausdehnen. Über 7 Tage zusätzlich stückweise statt einer Geraden (schwacher quadratischer Term messbar: 0,0149 s über 519 s). | B-LONG, 7-Tage-Baseline | offen |
| 6 | Einige 2B-Befunde wurden als „erst später relevant" zurückgestellt und sind nicht mehr im Detail dokumentiert. | bei Bedarf | nachzuholen |
| 7 | Prüfen, ob der Zigbee-Sniffer auf Host-Zeitstempel umgestellt werden kann. Das würde die gesamte Skew-Korrektur überflüssig machen und wäre in der Arbeit einfacher zu verteidigen als eine nachträgliche Regression. | Aufnahmekette | offen |
| 8 | ~~A3 hat null API-Ground-Truth~~ | Schritt 6 | **erledigt** — Long-Poll-JSONL war beim ersten Lauf nicht eingebunden; nachgereicht |
| 9 | Spalte `gt_corroborated` als QC-Metadatum (zweite Quelle / Signaturklasse / keine Bestätigung) — **niemals als Feature**. Nach dem A3-Nachlauf nicht mehr dringend: die einzigen manual-only-Labels (`evt005`, `evt007`) liegen beide in der Ausfallphase und sind ohnehin `valid = False`. | Audit | offen, nicht blockierend |
| 10 | ~~Klasse und Run für die Erschütterungsklassen konfundiert~~ | Training | **erledigt** — A3 liefert jetzt 8 trainingsgültige Events, ausbalanciert 2/2/2/2 |
| 11 | ~~QC-Schwelle von 80 % auf `raw < expected_events`~~ | Neuaufnahme E-W-B run01 | **erledigt in v9** — inkl. korrigierter Deutung: WARN + Ground-Truth-Prüfung, **kein** automatisches Verwerfen (siehe §7) |
| 12 | Flag `open_without_vibration` pro Trial mitführen (Öffnungskontakt ohne folgende Vibrationsmeldung innerhalb ~4 s). Betrifft E-W-B run01 Trial 5 **und E-W-D run01 Trial 4** — zweites Auftreten, ETH-seitig bestätigt. Ohne das Flag verunreinigt der Trial die `dt_prev`-Verteilung von `Fenster_Zu`. | Neuaufnahme E-W-B run01 | offen |
| 13 | Ist-Hold-Zeit (ereignisbasiert, `SC:OPEN`→`SC:CLOSED` auf der Zigbee-Uhr) je Trial protokollieren. | Neuaufnahme E-W-B run01 | **teilweise erledigt** — in run02 nachgerechnet (19,73 / 29,97 / 44,29 / 122,52 / 6,37 s). Noch nicht im Capture-Script. Die zu prüfende Grenze ist **nicht** 31,7 – 32,3 s, sondern 30,0 ± 0,7 s (§3.5 korrigiert) |
| 14 | Ausschlussregel für den Clock-Fit **begründet** statt nur per RANSAC: Paare mit `eth_signature_since_stream_start_s < 1,20 s` sind readiness-begrenzt und dürfen den Fit nicht bestimmen. Im neuen Run sind das genau die 5 Punkte, die der naive OLS auf −825 ppm zieht. | Pipelinelauf 2 | vorgeschlagen |
| 15 | ~~Strukturell: einziger 8444-Client ist der Pi selbst~~ | Pipelinelauf 2 | **entschieden am 24.08.2026 — Subscriber bleibt auf dem Pi.** Konsequenzen in §11 |
| 17 | `ack_match_delta_s` als harte QC-Invariante ins Script: Median 543 µs, kein Wert > 1 ms. Eine Zuordnung darüber ist ein Mismatch, kein langsamer ACK. | Pipelinelauf 2 | **auf run02 bestätigt** — 527 ACKs, 542–545 µs, Spannweite 3 µs, null Werte > 1 ms. Assertion kann verdrahtet werden |
| 18 | Regeln nie auf `frame_len` allein stützen — `(frame_len, wpan_dst16)` verwenden. 49 B ist sowohl Broadcast-Route-Request als auch Unicast an `0x7995`. | Pipelinelauf 2 | vorgeschlagen |
| 19 | Kandidatenpfad für `0x7995` ist ungetestet (E-W-B enthält keine Bewegung). Beim ersten E-M-Run gezielt prüfen, dass 52-B-Anker von `0x7995` erkannt werden und 51 B nicht fälschlich mitzählt. | Pipelinelauf 2 | offen |
| 20 | ~~Trial-Pause variieren~~ | Pipelinelauf 2 | **erledigt in v8** — Gap-Plan 90–150 s je Run und Position; `dt_to_prev` bei `Fenster_Auf` spannt damit 57,6–117,6 s statt 59,3–65,7 s |
| 36 | **Für die A3-Evaluation das beobachtbare Ausfallfenster definieren** (letztes 8444-Paket 320,112 → neue Subscription 404,187 = 84,1 s), nicht das Label-Fenster (302,198–393,193). Die Restart-Labels laufen der Realität um bis zu 18 s nach. §16. | A3-v8-Lauf | **offen, blockierend für die IDS-Evaluation** |
| 37 | `build_ml_dataset` soll `eth_usable_for_event_classifier=False` auswerten. In v8 fällt die Spalte aus **allen** Ausgabedateien heraus. Fix: in `base_metadata()` aufnehmen (Metadatum, nicht Merkmal), zwei Zeilen. Betrifft A3 evt006/evt007. §16, §19. | A3-v8-Lauf | **offen, Fix beziffert** |
| 38 | Für die Angriffsauswertung `SimpleImputer(add_indicator=True)`. **Jetzt beziffert:** A3 evt006/007/008 haben **34 von 70** Cross-Layer-Merkmalen NaN — genau das Signal, das der Trainingsmedian überschreiben würde. §16, §19. | A3-v8-Lauf | **empfohlen, beziffert** |
| 33 | ~~`raw_eth_minus_zigbee_s` als Zeit-/Run-Proxy entfernen~~ | v5-Dataset-Review | **erledigt in v6**, verifiziert |
| 34 | ~~Rekonstruierbarkeit von `eth_signature_since_stream_start_s`~~ | v5-Dataset-Review | **erledigt in v6** — `since_stream_start_s` in die Readiness-Diagnostik verschoben |
| 35 | In der Arbeit ausdrücklich formulieren: die Cross-Layer-Arme sind Zigbee + ETH konkateniert plus genau ein echtes Cross-Layer-Merkmal (`crosslayer_residual_s`). Ein Vorteil gegenüber den Einzelschichten stammt fast vollständig aus der Konkatenation. §14. | v6-Dataset-Review | Formulierung |
| 24 | Leckage-Gruppe im Manifest als **eine** Einheit führen. Nach Schritt 6 vollständig: `signature_len`, `signature_packet_len`, `signature_after_597_raw`, `signature_delta`, `signature_abs_delta`, `raw_server_pos_minus2_len`, `server_pos_minus2_len`, `server_payload_sum`, `server_payload_delta_from_empty`, `server_payload_sequence`, `server_bytes_after_last_597`, `server_data_len_mean`, `server_data_len_std`. Es gilt exakt `server_payload_sum = 5635 + signature_len` und `server_data_len_mean = server_payload_sum / 11`. Ablationen dürfen die Gruppe nur ganz entfernen. `client_payload_sum` ist konstant 3039 und trägt null Information. | Pipelinelauf 2, Schritte 5–6 | **offen, vor Schritt 7 umsetzen** |
| 27 | ~~Matcher reihenfolgeerhaltend machen~~ | Pipelinelauf 2, Schritt 8 | **erledigt in v6** (monotones DP mit Skips, verifiziert) |
| 28 | ~~Vorzeichenbehaftete API-Toleranz~~ | v6-Review | **erledigt in v7** |
| 29 | ~~`--api-tolerance` senken~~ | v6-Review | **überholt** — die Schutzwirkung kommt vom `forward_slack`, nicht von der Rückwärtsschranke. Empfehlung jetzt: zurück auf 3,0 s, Slack 0,10 s (§13) |
| 30 | ~~Codehygiene v6~~ | v6-Review | **erledigt in v7** |
| 32 | **Fehler in v8:** Monotonie-Zusicherung `api_ts > last_api_ts` wirft `RuntimeError`, sobald eine Long-Poll-Antwort zwei Ereignisse desselben Knotens liefert (identischer `received_epoch`) oder zwei `LatestMotion` denselben `latestMotionDetected` tragen. Fix: `>=`. Tritt in E-W-B nicht auf, aber genau beim Long-Poll-Wiederanlauf nach einer Störung — also bei A3. Details §13. | v8-Review | **offen, blockierend für A3** |
| 31 | `device_timestamp`-Pfad (`LatestMotion`) ist ungetestet: SHC-Uhr gegen eth0-Capture-Uhr, symmetrisch ±1,5 s. Beim ersten E-M-Run zuerst die `delta_s`-Verteilung für `api_time_kind == "device_timestamp"` prüfen, sonst bleiben alle Bewegungsereignisse stumm unmatched. | v7-Review | **offen, vor E-M-Runs** |
| 26 | Paarungsfenster-Reserve beobachten: Obergrenze +1,40 s, größtes beobachtetes Residuum 1,185 s, theoretischer Worst Case ≈ 1,295 s (Streamlücke 0,146 + Readiness 1,149). Kleinster Ereignisabstand 1,684 s — eine Öffnung auf 1,50 s wäre gefahrlos. Bei `zigbee_without_eth_count > 0` zuerst `since_stream_start_s` prüfen. | Pipelinelauf 2, Schritt 7 | beobachten |
| 25 | Regressionstest aufbewahren: altes E-W-B Stream 20 (koalesziertes Server-Paket 2896) und A3 Stream 15 (`after_597_minus_31_fin`). Beide Codepfade sind im neuen Run nicht durchlaufen worden. | Pipelinelauf 2, Schritt 5 | offen |
| 23 | ~~`gap_plan.csv` bekommt nur die Kopfzeile~~ | v8-Review | **erledigt in v9**, Ausgabe simuliert und gegen die run01-Epochen verifiziert |
| 21 | `poll_iat_after_anchor_s` umbenennen oder dokumentieren: es ist die Poll-Lücke, die den Anker überspannt, nicht die Pollrate danach. | Pipelinelauf 2 | vorgeschlagen |
| 22 | NaN in `dt_to_prev/next_52B_s` beim Merge **pro Run** behandeln (Sentinel + Missing-Indikator), nicht global füllen. | Pipelinelauf 2 | offen |
| 41 | **`initial_alignment_tolerance_s = 0,200 s` liegt zu nah an der readiness-induzierten Verzögerung.** In run02 rutschte evt026 mit 0,199165 s Residuum — **0,8 ms Marge** — in die Kandidatenmenge und musste erst von der RANSAC-Toleranz (0,05 s) gefangen werden. Sauberer wäre, Paare mit `eth_signature_since_stream_start_s < 1,20 s` **vor** dem Fit auszuschließen (= Punkt 14) statt sich auf RANSAC zu verlassen. | run02-Pipelinelauf | **empfohlen, verstärkt Punkt 14** |
| 42 | Größter Bedienversatz bisher: `gt_manual_delta_s` = −1,228 s (run02 evt001, ENTER 1,23 s nach dem physischen Öffnen). Alle übrigen −0,179 … +0,514 s. Ohne Folgen (Pipeline arbeitet auf Ankern), aber `hold_actual_capture_s` untertreibt dadurch für T1 um 1,05 s. Wenn eine Schwelle auf `gt_manual_delta_s` eingezogen wird, muss sie ≥ 1,5 s sein. | run02-Pipelinelauf | beobachten |
| 65 | **Kein v10-FULL-Trainingslauf vorhanden.** In `ids/output` liegt nur `ML_train_v10_B01_B02_D01_ablation11_final_v5`. Ohne den FULL-Gegenlauf auf `ML_dataset_v10_B01_B02_D01` hat die Ablation keinen Vergleichspunkt; der v9-FULL-Lauf taugt nicht, weil GT **und** Trainingsscript andere sind. Nachholen, bevor v10-Zahlen zitiert werden. | Repo-Aufräumen 26.08. | **offen, blockierend** |
| 66 | **v9-Artefakte gelöscht statt archiviert.** `ML_dataset_v9_B01_B02_D01` (+ `_ablation11`, `_ablation11_final`, `_no_eth_window`), `ML_train_v9_..._ablation11_v4`, `..._no_eth_window_v4` und `make_eth0_ablation11.py` (v1) sind weg; die v9-`labeled_events.csv` wurden von v10 überschrieben. §21/§23/§24 beziehen sich genau auf diese Dateien. Die Scripte liegen in `ids/archive/`, die Artefakte nur noch in der Git-History. Entweder aus Git zurückholen und archivieren oder in den Notizen vermerken, dass die v9-Zahlen nur über Git reproduzierbar sind. | Repo-Aufräumen 26.08. | **offen** |
| 67 | **`capture_event_final_v9.sh` ersatzlos gelöscht.** Das ist das Aufnahmescript von B01, B02 und D01 — die Provenance der gesamten vorhandenen Datenbasis. Muss ins Archiv, nicht weg. | Repo-Aufräumen 26.08. | **offen** |
| 68 | **Zigbee-Netzwerkschlüssel ist in der Git-History.** `zigbee_ebtschluesselt.json` war getrackt und wurde nur nach `dataset/archive/` verschoben — das entfernt ihn nicht aus der History. Kein `.gitignore` im Repo. Solange das nicht bereinigt ist: Repo **nicht** pushen, nicht als Anhang abgeben. Vgl. §1. | Repo-Aufräumen 26.08. | **offen, Sicherheit** |
| 63 | **Gegenstückspalte `gt_valid_for_event_dt_features = valid_for_training and not gt_dt_context_broken` fehlt.** `gt_valid_for_trial_group_cv` ist auf allen vier vorhandenen Runs ein No-op (22/26/23/8 unverändert); die dt-Spalte greift dagegen sofort und schließt D01 `evt016`/`evt017` aus den dt-tragenden Sets aus — `evt016` wird im Fold B01+B02 → D01 fehlklassifiziert. Beide Spalten zusammen in den v10-Nachtrag. §25. | v10-Review | **offen, greift heute** |
| 64 | **Neue `gt_*`-Flags erreichen die Task-CSVs nicht.** `candidate_feature_columns` überspringt `gt_`-Präfixe (richtig), aber `base_metadata()` trägt nur `gt_trial/phase/source/tier` weiter. Beide Eligibility-Spalten dort aufnehmen — dieselbe Bugklasse wie Punkt 37, zum dritten Mal. §25. | v10-Review | **offen, vor dem nächsten Dataset-Build** |
| 62 | **`gt_context_resolved` ist nicht mit `gt_valid_for_training_default` verknüpft.** Ein Event ohne belastbare Trial-Zuordnung bleibt `gold` und trainingsfreigegeben und landet in `trial_group_id = #trial_missing`. Für den Event-Classifier vertretbar, für trial-gruppierte CV nicht. Entscheidung treffen und dokumentieren, bevor der erste Run mit unresolved-Events kommt — in B01/B02/D01/A3 ist alles aufgelöst, der Pfad ist ungetestet. §25. | v10-Review | **offen, Entscheidung** |
| 61 | **Manifeste der Ablationskopie nicht mitgezogen:** `ml_feature_manifest.csv` und `ml_dataset_manifest.json` in `..._no_eth_window` melden 33 statt 31 `eth_ablated`-Merkmale und listen die zwei entfernten als enthalten. Beim Erzeugen der neuen ABL-11-Kopie mit korrigieren. §23. | Vollreview 26.08. | **offen, klein** |
| 57 | **Ablation nachgeholt (§23-Nachtrag): ABL-11 ausgeführt, Leistung bricht nicht ein** — `crosslayer_with_dt` RF bleibt 0,874, `eth_ablated` RF steigt auf 0,876; 75/1775 geänderte Vorhersagen gegen 16/1775. Die ursprüngliche Aussage hält, war aber vorher ungeprüft. Ursprünglich: **Die `no_eth_window`-Ablation entfernt die zwei schwächsten Run-Diskriminatoren und behält die drei stärksten.** `eth_eth_frame_len_std` (AUC 0,882), `_median` (0,806), `eth_eth_iat_median_s` (0,802) bleiben drin; entfernt wurden `window_packet_count` (0,663) und `window_byte_count` (0,661). Zudem ist `eth_eth_frame_len_mean` exakt der Quotient der beiden entfernten Merkmale. Ablation neu aufsetzen: **alle 11** all-eth0-Merkmale auf Port 8444 neu berechnen. §23. | Vollreview 26.08. | **offen, blockierend für die Konfound-Aussage** |
| 58 | ~~v9 hebt eine dokumentierte Invariante auf~~ **erledigt in v10** (§25): physikalischer Toleranztest, sieben synthetische Kantenfälle bestanden, null Regression auf B01/B02/D01/A3. Ursprünglich: **v9 hebt eine dokumentierte Invariante auf.** Docstring verspricht „verzögerter Auto-Restore bleibt bei seinem kausalen Trial"; die neue „neuere gewinnt"-Regel bricht das, sobald ein `Fenster_Auf` zwischen `An` und dessen Restore liegt (Gap < 30 s → A3/E-COMBI/E-M). Ersatz: physikalischer Toleranztest (30,01 s ab An / 32,40 s ab Zu) mit explizitem `gt_context_resolved = False`. Außerdem erbt `Erschuetterung_An` weiterhin bedingungslos — gleiche Bugklasse, ungefixt. §23. | Vollreview 26.08. | **offen, vor E-COMBI/E-M** |
| 59 | ~~Capture-Loss nicht in den Daten markiert~~ **erledigt in v10** (§25): `gt_dt_context_broken = True` für genau evt016/evt017. Ursprünglich: **Capture-Loss ist nicht in den Daten markiert.** Kein Run- oder Zeilenflag; `evt016`/`evt017` sind `gold` und trainingsfreigegeben, obwohl ihre dt-Werte nicht mehr der Physik entsprechen. `evt016` wird im D01-Fold fehlklassifiziert. Spalten `run_capture_status` und `dt_context_broken` einführen. §23. | Vollreview 26.08. | **offen, vor B03/D02** |
| 60 | **Ablationsdifferenzen sind Einzelfall-Rauschen:** 16 von 1775 Vorhersagen ändern sich; im D01-Fold entspricht 1 Vorhersage 4,35 Prozentpunkten. Keine der berichteten Full-vs-Ablation-Differenzen ist interpretierbar. Für jede Aussage künftig die Schrittweite 1/n_test mitangeben. §23. | Vollreview 26.08. | **Formulierung** |
| 55 | **Genau 11 der 33 `eth_ablated`-Merkmale sind WAN-kontaminiert** (`eth_eth_window_packet/byte_count`, `frame_len_mean/median/std/max`, `iat_mean/median/std`, `tcp_payload_packet/byte_count`); die 8444- und die Pi↔SHC-Richtungszähler sind sauber. A/B-Vergleich: B = dieselben 33 Merkmale, Fenstergrößen auf Port 8444 neu berechnet. Vorher prüfen, ob der WAN-Unterschied Konfigurations- oder Sitzungseigenschaft ist (E-W-D run02 gegenprüfen). Ursprünglich: **`eth_eth_window_*` trägt Sitzungsidentität über den WAN-Hintergrund.** Nicht-8444-Pakete im Ereignisfenster: E-W-B run01 Median 8, run02 Median 6, **E-W-D run01 Median 22**. Die Fenstermerkmale zählen allen eth0-Verkehr. Vor dem ersten B-vs-D-**Konfigurations**vergleich klären, sonst lernt das Modell den Cloudverkehr statt der Konfiguration. Optionen: Fenstermerkmale auf Port 8444 einschränken oder als eigene Ablationsgruppe führen. §22. | E-W-D run01 | **offen, vor B-vs-D** |
| 56 | **Sniffer-Verlustrate in E-W-D run01 ist 2,39 % (9 von 377) gegen 0,084 % in E-W-B run02** — 28-fach. Ein verlorener Frame war ein Ereignisanker. Beim nächsten Lauf die `wpan_seq`-Lückenzahl sofort prüfen: bleibt sie hoch, ist es Reichweite/Störung am Sniffer und keine Zufallsschwankung; dann Sniffer-Position prüfen und E-W-D wiederholen. §22. | E-W-D run01 | **offen, beobachten** |
| 52 | **`ml_crossrun_confusion_matrices.csv` enthält `deterministic_signature_lookup` nicht** — 48 statt 50 Kombinationen, 48 fehlende Vorhersagen (22 + 26). `ml_crossrun_results.csv` berichtet das Modell, `ml_crossrun_predictions.csv` enthält es. Inhaltlich trivial (Einheitsmatrix), aber die drei Dateien widersprechen sich. §21. | Cross-Run-Review | **offen, kleiner Fix** |
| 53 | **Abstention/Missingness-Pfad ist ungetestet.** Der v9-Datensatz enthält null A3-Zeilen: `abstained_rows = 0`, `coverage = 1,0`, alle `usable = True` in allen 50 Ergebniszeilen. Denselben Cross-Run-Lauf mit A3 wiederholen, sonst sind die Abstention-Spalten Behauptung statt Nachweis. §21. | Cross-Run-Review | **offen, blockierend für die IDS-Evaluation** |
| 54 | **Die Bestwert-Aussage im v7-Dokument ist überholt.** Dort: Cross-Layer + RF als bestes nicht-deterministisches Set (0,833/0,807/0,798). Im v9-Lauf ist Zigbee allein vorn (0,8333/0,8071/0,8073), Cross-Layer bei 0,8125/0,7821/0,7763. Richtige Formulierung: alle drei RF-Arme liegen innerhalb einer einzigen Vorhersage und sind bei n = 48 nicht unterscheidbar; die ETH-Konkatenation bringt **keinen messbaren Vorteil**. §21. | Cross-Run-Review | **offen, Formulierung** |
| 49 | **`eth_usable_for_event_classifier` ist dreiwertig (True / False / NaN).** Bei `pair_status = missing_eth_followup` ist es leer, nicht `False`. Ein Filter `== False` erwischt nur 1 der 4 A3-Attack-Events. **Patch in §20 formuliert und getestet:** `as_bool()` in `base_metadata()` plus `pair_status` als Metadatum → Filter trifft 4/4, Feature-Zahlen unverändert. | v9-Review | **offen, Patch liegt vor** |
| 50 | **Metadatenblock der Task-CSVs ist von 11 auf 13 Spalten gewachsen.** `train_ml_smoketest_v2.py` prüfen: `select_dtypes(number)` ist sicher (verifiziert), eine fest verdrahtete Metadatenliste nicht — dann würde `eth_usable_for_event_classifier` zum Merkmal und wäre in der Angriffsauswertung ein direkter Ausfallindikator im Modell. §20. | v9-Review | **offen, vor dem nächsten Trainingslauf** |
| 51 | `META_COLUMNS` im Kopf von `build_ml_dataset` ist toter Code (nirgends gelesen), wurde in v9 aber gepflegt. In `base_metadata()` verdrahten oder löschen. §20. | v9-Review | Kosmetik |
| 48 | ~~`ml_ids.csv` enthält kein einziges Zigbee-Merkmal~~ **erledigt in v9** (`ZIGBEE_IDS_ONLY_FEATURES`, IDS-Set jetzt 26 Merkmale, alle fünf drin). Ursprünglich: — alle 21 sind ETH/Delivery + `crosslayer_residual_s`. Die in v8 aus dem Event-Classifier entfernten Retransmissionsmerkmale liegen jetzt in **gar keinem** Task-Set. Eigene Menge `ZIGBEE_IDS_FEATURES` = {`zb_retransmission_count`, `_count_node`, `_rate`, `zb_bad_fcs_count`, `zb_counter_backward_count_node`} anlegen und in `IDS_FEATURES` aufnehmen. Beleg: in A3 steigt `zb_retransmission_count` genau um die Angriffsphase (evt008 = 1, evt009/010 = 2). `zb_counter_backward_count_node` ist die Replay-Signatur auf Funkebene und in allen Normalläufen konstant 0. §19. | v8-Review | **offen, substanziell** |
| 45 | ~~Retransmissions-Zähler in v7 nicht mitentfernt~~ **erledigt in v8** (`ZIGBEE_CHANNEL_NUISANCE_FEATURES`); Nachprüfung: kein run-gebundenes Merkmal mehr im Zigbee-Set. Ablage jedoch unvollständig → Punkt 48. Ursprünglich: `zb_retransmission_count` ist 0 in allen 22 run01-Ereignissen und 1 in 4 von 26 run02-Ereignissen — der Wert 1 identifiziert den Run mit Sicherheit. Gleiches für `_count_node` und `_rate`. Entweder mit ausschließen oder das Ausschlusskriterium so formulieren, dass sie begründet drinbleiben. §18. | v7-Review | **offen** |
| 46 | **Ausschlusskriterium formalisieren statt Merkmale einzeln zu benennen:** „ausgeschlossen, wenn in < k von n Ereignisfenstern ein vom Modalwert abweichender Wert **oder** alle Abweichungen in einem einzigen Run". Als Regel ins Script, `excluded_reason` ins Manifest. Deckt automatisch ab, woran niemand denkt, und wächst mit weiteren Runs mit. §18. | v7-Review | **empfohlen** |
| 47 | **Belegt (§21):** `Fenster_Zu` erreicht im v9-Cross-Run Recall **0,500 (5/10)**, An 14/14, Aus 13/14, Auf 8/10 — meine Herleitung 8+5=13 exakt bestätigt. §15 ist damit endgültig zurückgenommen. Ursprünglich: `Fenster_Zu` ist im Cross-Run-Test nicht mehr 0/5. Aus An = 14/14, Accuracy 40/48 und Balanced Accuracy 0,807 folgt `Fenster_Auf` + `Fenster_Zu` = 13 von 20. Die Aussage „die Richtung der Fensteränderung liegt ausschließlich im 8444-Längenseitenkanal" muss zurückgenommen werden. Konfusionsmatrizen des v7-Laufs anfordern und die Zahl exakt festhalten. | v7-Review | **offen, wichtig** |
| 43 | **`wpan_seq`-Lückenanalyse je Knoten als Sniffer-Vollständigkeits-QC verdrahten.** In run02 fehlt genau ein Datenframe (`0x748c`, seq 164), dessen ACK aber aufgezeichnet wurde — Verlustrate 0,084 %. Der ACK-Strom ist damit ein **unabhängiger Auditpfad** für den Datenstrom. Spalte `sniffer_missing_frames` je Run in `qc.csv`, plus Flag je Ereignisfenster, wenn der Verlust hineinfällt (hier evt022). | run02 `zigbee_enriched` | **empfohlen, neu** |
| 44 | **Seltene Längenzähler sind Run-Marker und gefährden Leave-One-Run-Out.** `len_50_count` (Power Config Report) ist in run02 durchgehend 0, in der alten E-W-B-Aufnahme genau 1 in 588 s, in E-W-D/E-W-A/E-W-C/A3 je 0. Eine vereinzelte 1 identifiziert im gepoolten Datensatz den Run perfekt. Gleiches abgeschwächt für `len_46_count` (3), `len_48_count` (4), `len_51_count` (2). Vor dem Multi-Run-Dataset entscheiden: entweder diese Zähler zu einem `len_rare_count` zusammenfassen oder ganz entfernen. | run02 `zigbee_enriched` | **offen, vor Leave-One-Run-Out** |
| 39 | **`expected_events` aus dem Sollplan ist für den 28-s-Hold unbrauchbar** — er liegt auf der Regime-Bifurkation und liefert 4 **oder** 6 Anker. v9 rechnet 28 → 4; da die QC nur `raw < expected` prüft, würde ein 6er-Trial, der zwei Ereignisse verliert, stumm durchgehen. Fix: (a) QC auf die **deduplizierte** Ankerzahl statt die Rohzahl anwenden, (b) für 28 s die Menge {4, 6} akzeptieren, (c) das tatsächliche Regime nachträglich aus `hold_event` bestimmen und im Trial-QC mitschreiben. | E-W-B run02 | **offen, empfohlen** |
| 40 | Readiness-Schranke ist mechanistisch erklärt: sie ist die **TLS-Handshake-Dauer** des neuen Streams, nicht eine SHC-interne Konstante. run02 Stream 5: SYN 186,0533 → letztes Handshake-Paket quittiert 186,1990 … 187,1990 = 1,146 s; erstes mögliches Signaturpaket 1,149 s. Damit ist Punkt 3 (Readiness nicht verdrahten) besser begründbar und Punkt 14 bekommt eine physikalische statt einer empirischen Rechtfertigung. | E-W-B run02 | Formulierung |
| 16 | Der 597-B-Marker ist eine **`tcp_len`**, nicht eine `frame_len` (auf dem Draht 663 B). Im Extraktionsscript eine Zusicherung ergänzen: Zahl der 597er == Zahl der Long-Poll-Antworten im Capture-Fenster. | Pipelinelauf 2 | **empirisch belegt in run02** (50 == 50, Bilanz mit den beiden Randstreams geht exakt auf) — Zusicherung kann verdrahtet werden |

---

## 7. Korrigierte und zurückgenommene Aussagen

Für die eigene Nachvollziehbarkeit — diese Aussagen von mir waren falsch oder
zu stark und sind ersetzt:

| Ursprüngliche Aussage | Korrektur |
|---|---|
| „Hat der Stream ein RST → ALERT" | Falsch. 33 von 34 E-W-B-Streams enden regulär mit RST. Diskriminator ist das **Fehlen** eines separaten 31-B-close_notify. |
| „Position innerhalb der Nachrichtengruppe" als Hold-Zeit-invariante Alternative zu `dt_prev` | Zurückgenommen. Die Nachrichten*reihenfolge* ändert sich mit der Hold-Zeit, die Gruppenzusammensetzung ist also nicht invariant. |
| „E-W-B und A3 sind für ein gemeinsames Training nicht poolbar" | Zu absolut. Richtig: Pooling erzeugt pro Klasse bimodale Verteilungen in den dt-Features (z. B. `Fenster_Zu` bei 3–5 s und 14,5–15,6 s). Trainierbar, aber bei 4–5 Samples pro Modus ein Overfitting-Risiko. |
| „35 s als langer Hold-Arm" | Zu knapp an der Regime-Grenze. Empfehlung 45–60 s. |
| „Die A3-Auto-Restore-Schwelle beträgt 32,44 s" | Anderes Intervall als die 30,01 s in E-W-B. Konstante ist ~30 s ab der **letzten Vibration**; die Differenz ist Handhabungsdauer. |
| „`attach_ground_truth_v5` hat `evt001` nur richtig gelabelt, weil es reihenfolgeerhaltend matcht — sonst wäre es eine ETH-Zirkularität" | **Beides falsch.** v5 matcht gierig global 1:1 nach absoluter Zeitnähe, ohne ETH-Signatur. Ich habe einen Mechanismus vermutet statt nachzusehen. Richtig bleibt nur: **per-Item-Nearest-Neighbour** wäre gescheitert. Der globale Greedy war korrekt, aber mit **0,170 s Marge** (evt002↔VIB 0,540 s gegen evt002↔OPEN 0,710 s). |
| „Ein Fehlbetrag an RAW-52-B-Ankern ist immer echter Verlust" | **Falsch, und ich hatte das Gegenbeispiel selbst diagnostiziert.** E-W-B run01 Trial 5 hatte keine Öffnungs-Erschütterung — die zwei fehlenden Ereignisse wurden nie erzeugt, es war kein Capture-Verlust. Richtig ist nur die Asymmetrie: Retransmissions können die Rohzahl **erhöhen**, deshalb ist ein Fehlbetrag immer *auffällig*. Ob Sensorverhalten oder Verlust, entscheidet die Ground Truth. QC-Konsequenz: WARN, nicht Verwerfen. |
| „ETH0-only sitzt vollständig in `signature_len`/`signature_delta`" | Zu stark. Die identischen Fensterblöcke zeigen nur, dass Aggregatfeatures bestimmte *benachbarte* Klassen nicht trennen — 5 von 34 Zeilen. A3 Stream 15 zeigt sogar das Gegenteil: dort trägt der Fensterblock die Anomalie, die die Signatur nicht trägt. |
| „Der Skew ist eine feste Eigenschaft der Aufnahmekette" | Nicht haltbar. Nach Ausschluss der Anomalie aus dem Fit: −150,9 vs. −169,9 ppm, Konfidenzintervalle überlappen nicht. Die frühere Übereinstimmung war ein Artefakt des kontaminierenden Punkts. |
| Abnahmekriterium „Skew bleibt bei ≈ −151 ppm" | Falsch gestellt. Der Ausschluss des anomalen Streams *soll* die Schätzung verschieben. Richtiges Kriterium ist die Residuengröße — die hat sich verbessert (median \|.\| 5,73 → 1,29 ms, max 34,3 → 2,21 ms). |
| „ABL-11: `eth_ablated` RF pooled 0,876, `zigbee` RF 0,819, 75/1775 geänderte Vorhersagen" | **Falsch — Umgebungsartefakt, zum zweiten Mal dieselbe Fehlerart.** Richtig sind ihre lokal reproduzierten 0,890 / 0,827 / 70. Beweis: `zigbee` wird von ABL-11 nicht berührt und muss identisch bleiben; ihre FULL und ABL-11 liefern beide 0,826768, meine Rechnung 0,818884. Direkter Vergleich: 7 von 1775 Vorhersagen unterschiedlich, alle im Random Forest (sklearn 1.8.0 hier vs. andere Version dort). **Regel: eigene Zahlen nie in die Arbeit übernehmen; vor jeder Richtungsaussage eine von der Änderung unberührte Invariante gegenprüfen.** |
| „Die all-eth0-Merkmale beeinflussen vor allem LogReg; der Random Forest ist robust gegen sie" | **Für RF nicht belegt.** Kontrolle mit je 11 zufälligen anderen Merkmalen (5 Ziehungen): RF ändert 6–12 Vorhersagen, ABL-11 ändert 9 — mitten im Kontrollbereich. LogReg dagegen 49 gegen Kontrolle 10–23, also klar spezifisch; SVM 15 gegen 6–11, knapp. Richtig: „RF ist allgemein unempfindlich dagegen, *welche* 11 von 33 ETH-Merkmalen entfernt werden." |
| „Sniffer-Verlustrate 2,39 % in E-W-D run01" | **Zu unpräzise.** Alle neun fehlenden `wpan_seq` haben einen verwaisten ACK derselben Sequenznummer — der Koordinator hat sie quittiert, sie kamen an. Richtig: **Funkverlust 0 von 377, Aufzeichnungslücke des Sniffers 9 von 377 = 2,39 %.** Der ACK-Strom liefert damit ein Null-Funkverlust-Zertifikat. Formulierung in der Arbeit entsprechend trennen. |
| „Der Skew in run02 liegt bei ≈ −105 ppm und ist damit erneut deutlich verschieden" | **Falsch — mein eigener Fit war kontaminiert.** Der RANSAC-Fit der Pipeline liefert −166,139 ppm (23/24 Inlier, Residuum median 2,0 ms). Mein Grobfilter hatte den readiness-verzögerten letzten Paarungspunkt (evt026) drin gelassen; als zeitlich letzter Punkt zieht er die Steigung maximal. Richtig ist: E-W-B run01 −167,408 und run02 −166,139 stimmen auf **1,3 ppm** überein, A3 liegt 3,7 ppm daneben. Lehre: eine Grobschätzung ohne den Ausschlussmechanismus aus Punkt 14 nicht als Befund melden. |
| „Regimegrenze: Schließen vor (Öffnungs-Vibration + 30,0 s) → 4 Nachrichten. In Hold-Zeit ≈ 31,7 – 32,3 s. Der 28-s-Trial hat 2,57 s Marge" | **Falsch, und die Marge war um eine Größenordnung überschätzt.** Widerlegt durch run02 Trial 2: Schließen 1,91 s **vor** dem fälligen Restore, trotzdem 6 Nachrichten. Maßgeblich ist der Schließ-**Stoß** (Zu + 1,7 – 2,4 s), nicht der Kontakt. Korrekte Grenze: `hold_event > 30,01 s + (δ_auf − δ_zu)`, also **30,0 ± 0,7 s**. Die reale Marge des 28-s-Trials betrug in run01 nicht 2,57 s, sondern ca. **0,2 – 0,6 s** — er war immer ein Münzwurf. Ich hatte den Mechanismus aus zwei Trials extrapoliert, statt die Zustandslogik des Sensors zu prüfen. |
| Frühere Falschalarmrate „0/Tag für den Cross-Layer-Zweig" | Gilt nur mit korrigiertem Skew. Ohne Skew-Korrektur paart über 24 h nichts mehr. |

Ebenfalls festgehalten: der **erste Klassifikationstest war zirkulär** — die
semantischen Zigbee-Features (`zs_alarm1`, `zs_alarm2`, `zs_wert`, `zs_dev748c`)
kodierten das Label. Ehrliche Ergebnisse nach Neuaufbau mit Labels aus
`labels.csv`: 0,973 (Zigbee entschlüsselt), 0,960 (Zigbee Metadaten),
1,000 / 0,000 (ETH0-only in B/D vs. A/C).

Weiterhin: die vermeintlichen WAN-Spitzen in der Superposed-Epoch-Analyse waren
**Aliasing** des 10,001-s-Keepalives mit dem regelmäßigen Trial-Abstand. Nach
Entfernen des Keepalive-Endpunkts verschwanden sie.

---

## 8. Empfehlungen für weitere Aufnahmen

1. **Hold-Zeiten 5 / 15 / 60 s** für den Robustheitssatz (nicht 5/15/35 —
   35 s liegt zu dicht an der Regime-Grenze von ~30 s + Handhabungszuschlag).
   Hauptdatensatz mit einheitlichem Hold.
2. **E-W-A und E-M-C wiederholen.**
3. **+30 s Nachlauf** bei allen E-W-Runs (sonst endet die Aufnahme mitten im
   letzten Long-Poll-Zyklus → `end_incomplete`).
4. **Wiederholungssessions:** 3× Arm B, je 1 weitere für D/A/C, 10 statt 5 Trials.
5. **7-Tage-Baseline** — vorher Punkt 5 aus §6 lösen, sonst ist sie nicht
   cross-layer-joinbar.
6. **Subscription-Erneuerung des Long-Polls fixen.**
7. QC-Kriterium `api8444_during_failure == 0` ersetzen — es ist falsch, weil die
   halboffene Verbindung des SHC einen echten Zustellversuch erzeugt.

---

## 9. Fallstricke fürs Training (Schritt 6/7)

1. **Zirkelschluss vermeiden.** Kommt das Label aus der API (also aus demselben
   Kanal), müssen *alle* signaturäquivalenten Spalten raus — **neun, nicht
   sieben**:
   `eth_signature_len`, `eth_signature_delta`, `eth_signature_packet_len`,
   `eth_signature_after_597_raw`, `eth_signature_abs_delta`,
   `eth_server_payload_delta_from_empty`, `eth_server_payload_sum`,
   `eth_server_bytes_after_last_597`,
   sowie die Join-Duplikate `matched_eth_signature_len` / `_delta`.

   **Zusätzlich, und leicht zu übersehen:** `eth_server_data_len_mean` und
   `eth_server_data_len_std` sind algebraische Ableitungen von
   `eth_server_payload_sum` (mean = payload_sum / server_data_packet_count,
   Nenner ≈ 11 bei jedem regulären Stream). Sie nehmen über 34 Trainingszeilen
   nur **5 verschiedene Werte** an und bilden 1:1 auf die Klassen ab:

   | Klasse | `data_len_mean` | `data_len_std` |
   |---|---|---|
   | Fenster_Auf | 546,4545 | 547,5946 |
   | Fenster_Zu | 546,6364 | 547,5383 |
   | Erschuetterung_An | 551,5455 | 546,2449 |
   | Erschuetterung_Aus | 551,0000 | 546,3670 |

   Der fünfte Wert (606,70 / 845,04) ist der koaleszierte Stream 20 aus E-W-B.

   **Prüfkriterium für weitere Kandidaten:** nicht „Wert bestimmt Klasse
   eindeutig" — bei n=34 erfüllt das jede kontinuierliche Größe trivial
   (Gegenprobe: 6 Zigbee-Features bestehen denselben Test). Das richtige
   Kriterium ist **wenige diskrete Werte, die deterministisch auf die Klasse
   abbilden**.
2. **Zeitliche Zuordnung prüfen.** Bei 1,7-s-Abständen (Kontakt→Vibration) ist
   ein Off-by-one in der Label-Zuordnung leicht möglich und schwer zu bemerken.
3. **`0x748c` ist nicht eindeutig auf eine Klasse abbildbar** — der Knoten
   trägt ShutterContact *und* VibrationSensor. Die Klassentrennung muss aus
   `labels.csv` kommen.
4. **Ablation mit/ohne `dt_prev`/`dt_next`** ist Pflicht, nicht optional — eigene
   Tabelle in der Arbeit. Einordnung der dt-Größen:

   | Größe | Herkunft | im Modell |
   |---|---|---|
   | ~2 s Kontakt→Vibration | Gerätecharakteristik | behalten |
   | ~30 s Auto-Restore | Gerätecharakteristik | behalten |
   | ~60 s zwischen Trials | Messprotokoll | ausschließen |
   | ~15 s / 3–5 s bis Fenster_Zu | Nutzer/Design | behalten + Ablation |

5. **Fehlalarmboden Zigbee-only:** die 2-h-Supervision-Reports erzeugen ~12
   Fehlalarme pro Tag. Cross-Layer: 0.
6. **`derived_sequence`-Labels dürfen nicht auf `valid = True` gesetzt werden,
   solange dt-Features im Satz sind.** Die Ableitungsregeln nutzen genau die
   Intervalle, die als Features kandidieren (0,5–5,5 s Follow-up,
   25–40 s Restore ≈ `zb_dt_to_prev_52B_s`). Ein derived-Label ist damit eine
   Funktion von dt_prev.
7. **25 von 99 Manifest-Features sind im Trainingssatz konstant** — darunter der
   gesamte Terminierungsblock (`eth_has_client_rst`, `eth_regular_end_31`,
   `eth_abnormal_termination`, `eth_server_non31_after_client_fin_count`) und
   `has_eth_followup`. Das ist logisch: `valid_for_training = True` schließt die
   Ausfallphase aus, also sind genau die **IDS**-Merkmale konstant. Effektive
   Setgrößen: `eth_ablated` 50 → 30, `crosslayer_ablated` 96 → 69.
   Event-Klassifikator und IDS brauchen getrennte Spaltenlisten.
8. **Zwei vorwärtsschauende Features:** `zb_dt_to_next_52B_s` und
   `zb_poll_iat_after_anchor_s`, dazu das gesamte +7-s-Post-Fenster. Der
   Klassifikator ist damit inhärent retrospektiv. Für Offline-Klassifikation in
   Ordnung, aber daraus **keine Online-Detektionsleistung ableiten**.
9. **p ≫ n.** 34 Trainingszeilen, 4 Klassen, bis zu 94 Features. Jede
   Genauigkeitszahl aus diesem Stand ist varianzdominiert — der Smoke-Test prüft
   die Verkabelung, nicht die Leistung.
10. **Die derived-Regeln decken nur das 4-Nachrichten-Regime ab.** Auf E-W-B
   (6 Nachrichten) angewandt würden sie das erste `Erschuetterung_Aus`
   übersehen, weil es 30 s nach `An` und damit **vor** dem `Fenster_Zu` liegt.
   Dort greift der Fallback „25–40 s nach Fenster_Zu" auf die falsche Meldung.
   Kein aktuelles Problem (E-W-B nutzt die API), aber vor einer Anwendung auf
   lange Hold-Zeiten zu korrigieren.

---

## 10. Argumentationslinie für den Cross-Layer-Zweig

Zwei **unabhängig gemessene** Argumente, die zusammen stärker sind als jedes
einzeln:

1. **Supervision-Reports** → Zigbee-only produziert ~12 Fehlalarme/Tag,
   Cross-Layer 0. *Senkt die Falsch-Positiven.*
2. **A3-PILOT** → Zigbee-only erkennt den Ausfall gar nicht (die Frames sehen
   normal aus, inkl. Frame-Counter-Monotonie), Cross-Layer erkennt 4/4.
   *Senkt die Falsch-Negativen.*

Der A3-Befund ist gerade deshalb stark, weil die Zigbee-Seite unauffällig
bleibt und die Anomalie erst auf der 8444-/Cross-Layer-Ebene entsteht.

---

## 11. Rolle des Long-Poll-Clients (Entscheidung 24.08.2026)

**Festlegung: der Long-Poll-Subscriber bleibt auf dem Pi.**

Befund, der die Frage ausgelöst hat: einziger 8444-Client ist `192.168.4.1`,
also der Pi. Die 43 TCP-Streams des neuen Runs entsprechen 1:1 den 43
Long-Poll-Antworten des Ground-Truth-Skripts. Der ETH-Seitenkanal existiert
folglich nur, solange dieser Client läuft.

### Drei Rollen, die auseinandergehalten werden müssen

| Rolle | Funktion | Zulässig im IDS-Betrieb |
|---|---|---|
| Subscriber | erzeugt den TCP/8444-Verkehr, übernimmt die Rolle der Bosch-App | **ja** — ohne ihn gibt es keinen ETH-Kanal |
| Ground Truth | liest den JSON-Inhalt, erzeugt Labels | nur offline, bei Aufnahme und Evaluation |
| Entscheidungspfad | Inhalt fließt in die Erkennung | **nie** |

Nur Rolle 3 wäre ein Fehler. Maßgeblich ist nicht, *wo* der Client läuft,
sondern *was der Detektor konsumiert*.

### Auflagen, die aus der Entscheidung folgen

1. **Zwei getrennte Prozesse mit Einbahnstraße.** Der Subscriber schreibt
   JSONL auf Platte; der Detektor liest diese Datei zur Laufzeit **nie**.
   Beides in einem Skript wäre nicht mehr überprüfbar zu trennen.
2. **Eine Behauptung fällt weg.** „Der Detektor braucht keinen
   Zigbee-Netzwerkschlüssel" bleibt gültig. „Der IDS-Host braucht keinerlei
   Credentials" wird **falsch** — der Pi hält ein SHC-Client-Zertifikat für
   die Subscription. Die beiden Aussagen in der Arbeit strikt trennen.
3. **Selbstbeeinflussung messen.** Der Re-Arm-Abstand zwischen zwei Streams
   ist clientseitig bestimmt (aktuell Median 0,146 s, Kanal 99,35 % offen).
   Unter Last der Feature-Extraktion kann er sich verschieben und damit die
   Features verändern. Beim Prototypbetrieb auf dem Pi nachmessen und mit
   diesen Referenzwerten vergleichen.
4. **Client- vs. serverbestimmte Features kennzeichnen.**

   | serverbestimmt (übertragbar) | clientbestimmt (nur für diesen Client gültig) |
   |---|---|
   | `signature_len`, `signature_delta` | Lücke zwischen zwei Streams |
   | 597-B-Marker, Zykluslänge 31,3 s | Verbindungsaufbauzeiten, TLS-Handshake-Timing |
   | Empty-Baseline 159 B | alles aus `eth_gap_*` abgeleitete |

   Mit einer echten Bosch-App im Netz sähen die clientbestimmten Größen anders
   aus. Das ist eine External-Validity-Grenze und gehört in einen Satz in der
   Diskussion.

### Formulierung für die Arbeit

> Der Long-Poll-Client übernimmt im Testbed die Rolle der
> Bosch-Smartphone-App und erzeugt den TCP/8444-Verkehr, der für die
> Cross-Layer-Analyse ausgewertet wird. Er läuft aus praktischen Gründen auf
> demselben Host wie der Sniffer, ist aber ein eigenständiger Prozess ohne
> Rückkanal zum Detektor. Die entschlüsselten API-Antworten werden
> ausschließlich zur Erzeugung der Ground Truth verwendet und stehen dem
> Detektor zur Laufzeit nicht zur Verfügung. Für eine produktive Installation
> wäre der Subscriber ein beliebiger regulärer API-Client im Netz.

---

## 12. Review `capture_event_final_v8.sh` (24.08.2026)

**Gap-Plan stimmt exakt mit der Tabelle überein**, alle acht Runs Wert für Wert
geprüft. Hold-Plan unverändert. Die Laufzeit reicht in allen acht Fällen:

| Run | Mindestdauer (45 Vorlauf + Holds + Gaps + 60 Nachlauf) | Reserve bei `DURATION = 1090 s` |
|---|---|---|
| E-W-B:1 | 673 s | 417 s |
| E-W-B:2 | 788 s | 302 s |
| E-W-B:3 | 813 s | 277 s |
| E-W-B:4 | 798 s | 292 s |
| E-W-D:1 | 793 s | 297 s |
| E-W-D:2 | 773 s | 317 s |
| E-W-A:1 | 798 s | 292 s |
| E-W-C:1 | 788 s | 302 s |

Der ungünstigste Run (B:3) hat noch 277 s Luft — kein Überlauf möglich.

**Wirkung des Gap-Plans.** Das letzte Ereignis eines Trials (`Erschütterung_Aus`)
liegt konstant ~32,4 s nach dem Schließen. Damit gilt
`dt_to_prev(Fenster_Auf) = Gap − 32,4 s`, also **57,6 – 117,6 s** statt bisher
59,3 – 65,7 s. Der Protokoll-Konfundierer aus Schritt 4 ist damit erledigt.

Wichtig zur Einordnung: `dt_to_prev ≈ 30–32,4 s` bleibt ein nahezu perfekter
Indikator für `Erschütterung_Aus`, und `≈ 1,7–2,5 s` für `Erschütterung_An`.
Das ist **kein** Konfundierer, sondern echte Geräte-Physik (Restore-Konstante
bzw. Kontakt→Vibration) und darf so bleiben.

### Ein Fehler: `gap_plan.csv` bleibt leer

Die Kopfzeile wird in `start_capture()` geschrieben, aber in
`run_event_sequence()` wird **nie** eine Datenzeile angehängt.
`prev_window_close_epoch` wird gesetzt und danach nie gelesen — genau das
verrät die vergessene Stelle.

Patch, direkt nach `log_label "window_open" "${t}" "${open_epoch}"` einfügen:

```bash
                if [ "${t}" -gt 1 ] && [ -n "${prev_window_close_epoch}" ]; then
                    local gap_planned="${WINDOW_GAPS[$((t-2))]}"
                    local gap_actual
                    gap_actual=$(awk -v p="${prev_window_close_epoch}" -v o="${open_epoch}" \
                        'BEGIN { printf "%.3f", o-p }')
                    echo "${ID},${RUN},$((t-1)),${gap_planned},${prev_window_close_epoch},${open_epoch},${gap_actual}" \
                        >> "${GAP_PLAN}"
                    echo "   📝 Gap nach Trial $((t-1)): geplant ${gap_planned}s | gemessen ${gap_actual}s"
                fi
```

Der Ist-Gap wird systematisch etwas größer als der Sollwert sein, weil nach dem
Schließen noch `check_trigger_frame` läuft und danach die Reaktionszeit auf den
Open-Prompt dazukommt (im alten Run: 90 s geplant → 91,5 – 97,7 s realisiert).
Das ist unschädlich und wird durch die Spalte `gap_actual_capture_s` sauber
dokumentiert — sobald sie denn geschrieben wird.

### v9 — abgenommen (24.08.2026)

`bash -n` sauber. Das Diff v8 → v9 enthält **ausschließlich** die drei
beabsichtigten Änderungen, keine Nebenwirkungen.

1. **Gap-Schreiben korrekt.** Der Block sitzt richtig (nach dem
   `window_open`-Label, Gap wird beim *nächsten* Open bestimmt),
   `WINDOW_GAPS[t-2]` passt zur Spalte `after_trial = t-1`. Nachgestellt mit
   den echten run01-Epochen: 4 Zeilen, `after_trial` 1–4, Ist-Gaps
   92,187 / 97,648 / 91,515 / 91,691 s gegen Soll 90 / 130 / 105 / 150.
2. **QC-Schwelle** jetzt `raw < expected_events` → WARN, mit dem richtigen
   Hinweistext (Ground Truth prüfen, nicht verwerfen).
3. **Hold-Regime explizit** über `case 5|15|28 → 4` / `40|120 → 6` statt
   `h < 31`. Sachlich besser: 31 s war nie eine Naturkonstante, die reale
   Bedingung ist „Schließen vor Öffnungs-Vibration + 30,006 s" (§3.5).
   Unbekannte Hold-Werte erzeugen jetzt eine sichtbare Warnung statt still
   ins Lang-Regime zu rutschen.

Kosmetisch: `MIN_WINDOW_EVENT_ANCHORS=20` (Zeile 72) ist seit v9 tot und
könnte später als „Schwelle 20" fehlgelesen werden — entweder löschen oder
den Kommentar anpassen.

---

## 13. Review `attach_ground_truth_v6.py` (24.08.2026)

**Der Ansatz ist richtig und meine Empfehlung war zu grob.** Globale
Rangpaarung bricht bei A3, wo während der Failure-Phase API-Ereignisse fehlen —
alle Post-Control-Paare würden verschoben. Monotones Sequenzmatching mit
erlaubten Skips ist die korrekte Verallgemeinerung.

**DP nachgerechnet.** Mit den echten E-W-B-Daten reproduziert das Verfahren die
Rangpaarung, sowohl bei `--api-tolerance 3.0` als auch bei `1.5`
(22 Paare, Σ|Δ| = 4,285 s). Die DP-Mechanik ist korrekt: Relaxationsreihenfolge
zeilenweise ist zulässig (alle Übergänge erhöhen i oder j), `dp[n][m]` ist der
Optimalwert, das Backtracking ist deterministisch durch `action_priority`, und
beide Zusicherungen (Monotonie, 1:1-Rangfall) greifen richtig.

### Der eine substanzielle Verbesserungsvorschlag: **vorzeichenbehaftete Toleranz**

`abs(delta) <= tolerance` ist symmetrisch, aber die Physik ist es nicht.
`gt_api_delta_s = anchor − api_epoch` ist in **allen 22 Fällen negativ**
(−1,251 … −0,063 s): der SHC kann eine Meldung nie ausliefern, *bevor* der
Sensorframe auf der Luft war. Ein Paar mit `api_epoch < anchor` ist physikalisch
unmöglich, wird vom aktuellen Kriterium aber akzeptiert.

Das ist nicht akademisch, sobald Skips erlaubt sind:

> `E1` bei t = 0 ist readiness-verzögert, seine API-Meldung kommt bei t = 1,25.
> `E2` bei t = 1,70 hat **keine** API-Meldung (Failure-Phase).
> Beide Zuordnungen liefern Matchzahl 1; die Distanzminimierung wählt
> `API → E2` (0,45 s) statt `API → E1` (1,25 s). **Falsch.**

Eine kleinere Toleranz hilft dagegen **nicht** — bei 1,5 s und bei 1,0 s bleibt
die falsche Zuordnung die kürzere. Die vorzeichenbehaftete Schranke schließt sie
dagegen vollständig aus, weil `API → E2` bedeuten würde, dass die Meldung
0,45 s vor dem Sensorframe eintraf.

```python
# statt:  if abs(delta) <= tolerance:
if -tolerance <= delta <= API_FORWARD_SLACK_S:   # z. B. 0.05
```

Alle 22 realen Paare bleiben zulässig (max. Δ = −0,063 s), alle physikalisch
unmöglichen fallen weg. **Ausnahme:** bei `LatestMotion` mit
`api_time_kind == "device_timestamp"` gilt die Regel nicht — das ist die
Geräteuhr, nicht die Empfangszeit. Dort weiter symmetrisch prüfen.

Zusätzlich als Verteidigung in der Tiefe: `--api-tolerance` von 3,0 auf ~1,5 s
senken. Bei 3,0 s liegen **12 von 22** API-Ereignissen im Toleranzbereich von
mehr als einem Anker, bei 1,5 s nur noch **1**. Die Monotoniebedingung trägt
derzeit also praktisch die gesamte Last allein.

### Zwei Codebefunde

1. **`assign_context()` ruft `phase_for_event()` auf, das nirgends definiert
   ist.** Die Funktion wird von `main()` nicht benutzt (dort läuft
   `assign_initial_context`), es fliegt also heute nichts. Als Blindgänger
   trotzdem löschen — sonst gibt es beim nächsten Refactoring einen
   `NameError`.
2. **`apply_sequence_fallback()`, Abschnitt 1** filtert auf
   `str(r["gt_source"]) == "manual_direct"`. Sobald API-GT vorhanden ist, steht
   dort aber `manual_direct+api_longpoll`, der Abschnitt feuert also nie. Die
   Abschnitte 2a/2b filtern konsistenterweise gar nicht nach Quelle. Fix:
   `if "manual_direct" in str(r["gt_source"])`. Heute folgenlos (bei
   vollständiger API-GT ist ohnehin nichts unbeschriftet), aber in einem Run
   mit *teilweiser* API-GT verhält sich die Ableitung sonst überraschend.

Die Einordnung der Bezeichnung ist übernommen: `376/378/432/426` ist eine
**deterministische Signatur-Lookup-Baseline**, kein gelerntes Modell.

### v7-Lauf auf E-W-B run01 (24.08.2026)

`labeled_events.csv` ist **inhaltlich identisch** mit dem v5-Ergebnis — kein
einziges Label hat sich geändert. Genau das ist bei einem vollständig
beobachteten 1:1-Run das richtige Ergebnis: die Umstellung ist eine
Robustheitsmaßnahme, keine Verhaltensänderung.

Die neue `ground_truth_api_matching_qc.csv` ist das Audit-Artefakt, das bisher
gefehlt hat: 22/22 gematcht, `api_rank_node == event_rank_node` durchgängig,
beide Zeitreihen monoton, `delta_s == event_epoch − api_epoch`, und alle
Klassen stimmen mit `labeled_events.csv` überein.

**Empirische Bestätigung der Vorzeichenregel:** alle 22 `delta_s` sind negativ,
Spanne −1,250913 … **−0,063487 s**. Kein einziges Paar liegt auf der positiven
Seite. Eine Schranke `−tol ≤ delta ≤ +0,05 s` würde also jedes reale Paar
akzeptieren. `api_time_kind` steht jetzt in der Tabelle — genau die Spalte, die
man braucht, um `device_timestamp`-Zeilen (LatestMotion) von der Regel
auszunehmen.

**Code v7 geprüft (24.08.2026).** Alle drei Punkte sind sauber umgesetzt:
vorzeichenbehaftete Schranke `-tolerance <= delta <= forward_slack` mit
`device_timestamp`-Ausnahme, `assign_context()`/`phase_for_event()` entfernt,
`"manual_direct" in str(...)` im Sequenz-Fallback, `api_time_kind` in der
QC-Tabelle. `py_compile` sauber, keine undefinierten Aufrufe, keine toten
Funktionen mehr.

**Aber: die Rückwärtstoleranz wurde auf 1,5 s gesenkt, und das ist zu eng.**
Größtes beobachtetes `delta` ist −1,250913 s → nur **0,249 s Reserve**.
Der Schutz gegen die Fehlzuordnung, wegen der die Vorzeichenregel eingeführt
wurde, kommt **ausschließlich vom `forward_slack`**, nicht von der
Rückwärtsschranke: das Gegenbeispiel (`API → E2` mit delta = +0,45 s) wird
bei jeder Rückwärtstoleranz blockiert. Nachgerechnet: 1,5 / 2,5 / 3,0 s
liefern auf E-W-B identisch die Rangpaarung.

> Empfehlung: `--api-tolerance 3.0 --api-forward-slack 0.10`.
> Kostet keine Sicherheit und schafft Reserve für A3, wo der Long-Poll gestört
> ist und das erste Post-Failure-Ereignis verspätet ankommen kann.

**Ungetestet und riskant: der `device_timestamp`-Pfad.** Bei `LatestMotion`
stammt `api_epoch` aus `latestMotionDetected`, also von der **SHC-Uhr**, und
wird symmetrisch gegen `zigbee_anchor_ts_aligned` geprüft — das liegt auf der
eth0-Capture-Uhr. 1,5 s symmetrisch ist eine Annahme, kein Messwert; bislang
ist kein einziger E-M-Run durch diesen Pfad gelaufen. Liegt der Uhrenversatz
darüber, bleiben **alle** Bewegungsereignisse stumm unmatched (sie tauchen nur
in `ground_truth_unmatched_api.csv` auf). Beim ersten E-M-Run zuerst die
`delta_s`-Verteilung für `api_time_kind == "device_timestamp"` in der
QC-Tabelle ansehen, bevor man dem Fenster traut; ggf. eigener Parameter.

### v8 — ein echter Fehler, der A3 zum Absturz bringen wird

Übernommen: `--api-tolerance` zurück auf 3,0 s, und eine eigene QC-Ausgabe für
`device_timestamp`-Ereignisse mit Warntext. Beides richtig.

**Neu gefunden: die Monotonie-Zusicherung ist zu streng und wirft einen
`RuntimeError`, sobald zwei API-Ereignisse denselben Zeitstempel haben.**

```python
if not (api_ts > last_api_ts and event_ts > last_event_ts):
    raise RuntimeError(f"Nicht-monotones API-Matching für Knoten {node}.")
```

`api_epoch` ist bei `received_epoch` die **Empfangszeit der Long-Poll-Antwort**.
Liefert eine Antwort **zwei** Ereignisse desselben Knotens, tragen beide exakt
denselben Wert — und die zweite Zusicherung schlägt fehl. Dasselbe gilt für
zwei `LatestMotion`-Einträge mit identischem `latestMotionDetected`.

Nachgestellt, beide Fälle brechen ab:

```
RuntimeError: Nicht-monotones API-Matching für Knoten 0x748c
RuntimeError: Nicht-monotones API-Matching für Knoten 0x7995
```

In E-W-B run01 tritt das nicht auf — dort enthält **jede** Antwort höchstens
ein Ereignis (21 leer, 22 mit genau einem). Aber genau der Fall, für den das
Skip-Matching gebaut wurde, erzeugt ihn: wenn der Long-Poll nach einer Störung
wieder aufsetzt, liefert der SHC die aufgestauten Zustandsänderungen
zusammen — **A3 ist der wahrscheinlichste Kandidat.**

Fix, einzeiliger:

```python
if not (api_ts >= last_api_ts and event_ts > last_event_ts):
```

Zeitgleichheit auf der API-Seite ist legitim; die Nichtkreuzung garantiert
ohnehin schon die Indexreihenfolge des DP, nicht der Zeitstempelvergleich.
Getestet: der Fix behebt beide Fälle und lässt E-W-B unverändert (22 Paare,
Rangpaarung).

**Kleinigkeit:** die neue `device_timestamp`-QC-Zeile wird ausgegeben, *bevor*
der Block „Ground-Truth-Anbindung ======" beginnt — sie steht als lose Zeile
über der Kopfzeile. Print ans Ende des Blocks verschieben.

**Optionale Vereinfachung** (kein Muss): für `LatestMotion` ebenfalls
`received_epoch` als Matching-Schlüssel verwenden und `latestMotionDetected`
nur als informative Spalte mitführen. Dann liegt der gesamte Matcher auf einer
einzigen Uhr, die Vorzeichenregel gilt auch dort, und das Uhrenversatz-Problem
verschwindet ganz.

**Kosmetik für den Anhang:** Der Kopf-Docstring nennt weiterhin
`attach_ground_truth_v6.py` und „Schritt 6 der IDS-Pipeline (v6)", das
Beispielkommando ebenfalls v6, und in der Kommentarzeile vor
`monotonic_api_matches(...)` steht „reihenfolgeerhaltendes
reihenfolgeerhaltendes".

**Was der E-W-B-Run nicht prüfen kann.** Ob die Vorzeichenschranke wirklich
greift, lässt sich aus den Ausgaben nicht ablesen: bei vollständigem 1:1-Matching erzwingt schon die Maximierung der
Matchzahl das richtige Ergebnis. **Der eigentliche Testfall ist A3** — dort
fehlen während der Failure-Phase API-Ereignisse, dort greifen Skips, und dort
zeigt sich, ob die Distanzminimierung eine Zuordnung verschiebt. Erwartung für
A3: 8 gematchte Events, 4 unmatched (Failure-Phase),
`ground_truth_unmatched_api.csv` leer, und in der QC-Tabelle sichtbare
Rangsprünge zwischen `api_rank_node` und `event_rank_node`.

---

## 14. Review `build_ml_dataset_v5.py` + Manifest (24.08.2026)

**Die Leckage-Gruppe aus Punkt 24 ist vollständig geschlossen.** Alle zwölf
real vorhandenen Spalten (`eth_signature_len`, `_packet_len`,
`_after_597_raw`, `_delta`, `_abs_delta`, `eth_server_payload_sum`,
`_delta_from_empty`, `eth_server_bytes_after_last_597`,
`eth_server_data_len_mean`, `_std`, `matched_eth_signature_len`, `_delta`)
sind `direct_eth_signature_excluded=True` und tauchen in **keinem** der Sets
`zigbee`, `eth_ablated`, `crosslayer_*` auf. `eth_signature_len` steht allein
in der Lookup-Baseline. Die drei übrigen Spalten der Gruppe
(`raw_server_pos_minus2_len`, `server_pos_minus2_len`,
`server_payload_sequence`) existieren in `labeled_events.csv` gar nicht mehr —
sie bleiben in `eth8444_streams.csv` stehen.

Weiter nachgerechnet und korrekt:

- `constant_in_train_reference`: **0 Abweichungen** über alle 112 Zeilen.
- Setgrößen konsistent: 79 = 43 (`zigbee`) + 33 (`eth_ablated`) + 3
  Cross-Layer-Timing; 77 = 41 + 33 + 3.
- `ids` = 20 = 16 `ids_only` + `crosslayer_residual_s`,
  `eth_eth_window_packet_count`, `eth_eth_8444_packet_count`,
  `eth_signature_since_stream_start_s` — bewusst **nicht** disjunkt, wie
  vereinbart.
- `zb_anchor_node` ist aus `master` draußen und als `device_id_excluded`
  dokumentiert, `pair_status` sauber ausgeschlossen.
- **Kein Feature trennt die vier Klassen über disjunkte Werteintervalle** —
  in keinem der vier Trainingssets. Der ETH-Kanal ist damit tatsächlich
  abliert.

### Zwei Inkonsistenzen

**1. Die Ausschlussmarkierung von `eth_signature_since_stream_start_s` ist
wirkungslos.** Exakt nachgerechnet (max. Abweichung 1e-09):

```
eth_signature_since_stream_start_s = since_stream_start_s + crosslayer_residual_s
```

Beide Summanden stehen in `crosslayer_with_event_dt` und
`crosslayer_no_event_dt`; die Summe ist `event_classifier_excluded=True`.
Das Feature ist in den Cross-Layer-Sets also rekonstruierbar. Entweder einen
der beiden Summanden aus den Cross-Layer-Sets nehmen, oder den Ausschluss
fallen lassen und begründen — der aktuelle Zustand behauptet eine Trennung,
die es nicht gibt.

**2. `raw_eth_minus_zigbee_s` ist ein Zeitstempel-Proxy.** Es gilt

```
raw_eth_minus_zigbee_s − crosslayer_residual_s
    = zigbee_anchor_ts_aligned − zigbee_anchor_ts_raw
    = Offset + Skew · (t − Referenz)
```

also eine affine Funktion der absoluten Ereigniszeit. Gemessen:
**r = −1,000000** gegen die Zeit; und `raw_eth_minus_zigbee_s` allein
korreliert über die 17 sauberen Paare mit **r = −0,998** mit dem Ankerzeit­punkt.
Neben `crosslayer_residual_s` trägt es **keine zusätzliche physikalische
Information** — nur die Uhrkorrektur, und die ist eine Zeitachse.

Das ist besonders beim Merge mehrerer Runs unangenehm: Offset und Skew werden
**pro Run** geschätzt, das Feature trägt also laufspezifische Struktur.
`run_id` wird bewusst nur als Gruppe und nie als Feature benutzt — ein
Run-Proxy im Featureraum untergräbt genau die Run-Holdout-Bewertung.
Empfehlung: `raw_eth_minus_zigbee_s` aus `CROSSLAYER_EVENT_FEATURES` entfernen.
`crosslayer_residual_s` ist die physikalisch gemeinte Größe.

### v6 — beide Punkte erledigt (24.08.2026)

Das Diff v5 → v6 im Manifest betrifft **genau zwei Zeilen**, sonst nichts:

| Feature | Änderung |
|---|---|
| `raw_eth_minus_zigbee_s` | aus beiden Cross-Layer-Sets entfernt, `event_classifier_excluded=True` |
| `since_stream_start_s` | aus beiden Cross-Layer-Sets entfernt, jetzt `ids=True`, `readiness_diagnostic=True`, `event_classifier_excluded=True` |

Nachgerechnet: `crosslayer_with_event_dt` = 77 = 43 + 33 + **1**,
`crosslayer_no_event_dt` = 75 = 41 + 33 + 1; einzige reine Cross-Layer-Spalte
ist `crosslayer_residual_s`. `ids` = 21, `readiness_diagnostic` = 2 — passt zur
Konsole. `constant_in_train_reference` weiterhin 0 Abweichungen, Leckage-Gruppe
weiterhin vollständig draußen, **kein Einzeltrenner** in irgendeinem Set, und
**kein Feature im Cross-Layer-Set korreliert über |r| = 0,85 mit der absoluten
Ankerzeit** — der Zeitproxy ist weg.

**Preis der konservativen Lösung, bewusst hinnehmen.** Die Cross-Layer-Arme
bestehen jetzt aus „Zigbee + ETH konkateniert + **eine** echte Cross-Layer-Zahl".
Falls die Arbeit argumentiert, dass Cross-Layer besser ist als Einzelschicht,
kommt der Unterschied fast vollständig aus der Konkatenation, nicht aus einer
Cross-Layer-Beziehung. Das gehört so gesagt, nicht impliziert.

Der Verlust ist inhaltlich klein: `since_stream_start_s` überlappt zwischen den
Klassen stark (An 0,67–2,36 s, Aus 0,88–29,90 s, Auf −0,03–28,19 s,
Zu 4,19–31,12 s) und trug ohnehin kaum Klasseninformation. Die Alternative wäre
gewesen, `since_stream_start_s` zu behalten und stattdessen den Ausschluss von
`eth_signature_since_stream_start_s` fallen zu lassen — ebenfalls vertretbar,
aber weniger konservativ.

### Kleinigkeit

Die `retrospective_feature_warning` im JSON ist inhaltlich richtig, spricht
aber nur von „Zigbee event features". Die `eth_eth_window_*`-Blöcke verwenden
dasselbe Fenster `[−3 s, +7 s]` um die Signaturzeit und sind genauso
retrospektiv. Den Satz auf beide Seiten ausdehnen.

---

## 15. Review `train_ml_smoketest_v1.py` (24.08.2026)

**Methodisch richtig aufgesetzt.** Leave-One-Trial-Group-Out über
`trial_group_id`; Imputer, `VarianceThreshold` und Scaler stecken in der
Pipeline und werden je Fold neu gefittet; Metriken kommen aus **gepoolten**
Out-of-Fold-Vorhersagen statt aus gemittelten Fold-Accuracies; Dummy-Baseline
vorhanden; Confusion-Matrix wird geschrieben; ein Fold, dem im Training eine
Klasse fehlt, bricht hart ab. `META_COLUMNS` deckt exakt die elf Spalten ab,
die `base_metadata()` schreibt — es rutscht keine Metadatenspalte ins X.

**End-to-End ausgeführt** (Datasets aus `labeled_events.csv` + v6-Manifest
rekonstruiert, scikit-learn 1.8):

| Set | Dummy | LogReg | SVM-RBF | RandomForest |
|---|---|---|---|---|
| zigbee | 0,273 | 0,455 | 0,455 | **0,682** |
| zigbee_no_event_dt | 0,273 | 0,500 | 0,455 | 0,636 |
| eth_ablated | 0,273 | 0,455 | 0,409 | 0,545 |
| crosslayer_with_event_dt | 0,273 | 0,455 | 0,273 | 0,682 |
| crosslayer_no_event_dt | 0,273 | 0,455 | 0,273 | 0,545 |

(Accuracy OOF; alle fünf Folds enthalten im Training alle vier Klassen.)

**Das ist ein gesundes Ergebnis.** Die früheren 0,96 im CV kamen aus dem
`dt_prev`-Leck. Mit bereinigten Sets landet RF bei 0,68 auf 22 Zeilen — das
ist plausibel und lässt Raum für echte Verbesserung durch mehr Runs.

### Zwei Punkte

**1. `ml_eth_signature_baseline.csv` fehlt in `DATASETS`.** Nachgetragen
ergibt es SVM und RF jeweils **1,000 / 1,000 / 1,000**. Das ist der
Referenzpunkt, gegen den alle anderen Arme gelesen werden; ohne ihn hat die
Ergebnistabelle keine Obergrenze. Nebenbefund mit Argumentationswert: LogReg
kommt dort nur auf 0,500, weil eine lineare Grenze auf einer einzigen
ordinalen Größe vier Klassen nicht trennt — schönes Argument dafür, das Ding
**Lookup-Baseline** und nicht „Modell" zu nennen.

**2. `holdout_control` und `attack_eval` werden stillschweigend weggefiltert.**
`load_dataset()` behält nur `train_candidate`. Solange nur E-W-B drinsteckt,
ist das alles. Sobald A3 dazukommt, verschwinden die 8 Control- und 4
Failure-Events kommentarlos — und genau dafür gibt es die Rollen. Mindestens
eine Zeile ausgeben („N Zeilen mit Rolle holdout_control ignoriert"), besser:
nach der CV einmal auf allen `train_candidate` fitten und auf
`holdout_control` vorhersagen.

**Kleinigkeiten:** `TransformedTargetRegressor` wird importiert, aber nie
benutzt. Per-Klassen-Recall fehlt in `ml_smoketest_results.csv` (steckt in der
Confusion-Matrix, wird aber in der `internal_cv_recommendation` des
Dataset-Manifests ausdrücklich verlangt). Und p ≫ n: bei den Cross-Layer-Sets
stehen 75–77 Features 16–18 Trainingszeilen gegenüber — LogReg und SVM sind
dort kaum interpretierbar, RF ist robuster.

### Was der v2-Lauf inhaltlich sagt (24.08.2026)

Die Gesamtzahlen sind irreführend, die **Konfusionsmatrix** ist der Befund.
Random Forest, Recall je Klasse — **maßgeblich sind Selinas eigene Zahlen aus
`ml_smoketest_confusion_matrices.csv` (scikit-learn 1.9)**; meine
Reproduktion lief mit 1.8 und wich um ein bis zwei Ereignisse ab:

| Set | Ersch_An | Ersch_Aus | Fenster_Auf | **Fenster_Zu** | ergibt Acc |
|---|---|---|---|---|---|
| zigbee | 1,00 | 1,00 | 0,80 | **0,00** | 16/22 = 0,727 |
| zigbee_no_event_dt | 1,00 | 0,83 | 0,60 | **0,00** | 14/22 = 0,636 |
| crosslayer_with_event_dt | 1,00 | 0,83 | 0,60 | **0,20** | 15/22 = 0,682 |
| crosslayer_no_event_dt | 1,00 | 0,83 | 0,60 | **0,00** | 14/22 = 0,636 |
| eth_ablated | 1,00 | 0,67 | 0,20 | 0,40 | 13/22 = 0,591 |

Gegenprobe: die Klassenmittel der Recalls ergeben exakt die berichteten
Balanced Accuracies (0,700 / 0,608 / 0,658 / 0,608 / 0,567).

**Die 0,73 werden fast vollständig von den beiden Erschütterungsklassen
getragen. `Fenster_Zu` wird in den reinen Zigbee-Armen 0 von 5 Mal erkannt,
im Cross-Layer-Arm mit dt 1 von 5.**

**Und die Fehler laufen nicht nur in die Gegenrichtung:** im Zigbee-Arm gehen
von den fünf `Fenster_Zu` nur zwei nach `Fenster_Auf`, **drei landen bei den
Erschütterungsklassen**. Der Metadatenraum trennt also teilweise schon die
Ereignisfamilie Fenster gegen Erschütterung nicht. Die einfache Formel
„Zigbee sieht die Transition, aber nicht die Richtung" ist damit zu
freundlich.

Das ist kein Modellversagen, sondern Physik plus Kryptografie:

- `Erschuetterung_An` liegt 1,7–2,5 s nach einer Fenstertransition,
  `Erschuetterung_Aus` exakt 30,006 s nach `An`. Harte Konstanten → aus
  Zigbee-Metadaten trivial erkennbar.
- `Fenster_Auf` und `Fenster_Zu` sind auf der Zigbee-Ebene **dasselbe
  Ereignis**: ein 52-B-IAS-Zone-Frame desselben Knotens, gleiche Länge,
  gleicher Rhythmus. Der Unterschied steckt allein im verschlüsselten
  Statusbit. Solange das Aufnahmeprotokoll keinen künstlichen Zeitabstand mehr
  liefert, ist die **Richtung** der Fensteränderung aus Zigbee-Metadaten nicht
  rekonstruierbar.
- Auf der 8444-Seite ist sie es sehr wohl: 376 gegen 378 Byte. Die
  Lookup-Baseline erreicht deshalb 1,00.

**Das ist das stärkste Cross-Layer-Argument der ganzen Arbeit** — aber es muss
richtig formuliert werden: die Richtungsinformation *liegt* im
8444-Längenseitenkanal, sie wird dort nicht *gelernt*.

Weitere Lesarten, alle mit Vorbehalt:

- **`eth_ablated` (0,59) liegt kaum über dem Dummy (0,27) und unter `zigbee`.**
  Ohne die Signatur trägt der 8444-Verkehr fast keine Klasseninformation — die
  Aggregat-/Fensterfeatures sind nahezu leer. Der Seitenkanal *ist* die
  Signatur.
- **Cross-Layer schlägt Zigbee nicht** (0,68 gegen 0,73 mit dt, 0,64 gegen 0,64
  ohne dt). 33 nahezu informationslose ETH-Spalten zu 43 Zigbee-Spalten zu
  addieren verdünnt bei n = 22 nur. Kein Argument gegen Cross-Layer, sondern
  p ≫ n.
- **Die dt-Ablation kostet jetzt etwas** (0,73 → 0,64), früher kostete sie
  nichts. Nach der Entzerrung von Hold-Zeiten und Trial-Pausen tragen
  `dt_prev`/`dt_next` also echte, nicht redundante Information. Ob Physik oder
  Protokollrest, entscheidet erst ein zweiter Run.
- **LogReg und SVM sind bei p ≫ n unbrauchbar.** SVM fällt auf den
  Cross-Layer-Sets auf exakt den Dummy-Wert (0,273) zurück — es sagt die
  Mehrheitsklasse. Auf der Ein-Feature-Baseline erreicht SVM 1,00, LogReg nur
  0,50: eine lineare Grenze auf einer einzigen ordinalen Größe trennt vier
  Klassen nicht.

**Härteste Einschränkung:** n = 22, ein Run, fünf Folds à 4–6 Ereignisse. Ein
Ereignis sind 4,5 Prozentpunkte; der Unterschied zwischen 0,73 und 0,64 sind
**zwei Ereignisse**. Keine der Differenzen zwischen den Sets ist belastbar.
Belastbar ist nur das qualitative Muster: Erschütterung ja, Fensterrichtung
nein, Signatur perfekt.

---

## 16. A3-PILOT run01 durch die v8-Pipeline (25.08.2026)

**Alles geprüft, alles korrekt.** A3 hat außerdem drei Codepfade erstmals
ausgeführt, die E-W-B nie berührt hat.

| Prüfung | Ergebnis |
|---|---|
| Retransmission-Dedup | Frame 260 = exakte Wiederholung von 258 (seq 127, `frame_counter` 46026, 12,6 ms später). **Erstes Vorkommen behalten** ✓ |
| Framecounter | 46019–46030 lückenlos → 12 echte Ereignisse, kein Verlust |
| Abnormaler Stream 15 | Sequenz `…;597;407` ohne abschließende 31 → `signature_len = 407 − 31 = 376`, `after_597_minus_31_fin` ✓ |
| `usable_*`-Regel | Stream 15: `usable_for_event_classifier=False`, `usable_for_ids=True` ✓ |
| Empty-Baseline | aus 4 Streams (start_truncated korrekt raus), Median 31,152339339 exakt reproduziert |
| Sensorkandidaten | 9 Streams mit \|delta\| ≥ 100; Subscription 171 (Δ 12) und Leerzyklen korrekt draußen |
| API-Matcher | Rang 1–4 → 1–4, Rang 5–8 → **9–12**; vier Skips, kein Nachrutschen ✓ |
| Phasen/Rollen | 4/4/4 auf control_pre / failure / control_post, Attack-Flag exakt auf der Failure-Phase |
| `derived_sequence` | An 1,78 s nach Auf, Aus 32,44 s nach Zu — 4-Nachrichten-Regime bei 17,3 s Hold ✓ |

**Sechste Bestätigung der Readiness-Schranke.** Die zwei Nicht-Inlier des
Clock-Fits (6/8) sind exakt die beiden Paare mit
`eth_signature_since_stream_start_s` = **1,148407** und **1,150973** —
beide `Erschuetterung_Aus`, Residuum +0,1836 / +0,1831 s. Minimum über A3:
**1,148407 s**, der bisher kleinste beobachtete Wert überhaupt.

### Drei Befunde für die A3-Evaluation

**1. Das Label-Failure-Fenster deckt sich nicht mit dem beobachtbaren
Ausfall.**

| Größe | Zeit | Bemerkung |
|---|---|---|
| `client_stop_requested` | 297,137 | |
| Client-FIN auf Stream 15 | 297,944 | **+0,81 s — gute Übereinstimmung** |
| letztes 8444-Paket | 320,112 | ablaufender SHC-Zyklus + RST |
| nächster 8444-Stream | 404,187 | neue Subscription (171) |
| `failure_window_start` | 302,198 | 18,0 s **vor** dem letzten Paket |
| `failure_window_end` | 393,193 | 11,0 s **vor** der Reconnection |
| `client_start_requested` | 409,054 | **4,87 s NACH** der tatsächlichen Reconnection |

Beobachtete 8444-Lücke **84,1 s**, Label-Fenster 91,0 s, Long-Poll-JSONL-Lücke
sogar 142,2 s (294,42 → 436,66). Die Restart-Labels sind offensichtlich im
Nachhinein geschrieben worden.

> Für die IDS-Evaluation das **beobachtbare** Fenster verwenden
> (letzte 8444-Aktivität → neue Subscription) und die Labels nur als Kontext
> führen. Sonst wird Detektion gegen ein Fenster bewertet, das den Beginn des
> Ausfalls um 18 s verfehlt.

**2. `build_ml_dataset` wertet `eth_usable_for_event_classifier` nie aus.**
`evt005` hängt am abnormalen Stream (`usable_for_event_classifier=False`) und
landet trotzdem mit dessen ETH-Features im Dataset. Bei A3 unkritisch, weil die
Zeile ohnehin `attack_eval` ist — in einem normalen Run mit einem abnormalen
Stream liefe sie still ins Training. Die Spalte existiert, sie wird nur nicht
benutzt.

**3. Fehlende ETH-Features sind das Anomaliesignal — der Median-Imputer
löscht es.** `evt006/007/008` haben `has_eth_followup=False` und alle `eth_*`
leer. `SimpleImputer(strategy="median")` füllt sie mit dem Trainingsmedian,
also mit „normal". Genau die *Abwesenheit* der Zustellung ist aber der Beleg.
`has_eth_followup` überlebt in `ml_ids.csv`, in den Cross-Layer-Sets ist die
Missingness weg. Für die Angriffsauswertung `SimpleImputer(add_indicator=True)`
verwenden oder ein Modell mit nativer NaN-Behandlung.

**Nebenbefund.** `evt005` hat `raw_eth_minus_zigbee_s = −5,2 ms`: die
ETH-Signatur liegt **vor** dem Zigbee-Anker, während alle anderen Paare bei
+10 … +48 ms liegen (Residuum −40,6 ms bei 1,3 ms Fit-Streuung). Einziger
Fall dieser Art, und er betrifft genau den abnormalen Stream. Das Label ist
davon unberührt (manueller Trigger + Signatur 376 stimmen überein), aber bei
der Diskussion dieses Streams erwähnenswert.

**Rollenverteilung im späteren Merge:** A3 liefert 8 × `holdout_control`
(control_pre + control_post) und 4 × `attack_eval`, 0 × `train_candidate` —
genau wie vorgesehen, weil `attack` in der Rollenlogik vor `manual_only` greift
und damit auch `evt005`/`evt007` (nur manuell gelabelt) erhalten bleiben.

---

---

## 17. E-W-B run02 — Abnahme der Rohaufnahme (25.08.2026)

Zweiter unabhängiger Normal-Run derselben Konfiguration. Hold-Plan
`(15, 28, 40, 120, 5)`, Gap-Plan `(90, 130, 105, 150)` — Zeile 2 der Matrix.
**Ergebnis: technisch sauber, verwendbar. Ein inhaltlicher Befund, der eine
frühere Regel von mir widerlegt.**

### Formale QC

| Prüfung | Wert | Bewertung |
|---|---|---|
| `qc.csv` | `E-W-B,2,2634,1192,27,1860,OK,OK` | OK |
| Trial-QC | 5/5 `OK/OK/OK` | OK |
| Anker-Delta zum Label | −0,226 … +0,767 s (Schranke ±1,5 s) | OK |
| `zigbee_after_close_s` | 323 – 1011 s | OK |
| Long-Poll-Fehler im Log | 0 | OK |
| Leerzyklus (n=24) | 31,295 – 31,323 s, Median **31,311 s** | wie run01 |
| Kanal offen | **99,34 %** | run01 99,3 % |
| Streamlücke | Median 0,1538 s, min 0,0963 s | run01 0,146 s |
| Server-Datenpakete je Stream | 11 in **49/49** vollständigen Streams | OK |
| `server_payload_sum = 5635 + signature_len` | 49/49 exakt | OK |

Die beiden Streams, die die Identität verletzen, sind die **Randstreams**:
Stream 3 ist der beim Capture-Start bereits offene Stream ohne SYN/Handshake,
Stream 58 der beim Capture-Ende abgeschnittene. Kein Befund.

### `gap_plan.csv` — der v9-Fix funktioniert

Erstmals befüllt, 4 Datenzeilen:

| nach Trial | geplant | gemessen | Δ |
|---|---|---|---|
| 1 | 90 s | 93,054 s | +3,05 |
| 2 | 130 s | 133,181 s | +3,18 |
| 3 | 105 s | 106,822 s | +1,82 |
| 4 | 150 s | 152,188 s | +2,19 |

Der Überhang ist der Bedienzeitanteil und über alle Gaps konsistent. Der
`dt_to_prev`-Leck-Fix greift: die Abstände spannen 93 – 152 s statt der
früheren ~94 s Konstante. **Punkt 23 damit auch empirisch geschlossen.**

### Signaturtabelle — vollständige Reproduktion

50 × `tcp_len == 597`, 50 Signaturen, keine Ausreißer:

| Signatur | Bedeutung | Anzahl | erwartet |
|---|---|---|---|
| 159 | leer | 24 | 24 Leerzyklen ✓ |
| 376 | `Fenster_Auf` | 5 | 5 Trials ✓ |
| 378 | `Fenster_Zu` | 5 | 5 Trials ✓ |
| 432 | `Erschütterung_An` | 8 | ✓ |
| 426 | `Erschütterung_Aus` | 8 | ✓ |

Kein 171 (Subscription lag vor Capture-Start), kein 221 (Fehler).

### 27 Rohanker sind korrekt, nicht zu viel

- 26 semantische API-Ereignisse (SC OPEN 5, CLOSED 5, VS VIB 8, NOVIB 8)
- 27 rohe 52-B-Anker
- Differenz = **genau eine Retransmission** bei `1787673509.803975`,
  Δ = **2,843 ms** zum Original. Nach Dedup: 26 = 26.
- `expected_events` aus dem Sollplan war 24 → `27 ≥ 24` → kein WARN. Die
  Prüfung ist hier **aus dem falschen Grund** durchgelaufen (siehe Punkt 39).

### Trialtabelle (Zigbee-Uhr = maßgeblich)

| T | Plan | Label-Hold | **Ereignis-Hold** | Nachr. | Muster |
|---|---|---|---|---|---|
| 1 | 15 s | 18,675 s | **19,728 s** | 4 | Auf → An → Zu → (Aus bei Zu+32,339) |
| 2 | 28 s | 29,458 s | **29,969 s** | **6** | **Auf → An → Zu → Aus → An → Aus** ← neu |
| 3 | 40 s | 44,096 s | **44,285 s** | 6 | Auf → An → Aus → Zu → An → Aus |
| 4 | 120 s | 122,403 s | **122,518 s** | 6 | Auf → An → Aus → Zu → An → Aus |
| 5 | 5 s | 6,159 s | **6,371 s** | 4 | Auf → An → Zu → (Aus bei Zu+32,410) |

Kontakt→Vibration: 1,719 – 2,405 s (n=8 direkt gemessen). Für die beiden
4-Nachrichten-Trials impliziert der Restore einen stummen Schließ-Stoß bei
Zu+2,326 (T1) und Zu+2,397 (T5) — beide im gemessenen Band. Konsistenzprüfung
bestanden.

### Der eigentliche Befund: Trial 2 ist ins 6-Nachrichten-Regime gekippt

Genau das Risiko, das ich vor der Aufnahme benannt hatte — aber **aus einem
anderen Grund als von mir behauptet**, und mit viel weniger Marge. Details und
die korrigierte Regel stehen in §3.5, die Rücknahme in §7. Kurz:

- Öffnungs-Vibration 304,6418; fälliger Restore 334,6563 (Δ = 30,0145 s).
- Schließkontakt 332,7400 — **1,92 s vor** dem Restore. Nach meiner alten
  Regel hätte das 4 Nachrichten ergeben. Es wurden 6.
- Grund: der Schließ-**Stoß** trifft erst bei 335,0648 ein (Zu + 2,325 s),
  also **nach** dem Restore. Der Sensor war zu diesem Zeitpunkt bereits
  zurück in `NO_VIBRATION` → echter Zustandswechsel → neue `An`-Meldung,
  danach erneut `Aus` bei 365,0747 (Δ = 30,0100 s).

Die maßgebliche Größe ist also `Zu + δ_zu` gegen `Auf + δ_auf + 30,01`,
nicht `Zu` gegen `Auf + δ_auf + 30,01`.

### Ein Artefakt, das man nicht als Physik missdeuten darf

Auf der **API-Uhr** sieht dieselbe Sequenz so aus: `Aus` bei +31,951,
`An` bei +33,202 (also Zu + 3,14 s statt 2,33 s), zweiter Restore nach
**29,215 s** statt 30,01 s. Beide Werte sind Zustellartefakte, keine
Sensorabweichung:

- Das `Aus`-Ereignis schließt seinen Stream um 334,681.
- Der Folgestream startet 334,7797 und ist erst nach dem TLS-Handshake
  lieferfähig: Signaturpaket bei **+1,1517 s** = 335,931.
- Das `An`-Ereignis lag auf der Zigbee-Uhr bei 335,065 und wurde damit
  **0,866 s zurückgehalten**.

Auf der Zigbee-Uhr sind beide Restore-Intervalle 30,0145 s und 30,0100 s —
lehrbuchmäßig. **Bestätigt erneut: für Ereignisdynamik ist ausschließlich die
Zigbee-Uhr zu verwenden, die API-Uhr nur als Ground-Truth-Semantik.**

### Readiness-Schranke — siebte Bestätigung, jetzt mit Mechanismus

Kleinstes `since_stream_start_s` einer Signatur: **1,148983 s**
(A3-Rekord 1,148407 s, Δ = 0,58 ms über zwei verschiedene Läufe).
Neu erklärt: der Wert **ist die TLS-Handshake-Dauer**. Stream 5:
SYN 186,0533, letztes Handshake-Paket quittiert 187,1990 → 1,146 s.
Danach erst kann das Signaturpaket kommen. Damit ist die Schranke keine
empirische Konstante mehr, sondern eine erklärte Eigenschaft der
Verbindungserneuerung. → Punkt 40.

### Clock-Skew — meine Grobschätzung war falsch, die Pipeline hat recht

Ich hatte in der Rohdaten-Abnahme **≈ −105,5 ppm** genannt und daraus
gefolgert, der Skew sei „erneut deutlich verschieden". **Das war ein Fehler
von mir.** Der RANSAC-Fit der Pipeline liefert **−166,139 ppm** bei
23 Inliern von 24 Paaren, Residuen median 2,04 ms, max 5,43 ms.

Ursache meines Fehlers: mein Grobfilter (`Latenz < 0,2 s`) hat den
readiness-verzögerten **letzten** Punkt (evt026, Latenz 0,126 s) drin
gelassen. Als zeitlich letzter Punkt zieht er die Steigung maximal. Die
Pipeline verwirft ihn korrekt über die RANSAC-Toleranz 0,05 s.
**Das ist genau der Mechanismus aus Punkt 14** — und er funktioniert.

Damit ergibt sich ein anderes Bild als bisher notiert:

| Lauf | Skew | Differenz zu run02 |
|---|---|---|
| E-W-B run01 (neu) | −167,408 ppm | 1,27 ppm |
| **E-W-B run02** | **−166,139 ppm** | — |
| A3-PILOT run01 | −169,857 ppm | 3,72 ppm |
| E-W-B (alte Aufnahme) | −150,9 ppm | 15,2 ppm |

Die beiden neuen E-W-B-Läufe stimmen auf **1,3 ppm** überein — über 1100 s
sind das 1,4 ms. Der frühere Befund „Skew ist nicht reproduzierbar" beruhte
auf dem −150,9-ppm-Wert der **alten** Aufnahme und auf kontaminierten Fits.
Belastbar formulierbar ist jetzt nur noch: die Läufe streuen über ~4 ppm,
was für Läufe bis ~20 min irrelevant ist (< 5 ms), für 24 h aber 0,35 s
ausmacht. Der laufweise Fit bleibt richtig — nicht weil er nötig wäre,
sondern weil er kostenlos ist und die Residuen als QC liefert.

### Kleinigkeit: T1-Label

Bei Trial 1 wurde ENTER **1,279 s nach** dem physischen Öffnen gedrückt
(Kontaktanker 189,7868 gegen Label 191,0653). Das Trial-QC meldete trotzdem
nur +0,767 s, weil es den **nächstgelegenen** Anker nimmt — und das war die
Vibrationsmeldung, nicht der Kontakt. Ohne Folgen für die Pipeline (die
arbeitet auf Ankern), aber `hold_actual_capture_s` untertreibt für T1 um
1,05 s. Weiteres Argument dafür, den Ereignis-Hold zu protokollieren
(Punkt 13).


### Pipelinelauf E-W-B run02 (Schritte 3–8) — abgenommen

Alle acht gelieferten Dateien unabhängig gegen die Rohaufnahme nachgerechnet.

**Schritt 3/4 — `eth8444_streams.csv` / `eth8444_features.csv` (51 Streams)**

| Prüfung | Ergebnis |
|---|---|
| Signaturverteilung | 24×159, 8×432, 8×426, 5×376, 5×378, 1× NaN — deckungsgleich mit meiner tshark-Zählung |
| `server_payload_sum = 5635 + signature_len` | 49/49 `regular` exakt |
| `server_data_len_mean = server_payload_sum / 11` | 49/49 exakt |
| `server_payload_delta_from_empty = signature_delta` | 49/49 exakt |
| `signature_delta = signature_len − 159` | alle |
| `server_data_packet_count` | 11 in allen 49 |
| `client_payload_sum` | 3039 in allen 49 (weiterhin null Information) |
| Empty-Baseline | 159 / 31,15361 s / 5794 B / 11 Pakete / 38 Pakete |
| Retransmissions, abnormale Terminierungen | 0 / 0 |
| `usable_for_event_classifier = False` | genau Stream 3 und 58 |

Die beiden Randstreams sind sauber behandelt. Hübsches Detail: Stream 3
(`start_truncated_regular_end`, 3 Datenpakete, 787 B) und Stream 58
(`end_incomplete`, 8 Datenpakete, 5007 B) ergeben zusammen exakt
787 + 5007 = **5794 B** und 3 + 8 = **11 Pakete** — die Capture-Grenzen haben
das 11-Paket-Muster genau an der Naht zwischen Handshake-Teil und
Antwort-Teil zerschnitten. Kein Datenverlust, nur Randabschnitt.

**Assertion aus Punkt 16 erstmals geprüft und erfüllt:** 51 Long-Poll-Antworten
im JSONL, davon **50 im Capture-Fenster**; **50 Streams mit 597-Marker**.
Der 51. Stream (58) wartete beim Capture-Ende noch auf seine Antwort, die
1. Antwort (123,396) lag vor `capture_start`. Die Bilanz geht exakt auf.
→ **Punkt 16 kann als Zusicherung ins Script, sie ist empirisch belegt.**

**Schritt 5/6 — Zigbee**

- `zigbee_event_candidates.csv`: 27 Zeilen, davon **genau 1**
  `is_probable_retransmission = True` (Frame 485, `wpan_seq` 55,
  `frame_counter` 46507 — identisch mit Frame 484). Alle FCS ok, alle 52 B,
  alle Knoten `0x748c`.
- `zigbee_event_features.csv`: 26 Zeilen, Anker exakt = die 26 nach Dedup
  verbleibenden Kandidaten. **Dedup korrekt.**
- Der Retransmissions-Zähler in den Fensterfeatures ist konsistent:
  `retransmission_count_node = 1` bei evt014/evt015 (Fenster um 509,80) und
  bei evt020/evt021 (Fenster um 739,05 — dort eine Retransmission eines
  Nicht-52-B-Frames).

**Schritt 7 — Cross-Layer**

26 Anker, 26 ETH-Sensorkandidaten, **26/26 gepaart**, `zigbee_without_eth = 0`,
`eth_without_zigbee = 0`, keine abnormalen Streams vom Fit ausgeschlossen.
Fitqualität siehe oben. Größtes verwendetes Residuum 0,841 s gegen die
Fenstergrenze +1,40 s → **0,56 s Reserve** (run01: 1,185 s / 0,215 s Reserve).
Punkt 26 bleibt unkritisch.

Drei Residuen > 0,05 s, alle drei mit derselben Erklärung:

| Event | Klasse | Residuum | `eth_signature_since_stream_start_s` |
|---|---|---|---|
| evt004 | Erschütterung_Aus | 0,285 s | 1,1527 |
| evt009 | Erschütterung_An | 0,841 s | 1,1517 |
| evt026 | Erschütterung_Aus | 0,199 s | 1,1490 |

Alle drei liegen an der Readiness-Schranke. **Ein Warnsignal:** evt026 hat
0,199165 s Residuum gegen `initial_alignment_tolerance_s = 0,200` — es ist
mit **0,8 ms Marge** in die Kandidatenmenge gerutscht und musste erst von
der RANSAC-Toleranz gefangen werden. Bei einem etwas kürzeren Handshake
wäre es in den Fit gelangt. → Punkt 41.

**Schritt 8 — Ground Truth**

- 26/26 gematcht, alle Ränge lückenlos monoton, `api_time_kind` durchgängig
  `received_epoch` (der `device_timestamp`-Pfad bleibt ungetestet, Punkt 31).
- **Alle 26 `delta_s` negativ** (−0,063 … −0,906): die API meldet immer nach
  dem Zigbee-Anker. Das größte ist evt009, der readiness-verzögerte Fall.
- `labeled_events.csv`: 26 Events, **alle `gold`, alle
  `valid_for_training_default = True`**, alle `matched_regular`,
  alle `has_eth_followup = True`, kein `attack_phase`.
- Klassenverteilung: Auf 5, Zu 5, An 8, Aus 8.
- Quellen: 10 × `manual_direct+api_longpoll` (die Fensterereignisse),
  16 × `api_longpoll` (die Vibrationen). Korrekt — Vibrationen haben kein
  manuelles Gegenstück.
- Trialsequenzen exakt wie erwartet, inklusive der fünften Ausprägung in T2.

**Leckage-Kontrolle**

Getestet auf Merkmale mit paarweise **disjunkten** Klassenintervallen.
Gefunden: genau 12 — `matched_eth_signature_len`, `matched_eth_signature_delta`,
`eth_server_payload_sum`, `eth_server_payload_delta_from_empty`,
`eth_signature_packet_len`, `eth_signature_after_597_raw`, `eth_signature_len`,
`eth_signature_delta`, `eth_signature_abs_delta`,
`eth_server_bytes_after_last_597`, `eth_server_data_len_mean`,
`eth_server_data_len_std`. Das ist **exakt die bekannte Signaturgruppe**
(Punkt 24), kein neues Leck. `raw_eth_minus_zigbee_s` und
`since_stream_start_s` trennen **nicht** — die v6-Korrekturen halten auch
im zweiten Lauf.

`zb_dt_to_prev_52B_s` je Klasse — der Leckpfad aus dem ersten Lauf bleibt zu:

| Klasse | n | min | max |
|---|---|---|---|
| Erschütterung_An | 8 | 0,408 | 2,405 |
| Erschütterung_Aus | 8 | 1,916 | 32,410 |
| Fenster_Auf | 4 | 60,918 | 119,629 |
| Fenster_Zu | 5 | 4,652 | 90,544 |

Alle vier Intervalle überlappen paarweise mit mindestens einem anderen.
Der variierte Gap-Plan wirkt: `Fenster_Auf` spannt 60,9 – 119,6 s.
Neu und nützlich: evt009 liefert mit `dt_prev = 0,408 s` einen
`Erschütterung_An`-Wert, den es in run01 nicht gab.

**Was fehlt / nicht prüfbar war**

- `ground_truth_unmatched_api.csv` und `ground_truth_unmatched_manual.csv`
  wurden nicht geschickt. Aus `final_matched_count = 26` und 26/26 in der
  QC folgt aber zwingend, dass beide leer sind.
- `zigbee_enriched.csv` fehlt, damit ist die ACK-Invariante aus Punkt 17
  (`ack_match_delta_s` Median 543 µs, kein Wert > 1 ms) für run02 **nicht**
  geprüft. Nachreichen, wenn Punkt 17 verdrahtet wird.
- `crosslayer_eth_unmatched.csv` fehlt; `eth_without_zigbee_count = 0`
  belegt aber, dass sie leer ist.

**Ein Punkt, den man beobachten sollte:** `gt_manual_delta_s` von evt001
ist **−1,228 s** (ENTER 1,23 s nach dem physischen Öffnen). Alle übrigen
neun liegen bei −0,179 … +0,514 s. Das ist kein Fehler und die Pipeline
arbeitet ohnehin auf dem Anker, aber es ist der bislang größte
Bedienversatz. → Punkt 42.

**Fazit:** run02 ist durch die gesamte v8-Pipeline abgenommen. Kein Fehler,
nichts fehlt. Zwei neue Punkte (41, 42), beide nicht blockierend.


### Nachtrag — `zigbee_enriched.csv` (Schritt 3) geprüft

**Punkt 17 auf einem zweiten Lauf bestätigt und verschärft.** 1192 Zeilen,
deckungsgleich mit `qc.csv`. Null Frames mit fehlerhafter FCS.

| Prüfung | Ergebnis |
|---|---|
| ACK-Frames | 528 |
| davon zugeordnet | **527** |
| `ack_match_delta_s` | Median **543 µs**, min 542 µs, max **545 µs** — Spannweite 3 µs über 527 ACKs |
| Werte > 1 ms | **0** |
| doppelt zugeordnete Zielframes | 0 |
| `wpan_seq`(ACK) == `wpan_seq`(Ziel) | alle |
| ACK zeitlich nach dem Zielframe | alle |

Die 543-µs-Invariante ist damit die härteste Größe im ganzen Datensatz.
**Punkt 17 kann als Assertion verdrahtet werden**, Schwelle 1 ms ist um
Faktor 1,8 sicher.

**Der eine nicht zugeordnete ACK ist ein Sniffer-Verlust — und liefert eine
neue QC-Methode.**

Frame 820 (`wpan_seq` 164, rel 639,297 s) ist ein ACK ohne zugehöriges
Datenframe. Die Nachbarn sind Polls von `0x748c` mit `wpan_seq` 162, 163,
165, 166 — es fehlt genau die 164. Der Sniffer hat also **ein Datenframe
verpasst, dessen ACK er aber mitbekommen hat**. Kein Pipelinefehler.

Daraus folgt eine Prüfung, die es bisher nicht gab: eine
**`wpan_seq`-Lückenanalyse je Knoten** als Vollständigkeitsmaß des Sniffers.

| Knoten | Nicht-ACK-Frames | fehlende `wpan_seq` |
|---|---|---|
| `0x748c` | 378 | **1** |
| `0x7995` | 112 | 0 |
| `0x0000` | 174 | 0 |

Verlustrate **1 / 1193 = 0,084 %**. Der verlorene Frame war ein Poll, kein
52-B-Anker — die Ereignisbilanz (26 Anker = 26 API-Ereignisse) ist
unberührt. Er fällt in das Fenster von **evt022** (`Erschütterung_Aus`),
dessen `zb_frame_count = 30` und `zb_poll_count_node = 11` also je um 1 zu
niedrig sind. Für den Klassifikator irrelevant, für die Ehrlichkeit der
Arbeit relevant. → Punkt 43.

**Zweite Retransmission gefunden und erklärt.** Die Datei flaggt **2**
Retransmissions, nicht 1 (die Kandidatendatei zeigt nur die eine 52-B):

- Frame 485 = 52 B, `wpan_seq` 55, `frame_counter` 46507 — die bekannte.
- Frame 758 = **10 B Poll**, `wpan_seq` 140, 3,751 ms nach Frame 756.
  Der ACK auf 756 lief bereits 543 µs nach dem Original über die Luft
  (Frame 757), der Knoten hat ihn also **nicht gehört** und regulär
  wiederholt. Frame 758 wurde erneut quittiert (759, 544 µs).
  Das erklärt `zb_retransmission_count = 1` bei evt020/evt021.

Lehrreich: die Retransmissionserkennung greift auch außerhalb der
Ereignisframes und beide Fälle sind mechanistisch verschieden
(52 B: ACK ging verloren *nach* dem Empfang; 10 B: ACK kam nie an).

**Pending-Invariante exakt reproduziert.**

> Zahl der ACKs mit gesetztem Frame-Pending-Bit == Zahl der
> **Unicast**-Downstream-Frames vom Koordinator.

38 == 38, und knotenweise **28 / 10 == 28 / 10** (`0x748c` / `0x7995`).
Die 136 Broadcast-Frames (68 × 45 B Link Status, 68 × 49 B Route Request)
zählen korrekt nicht mit. In run01 war die Bilanz 29 == 29 — dort war die
Unterscheidung Unicast/Broadcast noch nicht explizit formuliert; sie ist
Teil der Invariante.

**Punkt 18 erneut belegt.** Die 71 Frames mit `frame_len == 49` zerfallen in
68 × Broadcast (`0xffff`), 1 × Unicast an `0x748c`, 2 × Unicast an `0x7995`.
Länge allein ist weiterhin nicht eindeutig; `(frame_len, wpan_dst16)` ist es.

**Längenverteilung run02:** 3 : 528 · 10 : 451 · 43 : 38 · 45 : 68 ·
46 : 3 · 48 : 4 · 49 : 71 · 51 : 2 · 52 : 27. **Kein einziges 50-B-Frame**
(Power Config Report) in 1078,7 s.

Das ist kein Fehler, aber es ist ein Problem für den gepoolten Datensatz.
Gegenprobe über die Altaufnahmen: E-W-B 1 × in 588 s, E-W-D / E-W-A /
E-W-C / A3 je **0**. `len_50_count` ist also faktisch überall 0 mit
vereinzelten Einsen. Bei Leave-One-Run-Out wird eine solche vereinzelte 1
zu einem **perfekten Run-Marker** für die wenigen Fenster, die sie
enthalten. Dasselbe gilt abgeschwächt für `len_46_count` (3),
`len_48_count` (4) und `len_51_count` (2). → Punkt 44.

**Fazit Nachtrag:** Schritt 3 ist abgenommen. Punkt 17 belegt, Punkt 18
belegt, Pending-Invariante belegt. Zwei neue Punkte (43, 44), einer davon
(44) betrifft direkt den nächsten Schritt Leave-One-Run-Out.

### Fazit

run02 ist abgenommen — Rohaufnahme und Pipeline. Konsequenzen: Punkt 39
(QC-Erwartung für den 28-s-Hold), die korrigierte Regimeregel in §3.5 und
die Rücknahme meiner Skew-Aussage.

---

---

## 18. Review `build_ml_dataset_v7.py` + Begründungsdokument (25.08.2026)

Umsetzung von Punkt 44. **Die Änderung ist richtig und die Zahlen sind
konsistent — die Begründung ist an einer Stelle zu stark, und eine
gleichartige Merkmalsgruppe wurde übersehen.**

### Was rechnerisch stimmt

| Prüfung | Ergebnis |
|---|---|
| Entfernte Merkmale | `zb_len_46/48/50/51_count`, exakt vier |
| Zigbee 43 → 39, ohne dt 41 → 37 | −4 ✓ |
| Cross-Layer 77 → 73, ohne dt 75 → 71 | −4 ✓ |
| ETH-Sets unverändert (33 / 1) | ✓ die vier sind Zigbee-Merkmale |
| Innere Konsistenz | 39 + 33 + 1 = **73** und 37 + 33 + 1 = **71** — die Cross-Layer-Sets sind exakt Zigbee + ETH-ablated + `crosslayer_residual_s` |
| Datenbasis | 22 (run01) + 26 (run02) = **48**, Klassen 14/14/10/10 ✓ |
| Trialgruppen | 5 + 5 = 10 ✓ |
| Dummy-Baseline | 14/48 = 0,2917 ✓; Macro-F1 der Most-Frequent-Strategie = 0,4516/4 = **0,1129** ✓ |
| Nicht-Null-Werte in run02 | `len_46` und `len_48` je genau 1×, beide bei **evt019**; `len_50`, `len_51` durchgehend 0 — nachgerechnet, deckungsgleich mit dem Dokument |

Merkmale bleiben in `ml_master.csv` und im Manifest — richtig so.

### Korrektur: die Leckage-Begründung trägt nicht

Das Dokument schreibt, die seltenen Zähler seien „verstecktes Leakage" und
würden „die gemessene Generalisierung überschätzen". **Für das tatsächlich
verwendete Evaluationsprotokoll stimmt das nicht.**

Ein Merkmal, das in genau einem Ereignisfenster eines Runs ungleich null ist,
kann unter **Leave-One-Run-Out** die Testmetrik nicht nach oben verzerren:
liegt das Fenster im Trainingsrun, ist das Merkmal im Testrun konstant 0 —
kein Testsample erreicht den Split. Liegt es im Testrun, war es im Training
konstant 0 und wurde nie als Split gewählt. Dasselbe gilt unter
**LOGO-über-Trials**. Verzerren *nach oben* könnten solche Merkmale nur bei
zufälligem Zeilensplit — der ist ausgeschlossen (Punkt 2).

Die tragfähige Begründung ist eine andere und immer noch gut:

1. **Keine reproduzierbare Ereignisstruktur:** 4 Nicht-Null-Werte in
   48 Fenstern. Was in 2 von 48 Fenstern auftritt, lässt sich mit zwei Runs
   nicht als protokollbedingtes Ereignismerkmal belegen.
2. **Varianz statt Signal:** bei 48 Zeilen verdünnen nutzlose Merkmale die
   Split-Kandidatenmenge des Random Forest. Entfernen sollte eher *helfen*.
3. **Absicherung gegen jede spätere gepoolte Auswertung**, die nicht
   run-getrennt ist.

Formulierungsvorschlag für die Arbeit: *„ausgeschlossen, weil sie mit vier
Nicht-Null-Werten in 48 Ereignisfenstern keine belegbare Ereignisstruktur
tragen, nicht weil sie das Ergebnis nachweislich verzerrt hätten."* Der
Unterschied ist wichtig — die stärkere Aussage wäre im Kolloquium angreifbar.

### Lücke: dieselbe Eigenschaft, nicht entfernt

Die Retransmissions-Zähler sind **stärker** run-gebunden als die vier
entfernten Merkmale:

| Merkmal | run01 | run02 | Charakter |
|---|---|---|---|
| `zb_len_48_count` | evt022 = 1 | evt019 = 1 | in **beiden** Runs vorhanden |
| `zb_len_46_count` | 0 | evt019 = 1 | einseitig |
| `zb_len_50/51_count` | 51: evt022 = 1 | 0 | einseitig |
| **`zb_retransmission_count`** | **0 in allen 22** | **1 in 4 von 26** | **reiner Run-Marker** |
| `zb_retransmission_count_node` | 0 | 1 in 4 von 26 | dito |
| `zb_retransmission_rate` | 0 | > 0 in 4 von 26 | dito |

`zb_retransmission_count == 1` impliziert im gepoolten Datensatz mit
Sicherheit „run02". Das ist genau die Eigenschaft, wegen der die vier
Längenzähler entfernt wurden — nur in vier statt in einem Fenster. Nach dem
Kriterium des Dokuments müssten diese drei mit raus (oder alle sieben
bleiben).

Anmerkung zur Gegenrichtung: Retransmissions sind physikalisch plausibel
ereignisbezogen (Fast-Poll nach einem Ereignis → mehr Verkehr → mehr
Kollisionen). Beide Retransmissions in run02 liegen tatsächlich nahe an
Ereignissen. Mit 2 Runs ist das aber nicht belegbar — dieselbe Lage wie bei
den Längenzählern.

Ebenfalls konstant 0 über beide Runs und damit harmlos, aber der
Vollständigkeit halber: `zb_bad_fcs_count`, `zb_non_poll_mac_command_count`,
`zb_len_other_count`, `zb_counter_backward_count_node`.

### Empfehlung: Kriterium formalisieren statt Merkmale einzeln auszuwählen

Statt vier handverlesener Namen eine **Regel im Script**, die auf den
Trainingsruns ausgewertet und ins Manifest geschrieben wird, z. B.:

> Ein Merkmal wird aus den Event-Classifier-Sets ausgeschlossen, wenn es in
> weniger als *k* Ereignisfenstern (Vorschlag: k = 5 von 48, ≈ 10 %) einen
> von seinem Modalwert abweichenden Wert annimmt, **oder** wenn seine
> Nicht-Modalwerte vollständig in einem einzigen Run liegen.

Vorteile: reproduzierbar, im Kolloquium in einem Satz zu verteidigen, deckt
automatisch Merkmale ab, an die niemand gedacht hat, und wächst mit weiteren
Runs mit (ein Zähler, der sich in run03/run04 als systematisch erweist,
kommt von selbst zurück). Spalte `excluded_reason = sparse_or_run_bound`
im Manifest.

### Zwei Dinge, die im Dokument fehlen und hineingehören

**1. `Fenster_Zu` ist nicht mehr bei null — das revidiert einen früheren
Befund.** §15 hielt fest: *„`Fenster_Zu` wird in keinem Zigbee-/Cross-Layer-Set
erkannt (0/5), die Richtung der Fensteränderung liegt ausschließlich im
8444-Längenseitenkanal."* Das ist jetzt überholt. Aus den Zahlen des
Dokuments ableitbar: bei `Erschuetterung_An` 14/14 und Accuracy 40/48 sowie
Balanced Accuracy 0,807 folgt zwingend `Erschuetterung_Aus` ≈ 13/14 und
**`Fenster_Auf` + `Fenster_Zu` zusammen 13 von 20**. `Fenster_Zu` liegt also
grob bei 5 – 7 von 10 statt bei 0 von 5. Das ist der inhaltlich wichtigste
Befund des ganzen Laufs und sollte nicht unter „bleibt die schwierigste
Klasse" verschwinden. **Konfusionsmatrizen anfügen**, dann steht es exakt da.

**2. Unsicherheit.** 0,833 sind 40 von 48. Wilson-95 %-KI **[0,704; 0,913]**.
Da die Ereignisse in 10 Trials geclustert sind (≈ 4,8 pro Trial), ist die
effektive Stichprobe kleiner; bei ICC 0,5 liegt das KI eher bei
**[0,59; 0,94]**. Der Abstand zur Dummy-Baseline (0,29) ist damit eindeutig,
die *Höhe* des Werts aber nicht. Ein Satz dazu verhindert, dass 0,833 in der
Arbeit als belastbare Leistungszahl gelesen wird.

### Zwei kleinere Punkte

- Der Vergleich in §13 ist korrekt als nicht vergleichbar gekennzeichnet.
  Trotzdem fällt auf, dass Cross-Run (0,775 Macro-F1 Zigbee) **besser** ist
  als die frühere Within-Run-CV (0,613). Erklärung: LOGO-über-Trials
  trainiert auf ~17 Ereignissen, Cross-Run auf 22 – 26, und der gepoolte
  Datensatz enthält mehr Ausprägungsvielfalt (u. a. die fünfte
  Ereignisreihenfolge aus run02). Ein Leser wird danach fragen; der Satz
  gehört ins Dokument.
- Punkt 37 (`eth_usable_for_event_classifier` wird nie ausgewertet) ist in
  v7 weiterhin offen. In E-W-B folgenlos, weil alle 48 Ereignisse
  `usable = True` sind — bei A3 nicht.

### Fazit

Umsetzung: **ja, so passt es.** Zu ändern ist nichts am Code außer der
Empfehlung, die drei Retransmissions-Zähler gleich mitzunehmen und das
Kriterium zu formalisieren. Am **Dokument** sind zwei Stellen zu ändern:
die Leckage-Begründung abschwächen und die `Fenster_Zu`-Verbesserung
plus die Unsicherheit ergänzen.


---

## 19. Review `build_ml_dataset_v8.py` (25.08.2026)

Ausgeführt auf E-W-B run01 + run02 (48 Zeilen) und zusätzlich mit
A3-PILOT (60 Zeilen). **Läuft fehlerfrei, Punkt 45 ist umgesetzt, Punkt 46
teilweise. Ein substanzieller Befund: der IDS-Zweig ist Zigbee-blind.**

### Verifiziert

| Prüfung | Ergebnis |
|---|---|
| Feature-Zahlen | Zigbee 36, ohne dt 34, Signatur-Baseline 1, ETH-ablated 33, Cross-Layer 70 / 68, IDS 21 |
| Innere Konsistenz | 36 + 33 + 1 = **70** und 34 + 33 + 1 = **68** ✓ |
| Rollenzuweisung mit A3 | 48 `train_candidate`, 8 `holdout_control`, 4 `attack_eval` — korrekt, auch die Reihenfolge der Prüfungen (Attack **vor** `train_ok`, sonst wären evt006/007 mit `gt_valid = NaN` als `excluded` gelandet) |
| `trial_group_id` | 10 Gruppen, `run_id#trialN` — Trial 1 aus run01 und run02 verschmelzen nicht |
| Doppelschlüsselprüfung | `(run_id, event_id)`, korrekt |
| Fehlende Werte im Normalfall | nur `zb_dt_to_prev/next_52B_s`, je 2 (erster/letzter Anker je Run) |

**Eigene Nachprüfung auf Restleckage — beides negativ, also sauber:**

- **Run-gebundene Merkmale:** Scan über alle 36 Zigbee-Merkmale nach
  „Abweichungen vom Modalwert liegen vollständig in einem Run" →
  **keine**. Punkt 45 ist damit für die aktuelle Datenlage vollständig
  abgedeckt.
- **Disjunkte Klassenintervalle** im Cross-Layer-Set → **keine**.

### Der Befund: `ml_ids.csv` enthält kein einziges Zigbee-Merkmal

Alle 21 IDS-Merkmale sind ETH-/Delivery-Merkmale plus
`crosslayer_residual_s`. Die Zigbee-Seite ist im IDS-Zweig **nicht
vertreten**. Gleichzeitig sind die drei Retransmissionsmerkmale durch v8
aus dem Event-Classifier entfernt worden, **ohne** in den IDS-Zweig
aufgenommen zu werden — sie liegen jetzt in gar keinem Task-Set, nur noch
in `ml_master.csv`.

Das ist für eine Arbeit über ein **IDS** die falsche Ablage. Beleg aus A3:

| A3-Event | Phase | `zb_retransmission_count` |
|---|---|---|
| evt001 – evt005 | vor / Beginn Angriff | 0 |
| **evt008** | **innerhalb der Angriffsphase** | **1** |
| **evt009**, **evt010** | direkt danach | **2**, **2** |
| evt011, evt012 | wieder normal | 0 |

Die Retransmissionen häufen sich genau um die Störung. In beiden normalen
E-W-B-Runs sind sie 0 (run01) bzw. 1 in 4 von 26 Fenstern (run02).

Dazu kommen zwei Merkmale, die in **allen** Normalläufen konstant 0 sind
und genau deshalb ideale Anomalieindikatoren wären:

- `zb_bad_fcs_count` — jeder Wert > 0 heißt Störung / Jamming / Reichweite
- `zb_counter_backward_count_node` — rückwärts laufender Frame Counter ist
  **die** Replay-Signatur auf der Zigbee-Ebene

Beide sitzen derzeit im **Event-Classifier-Set**, wo sie als konstante
Nullspalten nichts beitragen, und **nicht** im IDS-Set, wo sie hingehören.

**Empfehlung — eigene Menge, keine Streichung:**

```python
ZIGBEE_IDS_FEATURES = {
    "zb_retransmission_count",
    "zb_retransmission_count_node",
    "zb_retransmission_rate",
    "zb_bad_fcs_count",
    "zb_counter_backward_count_node",
}
IDS_FEATURES = IDS_ONLY_FEATURES | IDS_OVERLAP_FEATURES \
             | READINESS_DIAGNOSTIC_FEATURES | ZIGBEE_IDS_FEATURES
```

Damit wird aus der Ablation eine **saubere Aufgabentrennung** statt einer
Streichung: Kanal-/Link-QC-Merkmale gehören zur IDS-Aufgabe, nicht zur
Ereignistyp-Aufgabe. Das ist in der Arbeit deutlich besser zu verteidigen
als „entfernt, weil die Stabilität mit zwei Runs nicht belegbar ist" —
und es macht den IDS-Zweig überhaupt erst fähig, einen Angriff auf der
Funkschicht zu sehen. Bisher kann er nur ETH-seitige Störungen erkennen.

### Zwei kleinere, konkrete Punkte

**1. Die 36 Zigbee-Merkmale sind effektiv 32.** Konstant über beide Runs
und damit ohne Beitrag: `zb_bad_fcs_count`,
`zb_counter_backward_count_node`, `zb_len_other_count`,
`zb_non_poll_mac_command_count`. Das Manifest markiert sie korrekt mit
`constant_in_train_reference = True` — für die Arbeit sollte die Zahl aber
als „36 Merkmale, davon 4 in beiden Läufen konstant null" berichtet werden.
Wenn die drei ersten nach `ZIGBEE_IDS_FEATURES` wandern, bleiben 34 mit
1 konstanten.

**2. Punkt 37 ist weiterhin offen und jetzt beziffert.**
`eth_usable_for_event_classifier` steht in `NON_FEATURE_EXACT`, wird also
korrekt kein Feature — aber die Spalte fällt aus **allen** Ausgabedateien
heraus und steht dem Trainingsscript nicht zur Verfügung. Bei A3 betrifft
das evt006 und evt007 (`usable = False`, `has_eth_followup = False`).
Diese Zeilen haben im Cross-Layer-Set **34 von 70 Merkmalen NaN**
(evt008 ebenfalls). Sauberer Fix: die Spalte in `base_metadata()`
aufnehmen — Metadatum, nicht Merkmal. Zwei Zeilen Code, und Punkt 37 ist
geschlossen.

Damit ist auch **Punkt 38 beziffert:** eine Median-Imputation über diese
34 Spalten würde exakt das Signal überschreiben, das den Ausfall
identifiziert. `missing_rates` im Manifest dokumentiert es, aber das
Trainingsscript muss `SimpleImputer(add_indicator=True)` verwenden.

### Was gut gelöst ist

- Die Begründungen in den Kommentaren sind jetzt korrekt formuliert
  („konservative Stabilitäts-/Dimensionalitätsentscheidung, **KEINE**
  Leakage-Behauptung"; `feature_selection_policy_note` im Manifest).
  Damit ist meine Korrektur aus §18 umgesetzt.
- `retrospective_feature_warning` ist ein starker, ehrlicher Zusatz: das
  `no_event_dt`-Set ist **nicht** kausal, weil die Fenster +7 s
  Nachlaufverkehr enthalten. Genau richtig, und es verhindert eine
  Überinterpretation als Online-Detektionsnachweis.
- `master_policy` mit dem ausdrücklichen „do not use blindly as a training
  matrix" — richtig, `ml_master.csv` enthält die Signaturgruppe.

**Kleinigkeit:** der Modul-Docstring listet unter „Wissenschaftliche
Schutzregeln" nur die seltenen Längenzähler, nicht die Retransmissions-
Ablation. Eine Zeile ergänzen, sonst weicht die Kopfdokumentation von den
Konstanten ab.

### Fazit

**Ja, das Script passt.** Kein Fehler gefunden, die Leckage-Kontrollen
halten, Punkt 45 ist vollständig umgesetzt. Zu ändern ist eines:
die fünf Zigbee-Kanal-/QC-Merkmale gehören in `IDS_FEATURES`, nicht ins
Nichts. Dazu die zwei Zeilen für Punkt 37.


---

## 20. Review `build_ml_dataset_v9.py` (25.08.2026)

Ausgeführt auf run01 + run02 und zusätzlich mit A3. **Punkte 48 und 37 sind
umgesetzt, alles Geprüfte stimmt. Drei kleine Dinge, davon eine echte Falle.**

### Verifiziert

| Prüfung | Ergebnis |
|---|---|
| Feature-Zahlen | Zigbee **34**, ohne dt 32, Signatur 1, ETH-ablated 33, Cross-Layer **68 / 66**, IDS **26** |
| Innere Konsistenz | 34 + 33 + 1 = **68**, 32 + 33 + 1 = **66** ✓ |
| `ml_ids.csv` | enthält jetzt alle fünf: `zb_retransmission_count`, `_count_node`, `_rate`, `zb_bad_fcs_count`, `zb_counter_backward_count_node` → **Punkt 48 erledigt** |
| Metadatenblock | 13 Spalten, `eth_usable_for_event_classifier` und `eth_usable_for_ids` an Position 8/9 → **Punkt 37 erledigt** |
| Rollenzuweisung mit A3 | 48 / 8 / 4 unverändert korrekt |
| Restleckage-Scan (48 Trainingszeilen) | **keine** disjunkten Klassenintervalle, **keine** run-gebundenen Merkmale |
| Docstring | Retransmissions-Ablation und Metadatenregel jetzt enthalten ✓ |

### Die Falle: das Nutzbarkeitsflag ist dreiwertig

`eth_usable_for_event_classifier` hat drei Zustände, nicht zwei:

| A3-Event | `pair_status` | `has_eth_followup` | `eth_usable_for_event_classifier` |
|---|---|---|---|
| evt005 | `matched_abnormal` | True | **False** |
| evt006, evt007, evt008 | `missing_eth_followup` | False | **NaN** |
| alle übrigen | `matched_regular` | True | True |

Wenn ein Stream **gar nicht** existiert, ist das Flag leer, nicht `False`.
Konsequenz:

```
df[df.eth_usable_for_event_classifier == False]   ->  1 von 4 Attack-Events
df[df.eth_usable_for_event_classifier != True]    ->  4 von 4 Attack-Events
```

Die naive Filterung verfehlt **genau die drei Zeilen mit 34 NaN-Merkmalen** —
also die, wegen derer die Spalte überhaupt aufgenommen wurde. Im
Trainings-/Evaluationsscript muss der Filter `!= True` lauten (oder über
`has_eth_followup` gehen). Alternativ im Dataset-Script beim Schreiben auf
`False` normalisieren; dann ist die Spalte zweiwertig und die Falle
verschwindet. → Punkt 49.

### Zwei Kleinigkeiten

**1. Der Metadatenblock ist um zwei Spalten gewachsen.** Jedes Task-CSV hat
jetzt 13 statt 11 Metadatenspalten. `train_ml_smoketest_v2.py` muss darauf
geprüft werden: wählt es Merkmale über `select_dtypes(number)`, ist alles
gut (die Spalte ist `object`/bool und fällt heraus, verifiziert). Wählt es
über „alles außer einer fest verdrahteten Metadatenliste", würden die zwei
neuen Spalten zu Merkmalen — und
`eth_usable_for_event_classifier` ist der Ausfallindikator selbst, also
genau das, was in der Angriffsauswertung nicht ins Modell darf. → Punkt 50.

**2. `META_COLUMNS` ist toter Code.** Die Konstante steht seit v5 im Kopf
des Scripts und wird nirgends gelesen (`grep`: genau ein Treffer, die
Definition). In v9 wurde sie um die zwei neuen Spalten *ergänzt* — das
suggeriert, sie sei aktiv. Entweder in `base_metadata()` verdrahten oder
löschen; sonst driftet sie irgendwann von der Realität weg und jemand
verlässt sich darauf.

### Restbestand

Im Zigbee-Set sind noch zwei über beide Läufe konstante Merkmale:
`zb_len_other_count` und `zb_non_poll_mac_command_count`. Für die Arbeit
also „34 Merkmale, davon 2 in beiden Läufen konstant null", effektiv 32.
Das Manifest markiert sie korrekt.

### Empfohlener Patch (getestet)

Statt jedes Folgescript an `!= True` zu erinnern, das Flag beim Schreiben
zweiwertig machen. In `base_metadata()` die beiden Zuweisungen ersetzen:

```python
    # Zweiwertig normalisieren: fehlt der ETH-Stream ganz, ist die Spalte in
    # labeled_events leer (pair_status = missing_eth_followup). Leer bedeutet
    # semantisch "nicht nutzbar" und muss hier False werden, sonst verfehlt
    # ein Filter `== False` genau die Zeilen ohne Stream. Der Grund
    # (abnormal vs. gar kein Stream) bleibt über `pair_status` erhalten.
    for col in ("eth_usable_for_event_classifier", "eth_usable_for_ids"):
        out[col] = as_bool(df[col]) if col in df.columns else False

    out["pair_status"] = (
        df["pair_status"].astype(str)
        if "pair_status" in df.columns
        else ""
    )
```

Verifiziert auf run01 + run02 + A3:

| | vorher | nachher |
|---|---|---|
| `eth_usable_for_event_classifier == False` | 1 Zeile | **4 Zeilen** (alle Attack-Events) |
| dtype | `object` (True/False/NaN) | `bool` |
| als Merkmal erkannt von `select_dtypes(number)` | nein | nein |
| Feature-Zahlen | 34/32/1/33/68/66/26 | **unverändert** |
| Metadatenblock | 13 Spalten | 14 (mit `pair_status`) |

`pair_status` mitzuführen kostet nichts (steht bereits in
`NON_FEATURE_EXACT`, ist kategorial) und erhält die Unterscheidung, die
durch die Normalisierung sonst verloren ginge: evt005 =
`matched_abnormal` mit `usable_for_ids = True`, evt006–008 =
`missing_eth_followup` mit `usable_for_ids = False`.

### Fazit

**Am Script ist genau eine Änderung nötig** — die Normalisierung oben.
Alles andere passt: Punkte 37, 45 und 48 sind erledigt, kein Fehler
gefunden, die Leckage-Kontrollen halten unverändert. Optional
`META_COLUMNS` löschen. Der verbleibende Punkt 50 betrifft **nicht** dieses
Script, sondern die Metadatenliste im Trainingsscript.


### Abnahme der erzeugten Dateien (run01 + run02, v9 mit Patch)

Sechs Dateien geprüft: `ml_master.csv`, `ml_crosslayer_with_event_dt.csv`,
`ml_ids.csv`, `ml_feature_manifest.csv`, `ml_role_assignments.csv`,
`ml_dataset_manifest.json`.

**Patch ist aktiv:** Metadatenblock hat 14 Spalten mit `pair_status` an
Position 10, `eth_usable_for_event_classifier` ist `bool` (nicht `object`).

| Prüfung | Ergebnis |
|---|---|
| Setgrößen Datei ↔ `ml_dataset_manifest.json` | master 111, Cross-Layer 68, IDS 26 — alle drei deckungsgleich |
| Manifest-Flags ↔ tatsächliche Dateispalten | **exakt identisch** für Cross-Layer und IDS (Symmetrische Differenz leer) |
| Manifestzeilen | 112 = 111 Kandidaten + `zb_anchor_node` (master=False) ✓ |
| Rollen | 48/48 `train_candidate`, alle `gold`, alle `valid`, kein `attack_phase` |
| Klassen / Gruppen | 14/14/10/10, 10 Trialgruppen, 2 Runs |
| Wertabgleich gegen `labeled_events` (run02) | `zb_dt_to_prev_52B_s`, `zb_frame_count`, `zb_poll_count`, `eth_duration_s`, `eth_eth_window_packet_count`, `crosslayer_residual_s` — **bitgenau identisch**, Zeilenreihenfolge erhalten |
| Identische Merkmalsvektoren | **0** (die Duplikate aus dem alten Lauf sind weg) |
| Signatur-/Zeitproxy-Merkmale im Cross-Layer-Set | **keine** |
| Disjunkte Klassenintervalle | **keine** |
| Run-gebundene Merkmale | **keine** |
| `zb_dt_to_prev_52B_s` je Klasse | An 0,41–2,47 · Aus 1,92–32,43 · Auf 59,31–119,63 · Zu 4,65–125,18 — alle paarweise überlappend |

`ml_ids.csv` verhält sich wie beabsichtigt: `zb_retransmission_count` ist in
run01 durchgehend 0 und in run02 bei evt014/015/020/021 gleich 1 (die beiden
Retransmissionen aus §17). `zb_bad_fcs_count` und
`zb_counter_backward_count_node` sind über beide Normalläufe 0 — genau die
Nulllinie, gegen die ein Angriff später auffallen muss.

### Ein Befund fürs Berichten: ein Drittel der ETH-Merkmale ist konstant

Das Manifest markiert sie korrekt, aber die Zahl fällt auf:

| Set | Merkmale | davon konstant | effektiv |
|---|---|---|---|
| Zigbee | 34 | 2 | **32** |
| Zigbee ohne dt | 32 | 2 | **30** |
| **ETH-ablated** | **33** | **10** | **23** |
| Cross-Layer mit dt | 68 | 12 | **56** |
| Cross-Layer ohne dt | 66 | 12 | **54** |
| IDS | 26 | 16 | 10 |

Die zehn konstanten ETH-Merkmale sind:
`eth_client_data_packet_count` (immer 5), `eth_client_payload_sum` (3039),
`eth_count_31` (1), `eth_count_597` (1), `eth_eth_frame_len_max` (1514),
`eth_has_597_marker` (1), `eth_server_data_len_max` (1448),
`eth_server_data_packet_count` (11),
`eth_server_data_packet_delta_from_empty` (0),
`eth_server_unique_len_count` (10).

Das ist **kein Fehler**, sondern die Starrheit der Long-Poll-Transaktion in
Merkmalsform — dieselben Invarianten, die in §17 nachgerechnet wurden. Zwei
Konsequenzen:

1. **Fürs Berichten:** „33 ETH-Merkmale" liest sich nach mehr als es ist.
   In der Arbeit besser als „33 Merkmale, davon 10 in beiden Normalläufen
   varianzfrei" führen. Gleiches für Cross-Layer (68 → 56).
2. **Fürs IDS:** dass zehn Größen im Normalverkehr *exakt* konstant sind,
   ist selbst ein Ergebnis — sie bilden eine deterministische Nulllinie, von
   der jede Abweichung ein Anomaliekandidat ist. Das gehört als Satz in die
   Arbeit, nicht in eine Feature-Umschichtung: bei A3 variieren mehrere
   davon (abnormaler Stream 15), sie sind also nicht generell konstant und
   dürfen im Event-Classifier bleiben.

Dass der IDS-Satz 16 von 26 konstanten Merkmalen enthält, ist erwartet und
richtig — ein Anomaliedetektor wird gerade auf Größen trainiert, die im
Normalfall nichts tun.

**Fazit:** die erzeugten Dateien sind vollständig konsistent, kein Fehler,
nichts fehlt. Nichts nachzuziehen außer der Zählweise beim Berichten.


---

## 21. Unabhängige Nachrechnung des Cross-Run-Laufs (v9-Datensatz, 25.08.2026)

Geprüft: `ml_zigbee.csv`, `ml_crosslayer_with_event_dt.csv`, `ml_ids.csv`,
beide Manifeste, `ml_role_assignments.csv`, `ml_crossrun_predictions.csv`,
`ml_crossrun_results.csv`, `ml_crossrun_confusion_matrices.csv`.

### 1. Alle berichteten Metriken exakt reproduziert

Aus `ml_crossrun_predictions.csv` (1200 Zeilen, 50 Kombinationen) habe ich
Accuracy, Balanced Accuracy und Macro-F1 unabhängig mit sklearn nachgerechnet:

| Prüfung | Ergebnis |
|---|---|
| 44 `single_test_run`-Zeilen | **null Abweichung** (< 1e-6) |
| 6 `pooled_two_direction_cross_run`-Zeilen | **null Abweichung** |
| `pooled` == Vereinigung beider Richtungen | ja, 22 + 26 = 48, jedes Event **genau einmal** vorhergesagt |
| `correct`-Spalte == `y_true == y_pred` | alle 1200 |
| `accuracy_all_counting_abstain_wrong` == `accuracy` | überall (Coverage 1,0) |
| Dummy-Baseline | sagt immer `Erschuetterung_An`; 6/22 = 0,2727 und 8/26 = 0,3077 — korrekt aus dem **Trainingsrun** abgeleitet |

### 2. Ein echter Befund: die Konfusionsdatei ist unvollständig

`ml_crossrun_confusion_matrices.csv` enthält **48** Kombinationen,
`ml_crossrun_predictions.csv` aber **50**. Es fehlt durchgängig das Modell
**`deterministic_signature_lookup`** (beide Richtungen).
Bilanz: 1200 − 1152 = **48 = 22 + 26** fehlende Vorhersagen.

Alle übrigen 768 Zellen stimmen zellgenau mit den Vorhersagen überein.

Inhaltlich ist nichts verloren — die Matrix der Lookup-Baseline ist die
Einheitsmatrix. Aber `ml_crossrun_results.csv` berichtet das Modell,
`ml_crossrun_predictions.csv` enthält es, die Konfusionsdatei nicht. Drei
Dateien, die sich widersprechen. → Punkt 52.

### 3. Feature-/Task-Trennung: sauber

| Prüfung | Ergebnis |
|---|---|
| Manifest-Flags == tatsächliche Dateispalten | zigbee, crosslayer, ids — **alle drei exakt** |
| 34 + 33 + 1 | = **68** ✓ |
| zigbee ∩ {IDS-only, rare-length, Signatur, Zeitproxy} | **leer** |
| crosslayer ∩ dieselben Mengen | **leer** |
| `ml_ids` ⊇ die fünf Zigbee-Anomaliemerkmale | ja |
| `ml_ids` ∩ zigbee | leer |
| `ml_ids` ∩ crosslayer | genau die drei deklarierten Overlap-Merkmale (`crosslayer_residual_s`, `eth_eth_8444_packet_count`, `eth_eth_window_packet_count`) |
| disjunkte Klassenintervalle | **keine** |
| run-gebundene Merkmale | **keine** |

### 4. Cross-Run-Methodik: korrekt, mit einer Einschränkung

Ganze Runs als Folds, kein Zufallssplit, jedes Event genau einmal im Test.
Kein Hinweis auf Trainings-/Testvermischung: bei Leckage läge die Accuracy
bei ~1,0, sie liegt bei 0,77 – 0,86.

**Was ich aus den Ausgaben *nicht* beweisen kann:** ob Imputation und
Scaling **im Fold** gefittet wurden. Ich habe beide Varianten gerechnet —
für den Random Forest sind sie hier **bitgleich** (Baumsplits sind
skaleninvariant, die Imputation betrifft nur 4 Zellen). Die Ausgaben können
die Frage also nicht entscheiden; das steht nur im Trainingsscript. Bei
logreg/SVM wäre der Unterschied sichtbar.

**Eigene Reproduktion** mit einer plausiblen Pipeline (Median-Imputation +
StandardScaler + Modell, `random_state=42`): alle 16 nachgebauten Zellen
liegen innerhalb **±0,05** der berichteten Werte, 8 davon exakt gleich,
Vorhersageübereinstimmung 0,81 – 1,00. Die Abweichungen sind
Hyperparameter-/Seed-Unterschiede, kein Methodikfehler.

Das zeigt aber auch die **Fragilität**: ein anderer `n_estimators`-Wert
verschiebt die Kennzahl um bis zu 4 Prozentpunkte — das ist **eine einzige
Vorhersage** bei n = 22 bzw. 26.

### 5. Klassenrecalls — der wichtigste inhaltliche Befund

`zigbee` / Random Forest, gepoolt über beide Richtungen:

| Klasse | Recall | absolut |
|---|---|---|
| Erschütterung_An | **1,000** | 14/14 |
| Erschütterung_Aus | 0,929 | 13/14 |
| Fenster_Auf | 0,800 | 8/10 |
| **Fenster_Zu** | **0,500** | **5/10** |

**`Fenster_Zu` liegt bei 0,500, nicht mehr bei 0.** Meine Herleitung in §18
(aus An = 14/14, Accuracy 40/48 und Balanced Accuracy 0,807 folgt
Auf + Zu = 13 von 20) ist exakt bestätigt: 8 + 5 = 13. **Punkt 47 ist
damit belegt und §15 endgültig überholt** — die Aussage „die Richtung der
Fensteränderung liegt ausschließlich im 8444-Längenseitenkanal" ist falsch.

Konfusionsmuster: `Fenster_Zu` wird 3× als `Erschütterung_Aus` und 2× als
`Fenster_Auf` verwechselt; alle acht Fehler liegen in den beiden
Fensterklassen plus einem einzigen Vibrationsfehler.

### 6. Die Rangfolge hat sich gegenüber dem v7-Dokument gedreht

| Set (Random Forest, gepoolt) | Accuracy | Bal. Acc | Macro-F1 |
|---|---|---|---|
| **zigbee** | **0,8333** | **0,8071** | **0,8073** |
| crosslayer_with_event_dt | 0,8125 | 0,7821 | 0,7763 |
| eth_ablated | 0,8125 | 0,7821 | 0,7853 |
| zigbee_no_event_dt | 0,7917 | 0,7714 | 0,7712 |
| crosslayer_no_event_dt | 0,8125 | 0,7821 | 0,7862 |

Im v7-Dokument war Cross-Layer mit 0,833 / 0,807 / 0,798 das beste
nicht-deterministische Set. **Jetzt ist es Zigbee allein** — und Cross-Layer
liegt darunter. Die Aussage im Dokument
(„Bestes nicht-deterministisches Ergebnis: Cross-Layer + Random Forest")
gilt für den v9-Datensatz **nicht mehr** und muss ersetzt werden.

Die ehrliche Lesart ist allerdings nicht „Zigbee ist besser", sondern:
alle drei RF-Arme liegen innerhalb von **2 Prozentpunkten = 1 Vorhersage**
und sind bei n = 48 **nicht unterscheidbar**. Was man sagen kann: die
ETH-Konkatenation bringt gegenüber Zigbee allein **keinen messbaren
Vorteil** — das stützt Punkt 35 (§14).

### 7. Nebenbefund: die Signatur ist ein Lookup, keine lineare Größe

`eth_signature_baseline` + logreg erreicht exakt 0,500 Accuracy,
0,500 Balanced Accuracy, 0,3333 Macro-F1, Recalls **1 / 0 / 1 / 0**.
Das Modell kollabiert die beiden benachbarten Paare (376/378 = Auf/Zu und
426/432 = Aus/An), weil sie auf der standardisierten Einzelgröße nur 2 bzw.
6 Einheiten auseinanderliegen. SVM, Random Forest und der deterministische
Lookup erreichen alle 1,000.

Das ist ein gutes Argument für die Arbeit: die 8444-Signatur trägt die
Klasse als **Nachschlagewert**, nicht als lineare Ordnung — und rechtfertigt,
sie als deterministische Baseline getrennt zu führen statt als ML-Merkmal.

### 8. Was mit diesen Dateien NICHT prüfbar war

**A3-Missingness und Abstention sind ungetestet.** Der Datensatz enthält
**null** A3-Zeilen: 48 Zeilen, alle `train_candidate`, alle
`eth_usable_for_event_classifier = True`, alle `pair_status =
matched_regular`, `abstained_rows = 0`, `coverage = 1,0` in **allen**
50 Ergebniszeilen. Die Spalten existieren und `ml_crossrun_predictions.csv`
führt `eth_usable_for_event_classifier` und `pair_status` pro Zeile mit —
die Abstention-Logik hat also die Daten, die sie braucht, wurde aber
**nie ausgeführt**.

Fehlende Werte im Cross-Layer-Set: 44 Zeilen mit 0 NaN, 4 Zeilen mit
genau 1 NaN (`dt_prev`/`dt_next` an den Runrändern). Die Median-Imputation
berührt also 4 Zellen von 3264 — hier folgenlos, bei A3 wären es
34 von 70 Spalten in drei Zeilen.

**Zum Testen: denselben Lauf mit A3 wiederholen.** Erst dann sind
`abstained_rows`, `coverage` und `accuracy_all_counting_abstain_wrong`
belegt. → Punkt 53.

### Fazit

Rechnerisch ist alles korrekt: **jede berichtete Zahl exakt reproduziert**,
Feature-/Task-Trennung sauber, Cross-Run-Aufbau methodisch richtig. Drei
Punkte zum Nacharbeiten: die fehlende Lookup-Zeile in der Konfusionsdatei
(52), die überholte Bestwert-Aussage im v7-Dokument (§6 oben), und der
Nachweis der Abstention mit A3 (53).


---

## 22. E-W-D run01 — Rohextrakt (Schritt 1/2), 25.08.2026

`extract_raw.py` lief fehlerfrei: 3359 ETH-Pakete, 1181 Zigbee-Frames,
Dauer 1081 s bzw. 1086 s. **Der Aufnahmeplan ist exakt realisiert, aber der
Lauf hat einen echten Aufnahmedefekt: dem Zigbee-Sniffer fehlt ein
Ereignisanker.**

### Der Plan stimmt exakt

Hold-Plan E-W-D:1 = (120, 5, 15, 28, 40), Gap-Plan = (150, 105, 135, 90).
Aus den Ankern rekonstruiert:

| T | Plan | Ist-Hold | Nachr. | Muster |
|---|---|---|---|---|
| 1 | 120 s | 122,690 s | 6 | Auf → An → Aus → Zu → An → Aus |
| 2 | 5 s | 6,729 s | 4 | Auf → An → Zu → (Aus bei Zu+32,39) |
| 3 | 15 s | 16,654 s | 4 | Auf → An → Zu → (Aus bei Zu+32,42) |
| 4 | **28 s** | **29,522 s** | 4 | **Auf → Zu → An → Aus — ohne Öffnungsvibration** |
| 5 | 40 s | 41,528 s | 6 | Auf → An → Aus → Zu → An → Aus |

| nach T | geplant | gemessen |
|---|---|---|
| 1 | 150 s | 152,388 s |
| 2 | 105 s | 107,474 s |
| 3 | 135 s | 137,767 s |
| 4 | 90 s | 91,920 s |

Reihenfolge und Beträge stimmen Wert für Wert mit `capture_event_final_v9.sh`
überein, Überhang durchgängig ~2 s Bedienzeit.

**Erwartete Ereigniszahl: 6+4+4+4+6 = 24.** Auf der ETH-Seite exakt
**24 Ereignissignaturen** (159×24, 376×5, 378×5, 432×7, 426×7 = 48 Marker).

### Der Defekt: 23 Zigbee-Anker gegen 24 ETH-Signaturen

Genau eine Signatur hat **keinen** Zigbee-Anker:

> `sig 432 (Erschütterung_An)` bei rel **625,013 s** — Trial 4.

Die `wpan_seq`-Lückenanalyse (Punkt 43) belegt es direkt: bei rel 625,341
springt die Sequenz von 7 auf 9, `seq 8` fehlt. Der zugehörige **ACK** wurde
aufgezeichnet (rel 625,067, seq 8), das Datenframe nicht. Das ist derselbe
Mechanismus wie in E-W-B run02 — nur trifft es diesmal einen Ereignisanker.

**Gesamtverlust in diesem Lauf: 9 Frames von 377 = 2,39 %.**
Zum Vergleich E-W-B run02: 1 von 1193 = 0,084 %. **28-fach höhere
Verlustrate.** Verteilung:

| rel | seq | fehlend |
|---|---|---|
| 625,341 | 7 → 9 | 1 ← **Ereignisanker** |
| 761,783 | 83 → 85 | 1 |
| 793,053 | 100 → 102 | 1 |
| 794,052 | 102 → 104 | 1 |
| 809,306 | 104 → 106 | 1 |
| 930,645 | 122 → 126 | **3** |
| 1040,445 | 147 → 149 | 1 |

Sieben der neun liegen im Nachlauf nach dem letzten Trial, zwei innerhalb
der Messphase. Knoten `0x7995` und der Koordinator haben **null** Lücken —
der Verlust betrifft ausschließlich `0x748c`. Die 9 verwaisten ACKs
bestätigen die Zahl unabhängig (9 = 9).

### Warum das gefährlich ist

Der Verlust ist in den **Zigbee-Merkmalen unsichtbar**. Trial 4 sieht dort
aus wie ein regulärer 4-Nachrichten-Trial: Auf (593,308) → Zu (622,830) →
Aus (655,068), und `dt_prev(Aus) = 32,238 s` liegt genau im bekannten
Zu→Aus-Band. Nichts wirkt auffällig.

**Nur die Cross-Layer-Stufe kann es finden** — über
`eth_without_zigbee_count > 0`. Der Lauf ist damit ein unfreiwilliger,
aber wertvoller Test für Schritt 7: die Stufe **muss** hier 1 unmatched
ETH-Signatur melden. Tut sie es nicht, ist der Befund im Script.

Erwartung für die weiteren Schritte:

- `prepare_zigbee`: 23 Kandidaten, **0** Retransmissions
- `build_crosslayer_features_v3`: 23 gepaart, `zigbee_without_eth_count = 0`,
  **`eth_without_zigbee_count = 1`**
- `attach_ground_truth`: **23** Events statt 24; ein `Erschütterung_An`
  fehlt. Der API-Matcher muss das als unmatched API-Ereignis melden —
  genau der Skip-Pfad aus v6/v8.
- Klassenverteilung: Auf 5, Zu 5, An **6**, Aus 7 (statt 7/7)

### Vierte Ausprägung erneut aufgetreten

Trial 4 hat **keine Öffnungsvibration** — bestätigt durch die ETH-Seite
(nur vier Signaturen für diesen Trial, keine 432 zwischen Auf und Zu).
Das ist die Ausprägung aus E-W-B run01 Trial 5 (§3.5). Nebeneffekt: die
Regimefrage stellt sich hier gar nicht, weil ohne Öffnungsvibration kein
Restore-Timer läuft — obwohl der Ist-Hold mit 29,522 s wieder direkt auf
der Bifurkation lag. **Punkt 12 (Flag `open_without_vibration`) ist damit
zum zweiten Mal fällig.**

### Der Rest ist unauffällig

| Prüfung | E-W-D run01 | E-W-B run02 |
|---|---|---|
| Kanal offen | 99,35 % | 99,34 % |
| Streamlücke Median | 0,1535 s | 0,1538 s |
| Leerzyklus-Streamdauer | 31,1513 – 31,1556 s | 31,1536 s |
| Server-Datenpakete je Stream | 11 in 47/49 | 11 in 49/51 |
| `psum = 5635 + sig` | nur Stream 3 (Randstream) verletzt | dito |
| Readiness min | 1,150960 s | 1,148983 s |
| Bad FCS | 0 | 0 |
| Streams / 597-Marker | 49 / 48 | 51 / 50 |

Zigbee-Längen: 3:521 · 10:448 · 43:36 · 45:69 · 46:3 · 48:4 · 49:75 ·
51:2 · **52:23** · **50:0**. Wieder kein Power-Config-Report — konsistent
mit Punkt 44.

### Zweiter Befund: der WAN-Hintergrund unterscheidet sich systematisch

E-W-D hat **1552 Pakete auf Port 443** zu Cloud-IPs, E-W-B run02 nur 749 —
plus DNS und NTP. Das ist normaler Hintergrund (beide Läufe haben ihn, der
Pi routet den SHC-Cloudverkehr), aber die Menge unterscheidet sich stark.
Im Ereignisfenster (±3/+7 s) schlägt das direkt durch:

| Run | Nicht-8444-Pakete im Fenster (min / median / max) |
|---|---|
| E-W-B run01 | 4 / **8,0** / 56 |
| E-W-B run02 | 4 / **6,0** / 9 |
| **E-W-D run01** | 14 / **22,0** / 60 |

Die `eth_eth_window_*`-Merkmale zählen **allen** eth0-Verkehr, nicht nur
8444. Damit trägt diese Gruppe **Sitzungsidentität**. Für
Leave-One-Run-Out ist das nach der Argumentation aus §18 keine
Metrikverzerrung nach oben — aber sobald E-W-B und E-W-D **als
Konfigurationen** verglichen werden, kann ein Modell statt des
Konfigurationsunterschieds schlicht den WAN-Hintergrund lernen. Vor dem
ersten B-vs-D-Vergleich klären. → Punkt 55.

### Fazit

Aufnahme technisch plan-konform, aber **nicht vollständig**: ein
Ereignisanker ist im Sniffer verloren gegangen, die Verlustrate liegt
28-fach über E-W-B run02. Der Lauf ist verwendbar (23 von 24 Ereignissen),
muss aber als unvollständig geführt werden. Ob die Aufnahme wiederholt
werden sollte, hängt davon ab, ob die 2,39 % Verlust reproduzierbar sind —
wenn der nächste Lauf wieder so hoch liegt, ist es kein Zufall, sondern
Reichweite/Störung am Sniffer. → Punkt 56.


### Nachtrag zu §22 — Präzisierung nach Rückfrage (25.08.2026)

Drei Punkte aus der Rückmeldung sind richtig und teils **beweisbar** stärker
als von mir formuliert.

**1. „Capture-Lücke" statt „Verlust" — und das ist belegbar, nicht nur
vorsichtiger.** Ich hatte von 2,39 % „Sniffer-Verlust" geschrieben, was
offenlässt, ob die Frames auf der Funkstrecke verloren gingen. Sie gingen
**nachweislich nicht** verloren:

> Alle **neun** fehlenden `wpan_seq` (8, 84, 101, 103, 105, 123, 124, 125,
> 148) haben einen **verwaisten ACK** mit exakt derselben Sequenznummer.
> 1:1-Deckung, keine Ausnahme.

Der Koordinator hat also jedes der neun Frames quittiert — sie sind
angekommen. Korrekt formuliert:

| Größe | Wert |
|---|---|
| Funkverlust `0x748c` → `0x0000` | **0 von 377** |
| **Aufzeichnungslücke des Sniffers** | **9 von 377 = 2,39 %** |

Der ACK-Strom ist damit nicht nur ein Auditpfad (Punkt 43), sondern liefert
für diesen Lauf ein **Null-Funkverlust-Zertifikat**. Das ist ein besseres
Ergebnis als die ursprüngliche Formulierung und gehört so in die Arbeit.
→ §7.

**2. Der Lauf ist nicht „23 saubere Ereignisse" — zwei überlebende Zeilen
tragen falsche Werte.** Die Einordnung „das verlorene Event darf nicht
behandelt werden, als hätte es nie stattgefunden" trifft zu, ist aber noch
schärfer zu fassen: die Lücke **verfälscht die Nachbarn**.

| Anker | Klasse | Wert im Datensatz | wahrer Wert |
|---|---|---|---|
| rel 622,830 | `Fenster_Zu` | `dt_next = 32,238 s` | ~2,14 s |
| rel 655,068 | `Erschütterung_Aus` | `dt_prev = 32,238 s` | ~30,04 s |

Beide Werte liegen **exakt** im normalen Zu→Aus-Band des
4-Nachrichten-Regimes (32,3 – 32,4 s). Die Verfälschung ist also nicht nur
unsichtbar, sondern **plausibel unsichtbar** — von einem regulären
4-Nachrichten-Trial nicht unterscheidbar.

Konsequenz für den Datensatz: `E-W-D_run01` liefert **22 unbeeinträchtigte
Ereignisse + 2 mit korrumpierten dt-Merkmalen**, nicht 23 saubere. Die zwei
Zeilen sollten in den `*_no_event_dt`-Sets weiterverwendbar bleiben, in den
dt-tragenden Sets aber ausgeschlossen oder geflaggt werden.

**3. Zwei getrennte Phänomene in Trial 4 — richtig, und die Trennung ist
datenseitig belegt.**

- *Keine Öffnungsvibration:* Der Sensor hat nie gemeldet. Beleg: die ETH-Seite
  zeigt für diesen Trial nur **vier** Signaturen und **keine 432** zwischen
  Auf (593,265) und Zu (622,781). Das ist Sensorverhalten, kein Messfehler.
- *Verlorener 432-Anker:* Die Signatur bei 625,013 liegt **2,23 s nach dem
  Schließen** — das ist der **Schließ**-Stoß, δ_zu im bekannten Band
  [1,72; 2,41] s. Ein Messfehler, kein Sensorverhalten.

Die beiden dürfen in der Arbeit nicht vermengt werden. `open_without_vibration`
als **Trial-/QC-Metadatum** aufzunehmen (nicht als ML-Merkmal) ist richtig:
es beschreibt natürliche Sensorvariation. Als Merkmal je Event wäre es ein
Proxy für die Trialstruktur.

**4. Zum A/B-Vergleich der ETH-Merkmale: welche Merkmale genau betroffen
sind.** Ich habe die Definitionen gegen den E-W-B-run02-Datensatz
zurückgerechnet:

| Merkmalsgruppe | Basis | WAN-kontaminiert? |
|---|---|---|
| `eth_eth_window_packet_count`, `_byte_count` | **aller** eth0-Verkehr | **ja** |
| `eth_eth_frame_len_mean/median/std/max` | **aller** eth0-Verkehr | **ja** |
| `eth_eth_iat_mean/median/std_s` | **aller** eth0-Verkehr | **ja** |
| `eth_eth_tcp_payload_packet_count`, `_byte_count` | **aller** TCP | **ja** |
| `eth_eth_8444_packet_count`, `_tcp_payload_byte_count` | portgefiltert 8444 | nein |
| `eth_eth_client_to_shc_*`, `eth_eth_shc_to_client_*` | `ip_src`/`ip_dst` = Pi ↔ SHC, also **nur LAN** | nein |
| alle übrigen `eth_*` (Streammerkmale) | ein 8444-Stream | nein |

**Genau 11 von 33 Merkmalen im `eth_ablated`-Set sind betroffen**, 6 der
`eth_eth_*`-Gruppe sind bereits sauber. Der A/B-Vergleich lässt sich damit
präzise formulieren:

> **A** = aktuelles Set (33). **B** = dieselben 33, aber die 11
> Fenstermerkmale auf Port 8444 eingeschränkt neu berechnet.

Nicht „B hat weniger Merkmale", sondern „B hat dieselben Merkmale über einer
sauberen Grundgesamtheit" — das macht A und B direkt vergleichbar.

Eine Einschränkung zur Interpretation: mit **einem** Lauf je Konfiguration
lässt sich nicht trennen, ob der WAN-Unterschied eine Eigenschaft der
**Konfiguration** oder der **Sitzung** ist (Tageszeit, Cloud-Sync,
Zertifikatserneuerung — in E-W-D sind 51 x509-Pakete im Capture). Zeigt
E-W-D run02 wieder ~22 Nicht-8444-Pakete je Fenster, ist es sitzungsübergreifend;
liegt es bei 6–8 wie E-W-B, war es Zufall. Das ist billig zu prüfen und
sollte **vor** dem B-vs-D-Vergleich passieren.

**5. Nicht wiederholen — zugestimmt, mit einer Ergänzung.** Der Lauf ist als
Prüffall wertvoll: er ist der erste, der `eth_without_zigbee_count > 0`
auslösen **muss**. Ich würde ihn zusätzlich als **Regressionstest**
aufbewahren (analog Punkt 25), weil dieser Codepfad sonst nirgends abgedeckt
ist. Statusfeld `VALID_WITH_CAPTURE_LOSS` in der Run-QC ist die richtige
Ablage.


---

## 23. Vollreview Stand D01 + LORO (26.08.2026)

Alle Dateien vom Gerät gestaged und unabhängig nachgerechnet.

### Was bestätigt ist

| Prüfung | Ergebnis |
|---|---|
| `train_ml_crossrun_v3` → `v4`, Zeile für Zeile | **exakt die angekündigten Änderungen**, nichts sonst: Run-Guard, `train_runs`-String, Scope-Namen, Zeilenumbrüche. Modelle, Hyperparameter, Seed, `VarianceThreshold`, Imputation, Skalierung, Abstention, Metriken identisch |
| **Preprocessing im Fold** | `SimpleImputer` / `VarianceThreshold` / `StandardScaler` liegen **innerhalb** der `Pipeline` → nur auf Trainingsfold gefittet. **Keine Leckage.** Die in §21 offene Frage ist damit beantwortet |
| LORO-Struktur | 3 Folds, `train_run` = „A+B", Testgrößen 22 / 26 / 23, Coverage 1,0 |
| Alle Metriken (full **und** Ablation) | **null Abweichung** gegen eigene Nachrechnung, `pooled_loro` == Vereinigung der Folds |
| Clock-Fit D01 | Skew **−165,754 ppm** und `fit_residual_median_abs_s` **0,002131 s** unabhängig reproduziert |
| Retransmissionen D01 | 9 unabhängig gefunden, **keine davon 52 B** — die Aufteilung 1 counter + 8 poll stimmt |
| Leckage im 71-Zeilen-Datensatz | keine disjunkten Klassenintervalle, keine run-gebundenen Merkmale |
| GT-Ausgabe D01 | 23 Events, `evt017` korrekt Trial 4 |

### Capture-Loss: Beleg ist erdrückend

Das Uhrenmodell aus den 23 gepaarten Ankern sagt für die unmatched
432-Signatur (ETH-rel 625,013) eine Zigbee-Zeit von **rel 625,0636** voraus.
Der verwaiste ACK `seq 8` liegt bei **rel 625,0667** — **3,1 ms Abweichung**.
Der nächstgelegene andere ACK ist 220 ms entfernt. Im Fenster 623,5 – 627,0
gibt es von `0x748c` ausschließlich 10-B-Polls (seq 5, 6, 7, 9, 10, 11, 12);
kein Frame anderer Länge, das als Ereignis fehlinterpretiert worden sein
könnte. **Alternativerklärungen sind ausgeschlossen.**

### Befund 1 — die Ablation entfernt die falschen Merkmale

`eth_eth_frame_len_mean` **ist exakt** `eth_eth_window_byte_count /
eth_eth_window_packet_count` (nachgerechnet, alle 71 Zeilen). Die Ablation
hat Zähler und Nenner entfernt und **den Quotienten behalten**.

Run-Trennschärfe D01 gegen B (AUC, 1,0 = perfekte Trennung):

| Merkmal | AUC | in der Ablation entfernt? |
|---|---|---|
| `eth_eth_frame_len_std` | **0,882** | nein |
| `eth_eth_frame_len_median` | **0,806** | nein |
| `eth_eth_iat_median_s` | **0,802** | nein |
| `eth_eth_iat_mean_s` | 0,749 | nein |
| `eth_eth_tcp_payload_packet_count` | 0,679 | nein |
| `eth_eth_window_packet_count` | 0,663 | **ja** |
| `eth_eth_iat_std_s` | 0,661 | nein |
| `eth_eth_tcp_payload_byte_count` | 0,661 | nein |
| `eth_eth_window_byte_count` | 0,661 | **ja** |

Entfernt wurden die **zwei schwächsten** Run-Diskriminatoren der Gruppe.
Insgesamt sind **11** Merkmale auf allen eth0-Verkehr gerechnet, nicht 2
(§22). Die Schlussfolgerung „die Generalisation kommt nicht von diesen
Merkmalen" ist damit **nicht belegt** — der Konfounder wurde nicht entfernt.

### Befund 2 — die Ablationsdifferenzen sind Einzelfall-Rauschen

**16 von 1775 Vorhersagen** ändern sich (0,9 %). Im D01-Fold ändert sich je
Zelle 1–2 Vorhersagen von 23; **1/23 = 4,35 Prozentpunkte**. Der viel
zitierte Sprung `eth_ablated` RF 0,848 → 0,900 ist **genau eine**
Vorhersage. Keine der Differenzen ist interpretierbar.

### Befund 3 — v9 bricht eine dokumentierte Invariante

Der Docstring von `propagate_causal_context` sagt weiterhin:

> „Erschuetterung_Aus: erbt vom letzten vorherigen Erschuetterung_An […]
> Dadurch bleibt z. B. ein verzögerter Auto-Restore bei seinem kausalen
> Trial, selbst wenn er zeitlich bereits im nächsten Trial/Failure-Fenster
> liegt."

Genau diese Invariante hebt v9 auf. Gegenbeispiel:

```
An(Trial N, t=100)  …  Fenster_Auf(Trial N+1, t=115)  …  Aus(t=130,01)
v8: last_shock_on -> Trial N   (richtig)
v9: window_ts > shock_ts -> Trial N+1   (falsch)
```

Erreichbar, sobald der Abstand zwischen der letzten Vibration eines Trials
und dem Öffnen des nächsten unter 30 s fällt. Im aktuellen E-W-Plan
(Gaps ≥ 90 s) unmöglich, in A3 / E-COMBI / E-M / künftigen Kurzgap-Läufen
sehr wohl.

**Zusätzlich unverändert fehlerhaft:** `Erschuetterung_An` erbt weiterhin
**bedingungslos** von `last_window_transition`. Geht ein `Fenster_*`-Frame
im Capture verloren — bei 2,4 % Lückenrate real möglich —, erbt das An
denselben stale Kontext. Die Härtung ist einseitig.

**Vorschlag statt „neuere gewinnt": physikalischer Toleranztest.**

```
Aus bei t gehört zu An bei t_a, falls |t - t_a - 30,01| < tol
sonst  zu Zu bei t_z,           falls |t - t_z - 32,40| < tol
sonst  -> gt_context_resolved = False   (explizit ungeklärt, nicht raten)
```

Das ist robust gegen beide Fehlermoden **und** gegen beliebige Gap-Pläne,
und es erzeugt erstmals ein Flag statt einer stillen Annahme.

### Befund 4 — Regressionstests decken den Zweig ab, beweisen aber wenig

Der geänderte Zweig **wird** ausgeführt: in A3 dreimal, in jedem
4-Nachrichten-Trial von B01/B02. v9 wählt dort tatsächlich eine **andere
Quelle** (Zu statt An) — aber mit identischem Trial und identischer Phase,
deshalb sind die Dateien byte-gleich. Das zeigt: kein Absturz, keine
Regression bei vollständigen Sequenzen. Es zeigt **nicht**, dass die neue
Regel kausal richtig ist. Ungetestet bleiben: der Fehlermodus oben, „beide
Quellen stale", der Motion-Knoten, und `Erschuetterung_An` bei verlorenem
Fensterframe. → synthetische Unit-Tests mit handgebauten Sequenzen.

### Befund 5 — der Capture-Loss ist nirgends in den Daten markiert

`labeled_events.csv` hat **keine** Spalte, die den Run oder die zwei
betroffenen Zeilen kennzeichnet. `VALID_WITH_CAPTURE_LOSS` existiert nur in
der Prosa. Betroffen:

| Event | Klasse | Wert | physikalisch |
|---|---|---|---|
| `evt016` | `Fenster_Zu` | `dt_next = 32,238 s` | ~2,2 s |
| `evt017` | `Erschütterung_Aus` | `dt_prev = 32,238 s` | ~30,0 s |

Beide sind `gold` und `valid_for_training_default = True`. **`evt016` wird
im Fold B01+B02 → D01 als `Fenster_Auf` fehlklassifiziert** — der Verlust
kostet den Headline-Fold also real 4,3 Prozentpunkte.

### Befund 6 — „Cross-Configuration" ist für B vs. D zu stark

Laut `capture_event_final_v9.sh` verwenden B und D dasselbe Gerät und
dieselbe Hold-Menge {5, 15, 28, 40, 120}, nur in anderer Permutation und
mit anderen Gaps. B → D ist damit primär ein **Zeitplan**-Generalisierungstest.
Zusätzlich sind bei einem einzigen D-Run Konfiguration, Sitzung, WAN-Last
**und Snifferzustand** (2,39 % vs. 0,084 % Lücken) vollständig konfundiert.
Bezeichnung entweder auf `cross_schedule` ändern oder den B/D-Unterschied
explizit benennen. → offene Frage an die Aufnahmeplanung.

### Kleinigkeiten

- `ml_crossrun_confusion_matrices.csv` fehlt weiterhin
  `deterministic_signature_lookup` (Punkt 52): 1704 statt 1775 Zellen,
  Differenz **71** = ein voller Durchlauf.
- `build_lookup` greift mit `X.iloc[:, 0]` **positionsbasiert** auf die
  Signaturspalte zu. Bei geänderter Spaltenreihenfolge still falsch.
  Besser auf `eth_signature_len` per Name.
- 12 Merkmale sind über alle drei Runs konstant. `VarianceThreshold` wirft
  sie im Fold korrekt raus — die berichteten Setgrößen (34 / 33 / 68)
  überzeichnen die effektive Dimension aber weiterhin.


### Nachtrag §23 — vollständige 11-Merkmale-Ablation ausgeführt (26.08.2026)

**Die 11 kontaminierten Merkmale (Grundgesamtheit: aller eth0-Verkehr)**

| Merkmal | AUC D01 vs. B | Nachweis |
|---|---|---|
| `eth_eth_frame_len_std` | **0,882** | Std über alle Fensterpakete |
| `eth_eth_frame_len_median` | **0,806** | Median über alle Fensterpakete |
| `eth_eth_iat_median_s` | **0,802** | IAT über alle Fensterpakete |
| `eth_eth_iat_mean_s` | 0,749 | dito |
| `eth_eth_tcp_payload_packet_count` | 0,679 | alle TCP-Pakete inkl. 443 |
| `eth_eth_window_packet_count` | 0,663 | Definition, gegen tshark verifiziert |
| `eth_eth_iat_std_s` | 0,661 | dito |
| `eth_eth_tcp_payload_byte_count` | 0,661 | alle TCP-Payload-Bytes inkl. 443 |
| `eth_eth_window_byte_count` | 0,661 | Summe `frame_len` aller Fensterpakete |
| `eth_eth_frame_len_mean` | 0,588 | **Identität:** `= window_byte_count / window_packet_count`, über alle 71 Zeilen exakt |
| `eth_eth_frame_len_max` | — | konstant 1514, von `VarianceThreshold` ohnehin entfernt |

**Die 6 sauberen Fensteraggregate bleiben — und belegen die Diagnose:**
`eth_eth_8444_packet_count` (AUC 0,527), `_8444_tcp_payload_byte_count`
(0,534), `client_to_shc_packet/byte_count` (0,551 / 0,551),
`shc_to_client_packet/byte_count` (0,536 / 0,534). **Praktisch keine
Run-Trennung.** Die Kontamination sitzt vollständig in den 11.

Setgrößen nach vollständiger Ablation: `eth_ablated` 33 → **22**,
`crosslayer_with_dt` 68 → **57**, `crosslayer_no_dt` 66 → **55**.

**Ausgeführt mit `train_ml_crossrun_v4.py`, unverändert, Seed 42:**

| Set / Modell | FULL | ABL-2 | **ABL-11** |
|---|---|---|---|
| *Fold B01+B02 → D01 (Macro-F1, n=23)* | | | |
| `eth_ablated` RF | 0,848 | 0,900 | **0,900** |
| `eth_ablated` SVM | 0,616 | 0,651 | **0,709** |
| `eth_ablated` logreg | 0,440 | 0,440 | **0,739** |
| `crosslayer_with_dt` RF | 0,853 | 0,853 | **0,853** |
| `crosslayer_no_dt` logreg | 0,322 | 0,322 | **0,538** |
| `zigbee` SVM | 0,856 | 0,856 | **0,856** |
| *Gepoolt über alle 3 Folds (n=71)* | | | |
| `crosslayer_with_dt` RF | 0,874 | 0,874 | **0,874** |
| `eth_ablated` RF | 0,839 | 0,856 | **0,876** |
| `zigbee` RF | 0,827 | 0,827 | **0,819** |

Geänderte Vorhersagen: **75 von 1775 = 4,2 %** (gegen 16 = 0,9 % bei der
2-Merkmale-Ablation). Die vollständige Ablation greift also **fünfmal
stärker** — die alte war tatsächlich fast wirkungslos.

**Ergebnis: die Leistung bricht nicht ein.** `crosslayer_with_dt` RF bleibt
bei exakt 0,874, `eth_ablated` RF **verbessert sich** auf 0,876. Die
ursprüngliche Schlussfolgerung („die Generalisation hängt nicht am
Hintergrundtraffic") **hält also** — aber sie ist **erst jetzt geprüft**.
Vorher war der Test wirkungslos.

Nebenbefund: die kontaminierten Merkmale **schadeten** den linearen
Modellen deutlich (`eth_ablated` logreg 0,440 → 0,739 = +6,9 Vorhersagen,
`crosslayer_no_dt` logreg 0,322 → 0,538 = +5,0). Der Random Forest ist
gegen sie robust (identische Werte), logreg und SVM nicht.

**Einschränkung, die in die Arbeit gehört:** für `window_*`- und
`tcp_payload_*`-Merkmale gibt es saubere 8444-Äquivalente, die im Set
bleiben — deren Entfernung ist ein reiner Konfound-Test. Für
`frame_len_*` und `iat_*` gibt es **kein** sauberes Äquivalent; ihre
Entfernung vermischt „Konfound entfernt" mit „Signal entfernt". Da die
Leistung nicht einbricht, ist das hier folgenlos; wollte man beides
trennen, bräuchte man die auf Port 8444 **neu berechnete** Variante
(Eingriff in `build_eth8444_features.py`).

**Kleiner Fehler in der bestehenden Ablationskopie:**
`ML_dataset_v9_B01_B02_D01_no_eth_window/ml_feature_manifest.csv` und
`ml_dataset_manifest.json` wurden **nicht** mitgezogen — sie melden
weiterhin 33 `eth_ablated`-Merkmale und führen
`eth_eth_window_packet_count` / `_byte_count` als enthalten. Die Datei hat
31 Spalten. Das Manifest ist der Auditpfad und darf nicht lügen.
→ Punkt 61.


---

## 24. ABL-11 — Abnahme und Freigabe (26.08.2026)

### Datensatz: einwandfrei

| Prüfung | Ergebnis |
|---|---|
| Byte-identisch geblieben | `ml_master.csv`, `ml_ids.csv`, `ml_role_assignments.csv`, `ml_zigbee.csv`, `ml_zigbee_no_event_dt.csv`, `ml_eth_signature_baseline.csv` |
| Verändert | genau die 3 Event-Classifier-Dateien + die 2 Manifeste |
| Entfernte Spalten | **exakt die 11**, keine hinzugefügt, in allen drei Dateien |
| Metadatenblock | identisch |
| Verbliebene Werte | **bit-exakt** identisch, 71 == 71 Zeilen |
| Manifest-CSV ↔ JSON ↔ Datei | 22 / 57 / 55 in allen drei Quellen, Flags == Spalten |
| Zigbee im Manifest | unverändert 34 |

`make_eth0_ablation11.py` ist sauber gebaut: `copytree` zuerst, Vorprüfung
auf Mitgliedschaft, JSON-Counts **aus dem aktualisierten Manifest abgeleitet**
statt hartkodiert, Residual-Check nach dem Schreiben, Abbruch bei
existierendem Zielordner. Der Provenance-Block
`eth0_background_ablation` dokumentiert auch die Einschränkung zu
`frame_len_*`/`iat_*` — genau richtig.

### Trainingsergebnisse: alle nachgerechnet

Alle `single_test_run`- und `pooled_loro`-Zeilen der ABL-11-Ergebnisse
**null Abweichung** gegen eigene Nachrechnung. FULL und ABL-11 liefen mit
identischen Folds, Modellen, Zeilenzahlen (22/26/23), identischer
Ereignismenge und identischem `y_true`. Geänderte Vorhersagen:
**70 von 1775 = 3,94 %**, Verteilung **49 logreg / 15 svm / 6 rf** —
beides exakt bestätigt.

### Meine früheren Zahlen waren falsch — Ursache gefunden

Ich hatte 0,876 / 0,819 und 75/1775 genannt. **Ihre Zahlen sind richtig,
meine waren Umgebungsartefakte.** Der Beweis ist die Invariante, die sie
selbst benutzt hat:

> `zigbee` wird von ABL-11 nicht berührt. Ihr FULL und ihr ABL-11 liefern
> beide **0,826768**. Mein ABL-11 lieferte **0,818884** — bei identischen
> Daten.

Direkter Vergleich ihrer und meiner ABL-11-Vorhersagen: **7 von 1775
unterschiedlich, alle im Random Forest**, davon 3 im unveränderten
Zigbee-Set. Mein Container läuft sklearn **1.8.0**; RF-Aufbau und
Tie-Breaking unterscheiden sich zwischen Versionen.

**Regel daraus (zum zweiten Mal in diesem Projekt — dieselbe Fehlerart wie
beim Smoke-Test v2):** Zahlen, die ich in meiner Umgebung rechne, sind
**nie** für die Arbeit zu übernehmen. Sie taugen nur für Richtungsaussagen,
und auch das nur, wenn eine **Invariante** (ein von der Änderung
unberührtes Set) vorher bestätigt, dass die Umgebungen übereinstimmen.
→ §7.

### Kontrollexperiment zur Nebeninterpretation

Die Deutung „die all-eth0-Merkmale beeinflussen vor allem LogReg, RF ist
robust" ist **nur zur Hälfte belegt**. Gegenprobe: statt der 11
Nuisance-Merkmale je **11 zufällige andere** Merkmale aus denselben Sets
entfernen (5 Ziehungen, alles in einer Umgebung, Umgebungseffekt kürzt
sich raus):

| Variante | geändert gesamt | logreg | svm | rf |
|---|---|---|---|---|
| **ABL-11** | **73** | **49** | **15** | **9** |
| zufällig, seed 1 | 34 | 18 | 6 | 10 |
| zufällig, seed 2 | 42 | 23 | 11 | 8 |
| zufällig, seed 3 | 27 | 10 | 10 | 7 |
| zufällig, seed 4 | 43 | 21 | 10 | 12 |
| zufällig, seed 5 | 34 | 19 | 9 | 6 |

- **LogReg: belegt.** 49 gegen einen Kontrollbereich von 10 – 23 — klar
  außerhalb. Die Empfindlichkeit ist **spezifisch für diese 11**.
- **SVM: schwach belegt.** 15 gegen 6 – 11 — knapp außerhalb, mehr nicht.
- **RF: nicht belegt.** 9 liegt **mitten im Kontrollbereich 6 – 12**. Der
  Random Forest reagiert auf das Entfernen *irgendwelcher* 11 von 33
  Merkmalen genauso wenig. Die Aussage muss also lauten: „RF ist
  allgemein unempfindlich dagegen, welche 11 ETH-Merkmale entfernt
  werden" — **nicht** „RF ist robust gegen diesen Konfounder".

### Kleinigkeiten

1. **`expected_counts = {22, 57, 55}` ist hartkodiert** (Zeile ~150) und
   bricht als einziger Teil mit dem sonst abgeleiteten Ansatz. Bei einem
   künftigen `build_ml_dataset_v10` mit geänderten Feature-Sets bricht das
   Script ab, obwohl es richtig gearbeitet hat. Besser: Sollwert aus dem
   Quellmanifest minus 11 berechnen.
2. **`excluded_reason` wird nicht gesetzt.** Die 11 stehen jetzt mit
   `eth_ablated = False` und leerem `excluded_reason` im Manifest — der
   Auditpfad sagt nicht mehr, *warum*. Ein
   `excluded_reason = "eth0_background_ablation"` schließt das.
3. **`df.to_csv(...)` ohne `float_format="%.9f"`**, anders als
   `build_ml_dataset_v9`. Werte sind nachweislich bit-exakt gleich, also
   folgenlos — aber ein Byte-Diff gegen FULL ist dadurch nicht möglich.
4. `deterministic_signature_lookup` fehlt weiterhin in **beiden**
   Konfusionsdateien (1704 statt 1775). Punkt 52, unverändert offen.
5. `eth_eth_window_packet_count` behält korrekt `ids = True` — `ml_ids.csv`
   ist unverändert, die Aufgabentrennung stimmt.

### Ist „kein Performance-Einbruch" gerechtfertigt?

Ja — als **Nullbefund mit ausreichender Trennschärfe für die starke
Hypothese**. Trüge der Hintergrundverkehr die Generalisation, müsste die
Leistung nach Entfernung des gesamten Blocks Richtung Dummy-Baseline
(0,26 – 0,29) fallen. Sie bleibt bei 0,874 (`crosslayer_with_dt` RF,
identisch) bzw. steigt auf 0,890 (`eth_ablated` RF). Ein Effekt dieser
Größe wäre bei n = 71 sicher sichtbar gewesen.

Was der Test **nicht** ausschließt: einen kleinen Beitrag von wenigen
Prozentpunkten. Bei 71 Zeilen ist das nicht auflösbar. Die Formulierung
„nicht **hauptsächlich** getragen" ist deshalb genau richtig und sollte so
bleiben — „ausgeschlossen" wäre zu stark.

Der Anstieg `eth_ablated` RF 0,839 → 0,890 sind **3 Vorhersagen**. Die
Einordnung als nicht belastbarer Gewinn ist korrekt.

### Freigabe

ABL-11 kann eingefroren werden. Vor dem Einfrieren würde ich nur die zwei
Manifest-/Script-Kleinigkeiten (1) und (2) nachziehen — beide betreffen
den Auditpfad, nicht die Zahlen, und beide sind Einzeiler.


---

## 25. Review `attach_ground_truth_v10.py` (26.08.2026)

Auf B01, B02, D01 und A3 ausgeführt und gegen v9 verglichen; zusätzlich
sieben synthetische Kantenfälle direkt gegen `propagate_causal_context`.

### Null Regression

| Run | Zeilen | abweichende Altspalten |
|---|---|---|
| B01 | 22 == 22 | **keine** |
| B02 | 26 == 26 | **keine** |
| D01 | 23 == 23 | **keine** |
| A3 | 12 == 12 | **keine** |

v10 ist damit eine **strikte Erweiterung** von v9: 10 neue Spalten, kein
einziger geänderter Altwert. Die eingefrorenen Ergebnisse bleiben gültig.

### D01 löst genau richtig auf

| Event | Klasse | Trial | Quelle | Δ | Residuum |
|---|---|---|---|---|---|
| evt016 | Fenster_Zu | 4 | manual_direct | — | — |
| **evt017** | **Erschütterung_Aus** | **4** | **`window_close_restore_timer`** | **32,233 s** | **−0,167 s** |

`gt_dt_context_broken = True` für **genau evt016 und evt017**, mit Begründung
`unmatched_api_between_neighbors:api_index=16,class=Erschuetterung_An`.
Punkt 59 ist damit erledigt.

Residuen über alle Runs: Shock-Timer −0,014 … +0,005 s, Close-Timer
−0,167 … +0,051 s. Das Residuum ist selbst ein Diagnosewert — evt017 hat mit
−0,167 s das größte, und das ist genau die Zeile mit dem Capture-Loss.

### Sieben synthetische Kantenfälle — alle bestanden

| Fall | Erwartung | Ergebnis |
|---|---|---|
| A) `Fenster_Auf`(T2) zwischen `An`(T1) und dessen Restore | Aus → T1 | **OK** — der Fall, an dem v9 scheiterte |
| B) `An` in T2 fehlt (D01-Muster) | Aus → T2 via Zu-Timer | OK |
| C) Aus 400 s nach An, kein Zu | unresolved | OK — **kein Raten** |
| D) freistehender `An` 98 s nach `Auf` | An und Aus unresolved | OK |
| E) 5. Muster `Auf-An-Zu-Aus-An-Aus` | alles T1, beide Aus via An-Timer | OK — **v9 löste das erste Aus über Zu auf** |
| F) `Fenster_Zu` in T2 fehlt | An/Aus → T2 via Auf | OK |
| G) erstes Aus fehlt, nur zweiter Restore beobachtet | T1 | OK |

Der „Verbrauch" des Shock-On nach jedem Aus ist der Mechanismus, der B und G
ohne Sonderfall löst. Sauber gebaut.

### Toleranzfenster: eigene Sorge geprüft und **zurückgenommen**

Ich wollte anmerken, dass `close_restore_expected = 32,40` zu weit oben
liege. Die Daten sagen das Gegenteil — und liefern dabei einen neuen
physikalischen Befund:

> **Öffnungs- und Schließstoß haben disjunkte Latenzen.**
> Kontakt → Vibration nach `Fenster_Auf`: **1,549 – 2,123 s** (n = 15, Mittel 1,851).
> Nach `Fenster_Zu`: **2,250 – 2,468 s** (n = 7, Mittel 2,346).
> Die Bereiche überlappen **nicht**.

Damit ist der physikalische Zu→Aus-Bereich 30,01 + [2,250; 2,468] =
**[32,26; 32,48]**, beobachtet [32,233; 32,451]. Das Fenster
32,40 ± 1,0 = [31,40; 33,40] hat **0,86 s Reserve unten und 0,92 s oben**.
Gut zentriert, nichts zu ändern. Analog An→Aus: beobachtet
[29,996; 30,015] gegen [29,01; 31,01], Reserve 0,99 s beidseitig.

→ §3.5 um die Trennung der beiden Stoßlatenzen ergänzen.

### Ein Punkt, der eine bewusste Entscheidung braucht

`gt_context_resolved` ist **nicht** mit `gt_valid_for_training_default`
verknüpft (per Docstring Absicht: reine QC-Spalte). Konsequenz: ein Event
mit unaufgelöstem Kontext hat **keine belastbare Trial-Zuordnung**, bleibt
aber `gold` und trainingsfreigegeben.

Für den **Event-Classifier** ist das vertretbar — die Klasse kommt aus der
API, nicht aus dem Trial. Für **`trial_group_id`** und damit für jede
trial-gruppierte CV ist es das nicht: solche Zeilen landen in
`#trial_missing`. `build_ml_dataset` warnt zwar, aber mehr auch nicht.

Zu entscheiden, bevor der erste Run mit unresolved-Events kommt: entweder
(a) `gt_valid_for_training_default = False` bei `gt_context_resolved =
False`, oder (b) bewusst zulassen und dafür `trial_group_id` bei
unresolved auf einen eigenen Sentinel setzen. In den vier vorliegenden Runs
ist **alles aufgelöst** (22/22, 26/26, 23/23, 12/12), der Pfad ist also
ungetestet.

### Kleinigkeiten

- `Erschuetterung_An` schreibt kein `gt_context_expected_delay_s` und kein
  Residuum (Bereichsprüfung 0,5 – 5,5 s statt Punktschätzung). Da Öffnungs-
  und Schließstoß jetzt nachweislich trennbar sind (1,85 vs. 2,35 s), ließe
  sich auch hier ein Erwartungswert je Auslöserklasse führen — dann wäre das
  Residuum durchgängig auswertbar. Nice-to-have, nicht nötig.
- A3: `evt008` (`derived_sequence`) wird über
  `window_close_restore_timer` aufgelöst, bleibt aber korrekt
  `gt_tier = derived` und **nicht** trainingsfreigegeben. Keine
  stille Aufwertung.
- `SHOCK_AFTER_TRIGGER_MAX_S = 5,5` ist bei beobachteten 1,55 – 2,47 s
  sehr großzügig, aber unschädlich: der einzige Effekt ist, dass ein
  freistehender Stoß bis 5,5 s nach einer Transition noch zugeordnet wird.

### Entscheidung zur Eligibility (26.08.2026) — und was noch fehlt

Beschlossen: **nicht** an `gt_valid_for_training_default` koppeln, sondern
eine eigene Spalte

```
gt_valid_for_trial_group_cv = gt_valid_for_training_default and gt_context_resolved
```

Semantisch richtig: Goldklasse vorhanden + Trial unsicher → darf in
LORO/run-basierte Auswertung, nicht in trial-gruppierte CV. Ein Event wegen
unsicherem Trial-Kontext ganz zu verwerfen wäre zu viel.

**Zwei Ergänzungen dazu.**

**1. Diese Spalte ist auf den vorhandenen Daten ein No-op.** Nachgerechnet:

| Run | `train` | `trial_group_cv` | **`not dt_broken`** |
|---|---|---|---|
| B01 | 22 | 22 | 22 |
| B02 | 26 | 26 | 26 |
| D01 | 23 | 23 | **21** |
| A3 | 8 | 8 | 8 |

Die Spalte, die **heute** greift, ist die symmetrische Gegenstückspalte:

```
gt_valid_for_event_dt_features = gt_valid_for_training_default and not gt_dt_context_broken
```

Sie schließt in D01 genau `evt016` und `evt017` aus den **dt-tragenden**
Sets aus — und `evt016` ist die Zeile, die im Fold B01+B02 → D01 als
`Fenster_Auf` fehlklassifiziert wird. Ohne diese Spalte bleibt
`gt_dt_context_broken` ein Flag, das niemand liest. Beide Spalten gehören
zusammen in denselben v10-Nachtrag.

**2. Beide Spalten verschwinden ohne Anpassung in `build_ml_dataset`.**
`candidate_feature_columns` überspringt alles mit Präfix `gt_` (gut, kein
Leck), aber `base_metadata()` trägt nur `gt_trial`, `gt_phase`,
`gt_source`, `gt_tier` weiter. Die neuen Flags landen damit in **keiner**
Task-CSV — dieselbe Bugklasse wie bei `eth_usable_for_event_classifier`
(Punkt 37), jetzt zum dritten Mal. Beide in `base_metadata()` aufnehmen.

**3. Der `trial_unresolved`-Sentinel gehört nicht in v10.** `trial_group_id`
entsteht in `build_ml_dataset`. `gt_trial` sollte bei unresolved **leer
bleiben** — etwas hineinzuschreiben würde wie eine gültige Trialzuordnung
aussehen. Die Unterscheidung „missing weil unresolved" vs. „missing sonst"
ist eine Dataset-Builder-Änderung.

### Belastbarkeit des Latenzbefunds — quantifiziert

Die Vorsicht („in der vorliegenden Stichprobe") ist berechtigt, und zwar
messbar:

| | n | Bereich | Streuung |
|---|---|---|---|
| Auf → An | 15 | 1,549 – 2,123 s | 0,174 s |
| Zu → An | 7 | 2,250 – 2,468 s | 0,088 s |

**Lücke zwischen den Bereichen: 0,127 s** — das sind nur **0,73 ×** die
Streuung der Öffnungsgruppe. Der **Lageunterschied** ist hochsignifikant
(exakter Permutationstest bei vollständiger Trennung:
p = 1/C(22,7) = 5,9 · 10⁻⁶). Die **Aussage „disjunkt"** ist dagegen fragil:
bei n = 7 auf der Schließseite und 0,127 s Abstand kann eine einzige neue
Messung die Trennung schließen.

Formulierung für die Arbeit: *„Der Lageunterschied ist deutlich; die
beobachteten Bereiche überlappen in der vorliegenden Stichprobe nicht, bei
einem Abstand von 0,127 s und n = 7 auf der Schließseite ist das jedoch
nicht als allgemeine Geräteeigenschaft zu lesen."*

### Fazit

**Ja, das macht Sinn — und es hält allen Tests stand, die ich fahren
konnte.** Punkt 58 und Punkt 59 sind erledigt. Vor dem Einfrieren: beide
Eligibility-Spalten ergänzen (nicht nur die eine) und im nächsten
`build_ml_dataset` in `base_metadata()` durchreichen. `expected_delay` für
`Erschuetterung_An` bewusst **nicht** — Diagnosekomfort, keine
Fehlerkorrektur; v10 nicht unnötig aufblasen.


## Änderungsprotokoll

| Datum | Änderung |
|---|---|
| 26.08.2026 | **Repo-Aufräumen geprüft.** Scripte korrekt nach `ids/archive/` verschoben, alte pcaps nach `dataset/archive/`, md-Dateien nach `md-files/` — nichts davon verloren. v10 bringt `gt_valid_for_trial_group_cv` **und** `gt_valid_for_run_group_cv` mit, `build_ml_dataset_v10` reicht sie als Metadaten durch → **Punkt 64 erledigt**. **Vier Befunde:** kein v10-FULL-Trainingslauf (65, blockierend), v9-Artefakte gelöscht statt archiviert (66), `capture_event_final_v9.sh` weg (67), Netzwerkschlüssel in der Git-History (68). |
| 26.08.2026 | **Eligibility-Entscheidung festgehalten (§25 erweitert).** `gt_valid_for_trial_group_cv` statt Kopplung an die Trainingsfreigabe — richtig, aber auf allen vier Runs ein **No-op**. Die Spalte, die heute greift, ist das Gegenstück `gt_valid_for_event_dt_features` (D01 23 → 21, Punkt 63). Zusätzlich: beide Flags erreichen ohne `base_metadata()`-Anpassung keine Task-CSV (Punkt 64, dritte Wiederholung von Punkt 37). Latenzbefund quantifiziert: Lücke **0,127 s** = 0,73 × Streuung der Öffnungsgruppe, Lageunterschied p = 5,9 · 10⁻⁶, „disjunkt" bei n = 7 aber fragil. |
| 26.08.2026 | **`attach_ground_truth_v10.py` geprüft und ausgeführt (neuer §25).** Null Regression auf B01/B02/D01/A3 — 10 neue Spalten, kein geänderter Altwert. D01 löst `evt017` korrekt über den Zu-Timer auf (Residuum −0,167 s) und flaggt genau evt016/evt017 als `dt_context_broken`. **Sieben synthetische Kantenfälle bestanden**, darunter der Fall, an dem v9 scheiterte, und drei „nicht raten"-Fälle. **Eigene Sorge zur Fensterzentrierung geprüft und zurückgenommen** — dabei neuer physikalischer Befund: Öffnungs- (1,549–2,123 s) und Schließstoß (2,250–2,468 s) haben **disjunkte** Latenzen; §3.5 ergänzt. Punkte 58 und 59 erledigt, Punkt 62 (Kopplung `gt_context_resolved` ↔ Trainingsfreigabe) neu. |
| 26.08.2026 | **ABL-11 abgenommen (neuer §24).** Datensatz einwandfrei: nur die 3 vorgesehenen Dateien + Manifeste verändert, exakt die 11 Spalten entfernt, verbliebene Werte bit-exakt, Manifeste konsistent (22/57/55). Alle Trainingsmetriken nachgerechnet, 70/1775 und 49/15/6 bestätigt. **Meine früheren Zahlen (0,876 / 0,819 / 75) waren Umgebungsartefakte** — nachgewiesen über die `zigbee`-Invariante, 7 abweichende RF-Vorhersagen, sklearn 1.8.0; in §7 zurückgenommen. **Kontrollexperiment:** LogReg-Empfindlichkeit ist spezifisch (49 vs. 10–23), SVM knapp, **RF nicht** (9 vs. 6–12) — Nebeninterpretation entsprechend korrigiert. Freigabe empfohlen nach zwei Auditpfad-Kleinigkeiten. |
| 26.08.2026 | **Vollständige 11-Merkmale-Ablation ausgeführt** (§23-Nachtrag). Die 11 kontaminierten Merkmale mit Einzelnachweis und Run-AUC gelistet; die 6 sauberen Fensteraggregate liegen bei AUC 0,53–0,55 und belegen, dass die Kontamination vollständig in den 11 sitzt. LORO mit `train_ml_crossrun_v4` unverändert nachgerechnet: **75/1775 geänderte Vorhersagen (4,2 %) gegen 16/1775 (0,9 %)** bei der alten Ablation — die alte war fast wirkungslos. **Leistung bricht nicht ein**, `eth_ablated` RF steigt sogar. Die ursprüngliche Konfound-Aussage hält damit, ist aber erst jetzt belegt. Manifeste der Ablationskopie sind inkonsistent (Punkt 61). |
| 26.08.2026 | **Vollreview Stand D01 + LORO (neuer §23).** v3→v4 Zeile für Zeile geprüft: exakt die angekündigten Änderungen. **Preprocessing nachweislich im Fold** (Pipeline) → keine Leckage; offene Frage aus §21 beantwortet. Alle LORO-Metriken exakt reproduziert. Capture-Loss durch Uhrenmodell auf **3,1 ms** an den verwaisten ACK herangeführt — Alternativerklärungen ausgeschlossen. **Vier Befunde:** Ablation entfernt die falschen Merkmale (57), v9 bricht eine dokumentierte Invariante (58), Capture-Loss nicht markiert und `evt016` fehlklassifiziert (59), Ablationsdifferenzen sind Einzelfall-Rauschen (60). |
| 25.08.2026 | **§22 präzisiert.** (a) **Null-Funkverlust-Zertifikat:** alle neun fehlenden `wpan_seq` haben einen verwaisten ACK — Funkverlust 0/377, reine Aufzeichnungslücke 9/377; eigene zu unpräzise Formulierung in §7 zurückgenommen. (b) Der Lauf liefert **22 saubere + 2 korrumpierte** Ereignisse: `dt_next(Fenster_Zu)` und `dt_prev(Erschütterung_Aus)` stehen beide auf 32,238 s statt 2,14 / 30,04 s — exakt im normalen 4-Nachrichten-Band, also plausibel unsichtbar. (c) Trial 4 trennt zwei Phänomene: fehlende Öffnungsvibration (Sensorverhalten, ETH-bestätigt) vs. verlorener Schließ-Anker (Messfehler, δ_zu = 2,23 s). (d) **11 der 33 ETH-Merkmale sind WAN-kontaminiert**, Liste in §22; A/B-Vergleich präzisiert. |
| 25.08.2026 | **E-W-D run01 Rohextrakt geprüft (neuer §22).** Hold- und Gap-Plan Wert für Wert exakt realisiert, 8444-Kennzahlen deckungsgleich mit E-W-B. **Aber: 23 Zigbee-Anker gegen 24 ETH-Signaturen** — der Sniffer hat den `Erschütterung_An`-Anker von Trial 4 verloren (seq 8 fehlt, ACK vorhanden). Gesamtverlust 9/377 = 2,39 % gegen 0,084 % in run02 (Punkt 56). Der Verlust ist in den Zigbee-Merkmalen unsichtbar und nur über `eth_without_zigbee_count` auffindbar. Vierte Ereignisausprägung (Auf ohne Vibration) zum zweiten Mal, Punkt 12 bestätigt. **Zweiter Befund:** WAN-Hintergrund im Ereignisfenster ist in E-W-D 3–4× höher als in E-W-B → `eth_eth_window_*` trägt Sitzungsidentität (Punkt 55). |
| 25.08.2026 | **Cross-Run-Lauf unabhängig nachgerechnet (neuer §21).** Alle 50 Ergebniszeilen exakt reproduziert (Accuracy, Balanced Accuracy, Macro-F1, < 1e-6), pooled == Vereinigung beider Richtungen, Feature-/Task-Trennung sauber, keine Leckage. **Befunde:** (a) Konfusionsdatei enthält die Lookup-Baseline nicht (Punkt 52); (b) **`Fenster_Zu` erreicht 0,500 statt 0** — Punkt 47 belegt, §15 zurückgenommen; (c) **Rangfolge gedreht**: Zigbee allein ist nominell vorn, Cross-Layer bringt keinen messbaren Vorteil (Punkt 54); (d) **Abstention/A3 ist ungetestet**, null A3-Zeilen im Datensatz (Punkt 53). Eigene Reproduktion liegt innerhalb ±0,05 — ein Hyperparameter verschiebt die Kennzahl um 1 Vorhersage. |
| 25.08.2026 | **Erzeugte v9-Dateien abgenommen (§20 erweitert).** Patch aktiv (14 Metadatenspalten, `pair_status`, `bool`). Setgrößen Datei ↔ Manifest deckungsgleich, Manifest-Flags exakt gleich den Dateispalten, Werte bitgenau identisch mit `labeled_events`, null Duplikate, alle Leckage-Scans negativ. **Befund fürs Berichten:** 10 der 33 ETH-Merkmale und 12 der 68 Cross-Layer-Merkmale sind über beide Normalläufe konstant — Starrheit der Long-Poll-Transaktion, kein Fehler, aber die Zahlen in der Arbeit entsprechend führen. |
| 25.08.2026 | **`build_ml_dataset_v9.py` geprüft und ausgeführt (neuer §20).** Punkte 48 und 37 erledigt: IDS-Set enthält jetzt alle fünf Zigbee-Anomaliemerkmale (26 statt 21), Nutzbarkeitsflags stehen als Metadaten in allen Task-CSVs. Feature-Zahlen 34/32/1/33/68/66/26 und Konsistenz nachgerechnet, Leckage-Scans weiterhin negativ. **Neuer Fallstrick: das Nutzbarkeitsflag ist dreiwertig** — `== False` erwischt nur 1 der 4 A3-Attack-Events (Punkt 49). Metadatenblock von 11 auf 13 Spalten gewachsen (Punkt 50), `META_COLUMNS` ist toter Code (Punkt 51). |
| 25.08.2026 | **`build_ml_dataset_v8.py` geprüft und ausgeführt (neuer §19).** Läuft auf 2 und 3 Runs fehlerfrei; Feature-Zahlen 36/34/1/33/70/68/21 und die innere Konsistenz nachgerechnet; Rollenzuweisung mit A3 korrekt. Eigene Restleckage-Scans negativ: **kein run-gebundenes Merkmal mehr, keine disjunkten Klassenintervalle** → Punkt 45 erledigt, §18-Korrektur umgesetzt. **Neuer substanzieller Befund: `ml_ids.csv` ist Zigbee-blind** — die abliertem Retransmissionsmerkmale liegen in keinem Task-Set, obwohl sie in A3 genau um die Angriffsphase anschlagen (Punkt 48). Punkte 37 und 38 beziffert. |
| 25.08.2026 | **`build_ml_dataset_v7` und Begründungsdokument geprüft (neuer §18).** Umsetzung von Punkt 44 korrekt, alle Feature-Zahlen und die Dummy-Baseline nachgerechnet, innere Konsistenz 39+33+1=73 bestätigt. **Zwei Befunde:** (a) die Leckage-Begründung trägt unter Leave-One-Run-Out nicht — tragfähig ist „keine belegbare Ereignisstruktur", nicht „verzerrt das Ergebnis"; (b) die Retransmissions-Zähler sind reine Run-Marker (0 in run01, 1 in 4 run02-Fenstern) und wurden übersehen. Empfehlung: Kriterium formalisieren. **`Fenster_Zu` ist nicht mehr 0/5** — §15 muss zurückgenommen werden. Punkte 45–47. |
| 25.08.2026 | **`zigbee_enriched.csv` (run02) nachgeprüft (§17 Nachtrag).** ACK-Invariante bestätigt: 527/528, 542–545 µs, Spannweite 3 µs → Punkt 17 verdrahtungsreif. Der eine unzugeordnete ACK ist ein **Sniffer-Verlust** (ein Poll von `0x748c`, seq 164) — daraus die neue `wpan_seq`-Lückenanalyse als Vollständigkeits-QC (Punkt 43). Zweite Retransmission gefunden und erklärt (Poll, ACK kam nie an). Pending-Invariante exakt: 38 Pending-ACKs == 38 Unicast-Downstream, knotenweise 28/10. Punkt 18 erneut belegt. **Kein 50-B-Frame im Lauf** → seltene Längenzähler als Run-Marker für Leave-One-Run-Out (Punkt 44). |
| 25.08.2026 | **E-W-B run02 durch die gesamte v8-Pipeline abgenommen (§17 erweitert).** Alle acht Dateien unabhängig nachgerechnet: Signaturidentitäten 49/49, Dedup korrekt (27 → 26), 26/26 Cross-Layer-Paarung, 26/26 Ground Truth, alle gold. Leckage-Kontrolle findet genau die bekannte Signaturgruppe, kein neues Leck; `dt_to_prev` überlappt weiterhin. **Eigene Fehlaussage zum Skew zurückgenommen** (§7): korrekt sind −166,139 ppm, run01/run02 stimmen auf 1,3 ppm überein. Punkt 16 empirisch belegt, Punkte 41 und 42 ergänzt. |
| 25.08.2026 | **E-W-B run02 abgenommen (neuer §17).** Technisch sauber: 5/5 Trials OK, `gap_plan.csv` erstmals befüllt (v9-Fix bestätigt), Signaturtabelle vollständig reproduziert, 27 Rohanker = 26 Ereignisse + 1 Retransmission. **Inhaltlich: Trial 2 ist ins 6-Nachrichten-Regime gekippt und widerlegt meine Regimeregel.** §3.5 korrigiert (Grenze 30,0 ± 0,7 s auf den Schließ-Stoß, nicht 31,7 – 32,3 s auf den Kontakt), fünfte Ereignisausprägung aufgenommen, Rücknahme in §7. Readiness-Schranke als TLS-Handshake-Dauer erklärt. Punkte 39 und 40 ergänzt, 13 präzisiert. |
| 22.08.2026 | Erstfassung. Stand nach Abschluss von Schritt 5 (Cross-Layer) für E-W-B_run01 und A3-PILOT_run01. |
| 23.08.2026 | Schritt 6 (Ground Truth / Labels) geprüft. Neuer Abschnitt in §5. Fehlerbefund `evt002` und dessen Behebung dokumentiert. Trial-5-Trunkierung und der 20,8-s-Versatz zwischen ETH- und Zigbee-Capture aufgenommen. Offene Punkte 8–10 ergänzt, Fallstricke 6–7 ergänzt. |
| 23.08.2026 | Feature-Manifest (Schritt 7) geprüft: Leck `eth_server_data_len_mean` / `_std` gefunden, Fallstricke 1 und 7–9 ergänzt. |
| 24.08.2026 | Smoke-Test ausgewertet (§5) und Abschnitt 4b zur Verschlüsselungsfrage ergänzt. |
| 23.08.2026 | `ML_dataset_v4` geprüft, `trial_group_id` korrigiert. **Schritt 7 abgeschlossen.** Neuer Abschnitt in §5 mit Endstand, Nutzungsregeln und den Vorfestlegungen für den Modellvergleich. |
| 25.08.2026 | A3-PILOT run01 durch die v8-Pipeline geprüft (neuer §16). Dedup, abnormaler Stream und Skip-Matching erstmals ausgeführt, alle drei korrekt. Sechste Bestätigung der Readiness-Schranke (1,148407 s). Drei Befunde für die Angriffsauswertung: Label-Fenster ≠ beobachtbarer Ausfall, `usable_for_event_classifier` wird nie ausgewertet, Median-Imputation löscht das Missingness-Signal. Punkte 36–38. |
| 24.08.2026 | Smoke-Test v2 inhaltlich ausgewertet (§15). Kernbefund: `Fenster_Zu` wird in keinem Zigbee-/Cross-Layer-Set erkannt (0/5), die Erschütterungsklassen zu 100 %. Die Richtung der Fensteränderung liegt ausschließlich im 8444-Längenseitenkanal. |
| 24.08.2026 | `train_ml_smoketest_v1.py` geprüft und ausgeführt (neuer §15). Methodik korrekt, RF erreicht 0,68 statt der früheren 0,96 aus dem Leck. Zwei Punkte: Signatur-Baseline fehlt im Set-Vergleich, `holdout_control` wird stillschweigend verworfen. |
| 24.08.2026 | v6-Manifest abgenommen (§14): das Diff betrifft genau die zwei beanstandeten Zeilen, Zeitproxy und Rekonstruierbarkeit sind weg, alle QC-Prüfungen weiterhin sauber. Punkte 33–34 erledigt, 35 als Formulierungshinweis ergänzt. |
| 24.08.2026 | `build_ml_dataset_v5.py` und Manifest geprüft (neuer §14). Leckage-Gruppe vollständig geschlossen, `constant_in_train_reference` fehlerfrei, kein Feature trennt die Klassen mehr über disjunkte Intervalle. Zwei Inkonsistenzen: wirkungsloser Ausschluss von `eth_signature_since_stream_start_s` und `raw_eth_minus_zigbee_s` als Zeit-/Run-Proxy. Punkte 33–34. |
| 24.08.2026 | v8 geprüft (§13): Toleranz 3,0 s und device_timestamp-QC übernommen. **Neuer Fehler gefunden:** strikte Monotonie-Zusicherung stürzt bei zeitgleichen API-Ereignissen ab — trifft A3 beim Long-Poll-Wiederanlauf. Punkt 32 ergänzt. |
| 24.08.2026 | v7-Code geprüft (§13): alle drei Punkte umgesetzt. Neu: Rückwärtstoleranz 1,5 s ist zu eng (0,249 s Reserve), Schutz kommt vom `forward_slack` — Empfehlung zurück auf 3,0 s. `device_timestamp`-Pfad als ungetestet markiert (Punkt 31). |
| 24.08.2026 | v7-Lauf auf E-W-B run01 abgenommen (§13): `labeled_events.csv` inhaltlich identisch zu v5, neue QC-Tabelle konsistent, alle 22 `delta_s` negativ. Hinweis ergänzt, dass erst A3 den neuen Matcher wirklich prüft. |
| 24.08.2026 | `attach_ground_truth_v6.py` geprüft (neuer §13). Monotones DP verifiziert, reproduziert die Rangpaarung. Eigene Fehlaussage über v5 in §7 zurückgenommen. Neuer Vorschlag: vorzeichenbehaftete API-Toleranz. Punkte 28–30 ergänzt, 27 erledigt. |
| 24.08.2026 | Pipelinelauf 2, Schritt 8 `attach_ground_truth_v5.py` abgenommen: 22/22 Gold, beide Unmatched-Dateien leer, Sequenzen und Trialzuordnung exakt. Befund: Nearest-Neighbour hätte `evt001` erneut falsch gelabelt; Rangpaarung reproduziert die Datei exakt. Punkt 27 ergänzt. |
| 24.08.2026 | Pipelinelauf 2, Schritt 7 `build_crosslayer_features_v3.py` abgenommen: 22/22 gepaart, Skew −167,408 ppm deckungsgleich mit der unabhängigen Schätzung, Clock-Modell und alle abgeleiteten Spalten exakt nachgerechnet. Die fünf großen Residuen sind vollständig durch die Readiness-Schranke erklärt, Stream 8 mit negativem `since_stream_start_s` als Musterfall. Punkt 26 (Fensterreserve) ergänzt. |
| 24.08.2026 | Pipelinelauf 2, Schritt 6 `build_eth8444_features.py` abgenommen: Empty-Baseline und alle Fensterfeatures nachgerechnet, null Abweichungen. Leckage-Gruppe auf 13 Spalten erweitert (`server_data_len_mean`/`_std` sind wieder drin). Nur noch ein Duplikat-Fensterblock statt fünf. |
| 24.08.2026 | Pipelinelauf 2, Schritt 5 `build_eth8444_streams_v3.py` abgenommen: alle Spalten unabhängig nachgerechnet, null Abweichungen. Neuer Befund: `server_payload_sum = 5635 + signature_len`, sechs wechselseitig bestimmte Spalten. Offene Punkte 24–25 ergänzt. |
| 24.08.2026 | `capture_event_final_v9.sh` abgenommen: Gap-Schreiben verifiziert, QC-Schwelle und explizite Hold-Regime übernommen. Eigene Fehlaussage „Fehlbetrag = immer echter Verlust" in §7 zurückgenommen. Offene Punkte 11 und 23 erledigt. |
| 24.08.2026 | `capture_event_final_v8.sh` geprüft (neuer §12). Gap-Plan korrekt, Laufzeitreserve in allen acht Runs ausreichend. **Ein Fehler: `gap_plan.csv` wird nie befüllt** — Patch dokumentiert. Offener Punkt 20 erledigt, 23 neu. |
| 24.08.2026 | Pipelinelauf 2, Schritt 4 `build_zigbee_features.py` abgenommen: alle Aggregate nachgerechnet, Poll-IAT-Konvention dokumentiert. Hauptbefund: `dt_to_prev_52B_s` trennt alle vier Klassen überschneidungsfrei, weil die Trial-Pause mit 6 s Spannweite fast konstant ist. Offene Punkte 20–22 ergänzt. |
| 24.08.2026 | Pipelinelauf 2, Schritt 3 `prepare_zigbee.py` abgenommen: ACK-Zuordnung eindeutig, ACK-Delta 543 µs als neue QC-Invariante, Pending-ACKs = Downstream-Frames (29 = 29), Retransmissions unabhängig als 0 bestätigt. §3.3 um die Nicht-Eindeutigkeit von `frame_len` 49/48/43 ergänzt. Offene Punkte 17–19 ergänzt. |
| 24.08.2026 | Entscheidung: Long-Poll-Subscriber bleibt auf dem Pi. Neuer §11 mit Rollentrennung, vier Auflagen und Formulierungsvorschlag. Offener Punkt 15 damit erledigt. |
| 24.08.2026 | Pipelinelauf 2, Schritt 1/2 `extract_raw` abgenommen. Zigbee- und ETH-Rohextrakt fehlerfrei, Signaturtabelle unverändert, robuster Skew −167,4 ppm, fünfte Bestätigung der 1,149-s-Schranke. Auto-Restore auf den Zigbee-Wert 30,006 s korrigiert. Offene Punkte 14–16 ergänzt, davon 15 als blockierend markiert. |
| 24.08.2026 | Neuaufnahme E-W-B run01 mit den festgelegten Hold-Zeiten abgenommen (neuer Abschnitt in §5). Auto-Restore auf 30,05 s präzisiert, Regimegrenze als Bedingung statt als Hold-Zeit formuliert, vierte Ereignisausprägung (§3.5) aufgenommen. Offene Punkte 11–13 ergänzt. |
| 23.08.2026 | A3 mit nachgereichtem Long-Poll-JSONL neu gelabelt. Schritt 6 abgeschlossen. Offene Punkte 8 und 10 erledigt, 9 auf „nicht blockierend" herabgestuft. Dritte unabhängige Bestätigung der Readiness-Schranke in §5 ergänzt. |

---

## §27 — Prüfung des Commit-Plans v11/v6 (2026-08-26)

**Verifikationsbasis:** Dateisystem über den freigegebenen Ordner `02_baseline_event_aufnahmen`.
`.git` liegt **oberhalb** des Mount-Punkts (`git rev-parse --show-toplevel` → *not a git repository … Stopping at filesystem boundary*).
→ Aussagen zu Staging-Zustand, Branch-Position („2 Commits hinter origin/main"), Remote und History sind **von mir nicht überprüfbar**. Alles Folgende ist Dateisystem-Befund.

### Bestätigt

- **Punkt 65 erledigt.** `ids/output/ML_train_v10_B01_B02_D01_full_v5/` existiert jetzt (26.08. 13:30, 3 Dateien: results / predictions / confusion_matrices). Mein früherer Blocker ist damit weg.
- **v11/v6-Stand vollständig auf Platte:** `attach_ground_truth_v11.py`, `build_ml_dataset_v11.py`, `train_ml_crossrun_v6.py`; `ML_dataset_v11_B01_B02_D01`, `ML_dataset_v11_B01_B02_D01_ablation11_final`, `ML_train_v11_B01_B02_D01_full_v6`, `ML_train_v11_B01_B02_D01_ablation11_final_v6`.
- **`capture_event_final_v9.sh` ist im Worktree nicht mehr vorhanden.** Am Repo-Root liegen nur `capture_baseline.sh`, `capture_event.sh`, `capture_event_final_v10.sh`. Rückholung über `git restore` ist der einzige Weg — Schritt 1 des Plans ist richtig und notwendig.
- **Pfade des Plans sind konsistent**, wenn cwd = `ids/features`: `..\..` = Repo-Root, `..\archive` = `ids/archive`, `..\output` = `ids/output`.
- **`Copy-Item ...\* -Force` genügt hier**: die drei `*_v11check`-Ordner enthalten ausschließlich Dateien, keine Unterordner. Kein `-Recurse` nötig.

### Fehler im Plan (neuer offener Punkt 69)

**Schritt 2 überschreibt die v10-GT in place und macht damit den v10-Kontrolllauf unreproduzierbar.**

Diff kanonisch (v10, 26.08. 11:35–11:41) gegen `*_v11check` (13:44–13:50), je Run:

| Datei | run01 | run02 | D01 |
|---|---|---|---|
| `labeled_events.csv` | anders | anders | anders |
| `ground_truth_context_qc.csv` | anders | anders | anders |
| `ground_truth_api_matching_qc.csv` | gleich | gleich | gleich |
| `ground_truth_unmatched_api.csv` | gleich | gleich | gleich |
| `ground_truth_unmatched_manual.csv` | gleich | gleich | gleich |

→ Betroffen sind genau **6 Dateien** (2 × 3 Runs). Das sind die Eingaben, aus denen `ML_dataset_v10_B01_B02_D01` und `ML_train_v10_B01_B02_D01_full_v5` gebaut wurden. Der Plan behält den Trainings-Output ausdrücklich als Kontrolllauf, vernichtet aber dessen Input — dieselbe Konstellation wie beim Übergang v9 → v10, wo die v9-`labeled_events.csv` in place überschrieben wurden und §21/§23/§24 seitdem nicht mehr nachvollziehbar sind (Punkt 66).

**Fix vor Schritt 2:** die 6 Dateien nach `ids/archive/gt_v10/<run>/` sichern. Kosten ~140 KB.

### Kleinere verifizierte Funde

- `ids/features/ML_train_v10_B01_B02_D01_full_v5/` ist ein **leeres** Verzeichnis (13:29), offenbar ein fehlgeleiteter Output-Pfad vor dem korrekten Lauf nach `ids/output/` (13:30). Löschen.
- `ids/output/E-W-B_run01/E-W-B_run01_v10check/` ist ebenfalls **leer** und asymmetrisch (nur run01). Löschen. Git trackt leere Verzeichnisse nicht, deshalb taucht beides im `git status` nicht auf.
- Keine `.gitignore` im freigegebenen Baum gefunden.
- `dataset/archive/E-M-C/run01/zigbee_ebtschluesselt.json` liegt weiterhin auf Platte (Punkt 68). Der Plan endet mit `git push origin main` — das ist erst zulässig, wenn geklärt ist, ob der Schlüssel in der History des Remotes steht. Ich kann das von hier aus nicht prüfen.
- Da der Repo-Root oberhalb von `02_baseline_event_aufnahmen` liegt, stagt `git add -A` **das gesamte Eltern-Repo**, nicht nur diesen Ordner.

### Offene Punkte neu

- **69** — Vor der v11-Kanonisierung die 6 v10-GT-Dateien nach `ids/archive/gt_v10/` sichern.
- **70** — Leere Ordner `ids/features/ML_train_v10_B01_B02_D01_full_v5/` und `ids/output/E-W-B_run01/E-W-B_run01_v10check/` entfernen.

**Punkt 65 → erledigt.**

---

# §28 — Funktionsbeschreibung der Kette (Stand v11 / v6, 27.08.2026)

Gegliedert nach deinem Ablaufschema. Grundlage: gelesener Quellcode aller Skripte in `ids/extract` und `ids/features`, `start_longpoll.sh`, `capture_event_final_v10.sh` sowie die Manifeste in `ids/output`. Zahlen aus `ML_dataset_v11_B01_B02_B03_D01_D02`.

## 28.1 Traffic-Aufnahme

Erzeuger: `capture_event_final_v10.sh`, ein Aufruf = genau ein Event-Run mit mehreren Trials.

| Kanal | Quelle | Rolle |
|---|---|---|
| ETH0-PCAP | `eth0` des Pi, dumpcap | Entscheidungspfad |
| Zigbee-PCAP | nRF802154-Sniffer über `/dev/ttyACM0`, Kanal 11 | Entscheidungspfad |
| Long-Poll-JSONL | `start_longpoll.sh` auf dem Pi | **nur** Ground Truth / QC |

Beide PCAPs laufen gleichzeitig. Vorlauf `INITIAL_WAIT=45 s`, damit sich Long-Poll- und Poll-Takte etabliert haben; Nachlauf nach dem letzten Fenster-Trial `WINDOW_POST_ROLL=60 s`, damit der Auto-Restore (~30 s) noch vollständig in der Aufnahme liegt. Bei den Konfigurationen B und D startet und stoppt das Capture-Skript den Long-Poll automatisch und schreibt die JSONL direkt in den run-spezifischen Dataset-Ordner.

Im Capture-Skript steht die Regel als Kommentar im Code: *„Long-Poll ist NUR Ground Truth / Versuchsvalidierung, niemals IDS-Feature."* Das ist die maschinenlesbare Fassung unserer Grundregel.

## 28.2 Der lokale API-Client auf Port 8444 — Mechanismus

Das ist der Teil, den ich für die Arbeit am ausführlichsten beschreiben würde, weil aus ihm die gesamte ETH-Seite folgt.

**Was der Client tut** (`start_longpoll.sh`, läuft auf dem Pi `192.168.4.1`):

1. **Authentifizierung:** curl mit mTLS-Client-Zertifikat und -Key aus `~/bosch-api`, benannt nach der SHC-MAC. Serverzertifikat wird mit `-k` nicht geprüft — für die Arbeit relevant: der Kanal ist verschlüsselt, aber nicht serverauthentifiziert.
2. **Endpunkt:** `https://192.168.4.25:8444/remote/json-rpc`, Header `api-version: 3.12`.
3. **Einmalig:** JSON-RPC `RE/subscribe` mit `["com/bosch/sh/remote/*", null]` → liefert eine Poll-/Subscription-ID.
4. **Dauerschleife:** JSON-RPC `RE/longPoll` mit `[POLL_ID, 30]`. Der Parameter 30 ist das **serverseitige Timeout in Sekunden**: der SHC hält die Anfrage offen, bis entweder ein Ereignis vorliegt oder 30 s um sind.
5. **Protokollierung:** jede Antwort wird als `{"received_epoch": …, "response": …}` per `tee -a` an die JSONL angehängt. Das ist unsere semantische Ground Truth.

**Warum der Verkehr so aussieht, wie er aussieht.** Jede Schleifeniteration ist ein eigener `curl`-Prozess. Daraus folgt zwingend:

- **eine neue TCP-Verbindung und ein neuer TLS-Handshake pro Zyklus** → jeder Long-Poll-Zyklus ist ein eigener `tcp.stream`. Deshalb ~50 Streams bei ~24 Ereignissen pro Run: die Mehrheit sind Leerzyklen.
- **Leerlaufzyklus ≈ 31,31 s** = 30 s Server-Timeout + TLS-Handshake + Round-Trip. Der gemessene Handshake (≈ 1,149 s) ist genau der Rest — und zugleich die Readiness-Untergrenze, unterhalb derer ein Ereignis noch keinen offenen Kanal vorfindet.
- **Kanal-Offenheitsgrad ≈ 99,3 %**, Zwischenlücke ≈ 0,15 s. Ein Ereignis trifft also fast immer auf eine offene Verbindung und wird sofort ausgeliefert.

**Was die Pipeline daraus ohne Entschlüsselung liest.** Innerhalb eines Streams ist die Serverantwortsequenz eine feste Abfolge von TCP-Nutzlastlängen. Der Anker ist ein **597-B-Segment** (`tcp_len`, nicht `frame_len`) — der konstante TLS-/JSON-RPC-Vorspann. Das serverseitige Datenpaket **unmittelbar danach** trägt die eigentliche Meldung; seine `tcp_len` ist die Signatur:

| `signature_len` | Bedeutung |
|---|---|
| 159 | leer (Long-Poll-Timeout, kein Ereignis) |
| 171 | Subscription-Antwort |
| 376 | Fenster_Auf |
| 378 | Fenster_Zu |
| 426 | Erschütterung_Aus |
| 432 | Erschütterung_An |
| 409 | LatestMotion |
| 221 | Fehlerantwort |
| 31 | TLS `close_notify` → regulärer Streamabschluss |

Drei Entwurfsentscheidungen dazu, die ich in der Arbeit begründen würde:

- **Am Marker ankern, nicht an einem Paketindex.** TCP darf Segmente zusammenfassen (1448+1448 → 2896); ein fester Index wäre instabil. `build_eth8444_streams_v3.py` sucht deshalb das *letzte* 597-B-Segment und nimmt das folgende.
- **Leersignatur pro Run neu bestimmen**, als Modus über reguläre Streams mit Dauer > 31 s — nicht fest auf 159 codiert. So werden TLS-/Firmwareänderungen sichtbar statt stillschweigend absorbiert.
- **Der A3-Sonderfall** `after_597_minus_31_fin`: liegen Meldung und TLS-Abschluss im selben Segment, wird −31 gerechnet, aber explizit als Heuristik markiert und der Rohwert behalten.

**Konsequenz für das ML.** `signature_len` ist praktisch eine deterministische Funktion der Meldung. Es gilt zudem die Identität `server_payload_sum = 5635 + signature_len`, und `server_data_len_mean = server_payload_sum / 11`. Deshalb sind mehrere ETH-Merkmale algebraisch äquivalent zur Signatur und wurden alle in ein eigenes Baseline-Set isoliert (siehe 28.8). Sonst wäre die Klassifikationsaufgabe trivial und die Arbeit ohne Aussage.

## 28.3 Rohdaten-Extraktion

`extract_raw.py` ruft zweimal `tshark` auf. ETH: 16 Felder inklusive `tcp_stream`, `tcp_len`, `tcp_flags`, `tcp.analysis.retransmission`. Zigbee: 14 Felder auf MAC- und NWK-Ebene inklusive `zbee.sec.counter`. Einzige Zutat ist die abgeleitete Spalte `direction` (`client_to_shc`, `shc_to_client` plus vier Restkategorien) — genau die Restkategorien machen später sichtbar, dass im Fenster auch fremder WAN-Verkehr liegt.

Keine Aggregation, keine Bewertung, keine Labels. Damit ist jede spätere Stufe neu rechenbar, ohne die PCAPs erneut zu parsen.

## 28.4 Feature-Bildung

**Zigbee** (`prepare_zigbee.py` → `build_zigbee_features.py`). ACKs werden über `wpan_seq` innerhalb 50 ms dem quittierten Frame zugeordnet; Pending-ACKs auf Data Requests markieren den wartenden Knoten. Ereignisanker ist `frame_len == 52` (IAS Zone Status Change) **ohne** Retransmissionsmarkierung. Pro Anker eine Featurezeile über [−3 s, +7 s], in zwei Sichten: dedupliziert für Ereignisfeatures, vollständig für Retransmissions-/FCS-Signale.

**ETH/8444** (`build_eth8444_streams_v3.py` → `build_eth8444_features.py`). Erst Streamrekonstruktion mit Statustaxonomie (`regular`, `start_truncated_regular_end`, `end_incomplete`, `abnormal_termination`), dann Stream- plus Fenstermerkmale über [−3 s, +7 s] um den Signaturzeitpunkt. Zwei Nutzbarkeitsflags: `usable_for_event_classifier` streng (nur `regular` mit Anker), `usable_for_ids` lässt `abnormal_termination` bewusst zu.

**Cross-Layer** (`build_crosslayer_features_v3.py`). Affines Zeitmodell Zigbee → ETH: grober konstanter Offset (Toleranz 0,20 s), dann deterministischer RANSAC über alle Zweipunktgeraden mit OLS-Refit auf den Inliern (Toleranz 0,050 s). Danach greedy 1:1-Paarung im Residualfenster [−0,15 s, +1,40 s]. Zwei Punkte sind methodisch wichtig: das Clock-Modell wird **nur aus regulären** Streams geschätzt (ein abnormaler Stream darf nicht die Zeitreferenz mitbestimmen, gegen die er detektiert wird), und für die finale Paarung sind dann wieder alle Kandidaten zugelassen. Ergebnis: `pair_status`, `has_eth_followup`, `crosslayer_residual_s`, `clock_skew_ppm`.

## 28.5 Ground Truth und QC

`attach_ground_truth_v11.py`. Reihenfolge: zuerst API-GT, monoton und reihenfolgeerhaltend mit erlaubten Auslassungen gematcht — **ohne jede ETH-Signatur**, sonst würde die GT das validieren, was sie prüfen soll. Danach bestätigen manuelle Trigger und liefern Trial-/Phasenanker.

Kontextprüfung: Trial und Phase werden kausal propagiert. `Erschuetterung_An` übernimmt Kontext nur von einer Fenstertransition 0,5–5,5 s davor. `Erschuetterung_Aus` zuerst über den aktiven Shock-Timer (30,01 s ± 1,0), sonst über den Close-Restore (32,40 s ± 1,0 nach `Fenster_Zu`). Passt keins: `gt_context_resolved = False`, es wird nicht geraten.

Ausschluss fehlerhafter dt-Kontexte: API-Ereignisse ohne Traffic-Gegenstück markieren die Nachbarevents als `gt_dt_context_broken` — deren `dt_prev`/`dt_next` sind nachweislich falsch. Daraus die drei Eligibility-Flags:

```
gt_valid_for_run_group_cv        = gt_valid_for_training_default
gt_valid_for_trial_group_cv      = … AND gt_context_resolved
gt_valid_for_event_dt_features   = … AND NOT gt_dt_context_broken
```

Alle drei sind Metadaten, nie Features. Aktuell greift das dritte auf genau zwei Zeilen: `E-W-D_run01_evt016` (`Fenster_Zu`) und `evt017` (`Erschuetterung_Aus`) — die beiden Events an der D01-Capture-Lücke. Sichtbar als `coverage = 0,983` in den dt-Sets.

## 28.6 Event-Classifier

Aufgabe: vier Klassen — `Fenster_Auf`, `Fenster_Zu`, `Erschuetterung_An`, `Erschuetterung_Aus`. Bewertung durch `train_ml_crossrun_v6.py` im Leave-One-Run-Out, vier Modelle ohne Tuning, Vorverarbeitung vollständig innerhalb der sklearn-Pipeline (kein Fold-Leakage). Fehlende ETH-Zuordnung wird **nicht** median-imputiert, sondern als Abstention geführt; `coverage` und `accuracy_all_counting_abstain_wrong` weisen den Preis aus.

Eingefroren als Datei ist bisher nur ein MVP: `train_event_model_v1.py` trainiert **einen** Random Forest auf allen 119 `train_candidate`-Zeilen des ABL-11-Datensatzes (`eth_ablated`, 22 Features nach Ablation) und legt ihn mit SHA-256 der Quell-CSV in `event_model_mvp_v1/` ab. Das ist ausdrücklich kein Modellauswahlergebnis.

## 28.7 IDS-Regeln — aktueller Stand

Implementiert in `ids_replay_v1.py`. Wichtig: **die IDS-Ebene ist derzeit rein regelbasiert, nicht gelernt.** `ml_ids.csv` (26 Features) wird von `build_ml_dataset_v11.py` erzeugt, aber von keinem Trainingsskript gelesen — weder `train_ml_crossrun_v6` noch `train_event_model_v1` haben es in ihrer Datensatzliste. Der Datensatz existiert also als Vorbereitung, das Modell dazu noch nicht.

**Alarm (drei Regeln):**

| Regel | Bedingung | Interpretation |
|---|---|---|
| `missing_eth_followup` | `has_eth_followup == False` | Zigbee meldet ein Ereignis, aber kein gepaarter 8444-Stream liefert es aus. Unterdrückung auf dem API-Pfad — oder Capture-Verlust. |
| `abnormal_8444_termination` | `eth_abnormal_termination == True` | Stream wurde nachweislich beendet (FIN/RST), aber nicht regulär mit dem 31-B-TLS-Abschluss. Sauber getrennt von `end_incomplete` (Capture-Rand), das **keinen** Alarm auslöst. |
| `zigbee_counter_backward` | `zb_counter_backward_count_node > 0` | Frame Counter des Knotens läuft rückwärts → Replay-, Reset- oder Rejoin-Indikator. |

**Nur QC, kein Alarm:** `eth_not_usable_for_ids`, `bad_fcs=n`, `node_retransmissions=n` sowie `model_signature_disagreement`. Der letzte Punkt ist bewusst kein Alarm, und die Begründung steht als Kommentar im Code: der Classifier lernt selbst aus ETH-Metadaten, die Signatur ist deshalb **kein unabhängiger Kanal**. Ein Widerspruch zwischen beiden ist eine Notiz, kein Angriffsbeleg.

Die Trennung Alarm/QC ist der methodische Kern dieser Ebene: Funk- und Aufnahmeartefakte dürfen nicht automatisch als Angriff gelten.

**Positivfall ohne echten Angriff:** `make_offline_pcap_replay.py` dupliziert genau ein Frame byte-identisch zu einem späteren Zeitpunkt in einer klassischen PCAP. Damit lässt sich die Counter-Rücksprung-Regel kontrolliert auslösen. Einschränkung steht im Skript selbst: das belegt **nicht**, dass ein reales Gerät dieses Replay over-the-air akzeptieren würde.

## 28.8 Ausgabe

`ids_replay_v1.py` schreibt pro Event: `predicted_event`, `model_confidence`, `model_eligible`, `ids_alert` (bool), `ids_reason` (`;`-getrennt), `qc_note`. `ids_quasilive_v2.py` gibt das als `[ALERT]` bzw. `[NORMAL]` je Zeile aus und schreibt optional JSONL.

**Korrektur zu deinem Schema:** ein dritter Status `SUSPICIOUS` existiert im Code nicht. Es gibt genau zwei Zustände plus eine separate `qc_note`-Spalte. Wenn du drei Stufen haben willst, ist `qc_note` der natürliche Ort dafür — dann müsste die Ausgabe aber explizit auf drei Zustände umgestellt werden. Solange das nicht passiert, würde ich es in der Arbeit als zweistufig mit separatem QC-Kanal beschreiben, nicht als dreistufig.

**Quasi-live statt live:** `ids_quasilive_v2.py` ruft die komplette Offline-Kette periodisch (Default 10 s) auf zwei mitwachsenden PCAPs auf und meldet nur Events, deren Zigbee-Anker mindestens `maturity_s = 45 s` hinter dem neuesten Capture-Zeitpunkt liegt. Grund: die Featurefenster reichen bis +7 s nach dem Anker und der Long-Poll-Zyklus dauert ~31 s. Das Skript bezeichnet sich selbst als „nicht die finale Streaming-Architektur" — diese Formulierung ist belastbar und sollte so in die Arbeit.

## 28.9 Welches Dataset aus welchen Features besteht

Sechs Feature-Sets plus Master und IDS. Präfixe: `zb_` aus der Zigbee-Ebene, `eth_` aus der ETH/8444-Ebene, `eth_eth_` sind die Fenstermerkmale über **allen** eth0-Paketen (doppeltes Präfix, weil `build_crosslayer` die bereits mit `eth_` benannten Fensterspalten nochmals präfigiert).

### `ml_zigbee.csv` — 34 Features

```
zb_ack_count, zb_byte_count, zb_dt_to_next_52B_s, zb_dt_to_prev_52B_s,
zb_frame_count, zb_frame_iat_mean_s, zb_frame_iat_median_s,
zb_frame_iat_min_no_ack_s, zb_frame_iat_std_s, zb_frames_gt40_count,
zb_len_3_count, zb_len_10_count, zb_len_43_count, zb_len_45_count,
zb_len_49_count, zb_len_52_count, zb_len_other_count,
zb_node_frames_gt40_count, zb_node_iat_mean_s, zb_node_iat_median_s,
zb_node_iat_min_no_ack_s, zb_node_related_byte_count,
zb_node_related_frame_count, zb_non_poll_mac_command_count,
zb_pending_ack_count_node, zb_pending_rate_node, zb_poll_count,
zb_poll_count_node, zb_poll_iat_after_anchor_s, zb_poll_iat_before_anchor_s,
zb_poll_iat_lt2_fraction, zb_poll_iat_mean_window_s,
zb_poll_iat_median_window_s, zb_poll_iat_min_window_s
```

Frage: reicht der Funkverkehr allein? Enthält die Ereignisabstände.

### `ml_zigbee_no_event_dt.csv` — 32 Features

Identisch, minus `zb_dt_to_prev_52B_s` und `zb_dt_to_next_52B_s`. Frage: reicht der Funkverkehr **ohne** den Rhythmus des Messprotokolls?

### `ml_eth_signature_baseline.csv` — 1 Feature

```
eth_signature_len
```

Die analytische Obergrenze. Erreicht im 5-Run-LORO Accuracy 1,000 — sowohl per deterministischem Lookup als auch per RF und SVM. Genau deshalb ist dieses Merkmal aus allen lernenden Sets entfernt.

### `ml_eth_ablated.csv` — 33 Features

```
eth_client_data_packet_count, eth_client_packet_count, eth_client_payload_sum,
eth_count_31, eth_count_597, eth_duration_s,
eth_duration_delta_from_empty_s, eth_duration_ratio_to_empty,
eth_packet_count, eth_packet_count_delta_from_empty,
eth_server_data_len_max, eth_server_data_packet_count,
eth_server_data_packet_delta_from_empty, eth_server_packet_count,
eth_server_unique_len_count, eth_has_597_marker,
eth_eth_8444_packet_count, eth_eth_8444_tcp_payload_byte_count,
eth_eth_client_to_shc_byte_count, eth_eth_client_to_shc_packet_count,
eth_eth_shc_to_client_byte_count, eth_eth_shc_to_client_packet_count,
eth_eth_frame_len_max, eth_eth_frame_len_mean, eth_eth_frame_len_median,
eth_eth_frame_len_std, eth_eth_iat_mean_s, eth_eth_iat_median_s,
eth_eth_iat_std_s, eth_eth_tcp_payload_byte_count,
eth_eth_tcp_payload_packet_count, eth_eth_window_byte_count,
eth_eth_window_packet_count
```

Frage: reicht die ETH-Metadatenstruktur **ohne** die direkte Signatur? „Ablated" bezieht sich hier auf die Signaturmerkmale, nicht auf ABL-11.

**Die elf ABL-11-Features stehen genau in dieser Liste** und fliegen in der Sensitivitätskopie zusätzlich raus (→ 22 Features):
`eth_eth_frame_len_std`, `_median`, `_mean`, `_max`, `eth_eth_iat_median_s`, `_mean_s`, `_std_s`, `eth_eth_tcp_payload_packet_count`, `_byte_count`, `eth_eth_window_packet_count`, `_byte_count`.

Sie zählen **allen** eth0-Verkehr im Fenster, also auch fremden WAN-Verkehr — sie können den Aufnahmetag verraten statt das Ereignis. Die sechs verbleibenden Fenstermerkmale (`eth_eth_8444_*`, `client_to_shc_*`, `shc_to_client_*`) sind auf die relevanten Endpunkte eingeschränkt und bleiben drin.

### `ml_crosslayer_with_event_dt.csv` — 68 Features

Union aus `ml_zigbee` (34) und `ml_eth_ablated` (33) plus `crosslayer_residual_s`. Frage: was bringt die Kombination beider Ebenen?

### `ml_crosslayer_no_event_dt.csv` — 66 Features

Dasselbe minus die beiden dt-Merkmale.

### `ml_ids.csv` — 26 Features

```
has_eth_followup, matched_eth_abnormal_termination, crosslayer_residual_s,
since_stream_start_s, eth_signature_since_stream_start_s,
eth_abnormal_termination, eth_end_incomplete, eth_start_truncated,
eth_regular_end_31, eth_rst_before_server31,
eth_has_client_fin, eth_has_client_rst, eth_has_server_fin, eth_has_server_rst,
eth_first_server_after_client_fin_delta_s,
eth_server_non31_after_client_fin_count, eth_server_non31_bytes_after_client_fin,
eth_stream_tcp_retransmission_count, eth_eth_tcp_retransmission_count,
eth_eth_8444_packet_count, eth_eth_window_packet_count,
zb_bad_fcs_count, zb_counter_backward_count_node,
zb_retransmission_count, zb_retransmission_count_node, zb_retransmission_rate
```

Andere Frage als alle vorherigen: nicht „welches Ereignis", sondern „ist die Zustellung/Integrität gestört". Enthält bewusst genau die Merkmale, aus denen die drei Alarmregeln in 28.7 gebildet sind — plus die Kontextmerkmale, die man für ein späteres gelerntes IDS bräuchte.

### `ml_master.csv` — 111 Features

QC- und Auditmatrix, enthält absichtlich auch alles Ausgeschlossene: direkte Signaturmerkmale, seltene Zigbee-Längenzähler (46/48/50/51 B), die Geräte-ID `zb_anchor_node`, die Zigbee-Kanalstörungsmerkmale. **Nie blind als Trainingsmatrix verwenden** — das steht auch so im Manifest.

### Was aus allen Classifier-Sets ausgeschlossen ist, und warum

| Gruppe | Begründung im Code |
|---|---|
| direkte ETH-Signaturmerkmale | trivialisieren die Aufgabe; als eigenes Baseline-Set isoliert |
| Zigbee-IDS-Merkmale (Retransmission, Bad FCS, Counter-Rücksprung) | Link-/Integritätsanomalien, nicht Ereignissemantik → IDS-Zweig |
| seltene Längenzähler 46/48/50/51 B | zu wenige Nicht-Null-Vorkommen; ausdrücklich Stabilitätsentscheidung, **keine** Leakage-Behauptung |
| `zb_anchor_node` (Geräte-ID) | verrät bei mehreren Knoten trivial das Gerät; nur als expliziter Baseline-Vergleich zulässig |
| Readiness-Diagnostik (`since_stream_start_s`, `eth_signature_since_stream_start_s`) | Aufnahme-/Timingdiagnostik, kein Ereignismerkmal → IDS-Zweig |
| `raw_eth_minus_zigbee_s` | unkorrigierte Zeitdifferenz, enthält den Clock-Offset |

### Warnung, die ins Manifest gehört und dort auch steht

`retrospective_feature_warning`: das Entfernen von `dt_prev`/`dt_next` macht die `no_event_dt`-Sets **nicht kausal**. Die aggregierten Zigbee- und ETH-Fenstermerkmale reichen weiterhin bis +7 s nach dem Anker und können nachfolgenden Verkehr enthalten. Für eine echte Kausalitätsaussage müssten die Fenster einseitig werden. Das ist in der Arbeit offen zu benennen.

## 28.10 Offene Punkte aus dieser Durchsicht

- **71** — `pipeline_freeze.md` beschreibt v8/v9/v3 statt v11/v6; der Hash für `capture_event_final_v10.sh` steht weiterhin als „noch offen". Genau die Datei, deren Zweck der Codenachweis ist, belegt derzeit das Gegenteil.
- **72** — `IDS_replay_B03_v1.csv` und `_D02_` sind **in-sample**: das MVP-Modell wurde auf allen fünf Runs trainiert, inklusive B03 und D02. Die Alarmspalte ist regelbasiert und davon unberührt, `predicted_event` darf dort aber nicht als Erkennungsleistung zitiert werden. Out-of-sample belastbar sind der A3-Replay und die LORO-Tabelle.
- **73** — `ml_ids.csv` wird erzeugt, aber von keinem Trainingsskript gelesen. Entweder ein gelerntes IDS-Modell darauf aufsetzen oder im Text klar sagen, dass die IDS-Ebene bewusst regelbasiert bleibt.
- **74** — v10/v5 und v11/v6 liegen gleichrangig in `features/`, während v9 bereits archiviert ist. Der aktive Stand ist von außen nicht erkennbar.
- **75** — Dreistufige Ausgabe (NORMAL / SUSPICIOUS / ALERT) ist im Code nicht implementiert; entweder umsetzen oder im Text als zweistufig plus QC-Kanal beschreiben.

---

## §28.9a — Was „Signaturmerkmale" sind und warum sie aus den Lernsets fliegen

Nachtrag zu 28.9, weil das der Punkt ist, an dem die Arbeit inhaltlich steht oder fällt. Alle Zahlen unten sind auf `ML_dataset_v11_B01_B02_B03_D01_D02/ml_master.csv` über alle 119 Zeilen nachgerechnet.

### Definition

Als Signaturmerkmale gelten die 15 Spalten, die `build_ml_dataset_v11.py` unter `direct_eth_signature_excluded` führt. Sie tragen die **Länge des Serverantwortpakets** — entweder direkt oder als exakte arithmetische Umformung davon:

```
eth_signature_len                    eth_server_payload_sum
eth_signature_packet_len             eth_server_payload_delta_from_empty
eth_signature_after_597_raw          eth_server_data_len_mean
eth_signature_delta                  eth_server_data_len_std
eth_signature_abs_delta              eth_server_bytes_after_last_597
eth_signature_matches_packet_table   eth_server_packets_after_last_597
eth_signature_merged_fin_adjustment  matched_eth_signature_len
                                     matched_eth_signature_delta
```

### Warum die Länge das Ereignis verrät

Der SHC antwortet auf `RE/longPoll` mit einem JSON-RPC-Dokument, dessen Länge pro Meldungstyp praktisch fest ist: der Nachrichtenrumpf ist eine Vorlage, in der sich nur Werte ändern, nicht die Struktur. TLS verschlüsselt den **Inhalt**, konserviert aber die **Länge**. Damit ist `tcp_len` des Antwortpakets faktisch ein Klartextfeld für den Meldungstyp — genau das Metadatenleck, das die Arbeit untersucht.

Die Kreuztabelle über alle 119 Events ist eine perfekte Bijektion, null Einträge außerhalb der Diagonale:

| Klasse | 376 | 378 | 426 | 432 |
|---|---|---|---|---|
| Fenster_Auf | **25** | 0 | 0 | 0 |
| Fenster_Zu | 0 | **25** | 0 | 0 |
| Erschuetterung_Aus | 0 | 0 | **35** | 0 |
| Erschuetterung_An | 0 | 0 | 0 | **34** |

### Die 14 anderen sind exakte Funktionen davon

Auf allen 119 Zeilen ohne eine einzige Ausnahme nachgerechnet:

| Identität | Wert |
|---|---|
| `server_payload_sum − signature_len` | **5635**, konstant |
| `server_payload_sum / server_data_len_mean` | **11**, konstant (11 Serverdatenpakete je Stream) |
| `server_bytes_after_last_597 − signature_len` | **31**, konstant (das TLS-`close_notify`) |
| `signature_packet_len − signature_len` | **0** |
| `signature_len − signature_delta` | **159**, konstant (die Leersignatur) |
| `signature_abs_delta − \|signature_delta\|` | **0** |
| `server_payload_delta_from_empty − signature_delta` | **0** |
| `server_packets_after_last_597` | **2** für alle Zeilen |
| `server_data_len_std` | genau **4** verschiedene Werte, einer je Klasse |

Auch `server_data_len_std` ist also kein unabhängiges Merkmal, sondern eine 1:1-Kodierung der Klasse — 547,59 / 547,54 / 546,37 / 546,24. Ein Modell mit dieser Spalte lernt eine Nachschlagetabelle mit vier Einträgen.

### Drei Gründe für den Ausschluss

**1. Sonst beantwortet sich die Forschungsfrage selbst.** Die Frage lautet, ob sich sicherheitsrelevante Aktionen aus verschlüsselten Metadaten erkennen lassen. Mit `signature_len` im Trainingssatz ist die Antwort „ja, per Nachschlagetabelle" — kein maschinelles Lernen, keine übertragbare Erkenntnis. Der `deterministic_signature_lookup` erreicht im 5-Run-LORO exakt Accuracy 1,000 und belegt das.

**2. Es verdeckt alle anderen Merkmale.** Jeder Klassifikator würde ausschließlich diese Spalte benutzen; alle Struktur-, Timing- und Zigbee-Merkmale bekämen Gewicht null. Man erführe nichts darüber, welche Signale sonst noch Information tragen — und genau das ist der eigentliche Beitrag der Arbeit.

**3. Es ist spröde.** Die Zuordnung Länge → Meldung hängt an der konkreten Firmware- und API-Version (hier `api-version: 3.12`) und am JSON-Layout. Ein Feldname mehr im Antwortdokument verschiebt alle Längen und das Modell ist wertlos. Die verbleibenden Merkmale — Dauern, Paketzahlen, Abweichungen von der Run-Baseline — beschreiben demgegenüber die **Struktur** des Ablaufs.

### Wir löschen sie nicht, wir isolieren sie

`ml_eth_signature_baseline.csv` enthält genau ein Feature: `eth_signature_len`. Das ist die wissenschaftlich korrekte Behandlung — die Signatur ist keine Konkurrenz zum Modell, sondern die **ausgewiesene Obergrenze**, gegen die alles andere gemessen wird. In der Arbeit gehört beides nebeneinander: „mit direkter Signatur trivial 1,000; ohne sie erreicht der beste gelernte Ansatz 0,957 im Leave-One-Run-Out."

Zusätzlich bleiben alle 15 Spalten in `ml_master.csv` für QC und Audit erhalten. Nur die Lernsets sind bereinigt.

### Nebenbefund: 9 der 33 Merkmale in `ml_eth_ablated` sind konstant

Über alle 119 Zeilen konstant und damit ohne jeden Beitrag:

```
eth_client_data_packet_count   eth_count_31   eth_count_597
eth_eth_frame_len_max          eth_has_597_marker
eth_server_data_len_max (1448) eth_server_data_packet_count (11)
eth_server_data_packet_delta_from_empty
eth_server_unique_len_count (10)
```

Das Feature-Manifest markiert sie bereits über `constant_in_train_reference` (32 Spalten insgesamt über alle Sets), und der `VarianceThreshold` in der Pipeline entfernt sie fold-weise. Die **effektive** Merkmalszahl ist damit:

| Set | nominal | effektiv |
|---|---|---|
| `eth_ablated` | 33 | **24** |
| `eth_ablated` nach ABL-11 | 22 | **14** |

(`eth_eth_frame_len_max` ist sowohl konstant als auch Teil der elf ABL-11-Merkmale, wird also nur einmal gezählt.)

Für die Arbeit relevant: die Merkmalszahl in Tabellen sollte als „33 nominal, 24 effektiv" ausgewiesen werden, sonst wirkt das Modell reichhaltiger, als es ist. Dass ein RF mit **14 effektiven Merkmalen** im LORO auf 0,916 kommt, ist im Gegenteil das stärkere Ergebnis.

**Offener Punkt 76** — Merkmalszahlen in der Arbeit als nominal/effektiv ausweisen; die konstanten Spalten sind im Manifest bereits markiert, aber in keiner Auswertungstabelle sichtbar.

---

## §28.11 — Wie `crosslayer_residual_s` zustande kommt

Nachgerechnet auf `E-W-B_run01/crosslayer_events.csv`; die Formel reproduziert die gespeicherten Werte bis auf 2,4·10⁻⁷ s (das ist die `%.9f`-Rundung der CSV).

### Die Formel

```
crosslayer_residual_s = signature_ts − zigbee_anchor_ts_aligned

mit  zigbee_anchor_ts_aligned = anchor_ts + offset_ref + skew · (anchor_ts − ref)
```

- `anchor_ts` — Zeitstempel des 52-B-Zigbee-Frames, **Uhr des Sniffer-Hosts**
- `signature_ts` — Zeitstempel des Serverdatenpakets direkt nach dem letzten 597-B-Marker, **Uhr des Pi**
- `ref` — Median der Zigbee-Zeiten der initialen sicheren Paare
- `offset_ref`, `skew` — aus dem robusten Fit

Vorzeichen: positiv = ETH später als erwartet.

### Wie das Modell geschätzt wird (`build_crosslayer_features_v3.py`)

1. **ETH-Kandidaten**: `usable_for_ids`, `signature_ts` vorhanden, `|signature_abs_delta| ≥ 100`.
2. **Fit-Kandidaten**: davon nur `stream_status == "regular"` und nicht `abnormal_termination`. Ein abnormaler Stream darf die Zeitreferenz nicht mitbestimmen, gegen die er selbst detektiert wird.
3. **Grober Offset**: alle Differenzen `eth − zigbee` mit `|d| ≤ 15 s` als Kandidaten; je Kandidat greedy 1:1-Paarung im engen Fenster ±0,20 s; Gewinner = meiste Paare, bei Gleichstand kleineres Median-|Residual|. Danach `offset = Median` der Differenzen dieser Paare und erneute Paarung.
4. **Robuster linearer Fit** auf `x = z − ref`, `d = e − z`: deterministischer RANSAC über **alle** Zweipunktgeraden, Inlier = `|Residual| ≤ 0,050 s`, Score = (Inlierzahl, −Median-|Residual|). Dann OLS nur auf den Inliern, Inlier neu bestimmen, einmal nachfitten.
5. **Finale Paarung** mit **allen** Kandidaten (auch abnormalen), greedy nach `|Residual|` sortiert, 1:1, Fenster `[−0,15 s, +1,40 s]`.

Die Obergrenze 1,40 s liegt über dem beobachteten Maximum, aber unter dem kleinsten Ereignisabstand (~1,72 s) — Fehlpaarungen über ein Ereignis hinweg sind damit ausgeschlossen.

### Was der Wert bedeutet — und was nicht

**Kein physikalischer Verarbeitungsdelay.** Der lineare Fit absorbiert Clock-Offset und *typischen* Delay gemeinsam in `offset_ref`. Das Residual ist deshalb die **Abweichung vom typischen Delay dieses Runs**, nicht der Delay selbst. Steht so im Docstring; die Formulierung sollte in der Arbeit übernommen werden.

**Exakte Identität:** `crosslayer_residual_s = eth_signature_since_stream_start_s − since_stream_start_s`. Beide Diagnostikspalten messen ab `stream_start_ts`, die eine mit der ausgerichteten Zigbee-Zeit, die andere mit der ETH-Signaturzeit. Ihre Differenz ist per Konstruktion das Residual.

### Clock-Modell aller Runs

| Run | Offset @ ref [s] | Skew [ppm] | Inlier | Fit-Residual median\|x\| [s] | Finales Residual median [s] |
|---|---|---|---|---|---|
| E-W-B_run01 | −0,008549 | −167,408 | 17/17 | 0,000928 | 0,000127 |
| E-W-B_run02 | −0,003259 | −166,139 | 23/24 | 0,002043 | 0,000794 |
| E-W-B_run03 | −0,007240 | −163,859 | 21/22 | 0,001871 | 0,000460 |
| E-W-D_run01 | −0,020068 | −165,754 | 21/21 | 0,002131 | 0,000476 |
| E-W-D_run02 | +0,000156 | −178,153 | 21/22 | 0,003933 | −0,000241 |
| A3-PILOT_run01 | +0,026375 | −169,857 | 6/8 | 0,001289 | 0,000492 |

Der Skew liegt bei allen fünf E-W-Runs zwischen −164 und −178 ppm — physikalisch plausibel für zwei unsynchronisierte Quarzoszillatoren und über die Runs hinweg stabil. Über die Runlänge von ~627 s bewirkt er in B01 eine Verschiebung von **−0,105 s**; ohne Korrektur wäre die Paarung am Runende systematisch falsch.

### Warum die Korrektur nötig ist — B01 als Beleg

`raw_eth_minus_zigbee_s` (unkorrigierte Differenz) driftet über den Run monoton von **+1,233 s auf −0,058 s**. Nach der Korrektur liegt der Median des Residuals bei **+0,000127 s**.

Genau deshalb ist `raw_eth_minus_zigbee_s` in `build_ml_dataset_v11.py` unter `event_classifier_excluded` geführt: die Rohdifferenz kodiert vor allem die Position im Run, nicht das Ereignis.

### Die verbliebenen großen Residuen sind erklärt

In B01 haben genau fünf von 22 Events ein Residual > 0,05 s. Alle fünf haben `since_stream_start_s` zwischen −0,03 s und 0,93 s — das Ereignis fiel also in die TLS-Handshake-Phase des Long-Poll-Zyklus. Und alle fünf haben `eth_signature_since_stream_start_s` zwischen **1,1489 s und 1,1535 s** — die Readiness-Grenze.

| Frame | Residual [s] | `since_stream_start_s` | `eth_signature_since_stream_start_s` |
|---|---|---|---|
| 26 | 1,1852 | −0,0316 | 1,1535 |
| 36 | 0,4758 | 0,6749 | 1,1506 |
| 105 | 0,2323 | 0,9166 | 1,1489 |
| 263 | 0,2694 | 0,8831 | 1,1525 |
| 410 | 0,2219 | 0,9308 | 1,1527 |

Der SHC konnte nicht früher ausliefern, weil der Kanal noch nicht stand. Das Residual ist in diesen Fällen exakt `Readiness-Grenze − Ankunftsversatz`. Alle übrigen 17 Events liegen zwischen −0,0030 s und +0,0046 s.

**Damit ist das Residual interpretierbar**, und zwar in zwei Regimen:

- **|Residual| < ~0,01 s** — Ereignis traf auf offenen Kanal, sofortige Auslieferung.
- **Residual bis ~1,2 s** — Ereignis fiel in die Handshake-Phase; der Wert ist die Wartezeit auf den Kanal, nach oben begrenzt durch die Handshake-Dauer.

Ein Residual **jenseits** dieser Grenze wäre kein Timing-Artefakt mehr, sondern ein echtes Verzögerungssignal — für die IDS-Ebene relevant. `crosslayer_residual_s` ist deshalb sowohl in `ml_ids.csv` als auch (als einziges cross-layer-eigenes Merkmal) in den beiden Cross-Layer-Classifier-Sets enthalten.

**Offener Punkt 77** — Prüfen, ob der Zwei-Regime-Charakter des Residuals für den Classifier ein Problem ist: das Merkmal trennt in den Cross-Layer-Sets möglicherweise „früh im Zyklus" statt „welches Ereignis". Ein Blick auf die RF-Feature-Importance von `crosslayer_residual_s` würde das klären.

---

## §28.12 — Ankerzeit, Signaturzeit, und wozu `ml_ids.csv` / `ml_master.csv` da sind

Erklärung anhand eines echten Ereignisses: `E-W-B_run01`, Zigbee-Frame 476, Klasse `Erschuetterung_An`.

### Zigbee-Ankerzeit = wann der Sensor gefunkt hat

Die Ankerzeit ist der Zeitstempel **genau eines Zigbee-Frames**: des 52-Byte-Frames, mit dem der Sensor dem Koordinator die Zustandsänderung meldet (IAS Zone Status Change).

```
Frame  Zeit                 Länge  Typ      src      dst
474    1787584885.856940      10   0x0003   0x748c   0x0000    Poll
475    1787584885.857483       3   0x0002   –        –         ACK
476    1787584886.055094      52   0x0001   0x748c   0x0000    ← ANKER
477    1787584886.055636       3   0x0002   –        –         ACK darauf
478    1787584886.349743      10   0x0003   0x748c   0x0000    nächster Poll
```

`anchor_timestamp = 1787584886.055094`. Bekannt sind nur Länge, Knoten und Zeit — nichts wird entschlüsselt. Die 52 B sind der Ereignisanker der gesamten Arbeit, weil diese Länge im Testbed eindeutig der IAS-Zone-Statusmeldung entspricht.

**Uhr:** die des Sniffer-Hosts.

### ETH-Signaturzeit = wann der SHC es an den Client ausgeliefert hat

Derselbe Vorgang, andere Ebene. Der gepaarte TCP/8444-Stream (Nr. 30) hat elf Serverdatenpakete:

```
Frame   Zeit                 frame_len   tcp_len
1159    …884.509682              156          90   ┐
1161    …884.509950             1514        1448   │
1163    …884.510070             1514        1448   │ TLS-Handshake +
1165    …884.510980             1306        1240   │ Subscription-Phase
1167    …885.527490              627         561   │ Summe = 5635 B
1169    …885.528675              235         169   │ (konstant, jeder Stream)
1172    …885.551754               72           6   │
1174    …885.595347              111          45   ┘
1178    …886.002224              663         597   ← 597-B-MARKER
1180    …886.047392              498         432   ← SIGNATURPAKET
1185    …886.049123               97          31   ← TLS close_notify
```

`signature_ts = 1787584886.047392`, `signature_len = 432` = `Erschuetterung_An`.

Zwei Dinge werden hier sichtbar, die ich vorher nur behauptet hatte:

- Die konstante **5635 B** aus §28.9a ist schlicht die Summe der zehn Nicht-Signatur-Serverpakete: 90+1448+1448+1240+561+169+6+45+597+31 = 5635. Deshalb ist `server_payload_sum = 5635 + signature_len` exakt.
- **`server_data_packet_count = 11`** ist konstant, weil jeder Long-Poll-Zyklus dieselbe Paketfolge hat. Genau deshalb steht diese Spalte in der Konstantenliste.

**Uhr:** die des Pi.

### Warum man die beiden nicht direkt vergleichen darf

Roh steht der Zigbee-Anker bei `…886.055094`, das ETH-Signaturpaket bei `…886.047392` — der Funkframe wäre also **nach** seiner eigenen Auslieferung passiert. Das ist natürlich Unsinn und genau der Grund für den Clock-Fit: es sind zwei unsynchronisierte Uhren. Nach der Ausrichtung liegt der Anker bei `…886.046545`, also 0,85 ms vor der Auslieferung.

Kurzfassung für die Arbeit: **Ankerzeit = wann der Sensor gefunkt hat. Signaturzeit = wann der SHC es an den lokalen API-Client ausgeliefert hat. Das Residual ist der korrigierte Abstand dazwischen.**

### `ml_ids.csv` — dieselben Zeilen, andere Frage

Alle Feature-Sets haben dieselben 119 Zeilen (ein Ereignis pro Zeile). Was sie unterscheidet, sind die Spalten und damit die Frage.

- Die Classifier-Sets fragen: **was ist passiert?** → Fenster auf, Fenster zu, Erschütterung an, Erschütterung aus.
- `ml_ids.csv` fragt: **ist auf dem Weg etwas schiefgegangen?**

Die 26 Spalten sind Störungsindikatoren in drei Gruppen:

| Gruppe | Spalten | fragt |
|---|---|---|
| Zustellung | `has_eth_followup`, `crosslayer_residual_s`, `since_stream_start_s`, `eth_signature_since_stream_start_s` | Kam überhaupt eine Antwort, und rechtzeitig? |
| Verbindungsabschluss | `eth_abnormal_termination`, `eth_end_incomplete`, `eth_regular_end_31`, `eth_has_client_fin/rst`, `eth_has_server_fin/rst`, `eth_rst_before_server31`, `eth_server_non31_after_client_fin_*`, TCP-Retransmissions | Wurde der Stream sauber beendet? |
| Funkintegrität | `zb_bad_fcs_count`, `zb_counter_backward_count_node`, `zb_retransmission_count(_node/_rate)` | War die Funkstrecke intakt, gibt es Replay-Hinweise? |

**Warum getrennt und nicht einfach dazu?** Weil diese Spalten den Event-Classifier vergiften würden. Eine Retransmissionszahl sagt nichts darüber, ob das Fenster auf- oder zuging — sie sagt, dass der Funkkanal gestört war. Läge sie im Classifier-Set, könnte das Modell lernen „in Run 3 war der Funk schlecht, und in Run 3 gab es mehr `Fenster_Auf`" — eine Scheinkorrelation, die im Leave-One-Run-Out sofort zusammenbricht oder, schlimmer, die Metrik künstlich hebt. Genau das steht als Begründung im Docstring von `build_ml_dataset_v11.py`.

**Aktueller Stand:** auf `ml_ids.csv` ist noch kein Modell trainiert (Punkt 73). Die drei Alarmregeln in `ids_replay_v1.py` lesen dieselben zugrundeliegenden Spalten direkt aus `crosslayer_events.csv`. Die Datei ist also die vorbereitete Grundlage für ein gelerntes IDS, nicht dessen Eingabe.

### `ml_master.csv` — die Kontrollkopie

Ebenfalls 119 Zeilen, aber **alle** 111 numerischen und booleschen Spalten — inklusive allem, was aus den Lernsets bewusst entfernt wurde: die 15 Signaturmerkmale, die seltenen Längenzähler 46/48/50/51 B, die Geräte-ID `zb_anchor_node`, die Zigbee-Kanalstörungsmerkmale, die Readiness-Diagnostik.

**Wozu.** Um Behauptungen über den Datensatz überhaupt prüfen zu können. Die Kreuztabelle in §28.9a, die zeigt dass `signature_len` die Klasse eindeutig bestimmt, ist auf `ml_master.csv` gerechnet — auf den Trainingssets ginge das nicht, dort existiert die Spalte nicht mehr. Ebenso die nachgerechneten Identitäten und die Konstantenprüfung.

**Nie darauf trainieren.** Das steht ausdrücklich im Manifest:

```
master_policy:
  purpose: QC/audit only; do not use blindly as a training matrix
  contains_intentionally_excluded_features: true
```

Bild dazu: die Trainingssets sind die aufgeräumte Werkbank mit genau dem erlaubten Werkzeug; der Master ist das vollständige Inventar im Regal daneben. Man braucht das Inventar, um zu belegen, dass auf der Werkbank nichts Verbotenes liegt — aber gearbeitet wird nicht daraus.

---

## §28.13 — Ist `ml_ids.csv` die Grundlage für ein ML-basiertes IDS?

Ja, so ist es angelegt. Aber der aktuelle Datenstand lässt es noch nicht zu, und der Grund dafür ist selbst ein Ergebnis. Nachgerechnet auf `ML_dataset_v11_B01_B02_B03_D01_D02/ml_ids.csv`, 119 Zeilen.

### Blocker 1: Es gibt keine positive Klasse

```
dataset_role:            {'train_candidate': 119}
runs_with_attack_events: []
```

Alle 119 Ereignisse stammen aus störungsfreien Baseline-Runs. Ein überwachtes IDS-Modell braucht Beispiele für „gestört" — die existieren im aktuellen Datensatz nicht. Solange kein Angriffs- oder Störungsrun aufgenommen ist, ist supervised Training strukturell unmöglich, unabhängig von der Modellwahl.

### Blocker 2: 16 der 26 Merkmale sind konstant

| Merkmal | eindeutige Werte | Wert |
|---|---|---|
| `has_eth_followup` | 1 | `True` |
| `eth_abnormal_termination` | 1 | `False` |
| `matched_eth_abnormal_termination` | 1 | `False` |
| `zb_counter_backward_count_node` | 1 | `0` |
| `zb_bad_fcs_count` | 1 | `0` |
| `eth_end_incomplete`, `eth_start_truncated` | 1 | `False` |
| `eth_regular_end_31` | 1 | `True` |
| `eth_has_client_fin`, `eth_has_client_rst`, `eth_has_server_fin` | 1 | `True` |
| `eth_has_server_rst`, `eth_rst_before_server31` | 1 | `False` |
| `eth_server_non31_after_client_fin_count` / `_bytes` | 1 | `0` |
| `eth_stream_tcp_retransmission_count` | 1 | `0` |

**Die drei Alarmregeln haben null Auslöser.** `has_eth_followup` ist durchgehend `True`, `eth_abnormal_termination` durchgehend `False`, `zb_counter_backward_count_node` durchgehend `0`. Keine der drei Regeln kann auf diesen 119 Ereignissen feuern.

Variabel sind nur zehn Spalten: `crosslayer_residual_s`, `since_stream_start_s`, `eth_signature_since_stream_start_s`, `eth_eth_window_packet_count`, `eth_eth_8444_packet_count`, `eth_first_server_after_client_fin_delta_s`, `eth_eth_tcp_retransmission_count` (0/1), `zb_retransmission_count` (0/1/2), `zb_retransmission_count_node` (0/1), `zb_retransmission_rate`.

Von diesen zehn sind drei im Wesentlichen durch die Position im Long-Poll-Zyklus bestimmt (§28.11) und zwei gehören zu den WAN-kontaminierten Fensterzählern. Ein Anomaliedetektor hätte damit derzeit sehr wenig Substanz.

### Das ist gleichzeitig ein zitierfähiges Ergebnis

Umgekehrt gelesen: **die regelbasierte IDS-Ebene erzeugt auf 119 normalen Ereignissen aus fünf Runs null Fehlalarme.** Das ist die natürliche Basisaussage für die Arbeit — eine gemessene False-Positive-Rate von 0/119 bei sauberem Normalbetrieb.

Ergänzend liefert der A3-Pilotrun die bislang einzigen Positivfälle: `IDS_replay_A3_PILOT_v1.csv` zeigt 3 × `missing_eth_followup` und 1 × `abnormal_8444_termination` bei 12 Ereignissen. A3 ist damit der einzige Beleg, dass die Regeln überhaupt auslösen können — allerdings aus einer anderen Konfiguration und nur aus einem einzigen Run.

Nebenbefund zur Regeldefinition: `eth_has_client_rst` ist auf **allen** Streams `True`, `eth_rst_before_server31` aber durchgehend `False`. Der curl-Client schließt also regulär nach dem 31-B-TLS-Abschluss mit RST. Ein RST allein ist in diesem Testbed folglich **kein** Anomaliesignal — genau deshalb ist die Regel über `abnormal_termination` (definiert via `regular_end_31`) formuliert und nicht über „RST gesehen". Das ist eine gut getroffene Designentscheidung und sollte in der Arbeit begründet werden.

### Drei mögliche Wege

1. **Angriffs-/Störungsruns aufnehmen** → überwachtes IDS-Modell auf `ml_ids.csv` wird möglich. Die Rollenlogik in `build_ml_dataset_v11.py` ist dafür bereits vorbereitet (`holdout_control`, `attack_eval`), sie läuft aktuell nur leer.
2. **One-Class-/Anomalieerkennung** auf dem Normalprofil. Methodisch attraktiv, weil kein Angriffslabel nötig ist — aber mit zehn variablen Spalten, von denen mehrere Zyklusposition statt Sicherheitsrelevanz kodieren, derzeit dünn. Vor einem Versuch müsste geklärt werden, welche Merkmale überhaupt ein sinnvolles Normalprofil aufspannen.
3. **Regelbasiert lassen und das begründen.** Ebenfalls vertretbar: die drei Regeln sind aus dem Protokollverhalten abgeleitet, interpretierbar und ohne Trainingsdaten auditierbar. Für eine Arbeit, deren Kernbeitrag der Event-Classifier ist, kann die IDS-Ebene bewusst regelbasiert bleiben — dann gehört genau diese Begründung in den Text, statt die Datei unerwähnt zu lassen.

Meine Einschätzung: Weg 3 als Grundlage, Weg 1 falls die Zeit für Angriffsruns reicht. Weg 2 würde ich ohne mehr variable Merkmale nicht versuchen — ein Anomaliedetektor auf faktisch konstanten Eingaben produziert entweder nichts oder Zufall.

**Offener Punkt 78** — Falls die IDS-Ebene regelbasiert bleibt: `ml_ids.csv` im Text ausdrücklich als vorbereitete, aber ungenutzte Grundlage benennen, zusammen mit der Begründung (keine positive Klasse). Andernfalls sieht es wie ein vergessener Zwischenstand aus.

**Offener Punkt 79** — Die Aussage „0 Fehlalarme auf 119 normalen Ereignissen aus 5 Runs" ist belegt und sollte als Ergebnis in die Arbeit; bisher steht sie nirgends.

---

## §28.14 — Einordnung: anomalie- oder signaturbasiert?

### Kurzantwort

Streng genommen **keines von beiden**. Die drei Regeln sind **spezifikationsbasiert** — in der NIST-Terminologie *stateful protocol analysis*. In der klassischen Zweiteilung fällt das auf die Anomalieseite, ist aber ausdrücklich **keine** statistische Anomalieerkennung.

### Warum nicht signaturbasiert

Signaturbasiert (auch *misuse detection*) heißt: es existiert ein Katalog bekannter Angriffsmuster, und der Verkehr wird dagegen gematcht. Voraussetzung ist, dass der Angriff schon einmal beobachtet und beschrieben wurde.

Keine der drei Regeln beschreibt ein Angriffsmuster. Sie beschreiben **verletzte Protokollinvarianten**:

| Regel | verletzte Invariante | woher die Invariante kommt |
|---|---|---|
| `missing_eth_followup` | „Jedes gemeldete Sensorereignis wird an den subskribierten Client ausgeliefert." | Verhalten der Bosch-Long-Poll-API, empirisch belegt: 119/119 |
| `abnormal_8444_termination` | „Ein Long-Poll-Stream endet regulär mit dem 31-B-TLS-`close_notify`." | TLS-Spezifikation, im Testbed durchgehend eingehalten |
| `zigbee_counter_backward` | „Der Zigbee Security Frame Counter ist streng monoton steigend." | Zigbee-Sicherheitsspezifikation — das ist der Replay-Schutz selbst |

Die dritte ist der klarste Fall: ein rückwärts laufender Frame Counter ist *per Definition* eine Spezifikationsverletzung, unabhängig davon, welches Werkzeug ihn verursacht hat. Man braucht dafür kein Angriffsbeispiel.

### Warum nicht (statistisch) anomaliebasiert

Anomaliebasiert heißt: aus Normalverkehr wird ein statistisches Profil gelernt, und Abweichungen über einer Schwelle werden gemeldet. Kennzeichen sind gelernte Verteilungen, Schwellwerte und ein Trainingsschritt.

Nichts davon findet in `ids_replay_v1.py` statt. Die Regeln sind boolesche Vergleiche gegen feste Sollwerte, ohne Training, ohne Schwelle, ohne Verteilungsannahme. Sie funktionieren auf dem allerersten aufgenommenen Ereignis genauso wie nach fünf Runs.

### Die dreiteilige NIST-Taxonomie passt

NIST SP 800-94 unterscheidet drei Erkennungsmethodiken statt zwei:

1. signature-based,
2. anomaly-based,
3. **stateful protocol analysis** — Vergleich beobachteter Protokollzustände gegen herstellerunabhängig festgelegte Profile davon, wie sich das Protokoll verhalten *soll*.

Punkt 3 beschreibt genau unsere Regeln. Für die Arbeit ist das die saubere Einordnung, weil sie erklärt, warum kein Trainingsdatensatz nötig ist und warum die Regeln auch ohne Angriffsruns gültig sind.

Ergänzend aus der Literaturlinie: *specification-based intrusion detection* (Ko et al.; Sekar et al.) ist der ältere akademische Begriff für dasselbe Prinzip.

### Der wichtigste Terminologie-Fallstrick

**„Signatur" bedeutet in diesem Projekt etwas völlig anderes als in „signaturbasiertes IDS".**

- Unsere `signature_len` ist die **Ereignissignatur**: die TCP-Nutzlastlänge der Serverantwort, aus der sich der Meldungstyp ablesen lässt. Sie gehört zum **Event-Classifier**.
- Eine IDS-Signatur wäre ein **Angriffsmuster**. So etwas existiert im Projekt nicht.

Wenn im Text „Signatur" ohne Zusatz steht, liest jeder Prüfer mit IDS-Hintergrund „signaturbasiertes IDS" — und hält die Arbeit für etwas, das sie nicht ist. Empfehlung: durchgängig **„Ereignissignatur"** oder **„Längensignatur"** schreiben und beim ersten Vorkommen einen Satz zur Abgrenzung setzen.

### Was das für die Gesamtarchitektur heißt

Das System hat zwei Ebenen mit unterschiedlicher Methodik:

| Ebene | Aufgabe | Methodik | Zustand |
|---|---|---|---|
| Event-Classifier | Welche Aktion? | überwachtes ML auf Metadaten | trainiert, LORO-evaluiert |
| IDS-Ebene | Ist die Zustellung/Integrität gestört? | spezifikationsbasiert | regelbasiert, ohne Training |

Das ist eine **hybride** Architektur, aber nicht in dem üblichen Sinn „Signatur + Anomalie", sondern „ML-Ereigniserkennung + spezifikationsbasierte Integritätsprüfung". Diese Formulierung würde ich in der Arbeit verwenden.

Bemerkenswert und erwähnenswert: die beiden Ebenen sind bewusst **entkoppelt**. `ids_replay_v1.py` wertet einen Widerspruch zwischen Modellvorhersage und Ereignissignatur ausdrücklich **nicht** als Alarm, weil der Classifier selbst aus ETH-Metadaten lernt und die Signatur damit kein unabhängiger Kanal ist. Genau diese Entkopplung ist es, die verhindert, dass aus dem Classifier versehentlich ein pseudo-signaturbasiertes IDS wird.

### Falls später doch ein Modell auf `ml_ids.csv` kommt

Dann ändert sich die Einordnung je nach Weg:

- Angriffsruns + überwachtes Modell → **anomalie-/misuse-hybrid**, faktisch gelernte Klassifikation bekannter Störungsarten.
- One-Class auf dem Normalprofil → dann erst wäre es **anomaliebasiert** im Lehrbuchsinn.

Bis dahin bleibt die korrekte Bezeichnung spezifikationsbasiert.

**Offener Punkt 80** — Im Text konsequent „Ereignissignatur"/„Längensignatur" statt „Signatur" schreiben und die Abgrenzung zu „signaturbasiertes IDS" beim ersten Vorkommen explizit machen.

**Offener Punkt 81** — IDS-Ebene in der Arbeit als spezifikationsbasiert einordnen (NIST SP 800-94, *stateful protocol analysis*), nicht als anomaliebasiert. Quelle: https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-94.pdf

---

## §29 — Realer Use Case: wozu das IDS gut ist und welche Rolle der Event-Classifier darin spielt

Bisher fehlt in den Notizen die Antwort auf „wozu eigentlich". Ohne sie wirkt die Arbeit wie eine Sammlung von Messungen. Der folgende Entwurf ist aus dem gebaut, was das System tatsächlich kann — nicht aus IDS-Lehrbuchprosa.

### Die Kernidee: ein Zeuge, der dem überwachten Gerät nicht vertraut

Der Pi sitzt passiv im Haus. Er hat **keine Zugangsdaten zum SHC**, keinen Netzwerkschlüssel im Entscheidungspfad, keinen API-Account. Er sieht nur zwei Dinge: Funkmetadaten und LAN-Metadaten.

Das ist kein Mangel, sondern die Pointe. Fast jedes Smart-Home-Sicherheitswerkzeug fragt die Zentrale, was passiert ist. Wenn die Zentrale kompromittiert ist oder Ereignisse unterdrückt, sieht der Nutzer eine Lüge — und das Werkzeug ebenfalls. Unser Aufbau fragt sie nicht. Er beobachtet **zwei physikalisch getrennte Kanäle** und prüft, ob sie sich einig sind:

| Kanal | Was er bezeugt | Kann der SHC ihn fälschen? |
|---|---|---|
| Zigbee-Funk | Der Sensor hat gesendet | Nein — die Funkübertragung ist passiert oder nicht |
| ETH/8444-API | Der SHC hat es an den Client ausgeliefert | Ja — das ist seine eigene Ausgabe |

**Eine Divergenz zwischen beiden ist die Detektion.** Das ist die Aussage, um die die Arbeit gebaut werden kann.

### Konkretes Szenario

22:47. Der Fensterkontakt `0x748c` sendet einen 52-B-IAS-Frame. Der Sniffer sieht ihn. Innerhalb des Paarungsfensters (bis 1,4 s nach der uhrkorrigierten Ankerzeit) müsste ein 8444-Stream eine 376-B-Signatur liefern.

| Fall | Beobachtung | Bewertung |
|---|---|---|
| **Normal** | Zigbee 52 B → ETH 376 B, beide Kanäle einig | protokollieren, kein Alarm |
| **A — Unterdrückung** | Zigbee 52 B, **keine** ETH-Auslieferung | `missing_eth_followup`. Die App des Bewohners wird dieses Fensteröffnen nie anzeigen. |
| **B — Widerspruch** | Zigbee-Klassifikator sagt `Fenster_Auf`, ETH liefert 378 = `Fenster_Zu` | Kanalwiderspruch. Die App zeigt den falschen Zustand. |
| **C — Erfundenes Ereignis** | ETH liefert 376 B, **kein** Zigbee-Anker dazu | Ereignis ohne physikalische Ursache. |
| **D — Replay** | Frame Counter des Knotens springt zurück | `zigbee_counter_backward` |
| **E — Kanalabbruch** | Stream endet ohne 31-B-TLS-Abschluss | `abnormal_8444_termination` |

Fall A ist der wertvollste und funktioniert **heute schon** regelbasiert: ein Einbrecher, der das Fenstersensor-Ereignis auf dem API-Pfad unterdrückt, wird vom Funkkanal trotzdem bezeugt.

### Wo der Event-Classifier ins Spiel kommt — drei Rollen

**Rolle 1 — Zweitmeinung (die eigentliche IDS-Funktion).**

Fall B oben ist derzeit **kein** Alarm, und die Begründung im Code ist korrekt: der MVP-Classifier läuft auf `eth_ablated`, lernt also selbst aus ETH-Metadaten. Ein Vergleich mit der ETH-Signatur wäre ein Kanal gegen sich selbst.

**Das ist aber eine Eigenschaft des gewählten Feature-Sets, nicht der Idee.** Läuft der Classifier auf `ml_zigbee` oder `ml_zigbee_no_event_dt`, ist er physikalisch unabhängig von der ETH-Signatur — und der Vergleich wird legitim:

```
Kanal 1 (ETH, deterministisch):  signature_len → Ereignistyp,  LORO-Accuracy 1,000
Kanal 2 (Zigbee, gelernt):       RF auf zb_*   → Ereignistyp,  LORO-Accuracy 0,932 (mit dt) / 0,815 (ohne dt)
Detektion:                       die beiden widersprechen sich
```

Praktisch umsetzbar mit einem Flag: `train_event_model_v1.py` akzeptiert bereits `--dataset zigbee_no_event_dt`. Es braucht kein neues Skript.

**Offenes Problem dabei:** bei 0,93 Genauigkeit irrt sich Kanal 2 in ~7 % der Fälle von selbst. Eine naive Widerspruchsregel hätte damit eine inakzeptable Fehlalarmrate. Mögliche Auswege, alle noch ungeprüft: Konfidenzschwelle des Modells, Alarm erst bei Widerspruch über eine Ereignissequenz hinweg, oder Beschränkung auf die sicher trennbaren Klassenpaare. Das ist die zentrale offene Designfrage dieser Rolle.

**Rolle 2 — Semantik für den Alarm.**

Ohne Classifier lautet die Meldung „ein Ereignis wurde unterdrückt". Mit Classifier: „ein **Fensteröffnen** wurde um 22:47 unterdrückt". Für die Triage ist das der ganze Unterschied. Die Regel liefert das *Ob*, der Classifier das *Was*.

**Rolle 3 — Priorisierung.**

Nicht jedes unterdrückte Ereignis ist ein Vorfall. Ein ausgefallener `Erschuetterung_Aus`-Restore mittags ist Rauschen; ein unterdrücktes `Fenster_Auf` um 3 Uhr nachts ist ein Einbruchsindikator. Diese Unterscheidung braucht zwingend die Ereignisklasse — und damit den Classifier. Das ist der Punkt, an dem aus einem Protokollmonitor ein *Intrusion* Detection System wird.

### Der doppelte Charakter des Metadatenlecks

Wichtig für die Einleitung der Arbeit: Es ist **dieselbe Schwachstelle**, aus zwei Richtungen gelesen.

- **Angreiferseite:** Wer in Funkreichweite oder im LAN ist, kann ohne Netzwerkschlüssel und ohne Zugangsdaten rekonstruieren, wann Fenster geöffnet werden und wann niemand zu Hause ist. Das ist ein reales Überwachungsrisiko eines kommerziellen Produkts.
- **Verteidigerseite:** Genau diese Rekonstruierbarkeit erlaubt es, den SHC ohne Zugangsdaten zu kontrollieren.

Diese Spannung ist ein starker Aufhänger und sollte explizit benannt werden, statt nur eine der beiden Seiten zu erzählen.

### Erkannte Lücke: Fall C ist berechnet, aber keine Regel

`crosslayer_eth_unmatched.csv` enthält genau die ETH-Ereignisse ohne Zigbee-Gegenstück — die Umkehrung von `missing_eth_followup`. In D01 steht dort eine Zeile (Capture-Lücke), in den anderen Runs null.

Aber: `ids_replay_v1.py` liest ausschließlich `crosslayer_events.csv`, und die hat **eine Zeile pro Zigbee-Anker**. Ein ETH-Ereignis ohne Funkursache ist für die aktuelle IDS-Ebene damit strukturell unsichtbar. Der Fall „SHC meldet etwas, das kein Sensor gesendet hat" — also gefälschte oder injizierte Ereignisse — wird nicht erkannt, obwohl die Daten dafür bereits erzeugt werden.

Das ist die günstigste offene Verbesserung: eine vierte Regel, die `crosslayer_eth_unmatched.csv` mitliest.

### Ehrliche Grenzen, die in den Text gehören

- **Quasi-live, nicht live.** Die Featurefenster reichen bis +7 s nach dem Anker, der Long-Poll-Zyklus dauert ~31 s. `ids_quasilive_v2.py` meldet deshalb mit ~45 s Reifezeit. Brauchbar für Alarmierung und Forensik, nicht für Verriegelungen oder Echtzeitreaktionen.
- **Vollständiges Jamming ist kein Fall A.** Wird der Funk großflächig gestört, sieht auch der Sniffer nichts. Sichtbar wird das dann nicht als fehlendes Ereignis, sondern als Degradation: steigende `zb_retransmission_count`, `zb_bad_fcs_count`, veränderte Poll-Muster. Diese Größen liegen in `ml_ids.csv`, sind aber in keiner Regel verwendet.
- **Der Sniffer muss zuverlässig empfangen.** In D01 lag die Capture-Lückenrate für `0x748c` bei 2,39 %. Eine Lücke sieht aus wie eine Unterdrückung. Für ein produktives System bräuchte es eine Unterscheidung zwischen „nicht gesendet" und „nicht empfangen" — die Orphan-ACK-Analyse aus §22 ist genau dafür der Ansatz.
- **Keine Angriffsdaten.** Alles außer den drei Regeln ist gegen reale Gegner ungetestet.

### Vorschlag für die Formulierung in der Arbeit

> Das System realisiert eine zweistufige, kanalunabhängige Überwachung eines kommerziellen Smart-Home-Systems ohne Zugriff auf dessen Schlüsselmaterial oder API-Zugangsdaten. Eine spezifikationsbasierte Regelebene prüft Zustellung und Integrität; ein auf verschlüsselten Funkmetadaten trainierter Ereignisklassifikator liefert die semantische Einordnung und dient zugleich als unabhängige Zweitmeinung gegenüber dem, was die Zentrale ihrem Nutzer berichtet.

**Offener Punkt 82** — Vierte IDS-Regel für ETH-Ereignisse ohne Zigbee-Anker (`crosslayer_eth_unmatched.csv`). Daten liegen vor, Regel fehlt.

**Offener Punkt 83** — Zweitmeinungs-Classifier auf `zigbee_no_event_dt` trainieren (`train_event_model_v1.py --dataset zigbee_no_event_dt`) und die Fehlalarmrate einer Widerspruchsregel messen, bevor sie als Konzept in die Arbeit geschrieben wird.

**Offener Punkt 84** — Degradationsregel aus `zb_retransmission_*` / `zb_bad_fcs_count` prüfen: das ist der Detektionspfad für Jamming, derzeit ungenutzt.

---

## §30 — IDS-Taxonomie und was „richtig implementiert" hieße

### Die Taxonomie stimmt — aber es sind zwei getrennte Achsen

Die verbreitete Darstellung (NIDS / HIDS / hybrid + signatur- / anomaliebasiert) ist korrekt, vermischt aber zwei unabhängige Dimensionen. Für die Arbeit sollten sie getrennt aufgezogen werden:

- **Achse 1 — Platzierung / Datenquelle:** Wo wird beobachtet?
- **Achse 2 — Erkennungsmethodik:** Wie wird entschieden?

„Hybrid" in der Liste bezieht sich auf Achse 1 (NIDS + HIDS). Derselbe Begriff wird in der Literatur aber auch auf Achse 2 verwendet (signatur- + anomaliebasiert). Ohne die Trennung wird das Grundlagenkapitel unscharf.

**NIST SP 800-94 kennt auf Achse 1 vier statt drei Typen**, und der zweite ist für uns entscheidend:

1. Network-Based (NIDS)
2. **Wireless** (WIDS) — überwacht Funkprotokolle auf Protokollebene
3. Network Behavior Analysis (NBA)
4. Host-Based (HIDS)

Auf Achse 2 ebenfalls drei statt zwei: signature-based, anomaly-based, **stateful protocol analysis** (siehe §28.14).

### Wo unser System einzuordnen ist

| Achse | Einordnung |
|---|---|
| Platzierung | **NIDS + WIDS** — zwei Medien gleichzeitig: Ethernet/TCP und IEEE 802.15.4 |
| Methodik | **spezifikationsbasiert** (Regeln) + überwachtes ML (Ereignisklassifikator) |
| Betriebsart | rein passiv, keine Prevention |

Das ist ein Hybrid, aber **nicht** der übliche NIDS+HIDS-Hybrid, sondern ein medienübergreifender NIDS+WIDS. Genau das ist der eigenständige Teil: die Detektion entsteht erst aus der *Korrelation zweier Medien*, nicht aus einem davon.

**Warum HIDS hier prinzipiell ausscheidet:** ein hostbasiertes IDS bräuchte einen Agenten auf dem überwachten System. Der SHC ist eine geschlossene Appliance — kein Shell-Zugang, keine Logs, keine Möglichkeit, Software zu installieren. Genau diese Unzugänglichkeit ist der Grund, warum der metadatenbasierte Ansatz überhaupt existiert. Dieser Satz gehört in die Motivation.

Ebenso wenig ist es **NBA** im NIST-Sinn: NBA sucht statistische Verkehrsauffälligkeiten (Volumen, Flows, DDoS-Muster). Wir prüfen semantische Protokollinvarianten, keine Verkehrsstatistik.

### Was „richtig implementiert" hieße

Der aktuelle Stand ist ein funktionierender Machbarkeitsnachweis mit einer klaren architektonischen Schwäche. `ids_quasilive_v2.py` ruft **die komplette Offline-Kette alle 10 s auf zwei wachsenden PCAPs** auf — jeder Zyklus liest die gesamte Aufnahme von vorn neu ein. Der Aufwand wächst quadratisch mit der Laufzeit. Für einen 10-Minuten-Run ist das in Ordnung, für einen Dauerbetrieb über Tage nicht. Das Skript sagt das selbst („nicht die finale Streaming-Architektur").

Eine tragfähige Implementierung würde sich in sechs Punkten unterscheiden:

**1. Streaming statt Reprocessing.** Zwei Ingest-Pfade (tshark im Zeilenmodus auf eth0, nRF-Extcap für Zigbee) schreiben in einen zeitbegrenzten Ringpuffer. Persistent gehalten wird nur der Zustand, nicht die Historie: Frame Counter je Knoten, Streamzustände, Uhrenmodell.

**2. Ereignisgetrieben statt periodisch.** Auslöser ist der 52-B-Zigbee-Frame, nicht ein Timer. Beim Anker wird ein Pending-Record mit Deadline geöffnet (Anker + Paarungsfenster + Reifezeit); läuft die Deadline ab, wird entschieden. Das ersetzt die pauschale 45-s-Reifezeit durch eine ereignisbezogene.

**3. Zustandsautomat je 8444-Stream.** Statt den Streamstatus jedes Mal aus der ganzen Paketliste neu abzuleiten: ein kleiner FSM pro Stream — `SYN → Handshake → 597-Marker → Signatur → 31-B-Abschluss → fertig`. Damit wird `abnormal_termination` in dem Moment erkennbar, in dem es passiert, statt erst in der Nachbearbeitung.

**4. Uhrenmodell online halten.** Das ist der subtilste Punkt und derzeit die größte konzeptionelle Lücke — siehe unten.

**5. Stabile Ereignis-IDs.** Aktuell `f"{run_id}_zbframe_{frame_number}"`. Die Framenummer beginnt bei jedem Capture-Neustart wieder bei 1, die ID ist also nur innerhalb einer Aufnahme eindeutig. Produktiv bräuchte es (Session-UUID, Zeitstempel, Knoten) oder den Frame Counter.

**6. Alarmausgabe.** Derzeit stdout plus JSONL. Für einen realen Einsatz Syslog/CEF, MQTT oder Webhook — technisch nebensächlich, aber im Text zu nennen.

**Was ausdrücklich nicht geht:** Prevention. Das System ist passiv und kann nichts blockieren, nur melden. Der Begriff IPS darf in der Arbeit nicht fallen.

### Zwei unbequeme Punkte, die in die Limitationen gehören

**Das Uhrenmodell ist derzeit akausal.** `build_crosslayer_features_v3.py` schätzt Offset und Skew **einmal über den gesamten Run**: `ref` ist der Median aller initialen Paare, der lineare Fit läuft über alle. Für ein Ereignis bei t = 100 s fließen damit Paare bei t = 600 s in die Ausrichtung ein — also Zukunft.

Offline ist das legitim und korrekt. Für ein Livesystem ist es unmöglich. Eine Livevariante bräuchte eine Warmlaufphase und einen rollierenden Fit über die letzten N bestätigten Paare. Konsequenz für die Arbeit: **die berichteten Residuen sind gegenüber dem, was ein Livesystem erreichen würde, leicht optimistisch.** Das sollte offen benannt werden, nicht versteckt. Wie groß die Differenz ist, ließe sich mit vorhandenen Daten messen — ein rollierender Fit über die bestehenden Runs wäre ein überschaubares Experiment.

**Der überwachte Client ist das Messinstrument selbst.** `start_longpoll.sh` läuft auf demselben Pi, der auch überwacht. Der analysierte 8444-Verkehr ist also der unseres eigenen Skripts, nicht der einer realen Nutzeranwendung.

Für ein reales Deployment folgt daraus zweierlei:

- **Platzierung:** der Monitor müsste den Verkehr zwischen SHC und dem *echten* Client sehen — also Mirror-Port/TAP am Switch oder eine entsprechende Netzposition. Aktuell entfällt dieses Problem, weil Monitor und Client dieselbe Maschine sind. Das ist eine Abkürzung, die im Text als solche stehen sollte.
- **Übertragbarkeit der Signaturtabelle:** Längen wie 376/378/426/432 hängen vom konkreten Anfrage-/Antwortformat ab. Ob eine reale Bosch-App dieselben Längen erzeugt, ist **ungetestet**. Die Methodik überträgt sich, die konkrete Tabelle möglicherweise nicht. Das ist ohnehin schon der Grund, warum die Leersignatur pro Run neu bestimmt statt fest codiert wird.

### Vorschlag für die Gliederung des Grundlagenkapitels

1. Achse 1 — Platzierung: NIDS / WIDS / NBA / HIDS (NIST SP 800-94), Einordnung des eigenen Systems als medienübergreifender NIDS+WIDS, Begründung warum HIDS ausscheidet.
2. Achse 2 — Methodik: signaturbasiert / anomaliebasiert / spezifikationsbasiert, Einordnung der Regelebene als spezifikationsbasiert.
3. Abgrenzung: passiv, kein IPS.
4. Die eigene Ergänzung: ML-Ereignisklassifikation als *Semantikschicht über* der Detektion, nicht als Detektor selbst.

Punkt 4 ist der eigentliche Beitrag und in keiner der üblichen Taxonomien vorgesehen — das ist gut so und sollte als solches herausgestellt werden.

**Offener Punkt 85** — Akausalität des Uhrenmodells in den Limitationen benennen; optional rollierenden Fit als Vergleichsexperiment rechnen.

**Offener Punkt 86** — Im Text festhalten, dass Monitor und überwachter API-Client derzeit dieselbe Maschine sind, und was das für Platzierung und Übertragbarkeit bedeutet.

---

# §31 — Entwurf: ein IDS, das einen realen Zweck erfüllt

Synthese aus §29 und §30. Der Entwurf ist bewusst schmal gehalten — ein System, das *eine* Frage zuverlässig beantwortet, ist nützlicher als eines, das viele Fragen unzuverlässig beantwortet.

## 31.1 Die Leitfrage: nicht „Alarm", sondern „Vertrauenszustand"

Der häufigste Konstruktionsfehler wäre, einen Alarmstrom zu bauen. Ein Hausbewohner triagiert keine IDS-Alarme, und bei null Angriffen in fünf Runs gäbe es ohnehin nichts zu melden. Ein Alarmstrom, der monatelang schweigt, wird ignoriert oder abgeschaltet.

Der Entwurf beantwortet stattdessen **kontinuierlich eine Zustandsfrage**:

> Ist der vom SHC berichtete Fensterzustand gerade vertrauenswürdig?

Das ist verwertbar, weil eine Entscheidung daran hängt. Wer beim Verlassen des Hauses eine Automatisierung nutzt („alle Fenster zu → Alarmanlage scharf"), verlässt sich vollständig auf die Aussage der Zentrale. Kann die Zentrale zum Lügen gebracht oder ein Ereignis unterdrückt werden, ist die Automatisierung still ausgehebelt. **Unser System ist die unabhängige Gegenprüfung genau dieser einen Aussage** — und zwar ohne Zugangsdaten, ohne Netzwerkschlüssel, ohne Agent auf dem SHC.

Das ist der reale Use Case. Alles andere folgt daraus.

## 31.2 Architektur in fünf Schichten

```
[0] Erfassung        eth0-Stream + Zigbee-Stream, ereignisgetrieben (§30)
        ↓
[1] Korrelation      Zigbee-52-B-Anker ↔ 8444-Auslieferung, Deadline-basiert
        ↓
[2] Prüfungen        vier spezifikationsbasierte Regeln
        ↓
[3] Semantik         Event-Classifier auf reinen Zigbee-Merkmalen
        ↓
[4] Vertrauenszustand   OK | DEGRADED | VIOLATED  + Begründung
        ↓
    Integration      Automatisierung fragt den Zustand ab, bevor sie scharf schaltet
```

## 31.3 Schicht 2 — vier Prüfungen statt drei

Die drei bestehenden Regeln plus die fehlende Gegenrichtung:

| # | Regel | Fängt ab |
|---|---|---|
| 1 | `missing_eth_followup` | Funk meldet, SHC liefert nicht aus → **Unterdrückung** |
| 2 | `abnormal_8444_termination` | Kanal wird unsauber beendet → **DoS/Abbruch** |
| 3 | `zigbee_counter_backward` | Frame Counter springt zurück → **Replay** |
| 4 | **neu:** ETH-Ereignis ohne Funkanker | SHC meldet, was kein Sensor gesendet hat → **Injektion/Fälschung** |

Regel 4 fehlt heute, obwohl die Daten dafür bereits erzeugt werden (`crosslayer_eth_unmatched.csv`). Sie ist die logische Umkehrung von Regel 1 und deckt den Angriff ab, der für eine Alarmanlage am gefährlichsten wäre: nicht ein unterdrücktes Öffnen, sondern ein **erfundenes Schließen**.

## 31.4 Schicht 3 — wie der Event-Classifier hineinspielt

### Der Kanal muss unabhängig sein

Damit der Classifier eine Zweitmeinung sein kann, darf er nicht aus derselben Quelle lernen wie das, was er prüfen soll. Das MVP-Modell auf `eth_ablated` erfüllt das nicht — es lernt aus ETH-Metadaten und wäre ein Kanal gegen sich selbst. Genau deshalb ist die Widerspruchsprüfung in `ids_replay_v1.py` heute korrekt *kein* Alarm.

Die Lösung ist ein Flag: `train_event_model_v1.py --dataset zigbee_no_event_dt`. Dann gilt:

| Kanal | Quelle | Aussage | LORO-Genauigkeit |
|---|---|---|---|
| A | ETH-Signaturlänge | was der SHC **behauptet** | 1,000 (deterministisch) |
| B | Zigbee-Funkmetadaten, gelernt | was der Sensor **physisch getan hat** | 0,932 mit dt / 0,815 ohne dt |

Wichtig für die Formulierung: Kanal A ist nicht „die Wahrheit", sondern die exakt dekodierte **Behauptung** des SHC. Kanal B ist die unabhängige, aber unsichere Beobachtung. Die Detektion liegt in der Divergenz.

### Das Fehlalarmproblem und seine Lösung

Bei 0,932 irrt Kanal B in ~7 % der Fälle von selbst. Eine naive Regel „Kanal A ≠ Kanal B → Alarm" wäre unbrauchbar.

**Die Lösung liegt in der Physik, die wir bereits dokumentiert haben.** Ein Fenstertrigger erzeugt kein einzelnes Ereignis, sondern ein festes **Dreier-Muster**:

1. Kontaktmeldung (`Fenster_Auf` / `Fenster_Zu`),
2. Erschütterungsmeldung **1,549–2,123 s** danach bei Auf bzw. **2,250–2,468 s** bei Zu (§7),
3. Auto-Restore der Erschütterung nach **30,01 s** (§7).

Dazu kommt die Zustandslogik des Kontakts: auf ein `Fenster_Auf` muss ein `Fenster_Zu` folgen, nie zweimal dasselbe.

Daraus folgt eine deutlich robustere Prüfung: **nicht Einzelereignisse vergleichen, sondern Muster.** Ein Klassifikatorfehler bei einem Ereignis bricht das Muster typischerweise auf eine Art, die sich von einer echten Manipulation unterscheidet:

- **Zigbee-Sequenz in sich konsistent** (alternierend, Timer halten) **und** abweichend von ETH → starker Hinweis auf Manipulation.
- **Zigbee-Sequenz in sich inkonsistent** → eher Klassifikatorfehler oder Capture-Lücke.

Das nutzt genau die physikalischen Invarianten, die `attach_ground_truth_v11.py` bereits offline für die Kontextauflösung verwendet — dieselbe Logik zur Laufzeit als Plausibilitätsfilter. Kein neues Wissen nötig, nur eine andere Anwendung.

### Drei Rollen des Classifiers, sauber getrennt

| Rolle | Was er beiträgt | Ohne ihn |
|---|---|---|
| **Zweitmeinung** | rekonstruiert aus Funk, was physisch geschah, und vergleicht das Muster mit der ETH-Sequenz | nur „ausgeliefert / nicht ausgeliefert", kein Inhaltsabgleich |
| **Priorisierung** | nur kontaktrelevante Ereignisse ändern den Fensterzustand; ein unterdrückter Erschütterungs-Restore tut es nicht | jede Störung gleich gewichtet, Alarmflut |
| **Unsicherheitsangabe** | niedrige Modellkonfidenz → DEGRADED statt VIOLATED | falsche Sicherheit |

Rolle 2 ist die, die aus einem Protokollmonitor überhaupt erst ein *Intrusion* Detection System macht.

## 31.5 Schicht 4 — der Vertrauenszustand

Drei Zustände mit Hysterese, statt einzelner Alarme:

| Zustand | Bedeutung | ausgelöst durch |
|---|---|---|
| **OK** | Beide Kanäle stimmen über die letzten N Ereignisse überein, keine Regel verletzt, Aufnahmequalität gut | Normalbetrieb |
| **DEGRADED** | „Ich kann den Zustand gerade nicht bezeugen." | Capture-Lücken, erhöhte `zb_retransmission_*` / `zb_bad_fcs_count`, ETH-Stream nicht nutzbar, niedrige Modellkonfidenz |
| **VIOLATED** | Regelverletzung oder Musterdivergenz bei in sich konsistenter Funksequenz | Regeln 1–4, Kanaldivergenz |

**DEGRADED ist der wichtigste Zustand** und der, den die meisten IDS-Entwürfe auslassen. Er ist die ehrliche Antwort auf unsere eigene Messunsicherheit: die D01-Capture-Lückenrate von 2,39 % würde DEGRADED erzeugen, nicht ein falsches VIOLATED. Ohne diesen Zustand müsste das System zwischen „Fehlalarm" und „Verschweigen" wählen.

Auch der Jamming-Fall landet hier: bei großflächiger Funkstörung sieht der Sniffer nichts — kein fehlendes Ereignis, sondern steigende Retransmissions und Bad-FCS. Diese Größen liegen in `ml_ids.csv` und sind derzeit in keiner Regel verwendet (Punkt 84). Als DEGRADED-Auslöser wären sie unmittelbar sinnvoll.

## 31.6 Die Integration ist der Nutzen

Der Vertrauenszustand wird nicht an einen Menschen gemeldet, sondern an die Automatisierung:

> Beim Scharfschalten fragt die Automatisierung den Vertrauenszustand ab. Ist er nicht OK, wird nicht scharf geschaltet, sondern der Nutzer bekommt eine konkrete Meldung: „Fensterzustand nicht bezeugbar — Funkempfang gestört seit 14:03" oder „SHC meldete um 22:47 ein Fensterschließen ohne Sensorereignis."

Damit wird aus einem Detektor ein **Sicherheitsgewinn**: das System verhindert nicht den Angriff, aber es verhindert, dass eine Sicherheitsentscheidung auf einer unbezeugten Aussage getroffen wird. Das ist der ehrliche Nutzen eines passiven Monitors.

## 31.7 Was davon in die Arbeit passt — und was Future Work ist

Realistischer Zuschnitt für eine Masterarbeit:

**Machbar und belegbar:**

1. Regel 4 implementieren — wenige Zeilen, Daten liegen vor.
2. Zweitmeinungs-Classifier auf `zigbee_no_event_dt` trainieren — ein Flag.
3. **Fehlalarmrate der Divergenzregel auf den 119 Normalereignissen messen.** Ohne diese Zahl ist der Entwurf Spekulation; mit ihr ist er belegt. Zusätzlich messen, wie stark die Musterprüfung (Dreier-Muster + Alternierung) die Rate gegenüber dem Einzelereignisvergleich senkt.
4. **Synthetische Angriffsfälle erzeugen.** Für Regel 3 existiert `make_offline_pcap_replay.py` bereits. Analog dazu fehlt ein `make_offline_suppression.py`: den 8444-Stream eines Ereignisses aus der ETH-PCAP entfernen und die Pipeline neu laufen lassen. Das erzeugt einen gelabelten Positivfall für Regel 1 ohne realen Angriff — technisch dieselbe Byte-Manipulation, etwa 50 Zeilen. Für Regel 4 umgekehrt: einen Zigbee-Anker entfernen.
5. Vertrauenszustandslogik als Konzept beschreiben und auf den vorhandenen Runs durchrechnen (Ergebnis: durchgehend OK bei B01–B03/D01–D02, DEGRADED an der D01-Lücke).

**Future Work, ehrlich als solche benennen:**

- Streaming-Architektur statt periodischem Reprocessing.
- Rollierendes, kausales Uhrenmodell (Punkt 85).
- Reale Angriffsversuche over-the-air.
- Platzierung an einem echten Client statt am eigenen Messclient (Punkt 86).
- Übertragung auf weitere Sensortypen (Motion `0x7995` ist vorbereitet, aber noch nicht ausgewertet).

## 31.8 Was diesen Entwurf trägt

Drei Eigenschaften, die ihn von einem generischen IDS unterscheiden und die in der Verteidigung zählen:

1. **Er braucht keine Zugangsdaten.** Kein Agent, kein API-Account, kein Netzwerkschlüssel im Entscheidungspfad. Damit funktioniert er bei einer geschlossenen Appliance, bei der klassische HIDS-Ansätze prinzipiell scheitern.
2. **Er misst gegen zwei physikalisch getrennte Kanäle.** Die Detektion entsteht aus der Korrelation, nicht aus einer Statistik über einen Kanal. Deshalb braucht er keine Angriffsdaten für die Regelebene.
3. **Er kennt seine eigene Unsicherheit.** DEGRADED ist keine Schwäche, sondern die Bedingung dafür, dass OK etwas bedeutet.

**Offener Punkt 87** — `make_offline_suppression.py` schreiben: 8444-Stream bzw. Zigbee-Anker eines Ereignisses aus der PCAP entfernen, um gelabelte Positivfälle für Regel 1 und Regel 4 zu erzeugen.

**Offener Punkt 88** — Fehlalarmrate der Divergenzregel auf den 119 Normalereignissen messen, einzeln und musterbasiert. Ohne diese Zahl bleibt Rolle „Zweitmeinung" unbelegt.

---

## §31.9 — Korrektur zu §31.6: rein meldend, nicht eingreifend

**§31.6 ist zurückgezogen.** Dort hatte ich vorgeschlagen, den Vertrauenszustand an die Scharfschalt-Automatisierung zu koppeln („ist er nicht OK, wird nicht scharf geschaltet"). Das ist Prevention und damit falsch — zweifach:

1. Es widerspricht dem passiven Charakter des Systems. Ein IDS meldet, es greift nicht ein.
2. Es wäre praktisch gar nicht umsetzbar: wir haben keinen Schreibzugriff auf den SHC und keine Möglichkeit, Bosch-Automatisierungen zu beeinflussen.

Der Zustand aus §31.5 (OK / DEGRADED / VIOLATED) bleibt richtig — er wird **berichtet**, nicht durchgesetzt. Wer ihn liest, entscheidet selbst.

### Die richtige Leitfrage

Nicht „was soll das System verhindern", sondern:

> **Was kann das Bosch-System seinem Nutzer strukturell nicht melden — und wir schon?**

Das ist die Existenzberechtigung. Alles, was die Bosch-App melden kann, braucht kein Zweitsystem.

### Die Blindstellen des Herstellersystems

Die App weiß ausschließlich, was der SHC ihr sagt. Daraus folgen fünf Klassen von Ereignissen, die sie **prinzipiell** nicht melden kann — nicht aus Nachlässigkeit, sondern aus der Architektur heraus:

| # | Blindstelle | Warum die App das nicht kann | Was wir sehen |
|---|---|---|---|
| 1 | **Nicht ausgeliefertes Ereignis** | Man kann nicht über etwas benachrichtigen, von dem man nicht weiß, dass es passiert ist. Für die App existiert das Ereignis schlicht nicht. | Zigbee-52-B-Anker ohne 8444-Auslieferung |
| 2 | **Erfundenes Ereignis** | Die App hat keine Möglichkeit, die Herkunft einer Meldung zu prüfen. Sie zeigt sie als echt an. | 8444-Signatur ohne Funkanker |
| 3 | **Replay-Versuch** | Selbst wenn der SHC den Frame intern verwirft, ist ein verworfener Frame für den Nutzer Stille. | Frame Counter läuft rückwärts |
| 4 | **Funkstörung im Entstehen** | Die App zeigt allenfalls nach langem Timeout „Gerät nicht erreichbar" und kann Batterieende, Reichweitenproblem und aktive Störung nicht unterscheiden. | steigende `zb_retransmission_*`, `zb_bad_fcs_count`, veränderte Poll-Muster |
| 5 | **Die eigene Blindheit** | Die App hat kein Konzept ihrer eigenen Abdeckung. Sie kann nie sagen „ich könnte gerade etwas verpassen". | DEGRADED-Zustand aus unserer Capture-Qualität |

Blindstelle 1 ist die fundamentale: **Abwesenheit einer Meldung ist von einem funktionierenden System nicht unterscheidbar.** Genau hier setzt ein unabhängiger Zeuge an, und nur ein solcher kann das leisten.

Blindstelle 5 ist die, die das System ehrlich macht — und die kein Herstellersystem je liefern wird.

### Zwei Ausgaben, beide rein meldend

**A — Meldung in Echtzeit (quasi-live).** Ereignisse der Klassen 1–4 werden gemeldet, sobald sie reif sind. Wichtig: **über einen vom SHC unabhängigen Weg.** Ginge die Meldung durch die Bosch-App, teilte sie deren Fehlermodus — ein kompromittierter oder gestörter SHC könnte auch die Warnung über sich selbst unterdrücken. Also eigener Kanal: lokale Anzeige, eigener Push, MQTT, Syslog, E-Mail. Technisch nebensächlich, konzeptionell zwingend.

**B — Forensisches Zweitprotokoll.** Das ist der Teil, den ich bisher unterbewertet habe und der für die Arbeit womöglich der stärkere ist.

Nach einem Einbruch ist das Bosch-Protokoll die einzige Aufzeichnung — und es ist das Protokoll **desjenigen Geräts, das manipuliert worden sein könnte**. Ein unabhängig erhobenes Zweitprotokoll ist genau das, was eine Nachuntersuchung braucht:

- Es entsteht ohne Zutun des SHC.
- Es lässt sich gegen das Herstellerprotokoll stellen.
- Divergenzen sind nachträglich auffindbar, auch wenn zur Laufzeit niemand hingesehen hat.

Dieser Anwendungsfall braucht **keine Integration, keinen Eingriff, keinen API-Zugriff** — nur Aufzeichnung. Er passt damit exakt zum passiven Charakter des Systems.

### Und hier ist die eigentliche Rolle des Event-Classifiers

Ein Zweitprotokoll aus Paketmetadaten ist für niemanden lesbar. `zigbee_frame 476, 52 B, node 0x748c, tcp_len 432` ist keine Aussage, mit der ein Bewohner, ein Gutachter oder ein Ermittler etwas anfangen kann.

**Der Classifier ist das, was den Metadatenstrom in ein lesbares Protokoll übersetzt:**

```
22:47:12   Fenster geöffnet
           rekonstruiert aus Funkmetadaten, Konfidenz 0.91
           → von der Zentrale NICHT an den Client ausgeliefert
           → in der Bosch-App erscheint dieses Ereignis nicht
```

Das ist eine forensische Aussage. Ohne Classifier bliebe nur „ein Sensorereignis wurde nicht ausgeliefert" — richtig, aber für die Bewertung fast wertlos.

Damit verschiebt sich seine Rolle gegenüber §31.4 an einer wichtigen Stelle: **er muss den ETH-Kanal nicht schlagen.** Er muss nur *unabhängig hergeleitet* sein. Seine 0,932 sind keine Konkurrenz zur deterministischen Signatur, sondern die einzige verfügbare Lesart für genau die Fälle, in denen die ETH-Seite **fehlt oder lügt** — und dort gibt es keinen Vergleichswert, den er unterbieten könnte.

Nebeneffekt: die Fehlalarmdiskussion aus §31.4 entschärft sich. Für einen *Bericht* mit ausgewiesener Konfidenz ist eine 7-%-Unsicherheit tragbar; für einen *Alarm*, der eine Handlung auslöst, wäre sie es nicht. Die Musterprüfung aus §31.4 bleibt trotzdem sinnvoll, aber sie ist nicht mehr die Voraussetzung dafür, dass das System überhaupt Sinn ergibt.

### Formulierungsvorschlag für die Arbeit

> Das System greift nicht ein und ersetzt keine Alarmanlage. Es erhebt unabhängig vom Herstellersystem ein zweites Ereignisprotokoll und meldet genau jene Vorfälle, die ein Smart-Home-System seinem Nutzer strukturell nicht berichten kann — insbesondere Ereignisse, die physisch stattfanden, aber nie ausgeliefert wurden, und Meldungen ohne physikalische Ursache. Der auf verschlüsselten Funkmetadaten trainierte Ereignisklassifikator übersetzt dabei die beobachteten Metadaten in ein semantisch lesbares Protokoll und macht die Meldungen damit für Nutzer und Nachuntersuchung verwertbar.

**Offener Punkt 89** — §31.6 in allen Ableitungen ersetzen: keine Kopplung an Automatisierungen, kein Eingriff. Ausgabe ist Meldung plus Zweitprotokoll.

**Offener Punkt 90** — Meldeweg muss unabhängig vom SHC sein; im Text explizit begründen (geteilter Fehlermodus).

**Offener Punkt 91** — Format des forensischen Zweitprotokolls festlegen: je Ereignis Zeit, rekonstruierte Klasse, Konfidenz, Auslieferungsstatus, Kanalqualität. `ids_replay_v1.py` schreibt bereits fast alle Felder — es fehlt im Wesentlichen eine lesbare Aufbereitung.

---

# §32 — Stand der Modellevaluierung: was entschieden ist und was nicht

## 32.1 Es gibt noch keine Feature-Set-Entscheidung

Wichtig festzuhalten, damit sie nicht versehentlich als getroffen behandelt wird: **eine Auswahl ist nirgends dokumentiert.** `IDS_Pipeline_Ablauf_updated39.md` Zeile 2280 sagt selbst „Danach Entscheidung, welche Feature-Sets als Hauptmodelle weitergeführt" — also ausdrücklich offen.

Dass das MVP-Modell auf `eth_ablated` läuft, ist **keine** Auswahl: das ist der Default von `train_event_model_v1.py`, und die Metadatendatei sagt explizit `status: "MVP / preliminary; not final thesis model selection"`.

## 32.2 Was dagegen entschieden ist: Random Forest

Über alle sechs Feature-Sets hinweg gewinnt der Random Forest deutlich und konsistent. Gepoolte LORO-Accuracy, 5 Runs, 119 Events:

| Feature-Set | Dummy | LogReg | SVM-RBF | **RF** |
|---|---|---|---|---|
| `eth_signature_baseline` | 0,286 | 0,790 | 1,000 | **1,000** |
| `crosslayer_with_event_dt` | 0,291 | 0,786 | 0,786 | **0,957** |
| `zigbee` | 0,291 | 0,735 | 0,812 | **0,932** |
| `eth_ablated` (ABL-11) | 0,286 | 0,773 | 0,714 | **0,916** |
| `eth_ablated` (voll) | 0,286 | 0,723 | 0,706 | **0,874** |
| `crosslayer_no_event_dt` | 0,286 | 0,773 | 0,773 | **0,866** |
| `zigbee_no_event_dt` | 0,286 | 0,748 | 0,798 | **0,815** |

Der Abstand RF zu LogReg/SVM ist in jedem Set groß (0,10–0,20). Diese Entscheidung ist datengestützt und kann so in die Arbeit — mit dem Hinweis, dass kein Tuning stattfand, die Wahl also nicht auf optimierten Hyperparametern beruht.

## 32.3 Der Befund, den die Accuracy verdeckt

Per-Klassen-Recall, RF, gepoolt über alle LORO-Folds:

| Feature-Set | Fenster_Auf | Fenster_Zu | Ersch_An | Ersch_Aus |
|---|---|---|---|---|
| `crosslayer_with_event_dt` | 0,92 | 0,92 | 1,00 | 0,97 |
| `zigbee` | 0,88 | 0,83 | 1,00 | 0,97 |
| `eth_ablated` (ABL-11) | 0,76 | 0,88 | 1,00 | 0,97 |
| `eth_ablated` (voll) | 0,68 | 0,76 | 1,00 | 0,97 |
| `crosslayer_no_event_dt` | 0,68 | 0,72 | 1,00 | 0,97 |
| `zigbee_no_event_dt` | 0,72 | **0,44** | 1,00 | 0,97 |

**Die Erschütterungsklassen sind praktisch gelöst — in jedem Feature-Set.** 1,00 und 0,97 durchgehend. Das ist plausibel: `Erschuetterung_An` folgt einem Trigger, `Erschuetterung_Aus` ist der Auto-Restore nach 30,01 s. Beide haben eine eigene zeitliche Struktur.

**Die gesamte Schwierigkeit liegt bei `Fenster_Auf` gegen `Fenster_Zu`.** Öffnen und Schließen erzeugen dieselbe Menge Funkverkehr; unterscheidbar sind sie nur über den Zustandskontext und die Erschütterungslatenz (1,55–2,12 s nach Auf, 2,25–2,47 s nach Zu, §7).

Das sollte in der Arbeit so gesagt werden: die Aufgabe zerfällt in einen trivialen und einen schweren Teil, und alle Feature-Set-Unterschiede spielen sich im schweren Teil ab. Eine Gesamt-Accuracy verdeckt das.

## 32.4 Konsequenz für §31.4 — Korrektur

`zigbee_no_event_dt` erreicht bei `Fenster_Zu` einen Recall von **0,44**. Zwischen den beiden Fensterklassen ist das schlechter als Raten.

Das trifft direkt meinen Vorschlag aus §31.4, den Zweitmeinungs-Classifier auf `zigbee_no_event_dt` zu trainieren. **Das funktioniert so nicht.** Ein unabhängiger Kanal, der Öffnen und Schließen nicht trennen kann, kann einen ETH-Widerspruch bei genau diesen beiden Klassen nicht bezeugen — und das ist der sicherheitsrelevante Fall.

Zwei Auswege, beide mit Preis:

- **`zigbee` statt `zigbee_no_event_dt`** (0,88 / 0,83). Deutlich brauchbarer, holt aber die `dt`-Merkmale zurück — und die kodieren die Ereignisabstände, die im Testbed durch das Messprotokoll gesetzt sind. In einem realen Haushalt sind Abstände beliebig. Ob das überträgt, ist unbelegt.
- **Rolle einschränken.** Der Zweitkanal bezeugt zuverlässig, *dass* ein Kontaktereignis stattfand (52-B-Anker, deterministisch), und trennt An/Aus der Erschütterung sicher. Nur die Richtung Auf/Zu bleibt unsicher. Für die Blindstellen 1 und 2 aus §31.9 — nicht ausgeliefertes und erfundenes Ereignis — reicht das vollständig aus, denn dort geht es um **Existenz**, nicht um Richtung.

Der zweite Weg ist der ehrlichere und deckt trotzdem den wichtigsten Anwendungsfall ab. Für die Arbeit würde ich ihn nehmen und die Auf/Zu-Unsicherheit offen benennen.

## 32.5 Vorschlag für die Auswahl

Nicht ein Set wählen, sondern **die Vergleichstabelle ist das Ergebnis** — und drei Sets bekommen eine benannte Rolle:

| Rolle | Set | Zahl | Aussage |
|---|---|---|---|
| Analytische Obergrenze / Leck-Nachweis | `eth_signature_baseline` | 1,000 | Die Antwortlänge ist eine Bijektion zur Meldung. Kein Lernen nötig. |
| Bestes gelerntes Modell | `crosslayer_with_event_dt` | 0,957 | Obergrenze dessen, was ML aus beiden Ebenen holt |
| Konservative Hauptaussage | `eth_ablated` (ABL-11) | 0,916 | Ohne Signatur, ohne dt, ohne eth0-Hintergrund — die am wenigsten angreifbare Zahl |

`eth_ablated` (ABL-11) als Hauptaussage hat drei Vorteile: keine direkte Signatur, keine Messprotokoll-Abhängigkeit über `dt`, keine WAN-kontaminierten Fenstermerkmale. Und sie ist mit 14 effektiven Merkmalen erreicht (§28.9a). Das ist die Zahl, die eine kritische Prüfung übersteht.

Dass sie mit 0,916 **über** `crosslayer_no_event_dt` (0,866) und `zigbee` ohne dt (0,815) liegt, ist zusätzlich ein Argument: das saubere ETH-Set ist nicht das schwächste, sondern nach der Bereinigung das zweitstärkste.

**Offener Punkt 92** — Feature-Set-Rollen wie in 32.5 festlegen und in `IDS_Pipeline_Ablauf` dokumentieren; Zeile 2280 dort als erledigt markieren.

**Offener Punkt 93** — §31.4 korrigieren: Zweitkanal bezeugt Existenz und Erschütterungsklassen, nicht zuverlässig die Fensterrichtung. Ursache: `Fenster_Zu`-Recall 0,44 in `zigbee_no_event_dt`.

**Offener Punkt 94** — In der Arbeit die Zerlegung in „triviale" (Erschütterung, ~1,0) und „schwere" Teilaufgabe (Auf/Zu) explizit machen; Gesamt-Accuracy allein ist irreführend.

---

## §33 — Cooldown / Hardwaresperre der Sensoren: was belegt ist und was nicht

Quelle für die Sollwerte ist `capture_event_final_v10.sh`, Funktion `parse_id()` — dort werden Abstand und Sperre aus der Event-ID abgeleitet.

| Config | Ereignis | Sensor | Trial-Abstand | HW-Sperre laut Skript |
|---|---|---|---|---|
| `E-W-*` | Fenster Magnet (open+close) | `0x748c` | ≥ 90 s | **keine** |
| `E-S-*` | Erschütterung | `0x748c` | ≥ 60 s | **~30 s Cooldown** |
| `E-M-*` | Bewegung | `0x7995` | ≥ 220 s | **~180 s** |
| `E-COMBI` | Fenster + Bewegung | beide | ≥ 220 s | ~180 s |

### Was davon gemessen ist

**Erschütterung, ~30 s — gemessen und sehr stabil.** Der Auto-Restore liegt bei **30,01 s** auf der Zigbee-Uhr; `attach_ground_truth_v11.py` verwendet ihn mit ±1,0 s Toleranz und löst damit den Kontext zuverlässig auf. Nach `Fenster_Zu` liegt der Restore stattdessen bei ~32,40 s (Short-Hold-Fall). Aus dieser Sperre folgt auch die Regimeregel (6 statt 4 Meldungen ab Hold > ~30,0 ± 0,7 s, §7).

**Fenstermagnet, keine Sperre — konsistent mit den Daten.** Jede Zustandsänderung wird gemeldet; in den E-W-Runs gibt es keinen Fall, in dem ein Kontaktwechsel unterdrückt worden wäre. Der `ABSTAND=90` ist reiner Versuchsplan, keine Gerätebeschränkung.

### Was nicht gemessen ist

**Die ~180 s beim Bewegungsmelder sind eine Annahme.** Sie stehen im Capture-Skript, sind aber in keiner der MD-Dateien belegt — und aus den vorhandenen Runs **nicht überprüfbar**, weil das Protokoll sie bewusst umgeht: Trial-Abstand ≥ 220 s plus die ausdrückliche Anweisung „Zwischen den Trials NICHT ins Sichtfeld! Jede Bewegung im Erfassungsbereich verlängert die Sperre."

Gemessene `LatestMotion`-Abstände aus den Long-Poll-Logs:

| Run | Abstände [s] | Gap-Plan |
|---|---|---|
| E-M-B run01 | 223,9 / 224,0 / 223,0 / 223,6 | 220 ×4 |
| E-M-B run02 | 225,9 / 225,6 / 226,9 / 230,8 | 220 ×4 |
| E-M-B run03 | 224,4 / 258,7 / 278,7 / 235,6 | 220 / 250 / 280 / 230 |
| E-M-B run04 | 275,0 / 225,3 / 249,8 / 293,6 | 270 / 225 / 245 / 290 |
| E-M-D run01 | 231,3 / 222,2 / 227,2 / 225,8 | 220 ×4 |
| E-COMBI run01 | 298,2 / 251,1 / 231,3 | — |

Die Gap-Pläne wurden sauber eingehalten (Abweichung durchweg wenige Sekunden nach oben, was der manuellen Auslösung entspricht). Das ist gute QC-Evidenz für die Reproduzierbarkeit — sagt aber über die Sperrzeit nichts aus, weil nie innerhalb der Sperre ausgelöst wurde.

### Neuer Befund: der Bewegungsmelder hat gar keine Restore-Meldung

Über alle sechs Runs mit Bewegung (E-M-B run01–04, E-M-D run01, E-COMBI run01) erscheint im Long-Poll **ausschließlich** `LatestMotion` — genau eine Meldung je Trial, nie eine Gegenmeldung:

```
LatestMotion  {"latestMotionDetected": "2026-08-16T17:20:55.483404Z", ...}
```

Es gibt kein „Bewegung vorbei". Der Dienst meldet nur den Zeitstempel der letzten erkannten Bewegung. Zum Vergleich E-COMBI run01 mit 4 Trials: `ShutterContact` 8×, `VibrationSensor` 8× (je 2 pro Trial), `LatestMotion` 4× (je 1 pro Trial).

**Konsequenz für `attach_ground_truth_v11.py`:** dort sind `Bewegung_An` und `Bewegung_Aus` als unterstützte Meldungsklassen gelistet, und es existieren die Konstanten `MOTION_RESTORE_MIN_S = 2.5` / `MOTION_RESTORE_MAX_S = 5.5` für einen Restore-Fallback. In den vorliegenden Daten gibt es diese Gegenmeldung nicht. Der Pfad ist also für eine Meldungsklasse gebaut, die der Sensor nicht erzeugt.

Das ist kein akuter Fehler — Motion ist noch nicht durch die Pipeline gelaufen —, aber es muss geklärt sein, **bevor** die E-M-Runs ausgewertet werden. Sonst produziert die Kontextauflösung Erwartungen, die nie erfüllt werden.

Strukturell heißt das: Bewegung ist **einklassig**. Fenster und Erschütterung liefern jeweils ein Paar (Auf/Zu, An/Aus), Bewegung nur ein einzelnes Ereignis. Für den Event-Classifier ändert das die Aufgabenstellung — es kommt keine fünfte und sechste Klasse dazu, sondern nur eine fünfte.

### Vorschlag: die 180 s einmal messen

Ein eigener Run würde die Annahme in eine Messung verwandeln, und er ist billig: bewusst in absteigenden Abständen auslösen (z. B. 210 / 180 / 150 / 120 / 90 / 60 / 30 s nach der jeweils vorherigen Auslösung) und protokollieren, welche Auslösung eine `LatestMotion`-Meldung erzeugt und welche nicht. Die Sperre ist dann der Übergangspunkt.

Wichtig dabei: laut Skriptwarnung ist die Sperre **retriggerbar** — jede Bewegung im Sichtfeld verlängert sie. Der Versuch muss also mit sauberem Fernbleiben zwischen den Auslösungen gefahren werden, sonst misst man die Retrigger-Kette statt der Sperre.

**Offener Punkt 95** — `Bewegung_Aus` und `MOTION_RESTORE_*` in `attach_ground_truth` klären, bevor E-M-Runs verarbeitet werden: der Sensor liefert keine Restore-Meldung.

**Offener Punkt 96** — Die ~180 s HW-Sperre des Bewegungsmelders sind unbelegt. Entweder mit einem dedizierten Run messen oder in der Arbeit ausdrücklich als Annahme aus dem Versuchsprotokoll kennzeichnen.

**Offener Punkt 97** — Bewegung ist einklassig (nur `LatestMotion`, kein Paar). Klassenzahl und Klassenbalance der späteren Modelle entsprechend planen.

---

# §34 — Bewertung des Gap-/Hold-Versuchsplans (Mappe1.xlsx, 30.08.2026)

## 34.1 Präzisierung der Sensorik (von selina bestätigt)

- **Bewegungsmelder `0x7995`:** 180 s Hardwaresperre.
- **Erschütterungskontakt `0x748c`:** nach Auslösung 30 s bis zum Reset. **Retriggerbar** — wird innerhalb der 30 s erneut erschüttert, startet der Timer von vorn.

Das Retriggern erklärt eine bisher nur empirisch bekannte Konstante: `DEFAULT_CLOSE_RESTORE_EXPECTED_S = 32.40`. Bei kurzem Hold erschüttert das Schließen den Kontakt erneut, der Timer startet neu, und der Restore liegt dann bei 30,01 s **nach dem Schließ-Ruck** — also 30,01 + δ_zu ≈ 30,01 + 2,35 ≈ 32,36 s nach `Fenster_Zu`. Das deckt sich mit den gemessenen 32,40 s. Die Regimeregel aus §7 ist damit nicht nur empirisch, sondern mechanistisch begründet.

## 34.2 Was am Plan gut ist

**Lateinisches Quadrat bei den Fenster-Holds.** Die Menge {5, 15, 28, 40, 120} taucht in jedem Run auf, aber zyklisch rotiert:

| Run | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| E-W-B run01 | 5 | 15 | 28 | 40 | 120 |
| E-W-B run02 | 15 | 28 | 40 | 120 | 5 |
| E-W-B run03 | 28 | 40 | 120 | 5 | 15 |
| E-W-B run04 | 40 | 120 | 5 | 15 | 28 |
| E-W-D run01 | 120 | 5 | 15 | 28 | 40 |

Fünf Runs, fünf Rotationen — jede Hold-Zeit kommt an jeder Trial-Position genau einmal vor. Damit ist **Hold-Zeit von Position-im-Run entkoppelt**. Das ist sauberes Versuchsdesign und sollte in der Arbeit als solches benannt werden.

**Bewusste Replikate über Konfigurationen.** `E-W-A run01 = E-W-B run02` und `E-W-C run01 = E-W-D run02` (identische Hold- und Gap-Folgen). Damit lässt sich der Config-Effekt vom Timing-Effekt trennen — genau das, was der Ablations-Client-Vergleich braucht. Dasselbe Muster bei Shock (`E-S-D run02 = B run02`) und Motion (`E-M-D run02 = B run03`).

**Fixe Referenz plus variable Runs.** Bei Shock und Motion gibt es jeweils Runs mit konstantem Gap (60/60/60/60 bzw. 220×4) neben variablen. Das trennt „macht Variabilität einen Unterschied" von „macht die Config einen Unterschied".

**COMBI 10 s vs. 40 s** liegt bewusst beidseits des 30-s-Restores. Richtig gewählt.

**Gap-Spannen sind vernünftig gegenüber den Sperren:**

| Ereignis | Sperre | min. Gap | Marge |
|---|---|---|---|
| Fenster | keine (Magnet), 30 s (Shock) | 90 s | ~57 s nach dem Close-Restore |
| Erschütterung | 30 s | 60 s | 30 s |
| Bewegung | 180 s | 220 s | 40 s |

Empirisch bestätigt: alle sechs Motion-Runs liefern exakt 5 von 5 `LatestMotion`-Meldungen. 220 s reichen also tatsächlich.

## 34.3 Der eine Problemwert: Hold = 28 s

Die Regimegrenze liegt bei ≈ 30,01 + (δ_auf − δ_zu) ≈ **29,5–30,0 s** Ereignis-Hold. Ein nominaler Hold von 28 s hat damit rechnerisch nur **1,5–2 s Marge**.

Das ist zu wenig für einen manuell ausgeführten Hold. In den tatsächlichen Aufnahmen war die realisierte Marge stellenweise nur **0,2–0,6 s** — der Ist-Hold weicht vom Soll-Hold ab, und diese Abweichung frisst die Marge auf. Genau daran ist meine ursprüngliche Regimeregel gescheitert (§7).

Sichtbar wird das in den Ereigniszahlen. Der Plan sagt pro Fenster-Run: 3 Trials × 4 Meldungen + 2 Trials × 6 Meldungen = **24**. Beobachtet:

| Run | erwartet | beobachtet |
|---|---|---|
| E-W-B run01 | 24 | 22 |
| E-W-B run02 | 24 | 26 |
| E-W-B run03 | 24 | 24 |
| E-W-D run01 | 24 | 23 |
| E-W-D run02 | 24 | 24 |

Die Streuung 22–26 hat mehrere Ursachen (bei D01 kommt die bekannte Capture-Lücke dazu), aber der 28-s-Hold ist der einzige geplante Wert, der von sich aus in beide Regime kippen kann. **Das nominale „28 s" ist damit keine stabile Versuchsbedingung.**

Zwei Möglichkeiten:

- **28 → 25 s ändern.** Dann liegt der Wert sicher im 4-Meldungs-Regime, und alle fünf Holds sind eindeutig zugeordnet. Empfohlen, wenn der Plan reproduzierbare Bedingungen liefern soll.
- **28 s behalten**, aber die Auswertung konsequent über den **Ist-Hold** statt den Soll-Hold führen. Das Capture-Skript protokolliert beides. Dann ist der Grenzfall sogar wertvoll — er ist die Evidenz für die Regimeregel.

Was nicht geht: 28 s behalten und nach Soll-Hold auswerten.

## 34.4 Der methodisch wichtigere Punkt: diskrete statt kontinuierliche Zeiten

Alle Hold-Werte stammen aus derselben Fünfermenge {5, 15, 28, 40, 120}, alle Gaps aus einem Fünfer-Raster (90, 95, 100, …, 150). Über alle Runs hinweg sieht das Modell also **fünf diskrete Hold-Werte**, nicht eine Verteilung.

Das trifft genau die Merkmale, die wir als kritisch identifiziert haben: `zb_dt_to_prev_52B_s` und `zb_dt_to_next_52B_s` kodieren Hold und Gap direkt. Der Leistungsunterschied `zigbee` 0,932 gegenüber `zigbee_no_event_dt` 0,815 zeigt, wie viel das Modell daraus zieht — und mit fünf wiederkehrenden Werten kann ein Baumverfahren darauf ein Vokabular lernen („dt ≈ 5 oder 15 oder 28 oder 40 oder 120"). In einem realen Haushalt sind Hold-Zeiten beliebig; ein so gelerntes Vokabular überträgt nicht.

**Empfehlung für die kommenden Aufnahmen:** Hold-Zeiten aus einem kontinuierlichen Bereich ziehen statt aus einer festen Menge, z. B. gleichverteilt 5–120 s, auf Sekunden gerundet, protokolliert. Dasselbe für die Gaps innerhalb der zulässigen Spanne.

Kompromiss, falls das lateinische Quadrat erhalten bleiben soll: **zwei Ankerwerte fixieren** (einer klar unter, einer klar über dem 30-s-Restore — analog zu COMBI 10/40), die übrigen drei Trials je Run zufällig ziehen. Damit bleibt die Evidenz für die Regimeregel erhalten, und die dt-Merkmale bekommen trotzdem eine Verteilung statt eines Vokabulars.

Das ist der Punkt, der die Übertragbarkeit der Ergebnisse am stärksten verbessert — mehr als jede weitere Permutation.

## 34.5 Kleinere Anmerkungen

**Unbalancierte Run-Zahl B gegen D.** Geplant sind 4 Runs für jede B-Konfiguration, aber nur 2 für D. Für LORO ist das unproblematisch, für den geplanten B-gegen-D-Konfound-Vergleich (Punkt 55) wäre gleiche Anzahl sauberer. Falls die Zeit reicht: D auf 3–4 Runs bringen.

**Motion-Marge ist dünn.** 220 s gegen eine **retriggerbare** 180-s-Sperre sind 40 s Puffer. Empirisch hat es in allen sechs Runs funktioniert, aber eine kurze unabsichtliche Bewegung im Sichtfeld genügt, um einen Trial still zu verlieren. Für die restlichen Runs würde ich bei 220 s bleiben (Konsistenz mit dem Bestand) und stattdessen die Disziplin beim Fernbleiben protokollieren — die Warnung steht ohnehin im Skript.

**Shock-Gap 60 s** ist gegenüber der retriggerbaren 30-s-Sperre komfortabel. Kein Handlungsbedarf.

**Bei Motion keine Hold-Zeit** — korrekt, denn der Sensor liefert nur `LatestMotion` ohne Gegenmeldung (§33). Der Plan bildet das richtig ab.

## 34.6 Gesamturteil

Der Plan ist **gut durchdacht und in der Struktur besser als das, was man in vergleichbaren Arbeiten sieht**: lateinisches Quadrat, bewusste Replikate über Konfigurationen, fixe Referenz neben variablen Runs, und die COMBI-Holds beidseits des Restores. Die Zeiten stimmen jeweils gegen die Sensorsperren.

Zwei Änderungen würde ich vornehmen, bevor die restlichen Runs aufgenommen werden:

1. **28 s → 25 s** (oder konsequent nach Ist-Hold auswerten).
2. **Hold- und Gap-Zeiten kontinuierlich ziehen** statt aus einer festen Fünfermenge, mit zwei fixen Ankerwerten für die Regimeregel.

Alles andere kann so bleiben.

**Offener Punkt 98** — Hold 28 s klären: entweder auf 25 s ändern oder Auswertung verbindlich auf Ist-Hold umstellen.

**Offener Punkt 99** — Hold-/Gap-Zeiten der kommenden Runs kontinuierlich ziehen, um das dt-Vokabular aufzubrechen; zwei Ankerwerte beibehalten.

**Offener Punkt 100** — Falls Zeit: E-W-D / E-S-D / E-M-D von 2 auf 3–4 Runs erhöhen, damit der B-gegen-D-Vergleich balanciert ist.

---

# §35 — Bewertung des Aufnahmeplans mit GEN-Runs (30.08.2026)

## 35.1 Das GEN-Konzept ist richtig — und besser als mein Vorschlag aus §34.4

Ich hatte empfohlen, die Hold-/Gap-Zeiten künftig kontinuierlich zu ziehen. Selinas Lösung ist sauberer: **das bestehende kontrollierte Raster bleibt unangetastet**, und die Generalisierungsfrage wird in einen eigenen, klar abgegrenzten Holdout ausgelagert.

Drei Eigenschaften machen das methodisch stark:

- Der bestehende Datensatz bleibt vergleichbar; nichts wird nachträglich entwertet.
- Die GEN-Runs werden aufgenommen, aber **erst nach dem Einfrieren von Pipeline, Features und Modell ausgewertet** — und ausdrücklich nicht zur Featureauswahl verwendet. Das ist ein echter, unkontaminierter Holdout.
- Die Frage „hat das Modell nur mein Zeitraster gelernt" wird damit **beantwortbar** statt nur diskutierbar.

§34.4 gilt damit als erledigt. Punkt 99 wird durch das GEN-Konzept ersetzt.

## 35.2 Die Hold-Zeiten der GEN-Runs funktionieren

Abstand der GEN-Holds zum Trainingsraster {5, 15, 28, 40, 120}:

| GEN-Hold | nächster Trainingswert | Abstand |
|---|---|---|
| 9 | 5 | 4 |
| 11 | 15 | 4 |
| 18 | 15 | 3 |
| 19 | 15 | 4 |
| 26 | 28 | 2 |
| 32 | 28 | 4 |
| 54 | 40 | 14 |
| 67 | 40 | 27 |
| 93 | 120 | 27 |
| 108 | 120 | 12 |

Gut gestreut, keiner trifft einen Trainingswert. Die Regimebalance stimmt auch: fünf Werte unter, fünf über der 30-s-Grenze.

## 35.3 Problem 1: zwei GEN-Holds liegen an der Regimegrenze

Die Grenze liegt bei ≈ 29,5–30,0 s Ereignis-Hold.

| GEN-Hold | Regime | Marge |
|---|---|---|
| 26 s | unter | 3,75 s |
| **32 s** | über | **2,25 s** |

Zur Erinnerung: der nominale 28-s-Hold der Standardruns hat in der Realisierung nur **0,2–0,6 s** Marge übrig gelassen, weil der Ist-Hold vom Soll abweicht. 2,25 s nominal sind damit nicht sicher.

In einem **Holdout** ist ein kippender Grenzfall besonders schädlich: kippt das Regime, lässt sich hinterher nicht mehr unterscheiden, ob das Modell an der ungesehenen Zeit gescheitert ist oder ob schlicht eine andere Meldungszahl auftrat als die Ground Truth erwartet hat. Genau diese Ambiguität will man im Generalisierungstest nicht.

**Empfehlung:** 32 → **36 s**, 26 → **22 s**. Beide bleiben weit vom Trainingsraster entfernt (36 zu 40 = 4; 22 zu 28 = 6 bzw. zu 15 = 7) und liegen dann eindeutig in ihrem Regime.

## 35.4 Problem 2: die GEN-Gaps testen nichts

Das ist der gewichtigere Punkt. Die Trainingsraster für Gaps sind **5-Sekunden-Raster**, und die GEN-Werte liegen sämtlich dazwischen:

**Fenster-Gaps** (Raster 90–150 in 5er-Schritten):

| GEN | 117 | 142 | 96 | 128 | 134 | 101 | 147 | 112 |
|---|---|---|---|---|---|---|---|---|
| Abstand zum Raster | 2 | 2 | 1 | 2 | 1 | 1 | 2 | 2 |

**Shock-Gaps** (Raster 60–110): 67→2, 93→3, 74→1, 116→6.
**Motion-Gaps** (Raster 220–290): 237→7, 269→1, 226→1, 287→3.

Der manuelle Auslösejitter liegt darüber: bei Motion wurden geplante 220 s als 223,9 / 224,0 / 223,0 / 225,9 s realisiert, also **+3 bis +6 s**. Ein geplanter GEN-Gap von 226 s realisiert sich damit im Bereich, in dem auch der Trainingswert 230 s landet. Er ist vom Trainingsraster **nicht unterscheidbar**.

Das ist keine schlechte Wahl der Werte, sondern strukturell: bei einem 5-s-Raster über einem geschlossenen Intervall ist jeder Zwischenwert höchstens 2,5 s von einem Trainingswert entfernt — immer innerhalb des Jitters.

**Konsequenz: die GEN-Runs testen derzeit nur die Hold-Generalisierung, nicht die Gap-Generalisierung.**

**Lösung:** GEN-Gaps **außerhalb** des trainierten Bereichs wählen. Die Sensorsperren geben den Spielraum vor:

| Ereignis | trainiert | untere Schranke | Vorschlag GEN |
|---|---|---|---|
| Fenster | 90–150 | ~40 s (Close-Restore bei +32,4 s) | **72 / 78 / 168 / 185** |
| Shock | 60–110 | ~45 s (30 s retriggerbar + Puffer) | **45 / 50 / 130 / 155** |
| Motion | 220–290 | ~205 s (180 s retriggerbar + Puffer) | **205 / 310 / 335 / 360** |

Damit wird aus einem Interpolationstest ein echter Test auf ungesehene Zeitbereiche. Bei Motion würde ich die 205 s nur nehmen, wenn das Fernbleiben zwischen den Trials sicher ist — sonst alle vier Werte nach oben legen (**305 / 325 / 345 / 365**), was den Run auf ~24 min verlängert.

Falls die GEN-Gaps aus Zeitgründen bleiben wie geplant: dann in der Arbeit **präzise formulieren**, dass die GEN-Runs die Generalisierung auf ungesehene **Hold-Zeiten** prüfen, nicht auf ungesehene Gaps.

## 35.5 Zur Reihenfolge

Die Reihenfolge ist richtig. Zwei Anmerkungen:

**Die drei „jetzt"-Runs sind bestätigt fehlend.** Auf der Platte liegen E-S-B nur run01, E-S-D nur run01, E-M-D nur run01. E-S-B2 / E-S-D2 / E-M-D2 sind also tatsächlich neu, und die geplanten Zeiten stimmen mit dem Sheet überein (60/80/70/100 bzw. 220/250/280/230 = E-M-B run03). ✓

**Der §33-Befund gehört als Eingabe in die Pipeline-Überarbeitung.** Die geplante „gemeinsame Window/Shock/Motion-Segmentierung" muss berücksichtigen, dass Bewegung **einklassig** ist — nur `LatestMotion`, keine Gegenmeldung. `Bewegung_Aus` und `MOTION_RESTORE_MIN_S/MAX_S` in `attach_ground_truth` sind für eine Meldungsklasse gebaut, die der Sensor nicht erzeugt (Punkt 95).

## 35.6 Auflösung von Punkt 98 (der 28-s-Hold)

Ich hatte vorgeschlagen, 28 → 25 zu ändern. **Das geht nicht**, und der Plan zeigt warum: `E-W-A run01 = E-W-B run02` und `E-W-C run01 = E-W-D run02` sind absichtlich identische Replikate für den Config-Vergleich. Würde man 28 in A/C ändern, wäre die Paarung zerstört.

**Also: 28 s beibehalten und die Auswertung verbindlich über den Ist-Hold führen.** Das Capture-Skript protokolliert Soll und Ist bereits. Der Grenzfall wird damit von einem Problem zu einer Datenquelle für die Regimeregel. Punkt 98 ist so entschieden.

## 35.7 Vorhandene Aufnahmen, die im Plan als fehlend geführt werden

Auf der Platte existieren bereits:

- `E-W-C/run01`
- `E-M-C/run01`

Beide stehen im Plan unter „noch fehlend" bzw. im Sheet unter „neu aufnehmen". Vermutlich sollen sie bewusst ersetzt werden, weil sie älter sind als das aktuelle Capture-Skript. Falls ja: **die alten Aufnahmen vorher wegarchivieren, nicht überschreiben** — die v9-Episode (§21/§23/§24 nicht mehr nachvollziehbar) war genau dieser Fehler.

Außerdem beim Durchsehen aufgefallen:

- `dataset/events/E-M-A/E-M-A/` — verschachtelter Ordner, sieht nach einem Pfadfehler beim Aufnehmen aus.
- `dataset/events/E-W-B/run04.zip` neben `run04/` — Restbestand.

**Offener Punkt 101** — GEN-Holds 32 → 36 s und 26 → 22 s, damit im Holdout kein Regime-Grenzfall liegt.

**Offener Punkt 102** — GEN-Gaps außerhalb der trainierten Bereiche wählen; die aktuellen liegen alle innerhalb des Auslösejitters am 5-s-Trainingsraster und testen daher nichts. Alternativ den Anspruch im Text auf Hold-Generalisierung beschränken.

**Offener Punkt 103** — Vor Neuaufnahme von `E-W-C run01` und `E-M-C run01` die vorhandenen Aufnahmen archivieren.

**Offener Punkt 104** — `E-M-A/E-M-A/` (verschachtelt) und `E-W-B/run04.zip` aufräumen.

**Punkt 98 entschieden** (28 s bleibt, Auswertung über Ist-Hold). **Punkt 99 ersetzt** durch das GEN-Konzept.

---

## §35.8 — Finaler GEN-Plan (30.08.2026) und Rücknahme zweier meiner Formulierungen

### Zwei Korrekturen an mir

**1. „Die GEN-Gaps testen nichts" war zu stark.** Sie testen Interpolation auf ungesehene Zwischenwerte innerhalb des beobachteten Bereichs. Das ist eine legitime, wenn auch schwächere Frage. Korrekt ist nur: wegen des Auslösejitters ist **nicht garantiert**, dass der realisierte GEN-Wert außerhalb der realisierten Trainingsverteilung liegt. Formulierung zurückgenommen.

**2. Mein Vorschlag 45/50 s (Shock) und 205 s (Motion) war methodisch falsch.** Beide hätten für den Generalisierungstest gleichzeitig eine **neue physikalische Randbedingung** eingeführt — engere Cooldown-Marge als in allen Trainingsruns. Wäre dann etwas schiefgegangen, ließe sich „ungesehene Zeit" nicht mehr von „Sensor hat sich anders verhalten" trennen. Selinas Regel ist richtig: bei Shock und Motion **nur nach oben** extrapolieren, wo die Sperren strukturell unkritisch sind.

### Der finale Plan, nachgerechnet

**Holds** (Regimegrenze ≈ 29,75 s):

| Run | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| E-W-B-GEN01 | 11 | 67 | **36** | 93 | 18 |
| E-W-B-GEN02 | 54 | 9 | **22** | 108 | 19 |

Fünf unter, fünf über der Grenze. Kleinste Regimemarge jetzt 6,25 s (36 s) bzw. 7,75 s (22 s) statt vorher 2,25 s. Abstand zum Trainingsraster {5,15,28,40,120} durchweg 3–27 s. ✓

**Gaps** — Trennung vom trainierten Bereich:

| | Training | GEN | Abstand zur Bereichsgrenze |
|---|---|---|---|
| Fenster | 90–150 | 72 / 74 / 78 / 80 | 10–18 s darunter |
| | | 168 / 175 / 182 / 185 | 18–35 s darüber |
| Shock | 60–110 | 120 / 135 / 145 / 155 | 10–45 s darüber |
| Motion | 220–290 | 305 / 325 / 345 / 365 | 15–75 s darüber |

Alle Abstände liegen deutlich über dem beobachteten Auslösejitter (+3 bis +6 s). Die knappsten Fälle sind Fenster 80 s (10 s unter 90) und Shock 120 s (10 s über 110) — beide noch ausreichend. ✓

Der Fenster-Gap von 72 s ist gegen den Close-Restore bei +32,4 s unkritisch (~40 s Reserve). ✓

### Drei Ergänzungen

**a) Die Bezeichnung „Temporal OOD" trifft nur die Gaps.** Die GEN-Holds (9–108 s) liegen **innerhalb** des trainierten Hold-Bereichs 5–120 s. Sie sind ungesehene Werte, aber Interpolation. Die Gaps sind echte Extrapolation.

Sauber getrennt heißt das:

- **Holds:** ungesehene Werte innerhalb des trainierten Bereichs → *unseen-value generalization*
- **Gaps:** außerhalb des trainierten Bereichs → *temporal out-of-distribution*

Beides ist wertvoll, aber es sind zwei Aussagen. Wer die Arbeit prüft, wird genau hier nachfragen.

Optional, falls die Hold-Dimension ebenfalls extrapolieren soll: **ein Hold über 120 s**, z. B. in GEN02 `108 → 150`. Kostet 42 s Runzeit und macht die Aussage symmetrisch. Nach unten wäre 2–3 s denkbar („kurzes Aufreißen"), ist aber manuell schlecht reproduzierbar.

**b) `E-M-B-GEN01` dauert ~27 min, nicht 22–25.**

```
Gaps 305+325+345+365 = 1340 s
+ 45 s Vorlauf + 220 s Motion-Nachlauf
= 1605 s = 26,8 min
```

Die anderen drei passen in ihr Budget: GEN01 13,9 min, GEN02 13,8 min, Shock-GEN 11,0 min (deine Erhöhung auf 12–13 min ist damit richtig kalkuliert).

**c) Die Stichprobe für Shock und Motion ist dünn.** Je ein GEN-Run mit vier Gaps ergibt fünf Ereignisse. Eine einzelne Fehlklassifikation verschiebt die Quote um 20 Prozentpunkte. Beim Fenster sind es mit zwei Runs × 5 Trials immerhin 10 Holds und 8 Gaps.

Zwei Möglichkeiten: entweder je ein zweiter GEN-Run für Shock und Motion (kostet ~11 + ~27 min), oder die Ergebnisse dort **rein deskriptiv** berichten („5 von 5 korrekt") ohne Prozentangabe oder Konfidenzaussage. Beides vertretbar — nur nicht eine Quote mit Nachkommastelle aus fünf Ereignissen.

**d) Alle GEN-Runs laufen unter Config B.** Die Temporal-OOD-Aussage gilt damit für B; ob sie unter D hält, bleibt ungetestet. Als Scoping-Entscheidung in Ordnung, gehört aber in die Limitationen.

### Die Verifikation nach der Aufnahme

Der Vorschlag, nach der Aufnahme **realisierte** gegen **geplante** Zeiten zu prüfen, ist die richtige Absicherung gegen das Jitter-Problem — und sollte ein kleines Skript sein, kein Handgriff. Konkret zu prüfen:

```
für jede GEN-Zeit:  liegt der realisierte Wert außerhalb
                    [min, max] der realisierten Trainingswerte derselben Größe?
```

Die realisierten Werte stehen in `labels.csv` (manuelle Trigger) und im Long-Poll-JSONL (API-Zeitstempel). Falls ein GEN-Wert doch in die Trainingsverteilung fällt, wird er aus der OOD-Auswertung genommen und separat berichtet — nicht stillschweigend mitgezählt.

**Offener Punkt 105** — Skript für die OOD-Verifikation: realisierte GEN-Zeiten gegen die realisierte Trainingsverteilung prüfen, bevor die GEN-Runs ausgewertet werden.

**Offener Punkt 106** — Im Text zwischen *unseen-value* (Holds, Interpolation) und *temporal OOD* (Gaps, Extrapolation) trennen. Optional `108 → 150` in GEN02, damit auch die Holds extrapolieren.

**Offener Punkt 107** — Capture-Budget für `E-M-B-GEN01` auf ~27 min setzen (220 s Motion-Nachlauf einrechnen).

**Offener Punkt 108** — Entscheiden: zweiter GEN-Run für Shock und Motion, oder Ergebnisse dort rein deskriptiv berichten (n = 5).

**Punkte 101 und 102 erledigt.**

---

# §36 — Review `capture_event_final_v12_standard_gen.sh` (30.08.2026)

## 36.1 KORREKTUR zu §33: Bewegung ist NICHT einklassig

Ich hatte in §33 aus den Long-Poll-Logs geschlossen, der Bewegungsmelder liefere keine Gegenmeldung, und die Konstanten `MOTION_RESTORE_MIN_S = 2.5` / `MAX_S = 5.5` in `attach_ground_truth_v11.py` seien für eine nicht existierende Meldungsklasse gebaut. **Das war falsch.** Die Aussage galt nur für die API-Ebene.

Direkte Auswertung der Zigbee-PCAPs (eigener Parser, gegen `zigbee_event_candidates.csv` von E-W-B run01 verifiziert: 22 = 22 ✓):

| Run | 52-B-Anker von `0x7995` | Trials | Abstände innerhalb des Paares [s] |
|---|---|---|---|
| E-M-B run01 | 9 | 5 | 3,87 / 3,79 / 3,88 / 3,85 / 3,77 |
| E-M-B run02 | 10 | 5 | 3,85 / 3,88 / 3,85 / 3,80 / 3,87 |
| E-M-B run03 | 10 | 5 | 3,85 / 3,85 / 3,82 / 3,84 / 3,83 |
| E-M-D run01 | 10 | 5 | 3,81 / 3,89 / 3,85 / 3,82 / 3,81 |
| E-COMBI run01 | 8 | 4 | 3,79 / 3,79 / 3,88 / 3,84 |

**Der Bewegungsmelder sendet auf der Funkebene ein Paar: Auslösung und Restore ~3,84 s später.** Über 19 beobachtete Paare liegt der Abstand zwischen 3,77 und 3,89 s — noch stabiler als der 30,01-s-Shock-Restore.

Die Bosch-API zeigt davon nur die Auslösung (`LatestMotion`). Damit gilt:

- **API-Ebene:** einklassig, eine Meldung pro Trial.
- **Zigbee-Ebene:** zweiklassig, `Bewegung_An` und `Bewegung_Aus` im Abstand ~3,84 s.

Folgen:

- `MOTION_RESTORE_MIN_S = 2.5` / `MAX_S = 5.5` klammern die 3,84 s **korrekt**. Punkt 95 ist damit gegenstandslos — die Konstanten stimmen, die Ableitung muss nur über den `derived_sequence`-Pfad laufen, weil die API kein `Bewegung_Aus` liefert.
- Punkt 97 ist falsch: Motion bringt **zwei** Klassen, nicht eine. Das Modell bekommt also sechs Klassen statt fünf.
- Der Filter `frame.len==52 && wpan.src16==0x7995` im Capture-Skript ist **empirisch bestätigt** — meine Sorge, er könnte für 0x7995 nicht gelten, war unbegründet.
- Neue Beobachtung für §7: neben dem 30,01-s-Shock-Restore gibt es einen **3,84-s-Motion-Restore**. Beides sind Geräte-Physik und werden nicht gejittert.
- **Warnung fürs ML:** ein An/Aus-Paar im festen Abstand 3,84 s ist über `zb_dt_to_prev_52B_s` / `zb_dt_to_next_52B_s` trivial trennbar. Sobald Motion im Datensatz ist, werden die dt-Sets die Motion-Klassen fast perfekt lösen — ein weiteres Argument, die `no_event_dt`-Sets als Hauptaussage zu führen.

## 36.2 Was das Skript abdeckt

Vollständig und sauber umgesetzt:

- **GEN-Trennung**: eigener Ausgabebaum `dataset/generalization/`, `PLAN_KIND=GEN`, und beim Start eine explizite Warnung „NICHT für Featureauswahl/Training verwenden".
- **Alle Pläne explizit, keine stillen Fallbacks**: fehlt ein Hold- oder Gap-Plan, bricht das Skript ab (`kein stiller 60-s-Fallback`). Genau richtig.
- **Soll/Ist-Protokollierung für alles**: `hold_plan.csv` und `gap_plan.csv` schreiben `*_planned_s` **und** `*_actual_capture_s` samt Label-Epochen — für Fenster, Shock, Motion und COMBI getrennt definiert.
- **Kein Überschreiben**: bricht ab, wenn der Run-Ordner schon PCAPs enthält.
- **Long-Poll wird besessen**, nicht nur erwartet: bricht ab, wenn schon eine 8444-Verbindung steht, startet in eigener Session, stoppt sauber im Trap.
- **Fenster-Trial-QC** mit Label-Vollständigkeit, Ankernähe (±1,5 s) und Nachlaufabdeckung, plus erzwungener 60-s-Nachlauf mit Abbruch, falls die Capture vorher endet.
- **Die 28-s-Entscheidung aus §35.6 ist umgesetzt**: keine starre 4/6-Event-Erwartung mehr bei E-W, RAW-Zahl nur deskriptiv, und der Kommentarblock verweist explizit auf `hold_actual_event_s` als maßgebliche Größe.
- Die finalen GEN-Werte aus §35.8 stehen korrekt drin: Holds `11 67 36 93 18` / `54 9 22 108 19`, Gaps `72 168 78 185` / `175 74 182 80`, Shock `120 135 145 155`, Motion `305 325 345 365`.

## 36.3 Drei konkrete Verbesserungen

**a) Zeitbudget von `E-M-B-GEN` ist zu knapp.**

```
DURATION            = 1500 + 10 = 1510 s
gescriptet          = 45 (Vorlauf) + 1340 (Gaps) = 1385 s
Reserve             = 125 s − menschliche Reaktionszeit
```

Der Motion-Prompt verlangt, durchs Sichtfeld zu gehen und zurückzukommen — realistisch 10–20 s pro Trial, also bis zu 100 s. Dann bleiben ~25 s Nachlauf nach der letzten Auslösung. Der Motion-Restore liegt bei +3,84 s, das ginge gerade noch, aber ohne Puffer.

Zum Vergleich: ein Standard-E-M-Run hat bei denselben 1510 s Reserve von 585 s.

**Empfehlung: `E-M-B-GEN) DURATION=1700` (~28 min).**

**b) Nachlaufgarantie fehlt für E-S und E-M.**

Für `E-W-*` gibt es `WINDOW_POST_ROLL=60` mit hartem Abbruch, falls die Capture vorher endet. Für Shock und Motion existiert nichts Vergleichbares — der Nachlauf ergibt sich nur aus dem `DURATION`-Überschuss.

Das ist gerade bei Shock relevant: `Erschuetterung_Aus` kommt ~30 s nach dem letzten Trigger. Bei den aktuellen Zahlen reicht die Reserve (E-S-B-GEN: 190 s), aber sie ist nicht *garantiert*.

**Empfehlung:** analog zu E-W je einen Mindest-Nachlauf einführen, z. B. `SHOCK_POST_ROLL=60` und `MOTION_POST_ROLL=30`, mit demselben Abbruchverhalten.

**c) `expected_events` für E-M ist 0 — jetzt korrigierbar.**

Im QC-Block gibt es für `E-S-*` eine nominale Erwartung `TRIALS * 2`, für `E-M-*` fällt es in den `*)`-Zweig mit `expected_events=0`. Nach 36.1 ist die Erwartung für Motion **ebenfalls `TRIALS * 2`** (Auslösung + Restore), empirisch 10/10/10 in drei Runs und 8/8 bei COMBI.

**Empfehlung:** `E-M-*)` denselben Zweig geben wie `E-S-*)`. Dann fällt ein verlorener Motion-Trial sofort in der QC auf statt erst offline.

## 36.4 Zur nicht eingebauten Anmerkung (Punkt 105)

**Das ist nicht schlimm, und es gehört auch nicht ins Capture-Skript.**

Die OOD-Verifikation vergleicht die realisierten GEN-Zeiten gegen die realisierte **Verteilung aller Trainingsruns**. Ein Capture-Skript sieht immer nur seinen eigenen Run und kann diesen Vergleich prinzipiell nicht anstellen. Es ist ein Offline-Analyseschritt.

Entscheidend ist, dass die **Daten dafür gesichert werden** — und das tut das Skript vollständig: `gap_plan.csv` und `hold_plan.csv` enthalten je Trial `planned`, `actual` und die Label-Epochen, für alle vier Ereignistypen. Es geht also nichts verloren.

Die Verifikation bleibt als kleines Skript vor der GEN-Auswertung zu schreiben (Punkt 105). Zeitlich ist das genau richtig platziert: sie wird erst gebraucht, wenn die GEN-Runs ausgewertet werden — also nach dem Freeze.

## 36.5 Zwei Anmerkungen weiterhin offen (bewusste Entscheidung)

- **Punkt 106**: die GEN-Holds (9–108 s) liegen innerhalb des trainierten Bereichs 5–120 s. Nur die Gaps extrapolieren. Kein Fehler — aber im Text muss zwischen *unseen value* (Holds) und *temporal OOD* (Gaps) getrennt werden.
- **Punkt 108**: je ein GEN-Run für Shock und Motion ergibt fünf Ereignisse. Ergebnisse dort deskriptiv berichten, keine Quote mit Nachkommastelle.

Beides ist kein Blocker für die Aufnahme.

**Offener Punkt 109** — `E-M-B-GEN) DURATION=1700` setzen.

**Offener Punkt 110** — `SHOCK_POST_ROLL` / `MOTION_POST_ROLL` analog zu `WINDOW_POST_ROLL` einführen.

**Offener Punkt 111** — `expected_events` für `E-M-*` auf `TRIALS * 2` setzen.

**Offener Punkt 112** — `attach_ground_truth`: `Bewegung_Aus` über den derived-sequence-Pfad mit ~3,84 s auflösen; API liefert dafür kein Gegenstück. Erwartungswert von 2,5–5,5 s auf die gemessenen 3,77–3,89 s verengen prüfen.

**Punkt 95 gegenstandslos** (Konstanten waren richtig). **Punkt 97 falsch** — Motion bringt zwei Klassen.

## 36.6 Finale Skriptänderungen — bestätigt und ergänzt (30.08.2026)

Selinas drei Präzisierungen sind übernommen; zwei davon korrigieren meinen Vorschlag:

- **COMBI braucht ebenfalls 60 s Post-Roll.** Hatte ich übersehen. Nach dem letzten `window_close` kommt dort das natürliche `Erschuetterung_Aus` nach ~32,4 s — dieselbe Begründung wie bei E-W.
- **`expected_events` → `expected_raw_52b_anchors`, und nur WARN.** Richtig, und das Gegenbeispiel steht in unseren eigenen Daten: E-M-B run01 hat **9 statt 10** Anker, obwohl alle fünf Motion-Ereignisse real vorhanden waren. Eine Gesamtzahl darf daraus nie einen FEHLER machen.
- **Eine Gesamtzahl erkennt keinen verlorenen Trial.** Auch richtig — 0/2/2/2/2 plus eine Retransmission sieht in der Summe unauffällig aus.

### Verifikation der finalen Zeitbudgets

Mit `POST_ROLL` = 60 (E-W), 60 (E-S), 30 (E-M), 60 (E-COMBI):

| Run | gescriptet | + Post-Roll | DURATION | Reserve |
|---|---|---|---|---|
| E-W-B run01 | 613 | 673 | 1090 | 417 |
| E-W-B run02 | 728 | 788 | 1090 | 302 |
| E-W-B-GEN 1 | 773 | 833 | 1090 | 257 |
| E-W-B-GEN 2 | 768 | 828 | 1090 | 262 |
| E-S-B run01 | 285 | 345 | 610 | 265 |
| **E-S-B-GEN 1** | 600 | 660 | 790 | **130** |
| E-M-B run01 | 925 | 955 | 1510 | 555 |
| E-M-B-GEN 1 | 1385 | 1415 | **1710** | 295 |
| E-COMBI run02 | 865 | 925 | 1510 | 585 |

Alle Runs passen. Knappster Fall ist `E-S-B-GEN` mit 130 s Reserve — unkritisch, weil der Shock-Prompt schnell ist (klopfen, ENTER).

### Zwei Ergänzungen

**a) `DURATION` ableiten statt hartcodieren.** Genau der Fehler, den wir bei `E-M-B-GEN` von Hand gefunden haben, wäre dann strukturell unmöglich:

```
DURATION = INITIAL_WAIT + Σ(Holds) + Σ(Gaps) + POST_ROLL + SLACK
```

Zum Zeitpunkt von `main` sind alle Pläne bereits in Arrays geladen, es sind also wenige Zeilen. Die hartcodierte Tabelle kann entfallen oder als Untergrenze bleiben. `SLACK` deckt die menschliche Bedienzeit ab — bei Motion großzügiger (~150 s), sonst ~100 s.

**b) Per-Trial-QC für Motion ist billiger als gedacht.** Die Bausteine existieren schon:

- `check_trigger_frame()` wird bereits nach jedem Trial aufgerufen, das Ergebnis wird aber nur ausgegeben, nicht gespeichert.
- `nearest_window_anchor()` ist exakt das Muster, das gebraucht wird.

Ein `motion_trial_qc.csv` analog zu `window_trial_qc.csv` — je Motion-Label die Zahl der 52-B-Anker von `0x7995` im Fenster [−2 s, +10 s] — sind rund 15 Zeilen und schließen genau die Lücke, die eine Gesamtzahl offen lässt. Dasselbe Muster ließe sich später auf Shock anwenden.

**Punkte 109, 110, 111 damit spezifiziert und zur Umsetzung freigegeben.**

**Offener Punkt 113** — `DURATION` aus Plan + Post-Roll + Slack berechnen statt hartcodieren.

**Offener Punkt 114** — `motion_trial_qc.csv` (und später `shock_trial_qc.csv`) analog zur Fenster-QC.

## 36.7 Review v13 (30.08.2026) — inhaltlich vollständig, ein Blocker

### BLOCKER: CRLF-Zeilenenden

Die Datei hat auf **allen 1500 Zeilen** Windows-Zeilenenden. `bash -n` bricht ab:

```
line 129: syntax error near unexpected token `$'{\r''
line 129: `usage() {'
```

Nach `sed 's/\r$//'` ist die Syntaxprüfung sauber. Ursache ist mutmaßlich das Editieren im OneDrive-Ordner unter Windows.

Betroffen im selben Ordner sind außerdem `start_longpoll.sh` (87/87 Zeilen) und `sniffer_file/nrf802154_sniffer.py` (537/537). Python verkraftet CRLF, Bash nicht — und das Capture-Skript startet den Long-Poll über `bash "${LONGPOLL_START_SCRIPT}"`. Bei CRLF stirbt der Prozess sofort, `start_longpoll_client` erkennt das und bricht den ganzen Run ab.

`capture_event.sh` und `capture_baseline.sh` haben LF — die CRLF-Konvertierung ist also nicht flächendeckend, sondern trifft die zuletzt bearbeiteten Dateien.

**Vor jedem Transfer auf den Pi:** `sed -i 's/\r$//' *.sh` bzw. `dos2unix`. Sinnvoll wäre eine `.gitattributes` mit `*.sh text eol=lf`.

### Namenskonflikt

Datei und Kopfzeile heißen weiterhin `capture_event_final_v10.sh`, die Versionszeile sagt `2026-08-30-v13`, und die `usage()`-Beispiele nennen ebenfalls v10. `pipeline_freeze.md` führt `capture_event_final_v10.sh` mit „Hash noch offen" — beim Einfrieren wäre nicht mehr unterscheidbar, welcher Stand gemeint ist. Umbenennen auf `capture_event_final_v13.sh` und Kopf + Aufrufbeispiele mitziehen.

### Verifikation der abgeleiteten Zeitbudgets

`configure_timing_budget` mit Post-Roll (W/S/C 60, M 30), Slack (W/S 100, C 150, M 300) und den bisherigen Dauern als Untergrenze:

| Run | Core (inkl. Post) | + Slack | Untergrenze | **DURATION** | Bedienpuffer |
|---|---|---|---|---|---|
| E-W-B run01 | 673 | 773 | 1090 | 1090 | 417 |
| E-W-B-GEN 1 | 833 | 933 | 1090 | 1090 | 257 |
| E-W-B-GEN 2 | 828 | 928 | 1090 | 1090 | 262 |
| E-S-B run01 | 345 | 445 | 610 | 610 | 265 |
| E-S-B run03 | 445 | 545 | 610 | 610 | 165 |
| **E-S-B-GEN 1** | 660 | 760 | 790 | 790 | **130** |
| E-M-B run01 | 955 | 1255 | 1510 | 1510 | 555 |
| **E-M-B-GEN 1** | 1415 | 1715 | 1510 | **1715** | 300 |
| E-COMBI run02 | 925 | 1075 | 1510 | 1510 | 585 |

**Der Mechanismus funktioniert strukturell**: `E-M-B-GEN` bekommt automatisch 1715 s, ohne dass jemand die Zahl von Hand pflegen muss. Genau die Fehlerklasse, die wir in §36.3a manuell gefunden hatten, ist damit nicht mehr möglich.

Der Bedienpuffer ist überall ausreichend: knappster Fall `E-S-B-GEN` mit 130 s über 5 Trials (26 s je Klopfvorgang), Motion-GEN 300 s über 5 Trials (60 s je Durchgang).

### Verhaltensänderung, die bekannt sein muss

Durch `enforce_post_roll` wird zu langsames Bedienen jetzt zum **harten Abbruch am Ende** statt zu einer stillschweigend zu kurzen Aufnahme. Das ist beabsichtigt und richtig, kostet im Fehlerfall aber den ganzen Run.

### Korrekt umgesetzt

- vier Post-Roll-Konstanten plus generisches `enforce_post_roll` mit hartem Abbruch bei vorzeitigem Capture-Ende
- `configure_timing_budget` leitet DURATION ab, bisherige Typdauern bleiben Untergrenze; Budget wird beim Start ausgegeben
- `motion_trial_qc` je Trial, Fenster [−10 s, +15 s] um das Motion-Label, ≥1 Anker = OK, 0 = WARN, **nie FEHLER**
- `expected_events` → `expected_raw_52b_anchors`, für E-M jetzt `TRIALS * 2`, ausschließlich WARN, mit dem E-M-B-run01-Gegenbeispiel (9 statt 10) als Kommentar
- `motion_trial_qc`-Spalte in `qc.csv`
- Verdrahtung stimmt: `configure_timing_budget` vor `RUN_DIR` (schreibt nichts), `MOTION_QC_OUT` vor `qc` gesetzt, `motion_trial_qc` in `qc()` aufgerufen, Rückgabe früh für Nicht-Motion-Runs

**Offener Punkt 115** — CRLF in `capture_event_final_v*.sh`, `start_longpoll.sh` und dem Sniffer-Skript entfernen; `.gitattributes` mit `*.sh text eol=lf` anlegen.

**Offener Punkt 116** — Skript auf `capture_event_final_v13.sh` umbenennen, Kopf und `usage()`-Beispiele angleichen, danach Hash in `pipeline_freeze.md` eintragen (zusammen mit Punkt 71).

**Punkte 109–111, 113, 114 erledigt.**

---

# §37 — Bewertung der Zwei-Zweig-Zusammenfassung (31.08.2026)

## 37.1 Die Rahmung ist richtig und eine echte Verbesserung

Die Trennung in **Angreifer-Zweig** und **Defender/IDS-Zweig** löst eine Spannung, um die wir bisher herumgeredet haben: warum sind API-/8444-Merkmale beim IDS legitim, beim Classifier aber heikel. Antwort: **unterschiedliche Bedrohungsmodelle**. Der Besitzer darf einen eigenen API-Client betreiben, der Angreifer nicht. Damit ist auch die Feature-Set-Staffelung (FS-A1 … FS-A5) nicht mehr willkürlich, sondern bildet Angreiferfähigkeiten ab. Das gehört so in die Arbeit.

## 37.2 Punkt 4 beantwortet: die Candidate Detection ist sauber — mit einer Einschränkung

**Ground Truth bestimmt nirgends das Fenster.** Aus dem Code:

| Stufe | Ankerquelle |
|---|---|
| `prepare_zigbee.py` | `frame_len == 52`, keine Retransmission — reiner Traffic |
| `build_zigbee_features.py` | Fenster [−3 s, +7 s] um diesen Anker |
| `build_eth8444_features.py` | erstes Serverdatenpaket nach dem letzten 597-B-Marker — reiner Traffic |
| `build_crosslayer_features_v3.py` | Paarung label-frei; Docstring: „keine labels.csv", ETH-Kandidaten „ausschließlich traffic-derived" |
| `attach_ground_truth_v11.py` | läuft **danach**, hängt nur Labels an |

Die Sorge ist also unbegründet — das war von Anfang an so gebaut.

**Die verbleibende Einschränkung ist eine andere:** die **Zeilenmenge** aller Feature-Sets stammt aus dem **Zigbee**-Anker. `crosslayer_events.csv` hat eine Zeile je 52-B-Anker, und `ml_eth_ablated.csv` erbt genau diese Zeilen. Ein Angreifer mit ausschließlich ETH-Beobachtungspunkt (FS-A2/FS-A4) hätte diesen Anker aber nicht.

**Der Fix ist bereits vorhanden und validiert.** `eth_sensor_candidates()` findet ETH-Ereignisse über `usable_for_ids && |signature_delta| ≥ 100` — ganz ohne Zigbee:

| Run | Zigbee-Anker | ETH-Sensorkandidaten | gepaart |
|---|---|---|---|
| E-W-B run01 | 22 | 22 | 22 |
| E-W-B run02 | 26 | 26 | 26 |
| E-W-B run03 | 24 | 24 | 24 |
| E-W-D run01 | 23 | 24 | 23 |
| E-W-D run02 | 24 | 24 | 24 |

Die ETH-only-Detektion findet praktisch dieselben Ereignisse. Für FS-A2/FS-A4 müssen die Zeilen nur aus der ETH-Kandidatenliste erzeugt werden statt aus der Zigbee-Liste. Das ist eine Änderung in `build_ml_dataset`, keine neue Aufnahme.

## 37.3 Die A/C-Priorität ist falsch — belegt

**In den Konfigurationen A und C gibt es null 8444-Pakete.** Aus den vorhandenen `qc.csv`:

```
E-S-A run01:  api8444 = 0
E-S-C run01:  api8444 = 0
E-M-A run01:  api8444 = 0
```

Ohne laufenden API-Client existiert der 8444-Kanal überhaupt nicht. Damit gilt für A/C-Runs:

- kein 597-B-Marker, keine Signatur, kein `signature_ts`
- keine ETH-Kandidaten, keine Cross-Layer-Paarung
- `has_eth_followup = False` für jedes Ereignis

**FS-A2, FS-A4 und FS-A5 sind auf A/C-Runs nicht auswertbar.** A/C liefern ausschließlich Zigbee-Daten — und die Zigbee-Ebene ist konfigurationsunabhängig, weil weder der Phone-App-Zustand noch ein LAN-Client das Funkverhalten des Sensors ändern.

Konsequenz: `4 Runs × A/C × 3 Ereignistypen` = **24 Aufnahmen à 10–28 min**, die im Wesentlichen nur mehr Zigbee-Daten erzeugen. Vorhanden sind bereits fünf A/C-Runs (E-S-A, E-S-C, E-M-A, E-M-C, E-W-C) — das genügt für die Aussage, die A/C tatsächlich tragen können:

> Ohne laufenden lokalen API-Client liefert der ETH-Beobachtungspunkt keine Ereignisinformation. Die ETH-basierte Erkennung setzt diese Angreiferfähigkeit voraus.

Das ist eine **negative Kontrolle**, kein Trainingsbedarf. Dafür reichen 1–2 Runs je Zelle.

## 37.4 Der App-Effekt ist real — aber woanders als vermutet

Nicht-8444-Verkehr auf eth0, gezählt aus `eth_packets.csv`:

| Run | gesamt | 8444 | nicht-8444 | `shc_to_other` | `other_to_shc` |
|---|---|---|---|---|---|
| E-W-B run01 | 2448 | 1553 | 895 | 443 | 434 |
| E-W-B run02 | 2634 | 1860 | 774 | 381 | 370 |
| E-W-D run01 | 3359 | 1792 | 1567 | 702 | 852 |
| E-W-D run02 | 3217 | 1814 | 1403 | 630 | 737 |

Bei vergleichbarer 8444-Menge hat **D etwa doppelt so viel SHC↔„other"-Verkehr wie B**. Da der Pi unter `192.168.4.1` sitzt (typische Gateway-/AP-Adresse), läuft der Verkehr des Telefons über ihn. Der App-Zustand ist damit auf eth0 sichtbar — nur eben nicht im 8444-Kanal, sondern im Hintergrundverkehr.

**Das schärft die ABL-11-Begründung erheblich.** Die elf entfernten Merkmale zählen *allen* eth0-Verkehr im Fenster, also genau diesen App-Verkehr. Sie leaken damit nicht nur den Aufnahmetag, sondern die **Konfiguration** — bei einem B-gegen-D-Vergleich wäre das ein direkter Confound. Neue Formulierung für die Arbeit:

> Die elf Merkmale aggregieren den gesamten eth0-Hintergrundverkehr. Dieser unterscheidet sich systematisch zwischen den Konfigurationen: bei geöffneter App verdoppelt sich der SHC↔Telefon-Verkehr über den Beobachtungspunkt. Merkmale darüber können die Konfiguration statt des Ereignisses kodieren.

## 37.5 Aufnahmeumfang: 48 Runs sind unrealistisch

`4 Configs × 3 Ereignistypen × 4 Runs` = **48 Runs**. Vorhanden sind 20. Die fehlenden 28 entsprechen bei 10–28 min Aufnahme plus Auf-/Abbau grob **12–15 Stunden reiner Aufnahmezeit**, ohne Verarbeitung.

Vorschlag für ein asymmetrisches Design, das dieselben Fragen beantwortet:

| Config | Window | Shock | Motion | Begründung |
|---|---|---|---|---|
| B | 4 | 4 | 4 | Hauptträger, alle Feature-Sets auswertbar |
| D | 4 | 3–4 | 3–4 | für den B↔D-Vergleich balanciert |
| A | 1–2 | 1–2 | 1–2 | negative Kontrolle, nur FS-A1 auswertbar |
| C | 1–2 | 1–2 | 1–2 | negative Kontrolle + App-Effekt ohne API |

Das sind ~30 statt 48 Runs, mit unverändertem Aussagegehalt — weil A/C ohnehin nur eine Frage beantworten können.

## 37.6 Kleinere Anmerkungen

- **Die drei „jetzt"-Runs sind erledigt**: `E-S-B run02`, `E-S-D run02` und `E-M-D run02` liegen vor. Der Plan von §35.5 ist abgearbeitet.
- **`E-W-B run04` steht auf `WARN,WARN`** in der `qc.csv` (Fenster-QC und Gesamtstatus). Vor dem finalen Datensatz klären, woran das liegt.
- **Die Priorisierung widerspricht §35.5.** Dort war „erst die drei Runs, dann Pipeline". Da diese fertig sind, ist der nächste Schritt konsistent die Pipeline-Überarbeitung — nicht weitere Aufnahmen.
- **Punkt 5 der Zusammenfassung („noch nicht wieder Modelle trainieren") ist richtig** und deckt sich mit §32.1: es gibt keine Feature-Set-Entscheidung, und sie sollte erst nach dem finalen Datensatz fallen.
- Der Punkt zu **Cross-Installation als Limitation** ist korrekt. Ergänzend gehört dazu, dass auch die Signaturtabelle (376/378/426/432) firmware- und clientabhängig ist (§30).

**Offener Punkt 117** — FS-A2/FS-A4 aus der ETH-Kandidatenliste erzeugen statt aus den Zigbee-Ankern, damit das Angreifermodell „nur ETH-Beobachtungspunkt" nicht heimlich Zigbee-Fähigkeit nutzt.

**Offener Punkt 118** — Aufnahmeplan asymmetrisch festlegen (B/D voll, A/C als negative Kontrolle); 48 Runs sind nicht leistbar und auch nicht nötig.

**Offener Punkt 119** — ABL-11-Begründung um den Config-Confound erweitern: App-Verkehr verdoppelt den Nicht-8444-Verkehr von B nach D.

**Offener Punkt 120** — `E-W-B run04` (WARN/WARN) prüfen.

## 37.7 Prüfung des Capture-Plans gegen §37 (31.08.2026)

**Der Plan ist im Umfang bereits richtig — meine Kritik aus §37.5 traf den Zusammenfassungstext, nicht diese Tabelle.** Die Tabelle sieht für A und C je **einen** Run vor, genau die negative Kontrolle, die dort allein möglich ist. Die „4 Runs pro Config/Eventtyp" aus der Zusammenfassung (= 48 Runs) widersprechen der Tabelle; die **Tabelle ist die richtige Fassung**.

Auch Punkt 117 (ETH-Kandidaten statt Zigbee-Anker als Zeilenquelle für FS-A2/A4) erfordert **keine** neue Aufnahme — das ist eine Änderung in `build_ml_dataset`.

### Echter Widerspruch im Sheet: Hold-Zeiten für A und C

Die Spalte „Hold-Zeit geplant" der Kopftabelle widerspricht der Detailtabelle und dem Skript:

| Run | Kopftabelle | Detailtabelle | `capture_..._v13.sh` | gemeint |
|---|---|---|---|---|
| E-W-A run01 | `5 / 40 / 15 / 120 / 28` | `15 28 40 120 5` | `(15 28 40 120 5)` | = B run02 |
| E-W-C run01 | `120 / 15 / 28 / 5 / 40` | `5 28 120 15 40` | `(5 28 120 15 40)` | = D run02 |

Detailtabelle und Skript stimmen überein und sind richtig — A/C sollen die Referenzruns **exakt spiegeln**, sonst ist der Config-Vergleich nicht mehr sauber, weil sich zwei Faktoren gleichzeitig ändern. Die Kopfspalte ist ein Altstand und sollte auf `siehe Run-Plan unten` gesetzt werden, damit die Werte nur an einer Stelle stehen.

### Lücke 1: die GEN-Runs fehlen in der Kopftabelle

Sie stehen nur unter „VGL GAPS". Ohne Zeile in der Hauptplanung fehlen ihnen Dauer, Post-Roll, Status und die Kennzeichnung als Holdout. Vorschlag:

| ID | Config | Dauer | Trials | Runs | Kategorie | Post-Roll |
|---|---|---|---|---|---|---|
| E-W-B-GEN | B | 1090 s | 5 | 2 | Temporal-Holdout | ≥60 s |
| E-S-B-GEN | B | 790 s | 5 | 1 | Temporal-Holdout | ≥60 s |
| E-M-B-GEN | B | 1715 s | 5 | 1 | Temporal-Holdout | ≥30 s |

Dauern aus `configure_timing_budget` (§36.7). Kategorie explizit **nicht** „Training".

### Lücke 2: keine einzige Angriffsaufnahme

Der Plan enthält ausschließlich Normalbetrieb. Für den Angreifer-Zweig ist das vollständig — für den **Defender-Zweig fehlt jede positive Klasse** (§28.13: alle drei Alarmregeln haben auf 119 Ereignissen null Auslöser).

Drei der fünf genannten Angriffskategorien lassen sich **offline** erzeugen, ohne Aufnahme:

| Kategorie | Erzeugung |
|---|---|
| Replay/Duplikat | `make_offline_pcap_replay.py` (existiert) |
| fehlendes Follow-up | 8444-Stream eines Ereignisses aus der ETH-PCAP entfernen (Punkt 87) |
| widersprüchliches Event | Signaturpaket eines Ereignisses gegen ein anderes tauschen |

Die vierte, **Client-/Kommunikationsausfall**, ist als reale Aufnahme sehr billig und liefert echten Funkverkehr mit echten Alarmfällen:

> **E-ATK-B run01** — Ablauf wie `E-W-B`, aber nach Trial 3 wird der Long-Poll-Client beendet. Trials 4 und 5 erzeugen dann echte `missing_eth_followup`-Fälle, der Abbruch selbst je nach Art einen `abnormal_8444_termination`.

Ein Run, ~18 min. Das Skript müsste dafür den Long-Poll auf ein Signal hin beenden können, statt erst am Ende — oder man beendet ihn von Hand in einer zweiten Shell und protokolliert den Zeitpunkt als Label.

Die fünfte Kategorie (verspätetes Follow-up) ist ohne Eingriff in den SHC nicht real erzeugbar und bleibt synthetisch.

### Optional: D von 2 auf 3 Runs

B hat 4 Runs je Ereignistyp, D nur 2. Für LORO unkritisch, aber der B↔D-Vergleich hat jetzt einen **nachgewiesenen Effekt** (App verdoppelt den Nicht-8444-Verkehr, §37.4) — und den mit 4 gegen 2 Runs zu quantifizieren ist dünn. Je ein zusätzlicher D-Run (Window, Shock, Motion) kostet ~55 min und würde den Vergleich deutlich tragfähiger machen. Kein Muss.

**Offener Punkt 121** — Kopfspalte „Hold-Zeit geplant" für E-W-A/E-W-C korrigieren bzw. auf die Detailtabelle verweisen.

**Offener Punkt 122** — GEN-Runs als eigene Zeilen in die Kopftabelle, Kategorie „Temporal-Holdout".

**Offener Punkt 123** — Mindestens eine reale Angriffsaufnahme (`E-ATK-B run01`, Client-Abbruch nach Trial 3) einplanen; übrige Angriffskategorien synthetisch.

---

# §38 — Arbeitsplan Angreifer-Zweig (IDS zurückgestellt, 31.08.2026)

## 38.1 Der wichtigste Befund für die Reihenfolge

**Shock- und Motion-Runs sind nie durch die Pipeline gelaufen.** In `ids/output/` liegen ausschließlich `E-W-B_run01–03`, `E-W-D_run01–02` und `A3-PILOT_run01_v8`. Es gibt kein einziges `E-S-*`- oder `E-M-*`-Ausgabeverzeichnis — obwohl die Rohaufnahmen seit Wochen vorliegen (E-S-B ×2, E-S-A/C/D, E-M-B ×4, E-M-A/C, E-M-D ×2, E-COMBI).

Daraus folgt für die Reihenfolge: **erst herausfinden, was bricht, dann umbauen.** Die geplante Pipeline-Überarbeitung blind zu entwerfen wäre Raten; ein Probelauf auf je einem Shock- und einem Motion-Run kostet Minuten und liefert die Anforderungsliste.

Erwartbare Bruchstellen aus dem Code:

- `attach_ground_truth_v11.py` kennt `Bewegung_An`/`Bewegung_Aus`, bekommt aus der API aber nur `LatestMotion` — `Bewegung_Aus` muss über den `derived_sequence`-Pfad mit ~3,84 s kommen (§36.1).
- Die Kontextauflösung ist auf Fenster/Erschütterung zugeschnitten (`SHOCK_AFTER_TRIGGER_*`, `CLOSE_RESTORE_*`); für Motion gibt es keine Trial-Ankerlogik.
- `build_ml_dataset_v11.py` erzeugt Klassen aus `gt_message_class`; mit Motion kommen zwei Klassen dazu (sechs statt vier).
- Die Fenster-QC (`window_trial_qc`) greift für E-S/E-M nicht.

## 38.2 Reihenfolge

**Schritt 1 — Aufklärung, heute, ohne Aufnahme.**
Bestehende Pipeline auf `E-S-B_run01` und `E-M-B_run01` laufen lassen. Ziel ist nicht das Ergebnis, sondern die Fehlerliste. Danach ist die Pipeline-Überarbeitung spezifiziert statt geraten.

**Schritt 2 — Punkt 117 entscheiden: Zeilenquelle je Feature-Set.**
Das ist die einzige *methodische* Baustelle des Angreifer-Zweigs und muss vor dem finalen Training stehen:

| Feature-Set | Angreiferposition | Zeilenquelle |
|---|---|---|
| FS-A1 Zigbee only | Funkreichweite | Zigbee-52-B-Anker (wie heute) |
| FS-A2 Native ETH | Beobachtungspunkt im LAN | **ETH-Kandidaten** (`usable_for_ids && \|signature_delta\| ≥ 100`) |
| FS-A3 Zigbee + ETH | beides | Schnittmenge = heutige Paarung |
| FS-A4 API-ETH | LAN + laufender Opfer-Client | ETH-Kandidaten |
| FS-A5 Cross-Layer | beides | heutige Paarung |

Die ETH-Kandidatenfunktion existiert bereits (`eth_sensor_candidates()`), und sie findet praktisch dieselben Ereignisse (22/22, 26/26, 24/24). Es geht nur darum, sie als Zeilenquelle zu verwenden statt der Zigbee-Anker.

**Schritt 3 — Pipeline final umbauen.** Gemeinsame Segmentierung für Window/Shock/Motion, Motion-Restore über derived_sequence, sechs Klassen, QC je Ereignistyp.

**Schritt 4 — fehlende Normalaufnahmen (~6 Runs, ~2 h).**

| Aufnahme | Grund |
|---|---|
| `E-S-B run03` | Plan sieht 4 vor, 2 vorhanden |
| `E-S-B run04` | dito |
| `E-W-A run01` | fehlt vollständig; einziger A-Window-Run |
| `E-COMBI run02` | Hold 40 s, Gegenstück zu run01 (10 s) |
| `E-W-C run01` | vorhandener Run ist Altstand („DEV") |
| `E-M-C run01` | vorhandener Run: Trial 5 fehlt |

Vor dem Neuaufnehmen von `E-W-C`/`E-M-C` die alten Aufnahmen wegarchivieren (Punkt 103).

**Schritt 5 — finale Pipeline über alle Runs, dann Feature-Sets, dann Training.**

**Schritt 6 — GEN-Runs aufnehmen und ungeöffnet liegen lassen**, bis Features und Modell eingefroren sind.

## 38.3 Was jetzt geparkt wird

Alle IDS-Punkte ruhen: **73, 78, 79, 82, 84, 105 (teilweise), 108, 112 (nur GT-seitig relevant), 123**. Ebenso die vierte IDS-Regel und die Angriffsaufnahme `E-ATK-B`.

Die synthetischen Angriffsskripte (Punkt 87) bleiben ebenfalls liegen — sie gehören zum Defender-Zweig.

**Wichtig:** `ml_ids.csv` wird von `build_ml_dataset` weiterhin erzeugt. Das ist richtig so — die Datei ist billig und der Defender-Zweig baut später darauf auf. Im Text muss dann nur klar stehen, dass sie in dieser Arbeitsphase nicht ausgewertet wurde.

## 38.4 Was ausdrücklich nicht jetzt passiert

**Kein Training.** Es gibt keine Feature-Set-Entscheidung (§32.1), und jede jetzt getroffene müsste nach Aufnahme der Shock-/Motion-/COMBI-Daten wiederholt werden — der Datensatz wächst von 4 auf 6 Klassen und von 5 auf ~26 Runs. Die aktuellen LORO-Zahlen (0,957 / 0,932 / 0,916) sind Zwischenstände, keine Ergebnisse.

**Offener Punkt 124** — Probelauf der bestehenden Pipeline auf `E-S-B_run01` und `E-M-B_run01`, Fehlerliste als Spezifikation für den Umbau.

---

# §39 — Feldauswahl für den neuen Extract-Schritt (31.08.2026)

## 39.1 Zwei Befunde, die vor der Feldliste stehen

### `wpan_fcs_ok` ist strukturell nutzlos

In `E-W-B_run01` steht `wpan_fcs_ok` bei **allen 862 belegten Zeilen auf `True`** — nie `False`. Der Grund liegt im Capture: die Zigbee-PCAPs haben **Linktype 230 = `LINKTYPE_IEEE802_15_4_NOFCS`**. Das bestätigt auch die Framelänge: ein ACK ist 3 B (FCF 2 + Seq 1) statt 5 B mit FCS.

**Es ist also gar keine Prüfsumme in der Aufnahme.** Damit ist `zb_bad_fcs_count` in jedem Run zwangsläufig 0 — was zu §28.13 passt, wo das Merkmal als konstant auffiel. Konsequenzen:

- Als Feature ist es wertlos und wird ohnehin vom `VarianceThreshold` entfernt.
- Als **Jamming-/Störungsindikator** (§29, DEGRADED-Zustand) ist es unbrauchbar — dort wurde es aber als tragende Größe genannt. Das muss korrigiert werden.
- Entweder der Sniffer wird auf ein FCS-tragendes Linktype umgestellt, oder Bad-FCS verschwindet aus allen Argumentationen.

Die Umstellung wäre eine **Capture-Änderung** und träfe die Vergleichbarkeit mit den 22 vorhandenen Runs. Vor den nächsten 6 Aufnahmen zu entscheiden.

### RSSI/LQI sind nicht in den Aufnahmen

Linktype 230 trägt keine Metadaten-Kopfzeile. Der nRF-Sniffer kann alternativ `LINKTYPE_IEEE802_15_4_TAP` (283) liefern, das RSSI, LQI und Kanal mitführt. Das wäre für den Angreifer-Zweig ein starkes zusätzliches Merkmal (Empfangspegel je Knoten) und für die Störungserkennung der eigentlich richtige Kanal.

Auch das ist eine Capture-Entscheidung mit Bruch in der Vergleichbarkeit — nicht nebenbei ändern, aber bewusst entscheiden.

### Gute Nachricht: TLS wird auf 8444 dissektiert

`frame.protocols` zeigt auf Port 8444 `eth:ethertype:ip:tcp:tls` (330 Pakete) sowie x509-Ketten im Handshake. Wireshark erkennt 8444 also **ohne** `-d tcp.port==8444,tls` als TLS.

Damit sind `tls.record.content_type` und `tls.record.length` extrahierbar — und das ist die substanzielle Verbesserung gegenüber v10.

## 39.2 ETH: Felder

**Beibehalten (alle 16 aus v10 haben sich bewährt):**
`frame.time_epoch`, `frame.number`, `frame.len`, `eth.src`, `eth.dst`, `ip.src`, `ip.dst`, `frame.protocols`, `tcp.stream`, `tcp.srcport`, `tcp.dstport`, `tcp.len`, `tcp.flags`, `tcp.analysis.retransmission`, `udp.srcport`, `udp.dstport`

`eth.src`/`eth.dst` sind seit §37.4 wichtiger geworden: der App-Effekt steckt im `shc_to_other`-Verkehr, und ohne MAC-Adressen lässt sich „other" nicht dem Telefon zuordnen.

**Neu aufnehmen:**

| Feld | Begründung |
|---|---|
| `tcp.seq`, `tcp.nxtseq` | exakte Lücken-/Wiederholungsanalyse, unabhängig von Wiresharks Heuristik |
| `tcp.analysis.lost_segment` | sagt, ob der **Beobachtungspunkt** Daten verpasst hat — für die Angreiferfrage „was sieht er wirklich" direkt relevant |
| `tcp.analysis.out_of_order`, `tcp.analysis.duplicate_ack` | Aufnahmequalität, billig |
| `frame.cap_len` | Snaplen-Kürzung würde sonst unbemerkt bleiben |
| **`tls.record.content_type`** | macht `21` (Alert = `close_notify`) explizit, statt den 31-B-Abschluss über eine Magic Number zu erkennen |
| **`tls.record.length`** | die eigentliche semantische Einheit der Signatur — unabhängig von TCP-Segmentierung |

Die beiden TLS-Felder lösen den A3-Sonderfall strukturell: „597 gefolgt von 407 = 376 + 31" ist schlicht **ein TCP-Segment mit zwei TLS-Records**. Mit Record-Längen entfällt die `after_597_minus_31_fin`-Heuristik.

**Optional, geringer Nutzen:** `ip.ttl` (Gerätunterscheidung), `tcp.window_size_value`.

## 39.3 Zigbee: Felder

**Beibehalten:**
`frame.time_epoch`, `frame.number`, `frame.len`, `wpan.seq_no`, `wpan.src16`, `wpan.dst16`, `wpan.dst_pan`, `wpan.frame_type`, `wpan.pending`, `wpan.cmd`, `zbee_nwk.src`, `zbee_nwk.dst`, `zbee.sec.counter`

`wpan.fcs_ok` kann drin bleiben — solange NOFCS aufgezeichnet wird, ist es nur eine dokumentierte Konstante.

**Neu aufnehmen:**

| Feld | Begründung |
|---|---|
| **`wpan.ack_request`** | macht die Orphan-ACK-Analyse exakt. Die „Sniffer-Capture-Lückenrate" aus §22 beruht darauf; bisher wurde nur inferiert, ob ein ACK zu erwarten war |
| `wpan.src_pan` | Fremdnetze auf Kanal 11 sicher ausschließen; bisher nur `dst_pan` |
| **`zbee_nwk.frame_type`** | Data vs. NWK-Command explizit. Ersetzt die Längenheuristik („49 B = Route Request") durch eine Protokollangabe |
| `zbee.sec.src64` | bindet einen Knoten an seine EUI-64. Die 16-Bit-Kurzadresse kann sich beim Rejoin ändern — über mehrere Runs hinweg ist das die stabilere Identität |
| `wpan.security` | Security-Bit gesetzt oder nicht; relevant für Replay-/Rejoin-Betrachtungen |
| `zbee_nwk.seq_no` | zusätzlicher Dedup-Handle für Frames ohne Security Counter (Polls) |

## 39.4 Strukturelle Anmerkung: `-E occurrence=f`

v10 setzt global `occurrence=f`, nimmt also bei mehrfach vorkommenden Feldern nur das erste. Für die bisherigen Felder ist das unkritisch, für `tls.record.*` aber **falsch** — ein Segment kann mehrere Records tragen, und genau das ist der interessante Fall.

Sauberste Lösung: die Haupttabelle bleibt eine Zeile je Paket mit `occurrence=f`, und ein **zweiter tshark-Durchlauf** schreibt `eth_tls_records.csv` mit `occurrence=a`, verknüpft über `frame.number`. Damit bleibt die Paket-Tabelle rechteckig und die mehrwertigen Daten liegen normalisiert daneben.

## 39.5 Prinzip beibehalten

Der Extract-Schritt sollte weiterhin **nur Protokollfakten** schreiben und nichts interpretieren. Die abgeleitete Spalte `direction` ist eine reine Funktion aus `ip.src`/`ip.dst` und damit vertretbar — sauberer wäre sie allerdings in Stufe 2, damit Stufe 1 wirklich nur tshark-Ausgabe ist und ohne Änderung auf beliebige Runs anwendbar bleibt.

**Offener Punkt 125** — Entscheiden, ob der Zigbee-Sniffer künftig FCS und RSSI/LQI liefert (`LINKTYPE_IEEE802_15_4_TAP`). Bruch in der Vergleichbarkeit mit den 22 vorhandenen Runs; vor den nächsten Aufnahmen zu klären.

**Offener Punkt 126** — `zb_bad_fcs_count` aus allen Argumentationen entfernen, solange NOFCS aufgezeichnet wird — insbesondere aus dem DEGRADED-Zustand in §29 und der Jamming-Detektion in §31.5.

**Offener Punkt 127** — `tls.record.length` / `tls.record.content_type` in einem zweiten Durchlauf extrahieren; damit kann die `after_597_minus_31_fin`-Heuristik entfallen.

---

# §40 — Vollständige Bestandsaufnahme vor dem Pipeline-Neubau (31.08.2026)

## 40.1 Struktur

Das Repo wurde umbenannt: `ids/` → `2-ids/`, neu dazu ein leeres `1-event-classifier-attacker/`. `2-ids/features` und `2-ids/extract` sind inhaltlich unverändert (16 Skripte, alle in §28 dokumentiert). Die Aufnahmen liegen weiterhin unter `dataset/events` und `dataset/baselines`.

## 40.2 Aufnahmen: Events (22 Verzeichnisse, 20 mit Daten)

| Config | Window | Shock | Motion | COMBI |
|---|---|---|---|---|
| A | – | run01 | run01 | – |
| B | run01–04 | run01–02 | run01–04 | run01 |
| C | *(leer)* | run01 | *(leer)* | – |
| D | run01–02 | run01–02 | run01–02 | – |

**Korrektur zu §35.7:** `E-W-C/run01` und `E-M-C/run01` sind **vollständig leere Verzeichnisse** — keine PCAPs, keine Labels. Es gibt dort nichts zu archivieren; sie müssen schlicht aufgenommen werden. Punkt 103 entfällt.

Vollständigkeit der Nebendateien ist uneinheitlich: `gap_plan.csv` fehlt bei allen vor dem Gap-Plan aufgenommenen Runs (E-W-B run01, E-M-B run01/02, E-S-B run01, alle A/C/D-run01). `E-M-D run02` hat bereits `motion_trial_qc.csv`, wurde also mit v13 aufgenommen. Zu jedem größeren Run existiert ein `Analyse_<ID>_<run>.md` mit Ground-Truth-Zählung und Auffälligkeiten.

## 40.3 Aufnahmen: Baselines (12 Runs — bisher nie verwendet)

| Run | Dauer | eth | zigbee | 8444 | Besonderheit |
|---|---|---|---|---|---|
| B-A run01/02 | 904 s | 907 / 734 | 554 / 568 | **0** | App aus, API aus |
| B-B run01–04 | 904 s | 1757–1919 | 548–655 | ~1055 | App aus, API an |
| B-C run01 | 904 s | 1532 | 616 | **0** | App an, API aus |
| B-D run01/02 | 904 s | 2366 / 2530 | 549 / 607 | ~1068 | App an, API an |
| **B-LONG run01** | **24,00 h** | **202 446** | **56 123** | **107 157** | Leerlauf über 24 h |
| B-SESSION run01/02 | 903 s | 2258 / 2283 | 596 / 598 | ~1059 | Labels `app_open` / `app_close` |

Das ist ein erheblicher, bisher ungenutzter Datenbestand.

## 40.4 Drei Befunde aus den Baselines

### a) Der App-Confound ist sauber quantifiziert — ohne jedes Ereignis

Bei identischer Dauer (904 s) und ohne einen einzigen Trigger:

```
App aus, API aus (B-A):    907 / 734 Pakete
App an,  API aus (B-C):   1532        Pakete     → +600 bis +800
App aus, API an  (B-B):   1757–1919   Pakete
App an,  API an  (B-D):   2366–2530   Pakete     → +500 bis +700
```

Der App-Effekt beträgt also **~600–800 Pakete pro 15 min und liegt vollständig außerhalb von Port 8444** (B-C hat 8444 = 0). Das bestätigt §37.4 unabhängig und deutlich sauberer als der Vergleich über Event-Runs, weil hier keine Ereignisse mitwirken.

**Und es widerlegt eine mögliche Gegenthese:** die Telefon-App nutzt Port 8444 lokal **nicht** — sonst hätte B-C dort Verkehr. Die 8444-Menge ist ausschließlich der eigene Long-Poll-Client. §37.3 bleibt damit gültig.

`B-SESSION` ist das noch feinere Instrument: `app_open` und `app_close` als Labels **innerhalb eines Runs** erlauben die Messung der App-Paketrate ohne jede Run-zu-Run-Varianz.

### b) B-LONG liefert die Falsch-Positiv-Basis für die Kandidatenerkennung

Über 24 h Leerlauf, Zigbee-Seite:

- **Genau 12 52-B-Anker von `0x748c`**, in exakt **2,00-Stunden-Abständen** (+1,96 h, +3,96 h, … +23,96 h)
- **null 52-B-Anker von `0x7995`**
- ebenfalls exakt 12 Frames der Länge 50 von `0x748c` — vermutlich derselbe periodische Bericht

Das sind keine zufälligen Fehlauslöser, sondern ein **periodischer Geräte-Report im 2-Stunden-Takt**.

Long-Poll-Seite über dieselben 24 h: **5 Meldungen insgesamt**, davon 3 × `SoftwareUpdate` und 2 namenlose — alle bei +7,8 h, also ein Firmware-Update. **Kein einziges Sensorereignis.**

### c) Daraus folgt eine echte Asymmetrie zwischen den Angreiferpositionen

| Angreiferposition | Fehlauslöser in 24 h Leerlauf |
|---|---|
| **FS-A1 Zigbee only** | 12 (periodisch, 2-h-Raster, filterbar) |
| **FS-A2/A4 ETH only** | **0** — der SHC leitet die periodischen Reports nicht an die API weiter |

Der ETH-Beobachtungspunkt ist bei der Kandidatenerkennung also **sauberer** als der Funk-Beobachtungspunkt, obwohl er die stärkere Angreiferfähigkeit voraussetzt. Das ist ein quantifiziertes Ergebnis für den Angreifer-Zweig, das vollständig aus vorhandenen Daten stammt — keine neue Aufnahme nötig.

Praktische Konsequenz für die Pipeline: In einem 15–25-min-Event-Run trifft der 2-h-Report mit Wahrscheinlichkeit ~0,12–0,21 zu. Über 20 Runs sind also **2–4 solche Frames** zu erwarten, die als Anker erkannt werden, aber keine GT haben. Die neue Pipeline muss sie sauber als `unmatched`/`excluded` führen — und sollte sie nicht als Capture-Problem missdeuten.

### d) Firmware-Update liegt vor allen Event-Runs

Das Update in B-LONG fällt auf ca. Epoch 1787135071. Der früheste Event-Run (E-W-B run01) beginnt bei ca. 1787584549, also **rund 5,5 Tage danach**. Alle Event-Aufnahmen stammen damit aus derselben Firmware-Generation — wichtig, weil die Signaturtabelle (376/378/426/432) firmwareabhängig ist (§30).

## 40.5 Was das für den Neubau bedeutet

- Die Baselines gehören als **eigener Datenpfad** in die neue Pipeline: kein Ground Truth, keine Trials, aber dieselbe Extraktion und Kandidatenerkennung. Ihr Zweck ist die Falsch-Positiv-Rate, nicht das Training.
- `B-LONG` sollte wegen der Größe (62 MB ETH) gesondert behandelt werden — Extraktion einmalig, danach nur aggregierte Kennzahlen.
- Die 2-h-Periodik von `0x748c` gehört als bekannte Störquelle dokumentiert und in der QC benannt.

**Offener Punkt 128** — Baselines als eigenen Pfad in die neue Pipeline aufnehmen (Extraktion + Kandidatenerkennung, kein GT), B-LONG als FP-Referenz.

**Offener Punkt 129** — Den periodischen 2-h-Report von `0x748c` dokumentieren und in der Kandidatenerkennung/QC explizit behandeln.

**Punkt 103 entfällt** — E-W-C/E-M-C sind leer, es gibt nichts zu archivieren.

---

# §41 — Empirische Klärung vor dem Feature-Set-Entwurf (31.08.2026)

## 41.1 Befund: In A/C gibt es keinerlei lokalen SHC-Verkehr

Direkte Auswertung der ETH-PCAPs (eigener pcapng-Parser). Alle SHC-Gegenstellen in den Konfigurationen A und C:

| Run | SHC-Peers |
|---|---|
| B-A run01 | `139.15.9.199`, `18.159.121.71`, `18.159.29.175`, `3.126.169.93`, … — **alle extern, alle Port 443** |
| B-C run01 | dieselben + `3.75.46.97` mit **647** statt 30 Paketen |
| E-S-A run01 | ebenso, ausschließlich extern:443 |

Einziger lokaler Verkehr: **DNS zum Pi** (der Pi ist DNS-Server), plus ARP. Kein einziges Paket SHC↔Pi außerhalb von DNS.

Das heißt: **die Telefon-App spricht den SHC nicht lokal an.** Sie läuft über die Bosch-Cloud. Der App-Effekt ist ein einzelner identifizierbarer Cloud-Endpunkt (`3.75.46.97`: 30 → 647 Pakete von B-A nach B-C).

## 41.2 Befund: Der Cloud-Link trägt kein beobachtbares Ereignissignal

SHC↔Cloud-Pakete (TLS/443) im Fenster [−5 s, +15 s] um jeden manuellen Trigger, gegen 200 zufällige Kontrollfenster desselben Runs ohne Trigger:

| Run | Trigger (Median) | Kontrolle (Median) | Kontrollspanne |
|---|---|---|---|
| E-S-A run01 | 14 | 17 | 12–46 |
| E-S-C run01 | 27 | 27 | 16–29 |
| E-M-A run01 | 12 | 12 | 10–48 |

**Kein Unterschied.** Bei E-S-A liegen die Trigger sogar leicht unter der Kontrolle. Die Ereignisse sind im Cloud-Verkehr des SHC nicht sichtbar — vermutlich, weil der SHC gebündelt und auf eigenem Takt sendet.

Einschränkung: 15 Trigger aus drei Runs, und ein Effekt könnte in aggregierter Form über längere Zeiträume bestehen. Die Aussage lautet daher **„kein per-Event-Signal nachweisbar"**, nicht „garantiert keine Information".

## 41.3 Konsequenz: zwei der fünf geplanten Feature-Sets entfallen

- **FS-A2 (ETH ohne lokalen API-Client)** hat keine Datengrundlage. In A/C existiert kein 8444-Verkehr (§37.3) und der einzige verbleibende SHC-Flow trägt kein Ereignissignal.
- **FS-A3 (Zigbee + ETH ohne API-Client)** reduziert sich damit exakt auf FS-A1 — die ETH-Seite steuert nichts bei.

Beide werden **nicht zu Feature-Sets, sondern zu einem Negativergebnis**:

> Ohne einen beim Opfer laufenden lokalen API-Client trägt der Ethernet-Beobachtungspunkt keine nachweisbare Ereignisinformation. Die ETH-basierte Ereigniserkennung setzt diese Angreiferfähigkeit zwingend voraus.

Das ist eine schärfere und besser belegte Aussage als ein schwaches fünftes Feature-Set. Damit bleiben **drei** reale Feature-Sets: FS-A1 (Zigbee), FS-A4 (ETH/8444), FS-A5 (Cross-Layer).

Und die Rolle der A/C-Aufnahmen ist damit entschieden: sie sind der **Beleg des Negativergebnisses**, kein Trainingsmaterial. 1–2 Runs je Ereignistyp genügen.

## 41.4 Detektion vs. Klassifikation

Die Frage nach `No_Event` löst sich über die Zweistufigkeit. Der Angreifer braucht im Live-Betrieb zuerst eine **Kandidatenerkennung**, und die ist bei uns keine gelernte Klasse, sondern eine Protokollregel mit gemessener Fehlerrate (§40.4):

| Detektor | Regel | FP in 24 h Leerlauf | Recall auf den Event-Runs |
|---|---|---|---|
| Zigbee | `frame_len == 52`, keine Retransmission | 12 (exakt 2-h-periodisch, filterbar) | Anker = Ereignisse in jedem Run |
| ETH/8444 | `usable_for_ids && \|signature_delta\| ≥ 100` | **0** | 22/22, 26/26, 24/24, 24/24 |

Eine gelernte `No_Event`-Klasse wäre diesen Regeln unterlegen und würde die Klassenbalance zerstören (24 h Leerlauf ergäben bei 10-s-Fenstern 8640 Negativbeispiele gegen ~20 Ereignisse). Deshalb: **`No_Event` wird keine Klasse im Klassifikationsdatensatz.** Die Live-Tauglichkeit wird stattdessen als Produkt berichtet — Detektor-FP-Rate aus den Baselines × Klassifikatorgüte aus den Event-Runs.

**Offener Punkt 130** — FS-A2/FS-A3 als Negativergebnis formulieren statt als Feature-Sets; §41.2 ist der Beleg.

**Offener Punkt 131** — Cloud-Endpunkt `3.75.46.97` als App-Marker dokumentieren; er ist der sauberste Nachweis des App-Effekts und zugleich ein Merkmal, das nie in ein Modell darf.

**Offener Punkt 132** — Detektor-Kennzahlen (FP aus B-LONG, Recall aus den Event-Runs) als eigenes Ergebnis der Arbeit führen, getrennt von der Klassifikatorgüte.

---

# §42 — Wie die Analyse zustande kam und wie sie zu wiederholen ist (31.08.2026)

## 42.1 Einordnung: das war Aufklärung, keine Pipelinestufe

Meine Auswertungen waren **einmalige Erkundung mit Wegwerf-Skripten**, um Entscheidungen zu ermöglichen — nicht Teil der Verarbeitungskette. Ihr Ergebnis ist eine *Entscheidung* (welche Feature-Sets tragfähig sind), keine Daten.

Trotzdem sollte sie wiederholt werden, aus zwei Gründen: die Zahlen müssen in der Arbeit verteidigt werden können, und meine handgeschriebenen pcap/pcapng-Parser sind nicht die autoritative Quelle — `tshark` ist es.

Der richtige Ort dafür ist **Stufe 3 der Pipeline (Traffic-/Run-Analyse und QC)** als eigenständiges Analyseskript, dessen Ausgabe ein Bericht ist, keine Featuretabelle.

## 42.2 Das Vorgehen, das dahinter steckt

Die Reihenfolge war nicht zufällig, und sie ist übertragbar:

**1. Zählen vor Deuten.** Zuerst Inventar: welche Runs existieren, wie groß, welche Dateien. Reines `ls`/`find`. Über Daten, die man nicht gezählt hat, kann man nicht argumentieren.

**2. Die billigste vorhandene Zusammenfassung lesen.** Die `qc.csv` je Run enthielt `api8444_pkts` — dort stand A/C = 0 bereits fertig drin. Ich habe **keine PCAP angefasst**, bevor die vorhandenen Kennzahlen ausgewertet waren.

**3. Der Überraschung nachgehen, nicht dem Plan.** „A/C haben null 8444-Pakete" war unerwartet und warf sofort die nächste Frage auf: was steht dann überhaupt in diesen Aufnahmen? Erst an dieser Stelle habe ich eine Ebene tiefer geschaltet.

**4. Nur dort vertiefen, wo die Überraschung sitzt.** Flow-Inventar nach `(Gegenstelle, Port)` — ausschließlich für A/C. Nicht für alle 34 Runs.

**5. Aus der Beobachtung eine falsifizierbare Frage machen.** „Nur Cloud-Verkehr auf 443" ist eine Beobachtung. „Trägt dieser Verkehr Ereignisinformation?" ist eine Hypothese, und die braucht einen **Test**, kein weiteres Hinsehen.

**6. Die Kontrolle im selben Run bilden.** Triggerfenster gegen 200 zufällige Fenster **desselben Runs**, mit Mindestabstand zu jedem Trigger. Ein Vergleich gegen einen anderen Run würde Tageszeit, Konfiguration und Netzlast mit hineinziehen.

**7. Das Werkzeug gegen bekannte Ausgabe prüfen.** Mein pcap-Parser wurde validiert, indem er für `E-W-B run01` genau **22** 52-B-Anker liefert — dieselbe Zahl, die in ihrer `zigbee_event_candidates.csv` steht. Ohne diesen Abgleich wäre keine der folgenden Zahlen belastbar gewesen.

Punkt 7 ist der wichtigste. Er kostet fünf Minuten und macht den Unterschied zwischen einer Analyse und einer Behauptung.

## 42.3 Grenzen meiner Analyse — beim Wiederholen zu beheben

- **Nur Paket- und Bytezahlen geprüft.** Der Test war „Anzahl Pakete und Bytes im Fenster". Eine feinere Struktur — Paketgrößenverteilung, Zwischenankunftszeiten, Richtungsmuster — könnte ein Signal tragen, das ein Zähler nicht sieht. Die korrekte Formulierung lautet daher: **kein Effekt in Paket-/Byteanzahl nachweisbar.**
- **15 Trigger aus drei Runs.** Dünn. Mit den fehlenden Window-Runs unter A/C wird es belastbarer.
- **Handgeschriebener Parser.** `tshark` ist die autoritative Quelle; die Wiederholung sollte darüber laufen.

## 42.4 Empfohlene Reihenfolge für die eigene Analyse

**Baselines zuerst** — und zwar aus einem inhaltlichen Grund, nicht aus Bequemlichkeit: die Baselines **definieren die Nullhypothese**. Jedes Merkmal, das später als ereignisbezogen gilt, muss sich von seiner Leerlaufverteilung unterscheiden. Wer erst Features baut und danach die Baselines ansieht, hat sich bereits darauf festgelegt, was interessant aussieht.

| Schritt | Inhalt | Ergebnis |
|---|---|---|
| **0** | **Werkzeugvalidierung.** Neue Extraktion auf `E-W-B run01` und gegen die bekannten Zahlen prüfen: 2448 ETH-Pakete, 1553 auf 8444, 988 Zigbee-Frames, 22 eindeutige 52-B-Anker. | Vertrauen in alles Weitere |
| **1** | **Inventar aller 34 Runs** in einer Tabelle: Dauer, ETH-Pakete, Zigbee-Frames, 8444-Pakete, 52-B-Anker je Knoten, Labelanzahl. | Rückgrat des QC-Kapitels |
| **2** | **Flow-Inventar je Konfiguration**: `(Gegenstelle, Port, lokal/extern)`. Getrennt für Baselines und Event-Runs. | Was der Angreifer je Config überhaupt sieht |
| **3** | **Leerlaufreferenz aus den Baselines**: je Merkmal die Verteilung ohne Ereignis. Plus `B-LONG` für Falsch-Positiv-Rate und die 2-h-Periodik. | Nullverteilung + Detektorgüte |
| **4** | **Config-Trennschärfe — nur auf Baselines.** Für jedes Merkmal AUC zwischen den Konfigurationen. | siehe unten |
| **5** | **Ereigniskontrast**: Triggerfenster gegen Kontrollfenster im selben Run, je Merkmal und Config. | echtes Eventmerkmal vs. Proxy |

## 42.5 Der beste Einzeltest: Config-Trennschärfe auf Baselines

Das ist sauberer als alles, was ich gemacht habe, und sie kann es ohne ein einziges Ereignis rechnen:

> Berechne für jedes Merkmal die AUC zwischen zwei Konfigurationen — **ausschließlich auf den Baseline-Aufnahmen**. Dort gibt es keine Ereignisse. Jede Trennschärfe, die ein Merkmal dort zeigt, ist **reiner Confound**.

Ein Merkmal mit AUC 0,88 zwischen B und D auf Leerlaufdaten kodiert die Konfiguration, Punkt. Es braucht keine weitere Diskussion und keine Abwägung gegen seinen Nutzen — es gehört nicht in ein Event-Set.

Das ist der Test, der die 11 eth0-Hintergrundmerkmale unabhängig bestätigen wird, und er liefert die Ausschlussliste mit Begründung gleich mit. Vier Baseline-Konfigurationen mit 1–4 Runs reichen dafür aus.

**Offener Punkt 133** — Analyseskript für Stufe 3 schreiben (Inventar, Flow-Inventar, Leerlaufreferenz, Config-AUC, Ereigniskontrast), Ausgabe als Bericht, nicht als Featuretabelle.

**Offener Punkt 134** — Werkzeugvalidierung gegen `E-W-B run01` als festen ersten Schritt jeder Neuimplementierung.

**Offener Punkt 135** — Den 443-Negativbefund mit feineren Merkmalen als Paket-/Bytezahl nachprüfen (Größenverteilung, IAT, Richtungsmuster), bevor er in der Arbeit als Ergebnis steht.

---

# §43 — Baseline-Analyse, vollständig aus den PCAPs (31.08.2026)

Alle Zahlen direkt aus den Rohaufnahmen mit einem eigenen PCAP/PCAPNG-Reader. **Werkzeugvalidierung vorab** gegen `E-W-B run01`: 2448 ETH-Pakete, 1553 auf Port 8444, 988 Zigbee-Frames, 22 52-B-Frames von `0x748c` — alle vier stimmen exakt mit `qc.csv` und `zigbee_event_candidates.csv` überein.

Formate: ETH = **PCAPNG, Linktype 1** (Ethernet), Zeitauflösung aus `if_tsresol`. Zigbee = **klassische PCAP, Linktype 230** (`IEEE802_15_4_NOFCS`).

## 43.1 KORREKTUR einer früheren Aussage

In §40.4 und im Artefakt steht, der ETH-Detektor habe in 24 h Leerlauf **null** Fehlauslöser. **Das ist falsch.** Die Zahl war aus der Long-Poll-Meldungszahl geschlossen, nicht aus dem Verkehr gemessen.

Gemessen: über 24 h Leerlauf feuert die Regel `|signature_delta| ≥ 100` **viermal**.

| Zeit | Signatur | \|Δ zur Leersignatur 159\| |
|---|---|---|
| +7,749 h | 604 | 445 |
| +7,757 h | 596 | 437 |
| +7,775 h | 748 | 589 |
| +7,783 h | 612 | 453 |

Alle vier fallen in ein Fenster von 35 Sekunden und decken sich zeitlich exakt mit den Long-Poll-Meldungen bei +7,757 h und +7,783 h (3 × `SoftwareUpdate`, 2 weitere).

**Die Auslöser sind also keine Detektorfehler, sondern echte API-Auslieferungen** — nur eben keine Sensorereignisse. Das ist die präzisere und für die Arbeit wertvollere Aussage:

> Der ETH-Detektor erkennt *Auslieferungen*, nicht *Sensorereignisse*. In 24 Stunden Leerlauf feuerte er viermal, jedes Mal korrekt auf eine reale Meldung des SHC (Firmware-Update). Kein einziger Auslöser war unerklärt.

Die vier Signaturwerte (604, 596, 748, 612) liegen **außerhalb** der bekannten Sensorsignaturen (376/378/426/432). Eine nachgelagerte Prüfung auf bekannte Signaturwerte würde sie verwerfen.

Zusätzlich: **74 Streams mit Signatur 221** (Fehlerantwort), alle im letzten Zeitfenster +23,965 bis +23,991 h — das ist der Abbau der Aufnahme. `|Δ| = 62` liegt unter der Schwelle, sie feuern korrekt nicht.

## 43.2 Bestand und Grunddaten

| Config | Run | ETH-Pkt | Dauer s | ETH-Byte | 8444 | SHC ges. | SHC lokal | ZB-Frames |
|---|---|---|---|---|---|---|---|---|
| B-A | run01 | 907 | 896,1 | 97 946 | 0 | 856 | 12 | 554 |
| B-A | run02 | 734 | 890,1 | 86 570 | 0 | 688 | 12 | 568 |
| B-B | run01 | 1919 | 897,6 | 421 295 | 1062 | 1918 | 1074 | 655 |
| B-B | run02 | 1921 | 895,6 | 454 777 | 1052 | 1901 | 1072 | 548 |
| B-B | run03 | 1757 | 890,1 | 410 513 | 1058 | 1743 | 1070 | 592 |
| B-B | run04 | 1783 | 892,0 | 411 807 | 1059 | 1747 | 1071 | 598 |
| B-C | run01 | 1532 | 891,6 | 235 252 | 0 | 1475 | 12 | 616 |
| B-D | run01 | 2530 | 896,3 | 553 519 | 1066 | 2508 | 1078 | 607 |
| B-D | run02 | 2366 | 895,4 | 544 555 | 1070 | 2357 | 1082 | 549 |
| B-LONG | run01 | 202 446 | 86 399,9 | 55 459 543 | 107 157 | 201 214 | 108 357 | 56 123 |
| B-SESSION | run01 | 2258 | 897,7 | 531 505 | 1058 | 2236 | 1070 | 596 |
| B-SESSION | run02 | 2283 | 893,1 | 532 804 | 1060 | 2275 | 1072 | 598 |

Die kurzen Baselines sind mit 890–898 s praktisch gleich lang; `B-LONG` misst 86 399,9 s = exakt 24 h.

**Lokaler SHC-Verkehr ohne API-Client: exakt 12 Pakete** (B-A, B-C) — das ist ausschließlich DNS zum Pi. Mit API-Client: 1070–1082, also 8444 plus dieselben ~12 DNS-Pakete.

## 43.3 Flow-Inventar: was der Angreifer je Config sieht

SHC-Gegenstellen, Pakete pro Run normiert:

| Gegenstelle | Port | B-A | B-B | B-C | B-D | B-SESSION | Charakter |
|---|---|---|---|---|---|---|---|
| `192.168.4.1` | 8444 | 0 | 1058 | 0 | 1068 | 1059 | **lokal**, nur mit API-Client |
| `192.168.4.1` | 53 | 12 | 14 | 12 | 12 | 12 | lokal, DNS |
| `3.75.46.97` | 443 | 32 | 32 | **647** | **624** | **544** | extern — **App-Marker** |
| `139.15.9.199` | 443 | 360 | 370 | 360 | 360 | 360 | extern, konstant |
| `18.159.121.71` | 443 | 176 | 176 | 176 | 175 | 175 | extern, konstant |
| `3.126.169.93` | 443 | 54 | 45 | 69 | 52 | 15 | extern, schwankend |

Zwei klare Gruppen: eine **konstante Cloud-Grundlast** (`139.15.9.199` mit exakt ~360 Paketen pro Run in jeder Konfiguration) und **ein einziger Endpunkt, der die App trägt**.

## 43.4 Der App-Effekt, innerhalb eines Runs gemessen

`B-SESSION` hat `app_open`/`app_close` als Labels. Paketrate zum SHC, nach Phase:

| Run | Phase | Dauer s | Pkt/s gesamt | davon `3.75.46.97` | davon `:8444` |
|---|---|---|---|---|---|
| run01 | vor | 67 | 2,23 | **0,04** | 1,17 |
| run01 | während | 185 | 4,41 | **2,60** | 1,19 |
| run01 | nach | 651 | 1,95 | **0,07** | 1,19 |
| run02 | vor | 68 | 2,33 | **0,04** | 1,15 |
| run02 | während | 184 | 4,57 | **2,78** | 1,19 |
| run02 | nach | 651 | 1,96 | **0,07** | 1,19 |

Zwei Ergebnisse, beide in zwei unabhängigen Runs repliziert:

1. **Der App-Effekt ist ein Faktor ~65 auf genau einem Cloud-Endpunkt** und verdoppelt die SHC-Gesamtrate.
2. **Der 8444-Kanal bleibt vollkommen unberührt** — 1,15 bis 1,19 Pkt/s in allen drei Phasen. Der App-Zustand beeinflusst den Long-Poll nicht.

Punkt 2 ist für FS-A4 wichtig: Merkmale, die **auf den 8444-Verkehr eingeschränkt** sind, haben keinen App-Confound. Nur Merkmale über *allen* eth0-Verkehr fangen ihn ein — genau die elf ABL-11-Merkmale.

## 43.5 Zigbee-Grundlast ist konfigurationsunabhängig

Frames pro Stunde, über alle Runs der jeweiligen Config:

| Config | 3 B (ACK) | `0x748c` | `0x0000` | `0x7995` |
|---|---|---|---|---|
| B-A | 898 | 513 | 491 | 356 |
| B-B | 978 | 547 | 501 | 386 |
| B-C | 1008 | 530 | 510 | 426 |
| B-D | 923 | 515 | 513 | 374 |
| B-LONG | 937 | 524 | 502 | 375 |
| B-SESSION | 973 | 533 | 509 | 396 |

Die Streuung liegt im Bereich der Run-zu-Run-Varianz, und `B-LONG` (24 h, beste Schätzung) liegt jeweils mittig. **Die Funkebene wird von App und API-Client nicht berührt** — empirisch belegt, und genau die Voraussetzung dafür, dass FS-A1 über alle vier Konfigurationen hinweg trainiert werden darf.

Struktur je Knoten: `0x748c` sendet fast nur 10-B-Polls (~519/h ≈ alle 6,9 s), `0x7995` ~342/h (≈ alle 10,5 s). Der Koordinator `0x0000` dominiert mit 45 B (~226/h) und 49 B (~245/h).

## 43.6 Detektor-Nullrate auf der Funkseite

52-B-Anker in den Baselines:

- **Alle elf kurzen Baselines: null.**
- **B-LONG: 12**, ausschließlich von `0x748c`, im exakten 2,00-Stunden-Takt (+1,96 h, +3,96 h, … +23,96 h).
- **`0x7995` erzeugt in 24 h Leerlauf keinen einzigen 52-B-Frame.**

Keiner der 12 hat ein Gegenstück im Long-Poll — der SHC leitet den periodischen Report nicht weiter. Bei 15-Minuten-Runs beträgt die Trefferwahrscheinlichkeit 12,5 %; dass alle elf kurzen Baselines null zeigen, ist damit unauffällig.

## 43.7 Long-Poll-Zyklus als ETH-Nullverteilung

| Config | Streams | Median Dauer | Median Server-Payload | Signaturen |
|---|---|---|---|---|
| B-B | 119 | 31,16 s | 5794 B | 159 × 115 |
| B-D | 60 | 31,16 s | 5794 B | 159 × 58 |
| B-SESSION | 60 | 31,16 s | 5794 B | 159 × 57, 922 × 1 |
| B-LONG | 2833 | 31,15 s | 5794 B | 159 × 2754, 221 × 74, je 1 × 604/596/748/612 |

Der Median der Server-Payload-Summe ist **5794 B = 5635 + 159** — die Identität aus §28.9a bestätigt sich exakt auf den Leerlaufdaten.

**Methodischer Hinweis:** Streams nur über den Client-Port zu schlüsseln ist bei langen Aufnahmen falsch — Ports werden wiederverwendet. Port-basiert ergaben sich 2551 Streams, SYN-basiert 2833. Nur die SYN-basierte Zahl passt zum 31-s-Takt (86 400 / 2833 = 30,5 s). In der Pipeline übernimmt `tcp.stream` von tshark diese Aufgabe korrekt.

**Offener Punkt 136** — §40.4 und das Artefakt korrigieren: ETH-Detektor feuert 4× in 24 h, nicht 0×; alle vier sind erklärte API-Auslieferungen (Firmware-Update).

**Offener Punkt 137** — Zweistufigkeit ergänzen: nach der Detektion eine Prüfung auf **bekannte Sensorsignaturen** (376/378/426/432), sonst werden Nicht-Sensor-Auslieferungen mitklassifiziert.

**Offener Punkt 138** — Streams SYN-basiert bilden, nicht portbasiert.

---

# §44 — Nachanalyse der Handy-Konfigurationsserie (B01–B06, E01–E06)

Eigene Auswertung direkt aus den PCAPs, unabhängig von den mitgelieferten JSONs. Parser wie in §43 validiert. **Kein Port 8444 in der gesamten Serie** — sie stammt aus der Zeit vor dem lokalen API-Client.

## 44.1 Was sich bestätigt

| Aussage im MD | Eigene Messung |
|---|---|
| B01/B02/B04: 682 / 671 / 676 Pakete | **exakt bestätigt** |
| Netzmodus wirkungslos | bestätigt: gleiche Paketzahl, gleiche Takte, gleiches Größenalphabet |
| „Paketgrößen ~24 vs ~50" | Anzahl **verschiedener** Framegrößen: 24 / 27 / 25 gegen 50 / 49 / 52 |
| Takte 10,0 / 20,2 / 20,5 / 90 / ~300 s | gemessen 9,98 / 19,94 / 20,48 / 90,01 / 300,28 s |
| Längste Sendepause 9,98 s | exakt bestätigt |
| Push-Kanal 90 s (App zu) → 20,2 s (App offen) | bestätigt, Endpunkt `3.75.46.97` |
| Große TLS-Records nur bei offener App | bestätigt: 915-B-Frames 19–23 je Run nur bei App offen, null bei App zu |
| Endpunkt-IPs rotieren | bestätigt |
| Δ Zigbee → eth0 ≈ 0,02 s bei offener App | gemessen 0,012–0,024 s (Median je Gruppe) |
| App zu ist ereignisblind | bestätigt: Δ 2,09–3,56 s, Volumen 462 B = Kontrollmedian 462 B |
| Fenster: ~6,4 kB / ~3,7 kB gegen ~1,7 kB | gemessen 6555 / 3712 / 1739 B (E02) |
| Fenster: 1–2 Frames à 52 B | bestätigt: `52;52` 21×, `52` 26× von 60 |
| Motion: 8-Frame-Burst `52;51;43;43;52;51;43;43` | bestätigt: 11 von 24 exakt dieses Muster |
| Zigbee-Takte 7,50 s / 15,0 s | bestätigt |
| B06: Poll-Kette 119 von 119 exakt 7,50 s | **exakt bestätigt**, min 7,484 max 7,526 |

Zur Doppelnennung „844 / 915 B": das ist **dieselbe Sache auf zwei Ebenen**. 915 B Frame − 14 (Ethernet) − 20 (IP) − 32 (TCP mit Optionen) − 5 (TLS-Record-Header) = 844 B TLS-Record. Kein Widerspruch.

## 44.2 Was nicht stimmt

**1. Die Volumenangaben und der Faktor 3,8.**

| Maß | Klasse A (App zu) | Klasse B (App offen) | Faktor |
|---|---|---|---|
| Pakete/min | 45,5 | 75,8 | 1,66 |
| Frame-Bytes/min | 6,06 kB | 13,42 kB | **2,21** |
| TCP-Payload/min | 3,03 kB | 8,38 kB | **2,77** |

Das MD nennt „~2,7 kB/min" und „~10 kB/min (×3,8)". Weder die Absolutwerte noch der Faktor sind aus den PCAPs reproduzierbar. Die Richtung stimmt, die Zahl nicht. **Für die Arbeit: Faktor ~2,2 (Frame-Bytes) bzw. ~2,8 (Nutzlast), nicht 3,8.**

**2. „motion ~0,5 kB" ist falsch.**

Gemessen im 10-s-Fenster ab dem Zigbee-Anker: E05 **3313 B**, E06 **2990 B** — deutlich *über* dem Kontrollmedian (564 bzw. 1930 B), nicht darunter. Vermutliche Ursache des MD-Werts: das Fenster wurde vom **Label** aus gelegt statt vom Zigbee-Anker, und wegen der Labelverzögerung (siehe 44.3) lag es neben dem Ereignis.

**3. Die Hardware-Sperre ist NICHT belegt.**

Das MD schreibt: „12 von 30 Bewegungs-Triggern erzeugten wegen der ~180-s-Sperre keinen Zigbee-Frame — die Sperre ist damit direkt im Datensatz belegt."

Erstens hängt die Zahl vollständig am Auswertefenster:

| Fenster | Trigger ohne Zigbee-Frame |
|---|---|
| [−2 s, +15 s] | 14 / 30 |
| [−60 s, +60 s] | 8 / 30 |
| gesamter Run | **6 / 30** |

Zweitens, und entscheidend: **alle Abstände zwischen aufeinanderfolgenden Motion-Triggern liegen zwischen 224 s und 844 s**, der kleinste bei 224,4 s. Jeder einzelne liegt damit deutlich über der ~180-s-Sperre. Die geplante Taktung kann die Ausfälle also nicht erklären.

Was die Daten stattdessen zeigen: in den Runs ohne Eventframes läuft der Melder mit **Leerlauf-Pollrate** (3,7–4,2 Polls/min ≈ 15-s-Takt), in den Runs mit Eventframes mit 11–15 Polls/min. Der Sensor war also *untätig*, nicht *blockiert-aber-ausgelöst*.

Eine **retriggerbare** Sperre, die durch das Zurückgehen zum Laptop ständig erneuert wird, wäre eine plausible Erklärung — aber sie ist mit diesen Daten **nicht bewiesen**. Die Formulierung „direkt im Datensatz belegt" ist nicht haltbar und sollte ersetzt werden durch: *14 von 30 Triggern erzeugten im engen Auswertefenster keinen Zigbee-Frame; die geplanten Abstände (≥ 224 s) schließen die nominale 180-s-Sperre als Ursache aus.*

**4. Die Erklärung für B06 ist umgekehrt.**

Das MD sagt, B06 habe ~10 % weniger Zigbee-Frames, und das liege „ausschließlich in den stoßweisen Wartungskomponenten". Tatsächlich liegt der Unterschied in den **Polls**: B06 hat 120 Polls von `0x748c`, die übrigen Runs 131–141.

Bei 894,8 s Aufnahme und 7,502 s Takt sind **119,3 Polls das Sollverhalten**. B06 trifft das exakt; die anderen Runs haben 11–21 **zusätzliche** Polls, sichtbar als Minimal-IATs von 0,49 s — also Poll-Wiederholungen.

Nicht B06 fehlen Frames, sondern den anderen Runs kommen welche hinzu. Das **stärkt** die Schlussfolgerung (Bluetooth stört nicht), aber die Begründung im MD ist falsch.

## 44.3 Neue Befunde, die im MD fehlen

**Labelverzögerung bei Motion ist gravierend.** Versatz zwischen Motion-Label und nächstem Zigbee-Eventframe: Median +0,84 s, **Spanne −113,7 s bis +97,6 s**. Zum Vergleich der Fensterkontakt: Median +0,34 s, Spanne −22,2 bis +7,2 s.

Ursache ist das Aufnahmeprotokoll: erst durchs Sichtfeld gehen, dann zum Laptop zurück und ENTER drücken. Jede Motion-Auswertung dieser Serie über ein enges Fenster ist dadurch unzuverlässig. Für die neue Serie ist das gelöst, weil dort der Zigbee-Anker die Zeitreferenz ist und nicht das Label.

**Serienübergreifende Konstanten.** Zwei Endpunkte verhalten sich in dieser Serie *und* in den neuen B-Baselines identisch:

- `139.15.9.199` liefert **exakt 360 Pakete je 15-Minuten-Run — in jeder Konfiguration beider Serien**, Takt 9,98 s.
- `3.75.46.97` ist der App-Marker: hier 30 Pakete bei App zu (90-s-Takt) gegen 468–525 bei App offen (20-s-Takt); in der neuen Serie 32 gegen 624–647.

Das ist eine starke, unabhängige Bestätigung des App-Confounds aus §43 — über zwei Aufnahmeserien und einen Monat Abstand hinweg.

**Der App-Marker ist ein SHC-Kanal, kein Telefonverkehr.** Auch im Flugmodus (B01) hält der SHC diesen Kanal mit 90-s-Takt. Das Telefon ist auf eth0 nie sichtbar; die geöffnete App **erhöht den Keepalive-Takt des SHC** von 90 s auf 20 s. Die mechanistische Erklärung im MD („App-Polling läuft über die Cloud") ist damit im Ergebnis richtig, in der Zuschreibung aber ungenau.

**Offener Punkt 139** — Volumenangaben im MD korrigieren: Faktor 2,2 (Frame-Bytes) bzw. 2,8 (Nutzlast), nicht 3,8; „motion ~0,5 kB" ersetzen durch ~3,0–3,3 kB.

**Offener Punkt 140** — Die Aussage zur 180-s-Sperre streichen bzw. umformulieren; sie ist mit dieser Serie nicht belegbar.

**Offener Punkt 141** — B06-Begründung umdrehen: nicht weniger Wartungsframes, sondern keine Poll-Wiederholungen.

**Offener Punkt 142** — Die serienübergreifende Konstanz von `139.15.9.199` (360 Pakete/Run) und `3.75.46.97` (App-Marker) als eigenständigen Beleg in die Arbeit aufnehmen.

---

# §45 — Rekonstruktion des Versuchsplans der Handy-Konfigurationsserie

Aufnahmetag: **17.07.2026**, 07:54–14:44 UTC (09:54–16:44 CEST), eine durchgehende Sitzung. Die Konfiguration steckt ausschließlich in den Dateinamen; die mitgelieferten JSONs sind reine tshark-Paketdumps ohne Metadaten. Alles Folgende ist aus Dateinamen, `labels.csv` und den PCAPs rekonstruiert.

## 45.1 Baselines B01–B06 (je 1 Run, ~15 min, kein Ereignis)

| ID | Netzmodus | App | BT | Dauer | eth0-Pakete | kB/min | 915-B | `3.75.46.97` | `139.15.9.199` | Zigbee |
|---|---|---|---|---|---|---|---|---|---|---|
| B01 | Flugmodus | zu | aus | 890,6 s | 682 | 6,08 | 0 | 30 | 360 | 607 |
| B02 | LTE | zu | aus | 892,9 s | 671 | 6,03 | 0 | 32 | 360 | 636 |
| B03 | LTE | **offen** | aus | 895,9 s | 1163 | 13,77 | 23 | 525 | 360 | 580 |
| B04 | WLAN | zu | aus | 890,1 s | 676 | 6,07 | 0 | 30 | 360 | 605 |
| B05 | WLAN | **offen** | aus | 898,9 s | 1119 | 13,19 | 22 | 472 | 360 | 575 |
| B06 | WLAN | **offen** | **an** | 891,8 s | 1112 | 13,30 | 19 | 468 | 360 | 522 |

**Welcher Vergleich trägt welchen Schluss:**

| Kontrast | Runs | konstant gehalten | Aussage |
|---|---|---|---|
| Netzmodus | B01 / B02 / B04 | App zu, BT aus | Flug vs. LTE vs. WLAN |
| App-Zustand | B02 vs. B03 (LTE), B04 vs. B05 (WLAN) | Netz, BT | zwei unabhängige Replikate |
| Bluetooth | B05 vs. B06 | WLAN, App offen | ein einziger Kontrast |

**Nicht getestete Zellen:** 6 von 3 × 2 × 2 = 12 Kombinationen. Es fehlen u. a. Flugmodus + App offen, und BT-an in jeder anderen Zelle als WLAN/App-offen. Bluetooth ruht damit auf **einem** Vergleich (B05/B06); die Netzmodus- und App-Aussagen sind mehrfach abgesichert.

**QC-Befund B01:** `labels.csv` enthält für B01 **zwei** `capture_start`/`capture_end`-Paare (07:54:14/08:09:18 und 08:05:49/08:20:52). Das PCAP läuft 08:05:53–08:20:44, gehört also zum **zweiten** Versuch. Der erste ist ein Abbruch, dessen Labels stehen geblieben sind. Beim Auswerten muss für B01 das spätere Paar genommen werden, sonst liegt das Fenster 12 min daneben.

## 45.2 Events E01–E06 (je 10 Runs à ~152 s)

| ID | Ereignis | Netzmodus | App | BT | Runs | Aktion je Run |
|---|---|---|---|---|---|---|
| E01 | Fenster | Flugmodus | **zu** (aus PCAP bestimmt) | aus | 10 | `window_open` + `window_close` |
| E02 | Fenster | LTE | offen | aus | 10 | `window_open` + `window_close` |
| E03 | Fenster | WLAN | offen | **an** | 10 | `window_open` + `window_close` |
| E04 | Bewegung | Flugmodus | **zu** (aus PCAP bestimmt) | aus | 10 | `motion_trigger` |
| E05 | Bewegung | LTE | offen | aus | 10 | `motion_trigger` |
| E06 | Bewegung | WLAN | offen | **an** | 10 | `motion_trigger` |

Insgesamt 30 × `window_open`, 30 × `window_close`, 30 × `motion_trigger`.

**App-Zustand bei E01/E04 ist im Dateinamen nicht kodiert** (`E01_event-window_network-flight_bt-off` — kein `app-`-Token). Aus den PCAPs eindeutig **App zu**:

| | 915-B-Frames | `3.75.46.97` |
|---|---|---|
| Baseline App zu | 0 | 2,0–2,2 Pkt/min |
| Baseline App offen | 19–23 je 15 min | 31–35 Pkt/min |
| **E01 (10 Runs)** | **0** | **1,2–4,3 Pkt/min** |
| **E04 (10 Runs)** | **0** | **1,3–4,3 Pkt/min** |
| E02/E03/E05/E06 | 0–5 je 2,5 min | 27–141 Pkt/min |

## 45.3 Zeitliches Design

| Serie | Aktion im Run | Halte-/Auslösezeit | Pause zwischen Runs |
|---|---|---|---|
| E01 | Auf bei +20…130 s | Auf→Zu 20,0–26,5 s (Median 22,3) | **0,0–0,1 s** (back-to-back) |
| E02 | Auf bei +21…50 s | 20,9–22,6 s (Median 21,6) | 0,0–0,1 s |
| E03 | Auf bei +22…63 s | 21,1–28,2 s (Median 21,7) | 0,0–0,1 s |
| E04 | Trigger bei +37…127 s | — | 75–165 s |
| E05 | Trigger bei +35…90 s | — | 72–115 s |
| E06 | Trigger bei +34…99 s | — | 72–137 s |

Abstand Trigger→Trigger bei Bewegung: E04 227–317 s, E05 225–281 s, E06 224–286 s — **durchgehend über der nominalen 180-s-Sperre** (vgl. §44.2 Punkt 3).

## 45.4 Sensorzuordnung im Zigbee-Kanal

| Serie | 52-B-Frames | 51-B-Frames | Quelle |
|---|---|---|---|
| E01/E02/E03 | 38 / 42 / 42 | 3 / 2 / 2 | 52 B von `0x748c` (Fenster), die wenigen 51 B von `0x7995` |
| E04/E05/E06 | 12 / 13 / 14 | 13 / 17 / 16 | **alle** von `0x7995` (Bewegung) |

Die 2–3 51-B-Frames in den Fensterserien sind Fremdauslösungen des Bewegungsmelders (Versuchsperson im Raum) — geringe, aber vorhandene Kontamination der Fensterklasse.

## 45.5 Rekonstruktions-Artefakt: der ~300-s-Dienst alterniert

Die odd/even-Struktur in E01–E03 (ungerade Runs ~140 eth0-Pakete, gerade ~87) ist **kein** Konfigurationseffekt. Der Unterschied stammt vollständig von einem periodischen Cloud-Dienst (in E01 z. B. `52.59.149.46`, 38–45 Pakete, plus DNS an `192.168.4.1`):

| Serie | Runs mit Dienst-Session | Muster |
|---|---|---|
| E01 | 5/10 | 1,0,1,0,1,0,1,0,1,0 |
| E02 | 5/10 | 1,0,1,0,1,0,1,0,1,0 |
| E03 | 5/10 | 0,1,0,1,0,1,0,1,0,1 |
| E04 | 4/10 | unregelmäßig |
| E05 | 4/10 | unregelmäßig |
| E06 | 5/10 | unregelmäßig |

Erklärung: Dienstperiode ~300 s, Runlänge ~152 s. In E01–E03 laufen die Runs **lückenlos** hintereinander (Pause 0,0–0,1 s) → der Dienst trifft exakt jeden zweiten Run. In E04–E06 liegen 72–165 s Pause dazwischen → die Phase verschiebt sich, das Muster wird unregelmäßig.

**Konsequenz:** Bei Runlängen im Bereich der Dienstperioden ist die reine eth0-Paketzahl je Run zweigipflig und darf **nicht** als Konfigurationsmerkmal interpretiert werden. Für die neue Serie ist das relevant: entweder Runs deutlich länger als die längste Periode (≥ 300 s) wählen oder die periodischen Dienste explizit herausrechnen.

**Offener Punkt 143** — B01-Doppellabel in der QC dokumentieren (erstes `capture_start`/`capture_end`-Paar ist ein Abbruch).

**Offener Punkt 144** — Im Kapitel klarstellen, dass in der **Eventserie** Netzmodus, App-Zustand und Bluetooth **konfundiert** sind (Flug↔App zu↔BT aus, LTE↔App offen↔BT aus, WLAN↔App offen↔BT an). Die Trennung der drei Faktoren leisten ausschließlich die Baselines.

**Offener Punkt 145** — Zweigipflige Paketzahl je Run (periodischer Dienst vs. Runlänge) als Aufnahmeartefakt benennen; Runlänge der neuen Serie darauf prüfen.

---

# §46 — Feldauswahl für das Baseline-Analyseskript (eth0 + Zigbee)

## 46.1 Der Begründungsrahmen

Fünf Kriterien, in dieser Reihenfolge. Jedes Feld muss alle fünf passieren; damit ist die Auswahl eine **Ableitung**, keine Geschmacksentscheidung.

1. **Beobachtbarkeit unter dem Angreifermodell.** Passiver Mitschnitt, kein Schlüsselmaterial. Zulässig ist nur, was ohne Entschlüsselung im Klartext steht. Das schließt Nutzdaten *konstruktionsbedingt* aus, nicht aus Vorsicht.
2. **Standardverankerung.** Jedes Feld ist ein Header-Feld eines veröffentlichten Standards (IEEE 802.15.4-2015, ZigBee PRO NWK, RFC 791/793, RFC 8446) oder eine im Linktype deklarierte Metainformation. Keine Ad-hoc-Konstrukte.
3. **Rolle vs. Merkmal.** Identifikatoren (MAC, IP, PAN-ID, Kurzadressen, EUI-64) dürfen **zuordnen** (welcher Knoten, welcher Kanal), aber nie **klassifizieren**. Sonst lernt das Modell das Testbed statt das Ereignis.
4. **Extraktion vs. Aggregation.** Stufe 1 speichert Rohfelder pro Paket, unverändert. Alle Statistiken entstehen erst in Stufe 2 über Fenster. So ist jede Kennzahl auf Pakete zurückführbar und die Extraktion muss bei jeder Merkmalsänderung nicht wiederholt werden.
5. **Negativdokumentation.** Was strukturell nicht verfügbar ist, wird benannt und begründet, nicht stillschweigend weggelassen.

## 46.2 eth0 — Pflichtfelder

Linktype 1 (Ethernet), Container **PCAPNG** → `if_tsresol` aus dem IDB lesen, sonst falsche Zeitbasis.

| Feld | tshark | Rolle in der Baseline |
|---|---|---|
| Zeitstempel | `frame.time_epoch` | Takt, IAT, Fensterbildung |
| Frame-Länge on-wire | `frame.len` | Volumen; **nicht** `cap_len` |
| Capture-Länge | `frame.cap_len` | Snaplen-QC: gemessen B-B/run01 **0 von 1919 trunkiert** |
| MAC src/dst | `eth.src` / `eth.dst` | Rollenzuordnung SHC ↔ Pi, Richtung — kein Merkmal |
| IP src/dst | `ip.src` / `ip.dst` | Kanal-/Endpunktzuordnung — kein Merkmal (IPs rotieren) |
| Protokoll | `ip.proto` | Filter |
| IP-Gesamtlänge | `ip.len` | Kreuzprobe gegen `frame.len` (Padding, VLAN) |
| Ports | `tcp.srcport` / `tcp.dstport` | **Kanaldefinition**: 8444 = lokaler API-Client, 443 = Cloud. B-B/run01: 1062 vs. 844 Pakete |
| Stream-ID | `tcp.stream` | Sitzungsbildung — **SYN-basiert**, nie portbasiert (§43.7) |
| TCP-Flags | `tcp.flags` | Sitzungsgrenzen. B-B/run01: 32 SYN, 32 SYN-ACK, 64 FIN-ACK, 67 RST |
| Nutzlastlänge | `tcp.len` | der eigentliche Signalträger (597-B-Marker, Signaturlängen) |
| Retransmissions | `tcp.seq`, `tcp.analysis.retransmission` | Wiederholungen dürfen nicht als Ereignis gezählt werden |
| TLS-Record-Typ | `tls.record.content_type` | Klartext trotz Verschlüsselung. Gemessen: 22 Handshake, 20 CCS, 23 AppData, 21 Alert |
| TLS-Record-Länge | `tls.record.length` | Records ≠ TCP-Segmente: 32 von 308 AppData-Segmenten enthalten nicht genau einen Record |
| DNS | `dns.qry.name` (Port 53) | **nur zur Erklärung** der IP-Rotation, nie als Merkmal |

Abgeleitet in Stufe 2: Richtung, IAT je Kanal, Fensteraggregate.

## 46.3 Zigbee — Pflichtfelder

Linktype **230 = IEEE802_15_4_NOFCS**, klassisches PCAP (µs). Gilt für die alte *und* die neue Serie.

| Feld | tshark | Rolle in der Baseline |
|---|---|---|
| Zeitstempel | `frame.time_epoch` | Anker, Poll-Takt, IAT |
| Frame-Länge | `frame.len` / `wpan.frame_length` | trägt die Semantik: 52 = IAS Zone Status Change, 51/43 = Folgeframes, 10 = Data Request, 3 = ACK |
| MAC-FCF | `wpan.frame_type`, `wpan.security`, `wpan.ack_request`, `wpan.pending`, `wpan.pan_id_compression`, `wpan.dst_addr_mode`, `wpan.src_addr_mode`, `wpan.version` | trennt Daten / ACK / Command / Beacon; `pending` erklärt die Poll-Kette |
| MAC-Sequenznummer | `wpan.seq_no` | MAC-Retransmissions und Duplikate |
| Adressen | `wpan.dst_pan`, `wpan.src16`, `wpan.dst16`, `wpan.src64` | Knotenrolle (`0x748c`, `0x7995`, `0x0000`) — kein Merkmal |
| NWK-Header | `zbee_nwk.frame_type`, `zbee_nwk.radius`, `zbee_nwk.seq_no`, `zbee_nwk.src`, `zbee_nwk.dst` | Klartext; NWK-Route kann von der MAC-Strecke abweichen |
| **NWK-Frame-Counter** | `zbee_sec.counter` | Klartext, streng monoton je Gerät → **Aufnahmevollständigkeit** |
| **NWK-Quell-EUI-64** | `zbee_sec.src64` | Klartext, Geräteidentität ohne Schlüssel — nur Zuordnung, kein Merkmal, nicht abdrucken |

## 46.4 Der Frame-Counter als eigenständiges QC-Maß (neu gemessen)

Der ZigBee-NWK-Sicherheitsheader liegt im Klartext vor, auch ohne Netzwerkschlüssel: Key-ID = 1 (Netzwerkschlüssel), Extended Nonce gesetzt, 32-Bit-Frame-Counter, EUI-64 des Senders. Der Counter ist je Gerät monoton. Daraus zwei Kennzahlen **ohne jede Ground Truth**:

- **Lücke** im Counter = Frame gesendet, aber vom Sniffer nicht empfangen → Verlustrate der Aufnahme
- **Doppelter** Counter = Retransmission desselben Frames → keine zwei Ereignisse

Messung über alle elf kurzen Baselines (nur NWK-gesicherte Datenframes):

| Run | Koordinator (n / dup / Lücken) | `0x7995` | `0x748c` |
|---|---|---|---|
| B-A run01 | 123 / 0 / 1 | 5 / 0 / 0 | 2 / 0 / 0 |
| B-A run02 | 121 / 0 / 0 | 10 / 0 / 0 | — |
| B-B run01 | 130 / 3 / 1 | 9 / 0 / 1 | 5 / 0 / 0 |
| B-B run02 | 122 / 0 / 2 | 8 / 0 / 0 | — |
| B-B run03 | 119 / 0 / 5 | 10 / 0 / 0 | 2 / 0 / 0 |
| B-B run04 | 126 / 0 / 2 | 9 / 0 / 1 | 2 / 0 / 0 |
| B-C run01 | 127 / 0 / 0 | 12 / 0 / 0 | 2 / 0 / 0 |
| B-D run01 | 131 / 3 / 1 | 10 / 0 / 0 | 2 / 0 / 0 |
| B-D run02 | 124 / 0 / 0 | 7 / 0 / 0 | — |
| B-SESSION run01 | 124 / 0 / 0 | 10 / 0 / 0 | 2 / 0 / 0 |
| B-SESSION run02 | 128 / 0 / 0 | 10 / 0 / 0 | 1 / 0 / 0 |

Verlust 0–5 Frames je Run, ausschließlich beim Koordinator (dem sendestärksten Knoten); bei den beiden Sensoren höchstens 1. **Die Sensorpfade sind praktisch verlustfrei aufgezeichnet** — das ist die Aussage, die eine Baseline-Analyse belegen muss, und sie kommt hier aus den Daten selbst statt aus der API.

## 46.5 Strukturell nicht verfügbar (muss im Text stehen)

| Nicht verfügbar | Grund |
|---|---|
| `wpan.fcs`, FCS-Fehlerrate | Linktype 230 deklariert **keine** FCS. Ein `wpan.fcs_ok` in einem tshark-Dump ist deshalb **keine** unabhängige Prüfung. `zb_bad_fcs_count` ist strukturell immer 0 |
| RSSI, LQI, Kanal | Kein Pseudo-Header im Linktype; das Aufnahmeformat trägt keine PHY-Metadaten |
| APS-/ZCL-Ebene, Clusterinhalte | ohne Netzwerkschlüssel nicht lesbar — genau die Annahme des Angreifermodells |
| TLS-Klartext | verschlüsselt; nur Record-Typ und -Länge sind sichtbar |

## 46.6 Explizit ausgeschlossen (verfügbar, aber unzulässig)

| Quelle | Grund |
|---|---|
| Mit Netzwerkschlüssel entschlüsselte Zigbee-Nutzdaten | Nur Ground Truth. Nie im Entscheidungspfad, Schlüsselwert nicht abdrucken |
| Bosch-API / Long-Poll-Semantik | Nur Ground Truth |
| MAC, IP, PAN-ID, Kurzadressen, EUI-64 **als Merkmal** | identifizieren das Testbed, generalisieren nicht |
| Endpunkt-IPs als Merkmal | rotieren durch DNS-Lastverteilung (§44) |

**Offener Punkt 146** — NWK-Frame-Counter-QC (Lücken/Duplikate je Gerät) fest ins Baseline-Analyseskript aufnehmen; ersetzt eine API-gestützte Vollständigkeitsprüfung.

**Offener Punkt 147** — In der Arbeit festhalten, dass `wpan.fcs_ok` bei Linktype 230 keine Aussage trägt (Fehlerquelle, wenn aus tshark-Dumps übernommen).

---

# §47 — Korrekturen zu §46 und geprüfte Feldliste

## 47.1 SICHERHEIT: Der Netzwerkschlüssel steht in den tshark-JSONs

`oldhandyconfigcaptures/zigbee/event/zigbee.json` enthält in **jedem** Frame:

```
zbee.sec.key            = <16 Byte Netzwerkschlüssel>
zbee.sec.decryption_key = "Bosch Zigbee Network Key"
```

Ursache: die JSONs wurden mit installiertem Schlüssel erzeugt; tshark schreibt den verwendeten Entschlüsselungsschlüssel in die Ausgabe. **Jeder tshark-JSON-/CSV-Export, der mit installiertem Schlüssel erzeugt wurde, enthält den Schlüssel im Klartext.**

Konsequenzen:
- Solche Dateien dürfen weder in den Anhang der Arbeit noch in ein öffentliches Repo.
- Für den Angreiferzweig ohnehin unzulässig: mit Schlüssel erzeugte Dumps verletzen das Angreifermodell.
- Regel für die Pipeline: Extraktion für den Angreiferzweig **ohne** installierten Schlüssel ausführen (`-o uat:zigbee_pc_keys:` leeren bzw. separates Profil). Ground-Truth-Extraktion getrennt, in einem Verzeichnis, das nicht ausgeliefert wird.

**Offener Punkt 148** — Alle vorhandenen tshark-JSON/CSV auf `zbee.sec.key` prüfen und die betroffenen Dateien aus dem Auslieferungspfad entfernen (zusätzlich zu Punkt 68, git-Historie).

## 47.2 Korrektur eigener Feldnamen aus §46

Gegen die Feldregistry von tshark 4.2.2 geprüft. Zwei Namen in §46 waren falsch:

| §46 (falsch) | korrekt |
|---|---|
| `zbee_sec.counter` | **`zbee.sec.counter`** |
| `zbee_sec.src64` | **`zbee.sec.src64`** |
| `zbee_nwk.seq_no` | **`zbee_nwk.seqno`** |

Der ZigBee-Sicherheitsheader hängt im Dissector unter `zbee.sec.*` (Punkt, nicht Unterstrich), obwohl er im Protokoll `zbee_nwk` sitzt.

## 47.3 Nicht-IPv4-Verkehr in den Baselines

Über alle elf kurzen Baselines (19 990 Pakete):

| EtherType | Pakete |
|---|---|
| 0x0800 IPv4 | 19 705 |
| 0x0806 ARP | 276 |
| 0x86dd IPv6 | 9 |

UDP-Ports: 140 × DNS (53), **4 × NTP (123)**, 1 × mDNS (5353).

Eine Extraktion, die nur `ip.*`/`tcp.*` liest, verliert **285 Frames stillschweigend**. `eth.type` gehört deshalb in die Feldliste, und die Zahl der Nicht-IPv4-Frames in die QC. NTP ist zusätzlich für das „Uhrwerk" relevant.

**Offener Punkt 149** — QC-Kennzahl „Anteil Nicht-IPv4-Frames" und „Anteil nicht von TCP getragener Pakete" je Run ausgeben; aktuell 1,4 %.

---

# §48 — Feldauswahl, geprüft am aktuellen Datensatz `02_BL_events/dataset`

Datenbasis: **64 PCAP-Dateien** (32 ETH0 + 32 ZIGBEE), 6 Baseline-Bedingungen (B-A, B-B, B-C, B-D, B-LONG, B-SESSION) und 9 Event-Bedingungen mit Daten (E-COMBI, E-M-A/B/D, E-S-A/B/C/D, E-W-B/D). `E-W-A`, `E-W-C`, `E-M-C` sind leer.

**Formate einheitlich über alle 64 Dateien:**

| Kanal | Container | Linktype |
|---|---|---|
| ETH0 | **PCAPNG** | 1 (Ethernet) → `if_tsresol` aus dem IDB lesen |
| ZIGBEE | klassisches PCAP, µs | **230 = IEEE802_15_4_NOFCS** |

## 48.1 Gemessene Feldverfügbarkeit ETH0 (31 Runs, ohne B-LONG, 67 961 Pakete)

| Größe | Messung |
|---|---|
| Snaplen | **0 Pakete trunkiert** (`cap_len == len` durchgehend) |
| EtherType | 0x0800 IPv4 67 319 · **0x0806 ARP 600** · **0x86dd IPv6 42** |
| IP-Protokoll | TCP 66 853 · UDP 464 · IGMP 2 |
| TCP-Ports | nur zwei: **8444 = 35 444**, **443 = 31 409** |
| UDP-Ports | DNS 412 · **NTP 32** · mDNS 18 · DHCP 2 |
| TCP-Flags | SYN 1059 · SYN-ACK 1059 · FIN-ACK 2105 · **RST 2470** |
| TLS content_type | 23 AppData 15 655 · 22 Handshake 7107 · 21 Alert 2013 · 20 CCS 1065 |

Nicht-IPv4-Anteil **642 Frames (0,95 %)** — eine Extraktion nur über `ip.*`/`tcp.*` verliert sie stillschweigend.

## 48.2 Gemessene Feldverfügbarkeit ZIGBEE (31 Runs, 26 624 Frames)

| Größe | Messung |
|---|---|
| MAC frame_type | Command 9684 (Data Requests, 10 B) · ACK 11 338 · Data 5602 |
| **ACK-Framelänge** | **3 B in allen 11 338 Fällen** (mit FCS wären es 5 B) → FCS nachweislich nicht enthalten |
| MAC frame_version | 0 durchgehend |
| Framelängen | 3 (11 338) · 10 (9684) · 49 (2067) · 45 (1927) · 43 (843) · **52 (302)** · 48 (258) · 51 (117) |
| NWK security bit | **1 bei allen 5602 Datenframes** |
| Klartext-EUI-64 im Sicherheitsheader | 3 Geräte: Koordinator 4770 · `0x7995` 561 · `0x748c` 271 |

**Frame-Counter-QC über 31 Runs** (Lücke = nicht mitgeschnittener Frame, Duplikat = Retransmission):

| Gerät | n | Duplikate | Lücken |
|---|---|---|---|
| Koordinator | 4770 | 21 | 20 |
| `0x7995` (Bewegung) | 561 | 0 | **6** |
| `0x748c` (Fenster) | 271 | 5 | **3** |

Verlustrate der Sensorpfade: 6/561 = 1,1 % und 3/271 = 1,1 %. Koordinator 20/4770 = 0,4 %. Das ist die Aufnahmequalität, **ohne jede Ground Truth belegt**.

## 48.3 Feldliste ETH0 (tshark-Namen gegen Registry 4.2.2 geprüft)

Datei-Ebene (nicht pro Paket): `linktype`, `if_tsresol`, Snaplen, SHA-256, Dateigröße.

| Feld | Rolle |
|---|---|
| `frame.number` | Audit-Rückverfolgung |
| `frame.time_epoch` | Zeitbasis |
| `frame.len` | Volumen |
| `frame.cap_len` | QC (Trunkierung) |
| `eth.src`, `eth.dst` | Zuordnung |
| `eth.type` | QC (ARP/IPv6 nicht verlieren) |
| `ip.src`, `ip.dst` | Zuordnung |
| `ip.proto`, `ip.len` | Filter, Kreuzprobe |
| `tcp.srcport`, `tcp.dstport` | Kanaldefinition 8444/443 |
| `tcp.stream` | Sitzung (SYN-basiert) |
| `tcp.flags` | Sitzungsgrenzen |
| `tcp.len` | Signalträger |
| `tcp.seq` | eigene Retransmission-Erkennung |
| `tcp.analysis.retransmission` | Heuristik, nur Gegenprobe |
| `tls.record.content_type`, `tls.record.opaque_type`, `tls.record.length` | TLS-Metadaten im Klartext |
| `udp.srcport`, `udp.dstport` | DNS/NTP trennen |
| `dns.qry.name` | nur Erklärung der IP-Rotation |

## 48.4 Feldliste ZIGBEE

| Feld | Rolle |
|---|---|
| `frame.number`, `frame.time_epoch`, `frame.len` | Audit, Zeitbasis, Semantik |
| `wpan.frame_length` | Kreuzprobe gegen `frame.len` |
| `wpan.frame_type` | Data / ACK / Command / Beacon |
| `wpan.security`, `wpan.ack_request`, `wpan.pending`, `wpan.pan_id_compression`, `wpan.version` | MAC-FCF |
| `wpan.src_addr_mode`, `wpan.dst_addr_mode` | **zwei Felder**, nicht eines |
| `wpan.seq_no` | MAC-Retransmissions |
| `wpan.dst_pan`, `wpan.src16`, `wpan.dst16`, `wpan.src64`, `wpan.dst64` | Zuordnung |
| `zbee_nwk.frame_type`, `zbee_nwk.radius`, `zbee_nwk.seqno`, `zbee_nwk.src`, `zbee_nwk.dst` | NWK-Klartext |
| **`zbee.sec.counter`**, **`zbee.sec.src64`**, `zbee.sec.key_id` | Sicherheitsheader-Klartext, QC |

Punkt statt Unterstrich bei `zbee.sec.*`, `zbee_nwk.seqno` ohne Unterstrich — beides gegen die Registry geprüft.

## 48.5 Nicht verfügbar / ausgeschlossen

| | Grund |
|---|---|
| FCS, `wpan.fcs_ok` | Linktype 230; ACK-Länge 3 B beweist die Abwesenheit. Feld trägt keine Information |
| RSSI, LQI, Kanal | kein PHY-Pseudo-Header im Format |
| APS/ZCL, Clusterinhalte | ohne Netzwerkschlüssel nicht lesbar = Angreifermodell |
| entschlüsselte Zigbee-Nutzdaten, `longpoll_events*.jsonl` | nur Ground Truth |
| MAC/IP/PAN-ID/Kurzadressen/EUI-64 als **Merkmal** | testbedidentifizierend |

**Regel für die Extraktion:** tshark für den Angreiferzweig **ohne installierten Netzwerkschlüssel** ausführen — sonst schreibt tshark `zbee.sec.key` in jede Ausgabezeile (vgl. §47.1).

**Offener Punkt 150** — Feldliste im Extraktionsskript mit Rollen-Tag (`ROLE` / `FEATURE` / `QC` / `GT`) statt nur Kommentar; Tag speist `excluded_reason` im Feature-Manifest.

---

# §49 — Stufe 1: Extraktion Paket → CSV

Grundform richtig: **eine Zeile pro Paket, eine Spalte pro Feld**, getrennte Dateien für ETH0 und ZIGBEE, eine Datei je Run. Kein Long-Format (`paket_id, feld, wert`) — das sprengt die Zeilenzahl und verliert die Spaltentypen.

## 49.1 Zusätzliche Spalten, die zur Extraktionszeit geschrieben werden

`condition` (B-A … E-W-D), `run`, `channel` (eth0/zigbee), `source_file`. Provenienz gehört in die Zeile, nicht in den Dateinamen — sonst geht sie beim Zusammenführen verloren.

## 49.2 Datei-Ebene getrennt: `capture_meta.csv`

Gemessen am aktuellen Datensatz (erste IDB einer ETH0-Datei):

| Größe | Wert |
|---|---|
| `if_name` | `eth0` |
| `if_tsresol` (Optionscode 9) | **9 → Nanosekunden** |
| Snaplen | 262 144 (deshalb 0 trunkierte Pakete) |
| `if_os` | `Linux 6.12.75+rpt-rpi-v8` |
| Linktype | 1 |

Dazu je Datei: SHA-256, Dateigröße, Paketzahl, erster/letzter Zeitstempel, tshark-Version, vollständige Kommandozeile.

## 49.3 Drei Fallen

**1. Mehrwertige Felder.** Gemessen über 31 Runs, TLS-Records je TCP-Segment:

| Records im Segment | Segmente |
|---|---|
| 1 | 20 044 |
| 2 | 1 096 |
| 3 | 535 |
| 4 | 1 057 |
| 5 | 955 |
| Record läuft über das Segment hinaus | **2 153** |

`tls.record.content_type` und `tls.record.length` sind also bei ~15 % der TLS-Segmente mehrwertig. Nötig: `-E occurrence=a -E aggregator='|'` und eine dokumentierte Politik.

**Reassembly-Politik:** Mit aktivierter TCP-Desegmentierung hängt tshark die TLS-Felder an den *letzten* Frame eines zusammengesetzten Records; vorherige Frames erscheinen ohne TLS-Layer. Für Stufe 1 (ein Paket = eine Zeile, rückverfolgbar) daher **`-o tcp.desegment_tcp_streams:FALSE`**. Sonst stimmen die Zeilen nicht mehr mit den Paketen überein und die Gegenprobe mit einem eigenen Parser schlägt fehl.

**2. Zeitstempelpräzision.** `if_tsresol = 9` bedeutet Nanosekunden. `frame.time_epoch` als `float64` einzulesen verliert Stellen (1,78e9 s + 9 Nachkommastellen = 19 signifikante Stellen, float64 hat ~16). Zeitstempel als **String einlesen und in Integer-Nanosekunden umwandeln**, Differenzen ganzzahlig rechnen.

**3. Beim Extrahieren nicht filtern.** Kein `-Y`. Sonst sind ARP (600), IPv6 (42) und die Nicht-TCP-Pakete weg und die QC-Kennzahlen nicht mehr berechenbar. Gefiltert wird erst in Stufe 2.

## 49.4 Formatfestlegungen (einmal festlegen, dokumentieren)

- Trennzeichen `,`, Quoting `"`, Header ja
- Leere Felder = leerer String, **nicht** 0
- tshark liefert gemischt hex und dezimal (`wpan.src16` → `0x748c`, `tcp.flags` → `0x0018`, `ip.proto` → `6`). Normalisierung in Stufe 2, nicht in Stufe 1 — Stufe 1 bleibt roh
- `zbee.sec.src64` und `wpan.src64` in der CSV belassen, in der Arbeit nur als Kürzel darstellen

## 49.5 Schlüssel

Mit `-T fields -e …` gelangt nur, was explizit angefordert wird, in die Ausgabe — `zbee.sec.key` kann also nicht versehentlich in die CSV geraten (anders als bei `-T json`, das den gesamten Baum schreibt). Trotzdem gilt: Extraktion des Angreiferzweigs in einem tshark-Profil **ohne installierten Netzwerkschlüssel** (`tshark -C <profil>`), damit keine nur-entschlüsselt verfügbare Ebene versehentlich verwendet werden kann.

## 49.6 Validierung von Stufe 1 (Pflicht)

1. Zeilenzahl je CSV == Paketzahl aus `capinfos -c`
2. Erster/letzter Zeitstempel identisch zu `capinfos -a -e`
3. Stichprobe von 3 Runs mit einem **zweiten, unabhängigen Parser** gegenprüfen (eigener PCAP-Reader) — Paketzahl, Framelängenverteilung, Portverteilung, Zahl der 52-B-Zigbee-Frames
4. Summen über alle Runs gegen §48.1/§48.2 halten

**Offener Punkt 151** — Reassembly-Politik (`tcp.desegment_tcp_streams:FALSE`) in der Arbeit begründen und in der Kommandozeile mitprotokollieren.

**Offener Punkt 152** — Zeitstempel durchgängig als Integer-Nanosekunden führen, nicht als float.

## 49.7 Feldliste → tshark-Kommando (geprüft)

Iterieren ja — aber **nur über die Paketfelder**. `linktype`, `if_tsresol`, `snaplen`, `sha256`, `file_size` sind keine tshark-Felder. tshark bricht damit ab (verifiziert):

```
tshark: Some fields aren't valid:
	linktype
```

Also zwei getrennte Listen je Kanal: `*_FILE_META` (eigener Code: IDB-Optionen bzw. `capinfos`, `hashlib`, `os.path.getsize`) und `*_PACKET_FIELDS` (Iteration in `-e`). Die ZIGBEE-Liste braucht dieselbe Meta-Liste (Linktype 230, µs, SHA-256, Größe).

**Die Kurznamen der Tupel wirken nur, wenn der Header selbst geschrieben wird.** Mit `-E header=y` schreibt tshark seine eigenen Feldnamen (`frame.number`, …). Entweder `-E header=n` und eigenen Header voranstellen, oder beim Einlesen umbenennen.

Verifiziert an B-B/run01:

| Kanal | CSV-Zeilen | `capinfos -c` |
|---|---|---|
| ETH0 | 1920 (1919 + Header) | 1919 |
| ZIGBEE | 656 (655 + Header) | 655 |

Beispielzeile ETH0 (der 597-B-Marker ist direkt sichtbar):
`"1","1786666405.591325725","663","663",…,"8444","38018","0","0x0018","597","1",,"23",,"592",,,`

**Typen in der Rohausgabe:** Booleans als `True`/`False`, Flags und Adressen als Hex (`0x0018`, `0x748c`), Zahlen dezimal, fehlende Felder als leeres Feld. Normalisierung erst in Stufe 2.

Randnotiz: `wpan.src64` ist bei Kurzadressierung leer — die EUI-64 kommt aus `zbee.sec.src64`. `zbee.sec.key_id` ist konstant 1, also QC und kein Merkmal.

## 49.8 Sollwerte für die Stufe-1-Validierung (Paketzahlen, gemessen)

Ein Durchlauf über **alle 64 PCAPs**; Stufe 1 unterscheidet nicht zwischen Baseline und Event.

| Bedingung | ETH0 | ZIGBEE |
|---|---:|---:|
| B-A | 1 641 | 1 122 |
| B-B | 7 380 | 2 393 |
| B-C | 1 532 | 616 |
| B-D | 4 896 | 1 156 |
| B-LONG | 202 446 | 56 123 |
| B-SESSION | 4 541 | 1 194 |
| E-COMBI | 3 090 | 1 373 |
| E-M-A | 1 071 | 1 157 |
| E-M-B | 11 768 | 4 847 |
| E-M-D | 8 124 | 2 413 |
| E-S-A | 461 | 556 |
| E-S-B | 2 563 | 1 149 |
| E-S-C | 753 | 577 |
| E-S-D | 3 270 | 1 220 |
| E-W-B | 10 295 | 4 518 |
| E-W-D | 6 576 | 2 333 |
| **Summe** | **270 407** | **82 747** |

Gesamt 353 154 Zeilen über 64 CSVs. **B-LONG stellt allein 75 % der ETH0-Pakete.**

`E-W-A`, `E-W-C`, `E-M-C` enthalten keine Runs — der Durchlauf muss sie als leer protokollieren, nicht stillschweigend überspringen.

**Praxis:**
- Ausgabe **nicht** in den OneDrive-synchronisierten Ordner schreiben (Sync-Last, Dateisperren während des Schreibens). Separates Ausgabeverzeichnis, gespiegelte Struktur.
- Idempotenz: Datei überspringen, wenn die Ausgabe existiert und der SHA-256 des Eingangs unverändert ist.
- Labels (`labels.csv`, `hold_plan.csv`, `gap_plan.csv`) und Ground Truth (`longpoll_events*.jsonl`) sind **nicht** Teil von Stufe 1.

**Offener Punkt 153** — B-LONG in der Merkmalsbildung gesondert behandeln: als Nullverteilung für die Detektorbewertung, nicht als gleichgewichtiger Trainingsrun (sonst dominiert er jede Statistik).

## 49.9 `capture_meta.csv` — Aufbau und Begründung

Metadaten gehen **nicht** in den Merkmalsraum. Sie sind je Aufnahme konstant und damit perfekte Run-Identifikatoren; im Merkmalsvektor wäre jede von ihnen ein Leck. `packet_count` genügt bereits, um die Bedingungen zu trennen (B-A 1641 gegen B-B 7380 ETH0-Pakete) — ein Modell darauf hätte hohe Genauigkeit und null Aussagekraft.

Eine Zeile je PCAP-Datei (64 Zeilen), vier Blöcke:

| Block | Spalten | Zweck |
|---|---|---|
| Verknüpfung | `group`, `condition`, `run`, `channel`, `source_file` | Join-Schlüssel zu den Paket-CSVs |
| Format | `file_type`, `encapsulation`, `time_precision`, `snaplen` | Formatnachweis; belegt „über alle 64 Aufnahmen identisch" |
| QC | `packet_count`, `duration_s`, `start_time`, `end_time`, `file_size` | Abnahmeprüfung Stufe 1, Runlängen, Zeitversatz ETH0 ↔ Zigbee |
| Provenienz | `sha256`, `capture_application`, `capture_os` | Reproduzierbarkeit; `Dumpcap (Wireshark) 4.4.15` / `Linux 6.12.75+rpt-rpi-v8` |
| Extraktion | `extracted_at`, `capinfos_version`, `tshark_version`, `tshark_cmd` | ohne diese Zeilen ist die Extraktion nicht nachvollziehbar |

`capture_application` und `capture_os` sind bei den Zigbee-Dateien leer — klassisches PCAP kennt keine Optionsblöcke.

**Drei konkrete spätere Verwendungen:**
1. Zeilenzahl der Paket-CSV gegen `packet_count` (Abnahme Stufe 1).
2. `start_time`/`end_time` beider Kanäle eines Runs gegeneinander — belegt, dass ETH0- und Zigbee-Mitschnitt denselben Zeitraum abdecken. Beispiel B-A/run01: ETH0 23:51:21,58–00:06:17,66, Zigbee 23:51:18,83–00:06:13,12.
3. `sha256` als Datensatzausweis in der Arbeit.

**Optional:** eine Spalte `has_longpoll_gt`. Es fehlt genau in den A- und C-Bedingungen (B-A, B-C, E-M-A, E-S-A, E-S-C) — konsistent damit, dass dort kein lokaler API-Client lief. Informativ, aber redundant zur Bedingung.

**Offener Punkt 154** — In der Arbeit explizit festhalten, dass keine Spalte aus `capture_meta.csv` in den Merkmalsraum gelangt, mit `packet_count` als Beispiel für das sonst entstehende Leck.

## 49.10 Abnahme der `capture_meta.csv` (64 Zeilen) und zwei Befunde daraus

Erzeugt über capinfos. Abgleich gegen §49.8: **64 Zeilen, 270 407 ETH0-Pakete, 82 747 Zigbee-Frames — alle 16 Bedingungen exakt.** Je Kanal genau eine Formatvariante (`pcapng/ether/nanoseconds` bzw. `pcap/wpan-nofcs/microseconds`).

### Befund 1: `strict_time_order = False` in 5 ETH0-Dateien

B-B/run04, B-D/run01, B-LONG/run01, E-M-B/run04, E-S-B/run02 — ausschließlich ETH0, kein einziger Zigbee-Mitschnitt.

Nachgemessen an den PCAPs:

| Datei | Pakete | Rückwärtsschritte | gleiche Zeitstempel |
|---|---:|---:|---:|
| B-B run04 ETH0 | 1783 | **1** (−3,3 µs) | 1 |
| B-D run01 ETH0 | 2530 | 0 | 1 |
| B-B run01 ETH0 (Kontrolle) | 1919 | 0 | 0 |

Also überwiegend **gleiche** Zeitstempel (strict = streng monoton), plus ein einziger Rücksprung von 3,3 µs. Größenordnung unkritisch, aber:

- In Stufe 2 vor jeder IAT-Berechnung **nach Zeitstempel sortieren**, nicht auf Dateireihenfolge vertrauen.
- Negative IAT dürfen nicht stillschweigend in Statistiken einfließen.

### Befund 2: Die beiden Kanäle decken nicht denselben Zeitraum ab

Aus `start_time`/`end_time` je Run (32 Runs):

| | min | max |
|---|---|---|
| Startversatz Zigbee − ETH0 | −5,01 s | +5,94 s |
| Endversatz Zigbee − ETH0 | −4,54 s | +11,85 s |

**In 16 von 32 Runs endet der Zigbee-Mitschnitt früher als der ETH0-Mitschnitt**, um bis zu 4,54 s (B-A/run01). Betroffen u. a. B-B run01/03/04, B-D run01, E-M-B run01/03, E-M-D run01/02, E-S-A, E-S-B run02, E-S-D run02, E-W-B run02/04, E-W-D run02.

**Konsequenz:** Ein Ereignis in den letzten Sekunden eines Runs kann keinen Zigbee-Anker haben — nicht weil der Sensor nichts gesendet hat, sondern weil der Sniffer schon aus war. Vor der Fensterbildung muss je Run der **gemeinsame** Zeitbereich beider Kanäle bestimmt und Ereignisse außerhalb davon als „nicht auswertbar" markiert werden (Abstention, nicht Fehlklassifikation).

### Drei Mängel der Datei

1. **Dezimalkomma:** `duration_s` = `"896,079418721"`, Zeitstempel `"…21,583815356"`. Durch das Quoting bleibt die CSV lesbar, aber `float()` scheitert und die Datei ist locale-abhängig. In `read_meta` normalisieren.
2. **Zeitstempel sind naive Lokalzeit.** capinfos gibt Ortszeit ohne Offset aus: B-A/run01 ETH0 steht als `01:51:21`, in UTC ist es `23:51:21` des Vortags (+02:00 CEST). Spalten als `start_time_local` benennen oder auf UTC normieren; für jede Rechnung `frame.time_epoch` aus Stufe 1 verwenden.
3. **Provenienz der Extraktion fehlt weiterhin:** kein `extracted_at`, keine `capinfos_version`/`tshark_version`, keine Kommandozeile.

**Offener Punkt 155** — Gemeinsamen Zeitbereich beider Kanäle je Run berechnen und als Gültigkeitsfenster führen; Ereignisse außerhalb abstinent behandeln.

**Offener Punkt 156** — In Stufe 2 grundsätzlich nach Zeitstempel sortieren; `strict_time_order=False` in 5 ETH0-Dateien dokumentieren (gleiche Zeitstempel, ein Rücksprung von 3,3 µs).

**Offener Punkt 157** — Dezimalkomma und Lokalzeit in `capture_meta.csv` beheben; Extraktions-Provenienz ergänzen.

### Korrektur zu §49.10 Befund 1

Meine erste Messung lief über einen eigenen Reader, der die Zeitstempel als `float` führte — dadurch verschmolzen ns-nahe Werte zu „gleichen Zeitstempeln". Mit `tshark -e frame.time_epoch` und `Decimal` gemessen:

| Datei | Pakete | Rückwärtsschritte | gleiche Zeitstempel | größter Rücksprung |
|---|---:|---:|---:|---|
| B-B run04 ETH0 | 1783 | 1 | 0 | **−3,389 µs** |
| B-D run01 ETH0 | 2530 | 1 | 0 | **−37 ns** |
| B-B run01 ETH0 (Kontrolle) | 1919 | 0 | 0 | — |

Es sind also **echte Rücksprünge**, keine Gleichstände — nur extrem klein. Die Konsequenz bleibt dieselbe (in Stufe 2 sortieren), aber die Begründung ist zu korrigieren. Zugleich ein praktischer Beleg für Punkt 152: `float` reicht für diese Zeitstempel nicht.

### Vollständige Messung aller fünf Dateien mit `strict_time_order = False`

Gemessen über `tshark -e frame.time_epoch` mit `Decimal` (selina, Helper-Skript):

| Datei | Pakete | Rückwärtsschritte | gleiche Zeitstempel | größter Rücksprung |
|---|---:|---:|---:|---|
| B-B run04 ETH0 | 1 783 | 1 | 0 | −3,389 µs |
| B-D run01 ETH0 | 2 530 | 1 | 0 | −0,037 µs |
| **B-LONG run01 ETH0** | 202 446 | **15** | 0 | −3,426 µs |
| E-M-B run04 ETH0 | 3 084 | 1 | 0 | −1,482 µs |
| E-S-B run02 ETH0 | 1 380 | 2 | 0 | −0,666 µs |

**Kein einziger Gleichstand, alle Rücksprünge unter 3,5 µs.** B-LONG hat 15 auf 202 446 Pakete (1 je 13 500), die anderen 1–2 je Datei. Gegenüber den kleinsten relevanten Zeitskalen (Zigbee-Poll 7,5 s, Long-Poll 31 s, Cross-Layer-Δ 12–24 ms) sind das 6 bis 7 Größenordnungen — für die Merkmale bedeutungslos.

Formulierung für die Arbeit: *In fünf der 32 ETH0-Mitschnitte sind die Zeitstempel nicht streng monoton; die Abweichungen betragen maximal 3,4 µs (1 bis 15 Fälle je Datei) und liegen damit sechs Größenordnungen unter den ausgewerteten Zeitskalen. Zur Absicherung werden die Pakete vor jeder Zeitdifferenzberechnung nach Zeitstempel sortiert.*

### Entwarnung zu §49.10 Befund 2: alle Ereignisse liegen im gemeinsamen Fenster

Gegenprobe direkt aus den PCAPs (erster/letzter Paketzeitstempel je Kanal, keine Zeitzonenannahme) gegen alle `labels.csv`:

- **141 gelabelte Ereignisse** in 32 Runs
- **0** außerhalb des gemeinsamen Zeitfensters beider Kanäle
- **0** näher als 15 s an einem Fensterrand

Verlust an gemeinsamer Aufnahmedauer: 0,0–7,5 s je Run (Maximum E-M-B/run01 mit 7,5 s von 1317 s ≈ 0,6 %). Bei B-A/run02, B-C/run01, E-S-B/run01, E-S-D/run01 ist der Verlust exakt 0.

**Damit ist Befund 2 für den vorhandenen Datensatz folgenlos.** Die Prüfung bleibt trotzdem in der Pipeline, weil sie für künftige Aufnahmen greifen muss und weil das Gültigkeitsfenster ohnehin für die Nullverteilung gebraucht wird. Offener Punkt 155 wird von „Ereignisse abstinent behandeln" zu „Prüfung mitführen, aktuell 0 Treffer".

---

# §50 — Stufe 1 abgeschlossen: Paketextraktion und QC

## 50.1 Ergebnis

64 Paket-CSVs unter `pipeline_output/extracted/`, erzeugt mit `extract_fields/extract_packets.py` (tshark, `-E header=n -E occurrence=a -E aggregator=|`, `tcp.desegment_tcp_streams:FALSE` für ETH0).

| | ETH0 | Zigbee |
|---|---:|---:|
| Dateien | 32 | 32 |
| Datenzeilen | 270 407 | 82 747 |
| Sollwert `capture_meta.csv` | 270 407 | 82 747 |
| Header-Varianten / falsche Feldzahl | 1 / 0 | 1 / 0 |

Begleitend: `metadata/extraction_manifest.csv` mit tshark-Version, Kommandozeile und Zeitstempel je Datei.

## 50.2 QC-Befunde (aus `analysis/extract_fields/helper.py`)

- **Keine Aufnahmeaussetzer:** größte Sendepause eth0 **9,98 s** über den gesamten Datensatz inkl. B-LONG.
- **Funkseitig sauber:** genau **eine PAN-ID** (`0x3dda`), **drei** Kurzadressen. Kein Fremdnetz, kein Fremdgerät.
- **33 824 ACK-Frames, alle exakt 3 B** — FCS-Abwesenheit auch in den extrahierten Daten belegt.
- **Aufnahmeverlust (NWK-Frame-Counter):** Koordinator 0,13 %, `0x7995` 0,65 %, `0x748c` 0,72 %. Deckt nur die 18 590 NWK-gesicherten Datenframes ab (nicht ACKs/Data Requests) und ist eine **untere Schranke** (Randverluste unsichtbar).
- **Strukturell leere Spalten:** `tls_record_opaque_type`, `wpan_src64`, `wpan_dst64`, `tcp_analysis_retransmission` (Letzteres per Anzeigefilter gegengeprüft: tatsächlich 0 Retransmissions; es gibt aber Duplicate ACKs, in B-B/run01 z. B. 354 `tcp.analysis.flags`).
- **Verkehr:** 268 581 IPv4 / 1 664 ARP / 162 IPv6; TCP 266 759, UDP 1 816, IGMP 6. Nur zwei Ports: 8444 (142 601), 443 (124 158). Streams je Run 6–3 142; die Runs mit den wenigsten sind A/C-Bedingungen ohne lokalen API-Client.
- **TLS:** 111 874 Records, davon **einer** mit ungültigem Typ 25 (Artefakt der abgeschalteten Desegmentierung).
- **Zeitordnung:** dieselben fünf Dateien wie in §49.10, identische Werte — aus den CSVs berechnet. Belegt, dass die ns-Auflösung die Extraktion unverändert übersteht.

## 50.3 Konsequenzen K6–K11

- **K6** strukturell leere Spalten mit `excluded_reason = structurally_empty` führen; bei neuen Aufnahmen neu prüfen
- **K7** TLS-Record-Typen auf 20–24 filtern, Verworfene zählen
- **K8** Nicht-TCP-Verkehr aus TCP-Merkmalen ausschließen, aber je Fenster zählen
- **K9** `tcp_stream` von tshark übernehmen, keine eigene Portschlüsselung
- **K10** größte Sendepause je Run als Ausfalldetektor behalten (Schwelle ~10 s)
- **K11** Frame-Counter-QC **je Run** statt aggregiert — ein schlechter Run verschwindet sonst in der Summe

**Offener Punkt 158** — Pfadangabe in `analysis/extract_fields/notes.md` korrigieren (`analysis/packets/helper_packets.py` existiert nicht).

**Offener Punkt 159** — Verlustquote in der Notiz um die zwei Einschränkungen ergänzen (nur NWK-Datenframes, untere Schranke).

---

# §51 — Stufe 2 Teil A/A2/A3: Run-Index, Ground Truth, API-Ground-Truth

## 51.1 Teil A — Run-Index und Gültigkeitsfenster

`prepare/build_run_index.py` → `pipeline_output/prepared/run_index.csv`, 20 Spalten, eine Zeile je Run. Ausgewertet mit `analysis/prepare/helper_run_index.py`, dokumentiert in `analysis/prepare/notes_run_index.md` (bis 03.09. hieß die Datei `notes.md`).

    valid_from = max(eth_first, zbee_first)
    valid_to   = min(eth_last,  zbee_last)
    start_offset = zbee_first - eth_first     # vorzeichenbehaftet
    loss_start   = max(0, start_offset)       # tatsächlicher Verlust

**Ergebnis:** 32 Runs auswertbar. Verlust 0,00–7,51 s (Median 2,93 s), größter relativer Verlust 1,33 % (E-S-A/run01), 4 Runs ohne Verlust. Zigbee beginnt später in 21/32, endet früher in 20/32.

**Gefundener Fehler (behoben):** eine frühere Fassung speicherte den *Betrag* des Versatzes statt des Verlusts — B-A/run01 zeigte 2,75 s Verlust, obwohl der Zigbee-Sniffer dort 2,75 s **früher** startete, also nichts verloren geht. Aufgedeckt durch die Invariante `loss_start + loss_end == eth_duration − valid_duration`. Seitdem sind Versatz und Verlust getrennte Spalten.

**Konsequenzen K12–K14:** Gültigkeitsfenster als Grundgesamtheit (nicht die Runlänge); Fensterbreite gegen den Rand prüfen, nicht nur den Anker; relativen Verlust bei kurzen Runs im Blick behalten.

## 51.2 Teil A2 — Ground Truth aus `labels.csv`

`prepare/build_ground_truth.py` → `ground_truth/events.csv` + `ground_truth/run_gt.csv`.

**137 Sensorereignisse + 4 Kontextmarker = 141 Zeilen.** Der Code trennt `SENSOR_EVENTS` (motion 39, window_open 34, window_close 34, shock 30) von `CONTEXT_MARKERS` (app_open 2, app_close 2), in `events.csv` als Spalte `kind`.

Die Marker kommen ausschließlich in B-SESSION/run01+02 vor und trennen dort App-zu / App-offen / App-zu **innerhalb** desselben Runs — damit ist der App-Confound ohne Vergleich zwischen Runs messbar. Sie sind nie eine Klasse; die berichtete Zahl ist **137**.

**Fensterprüfung:** 0 von 141 außerhalb; kleinster Abstand zum Fensteranfang 37,8 s, zum Fensterende **160,8 s**; 0 Ereignisse mit weniger als 60 s Abstand zum Ende. Damit ist K13 für diesen Datensatz beantwortet.

**Eigener Rechenfehler korrigiert:** ich hatte „173 Label-Zeilen = 141 + 32" geschrieben. Richtig ist **205 = 141 + 64** (32 Runs × 2 Marker in den Rohdateien). Gefunden durch Invariante I1.

**Konsequenzen K15–K19:** Ground Truth physisch getrennt halten; Post-Roll-Prüfung bleibt; Trial-Gruppierung nur auf Event-Bedingungen (B-SESSION hat keine `trial`-Angabe → über `(condition, run)` gruppieren, keinen Ersatzwert erfinden); Long-Poll-Auswertungen schließen A/C aus; Kontextmarker nie als Klasse.

## 51.3 Teil A3 — API-Ground-Truth aus dem Long-Poll

`prepare/build_api_ground_truth.py` → `ground_truth/api_events.csv` + `api_run_gt.csv`. **241 Meldungen in 26 Runs** (234 Sensor, 4 System, 3 unbekannt), 0 außerhalb des Fensters. Sechs Runs ohne Long-Poll-Datei: B-A ×2, B-C, E-M-A, E-S-A, E-S-C.

**Der zentrale Befund: `labels.csv` zählt Handlungen, der Long-Poll zählt Meldungen — 1 : n.** Verhältnis je Ereignistyp: motion 1:1, shock 1:2, window 1:2,2–2,6, E-COMBI 1:1,67. **Referenz für die Ankerbewertung ist deshalb `api_events.csv`, nicht `events.csv`** (K20) — sonst entstünden bei Fensterereignissen zwei- bis dreimal so viele scheinbare Fehlalarme wie tatsächlich vorhanden.

**Konsequenzen K21–K25:** Detektion zweistufig (erkennen, dann auf Sensorsignatur prüfen — Systemmeldungen erzeugen denselben Verkehr); A/C-Runs bei Ankerbewertung getrennt ausweisen; Labels:Meldungen-Verhältnis als QC-Signal je Run; Zeitabstände nur über lückenlose Frame-Counter; Erschütterungskopplung ist ein Hinweis, keine Regel.

## 51.4 Drei korrigierte Fehlaussagen

**(a) „Alle fünf Nicht-Sensor-Meldungen liegen in B-LONG".** Richtig: **7 Meldungen in 6 Long-Poll-Auslieferungen über 3 Runs** — B-LONG/run01 (4 Auslieferungen: 3 × SoftwareUpdate + 2 UUID-Objekte), B-SESSION/run01 (1 UUID), E-M-D/run02 (BatteryLevel). Die vier B-LONG-Auslieferungen bei +7,765 h und +7,791 h erklären die vier Treffer des regelbasierten ETH-Detektors vollständig → **offene Punkte 136/137 geschlossen.**

**(b) „Jede Fensterbewegung löst zusätzlich den Erschütterungssensor aus".** Zu stark. Gemessen über alle **68 Kontaktwechsel**: 46 (68 %) mit Erschütterungsmeldung innerhalb 10 s, **19 (28 %) maskiert**, weil der nachtriggerbare 30-s-Timer noch lief, **3 (4 %) echt ohne Auslösung**. Das erklärt E-W-B/run01. Rückstellung `NO_VIBRATION`: gegen die letzte Erschütterung n=66, Median **30,05 s** (eng); gegen das Schließen n=35, Median 32,55 s (breit streuend) — der Timer hängt an der Erschütterung, nicht am Kontaktwechsel.

**(c) Zustellverzögerung „0,12–0,25 s".** Über alle 34 `LatestMotion` gemessen: **0,116–0,626 s, Median 0,151 s**. Relevant, wenn ein API-Zeitstempel als Anker dient — der ist dann systematisch 1–6 Zehntelsekunden zu spät.

## 51.5 Neuer Befund: der Kontakt-Erschütterungs-Abstand trennt Auf von Zu

Gemessen **im Zigbee-Kanal**, also aus angreifersichtbaren Daten: Abstand zwischen dem Kontakt-Frame und dem folgenden Erschütterungs-Frame desselben Knotens `0x748c` (beide 52 B).

| Zustand | n | min | Median | max |
|---|---:|---:|---:|---:|
| nach OPEN | 27 | 1,550 s | **1,786 s** | 2,123 s |
| nach CLOSED | 11 | 2,258 s | **2,402 s** | 2,507 s |

**Keine Überlappung** — Lücke 0,135 s, Schwelle bei ~2,15 s trennt vollständig. Das adressiert das schwierigste Teilproblem der Arbeit: Öffnen und Schließen erzeugen identisch lange Frames und sind über die Paketgröße nicht unterscheidbar.

**Validierung über den NWK-Frame-Counter:** ein Paar zählt nur, wenn `counter_vib == counter_kontakt + 1`. Der Test entlarvte einen Ausreißer von **10,269 s** in E-W-B/run04 als Folge eines verlorenen Frames (Zählersprung 47298 → 47300); 2 Paare werden verworfen, beide CLOSED. Ohne die Prüfung wäre die CLOSED-Verteilung falsch weit erschienen.

**Vorbehalte für die Arbeit:** kleine Stichprobe (CLOSED n=11); ein Fenster, eine bedienende Person — Öffnen und Schließen unterscheiden sich mechanisch, das Ergebnis ist möglicherweise personen- und fensterspezifisch; die Trennung ist auf diesem Datensatz vollständig, aber nicht auf einem unabhängigen Testsatz bestätigt.

## 51.6 Invarianten-Helper

`analysis/prepare/helper_ground_truth.py` prüft I1–I10 (Labels) und J1–J10 (API) und reproduziert anschließend **jede Zahl**, die in `notes_ground_truth.md` und `notes_api_ground_truth.md` steht. Toleranzen mit Begründung im Code: `1e-5` für die Sekundenspalten (6 Nachkommastellen in der CSV), `1e-3` für die Margins (3 Nachkommastellen). Aktueller Lauf: **alle Invarianten erfüllt**.

## 51.7 Notizen entdoppelt (03.09.)

Vier Dateien enthielten dieselben Zahlen mehrfach — Gültigkeitsfenster in drei, Zeitordnungstabelle in zwei, „141 Ereignisse / 0 außerhalb" in vier. Neue Arbeitsteilung:

| Datei | Zuständig für |
|---|---|
| `extract_metadata/notes.md` | Aufnahmeformate, Snaplen, `strict_time_order` als capinfos-Spalte, K1–K5 |
| `extract_fields/notes.md` | Stufe-1-QC inkl. Zeitordnungstabelle je Datei, K6–K11 |
| `prepare/notes_run_index.md` | **einzige** Heimat von Gültigkeitsfenster und Verlustzahlen, K12–K14 |
| `prepare/notes_ground_truth.md` | Labels-GT, K15–K19 |
| `prepare/notes_api_ground_truth.md` | API-GT, Erschütterungskopplung, Kontakt-Δ, K20–K25 |

Alles andere sind Verweise. Ihr handschriftlicher Block „# nodes metadaten / ## allgemein" und das `#TODO: werte anpassen` in `extract_metadata/notes.md` sind unverändert erhalten.

**Offene Punkte 158 und 159 geschlossen:** der falsche Pfadverweis existiert nicht mehr; die zwei Vorbehalte zur Verlustquote (nur 18 590 NWK-Datenframes; untere Schranke) stehen jetzt in `extract_fields/notes.md` Abschnitt 4, zusammen mit der reparierten Geräte-Zuordnungstabelle (die vorher als roher Tabulatortext im Markdown stand und nicht renderte).

## 51.8 Falscher Alarm beim Schlüssel-Check

`grep -rn "zbee.sec.key" utils/fields.py` schlägt an, aber der extrahierte Feldname ist **`zbee.sec.key_id`** — die Schlüsselsequenznummer, ein Byte, in allen Frames `0x01` (Netzwerkschlüssel). Das ist **nicht** der Schlüssel. Der Schlüsselwert kommt in keiner CSV, keinem Skript und keiner Notiz vor. Punkt 68 (Repo nicht pushen, solange der Schlüssel in der Git-Historie steht) bleibt davon unberührt.

## 51.9 Neue offene Punkte

**160** — `METADATA_DIR = EXTRACTED_DIR / "metadata"` in `utils/configs.py` sollte `OUTPUT_ROOT / "metadata"` sein; `capture_meta.csv` und `extraction_manifest.csv` liegen derzeit unter `extracted/`.

**161** — CLOSED-Stichprobe für den Kontakt-Δ-Befund vergrößern (n=11). Entweder aus zusätzlichen Fensteraufnahmen oder durch Lockerung der Frame-Counter-Bedingung mit getrennter Auswertung.

**162** — `analysis/prepare/_to_delete/notes.md` löschen (kann von hier aus nicht gelöscht werden).

---

# §52 — Stufe 2 Teil A4: die Bewertungsreferenz

## 52.1 Der Auslöser: eine Frage nach einem fehlenden Label

Ausgangspunkt war die Beobachtung, dass in `events.csv` für E-W-B/run01 kein `shock` steht, obwohl der Erschütterungssensor bei jeder Fensterbewegung mitläuft. Die Prüfung ergab: **das ist richtig so**, aber es hat eine Konsequenz, die die ganze Bewertung betrifft.

`labels.csv` hält Handlungen fest. Die Versuchsperson hat das Fenster bedient, nicht am Sensor gerüttelt. Fensterkontakt und Erschütterungssensor sind aber derselbe Knoten `0x748c`.

| | gelabelt | ungelabelt |
|---|---:|---:|
| Erschütterungsepisoden | 20 in 4 Runs | **46 in 7 Runs** |

**Durch Nachaufnehmen nicht behebbar.** Jede Aufnahme mit Fensterereignissen erzeugt ungelabelte Erschütterungen — das folgt aus der Bauart des Knotens. Mehr E-S-Runs vergrößern nur die Menge, nicht die Vielfalt: gelabelte Erschütterung bliebe auf den E-S-Kontext beschränkt, und das Modell könnte Runeigenschaften statt Sensorverhalten lernen.

## 52.2 Die Entscheidung

Weder `events.csv` noch `api_events.csv` ist die Bewertungsreferenz. Die Referenz ist ihr **Join**: `prepare/build_eval_reference.py` → `ground_truth/eval_events.csv`, 234 Zeilen, 22 Spalten. Dokumentiert als **K26** in `notes_ground_truth.md`, ausführlich in `notes_eval_reference.md`.

Beide Quellen bleiben unverändert. Hätte ich die Herkunft in eine von ihnen geschrieben, wären sie nicht mehr unabhängig und könnten sich nicht mehr gegenseitig prüfen.

**Ergebnis:** Erschütterung ist eine Klasse mit **66 Episoden statt 20**, und je Zeile steht, welche gewollt waren.

| Klasse | Zeilen | gelabelt |
|---|---:|---:|
| window_open / window_close / motion | je 34 | je 34 |
| shock_standalone | 40 | 20 |
| shock_from_open | 62 | 0 |
| shock_from_close | 30 | 0 |

Zwei Entwurfsentscheidungen: `restore` ist **keine eigene Klasse** — die Rückstellzeile trägt die Klasse ihrer Episode und wird über `event_role` unterschieden, damit ein Filter auf `event_class` beide Zeilen der Episode liefert. Und `prev_contact_delta_s` steht in der Datei, damit die Herkunftsentscheidung in der CSV nachprüfbar ist und nicht nur im Code.

## 52.3 Warum der Zuschnitt belastbar ist

Die Herkunft wird **rein aus dem Zeitabstand** bestimmt (`COUPLING_WINDOW_S = 5,0 s`), ohne die Labels anzusehen. Gemessen: 46 Erschütterungen mit Kontaktmeldung davor, alle zwischen **1,25 und 3,25 s**; die übrigen 20 in Runs ganz ohne Kontaktmeldung. Zwischen 3,25 s und „gar kein Kontakt im Run" liegt keine einzige Beobachtung.

Und sie trifft die Labelaufteilung **exakt, in beide Richtungen**: alle 20 eigenständigen sind gelabelt, keine der 46 induzierten ist es. 66 unabhängige Entscheidungen ohne Abweicher.

`analysis/prepare/helper_eval_reference.py` prüft 17 Invarianten, davon 9 gegen die Rohquellen, und rechnet die Herkunft mit einer **zweiten, andersherum gebauten Implementierung** nach (rückwärts suchend statt vorwärts mitschreibend, W9).

Nebenbei bestätigt W7 den 30-s-Timer aus einer dritten Richtung: 66 Episoden, 28,93–60,05 s, **Median 30,05 s**.

## 52.4 Vollständigkeitsprüfung beider Ground-Truth-Quellen

Unabhängig hergeleitet aus rohen `labels.csv`, `hold_plan.csv`, `window_trial_qc.csv`, `qc.csv` und den rohen JSONL — erst danach mit den CSVs verglichen.

**Beide Dateien stimmen exakt.** 205 rohe Labelzeilen = 137 Sensorereignisse + 4 Kontextmarker + 64 `capture_start`/`capture_end`. Die 64 sind über `NON_EVENTS` explizit ausgeschlossen, nicht still verloren; unbekannte Aktionsarten lösen eine Warnung aus (keine im aktuellen Lauf). Die rohen JSONL enthalten 241 Objekte in 26 Dateien, identisch zu `api_events.csv`.

`hold_plan.csv` bestätigt die Fenster-Runs unabhängig: je 5 Trials mit den Haltezeiten 5/15/28/40/120 s, je Run anders rotiert.

**Verworfen:** `trial_qc_status` aus `window_trial_qc.csv` in `run_gt.csv` durchzureichen. Diese QC hat einen der beiden echten Frameverluste gefunden (E-W-B/run04, `anchor_status = WARN`) und den anderen übersehen (E-W-D/run01). Der Frame-Counter-Abgleich findet beide, exakt. Eine Spalte, die weniger findet als eine vorhandene Prüfung, ist Ballast.

## 52.5 Bezug zum Funkkanal — neue Befunde

Der Helper hat einen dritten Teil bekommen, der die Ereignisframes des Knotens `0x748c` gegen die 200 Kontakt- und Erschütterungsmeldungen abgleicht.

**K27 — Bewegung ist auf dem Funkkanal 1:2, nicht 1:1.** 67 Frames zu 34 Meldungen; die beiden Frames je Bewegung liegen **3,774 bis 3,887 s** auseinander (n=33, Median 3,825). Eine Spanne von 113 ms — festes Sensorverhalten. Ein Detektor, der Anker im Zigbee-Kanal zählt, findet in jedem E-M-Run zehn statt fünf; ohne dieses Wissen wären fünf davon Fehlalarme.

**K28 — 2 von 200 Ereignissen ohne Funkbeleg.** E-W-B/run04 (Lücke 47298→47300) und E-W-D/run01 (46621→46623). W16 prüft, dass jede fehlende Meldung durch eine *beobachtete* Counter-Lücke gedeckt ist — es ist also echter Aufnahmeverlust, kein Zuordnungsfehler. Kanalspezifisch: die API-Meldung existiert, auf eth0 sind beide Ereignisse normal auswertbar.

**K29 — Retransmissions vor jeder Zählung entfernen.** E-S-B/run01 (2), E-W-B/run02 (1), E-W-D/run02 (1). Sie tragen denselben NWK-Frame-Counter; ohne Entfernung wären es in E-S-B/run01 zwölf statt zehn Ereignisse.

**K30 — 2 Frames ohne Meldung, Ursache offen.** E-M-B/run03 und run04 enthalten je einen Ereignisframe des Fensterknotens, zu dem die Zentrale nichts gemeldet hat. Der Spiegelfall zu K28: dort findet ein Detektor einen Anker, dem in der Referenz nichts entspricht.

**Verzögerung Funkframe → Long-Poll-Zustellung:** n=152, **−0,019 bis 1,314 s, Median 0,110 s**. Die negativen Werte sind ein Uhrenversatz von rund 20 ms zwischen Zigbee-Sniffer und Long-Poll-Client, keine Kausalitätsverletzung.

## 52.6 Zwei eigene Fehler, korrigiert

**„7 Ereignisse ohne Funkbeleg"** — falsch. Meine erste Zuordnung war gierig nach Zeit und ließ Retransmissions Plätze belegen, wodurch sich alles verschob. Sauber über eindeutige NWK-Frame-Counter sind es **2**. Genau diesen Irrtum fängt W16 künftig ab, weil er eine beobachtete Counter-Lücke als Beleg verlangt.

**Anzeigefehler im eigenen Helper** — die Runs mit einem Frame *ohne* Meldung wurden als „1:1" ausgegeben, weil ich nur den Fall „Meldung ohne Frame" abgefragt hatte. Behoben; daraus wurde K30.

## 52.7 Was ausgeführt werden muss

Die teure Paketextraktion und `build_run_index.py` bleiben unberührt. Für Teil A4 genügt:

    python prepare/build_eval_reference.py
    python analysis/prepare/helper_eval_reference.py

## 52.8 Neue offene Punkte

**163** — K30: Ursache der zwei Ereignisframes ohne API-Meldung in E-M-B/run03 und run04 klären.

**164** — Schritt 3 von Teil A4: `busy_intervals.csv` (Sperrintervalle für die Nullverteilung), `eval_run_gt.csv`, und die Spalte `zigbee_frame_missing` je Ereignis.

**165** — Der Debug-Block `## SELINA:` in `build_eval_reference.py` läuft bei jedem Aufruf mit und schiebt rund 60 Zeilen vor die Ausgabe. Entweder entfernen oder hinter ein Flag legen.

**166** — Die drei A/C-Event-Runs (E-M-A/run01, E-S-A/run01, E-S-C/run01) haben Ereignisse, aber keine Long-Poll-Referenz. Aus ihnen dürfen keine Negativfenster gezogen werden, weil unbekannt ist, wo dort Erschütterungen lagen. Gehört als Flag in `eval_run_gt.csv` (Schritt 3).

---

# 53. Aufnahmebestand — Prüfung gegen die vier Forschungsfragen (14.09.2026)

Vollständige Inventur der beiden Datensatzbäume (`analysis/02_baseline_event_aufnahmen/dataset` und die Kopie unter `MA-script/02_BL_events/dataset`), Auslösezeiten aus den rohen `labels.csv` nachgerechnet.

## 53.1 Bestand

32 aktive Runs: 12 Baselines (B-A 2, B-B 4, B-C 1, B-D 2, B-LONG 1, B-SESSION 2) und 20 Ereignis-Runs (E-COMBI 1, E-M-A 1, E-M-B 4, E-M-D 2, E-S-A 1, E-S-B 2, E-S-C 1, E-S-D 2, E-W-B 4, E-W-D 2). Dazu im `archive/`: E-M-C 1, E-W-A 1, E-W-C 1 sowie ältere Fassungen von E-W-B/E-W-D. Unter `attacks/`: A3-PILOT 1 und OFFLINE-REPLAY-B03.

Bedingungen, aus den Daten bestätigt: A und C haben `api8444_pkts = 0` und keine Long-Poll-JSONL, B und D haben beides. A/C = ohne Local-API-Client, B/D = mit.

## 53.2 K31 — Nur 10 Ereignis-Runs entsprechen dem finalen Protokoll

Nach dem Smoke-Test wurden Haltezeiten auf 5/15/28/40/120 s gespreizt und die Pausen von konstant ~94 s auf 90–150 s variiert. Gerechnet über alle `labels.csv`:

| Run | Haltezeiten | Pausen | Protokoll |
|---|---|---|---|
| E-W-B run02/03/04, E-W-D run01/02 | gespreizt | 92–152 s | aktuell |
| E-W-B run01 | gespreizt | 91,5–97,6 s | Pausen noch konstant |
| E-M-B run03/04, E-M-D run02 | – | 229–296 s | aktuell |
| E-M-A, E-M-B run01/02, E-M-D run01, E-M-C | – | 223–231 s | konstant |
| E-S-B run02, E-S-D run02 | – | 63–103 s | aktuell |
| E-S-A, E-S-B run01, E-S-C, E-S-D run01 | – | 61–73 s | konstant |
| E-W-A, E-W-C (archive) | 33,1–49,6 s | 93,1–121,9 s | konstant |

Damit im finalen Protokoll: **Fenster 5, Bewegung 3, Erschütterung 2 Runs — alle in B/D, keiner in A/C.**

## 53.3 K32 — E-W-A und E-W-C sind zusätzlich defekt

Bei beiden liegt `capture_end` **0,6 s** nach dem letzten `window_close` (E-W-A 1786947050,38 → 1786947050,98; E-W-C 1786950544,06 → 1786950544,65). Alle anderen Ereignis-Runs haben 166–557 s Nachlauf. Ohne Nachlauf lässt sich um das letzte Ereignis kein Fenster bilden. Die beiden sind nicht nur veraltet, sondern unbrauchbar.

E-M-C dagegen hat 348 s Nachlauf und `status = OK` — nur die konstanten Pausen sprechen dagegen.

## 53.4 K33 — OFFLINE-REPLAY-B03 ist eine Kopie

`OFFLINE-REPLAY-B03_run01_ETH0.pcap` ist 757 868 B — byte-genau die Größe von `E-W-B/run03_ETH0.pcap`. Keine `labels.csv`, keine `metadata.txt`. Das ist ein offline erzeugtes Derivat, kein eigener Mitschnitt, und muss in der Arbeit als solches gekennzeichnet werden.

## 53.5 K34 — Keine Langzeitbaseline ohne API-Client, und nur eine überhaupt

B-LONG/run01: 86 417 s = 24,0 h, aber `api8444_pkts = 107 157` — also B-Bedingung. Für RQ4 fehlt damit beides: eine zweite, ungesehene Langzeitaufnahme zum Angeben der Fehlalarmrate (eine FP-Rate auf der Kalibrieraufnahme ist keine Zahl) und eine lange Aufnahme ohne Client als ETH-Grundrauschen des P1-Angreifers.

## 53.6 Neue offene Punkte

**167** — A/C im aktuellen Protokoll nachholen. Trägt RQ1 (P1-Angreifer ohne Client beim Opfer) und RQ3 (Abhängigkeit vom API-Subscriber-Zustand). Minimum je Ereignistyp 2×A + 1×C = 9 Runs, sauber 2×A + 2×C = 12.

**168** — Angriffskatalog festlegen und aufnehmen, 3 Szenarien à 3 Runs: Meldeausfall (A3-PILOT-Ablauf), Gerät verstummt (Batterie raus / außer Reichweite), unerwarteter Beitritt im laufenden Betrieb. Nur in die Evaluation, nicht ins Training — das IDS lernt Normalverhalten.

**169** — Zwei Langzeitbaselines: eine in A (≥ 12 h, ohne Client), eine zweite in B. Kostet nur Wartezeit.

**170** — Transferannäherung: Geräte neu anlernen, danach 1 Baseline + je 1 Run je Ereignistyp. Neue Kurzadressen bei gleicher Hardware. Die Join-Aufnahme dabei 20–30 min laufen lassen, damit gleichzeitig Punkt 68 (TC-Link-Key-Update außerhalb der 76 s) erledigt ist.

**171** — Die Runs mit konstanten Pausen nicht löschen. Sie sind der Beleg für das Protokollartefakt in der Methodik (0,96 → 0,68) und gehören dort zitiert, aber nicht in den eingefrorenen Evaluationssatz.

# 54. E-W-A run01 neu aufgenommen (15.09.2026)

Drei Anläufe. Die ersten beiden sind an der Gateway-Konfiguration des Raspberry Pi gescheitert, der dritte ist gültig.

## 54.1 Die beiden Fehlversuche

| Versuch | Ausfallbild auf eth0 | Ursache |
|---|---|---|
| 1 | 22 DHCP-Discover, SHC auf APIPA `169.254.224.121` | `dnsmasq` lief nicht |
| 2 | 208 SYN an :443, 184 Retransmissions, 0 Verbindungen | `net.ipv4.ip_forward = 0`, MASQUERADE fehlte |

Beide behoben. `systemctl is-enabled dnsmasq` meldete `disabled` — das ist die Wurzel von Versuch 1 und steht als offener Punkt.

Die Mitschnitte nicht löschen: sie dokumentieren zwei unterschiedliche Kommunikationsausfälle auf IP-Ebene (ohne Adresse / mit Adresse ohne Route) und sind für den IDS-Teil als Negativbeispiele brauchbar. Ablage unter `dataset\_fehlversuche\`.

## 54.2 Der gültige Run

`E-W-A,1,649,1147,24,0,OK,NA,OK` — Gesamt-QC `OK`, alle fünf `window_trial_qc` `OK`.
07:31:19–07:49:25 UTC, eth 649 Pakete / 1085,1 s / 82 538 B, Zigbee 1147 Frames / 1081,0 s.
Ethernet-Form deckungsgleich mit `B-A/run01`: 3 SYN, 3 SYN-ACK, 284 PSH+ACK, 0 Retransmissions, größtes Paket 1466 B, **0 Pakete auf 8444** (korrekt für Config A).
Zigbee: 24 rohe 52-B-Anker von `0x748c`, 0 Retransmissions, 24 eindeutig; Ankerabstände ≤ 0,24 s; Nachlauf 339,3 s.

Damit ist K32 für E-W-A erledigt — der Archivlauf ohne Nachlauf ist ersetzt. **E-W-C run01 steht noch aus.**

## 54.3 K35 — Periodischer Cloud-Kontakt alle 300 s

In 30-s-Bins drei klare Spitzen bei +270 s (54), +570 s (49) und +870 s (51) Paketen, Abstand exakt 300 s, getragen von 18.199.196.115, 3.67.219.152 und 139.15.9.199. Nicht ereignisgetrieben.

Konsequenz für die Merkmalsbildung: das 300-s-Raster muss bekannt sein, sonst erzeugt es Scheinbefunde. In diesem Run passiert genau das — Trial 4 `window_close` (+581,7 s) zeigt 41 Pakete in [0,+10] s gegenüber ~6 erwarteten, weil das Label in den zweiten Burst fällt. Eine naive Auszählung um das Label herum liest das als Ereignissignatur.

Zu prüfen: ob das 300-s-Raster in allen Runs auftritt oder an Config A hängt. Bisher nur hier gemessen.

## 54.4 K36 — Unter Config A trägt eth0 kein Fenstersignal

Um jedes Label ±10 s entspricht die Paketzahl der Grundrate von 0,60 Paketen/s (~6 in 10 s), in allen Trials außer dem oben erklärten Trial 4. Das ist kein Mangel der Aufnahme, sondern das Ablationsergebnis: ohne lokalen API-Client ist das Fensterereignis auf IP-Ebene nicht sichtbar. Gehört als Befund in die Ethernet-Analyse und in die Beantwortung von RQ3.

## 54.5 Neue offene Punkte

**172** — `sudo systemctl enable dnsmasq`, danach Neustart und Gegenprobe: `ip_forward`, MASQUERADE, `dnsmasq`. Aktuell zwei identische MASQUERADE-Regeln auf `wlan0` — eine entfernen und `netfilter-persistent save` erneut ausführen.

**173** — Vorflugprüfung ins Aufnahmeskript: (1) Controller unter `192.168.4.25` erreichbar, (2) `ip_forward = 1` und MASQUERADE vorhanden, (3) der Pi selbst erreicht das Internet. Die bestehende QC prüft für Config A nur, dass **kein** Verkehr auf 8444 liegt — beide Fehlversuche wären dabei durchgerutscht.

**174** — Prüfen, ob der 300-s-Burst (K35) auch in B/D-Runs und in den Baselines liegt. Falls ja, ist er ein globales Hintergrundmuster und gehört in die Baseline-Beschreibung von Kapitel 4.

**175** — Fehlversuche nach `dataset\_fehlversuche\` verschieben und dort die beiden Ausfallbilder in einer kurzen Notiz festhalten.

# 55. E-W-B-GEN run01 (15.09.2026)

`E-W-B-GEN,1,2498,1141,22,1782,OK,NA,OK` — QC gesamt `OK`, alle fünf Trials `OK`.
10:57:54–11:16:09 UTC, eth 2498 Pakete / 1081,0 s / 633 560 B / 586,1 B/s, Zigbee 1141 Frames / 1084,8 s, Nachlauf 278,5 s.
Liegt in allen Kenngrößen im Bereich von `E-W-B` run02/run03. Gültig, gehört in den Generalisierungssatz, nicht ins Training.

## 55.1 K37 — Ablationspaar für RQ3 steht

Auf Port 8444 kostet **jede zugestellte Zustandsänderung 34–38 Pakete und 11 354–11 588 Byte** — bemerkenswert stabil. Grundrate 1,65 Pakete/s, also ~16,5 in 10 s. Um die Labels herum werden 36 / 74 / 106 Pakete gezählt, je nachdem ob eine, zwei oder drei Änderungen ins Fenster fallen.

Gegenstück `E-W-A/run01` (K36): dort entspricht dieselbe Auszählung in jedem Trial der Grundrate. Damit ist das Paar aus beiden Runs ein sauberer Ablationsbefund zu RQ3 — mit QC `OK` auf beiden Seiten.

Byteraten zur Einordnung: Config A 76–109 B/s, Config B/D 460–606 B/s (dieser Run 586,1).

## 55.2 K38 — Ankerzahl je Ereignis ist nicht konstant

22 statt der sonst üblichen 24 Anker, Verteilung 4/6/4/4/4. Zwei Mechanismen:

1. **Haltezeit des Erschütterungssensors rund 30 s.** Erneutes Rütteln in laufender `VIBRATION_DETECTED`-Phase erzeugt keine neue Meldung, sondern verschiebt nur die `NO_VIBRATION`-Rückstellung. Trials 1 und 5 (Haltezeit 12,6 s / 19,5 s < 30 s): Erschütterung beim Schließen wird verschluckt. Trial 2 (68,9 s): Phase abgelaufen, zweite Erschütterung wird gemeldet → 6 Anker.
2. **Trials 3 und 4: das Öffnen hat gar keine Erschütterung ausgelöst**, das Schließen schon. Ausführungsabhängig.

Konsequenz für die Merkmalsbildung: **„Anzahl Datenframes im Fenster" ist kein verlässliches Merkmal.** Die Zahl koppelt an die Haltezeit des Fensters. Stabil ist die zeitliche Struktur — Kontakt → Erschütterung nach rund 2 s → Rückstellung nach rund 30 s.

## 55.3 K35 bestätigt — das 300-s-Raster hängt nicht an Config A

Nur Port 443 betrachtet, 30-s-Bins: Spitzen bei +180 s (47), +480 s (50), +780 s (49), Abstand exakt 300 s. Also periodischer Cloud-Kontakt des Controllers, unabhängig vom lokalen API-Client. Offener Punkt 174 für die Fenster-Runs erledigt, für die Baselines noch offen.

## 55.4 K39 — Fingerabdruck des lokalen API-Clients ohne Entschlüsselung

- Leerlauf-Zyklus des Long-Polls: **31,31 s** (14 von 21 Abständen exakt, weitere 14 innerhalb 0,02 s)
- 48 der 51 SYN gehen an `192.168.4.25:8444`, im Mittel eine neue TLS-Verbindung alle 22,5 s
- alle 126 RST kommen von `192.168.4.1` an Port 8444, drei je Verbindung — Abbau per RST statt FIN
- 0 Retransmissions

RST-Häufigkeit und das feste 31,3-s-Raster sind für den P1-Angreifer sichtbar und identifizieren den lokalen Client. Gehört in die Ethernet-Analyse.

## 55.5 Ground Truth vollständig

22 Zigbee-Anker ↔ 22 nicht-leere Long-Poll-Zustellungen, eindeutig zuordenbar, nichts fehlt, nichts doppelt.
Verzögerung Zigbee → Zustellung: Median 0,115 s, Min −0,004 s, Max 0,702 s. Bestätigt den bisherigen Wert (Median 0,110 s); der negative Minimalwert ist der bekannte Uhrenversatz von ~20 ms.

## 55.6 K40 — GEN-Pausen liegen außerhalb des Trainingsbereichs

| | Trainingsruns E-W-B/D | GEN run01 |
|---|---|---|
| Haltezeiten | 5, 15, 28, 40, 120 s | 11, 18, 36, 67, 93 s → **innerhalb** (Interpolation) |
| Pausen | 90–152 s | 72, 78 s **darunter**, 168, 185 s **darüber** (Extrapolation) |

Beim Auswerten trennen: ein Leistungseinbruch bedeutet für haltezeitabhängige Merkmale eine echte Generalisierungslücke, für pausenabhängige Merkmale erwartbare Extrapolationsschwäche. Sonst wird das eine als das andere gelesen.

Nebenbefund: **Trial 1 liegt mit 12,58 s Haltezeit direkt an der Untergrenze des Fensterbands (≥ 12 s)** — bei der kürzesten zulässigen Fenstergröße fallen `open` und `close` in dasselbe Fenster. Härtefall für die Fenstergrößenentscheidung.

Alle Zeitabweichungen zum Plan liegen zwischen +1,2 und +2,0 s und sind **einseitig positiv** — systematischer Versatz der manuellen Auslösung, kein Rauschen. Das gilt auch für die bisherigen Runs und sollte in der Methodik einmal benannt werden.

## 55.7 Neue offene Punkte

**176** — Prüfen, ob das 300-s-Raster auch in den Baseline-Aufnahmen liegt. Erst dann ist K35 als globales Hintergrundmuster belegt und gehört in die Baseline-Beschreibung von Kapitel 4.

**177** — Die 30-s-Haltezeit des Erschütterungssensors als Geräteeigenschaft in Kapitel 3 dokumentieren. Sie ist der Grund für die schwankende Ankerzahl und muss bei der Fensterbildung bekannt sein.

**178** — Den einseitig positiven Auslöseversatz (+1,2 bis +2,0 s) in der Methodik benennen. Die Label-Zeitstempel sind systematisch etwas früh gegenüber der tatsächlichen Handlung.

## 55.8 Nachtrag K38 — Quervergleich über alle fünf Fenster-Runs

Die Ankerzahl je Trial folgt einer einfachen Regel: **Haltezeit > 30 s → 6 Anker, sonst 4.** Sie trifft in 20 von 25 Trials zu. Die fünf Abweichungen:

| Run | Trial | Haltezeit | Anker | erwartet | Grund |
|---|---:|---:|---:|---:|---|
| E-W-B run02 | 2 | 29,46 s | 6 | 4 | Grenzfall: Rückstellung (+31,9 s) fällt knapp hinter das Schließen (+29,95 s) |
| E-W-B run02 | 3 | 44,10 s | 7 | 6 | zwei Frames zeitgleich bei +44,37 s |
| E-W-D run01 | 4 | 29,33 s | 3 | 4 | Öffnung ohne Erschütterung; Rückstellung dennoch vorhanden |
| E-W-B-GEN run01 | 3 | 37,72 s | 4 | 6 | Öffnung ohne Erschütterung |
| E-W-B-GEN run01 | 4 | 94,53 s | 4 | 6 | Öffnung ohne Erschütterung |

**Öffnungen ohne induzierte Erschütterung: 4 von 25 über alle Runs** — davon 2 allein im GEN-Lauf.

| Run | ohne Erschütterung beim Öffnen |
|---|---|
| E-W-A run01 | 0 / 5 |
| E-W-B run02 | 1 / 5 |
| E-W-B run03 | 0 / 5 |
| E-W-D run01 | 1 / 5 |
| E-W-B-GEN run01 | **2 / 5** |

Das ist keine technische Störung, aber eine Verschiebung der Klassenzusammensetzung im Holdout: `window_open` liegt dort zu 40 % in der Variante „nur Kontakt", in den Trainingsruns zu 10 %. Beim Auswerten getrennt ausweisen, sonst wird dieser Effekt als Generalisierungsversagen der Zeitparameter gelesen.

**179** — Bei kommenden Fenster-Runs die Öffnungsbewegung gleichmäßig ausführen, damit die Erschütterung zuverlässig auslöst. Alternativ in der Methodik dokumentieren, dass die Erschütterung ein Nebenprodukt der Handbewegung ist und nicht Teil des definierten Ereignisses.

# 56. E-S-B run03 (15.09.2026)

`E-S-B,3,1305,605,10,896,NA,NA,OK` — QC gesamt `OK`. 11:33:31–11:43:42 UTC, eth 1305 Pakete / 600,0 s / 326 241 B / 543,7 B/s, Zigbee 605 Frames / 601,4 s, Nachlauf 205,0 s. Vergleichbar mit run02 (1380 / 600 / 10 / 856). Gültig.

10 Anker = zwei je Trial, 10 Long-Poll-Zustellungen, 1:1. Latenz min 0,054 / median 0,111 / max 0,160 s. 0 Retransmissions.

## 56.1 K41 — Korrektur zu K37: der Long-Poll-Block ist kein Ereignismerkmal

Der Verkehr auf 8444 zerfällt in Blöcke von 36–38 Paketen (Lücke > 2 s). **Ein Leerlauf-Zyklus kostet genauso viele Pakete wie eine Ereigniszustellung.** In run03: 21 Blöcke, 25 Long-Poll-Antworten, davon **15 leer**. In `E-W-B-GEN/run01`: 39 Blöcke, 55 Antworten, davon 33 leer.

Unterscheidend ist allein der **Abstand** zwischen den Blöcken:

```text
Leerlauf-Zyklus: 31,31 s (sehr eng, 31,25–31,35 s)
Ereignisblock:   bricht das Raster (3,86 / 15,41 / 20,63 s in run03;
                 5,76 … 29,37 s in GEN run01)
Rueckstellung:   30,00–30,01 s nach der Meldung
```

Konsequenz für den P1-Angreifer:

- Anwesenheit eines Blocks trägt keine Information
- ein Block außerhalb des 31,3-s-Rasters zeigt ein Ereignis an
- jedes Ereignis erzeugt zwei Ausreißer: Meldung und Rückstellung 30 s später
- **fällt ein Ereignis zufällig ans Zyklusende, ist es nicht unterscheidbar** — in GEN run01 betrifft das 7 von 16 Ereignisblöcken

Der letzte Punkt ist eine **Obergrenze für die Erkennbarkeit über den IP-Kanal** und gehört in die Diskussion. K37 bleibt als Messwert richtig (34–38 Pakete je Zustandsänderung), taugt aber nicht als Merkmal. Beide Analyse-md sind entsprechend korrigiert.

## 56.2 K42 — Bei E-S-Runs ist das Label kein Zeitanker

Versatz vom Label bis zum ersten Zigbee-Frame:

| Run | min | max | Spanne |
|---|---:|---:|---:|
| E-S-B run02 | +0,208 s | +3,112 s | 2,90 s |
| E-S-B run03 | +0,093 s | +3,233 s | 3,14 s |

Zum Vergleich Fenster-Runs: Kontaktmeldung innerhalb von 0,27 s am Label.

Ursache ist die Auslöseschwelle des Erschütterungssensors — das Label markiert den Beginn der Bewegung, der Sensor meldet erst beim Überschreiten der Schwelle. **Fenster bei E-S-Runs am Zigbee-Anker ausrichten, nicht am Label**, sonst wandert der Ereignisbeginn um bis zu 3,2 s innerhalb des Fensters. Gehört in Kapitel 3b.

## 56.3 Abweichung Trial 3

Rückstelldauer 32,751 s statt 30,00 s. Alle zehn übrigen Trials aus run02 und run03 liegen zwischen 30,002 und 30,019 s. Folgt aus dem bekannten Mechanismus: eine zweite, nicht gemeldete Auslösung bei +2,79 s startet den 30-s-Timer neu. Unkritisch, nicht ausschließen, aber als längere Erschütterung vermerken.

Bestätigt K38 aus einer zweiten Richtung: **die Dauer der Erschütterungsphase ist ein Merkmal der Ausführung, nicht des Ereignistyps.**

## 56.4 K35 ein drittes Mal

Port 443, 30-s-Bins: Spitzen bei +150 s (47) und +450 s (53), Abstand exakt 300 s. Damit belegt in Config A, in Config B mit Fensterereignissen und in Config B mit Erschütterungsereignissen. Für die Baselines steht die Prüfung weiterhin aus (offener Punkt 176).

## 56.5 Gap-Zeiten

Geplant 90/65/110/75 → tatsächlich 92,565 / 67,698 / 113,071 / 77,669 s. Abweichungen +2,57 bis +3,07 s, alle einseitig positiv. Etwas größer als bei den Fenster-Runs (+1,2 bis +2,0 s), passend zum größeren Auslöseversatz. Stützt offenen Punkt 178.

# 57. E-S-B run04 (15.09.2026)

`E-S-B,4,1309,627,10,896,NA,NA,OK` — QC gesamt `OK`. 12:05:30–12:15:41 UTC, eth 1309 Pakete / 605,5 s / 326 482 B / 539,2 B/s, Zigbee 627 Frames / 604,1 s, Nachlauf 221,6 s. Praktisch deckungsgleich mit run03. Gültig.

Damit hat die Erschütterungs-B-Zelle **drei Runs im aktuellen Protokoll** (run02/03/04), gleichauf mit E-W-B.

10 Anker, 10 Zustellungen, 1:1. Latenz min 0,054 / median 0,125 / max 0,624 s. 0 Retransmissions. Gaps geplant 70/105/60/90 → 72,653 / 107,642 / 62,712 / 92,884 s, Abweichungen +2,64 bis +2,88 s in einem Band von nur 0,24 s Breite.

## 57.1 K43 — Die Erschütterungsdauer driftet über die Runs

Rückstelldauer je Trial (Haltezeit des Sensors = 30,0 s):

| Run | verlängerte Phasen | Werte |
|---|---|---|
| E-S-B run02 | 0 von 5 | alle 30,002–30,018 s |
| E-S-B run03 | 1 von 5 | T3 = 32,751 s |
| **E-S-B run04** | **2 von 5** | T3 = 33,521 s, T5 = 32,822 s |

Über alle drei Runs: 12 von 15 bei 30,00–30,02 s, drei zwischen 32,75 und 33,52 s. **Keine Streuung, sondern eine Zweiteilung** — einmal kurz angeklopft gegen zweimal angeklopft. Aus den Werten folgt ein zweites Rütteln bei +3,47 s (run04 T3) bzw. +2,77 s (run04 T5).

Problem: die Phasendauer ist eines der wenigen stabilen zeitlichen Merkmale des Ereignistyps. Uneinheitliche Ausführung macht daraus ein bimodales Merkmal — aus Gründen der Ausführung, nicht des Ereignisses. Und die Verteilung ist ungleich über die Runs, also ein Run-Confounder.

**Entscheidung nötig:** entweder Ausführung vereinheitlichen (einmal kurz anklopfen, Hand weg) oder bewusst variieren und dokumentieren. Mischen ist die schlechteste Variante. Empfehlung: vereinheitlichen.

## 57.2 K41 bestätigt — inklusive der Grenze

21 Blöcke bei 25 Antworten, 15 davon leer.

```text
Abstand vor leerem Block:   31,29–31,31 s (9 von 10), einmal 32,73 s
Abstand vor Ereignisblock:  11,36 / 14,06 / 28,64 / 30,00 / 30,00 /
                            30,71 / 30,86 / 31,32 / 31,34 / 33,44 s
```

- Meldungen brechen das Raster klar (11,36 / 14,06 / 28,64 s)
- Rückstellungen liegen bei 30,0 s, also 1,3 s neben dem Leerlaufraster — noch trennbar, aber knapp
- **2 von 10 Ereignisblöcken liegen mit 31,32 und 31,34 s exakt im Leerlaufband** und sind über den Blockabstand allein nicht erkennbar

Die Obergrenze der IP-seitigen Erkennbarkeit ist damit an zwei unabhängigen Runs belegt: hier 2 von 10, in `E-W-B-GEN/run01` 7 von 16. Gehört als Zahl in die Diskussion zu RQ1.

## 57.3 K35 ein viertes Mal

Port 443, 30-s-Bins: Spitzen bei +30 s (46) und +330 s (49), Abstand exakt 300 s.

## 57.4 Neuer offener Punkt

**180** — Ausführungsprotokoll für Erschütterungen im Aufnahmeskript präzisieren: „einmal kurz an derselben Stelle anklopfen, Hand sofort wegnehmen". Der aktuelle Text sagt nur „immer gleich fest an derselben Stelle klopfen" und lässt die Zahl der Schläge offen — genau das ist die Ursache von K43.

# 58. E-W-C run01 (15.09.2026)

`E-W-C,1,1696,1173,24,0,OK,NA,OK` — QC gesamt `OK`, alle fünf Trials `OK`. 12:52:26–13:10:40 UTC, eth 1696 Pakete / 1081,2 s / 302 645 B / 279,9 B/s, Zigbee 1173 Frames / 1084,9 s, Nachlauf 358,2 s. **Die C-Spalte für Fensterereignisse ist damit gefüllt, das 2×2 vollständig.**

Zigbee ist der sauberste Fenster-Run bisher: 24 Anker, Verteilung 4/4/6/4/6 exakt nach der 30-s-Regel, **alle fünf Öffnungen mit Erschütterung**, Ankerabstände −0,231 bis +0,121 s, 0 Retransmissions.

## 58.1 K44 — Auch die geöffnete App macht Ereignisse sichtbar

Der lokale API-Client war aus (0 Pakete auf 8444), trotzdem sind **10 von 10 Ereignissen auf eth0 erkennbar**. Der Zusatzverkehr läuft vollständig über **63.183.45.32** (975 Pakete; in `E-W-A run01` nur 23). Kein einziges Paket zwischen Telefon und Controller auf eth0 — der Weg ist App → Cloud → Controller.

| Config | App | API-Client | Ereignis auf eth0 |
|---|---|---|---|
| A | zu | aus | **nein** (0/10, E-W-A run01) |
| C | offen | aus | **ja** (10/10, dieser Run) |
| B | zu | an | ja, über den Blockabstand (E-W-B-GEN run01) |

**Nicht der lokale Client allein macht Ereignisse sichtbar.** Jeder aktive Abonnent erzeugt eine beobachtbare Reaktion, nur über verschiedene Wege. Das ist der zentrale Befund für RQ3 und sollte so formuliert werden.

Byteraten zur Einordnung: A 76,1 / **C 279,9** / B 586,1 B/s.

Einschränkung: `E-W-A run01` spiegelt `E-W-B run02`, `E-W-C run01` spiegelt `E-W-D run02`. A und C haben also **nicht** dieselben Zeitpläne — für die Ja/Nein-Aussage egal, für quantitative A-gegen-C-Vergleiche nicht. Zeitgleicher Partner dieses Runs ist `E-W-D run02`.

## 58.2 K45 — Dritter Hintergrundtakt: die App läuft mit 20,15 s

Der Verkehr zu 63.183.45.32 zerfällt in Blöcke. Ohne Ereignis: Abstand Median **20,15 s** (36 von 46 runden auf 20), Größe Median 15 Pakete, Maximum 16.

Damit sind drei ereignisunabhängige periodische Muster bekannt:

| Quelle | Takt | Blockgröße |
|---|---|---|
| geöffnete App (Cloud) | 20,15 s | ~15 Pakete |
| lokaler API-Client | 31,31 s | ~37 Pakete |
| Controller zur Cloud | 300 s | ~50 Pakete |

**Welche davon vorliegen, hängt von der Config ab.** Ein auf Config B trainiertes Modell sieht in Config C ein anderes Grundrauschen. Gehört in die Merkmalsdiskussion und in die Grenzen.

## 58.3 Zwei Merkmale statt einem

Anders als in Config B trennt hier auch die **Blockgröße**: kein ereignisferner Block überschreitet 16 Pakete, die fünf Blöcke mit 23–43 Paketen fallen alle auf ein *Öffnen*. Öffnen erzeugt mehr Cloud-Verkehr als Schließen, weil Kontakt und Erschütterung zusammenfallen. Schließen ist nur über den Abstand erkennbar.

## 58.4 K46 — Erster Beleg für die Folge von wpan-nofcs

Drei Frames vom MAC-Typ Beacon (0x0000) bei +64,0 / +64,9 / +65,8 s, 18/18/15 Byte. In **keinem** anderen Fenster-Run tritt ein einziger auf (E-W-A run01, E-W-B run02/03, E-W-D run01, E-W-B-GEN run01: je 0).

Inhalt: keine Quelladresse, keine Quell-PAN, keine Zieladresse, Frame Version 2003 bei gesetzter Sequence Number Suppression — Wireshark meldet die Kombination selbst als ungültig. Ein echter Beacon trägt immer eine Quell-PAN.

Also mit hoher Wahrscheinlichkeit **durch Bitfehler verfälschte Frames, die der Dissector als Beacon liest**. Das ist der erste beobachtete Fall der in `sec:metadaten` beschriebenen Konsequenz: ohne FCS können verfälschte Frames nicht verworfen werden. Gehört dort als konkretes Beispiel hinein.

Für die Aufbereitung: **Frames ohne Adressfelder verwerfen, nicht als Protokollereignis zählen.**

## 58.5 K35 ein fünftes Mal

Port 443 ohne den App-Peer, 30-s-Bins: Spitzen bei +240 s (50), +540 s (49), +840 s (48), Abstand exakt 300 s.

## 58.6 Neuer offener Punkt

**181** — In der Aufbereitung einen Filter ergänzen, der Zigbee-Frames ohne Adressfelder aussortiert und zählt. Die Zahl gehört in die Datenqualität (`sec:datenqualitaet`), das Beispiel in `sec:metadaten`.

# 59. E-M-C run01 (15.09.2026)

`E-M-C,1,2180,1261,10,0,NA,OK,OK` — QC gesamt `OK`, alle fünf `motion_trial_qc` `OK`. 14:12:24–14:37:39 UTC, eth 2180 Pakete / 1501,1 s / 378 385 B / 252,1 B/s, Zigbee 1261 Frames / 1506,1 s, Nachlauf 565,3 s. 0 Retransmissions, 0 Pakete auf 8444. **Die Bewegungszeile hat damit einen C-Run.**

Mit dem unveränderten Skript gestartet, also **konstante 220-s-Pausen**. Zeitgleicher Partner ist `E-M-D run01` (ebenfalls 220 konstant), nicht run02.

## 59.1 Die sauberste Ablationspaarung im Datensatz

| | E-M-C run01 | E-M-D run01 |
|---|---:|---:|
| App | offen | offen |
| API-Client | **aus** | **an** |
| ETH-Pakete | 2180 | 3824 |
| Pakete auf 8444 | **0** | 1740 |

Differenz 1644 ETH-Pakete gegenüber 1740 Paketen auf 8444 beim Partner. **Der API-Client ist additiv** — er ersetzt keinen Verkehr, er kommt obendrauf. Das ist eine berichtbare Aussage.

## 59.2 K45 unabhängig bestätigt

App-Takt auf 63.183.45.32 ohne Ereignis: min 20,07 / Median **20,14** / p95 20,25 / max 20,25 s; 67 von 71 Abständen runden auf 20 s. Blockgröße 10–16 Pakete, Median 15.

In `E-W-C run01` lag derselbe Wert bei **20,15 s**. Zwei unabhängige Runs, praktisch identisch — der Takt ist eine Eigenschaft der geöffneten App, kein Artefakt eines Laufs.

## 59.3 K47 — In Config C braucht die Erkennung ZWEI Merkmale

5 von 5 Bewegungen sind auf dem IP-Kanal sichtbar, aber über zwei verschiedene Mechanismen:

| Trial | Block | Pakete | Abstand | Mechanismus |
|---|---:|---:|---:|---|
| 1 | −1,10 s | 33 | 20,20 s | Block vergrößert |
| 2 | −2,45 s | 26 | 20,13 s | Block vergrößert |
| 3 | −1,79 s | 25 | 20,12 s | Block vergrößert |
| 4 | −1,23 s | 29 | 20,21 s | Block vergrößert |
| 5 | +0,01 s | 14 | **3,56 s** | zusätzlicher Block |

Kein ereignisferner Block überschreitet 16 Pakete.

Mechanismus: fällt das Ereignis in einen laufenden Austausch, werden die Daten angehängt — der Block wird größer, bleibt aber auf dem 20-s-Raster. Fällt es in eine Lücke, öffnet die App einen zusätzlichen Austausch — normale Größe, aber der Abstand bricht das Raster.

**Konsequenz: Blockgröße allein findet Trial 5 nicht, Blockabstand allein findet die Trials 1–4 nicht.** Beide Merkmale werden gebraucht. Das ergänzt K41 (in Config B trägt nur der Abstand, weil dort alle Blöcke gleich groß sind).

Dass die vergrößerten Blöcke vor dem Label beginnen (−1,1 bis −2,5 s), ist kein Widerspruch: das Label wird nach der Handlung gesetzt, der Blockbeginn ist der Zyklusstart, die Ereignisdaten liegen darin.

## 59.4 K27 erneut bestätigt

Paarabstand des Bewegungsmelders in allen fünf Trials: 3,782 / 3,825 / 3,841 / 3,854 / 3,857 s — vollständig im bekannten Band 3,774–3,887 s. Stabilster Wert im ganzen Datensatz.

Label-Genauigkeit −0,674 bis +0,142 s, deutlich besser als `E-M-D run02` (−1,785 bis +1,833 s).

## 59.5 K35 ein sechstes Mal, mit fünf Spitzen

Port 443 ohne App-Peer, 30-s-Bins: +240 s (47), +540 s (49), +840 s (47), +1140 s (48), +1440 s (48). Abstand exakt 300 s, Höhe 47–49. Durch die längere Aufnahmedauer so deutlich wie in keinem Run zuvor.

## 59.6 Byteraten je Config — Stand jetzt

| Config | App | API-Client | Byte/s |
|---|---|---|---:|
| A | zu | aus | 76,1 |
| C | offen | aus | 252,1 (E-M-C) / 279,9 (E-W-C) |
| B | zu | an | 543,7–586,1 |

## 59.7 Gap-Versatz je Ereignistyp

| Typ | Abweichung vom Plan |
|---|---|
| Fenster | +1,1 bis +2,0 s |
| Erschütterung | +2,6 bis +3,1 s |
| Bewegung | +1,8 bis +7,0 s (dieser Run +2,7 bis +4,9) |

Immer einseitig positiv. Der Versatz wächst mit der Dauer der Handlung. Stützt offenen Punkt 178.

# 60. Pipeline-Lauf nach den neuen Aufnahmen geprüft (15.09.2026)

Alle neun Skripte gelaufen, alle Ausgaben Stufe für Stufe geprüft. **Kein Fehler.** Details im Prüfbericht `02_BL_events/Pipeline_Pruefbericht_15092026.md`.

Datensatz jetzt **38 Runs**, 368 745 Pakete eingelesen, 368 254 im Gültigkeitsfenster. `\NRuns` 32 → 38, 47 Makros in `zahlen.tex`.

Wichtigste bestandene Invarianten:

- `n_outside_window = 0` in allen 38 Runs und `in_valid_window` bei 283 von 283 API-Meldungen — **beim Fensterbeschnitt geht kein Ereignis und keine Meldung verloren**
- `check_extract_delta` und `check_cut_delta` in `traffic_volume.csv` überall 0
- der Fensterbeschnitt der sechs neuen Runs deckt sich in allen 12 Kanal-Dateien exakt mit der Nachrechnung aus den pcap-Zeitstempeln
- `Dumpcap 4.4.15` auf allen 38 ETH0-Dateien, `TShark 4.6.6` in allen 170 Manifest-Zeilen — **kein Versionsbruch**, der Verzicht auf `apt upgrade` hat gehalten

## 60.1 K48 — Die Negativbeispiele hängen zu 86 % an B-LONG

Von 27,8 h freier (nicht gesperrter) Zeit stammen **24,0 h aus `B-LONG/run01`**.

| Config | Fenster | frei | Anteil |
|---|---:|---:|---:|
| A | 1,29 h | 0,49 h | 38 % |
| B ohne B-LONG | 5,05 h | 1,74 h | 34 % |
| C | 1,10 h | **0,25 h** | 23 % |
| D | 2,18 h | 0,81 h | 37 % |
| B-LONG | 24,00 h | 24,00 h | 100 % |

Ohne B-LONG bleiben **3,8 h**, in Config C nur **15 Minuten**.

**Doppelter Confounder:** bei gleichverteilter Ziehung stammen ~86 % der Negativfenster aus einer einzigen Aufnahme in Config B, während die Positivbeispiele aus allen vier Configs kommen. Ein Modell kann „Negativ" lernen, indem es B-LONG wiedererkennt.

Dazu: B-LONG war als Aufnahme für die **Fehlalarmrate** vorgesehen (Punkt 169). Dieselbe Aufnahme kann nicht Trainingsquelle und ungesehener Testsatz sein.

Auswege: (1) Negativfenster je Run deckeln, (2) nach Config schichten, (3) **zweite lange Baseline in Config A aufnehmen** — löst beides und kostet nur Wartezeit. Die Entscheidung gehört ins `manifest.json` der Feature-Version.

## 60.2 K49 — Ereignisruns liefern praktisch keine Negativbeispiele

Nur **1,06 h von 7,40 h (14 %)** der Ereignisruns sind frei. Sieben Runs sind zu 100 % gesperrt:

- `E-W-A`, `E-W-C`, `E-M-A`, `E-M-C`, `E-S-A`, `E-S-C` je run01 — kein API-Client, also `no_api_reference` über den ganzen Run
- `E-S-B/run01` — 10 Meldungen à 210 s Sperre überdecken das 480-s-Fenster vollständig

Für die Positivbeispiele unkritisch (alle Labels liegen im Fenster). Es heißt nur: aus diesen Runs dürfen keine Negativfenster gezogen werden, und genau das setzt die Sperrlogik um. Bei den neuen Erschütterungsruns mit gespreizten Pausen bleiben immerhin 3,8 % (run03) und 6,4 % (run04) frei.

## 60.3 K50 — Byterate auf eth0 trennt die Config, nicht das Ereignis

| Config | ETH0-Byterate | mittlere Paketgröße |
|---|---|---|
| A | 76–113 B/s | 128 B |
| C | 252–280 B/s | 174–178 B |
| B | 451–646 B/s | 250–254 B |
| D | 605–776 B/s | 250–254 B |

Drei klar getrennte Bänder, keine Überlappung zwischen A, C und B/D. **Ein Volumenmerkmal auf eth0 misst vor allem den Abonnentenzustand.** Bei gemischten Configs im Trainingssatz ist das ein Confounder — entweder als Schichtungsvariable behandeln oder bewusst als Merkmal ausweisen.

Zigbee dagegen trennt Baseline (0,61–0,73 /s) sauber von Ereignisruns, die drei Ereignistypen aber nur teilweise: Bewegung 0,82–0,88, Erschütterung 1,00–1,22, Fenster 1,05–1,10 /s — S und W überlappen.

## 60.4 K51 — Korrektur: die längste Zigbee-Stille liegt bei 9,6 s, nicht 7,8 s

In 37 von 38 Runs liegt `max_iat_s` auf Zigbee zwischen 7,51 und 7,77 s. **`E-S-B/run02` fällt mit 9,577 s heraus.**

Kein Frameverlust: derselbe Run hat `loss_frames = 0`, also keine einzige Lücke im NWK-Frame-Counter. Die Stille ist echt.

Die Aussage „die längste Funkstille ist gedeckelt" stimmt weiterhin und trägt die 12-s-Untergrenze des Fensterbands, aber **die Zahl im Text muss 9,6 s lauten, nicht 7,8 s.** ETH0 liegt bei 9,63–9,99 s.

## 60.5 Kleinere Punkte

- `extraction_manifest.csv` ist ein **Protokoll, keine Tabelle**: 170 Zeilen für 76 Dateien, 63 davon mehrfach, eine dreifach. So gewollt. Wer später auf `(condition, run, channel)` joint, bekommt Dubletten. Aktuell liest kein Skript die Datei.
- 3 unbekannte Dienstkennungen in `api_events.csv` (2× B-LONG, 1× B-SESSION), als `kind = unknown` erhalten statt verworfen — richtig. `DA25297D-…` ist der bekannte App-Client-Datensatz.
- `capture_os` und `capture_application` sind bei allen 38 Zigbee-Dateien leer — einfaches pcap hat keinen Optionsblock. Kein Fehler.
- `snaplen` bei ETH0 ist `(not set)` — pcapng führt keinen Snaplen im Dateikopf. Kein Fehler.

## 60.6 Neue offene Punkte

**182** — Entscheiden, ob `B-LONG/run01` Trainingsquelle für Negative **oder** Fehlalarm-Testsatz ist. Beides gleichzeitig geht nicht. Solange keine zweite Langzeitaufnahme existiert, ist das eine echte Einschränkung und gehört in die Grenzen.

**183** — In `build_features.py` die Zahl der Negativfenster je Run deckeln und nach Config schichten. Beides im `manifest.json` dokumentieren.

**184** — Die Zahl für die längste Zigbee-Funkstille im Text auf **9,6 s** korrigieren (K51).

# 61 Merkmalsbewertung: 14 Papervorschläge gegen die eigenen Daten gemessen

Stand 16.09.2026. Fünf der Vorschläge als `build_features_v2.py` implementiert und einzeln zugeschaltet. Leave-one-run-out über 36 Runs, 499 Fenster, Random Forest, MacroF1 über 5 Seeds gemittelt.

## 61.1 K52 — Auf Zigbee bringt keiner der Papervorschläge etwas

| Merkmalsmenge | MacroF1 | ± |
|---|---:|---:|
| v1 (eigener Satz, 39 Spalten) | **0,900** | 0,009 |
| + `len_std` (ZPA) | 0,896 | 0,005 |
| + IAT-Histogramm 9 Bins (Z-IoT) | 0,901 | 0,002 |
| + Richtungsaufteilung | 0,901 | 0,004 |
| + Teilfensterprofil 8×5 s (Peek-a-Boo) | 0,889 | 0,006 |
| + Längensequenz 6 Frames (IoTEvent) | 0,897 | 0,005 |
| v2 (alles, 84 Spalten) | 0,894 | 0,005 |

Alle Differenzen liegen unter der Seed-Streuung — ein bis zwei Fenster von 172. Grund: die `zbEV_`-Familie misst dieselbe Information direkt und in der besseren Form. Ein Histogramm über ~40 Frames je Fenster ist eine schlechtere Darstellung derselben Abstände als `d1, d2, d_min, d_max`.

## 61.2 K53 — Das Teilfensterprofil ist die erste eth0-Menge über der Trivialregel

Detektion, nur A/C, 106 Fenster:

| Merkmalsmenge | MacroF1 |
|---|---:|
| Trivialregel „immer `none`" | 0,384 |
| v1 | 0,364 |
| + `len_std` + IAT-Histogramm | 0,341 |
| + Richtungsaufteilung | 0,234 |
| **+ Teilfensterprofil 8×5 s** | **0,504** |
| v2 (alles) | 0,432 |

Die wichtigsten Spalten sind `ethSW_sw6_bytes` und `ethSW_sw2_bytes` — *wann* im Fenster die Bytes kommen, nicht wie viele. Deckungsgleich mit K47 (in Config C trennt die Blockgröße, und die Blöcke liegen ereignisrelativ). Bei `A-ZB-strikt` ebenfalls 0,629 → 0,750, aber auf nur 40 Fenstern.

**Konsequenz:** Teilfensterprofil in Stufe B für beide Kanäle rechnen, in Stufe C nur den eth0-Sets zuschalten.

## 61.3 K54 — Eine Handregel auf `zbEV_d1` allein schafft 0,681

`zbEV_d1` = Abstand erstes zu zweitem 52-B-Frame im Fenster:

| Klasse | Median | Spanne |
|---|---:|---|
| `window_open` | 1,74 s | 1,49–29,52 |
| `window_close` | 4,69 s | 0,00–32,67 |
| `motion` | 3,82 s | 2,03–3,89 |
| `shock` | 30,01 s | 0,00–33,52 |

Das sind die Zeitkonstanten der Geräte: 30 s Haltezeit Erschütterungssensor, 3,8 s Bewegungsmelderpaar. Regel `3,5≤d1≤4,2 → motion`, `d1≥25 → shock`, `d1<2,5 → window_open`, sonst `window_close`: **124/182 = 0,681**.

Der Random Forest holt 0,900. Die Differenz liegt fast vollständig bei `window_close` (Regel 6/49, Modell sauber). **Diese Baseline gehört in die Arbeit** — sie beantwortet „braucht es dafür ein Modell" mit einer Zahl und zeigt, welche Klasse die eigentliche Aufgabe ist.

## 61.4 K55 — `zbREL_evsrc_iat_med` hat die Rolle der Kurzadressen übernommen

Wichtigste Merkmale, A-ZB Klassifikation: `zbEV_d1` 0,104 · `zbEV_d_min` 0,098 · `zbEV_d_max` 0,075 · `zb_share_cmd` 0,066 · `zbREL_evsrc_iat_med` 0,048 · `zb_share_data` 0,045 · `zbLEN_len43` 0,041.

`zbREL_evsrc_iat_med` misst die Pollrate des meldenden Knotens (15,01 s Bewegungsmelder, 7,49 s Kontakt) — eine **Firmwareeigenschaft**, keine Testbedeigenschaft. Der Ersatz der festen Kurzadressen hat 0,906 → 0,900 gekostet.

## 61.5 Urteile je Paper

**Übernehmen:** Peek-a-Boo / Smart Home is No Castle (Teilfensterprofil, nur eth0).
**Bereits drin:** Ahsan et al. (Bursts), Analyzing Zigbee Traffic (Rahmentypanteile), ZLeaks (Periodizität), PINGPONG (unsere 52-B-Regel *ist* eine Signatur der Länge 1), CP-IoT (Abstand zum Normalprofil = IDS-Schicht 2; Ursache-Wirkung = `zbEV_paar_1_5s`), BehavIoT (implizite Trennung periodisch/ereignisgetrieben).
**Gemessen und verworfen:** ZPA (`len_std`), Z-IoT (IAT-Histogramm; 300 Bins bei ~40 Frames ohnehin sinnlos), IoTEvent (Längensequenz), Richtungsaufteilung.
**Nicht machen:** DÏoT (GRU bei 182 Positivbeispielen nicht verteidigbar), WiFinger (klassenabhängige Fensterlängen brechen die einheitliche Fensterdefinition, auf der alle Set-Vergleiche beruhen).
**Offen als Experiment:** IoTAthena — Poll/ACK als Vorverarbeitung herausfiltern und alle Merkmale auf dem Rest rechnen. Kein Merkmal, sondern ein Durchlauf. Erst nach den zweiten A/C-Runs sinnvoll.

## 61.6 Neue offene Punkte

**185** — `B-LONG/run01` hat keine aufbereiteten Paketdaten in `prepared/`; die 499 Fenster enthalten nur Ereignisruns. Für den Angreifer egal, für die IDS-Fehlalarmmessung ist es der ganze Punkt. Muss vor Schicht 2 laufen.

**186** — `A-ETH`, `A-BOTH` und `A-ZB-strikt` stehen alle auf 40 Ereignisfenstern, und genau dort schwanken die Ergebnisse. Die sechs zweiten A/C-Runs verdoppeln sie und sind damit der größte Hebel im Angreiferteil — größer als jede Merkmalsidee aus den Papern.

**187** — Teilfensterprofil (`feat_teilfenster`, 16 Spalten je Kanal) in `build_features.py` aufnehmen, in Stufe C nur den eth0-Sets zuschalten.

**188** — Handregel-Baseline auf `zbEV_d1` als Vergleichswert in Kapitel 5 aufnehmen (0,681 gegen 0,900).

# 62 Korrektur und neuer Befund: der 2-Stunden-Takt von `0x748c`

Stand 16.09.2026.

## 62.1 Korrektur zu K52/K53 und zu offenem Punkt 185

**Ich hatte behauptet, `B-LONG/run01` habe keine aufbereiteten Paketdaten. Das war falsch.** Die Dateien liegen in `prepared/zigbee/B-LONG/run01/` (14 MB) und `prepared/eth/B-LONG/run01/` (54 MB); sie waren lediglich nicht in meine Arbeitsumgebung übertragen. Offener Punkt 185 entfällt.

Nachgeholt: **2658 Fenster statt 499**, davon 2159 aus der 24-h-Baseline.

Die Zahlen aus Kapitel 61 bleiben gültig — die Klassifikation nutzt nur Ereignisfenster, und `A-ETH` filtert auf Config A/C, während B-LONG Config B ist. Was sich ändert, sind die Detektions- und die IDS-Zahlen.

## 62.2 K56 — Die 52-Byte-Regel ist **nicht** fehlalarmfrei: ein 2-Stunden-Takt

In der 24-h-Baseline treten **12 Frames mit 52 Byte** auf, obwohl kein Sensorereignis stattfand.

| | Wert |
|---|---|
| Absender | `0x748c` (Kontakt-/Erschütterungsknoten) |
| Ziel | `0x0000` (Koordinator) |
| Frametyp | Data (`0x0001`) |
| Abstand | **7201,35 s ± 0,03 s** über 11 Intervalle |
| Vorkommen in 24 h | 12 |

Also alle **zwei Stunden plus 1,35 s**, mit einer Streuung von 30 ms. Das ist kein Ereignis, sondern ein periodischer Statusbericht des Knotens — der Form nach ein Batterie- oder Attributreport mit maximalem Reportintervall von zwei Stunden. (Die Deutung als Batteriereport ist plausibel, aber **nicht verifiziert** — dafür müsste man den Inhalt entschlüsseln, was in der Entscheidungskette ausgeschlossen ist.)

**Folge für die Detektion:**

| Verfahren | Acc | MacroF1 | Konfusion |
|---|---:|---:|---|
| Regel `zbLEN_len52 > 0` | 0,9955 | 0,9819 | 12 FP, 0 FN |
| Random Forest auf `A-ZB` | 0,9947 | 0,9788 | 12 FP, 2 FN |

Über 2646 Fenster, 172 positiv. Die bisherige Aussage „Detektion 1,000" galt für 499 Fenster ohne Langzeitbaseline und ist damit **überholt**. Richtig ist: **kein einziger verpasster Ereignisframe, aber 12 Fehlalarme pro Tag.**

Die Fehlalarme sind allerdings trivial entfernbar, weil der Takt auf 30 ms stabil ist: ein 52-B-Frame, das in ein 2-h-Raster fällt, ist der Statusbericht. Damit wird die Regel wieder fehlalarmfrei — aber die Einschränkung gehört benannt, und sie ist ein eigenes Ergebnis: **ein passiver Angreifer, der nur die Rahmenlänge auswertet, bekommt zwölfmal am Tag ein falsches Ereignis gemeldet, solange er den Statustakt nicht kennt.**

## 62.3 K57 — Die kurzen Baselines konnten diesen Befund nicht finden

| Aufnahme | Dauer | 52-B-Frames |
|---|---:|---:|
| `B-A` run01/02 · `B-B` run01–04 · `B-C` run01 · `B-D` run01/02 · `B-SESSION` run01/02 | je **14,8–14,9 min** | **je 0** |
| `B-LONG` run01 | **1439,9 min** | **12** |

Elf Baselines à 15 min sind zusammen 2,75 h. Bei einem 2-h-Takt sind darin rund 1,4 Vorkommen zu erwarten — dass keines auftrat, ist kein Widerspruch, sondern Zufall bei zu kurzer Beobachtung.

**Die methodische Lehre gehört in die Arbeit:** eine 15-Minuten-Baseline kann periodische Hintergrundprozesse mit Periode über ~15 min grundsätzlich nicht sehen. Alle Aussagen der Form „kommt im Normalbetrieb nie vor" sind nur so stark wie die längste Baseline. Auch die 24-h-Aufnahme deckt einen 12-h-Takt nur zweimal ab. Das ist ein unabhängiges Argument für die zweite Langzeitaufnahme und für eine explizite Grenzangabe im Text.

## 62.4 K58 — Das IDS-Einklassenmodell ist deutlich besser als berichtet

Die 31 Alarme pro Tag aus dem Prototyp waren ein Artefakt von 487 Trainingsfenstern. Mit der 24-h-Baseline, Zeitschnitt zwei Drittel Training / Schutzabstand / letztes Drittel Fehlalarmmessung (1439 Trainings-, 718 Testfenster = 8,0 h, kleinste auflösbare FP-Rate **0,139 %**):

| Set | contamination | FP-Rate | Alarme/Tag | Alarm auf ungesehenen Ereignissen |
|---|---:|---:|---:|---:|
| **B-ZB** | 0,005 | **0,00 %** | **0** | 7,7 % |
| **B-ZB** | 0,002 | **0,00 %** | **0** | 3,3 % |
| B-ALL | 0,005 | 0,14 % | 3,0 | 5,5 % |
| B-ALL | 0,002 | 0,00 % | 0 | 3,3 % |

Alarmrate auf Ereignisfenstern leave-one-run-out gemessen (der jeweilige Run war nicht im Training).

Zwei Dinge daran:

- **`B-ZB` ist besser als `B-ALL`.** Die eth0-Merkmale erzeugen Fehlalarme, statt welche zu verhindern. Passt zu K50: eth0 ist config-getrieben und damit unruhiger.
- „Null Fehlalarme" heißt hier **unter 0,139 %**, also unter 3 Alarmen am Tag — mehr gibt die 8-h-Messstrecke nicht her. Die zweite Langzeitaufnahme verbessert genau diese Auflösung.

**Korrektur am Nachtrag in `IDS_Entwurf.md`:** der dortige Vergleich „Regel 0 Alarme/Tag gegen Modell 31 Alarme/Tag" ist damit hinfällig. Das Modell liegt jetzt ebenfalls bei 0 messbaren Fehlalarmen. Der Watchdog bleibt trotzdem überlegen, aber aus einem anderen Grund: seine Garantie ist ein **gemessener Abstand** (7,77 s gegen 30 s Schwelle über alle 2658 Fenster), keine Fehlalarmrate mit Auflösungsgrenze.

## 62.5 K59 — Watchdog-Schwelle jetzt über 2658 Fenster belegt

| Gruppe | n | max `zb_iat_max` | p99 | max `eth_iat_max` |
|---|---:|---:|---:|---:|
| B-LONG (24 h) | 2159 | 7,77 s | 7,52 s | 9,98 s |
| übrige Baselines | 242 | 7,77 s | 7,52 s | 9,98 s |
| Ereignisfenster | 182 | 7,77 s | 7,77 s | 9,99 s |
| freie Fenster in Ereignisruns | 75 | 7,59 s | 7,59 s | 9,98 s |

Über **alle 2658 Fenster**: kein einziges mit Funkstille über 10 s, keines über 20 s, keines über 30 s. Die 30-s-Schwelle hat damit einen Abstand von Faktor 3,9 und ist jetzt auf einem vollen Tag Normalbetrieb belegt, nicht mehr auf 499 Ereignisfenstern.

## 62.6 Neue offene Punkte

**189** — Offenen Punkt 185 streichen (war mein Irrtum).

**190** — Den 2-h-Statustakt von `0x748c` in Kapitel 3b/4 aufnehmen: als vierten Hintergrundtakt neben Long-Poll 31,31 s, App 20,14 s und Cloud 300 s. Und die Aussage „52 Byte kommt in keiner Baseline vor" im Text auf die kurzen Baselines einschränken.

**191** — *(direkt geprüft, siehe 62.7)* — `0x7995` hat keinen solchen Takt. Offen bleibt nur, ob in einzelnen Ereignisfenstern ein Statusframe mitgezählt wurde; die Einzelanalysen sprechen dagegen (52-B-Zahl = Long-Poll-Zahl, 24:24, 10:10, 22:22).

**192** — Detektionsergebnis im Text von „1,000" auf **0,9955 (Regel) bzw. 0,9947 (Modell), 12 FP/Tag** korrigieren.


## 62.7 K60 — `0x748c` hat drei periodische Statusberichte, `0x7995` keinen

Vollständiges Längenprofil der 24-h-Baseline:

| Absender | Längen (Anzahl in 24 h) |
|---|---|
| `0x748c` | 10 B ×12447 · 43 B ×57 · 46 B ×54 · **50 B ×12** · **52 B ×12** · **57 B ×3** · 53 B ×2 |
| `0x7995` | 10 B ×8199 · 43 B ×323 · 46 B ×160 · 51 B ×159 · 48 B ×158 · 53 B ×2 · 50 B ×2 · 55 B ×1 |
| `0x0000` | 49 B ×5871 · 45 B ×5415 · 43 B ×581 · 48 B ×171 · 47 B ×4 |
| ACK (ohne Adresse) | 3 B ×22483 |

Die drei periodischen Berichte von `0x748c`:

| Länge | n | Periode | Streuung |
|---:|---:|---:|---:|
| 50 B | 12 | 7201,35 s (2 h) | ± 0,02 s |
| 52 B | 12 | 7201,35 s (2 h) | ± 0,02 s |
| 57 B | 3 | 28807,19 s (8 h) | ± 0,64 s |

Die beiden 2-h-Berichte sind **nicht gleichzeitig**, sondern gegeneinander um **628,47 s ± 0,01 s** versetzt. Gleiche Periode, konstanter Versatz — das sieht nach **zwei Diensten auf demselben Knoten** aus, die je alle zwei Stunden berichten und deren Timer rund zehn Minuten versetzt gestartet wurden. Das passt zu dem, was wir über `0x748c` ohnehin wissen: dort sitzen ShutterContact **und** VibrationSensor auf einem Gerät. (Plausible Deutung, **nicht verifiziert** — belegt ist nur der Takt.)

**`0x7995` hat keinen vergleichbaren Bericht.** Seine seltenen Längen (53/50/55 B) kommen ein- bis zweimal in 24 h ohne erkennbare Periode vor. Damit beantwortet sich offener Punkt 191: der 2-h-Fehlalarm betrifft nur den Kontakt-/Erschütterungsknoten.

Nebenbefund: das eine Ereignisfenster mit `zb_len_max = 57` ist mit hoher Wahrscheinlichkeit ein zufällig mitgeschnittener 8-h-Bericht, kein Ereignis.
