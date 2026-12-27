# REPORT: 6-Spieler-Hexagon, Testspiel Runde 3 (Legacy)

- **Map-Datei:** `SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` aus Commit `3cc0513`
- **Rückmeldung (sinngemäß):** Einheiten bleiben stehen, bewegen sich erst nach längerer Zeit und dann schlecht, nicht wie in 4P. Die Gebäude für die Rassen-Upgrades sollen weiter im Wald stehen, es müssten zwei sein. `[sc6]`-Ausgabe wurde nicht mitgeschickt.

| Punkt | Analyse | Stand |
|---|---|---|
| Einheiten stehen | Spawn-Befehle greifen im Spiel nicht (Ursache weiter offen, Skriptlogik in der Simulation korrekt); erst Watchdog/11-s-Reroute bewegten sie, und zwar per Luftlinie | Positions-Router jede Sekunde, unabhängig von Region-Ereignissen; Reroute über die Lanes |
| Bewegung „schlecht“ | Luftlinien-Befehle zur Zielbasis statt Wegpunkte | behoben (Lanes über Router-Tabellen) |
| Bonus-Gebäude | Doppelbonus-Kopie `L3T` lag auf demselben Platz wie `EYT`; beide zu nah an der Basis | zwei feste Plätze nebeneinander, eigene Lichtung tiefer im Wald |
