# Analyse E-W-A run01

## Ergebnis

**Die Aufnahme ist gültig und verwendbar.** Beide Kanäle sind vollständig, die QC steht auf `OK`, und der Ethernet-Kanal zeigt zum ersten Mal in diesem Run das Bild, das die Referenz `B-A/run01` unter derselben Config zeigt: aufgebaute TLS-Verbindungen zur Bosch-Cloud statt Verbindungsversuchen.

Damit ist der dritte Versuch der erste brauchbare. Die beiden vorherigen bleiben als Ausfalldokumentation erhalten.

## Aufnahme

- 2026-09-15, 07:31:19 bis 07:49:25 UTC
- Zigbee: 1147 Frames über 1081,0 s
- Ethernet: 649 Pakete über 1085,1 s, 82 538 Byte
- Config A: App geschlossen, lokaler API-Client aus

## Ethernet

Der Verbindungsaufbau funktioniert:

```text
295 TCP-Pakete
  3 × SYN
  3 × SYN-ACK
283 × ACK
284 × PSH+ACK
  6 × FIN-ACK
  0 Retransmissions
```

Weitere Protokolle: 281 TLSv1.2, 48 ARP, 12 DNS, 6 NTP, 3 TLSv1, 2 ICMPv6, 2 MDNS.
Größtes Paket 1466 Byte, mittlere Paketgröße 127,2 Byte, 76,1 Byte/s.

**Auf Port 8444 liegt kein einziges Paket** — korrekt für Config A, der lokale API-Client war aus.

Gegenstellen:

| Adresse | Pakete |
|---|---:|
| 139.15.9.199 | 218 |
| 18.199.196.115 | 34 |
| 63.183.45.32 | 23 |
| 3.67.219.152 | 17 |

### Vergleich mit der Referenz

| | B-A/run01 | E-W-A/run01 |
|---|---:|---:|
| Pakete | 907 | 649 |
| Dauer | 894 s | 1085 s |
| Paketrate | 1,01 /s | 0,60 /s |
| SYN | 3 | 3 |
| SYN-ACK | 3 | 3 |
| ACK | 590 | 283 |
| Daten (PSH+ACK) | 242 | 284 |
| Retransmissions | 0 | 0 |
| größtes Paket | 1466 B | 1466 B |

Die Form stimmt überein. Die niedrigere Paketrate erklärt sich durch die geringere Zahl reiner ACKs; die Zahl der Datenpakete liegt sogar leicht höher. Für die Client-Ablation ist der Run damit brauchbar.

### Befund: periodischer Burst alle 5 Minuten

Die Ethernet-Last ist nicht gleichverteilt. In 30-s-Bins treten drei deutliche Spitzen auf:

| Zeit im Run | Pakete im Bin |
|---:|---:|
| +270 s | 54 |
| +570 s | 49 |
| +870 s | 51 |

Der Abstand beträgt exakt 300 s. Getragen werden die Spitzen von 18.199.196.115, 3.67.219.152 und 139.15.9.199. Das ist ein periodischer Cloud-Kontakt des Controllers und **nicht ereignisgetrieben** — er läuft unabhängig von den Fensterereignissen durch.

### Befund: Fensterereignisse sind auf eth0 in Config A unsichtbar

Um jedes Label herum wurde das Fenster ±10 s ausgezählt. Bei einer Grundrate von 0,60 Paketen/s sind rund 6 Pakete in 10 s zu erwarten. Genau das wird in allen Trials gemessen — mit einer Ausnahme:

- Trial 4, `window_close`: 41 Pakete im Intervall [0, +10] s

Diese Ausnahme ist **kein Ereignissignal**. Das Label liegt bei +581,7 s und fällt damit exakt in den zweiten periodischen Burst (Bin 570–600 s). Wer nur die Paketzahl um das Label herum betrachtet, hält das für eine Ereignissignatur; der Vergleich mit den übrigen Trials und mit dem 300-s-Raster zeigt das Gegenteil.

Für die Merkmalsbildung folgt daraus zweierlei: unter Config A trägt der IP-Kanal keine Information über Fensterereignisse, und ein periodischer Hintergrundprozess kann eine Ereignissignatur vortäuschen, wenn die Periodizität nicht mitmodelliert wird.

## Zigbee

- 1147 Frames, 1,06 Frames/s
- Absender: `0x748c` 356, `0x0000` 174, `0x7995` 114
- MAC-Typen: 503 Bestätigungen, 435 Polls, 209 NWK-Frames

Eventanker:

```text
24 rohe 52-B-Frames, alle von 0x748c
 0 Retransmissions
24 eindeutige Eventanker
```

Je Trial das erwartete Muster: Kontaktmeldung nahe am Label, induzierte Erschütterung nach rund 1,8 s, Rückstellung nach rund 32 s. Alle Ankerabstände zum manuellen Label liegen bei höchstens 0,24 s.

## Hold- und Gap-Zeiten

Spiegelung von `E-W-B/run02`, wie vorgesehen:

| Trial | Hold geplant | tatsächlich |
|---|---:|---:|
| 1 | 15 s | 16,354 s |
| 2 | 28 s | 28,948 s |
| 3 | 40 s | 41,227 s |
| 4 | 120 s | 121,610 s |
| 5 | 5 s | 6,493 s |

| Gap | geplant | tatsächlich |
|---|---:|---:|
| 1 | 90 s | 91,562 s |
| 2 | 130 s | 132,191 s |
| 3 | 105 s | 107,080 s |
| 4 | 150 s | 152,392 s |

Alle Abweichungen liegen unter 2,4 s und gehen auf die manuelle Auslösung zurück. Unkritisch.

## Capture / QC

- `qc.csv`: `E-W-A,1,649,1147,24,0,OK,NA,OK` — **Gesamt-QC `OK`**
- alle 5 `window_trial_qc`-Zeilen `OK`
- Alle 5 Trials vollständig, Zigbee-Nachlauf nach dem letzten Close: **339,3 s**
- Synchronität: Paketspannen 1085,1 s (Ethernet) gegen 1081,0 s (Zigbee), Differenz 4,15 s bei 15 s Toleranz

## Schlussfolgerung

1. **Der Run ist gültig** und ersetzt die beiden Fehlversuche. Er kann als Config-A-Material in die Client-Ablation eingehen.
2. **Die Gateway-Reparatur auf dem Raspberry Pi hat gewirkt** — Forwarding und NAT stehen, der Controller baut Verbindungen auf. Die Konfiguration muss noch neustartfest gemacht werden (`systemctl enable dnsmasq` steht aus).
3. **Der 300-s-Burst gehört in die Baseline-Beschreibung.** Er ist ein periodisches Hintergrundmuster des Controllers und muss bei der Fensterbildung und bei der Bewertung von Ethernet-Merkmalen berücksichtigt werden, sonst erzeugt er Scheinbefunde.
4. **Config A liefert auf eth0 kein Ereignissignal.** Das ist kein Mangel der Aufnahme, sondern genau das Ergebnis, das die Ablation zeigen soll: ohne lokalen API-Client ist das Fensterereignis auf IP-Ebene nicht sichtbar.
