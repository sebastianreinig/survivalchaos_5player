# 6-Spieler-Hexagon: Design & Umsetzung (Rework 2026-12-27)

> Inoffiziell / nur zu Testzwecken. Original-Map: **Stvel** ([w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)), historische Basis *Survival Chaos OZ* von *Sur5al*.

## 1. Warum der erste 6P-Build nicht spielbar war

| Symptom im Testspiel | Ursache im ersten Build |
|---|---|
| Kein Haupthaus | Der zusammengefasste Basis-Bauer in `Lis()` erzeugte `EQ[pid]` mit der lokalen Variable `cis`, bevor sie auf den Gebäudetyp `QmT[pid]` gesetzt wurde (Typ `0`). Kasernen bekamen denselben falschen Typ. |
| Basen lagen falsch/gespiegelt | Die Winkel `gl[]` (90/0/270/180) wurden über eine Tabelle auf Ecken gemappt, deren Richtung nicht zum Hexagon passte. |
| Einheiten liefen nicht sinnvoll | Spawn-Ausgänge, Lane-Tabellen (`INR/tKR/dlR`) und ein Großteil der 73 Wegpunkt-Funktionen waren weiter 4P; nur ein Teil wurde durch einen pauschalen Router ersetzt. |
| Leere Karte | Terrain ohne Bäume (`war3map.doo` mit 0 Doodads), keine Lane-Begrenzung. |
| Schreine, neutrale Gebäude, Niederlage, Einkommen, KI, Pick-Modi | Nur für die vier Positionen `mU/IRT/N1T/c8T` umgesetzt. |

## 2. Geometrie (`scripts/hex6p_geometry.py`)

Das Hexagon ist 1:1 aus dem 4P-Quadrat abgeleitet:

- 4P: Basen in der **Mitte der 4 Kartenkanten**, äußerer Lane-Ring über die 4 Ecken, 4 Speichen zur Mitte.
- 6P: Basen in der **Mitte der 6 Hexagon-Kanten** (Abstand `7424` zur Mitte, Winkel `90+60·g`), Lane-Ring entlang der Kanten mit Knick an den 6 Ecken (`r = 8572`), 6 Speichen zur Mitte.
- Position `g` = Spieler-ID `0..5` (kein Platz-Shuffle mehr), Lane-Bots `g+6`, `g+12`, `g+18`, 6 Forces `{g, g+6, g+12, g+18}`.
- Jede Basis hat exakt das lokale 4P-Layout: Haupthaus im Zentrum, Kasernen ±576 entlang der Kante und 576 Richtung Mitte, 4 Türme ±384/±384.
- Lane-Korridore wie in 4P begrenzt: Wegpunkte im Pathing begehbar, Sektor-Innenflächen und Rand unbegehbar (`war3map.wpm`), dazu Baumreihen (`war3map.doo`). Offene Flächen: Basen (r 1250), Mitte (r 1200), Taschen an neutralen Gebäuden und Schreinen.
- Spielfläche `150×130` Zellen (`±9600 × ±8320`), Kamera wie 4P mit den Engine-Rändern 512/256.
- Pro Sektor `s` (zwischen Basis `s` und `s+1`): Lane-Ecke, ein Schrein mit Eroberungskreis (r 900 um die Lane-Ecke), zwei neutrale Bonusgebäude `XX[2s+1]`, `XX[2s+2]` mit Überquerungslinien, Flieger-Zäune im Inneren.

## 3. Skript (`scripts/convert_6p_jass.py` + `scripts/hex6p_jass_lib.py`)

- Alle Änderungen sind strikt zählgeprüft (`scripts/hex6p_patch.py`): stimmt eine Fundstelle im Original nicht, bricht der Build ab.
- `scripts/data/hex6p_line_edits.json`: 359 verifizierte mechanische Änderungen (Schleifen `0..3 → 0..5`, Slot-Grenzen `16 → 24`, Bot-Stride `+4/+8/+12 → +6/+12/+18`), jede mit Originaltext-Prüfung.
- Strukturelle Umbauten (Auswahl): `config`, `b3A`, `Lis` (Basis-Bauer), `LYs` (Sitzplätze, Allianzen, Schrein-Kopien 6×6, neutrale Gebäude), `SVs` (Niederlage: generischer Block, Lane-Schließung, Durchmarsch durch gefallene Basis, Schrein-Reduktion), Schreine (`ptu`, `ykd`, `tMm`, `IOm`, `Zhs`, `ojd`, `sXs`, `rcm`, `Cxd`, HUD 3×2), Bonusgebäude (12 Linien, generische Eroberung, `fPm`), Einkommen (`IUA`, `cjA`), KI (`Jid`, 6 Trigger-Paare), Pick-Modi & Turnier (`w9s`, `ZMs`, `b7A`, `pUd`), Sieg/Rang (`obm`, `Pgu`), Teleport (`sVd`), Rassenfähigkeiten (`xYA`, `pfm`, `Ktd`/`L5d`, `btu`, `RIs`/`tjm`).
- **Router:** Wegpunkt-IDs `200+16·g+k`, Ecken `296+s`, Mitte `302`. Jede Lane-Einheit bekommt beim ersten Wegpunkt ein Ziel (CCW-Lane → nächster lebender Gegner gegen den Uhrzeigersinn, CW-Lane → im Uhrzeigersinn, Mitte → gegenüber, Fallback der Reihe nach). Der nächste Wegpunkt kommt aus vorberechneten Kürzeste-Wege-Tabellen; für alle 64 Kombinationen besiegter Spieler simuliert und im Unittest geprüft.
- Ladder-Datenkanal (`BpA`, `DMm`, `hhs`) bleibt 4P-spezifisch und ist nur mit w3battle.net-Ladder-Host relevant.

## 4. Pipeline

```bash
python3 scripts/build_map.py --target hex6p-both
python3 -m unittest discover -s tests -v
```

Artefakte: `docs/hex_6p_layout.json` (Geometrie), `docs/hex_6p_preview.png` (Übersicht mit Pathing, Bäumen, Wegpunkten), `docs/hex_6p_minimap.tga`, `docs/hex_6p_jass_patch_report.json`.
