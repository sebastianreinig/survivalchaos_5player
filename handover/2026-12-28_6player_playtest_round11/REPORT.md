# Handover REPORT: 6-Spieler-Hexagon, Testspiel Runde 11 (Legacy)
- **Status:** `DONE`
- **Bezug:** [`TASK.md`](TASK.md)
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Rückmeldung Tester
- Pathing weiter kaputt, auch mit `-sc6 wd off`. Der 1-s-Router und der Anti-Stuck sind damit nicht die Ursache.
- In der 4P-Legacy-Map laufen die Einheiten richtig.
- 4P-Lobby: im eigenen Team 3 Bots (einer pro Lane). 6P-Lobby: nur 1 Bot im Team.
- Werte der `-sc6`-Zeilen `bots` und `hist` liegen nicht vor.

## Geprüft (statisch)
- `war3map.w3i` (fmt 25) und `config()`: 24 Spieler, 6 Teams `[g, g+6, g+12, g+18]`, Bots als Computer, verbündet mit geteilter Sicht. Gleiches Muster wie 4P (16 Spieler, Teams `[p, p+4, p+8, p+12]`).
- Besitzer der Lane-Einheiten: in 4P und 6P pro Einheit zufällig einer der 3 Team-Bots (`dCu`), nicht pro Lane.
- `war3map.wpm`: alle Wegpunkte und Basen von der Top-Basis aus erreichbar, auch mit 1 und 2 Zellen Abstand zum Rand.

## Hypothese
Wenn in der Lobby wirklich nur 1 Bot pro Team im Spiel ist, gehören rund 2/3 der Einheiten Spielern, die nicht im Spiel sind. Das würde zu "viele stehen, einzelne laufen" passen. Nicht bestätigt.

## Änderungen (Build `[6P Hex T13]`)
- `dCu` gibt Einheiten nur an Bots, die im Spiel sind; mit 3 Bots unverändert wie 4P.
- `-sc6` Zeile `team bots`: Einheiten / ohne Befehl pro Bot, `da`/`FEHLT`, `verb.`/`FEIND`.
- `-sc6 show`-Hinweis ohne Umlaute (vorher Latin-1 im UTF-8-Skript).
