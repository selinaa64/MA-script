# Entschlüsselte Zigbee-Ground-Truth – Vorarbeit (Schritt 2)

Stand 26.09.2026. Ziel: klären, wie die Sensormeldungen im entschlüsselten
Zigbee-Verkehr kodiert sind, bevor `prepare/build_zigbee_ground_truth.py`
geschrieben wird (Schritt 3).

> **Schlüssel:** Er liegt ausschließlich in der Wireshark-Datei
> `%APPDATA%\Wireshark\zigbee_pc_keys` (Standardprofil, außerhalb des
> Repos). Er gehört nicht in dieses Repo, nicht in Ausgabedateien und nicht in
> die Thesis. Ausgegeben wird nur die Semantik (Knoten, Cluster, Status-Bits,
> Zeit).

## 1. Methode

- tshark mit Schlüsselprofil, nur lesend, auf die Zigbee-pcaps von
  **19 B/D-Ereignisruns** (E-W-B, E-S-B, E-M-B je 4, E-COMBI 1, E-W-D, E-S-D,
  E-M-D je 2; ohne GEN).
- Exportiert werden nur APS-/ZCL-Felder: Cluster, Endpoint, ZCL-Typ und
  `zbee_zcl_ias.zone.status` samt Bits.
- Retransmissionen werden über (Knoten, Security-Counter) entfernt.
- Je Knoten wird der Bitwechsel zum vorherigen ZoneStatus gebildet
  (Startzustand 0). Jeder Wechsel ergibt eine abgeleitete Meldung.
- Diese wird **1:1** mit `api_events.csv` abgeglichen: gleicher Run, Dienst
  und Zustand, API 0,1 s vor bis 1,5 s nach dem Frame, gierig nach Abstand.

## 2. Kodierung

**Knoten 0x748c (Fensterkontakt und Erschütterung, ein Gerät, Endpoint 1)**

| Länge | Cluster | ZCL | Bedeutung |
|---:|---|---|---|
| 52 B | 0x0500 IAS Zone | clusterspezifisch: Zone Status Change Notification | **Bit 0 (Alarm 1) = Kontakt** (1 = offen); **Bit 1 (Alarm 2) = Erschütterung** (1 = erkannt). Bit 4/5 (Supervision/Restore Reports) sind immer gesetzt. Werte: 0x0030/31/32/33. |
| 52 B | 0x0500 | dasselbe, **ohne Bitwechsel** (0x0030) | Status- bzw. Supervisionsbericht: der 2-h-Heartbeat (12 in B-LONG, 6 in B-LONG-A) und die beiden Frames aus K30 (E-M-B run03/04) |
| 46 B | 0x0020 Poll Control | clusterspezifisch | Check-in |
| 50 B / 53 B | 0x0001 Power Configuration | profilweit | Attributbericht (Batterie); 50 B alle 2 h |
| 57 B | 0x0019 OTA Upgrade | clusterspezifisch | OTA-Abfrage (8-h-Takt) |

Die Erschütterung ist **kein eigener Endpoint und kein Herstellercluster**,
sondern das Alarm-2-Bit im selben IAS-Zone-Status wie der Kontakt. Ein Frame
kann beide Bits zugleich ändern: ein Fall, Schließen mit gleichzeitiger
Erschütterung.

**Knoten 0x7995 (Bewegungsmelder, Endpoint 1)**

| Länge | Cluster | ZCL | Bedeutung |
|---:|---|---|---|
| 52 B | 0x0500 | Change Notification 0x0021 | **Bewegung** (Alarm 1: 0 → 1) → `LatestMotion` |
| 52 B | 0x0500 | Change Notification 0x0020, rund 3,8 s später | Rückstellung (Alarm 1: 1 → 0), **ohne API-Meldung**. Das ist der „Motion-Doppelburst“ 3,77–3,89 s. |
| 51 B | 0x0500 | profilweit (Attributbericht ZoneStatus) | direkt nach dem Alarm mit 0x0021 (34×) und periodisch mit 0x0020 (B-LONG: 159 in 24 h, also etwa alle 540 s). Erklärt die 51-B-Frames in den Baselines. |
| 46 B / 48 B | 0x0020 Poll Control | Check-in / Attributbericht | |
| 50 B / 53 B | 0x0001 | Batterie | |
| 55 B | 0x0019 | OTA | |

## 3. Abgleich mit der API (Abnahmekriterium für Schritt 3, hier an 19 Runs)

| | Anzahl |
|---|---:|
| API-Sensormeldungen | 254 |
| aus Bitwechseln abgeleitet | 252 |
| **1:1 zugeordnet** | **251** |
| Verzögerung Frame → API | −0,020 bis 1,314 s, Median 0,107 s |

Je Dienst und Zustand stimmen alle Zählungen außer der Erschütterung überein
(dort 76 API gegen 75 abgeleitet, je Onset und Rückstellung). Die Reste sind
**genau die beiden bekannten Sniffer-Verluste** (Security-Counter-Lücken, K28):

- **E-W-B run04, CLOSED:** Der Frame fehlt. Der neue Zustand steht erst im
  nächsten Frame und wird daher 2,4 s zu spät abgeleitet, außerhalb der
  Toleranz. Ergebnis: je eine Meldung ohne Gegenstück auf beiden Seiten.
- **E-W-D run01, Erschütterung:** Der Onset-Frame fehlt. Bis zum nächsten
  Frame ist Alarm 2 schon wieder 0, dadurch werden Onset **und** Rückstellung
  unsichtbar.

Kein einziger Fehler in der Zuordnung, keine Meldung der Zentrale ohne
Funkgrundlage.

## 4. Schlüssel gilt für August und September

Entschlüsselung erfolgreich in B-LONG (19.08.) und B-LONG-A (16.09.).

## 5. Nebenbefund: Stufe 1 lief mit Schlüssel

`extract_packets.py` nutzt das Standardprofil (`TSHARK_PROFILE = None`), und
dort liegt der Schlüssel. Vergleich aller 28 Zigbee-Felder mit und ohne
Schlüssel (E-W-B run01, B-LONG-A run01): **nur `zbee_nwk_cmd_id` ist
schlüsselabhängig**. Ohne Schlüssel ist die Spalte leer, alle anderen Felder
sind identisch. Diese Spalte ist also **keine Angreiferbeobachtung** und darf
nicht in Merkmale oder Angreiferanalysen eingehen. Angreiferseitig
entsprechen ihr die Längen 45 B (Link Status) bzw. 49 B (Route Request) der
Koordinator-Broadcasts. Betroffen sind die Feldtabellen in `03b` (Z. 291) und
`08_appendix` (Z. 48).

## 6. Konsequenzen für Schritt 3

- **Meldungen entstehen nur aus Bitwechseln.**
  - 0x748c: Alarm 1 → ShutterContact, Alarm 2 → VibrationSensor.
  - 0x7995: Alarm 1, nur 0 → 1 → LatestMotion.
  - Statusberichte ohne Wechsel sind keine Meldung. Heartbeat und K30 werden
    damit automatisch richtig behandelt.
- **Der ZoneStatus ist ein absoluter Zustand.** Nach einem Verlust ist der
  Zustand bekannt, der Zeitpunkt nicht. Wechsel direkt nach einer
  Counter-Lücke bekommen das Merkmal `zeit_unsicher`. Um jede Lücke kommt ein
  Sperrintervall `sniffer_loss`, denn ein ganzer Puls kann verschwinden
  (E-W-D run01).
- **Startzustand je Run:** Hier wurde 0 angenommen, das hat in allen 19 Runs
  gepasst. Für Schritt 3 lieber mit dem ersten beobachteten Status
  initialisieren und den ersten Frame gesondert prüfen.
- **Rest der Validierung:** Die übrigen B/D-Runs (B-B, B-D, B-LONG, B-SESSION:
  dort muss 0 herauskommen) und die A/C-Runs (Anwendung) fehlen noch. GEN
  bleibt Holdout. *(Erledigt in Schritt 3, siehe unten.)*

## 7. Schritt 3: Skript und Abnahme

Erzeugt mit `prepare/build_zigbee_ground_truth.py`, geprüft mit
`analysis_pipeline/prepare/helper_zigbee_ground_truth.py` (schreibt nichts,
endet mit „Alle Invarianten erfüllt“).

Ausgabe unter `pipeline_output/prepared/ground_truth/`:

| Datei | Inhalt |
|---|---|
| `zigbee_events.csv` | 430 abgeleitete Meldungen aus 45 Runs, Vokabular wie `api_events` |
| `zigbee_counter_gaps.csv` | 12 Counter-Lücken, keine Sprünge, keine Rückschritte |
| `zigbee_run_gt.csv` | je Run: gesicherte und entschlüsselte Frames, Meldungen je Dienst, Lücken |

**Ergebnis der Prüfung:**

| | Befund |
|---|---|
| Z1–Z3 | alle 45 Runs vorhanden; jeder der gesicherten Endgeräte-Frames entschlüsselt; keine unbekannten Geräte |
| Z4 | **alle 13 Baselines ohne Meldung**, auch B-A, B-C und B-LONG-A ohne API-Referenz. Damit ist die Ereignisfreiheit der Baselines belegt (Baseline-Schritt S2). |
| **Z5–Z7 (Abnahme)** | 28 Referenzruns (alle mit Long-Poll, ohne GEN): 254 API-Meldungen, 252 abgeleitet, **251 1:1 zugeordnet**. Alle drei Meldungen ohne Funkgegenstück sind durch eine Counter-Lücke erklärt, die eine abgeleitete Meldung ohne API-Gegenstück ist als `zeit_unsicher` markiert. Die 19 Meldungen aus der Startannahme sind alle bestätigt. |

**Anwendung auf die A/C-Ereignisruns** (keine Abnahme, nur Bilanz):
- Kontakt und Bewegung stimmen je Run exakt mit den Labels überein.
- Die E-S-Runs haben 5/5 Erschütterungen.
- In **E-W-A und E-W-C stecken je Run 7 ungelabelte, induzierte
  Erschütterungen (28 insgesamt)**. Diese waren bisher unbekannt, und die Runs
  waren deshalb vollständig gesperrt.

Offen für Schritt 4: `build_eval_reference.py` (zweite Quelle,
`reference_source`), `build_busy_intervals.py` (Sperre nur ohne Referenz,
neuer Grund `sniffer_loss` um `zigbee_counter_gaps.csv`),
`build_ground_truth.py` (`has_zigbee_gt`), Tests.
