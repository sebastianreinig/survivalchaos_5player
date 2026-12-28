# Handover REPORT: 6-Spieler-Hexagon, Testspiel Runde 7
- **Status:** `DONE`
- **Datum:** `2026-12-28`
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Rückmeldung (Top-Player, Venthyr, Build `[6P Hex T7]`)
- Einheiten stehen oder drehen sich auf der Stelle, nur eine läuft nach links.
- Bonus-Optionen wirken zu wenige.
- `-sc6`: `orders ok=210 fail=0 idle now=5 events wp=100 exit=0 spawnTag=50`; stehende Einheit `(144,6416)` Spieler 6, Mitte, Ziel 3, 440 vor Wegpunkt 1. Foundations `(-1280,5184)` / `(-1600,5760)` statt geplant `(-1184,5440)` / `(-1760,5440)`.

## Analyse
- Router-Kette arbeitet (Region-Ereignisse kommen an, 50 Spawns getaggt, keine Fehlbefehle).
- Die Foundation-Plätze sind laut `war3map.wpm` frei und bebaubar, keine Bäume oder Doodads im Umkreis 300. Getestet: weder Spiegelung noch Transponierung der Pfadkarte erklärt die Verschiebung. WC3 muss den Boden dort also anders sehen als die Karte.
- Einzige gefundene Laufzeit-Änderung der Pfade: `Lis` → „RaceData.decorateTerrain“ (`SetTerrainType` bis 16 Tiles um das Haupthaus, dazu Baumtausch im Radius 1600). In 4P sind die Wände Klippen; 6P hat nur `wpm`-Wände.
- Bonus: Original-Skript 12 Optionen je Rasse, `AutoBan 6`, `Random 1` → 5 frei wählbar. 6P identisch.

## Umgesetzt
Siehe `CHANGELOG.md` (Runde 7): Pfad-Wiederherstellung nach der Dekoration, `L3T` wie 4P, Engine-Messung in `-sc6`, Build `[6P Hex T8]`.

## Nicht verifiziert
- Ob `SetTerrainType` in 1.29/1.30 die `wpm`-Wände tatsächlich überschreibt. `-sc6` zeigt das jetzt (`forest before …`).
