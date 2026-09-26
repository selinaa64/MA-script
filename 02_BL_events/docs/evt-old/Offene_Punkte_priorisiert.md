# Offene Punkte bis zum Ziel — priorisiert

Ziel 1: **Angreifer-Klassifikator** (RQ1–RQ3) · Ziel 2: **Betreiber-IDS** (RQ4)
Abgabe 23.11.2026, also rund 10 Wochen. Stand 15.09.2026.

---

## Phase 1 — diese Woche: die Pipeline muss einmal ganz durchlaufen

**1. `B-LONG` in Config A aufnehmen** *(heute Nacht, nur Wartezeit)*
Löst drei Probleme gleichzeitig: Negativquelle ohne Config-Confounder, Auflösung der Fehlalarmmessung von 0,041 % auf 0,020 %, ETH-Grundrauschen für den P1-Angreifer.

**2. Pipeline nachziehen** *(20 min)*
`capture_meta.csv` löschen, die neun Skripte in der bekannten Reihenfolge, `check_capture_meta.py` zur Kontrolle.

**3. `build_features.py` bauen** *(die eigentliche Arbeit)*
Fensterbildung am Zigbee-Anker, 35 s, plus Merkmalsextraktion. Erst das simpelste lauffähige Ding, dann schrittweise. Randbedingungen stehen in `sec:fensterrandbedingungen`.

**4. Ein Modell end-to-end, Feature-Set `A-ZB`** *(bewusst grob)*
Nicht optimieren. Ziel ist die Liste der Dinge, die kaputtgehen — solange der Testaufbau noch steht und nachgemessen werden kann.

---

## Phase 2 — solange der Testaufbau steht

**5. Angriffsszenarien festlegen und aufnehmen** *(3 Szenarien × 3 Runs)*
Meldeausfall · Gerät verstummt · unerwarteter Beitritt. **Ohne diese Aufnahmen gibt es kein RQ4.** Nur zur Bewertung, nie ins Training. Der Aufbau ist heute zweimal ausgefallen — nicht darauf verlassen, dass er in vier Wochen noch läuft.

**6. Zweite A/C-Ereignisruns** *(~2 h)*
`E-W-A 2`, `E-W-C 2`, `E-M-A 2`, `E-M-C 2`; für `E-S-A 2` und `E-S-C 2` muss ich zwei Fälle ins Skript ergänzen. Verdoppelt die einzige Datenbasis von `A-ETH` und `A-BOTH` von 40 auf 80 Beispiele.

**7. `systemctl enable dnsmasq` und Gateway-Gegenprobe** *(5 min)*
Steht seit heute Morgen offen und war die Ursache des ersten Fehlversuchs.

---

## Phase 3 — Analyse und Modelle

**8. IDS Schicht 1: Regeln** *(schnell, kein Training)*
Watchdog je Knoten, Frame-Counter-Monotonie, Beitrittserkennung, Sicherheitsheader, PAN/Kanal. Schwellen aus den Baselines. Liefert früh ein verwertbares Ergebnis.

**9. Die restlichen fünf Feature-Sets**
`A-ZB-strikt`, `A-ETH`, `A-BOTH`, `B-ZB`, `B-ALL`. Gleiche Fensterdefinition über alle, sonst sind die Vergleiche wertlos.

**10. Invarianzexperiment Zigbee**
Auf B/D trainieren, auf A/C testen. Belegt die Annahme, auf der `A-ZB` steht — und ist selbst ein Ergebnis.

**11. Angreifer-Auswertung**
Je Feature-Set die drei Zuschnitte: A+C gepoolt (der reale Fall), nur A, nur C.

**12. IDS Schicht 2: Einklassenmodell**
Auf Normalverkehr trainiert, Bewertung auf den Angriffen. Metrik: **Alarme pro Tag**, Bewertung je Episode, Verzögerung bis zum ersten Alarm.

**13. Schicht 1 gegen Schicht 2**
Gibt es einen Angriff, den nur das Modell findet? Das ist die stärkste Frage des IDS-Teils — und ein „nein" ist ein genauso gutes Ergebnis.

**14. GEN-Holdout — genau einmal, ganz am Ende**
Erst anfassen, wenn alle Entscheidungen gefallen sind. Beim Auswerten den Extrapolationsanteil der Pausen benennen.

---

## Läuft parallel: Schreiben

**15. Kapitel 3b jetzt** — die Befunde von heute sind frisch und belegt: die drei Hintergrundtakte, die Ankerregel, die Beacon-Frames, die Erkennbarkeitsgrenze. In vier Wochen suchst du sie zusammen.

**16. Kapitel 4** nach der deskriptiven Analyse, **Kapitel 5 und 6** nach den Ergebnissen.

**17. `zahlen.tex` in die Thesis regenerieren** und den Text auf ausgeschriebene Zahlen durchsehen — aus 32 Runs sind 38 geworden.

---

## Kleinkram, jederzeit

**18.** Die Zahl für die längste Zigbee-Funkstille im Text auf **9,6 s** korrigieren.
**19.** Fehlversuche nach `dataset\_fehlversuche\` verschieben, doppelte `Aufnahmematrix.xlsx` löschen.
**20.** Toten Testcode oben in `extract_packets.py` entfernen.
**21.** **Zigbee-Schlüssel aus der Git-Historie** — solange er drin ist, darf das Repo nicht gepusht werden. Steht seit langem offen und wird zum Problem, sobald das Repo abgegeben oder geteilt werden soll.

---

## Was gestrichen werden kann, wenn die Zeit knapp wird

- `E-COMBI 2`
- `E-S-B-GEN 1` und `E-M-B-GEN 1` — ein Generalisierungstest auf einem Ereignistyp ist besser als keiner
- `E-W-B-GEN 2`
- die zweiten A/C-Runs für Erschütterung

**Nicht streichbar:** Punkt 1 bis 5. Ohne die Angriffsaufnahmen fehlt eine ganze Forschungsfrage, und ohne `build_features.py` fehlt alles.
