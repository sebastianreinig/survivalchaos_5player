# Handover REPORT: 6-Spieler-Hexagon, Testspiel Runde 8
- **Status:** `DONE`
- **Datum:** `2026-12-28`
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Messwerte (`-sc6`, Top-Player, Rogue, `[6P Hex T8]`)
- `walk` CCW/CW/Mitte: nur `0` → Lanes laut WC3 frei.
- `spawn ... ... ...` → alle 9 Spawnpunkte begehbar.
- `forest before xxxxb now xxxxb` → Wald nach der Rassen-Dekoration geschlossen; Hypothese aus Runde 7 widerlegt.
- `build EYT bbbbb L3T bbbbb` → Foundation-Plätze bebaubar; Foundations stehen jetzt nebeneinander (`(-1600,5760)` / `(-1856,5760)`), aber 345 neben der Lichtungsmitte.
- `base off main 0/0 cw 0/-64 ccw -192/-64 mid 128/-128` → Kasernen verschoben, ungleichmäßig (Ursache offen: Einheiten oder Gebäude beim Bau im Weg).
- Festsitzende Einheiten mit Angriffsbefehl auf offenem Boden; `(2692,7347) p12 lane 2 wp 272 dist 14101`: Wegpunkt von Position 4 → fremde Router-Daten über wiederverwendete Handle-ID.
- `orders ok=1674 fail=0 events wp=519 spawnTag=149`.

## Umgesetzt
Siehe `CHANGELOG.md` (Runde 8): Besitzer-/Typ-Stempel der Router-Daten, Anti-Stuck 3/6/10 s, Bonus-Voreinstellung 0/0, Bau-Protokoll in `-sc6`.

## Offen
- Warum WC3 die Kasernen und die erste Foundation beim Bau verschiebt. `-sc6` zeigt jetzt `built off …` (direkt nach dem Bau) und `units near before …`.
