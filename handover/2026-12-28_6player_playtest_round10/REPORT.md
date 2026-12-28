# Handover REPORT: 6-Spieler-Hexagon, Testspiel Runde 10
- **Status:** `DONE`
- **Datum:** `2026-12-28`
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Beobachtung (`-sc6 show`, Top-Player, Dwarf, `[6P Hex T11]`)
- Beschriftungen von Wegpunkten, Spawnpunkten und Plan-Gebäuden stimmen mit dem Plan überein; Gebäude stehen sichtbar an ihren Plätzen (Kasernen leicht versetzt).
- Einheiten an L1 stehen mit Ziel L2 (`steht`). Rechts bei R1 laufen Einheiten mit Ziel `P5 Basis`; in der Basis Einheiten mit `P0 M4`, `P1 M3`, `P5 Basis`. Ein Wegpunkt `237` (P2 L3) 14.257 entfernt.
- `unstuck 151 idlefix 125 stale 0`, `lane units 12 stuck 5 idle 1`.

## Analyse
- Wegpunkt-Rechtecke, Wegpunkt-Koordinaten (`HT`/`vkR`) und Routing-Tabellen geprüft: korrekt. Simulation mit Einheiten, die nie selbst laufen (nur Teleport durch Anti-Stuck): alle 36 Spawns kommen auf dem richtigen Weg an.
- Gefunden: Anti-Stuck überschrieb nach dem Versetzen den gerade per Wegpunkt-Ereignis vergebenen nächsten Wegpunkt (Pendeln auf demselben Punkt).
- Nicht erklärt: wie Einheiten in der Basis Wegpunkte weit voraus/fremder Positionen bekommen. Dafür zeigt `-sc6` jetzt den Verlauf.

## Umgesetzt
Siehe `CHANGELOG.md` (Runde 10).
