# Zigbee Join / QR-Key Experiment

## Ziel
Unter welchen Voraussetzungen kann ein Angreifer den zur Entschlüsselung des Zigbee-Nutzverkehrs erforderlichen Netzwerkschlüssel erlangen?

Genügt hierfür das passive Mitschneiden des Kopplungsvorgangs, oder ist zusätzliches, nicht über Funk übertragenes Schlüsselmaterial erforderlich?
Verwendet das untersuchte Gerät ein gerätespezifisches Install-Code-Verfahren oder einen öffentlich bekannten Default-Link-Key?
Welchen zeitlichen und inhaltlichen Umfang hat der Zugriff, wenn das Schlüsselmaterial vorliegt?

## Versuchsaufbau
- Bosch Smart Home Controller (Zentrale, 0x0000)
- untersuchtes Gerät: Tür-/Fensterkontakt (0x748c)   [Modell/HW-Rev.: ...]
- Zigbee-Kanal: 11
- Sniffer: nRF52840 (nRF 802.15.4 Sniffer, Wireshark-Extcap)
- Firmware Zentrale / Gerät: ...
- Datum: ...
- Capture-Dateien:
  - `zigbee_anlernen_ohne_key.json`  (roher Join-Mitschnitt, kein Key hinterlegt)
  - `zigbee_anlernen.json`           (identischer Join, mit hinterlegtem Schlüssel entschlüsselt)

## Hintergrund: Schlüsselhierarchie (Install-Code-Verfahren)
1. **Install-Code** (128 Bit, auf Gerät/QR aufgedruckt) → per **MMO-Hash**
   wird der gerätespezifische **Link-Key** abgeleitet.
2. Der **Link-Key** verschlüsselt das **APS-Transport-Key-Frame**, mit dem die
   Zentrale dem Gerät beim Join den **Netzwerkschlüssel** übergibt.
3. Der **Netzwerkschlüssel** verschlüsselt anschließend den regulären
   NWK-Verkehr (Events, Polls).

Der Install-Code selbst wird ausschließlich out-of-band (QR/Aufdruck)
bereitgestellt und nie über Funk übertragen.

## Durchführung

1. Zigbee-Capture vor dem Pairing gestartet.
2. Gerät zurückgesetzt und neu gekoppelt; vollständigen Join aufgezeichnet.
3. Entschlüsselungsversuch **ausschließlich** mit Informationen aus dem Capture
   (kein externer Schlüssel). Das APS-Transport-Key-Frame (Zentrale → 0x748c)
   ist vollständig verschlüsselt.

![APS-Transport-Key-Frame ohne hinterlegten Schlüssel: der Payload ist als
Encrypted Payload markiert.](img/01_aps_transport_key_frame_verschlüsselt.png)
*Abb. 1: Join-Frame 21 (0x0000 → 0x748c) ohne Schlüssel. Der ZigBee Security
Header (Key-Transport Key) trägt nur verschlüsselte 35 Byte — passives
Mitschneiden allein liefert keinen Klartext.*

4. Install-Code vom Gerät (QR) ausgelesen, per MMO-Hash den Link-Key bestimmt
   und zusammen mit dem daraus gewonnenen Netzwerkschlüssel in Wireshark
   hinterlegt.

![Wireshark Pre-configured Keys mit Install-Code-Key und
Netzwerkschlüssel.](img/03_wireshark_key_hinterlegt.png)
*Abb. 2: Hinterlegtes Schlüsselmaterial — der aus dem physisch ausgelesenen
Install-Code abgeleitete Link-Key sowie der daraus gewonnene Netzwerkschlüssel.
Keine dieser Informationen stammt aus dem Funkverkehr.*

5. Entschlüsselung wiederholt; dasselbe Frame 21 ist nun lesbar, der
   Netzwerkschlüssel wird sichtbar.

![Dasselbe Frame mit hinterlegtem Link-Key: Transport Key und
Netzwerkschlüssel im Klartext.](img/01_aps_transport_key_frame_entschlüsselt.png)
*Abb. 3: Gegenprobe zu Abb. 1 — mit hinterlegtem Link-Key wird der
Transport-Key-Frame dekodiert und der Standard Network Key sichtbar.
Bestätigt, dass nur der Schlüssel, nicht die Aufnahme, gefehlt hat.*

6. Automatisierte Gegenprobe: Skript prüft beide Aufnahmen auf
   Verschlüsselungsstatus und scannt den gesamten Funkverkehr nach dem
   Install-Code im Klartext (`check_join_security.py`).

![Terminal-Ausgabe von check_join_security.py: 147 verschlüsselte Frames,
0 im Klartext, Install-Code nicht enthalten.](img/05_klartext_scan_negativ.png)
*Abb. 4: Automatisierte Gegenprobe über 501 Frames — alle inhaltstragenden
Frames verschlüsselt, ein APS-Key-Transport-Frame, kein Default-Key, und der
reale Install-Code taucht an keiner Stelle im Klartext auf.*

7. Verifikation, dass der abgeleitete Netzwerkschlüssel den regulären
   Nutzverkehr entschlüsselt (nicht nur das Join-Frame).

![Entschlüsseltes IAS-Zone-Event mit lesbarem Zone
Status.](img/04_entschluesselter_verkehr.png)
*Abb. 5: Mit dem gewonnenen Netzwerkschlüssel wird auch der Sensor-Nutzverkehr
lesbar (IAS Zone Status) — das eigentliche Ziel der Entschlüsselung.*

## Beobachtungen
- Sichtbare Join-Frames: Beacons, Association-Handshake, ein
  APS-Transport-Key-Frame (Zentrale → 0x748c, 71 B).
- Alle inhaltstragenden NWK-Frames tragen einen ZigBee Security Header
  (verschlüsselt): 147/147 im rohen Mitschnitt, 0 Frames mit Klartext-Payload.
- Kein Default-Link-Key (ZigBeeAlliance09) → Install-Code-Verfahren bestätigt.
- Der Install-Code war **an keiner Stelle** im Funkverkehr enthalten — getestet
  mit dem Hex-Teil und dem vollständigen QR-String (Klartext-Scan negativ).
- Ohne hinterlegten Schlüssel war keine Entschlüsselung möglich; mit dem aus
  dem QR-Code abgeleiteten Link-Key war der gesamte Verkehr lesbar.

## Ergebnis
Der Install-Code ist durch rein passives Mitschneiden **nicht rekonstruierbar**.
Das für die Entschlüsselung nötige Schlüsselmaterial (Link-Key → Netzwerk-
schlüssel) hängt zwingend am physisch vorliegenden Install-Code; passiver
Funkzugriff allein genügt nicht.

## Sicherheitsrelevanz
Für einen rein passiven Angreifer in Funknähe ist der Verkehr nicht
entschlüsselbar. Ein erfolgreicher Angriff erfordert **zusätzlich physischen
Zugriff** auf das Gerät bzw. den QR-/Install-Code. Eine Rekonstruktion aus den
mitgeschnittenen, verschlüsselten Frames entspräche einem Bruch von AES-CCM*
und ist praktisch ausgeschlossen. (Einschränkung: Geräte, die per
Default-Link-Key beitreten, wären angreifbar — hier nachweislich nicht der Fall.)

## Relevante Dateien
- `zigbee_anlernen_ohne_key.json`, `zigbee_anlernen.json`
- `check_join_security.py`
- Screenshots: `img/01_aps_transport_key_frame_verschlüsselt.png`,
  `img/03_wireshark_key_hinterlegt.png`,
  `img/01_aps_transport_key_frame_entschlüsselt.png`,
  `img/05_klartext_scan_negativ.png`, `img/04_entschluesselter_verkehr.png`
- Wireshark-Filter: `zbee_aps` (Transport-Key-Frame), `zbee_zcl` (Nutzverkehr)

## Offene Punkte / Limitationen
- Ergebnis gilt für das Install-Code-Verfahren dieses Geräts; nicht auf
  Default-Key-Geräte übertragbar.
- MMO-Hash-Ableitung des Link-Keys unabhängig verifizieren (nicht nur durch
  erfolgreiche Entschlüsselung bestätigt).
- Klartext-Scan erkennt nur zusammenhängende Byte-Sequenzen; die eigentliche
  Sicherheit folgt aus der durchgängigen Verschlüsselung (147/0), nicht aus
  dem Scan allein.
- n=1 Gerät/Join; Reproduktion mit weiterem Gerätetyp (0x7995) empfohlen.