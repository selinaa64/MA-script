#!/usr/bin/env python3
"""Problem B, Fusion A1+A3: Zuordnung und die beiden festen Varianten.

Ausgangspunkt ist immer ein A1-Root (eingefroren, regeln.py). Die Fusion
erzeugt keinen eigenen Kandidaten: ein A3-Kandidat ohne A1-Root ergibt keinen
Fusions-Alert, und Folgemeldungen oder Rueckstellungen von A3 ergeben nie
einen zusaetzlichen.

ZUORDNUNG (paare)
    A1-Root und A3-Kandidat gehoeren zusammen, wenn der Block des Kandidaten
    hoechstens die Toleranz (D6, +-0,5 s) vor oder nach dem Root beginnt.
    Eins zu eins: das engste Zeitpaar zuerst, jede Seite hoechstens einmal.
    Offline ist das symmetrisch um den Root. Kausal gelesen, fuer einen
    spaeteren Live-Betrieb:
        - ein A3-Kandidat vor oder beim Root kann sofort genutzt werden
        - sonst wird hoechstens bis Root + Toleranz gewartet
        - 'kein A3' steht erst nach Root + Toleranz fest
    Die Zuordnung 'engstes Paar zuerst' kennt alle Paare eines Runs; ein
    kausaler Zuordner koennte in seltenen Faellen (zwei Roots in der Toleranz
    desselben Kandidaten) anders paaren.

VARIANTEN (ausgang) - beide fest, keine wird nach Ergebnis gewaehlt
    strict     klassifizierbarer A3-Kandidat  -> Ausgang der A3-Regel
               A3 unknown                     -> kein Alert
               kein A3-Kandidat               -> kein Alert
    fallback   klassifizierbarer A3-Kandidat  -> Ausgang der A3-Regel
               A3 unknown                     -> A1-Ausgang nach B1_trigger
               kein A3-Kandidat               -> A1-Ausgang nach B1_trigger
    'Ausgang der A3-Regel' ist der eingefrorene Alert von A3 (regeln_a3.py):
    die Klasse, oder kein Alert bei restore und bei einer Erschuetterung, die
    A3 als Follow-up einer Fensterbewegung erkennt.

KAUSALER VERGLEICH (paare_kausal, nur QC)
    Dieselbe Zuordnung in Zeitreihenfolge, ohne Wissen ueber spaetere Roots:
    je Root zaehlen nur A3-Kandidaten, die bis Root + Toleranz begonnen haben
    und noch keinem frueheren Root zugeordnet sind. fusion_a1a3.py bricht
    ab, wenn sie von der gierigen Zuordnung abweicht. Im Entwicklungssatz
    liegt kein A3-Kandidat in der Toleranz von mehr als einem Root und kein
    Root hat mehr als einen A3-Kandidaten in der Toleranz; beide Zuordnungen
    sind dort identisch.

Keine neu optimierte Toleranz, kein neues Modell und keine neu optimierte
Schwelle.
"""

from __future__ import annotations

VARIANTEN = ("strict", "fallback")
KEIN_A3 = "kein_a3"
UNKNOWN = "unknown"


def paare(root_ns: list[int], a3_ns: list[int], toleranz_ns: int) -> dict[int, int]:
    """Index des Roots -> Index des A3-Kandidaten. Engstes Paar zuerst; bei
    gleichem Abstand entscheidet die Reihenfolge (frueherer Root, frueherer
    Kandidat), damit das Ergebnis eindeutig ist."""
    moeglich = sorted((abs(a - r), i, j) for i, r in enumerate(root_ns)
                      for j, a in enumerate(a3_ns) if abs(a - r) <= toleranz_ns)
    roots, kandidaten, aus = set(), set(), {}
    for _, i, j in moeglich:
        if i in roots or j in kandidaten:
            continue
        roots.add(i)
        kandidaten.add(j)
        aus[i] = j
    return aus


def paare_kausal(root_ns: list[int], a3_ns: list[int], toleranz_ns: int,
                 sofort: bool = False) -> dict[int, int]:
    """NUR FUER DEN VERGLEICH (QC), nicht Teil der Auswertung: Zuordnung in
    Zeitreihenfolge. Die Roots werden in zeitlicher Folge abgearbeitet; fuer
    einen Root ist nur bekannt, was bis Root + Toleranz geschehen ist, und
    kein spaeterer Root. Eins zu eins.
        sofort = False   am Ende der Wartezeit (Root + Toleranz) der
                         naechstgelegene noch freie Kandidat
        sofort = True    ein freier Kandidat vor oder beim Root wird sofort
                         genommen (der letzte davor); sonst der erste, der
                         bis Root + Toleranz beginnt
    Index des Roots -> Index des A3-Kandidaten."""
    frei = set(range(len(a3_ns)))
    aus = {}
    for i in sorted(range(len(root_ns)), key=lambda i: (root_ns[i], i)):
        r = root_ns[i]
        bekannt = [j for j in frei if r - toleranz_ns <= a3_ns[j] <= r + toleranz_ns]
        if not bekannt:
            continue
        if sofort:
            davor = [j for j in bekannt if a3_ns[j] <= r]
            j = (max(davor, key=lambda j: (a3_ns[j], -j)) if davor
                 else min(bekannt, key=lambda j: (a3_ns[j], j)))
        else:
            j = min(bekannt, key=lambda j: (abs(a3_ns[j] - r), j))
        frei.discard(j)
        aus[i] = j
    return aus


def konkurrenz(root_ns: list[int], a3_ns: list[int], toleranz_ns: int) -> dict:
    """Wie oft ist die Zuordnung nicht von vornherein eindeutig?"""
    je_kandidat = [sum(abs(a - r) <= toleranz_ns for r in root_ns) for a in a3_ns]
    je_root = [sum(abs(a - r) <= toleranz_ns for a in a3_ns) for r in root_ns]
    umkaempft = {i for i, r in enumerate(root_ns) for a, n in zip(a3_ns, je_kandidat)
                 if n > 1 and abs(a - r) <= toleranz_ns}
    return {"a3_kandidaten_bei_mehreren_roots": sum(n > 1 for n in je_kandidat),
            "roots_im_wettbewerb_um_einen_a3_kandidaten": len(umkaempft),
            "roots_mit_mehreren_a3_kandidaten": sum(n > 1 for n in je_root)}


def a3_fall(a3: dict | None) -> str:
    """Was A3 am Root beitraegt: kein_a3 | unknown | restore | followup |
    die Klasse des A3-Alerts."""
    if a3 is None:
        return KEIN_A3
    if a3["meldungsart"] == UNKNOWN:
        return UNKNOWN
    if a3["a3_rolle"] in ("restore", "followup"):
        return a3["a3_rolle"]
    return a3["alert"]


def ausgang(variante: str, a1_b1_ausgang: str, a3: dict | None) -> str:
    """Fusions-Alert (Klasse oder '') fuer einen A1-Root.
    a1_b1_ausgang: der eingefrorene A1-Ausgang nach B1_trigger ('' = kein Alert).
    a3: der zugeordnete A3-Kandidat mit meldungsart, a3_rolle, alert - oder None."""
    if variante not in VARIANTEN:
        raise ValueError(f"Unbekannte Variante {variante}")
    fall = a3_fall(a3)
    if fall in (KEIN_A3, UNKNOWN):
        return a1_b1_ausgang if variante == "fallback" else ""
    return a3["alert"]
