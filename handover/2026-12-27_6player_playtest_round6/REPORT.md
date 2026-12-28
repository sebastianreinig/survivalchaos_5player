# Handover REPORT: 6-Spieler-Hexagon, Testspiel Runde 6
- **Status:** `DONE`
- **Datum:** `2026-12-28`
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Rückmeldung
1. Einheiten laufen nicht oder nur teilweise.
2. Die zwei Foundations stehen nicht nebeneinander, eine steht weit oben in der Lane.
3. Basen der anderen Spieler wirken falsch platziert, bei einer fehlt ein Gebäude.
4. Debug-Ausgaben überall, sollen immer aus sein.
5. Frage: Braucht es mehr Bots/AI? Die alte Map hatte pro Spawn einen Bot.

## Untersucht
- **Router-Logik:** 4P-Mechanik nachvollzogen (`M1A` Angriffsbefehl auf den ersten Wegpunkt, Region-Trigger je Wegpunkt, 11-s-Leerlauf-Reroute `Dvd`). 6P bildet das 1:1 nach. Alle alten 4P-Wegpunkt-Trigger sind ohne Ereignis registriert (geprüft per Skript). Simulation auf dem gebauten Legacy-Skript: 36/36 Spawns laufen bis zur Zielbasis.
- **Runde-5-Diagnose** (`fail=1366`, `target=-1`) passt exakt zum int32-Literal-Fehler der damaligen Version (in Runde 5 behoben). Zahlen aus Runde 6 lagen nicht vor.
- **Bots:** 4P hat 3 Bot-Spieler pro Mensch (4..15, `GVR = id mod 4`), 6P hat 3 pro Mensch (6..23, `id mod 6`). Beide als `computer` ohne Melee-AI. Allianzen (Force-Masken, `SetPlayerAlliance` mod 6) geprüft. Mehr Bots braucht es nicht.
- **Pfadkarte:** Lanes, Basen, Wegpunkte und Spawnpunkte auf `wpm` + Bäumen begehbar; Ausrichtung der `wpm`-Zeilen gegen 4P-Wasser geprüft.
- **Gefunden 1 (Bonus-Gebäude):** 12 mögliche Bonus-Gebäude haben keinen eigenen Pfad-Footprint (Standard des Basis-Typs, evtl. größer als 8×8). Die Lichtung r 460 hatte nur Platz für zwei 8×8.
- **Gefunden 2 (Spawn):** 4P-Spawnpunkte liegen im Kasernen-Footprint; auf 60°-Basen schiebt WC3 die Einheit seitlich in die Basis.
- **Gefunden 3 (Zielbasis):** 6P ließ Einheiten in der Zielbasis zwischen Basismitte und erstem Wegpunkt pendeln (4P: bleiben auf der Basismitte).

## Umgesetzt
Siehe `CHANGELOG.md` (Runde 6): Lichtung r 700 mit 576 Abstand der Foundations, Spawns 288/320/352, Zielbasis wie 4P, Debug aus (nur `-sc6`), Kartenname `[6P Hex T7]`.

## Nicht verifiziert
- Verhalten im echten WC3 1.29/1.30 (Pfadsuche, Wegschieben, Kämpfe) lässt sich hier nicht simulieren.
- Die tatsächlichen Standard-Footprints der Basis-Typen (`hgra`, `hbla`, `oshy` …) sind lokal nicht vorhanden.
