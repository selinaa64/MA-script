# Analyse E-W-C run01

## Ergebnis

**Ja, der Run war erfolgreich.** QC gesamt `OK`, alle fünf Trials `OK` in Label, Anker und Coverage. Der Zigbee-Teil ist der bisher sauberste Fenster-Run überhaupt: 24 Anker, in jedem Trial exakt das erwartete Muster, und alle fünf Öffnungen haben eine Erschütterung ausgelöst.

Damit ist die C-Spalte für Fensterereignisse gefüllt und das 2×2 vollständig.

Der Run liefert außerdem einen Befund, der über ihn hinausgeht: **auch die geöffnete App macht Ereignisse auf dem IP-Kanal sichtbar** — und zwar über die Cloud, obwohl der lokale API-Client aus war. 10 von 10 Ereignissen sind erkennbar.

## Aufnahme

- 2026-09-15, 12:52:26 bis 13:10:40 UTC
- Ethernet: 1696 Pakete über 1081,2 s, 302 645 Byte, 279,9 Byte/s
- Zigbee: 1173 Frames über 1084,9 s
- Config C: App **offen**, lokaler API-Client **aus**
- Nachlauf nach dem letzten Close: 358,2 s

Der Hold-/Gap-Plan spiegelt `E-W-D run02` — das ist der Partner für die Client-Ablation (dort App offen **und** API-Client an).

### Byteraten der drei bisher gemessenen Konfigurationen

| Config | App | API-Client | Byte/s auf eth0 |
|---|---|---|---:|
| A (`E-W-A run01`) | zu | aus | 76,1 |
| **C (dieser Run)** | **offen** | **aus** | **279,9** |
| B (`E-W-B-GEN run01`) | zu | an | 586,1 |

Die offene App allein vervierfacht den Verkehr gegenüber Config A.

## Zigbee — der sauberste Fenster-Run bisher

- 1173 Frames, 1,08 Frames/s
- Absender: `0x748c` 354, `0x0000` 177, `0x7995` 123
- MAC-Typen: 516 Bestätigungen, 440 Polls, 214 NWK-Frames, 3 Beacons (siehe unten)
- **24 rohe 52-B-Anker**, 0 Retransmissions
- Ankerabstände zum Label: −0,231 s bis +0,121 s, alle deutlich innerhalb der Toleranz

| Trial | Haltezeit | Anker | erwartet | Anker relativ zum Öffnen |
|---|---:|---:|---:|---|
| 1 | 6,48 s | 4 | 4 | −0,23 / +1,45 / +6,29 / +38,81 |
| 2 | 29,11 s | 4 | 4 | −0,14 / +1,73 / +28,91 / +61,39 |
| 3 | 121,90 s | 6 | 6 | +0,04 / +1,70 / +31,71 / +121,73 / +124,13 / +154,14 |
| 4 | 16,98 s | 4 | 4 | +0,12 / +2,04 / +16,82 / +49,01 |
| 5 | 41,45 s | 6 | 6 | +0,01 / +1,74 / +31,74 / +41,31 / +43,72 / +73,74 |

Die Ankerzahl folgt exakt der bekannten Regel — Haltezeit über 30 s ergibt sechs Anker, darunter vier. **Alle fünf Öffnungen haben eine Erschütterung ausgelöst** (+1,45 bis +2,04 s). Das war in `E-W-B-GEN run01` bei zwei von fünf Trials nicht der Fall; hier stimmt es durchgehend.

### Drei Beacon-Frames — sehr wahrscheinlich Übertragungsfehler

Bei +64,0 / +64,9 / +65,8 s liegen drei Frames vom MAC-Typ Beacon (0x0000), 18 / 18 / 15 Byte. In keinem anderen Fenster-Run (`E-W-A run01`, `E-W-B run02/03`, `E-W-D run01`, `E-W-B-GEN run01`) tritt auch nur ein einziger auf.

Der Inhalt spricht dagegen, dass es echte Beacons sind:

```text
keine Quelladresse, keine Quell-PAN, keine Zieladresse
Frame Version: IEEE Std 802.15.4-2003
Sequence Number Suppression: True
  -> Wireshark: "Sequence Number Suppression invalid for 802.15.4-2003 and 2006"
```

Ein echter Beacon trägt immer eine Quell-PAN. Ein Frame ohne jede Adresse und mit widersprüchlichen Feldern ist mit hoher Wahrscheinlichkeit ein durch Bitfehler verfälschter Frame, den der Dissector als Beacon liest.

**Das ist der erste beobachtete Fall der in Abschnitt `sec:metadaten` beschriebenen Konsequenz von `wpan-nofcs`:** weil die Aufnahme keine Prüfsumme enthält, können verfälschte Frames nicht verworfen werden und landen mit falscher Interpretation in der Datei. Für die Aufbereitung heißt das: Frames ohne Adressfelder gehören verworfen, nicht als Protokollereignis gezählt.

## Ethernet — die offene App ist deutlich sichtbar

```text
1628 TCP, davon 912 TLS-Records — alle auf Port 443
  12 DNS, 56 ARP, kein NTP

910 × PSH+ACK
706 × ACK
  6 × FIN-ACK
  3 × SYN
  3 × SYN-ACK
  1 Retransmission
```

Mittlere Paketgröße 178,4 Byte, größtes Paket 1466 Byte.
**0 Pakete auf Port 8444** — korrekt für Config C, der lokale API-Client war aus.

Gegenstellen:

| Adresse | E-W-C run01 | zum Vergleich E-W-A run01 |
|---|---:|---:|
| **63.183.45.32** | **975** | **23** |
| 139.15.9.199 | 438 | 23 |
| 18.159.29.175 | 106 | – |
| 3.73.110.61 | 66 | – |
| 3.67.219.152 | 43 | 17 |
| 192.168.4.1 | 12 | – |

Die App kommuniziert nicht lokal mit dem Controller — es liegt kein einziges Paket zwischen Telefon und Controller auf eth0. Der gesamte Zusatzverkehr läuft über **63.183.45.32**, also über die Cloud. Der Weg ist demnach App → Cloud → Controller.

### Die offene App erzeugt einen 20-s-Takt

Der Verkehr zu `63.183.45.32` zerfällt in klar getrennte Blöcke. Ohne Ereignis:

```text
Abstand:   Median 20,15 s  (36 von 46 Abständen runden auf 20 s)
Größe:     Median 15 Pakete, Maximum 16
```

Das ist ein zweiter periodischer Hintergrundtakt neben den bereits bekannten — der lokale API-Client läuft mit 31,31 s, der Controller kontaktiert die Cloud alle 300 s, und die offene App fügt 20,15 s hinzu. Für die Merkmalsbildung bedeutet das: **je nach Config liegen unterschiedliche periodische Muster im Hintergrund.** Ein Modell, das auf Config B trainiert wurde, sieht in Config C ein anderes Grundrauschen.

### Alle zehn Ereignisse sind auf dem IP-Kanal erkennbar

| Ereignis | passender Block | Größe | Abstand | erkennbar über |
|---|---:|---:|---:|---|
| T1 open | +46,81 s | **43** | 20,16 | Größe |
| T1 close | +54,62 s | 11 | **7,81** | Abstand |
| T2 open | +156,21 s | **23** | **8,54** | Größe + Abstand |
| T2 close | +185,26 s | 11 | **6,99** | Abstand |
| T3 open | +332,36 s | **29** | **13,99** | Größe + Abstand |
| T3 close | +456,43 s | 15 | **2,40** | Abstand |
| T4 open | +576,34 s | **30** | **9,21** | Größe + Abstand |
| T4 close | +593,04 s | 14 | **16,70** | Abstand |
| T5 open | +690,06 s | **31** | **4,29** | Größe + Abstand |
| T5 close | +731,36 s | 11 | **9,57** | Abstand |

**Kein einziger ereignisferner Block überschreitet 16 Pakete.** Die fünf Blöcke mit 23 bis 43 Paketen fallen alle auf ein Öffnen — das Öffnen erzeugt mehr Cloud-Verkehr als das Schließen, weil Kontakt und Erschütterung zusammenfallen.

Damit sind in Config C **zwei unabhängige Merkmale** verfügbar: die Blockgröße und der Abstand zum 20-s-Takt. In Config B trug nur der Abstand, weil dort Leerlauf- und Ereignisblöcke gleich groß sind.

### Einordnung in die Ablation

| Config | App | API-Client | Ereignis auf eth0 sichtbar? |
|---|---|---|---|
| A | zu | aus | **nein** (0 von 10, `E-W-A run01`) |
| C | offen | aus | **ja** (10 von 10, dieser Run) |
| B | zu | an | ja, über den Blockabstand (`E-W-B-GEN run01`) |

Damit ist klar: **nicht der lokale API-Client allein macht Ereignisse sichtbar.** Jeder aktive Abonnent — lokaler Client oder geöffnete App — erzeugt eine beobachtbare Reaktion, nur über verschiedene Wege und mit verschiedenen Signaturen.

Eine Einschränkung: `E-W-A run01` spiegelt `E-W-B run02`, dieser Run spiegelt `E-W-D run02`. A und C haben also **nicht** dieselben Zeitpläne. Für die hier gezogene Aussage — gibt es überhaupt ein Ereignissignal — spielt das keine Rolle, für quantitative Vergleiche zwischen A und C aber schon. Der saubere zeitgleiche Partner dieses Runs ist `E-W-D run02`.

### K35 ein fünftes Mal

Port 443 ohne den App-Peer, 30-s-Bins: Spitzen bei +240 s (50 Pakete), +540 s (49) und +840 s (48), Abstand exakt 300 s.

## Hold- und Gap-Zeiten

| Trial | Hold geplant | tatsächlich | Abweichung |
|---|---:|---:|---:|
| 1 | 5 s | 6,476 s | +1,48 s |
| 2 | 28 s | 29,113 s | +1,11 s |
| 3 | 120 s | 121,898 s | +1,90 s |
| 4 | 15 s | 16,981 s | +1,98 s |
| 5 | 40 s | 41,455 s | +1,46 s |

| Gap | geplant | tatsächlich | Abweichung |
|---|---:|---:|---:|
| 1 | 100 s | 101,564 s | +1,56 s |
| 2 | 145 s | 146,887 s | +1,89 s |
| 3 | 120 s | 122,034 s | +2,03 s |
| 4 | 95 s | 96,877 s | +1,88 s |

Alle Abweichungen zwischen +1,1 und +2,0 s und einseitig positiv — wie in allen Fenster-Runs.

## Capture / QC

- `qc.csv`: `E-W-C,1,1696,1173,24,0,OK,NA,OK` — **Gesamt-QC `OK`**
- alle fünf `window_trial_qc`-Zeilen `OK` in Label, Anker und Coverage
- Synchronität: Paketspannen 1081,2 s (Ethernet) gegen 1084,9 s (Zigbee), Differenz 3,73 s bei 15 s Toleranz
- 0 Pakete auf 8444 — korrekt für Config C

## Schlussfolgerung

1. **Der Run ist gültig und ohne Einschränkung verwendbar.** Die C-Spalte für Fensterereignisse ist gefüllt, das 2×2 vollständig.
2. **Neuer Befund für RQ3: auch die geöffnete App macht Ereignisse sichtbar**, über die Cloud statt über den lokalen Client. 10 von 10 Ereignissen erkennbar, über Blockgröße und Blockabstand.
3. **Die offene App hat ihren eigenen Takt von 20,15 s.** Damit sind drei verschiedene periodische Hintergrundmuster bekannt: 20,15 s (App), 31,31 s (lokaler Client), 300 s (Controller zur Cloud). Welche davon vorliegen, hängt von der Config ab — das muss die Merkmalsbildung berücksichtigen.
4. **Die drei Beacon-Frames als Aufnahmeartefakt behandeln** und in der Aufbereitung verwerfen. Sie sind der erste beobachtete Fall der fehlenden Prüfsumme bei `wpan-nofcs` und gehören als Beispiel in Abschnitt `sec:metadaten`.
5. **Für quantitative A-gegen-C-Vergleiche** gilt die Einschränkung, dass die beiden Runs unterschiedliche Zeitpläne haben. Der zeitgleiche Partner dieses Runs ist `E-W-D run02`.
