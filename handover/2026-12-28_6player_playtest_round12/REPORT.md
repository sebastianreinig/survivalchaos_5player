# Handover REPORT: 6-Spieler-Hexagon, Testspiel Runde 12 (Legacy)
- **Status:** `DONE`
- **Bezug:** [`TASK.md`](TASK.md)
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Rückmeldung Tester (Build `[6P Hex T13]`)
- Einheiten laufen weiter komisch, die Mitte etwas besser.
- Lobby: 12 Slots, pro Team ein Mensch-Slot und ein `Computer (Normal)` mit Rasse Mensch. Farben passen zu Slots 0–11.
- `-sc6`: `bots` zeigt Slots 6–15 als im Spiel, 16–23 nicht. `team bots p6 12/6 da verb. p12 0/0 da verb. p18 0/0 FEHLT verb.`

## Ursache
- `war3map.w3i` der 6P-Legacy-Map: Editor-Version `6059` (1.28). 4P-Legacy: `6060` (1.29).
- WC3 1.29/1.30 startet Maps mit Editor-Version bis `6059` im 12-Spieler-Modus. Dann sind `Player(12..15)` die neutralen Spieler (`p12 da` ist Neutral Hostile) und `Player(16..23)` gibt es nicht.
- Die Lane-Einheiten gehören zufällig einem der Bots `g+6`, `g+12`, `g+18`. Bis T12 gingen damit etwa 2/3 an neutrale oder nicht vorhandene Spieler; auch alle sc6-Teile, die mit Slots 12–23 rechnen, liefen ins Leere.

## Änderung (Build `[6P Hex T14]`)
- Editor-Version `6060` wie 4P (`scripts/build_hex_w3i.py`).
- Neues Audit-Gate für Legacy: Editor-Version `>= 6060`.
- Nicht im Spiel getestet.
