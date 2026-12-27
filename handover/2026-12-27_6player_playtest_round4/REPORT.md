# REPORT: 6-Spieler-Hexagon, Testspiel Runde 4 (Legacy)

- **Map-Datei:** `SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` aus Commit `000aee4`, eigene Position oben (Vulpera)
- **`[sc6]`:** `main=1 trig=97/1 late=1 err=0 orders ok=79 fail=1155 idle now=8`; stehende Einheit `(-1409,7505) owner=12 lane=1 target=-1 order=0 speed=240 paused=0`; Bonus-Gebäude `(-1600,5824)` statt geplant `(-1296,5952)`

| Punkt | Analyse | Stand |
|---|---|---|
| Einheiten stehen | Init vollständig, Befehle kommen an. Einheiten erreichen den ersten Wegpunkt und bekommen kein Ziel (`target=-1`), weil alle Gegner als besiegt gelten | Router läuft ohne lebende Gegner weiter (Nachbarbasis, dann um den Ring) |
| Bonus-Gebäude | Beide Gebäude vorhanden (eines wurde per Random-Bonus sofort zu „Eudora“, das zweite „Foundation“ ist die Wahl). Auswahl hat 12 Upgrades je Rasse; „AutoBan Bonus 6“ sperrt 6 davon (Liste unter `BAN:` über dem Gebäude) | Optionen im Legacy-Menü jetzt verständlich beschriftet; Screenshot der ausgegrauten Auswahl fehlt noch |
| Bonus-Gebäude-Position | Das zweite Gebäude stand 330 neben dem geplanten Platz (die Engine schiebt es leicht); beide in der Lichtung | ok laut Tester |
