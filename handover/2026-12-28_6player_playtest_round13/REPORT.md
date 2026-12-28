# Handover REPORT: 6-Spieler-Hexagon, Testspiel Runde 13 (Legacy)
- **Status:** `DONE`
- **Bezug:** [`TASK.md`](TASK.md)
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Rückmeldung Tester (Build `[6P Hex T14]`, WC3 `1.30.1.10211`)
- 6P-Lobby: 12 Slots, 6 Mensch-Slots, 6 Computer (Farben der Slots 0–11).
- 4P-Legacy-Lobby: ebenfalls 12 Slots, pro Team 1 Mensch + 2 Computer (Farben 0/4/8, 1/5/9, 2/6/10, 3/7/11).
- Die Editor-Version `6060` (T14) hat an der Slot-Zahl nichts geändert.

## Folgerung
- WC3 1.30.1 bietet beide Maps mit 12 Slots an. Der dritte 4P-Bot pro Team (Slots 12–15) erscheint dort ebenfalls nicht.
- Die 6P-Map war für 3 Bots pro Team (Slots 6–23) gebaut; etwa 2/3 der Lane-Einheiten gehörten Slots, die es im Spiel nicht gab oder die WC3 als neutrale Spieler führt.

## Änderung (Build `[6P Hex T15]`)
- 12 Slots: 0–5 Menschen, 6–11 ein Lane-Bot pro Team, Teams `{g, g+6}`; alle Lane-Einheiten gehören dem Team-Bot.
- Alle Code-Stellen mit Slots 12–23 entfernt oder auf 0–11 begrenzt (Details im CHANGELOG), Abbruch im Build, falls Verweise übrig bleiben.
- Statisch geprüft (pjass 1.29/1.30/3.0, Audit, 12 Tests, 8/8 Gates), nicht im Spiel getestet.
