#!/usr/bin/env python3
"""Leitet den Zigbee-Link-Key aus einem Install-Code ab (AES-MMO-128).

Zweck: unabhaengige Verifikation. In der Sicherheitsanalyse wurde der Link-Key
bisher nur dadurch bestaetigt, dass die Entschluesselung in Wireshark gelingt.
Dieses Skript rechnet die Ableitung eigenstaendig nach, sodass der Wert
nicht nur durch seinen Erfolg belegt ist.

Aufruf:
    python3 derive_link_key.py <install_code_hex>
    python3 derive_link_key.py <install_code_hex> --erwartet <link_key_hex>

Der Install-Code ist der Hex-Teil hinter "LK" im QR-String des Geraets:
16 Byte Install-Code plus 2 Byte CRC-16, also 36 Hex-Zeichen. Die CRC wird
geprueft und danach mitgehasht -- so schreibt es die Zigbee-Spezifikation vor.

Verfahren (ZigBee Base Device Behavior, Matyas-Meyer-Oseas mit AES-128):

    H_0     = 0
    H_i     = AES(H_{i-1}, M_i) XOR M_i        je 16-Byte-Block
    Padding = 0x80, dann Nullen, letzte 2 Byte = Bitlaenge der Eingabe

Es wird nur die Standardbibliothek und `cryptography` benoetigt; faellt
letztere aus, wird eine reine Python-AES-Implementierung verwendet.

WICHTIG: Weder Install-Code noch abgeleiteter Schluessel duerfen in die
Arbeit uebernommen werden -- sie identifizieren das Testbed eindeutig.
Das Skript gibt deshalb standardmaessig nur einen gekuerzten Fingerabdruck aus.
"""

from __future__ import annotations

import argparse
import hashlib
import sys


# --------------------------------------------------------------- AES-Block
def _aes_block(schluessel: bytes, block: bytes) -> bytes:
    """Eine einzelne AES-128-Blockverschluesselung."""
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        verschl = Cipher(algorithms.AES(schluessel), modes.ECB()).encryptor()
        return verschl.update(block) + verschl.finalize()
    except ImportError:
        return _aes_block_pur(schluessel, block)


def _aes_block_pur(schluessel: bytes, block: bytes) -> bytes:
    """Minimales AES-128 ohne Fremdbibliothek (nur ein Block, nur Verschluesselung)."""
    sbox = bytearray(256)
    p = q = 1
    while True:                                  # S-Box ueber GF(2^8) erzeugen
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        wert = q ^ ((q << 1) | (q >> 7)) ^ ((q << 2) | (q >> 6)) \
                 ^ ((q << 3) | (q >> 5)) ^ ((q << 4) | (q >> 4))
        sbox[p] = (wert ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63

    def xtime(a: int) -> int:
        return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1

    # Schluesselexpansion
    w = [list(schluessel[i * 4:i * 4 + 4]) for i in range(4)]
    rcon = 1
    for i in range(4, 44):
        temp = list(w[i - 1])
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [sbox[b] for b in temp]
            temp[0] ^= rcon
            rcon = xtime(rcon)
        w.append([a ^ b for a, b in zip(w[i - 4], temp)])

    zustand = [list(block[i::4]) for i in range(4)]   # spaltenweise -> zeilenweise

    def runden_schluessel(runde: int) -> None:
        for c in range(4):
            for r in range(4):
                zustand[r][c] ^= w[runde * 4 + c][r]

    runden_schluessel(0)
    for runde in range(1, 11):
        for r in range(4):
            zustand[r] = [sbox[b] for b in zustand[r]]
        for r in range(1, 4):
            zustand[r] = zustand[r][r:] + zustand[r][:r]
        if runde != 10:
            for c in range(4):
                spalte = [zustand[r][c] for r in range(4)]
                t = spalte[0] ^ spalte[1] ^ spalte[2] ^ spalte[3]
                neu = [s ^ t ^ xtime(s ^ spalte[(i + 1) % 4])
                       for i, s in enumerate(spalte)]
                for r in range(4):
                    zustand[r][c] = neu[r]
        runden_schluessel(runde)

    return bytes(zustand[r][c] for c in range(4) for r in range(4))


# --------------------------------------------------------------- AES-MMO
def aes_mmo_128(daten: bytes) -> bytes:
    """Matyas-Meyer-Oseas-Hash mit AES-128, wie in der Zigbee-Spezifikation."""
    h = bytes(16)
    gepolstert = daten + b"\x80"
    while (len(gepolstert) + 2) % 16:
        gepolstert += b"\x00"
    gepolstert += (len(daten) * 8).to_bytes(2, "big")   # Bitlaenge am Ende
    for i in range(0, len(gepolstert), 16):
        block = gepolstert[i:i + 16]
        h = bytes(a ^ b for a, b in zip(_aes_block(h, block), block))
    return h


# --------------------------------------------------------------- CRC-16
def crc16_x25(daten: bytes) -> int:
    """CRC-16/X-25, wie sie die letzten zwei Byte des Install-Codes bilden."""
    rest = 0xFFFF
    for byte in daten:
        rest ^= byte
        for _ in range(8):
            rest = (rest >> 1) ^ 0x8408 if rest & 1 else rest >> 1
    return rest ^ 0xFFFF


# --------------------------------------------------------------- Selbsttest
def selbsttest() -> bool:
    """Prueft die Implementierung an oeffentlich dokumentierten Testvektoren.

    Drei Ebenen, damit ein Fehler zugeordnet werden kann:
      1. AES-128 gegen den Testvektor aus FIPS-197, Anhang C.1
      2. CRC-16/X-25 gegen die im Testvektor enthaltene Pruefsumme
      3. die vollstaendige Ableitung Install-Code -> Link-Key gegen den in der
         Zigbee-Dokumentation angegebenen Beispielwert

    Schlaegt einer der Tests fehl, ist jede weitere Ausgabe wertlos.
    """
    ok = True

    schluessel = bytes.fromhex("000102030405060708090A0B0C0D0E0F")
    klartext = bytes.fromhex("00112233445566778899AABBCCDDEEFF")
    erwartet = "69C4E0D86A7B0430D8CDB78070B4C55A"
    ist = _aes_block(schluessel, klartext).hex().upper()
    ok &= ist == erwartet
    print(f"   {'OK    ' if ist == erwartet else 'FEHLER'} AES-128 (FIPS-197 C.1)")

    beispiel = bytes.fromhex("83FED3407A939723A5C639B26916D505C3B5")
    crc_ist = int.from_bytes(beispiel[16:], "little")
    crc_soll = crc16_x25(beispiel[:16])
    ok &= crc_ist == crc_soll
    print(f"   {'OK    ' if crc_ist == crc_soll else 'FEHLER'} CRC-16/X-25")

    erwartet_key = "66B6900981E1EE3CA4206B6B861C02BB"
    ist_key = aes_mmo_128(beispiel).hex().upper()
    ok &= ist_key == erwartet_key
    print(f"   {'OK    ' if ist_key == erwartet_key else 'FEHLER'} "
          f"AES-MMO-128: Install-Code -> Link-Key")
    if ist_key != erwartet_key:
        print(f"          berechnet: {ist_key}")
        print(f"          erwartet : {erwartet_key}")

    return ok


# --------------------------------------------------------------- Hauptteil
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("install_code", nargs="?",
                    help="Install-Code als Hex, 36 Zeichen inkl. CRC (oder 32 ohne)")
    ap.add_argument("--erwartet", help="Link-Key zum Vergleich (Hex)")
    ap.add_argument("--zeige-schluessel", action="store_true",
                    help="Schluessel vollstaendig ausgeben statt nur den Fingerabdruck")
    ap.add_argument("--nur-selbsttest", action="store_true")
    args = ap.parse_args()

    print("Selbsttest gegen die Testvektoren der Spezifikation:")
    if not selbsttest():
        sys.exit("Selbsttest fehlgeschlagen - Ableitung nicht verwendbar.")
    if args.nur_selbsttest:
        return
    if not args.install_code:
        sys.exit("\nKein Install-Code angegeben. Aufruf: derive_link_key.py <hex>")

    roh = bytes.fromhex(args.install_code.replace(" ", "").replace("-", ""))

    if len(roh) == 18:
        code, crc_ist = roh[:16], int.from_bytes(roh[16:], "little")
        crc_soll = crc16_x25(code)
        print(f"\nCRC-Pruefung: {'OK' if crc_ist == crc_soll else 'FEHLER'}"
              f"  (im Code {crc_ist:#06x}, berechnet {crc_soll:#06x})")
        if crc_ist != crc_soll:
            sys.exit("CRC stimmt nicht - Install-Code vermutlich falsch abgelesen.")
        eingabe = roh                      # Spezifikation: CRC wird mitgehasht
    elif len(roh) == 16:
        print("\nHinweis: 16 Byte ohne CRC uebergeben. Die Spezifikation hasht "
              "Install-Code UND CRC;\n         das Ergebnis weicht daher ab, "
              "wenn die CRC fehlt.")
        eingabe = roh
    else:
        sys.exit(f"Unerwartete Laenge: {len(roh)} Byte (erwartet 16 oder 18).")

    link_key = aes_mmo_128(eingabe)
    fingerabdruck = hashlib.sha256(link_key).hexdigest()[:16]

    print(f"\nAbgeleiteter Link-Key   : "
          f"{link_key.hex().upper() if args.zeige_schluessel else '(verborgen)'}")
    print(f"SHA-256-Fingerabdruck   : {fingerabdruck}")

    if args.erwartet:
        soll = bytes.fromhex(args.erwartet.replace(" ", "").replace(":", ""))
        gleich = soll == link_key
        print(f"\nVergleich mit dem in Wireshark hinterlegten Schluessel: "
              f"{'UEBEREINSTIMMUNG' if gleich else 'ABWEICHUNG'}")
        sys.exit(0 if gleich else 1)


if __name__ == "__main__":
    main()
