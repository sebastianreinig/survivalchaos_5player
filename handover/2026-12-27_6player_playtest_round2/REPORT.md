# REPORT: 6-Spieler-Hexagon, Testspiel Runde 2 (Legacy)

- **Map-Datei:** `SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` aus Commit `a8b546c`
- **Rückmeldung (sinngemäß, mit 3 Screenshots):**

| Punkt | Beobachtung | Analyse | Stand |
|---|---|---|---|
| Chat beim Start | Gelbe Zeilen `warning - Table Table#1 / Place0..2 vertical overflow` | Entwickler-Warnungen des Wurst-Tabellenlayouts; die Legacy-Ersatz-Frames melden feste Größen | ausgeblendet (nur noch Fehler) |
| Menü | Dialog mit `Option #521`, `#527`, `#533` | Klickbare Karten ohne eigenen Text/Icon; Icon liegt in Nachbar-Frames | Label aus Nachbar-Frames; Runde 3 prüfen, welcher Screen es war |
| Bonus-Gebäude | Gebäude für die Rassen-Boni nicht mehr zu finden, „im Weg“ (Bild 3: Gebäude + Bonusliste + `BAN:` an der linken Kaserne) | 8×8-Gebäude passte nicht in die Lichtung r 160, WC3 hat es in die Basis verschoben | eigene Lichtung r 300 im Wald, Fußabdruck geprüft frei |
| Basis-Aufbau | „Nicht vergleichbar mit der alten Version, Gebäude im Weg“ | Haupthaus, Kasernen, Türme haben die 4P-Abstände; das zusätzliche Gebäude im Weg war das verschobene Bonus-Gebäude | mit dem Fix oben erledigt, Runde 3 bestätigen |
| Lanes (4) | Einheiten spawnen und laufen nicht | Router im Skript simuliert korrekt (18/18), Ursache im Spiel noch unbekannt | Watchdog alle 2 s + automatische Diagnose nach 40 s; Ausgabe für Runde 3 nötig |
