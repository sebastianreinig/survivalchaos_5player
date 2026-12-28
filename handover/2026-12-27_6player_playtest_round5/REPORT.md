# REPORT: 6-Spieler-Hexagon, Testspiel Runde 5 (Legacy)

- **Map-Datei:** Commit `8dee07c`, Position oben (Human), Gegner 1–5 Computer
- **`[sc6]`:** `main=1 trig=97/1 late=1 err=0 orders ok=152 fail=1366 idle now=12`; `positions: 0=alive,playing,user 1..5=alive,playing,cpu`; stehende Einheit `(-880,7312) owner=12 lane=1 target=-1 order=0 speed=240 paused=0`; Bonus-Gebäude `(-1472,5632)` statt `(-1296,5952)`

| Punkt | Analyse | Stand |
|---|---|---|
| Einheiten stehen | (1) Real-Literal `999999999999.` → int32-Überlauf im Spiel, Positions-Router und Leerlauf-Reroute fanden nie einen Knoten; (2) zu kleine Ausgangs-Regionen; (3) Pendeln über die eigene Basismitte; (4) Computer-Einheiten kehren zur Wachposition zurück; (5) wiederverwendete Handle-IDs | alles behoben, Details [`REVIEW.md`](REVIEW.md) und `CHANGELOG.md` |
| „Arcane Academy“ | Ist das erste Bonus-Gebäude: Bei „Random Bonus“ wird die erste Foundation sofort per Zufall zu einem der 12 Bonus-Gebäude ausgebaut (hier „Arcane Academy“, Quest „Abgeschlossen: Arcane Academy“). Die Liste über dem Gebäude mit `BAN:` sind die 6 durch „AutoBan Bonus 6“ gesperrten Boni | Erklärung an Tester |
| Zweites Bonus-Gebäude | Die zweite „Foundation“ daneben ist die freie Wahl (Doppelbonus) | vorhanden (Screenshot 2) |
