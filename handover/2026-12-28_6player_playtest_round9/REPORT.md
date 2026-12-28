# Handover REPORT: 6-Spieler-Hexagon, Testspiel Runde 9
- **Status:** `DONE`
- **Datum:** `2026-12-28`
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Messwerte (`-sc6`, Top-Player, Venthyr, `[6P Hex T9]`)
- `lane units 12 stuck 0 idle 11`, `orders ok=1452 fail=0`, `unstuck 6`, `stale 0`.
- Mitte-Einheit im Leerlauf auf `(144,6416)`, gleiche Stelle wie Runde 7 (anderer Besitzer) = Spawnpunkt vor der verschobenen Mitte-Kaserne.
- `built off main 0/0 cw 0/-64 ccw -192/-64 mid 128/-128 EYT -128/-256`, `units near before 0` → WC3 verschiebt die Gebäude schon beim Bau, ohne Einheiten in der Nähe, identisch zu Runde 8 (andere Rasse).
- Terrain laut WC3 überall frei (`walk` nur `0`, Spawnpunkte `.`, Wald `xxxx`).
- Bonus-Voreinstellung 0/0 und Foundations: in Ordnung („Sonst sieht alles andere erst mal gut aus“).

## Bewertung
- Einheiten nehmen Befehle an und fallen sofort in den Leerlauf: WC3 findet vom Spawnplatz keinen Weg. Terrain ist frei, also blockieren Gebäude. Wahrscheinlich sind die Gebäude-Footprints der Rassen größer als die 4P-Abstände (WC3 verschiebt Kasernen/Foundation beim Bau) und die verschobenen Türme verstellen die Spawn-Ausgänge. Türme wurden bisher nicht gemessen.

## Umgesetzt
Siehe `CHANGELOG.md` (Runde 9): Anti-Stuck auch für wartende Einheiten, Messung Türme + nächstes Gebäude, Pfad-Wiederherstellung entfernt, `[6P Hex T10]`.
