# REPORT: 6-Spieler-Rework, Testspiel 1

- **WC3-Version / Map-Datei:** Legacy (1.29/1.30), `SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` aus Commit `0de73f3`
- **Ergebnis:** Kein Crash, Spiel startet. Rückmeldung des Testers (sinngemäß):

| Punkt | Beobachtung | Analyse | Stand |
|---|---|---|---|
| Lanes (4) | Einheiten erscheinen vor der Kaserne und laufen nicht los, dadurch kein echtes Spiel | Router-Trigger wurden erst am Ende von `main` registriert. Bricht eine Paket-Init ab (`WKm` → `I2S(1/0)`), fehlen sie. Simulation: alter Build 18/18 Spawns ohne Befehl bei abgebrochenem `main`, neuer Build 18/18 laufen. | behoben, Runde 2 prüfen |
| Spawn-Zeitpunkt | Einheiten kommen schon vor dem Countdown | Wie 4P: die erste Welle startet 15 s nach Spielbeginn, während der 90-s-Timer „Bonus selection“ noch läuft (gleicher Code-Pfad wie 4P, nur Schleifengrenze 3 → 5). | unverändert (4P-Verhalten), bitte in Runde 2 bestätigen |
| Basis (3) | Kasernen nicht so ausgerichtet wie in 4P, rechte und linke zu weit oben | Layout ist in Zahlen identisch mit 4P (Kasernen ±576 auf Höhe des Haupthauses). Auf den schrägen Basen konnte die Rasterrundung bis 32 Einheiten Versatz geben. Jetzt 64er-Raster, punktsymmetrisch. | geändert; Screenshot + Position nötig, falls weiter schief |
| Bonus-Gebäude | Gebäude für die zweite Bonuswahl sollte mehr im Wald stehen | Lichtung 320 → 160, eine Stufe tiefer, 18 statt 3–4 Bäume im Umkreis 400 | geändert |
| Startgold | „Das Startgold ist auch falsch, oder?“ | Alle Gold-Quellen am Start sind wie 4P (+360 je Spieler zu Spielbeginn, plus `Z9`-Bonus); keine abweichende Stelle gefunden. | offen: erwarteten und gesehenen Betrag nennen |
| Legacy-Menü | Mit manchen Buttons kann man nichts anfangen | Dialog listete Buttons alter (versteckter) Menüs mit; `-`/`+` ohne Zeilennamen; technische Titel (`multiboardFrame`). | verbessert |
| Pings | Jeder Klick erzeugt einen Ping | Kein Map-Code pingt auf Klick (alle 16 `PingMinimap*`-Stellen sind Schrein-/Event-Pings). WC3 pingt bei Alt+Klick (Mac: Option+Klick). | offen: tritt es auch in anderen Maps / der 4P-Legacy-Map auf? |
