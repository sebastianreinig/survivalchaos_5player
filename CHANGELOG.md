# Changelog — Survival Chaos Reborn v1.59c (Inoffizieller Dev- & Test-Fork)

> **⚠️ Inoffiziell / Nur zu Testzwecken — keine Lizenz (`LICENSE`).**  
> Alle Rechte an der Original-Map liegen bei **Stvel** und den Mitwirkenden:  
> *„Survival Chaos Reborn wird von Stvel entwickelt. Diese Website verfolgt jedes Survival Chaos Reborn-Spiel, das im Ladder-Modus gehostet wird.“* — [https://w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)  
> Historische Basis: *Survival Chaos OZ* von *Sur5al*.

---

## Konvention für Einträge

- Alle funktionalen, Skript-, Asset-, Build- oder Doku-Änderungen werden unter **`[Unreleased]`** oder einem datierten Abschnitt (`YYYY-MM-DD`) gepflegt.
- Kategorien: **Added**, **Changed**, **Fixed**, **Legacy 1.29–1.30**, **5-Player**, **Docs & Tooling**.
- Sobald ein neues `.w3x`-Build erzeugt wird, müssen **Dateiname, Größe, `CRC32` und `SHA-1`** dokumentiert werden.

---

## [Unreleased]
### 5-Player (6P auf 12 Slots, Testspiel-Fixes Runde 13, `2026-12-28`)
Rückmeldung Testspiel 13 (`[6P Hex T14]`, WC3 `1.30.1.10211`): Lobby weiter nur 12 Slots (6 Mensch-Slots, 6 Computer). Auch die 4P-Legacy-Map zeigt dort nur 12 Slots: 4 Menschen + 2 Bots pro Team. Details: [`handover/2026-12-28_6player_playtest_round13/REPORT.md`](handover/2026-12-28_6player_playtest_round13/REPORT.md).
- **Changed – 12 Slots statt 24:** `war3map.w3i` und `config()` mit 12 Spielern: 0–5 Menschen, 6–11 je ein Lane-Bot pro Team, 6 Teams `{g, g+6}`. Alle Lane-Einheiten eines Teams gehören dem Bot `g+6` (`dCu`).
- **Changed – Code ohne Slots 12–23:** Team-Schleifen über Mensch + 3 Bots (`Player(h+6*k)`, 49 Stellen inkl. Upgrades, Fähigkeiten, Tech-Abzug, Bot-Gruppen) enden nach dem ersten Bot; die zweiten/dritten Bots (`HtR`, `NSR`) zeigen auf denselben Bot; Namen und Bündnisse mit `Player(x+12)`/`Player(x+18)` entfernt; Slot-Grenzen `<24`/`>23` → `<12`/`>11`; Spieler-Schleifen (Techs, Helfer-Bündnisse, Debug-Gold, Kamera) bis Slot 11; `sc6_Pos` ordnet nur Slots 0–11 einer Position zu (vorher wurden Einheiten der neutralen Spieler 12–15 als Lane-Einheiten der Positionen 0–3 behandelt). `convert_6p_jass.py` bricht ab, wenn danach noch ein Verweis auf Slots 12–23 übrig ist.
- **Changed – `-sc6`:** Zeile `bots` zeigt Slots 6–11, `team bot` zeigt den einen Bot.
- **Sichtbar:** alle Einheiten eines Teams haben eine Farbe (4P: zwei).
- **Build-Kennung:** `[6P Hex T15]`, `-sc6` beginnt mit `[sc6] T15`.
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.158.457` B | `980d0bac` | `59e5191cdda60cdfa1573c6816dfd50fc3e31007` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.248.444` B | `d14d67d6` | `68e728e011b341d93c5e4c80f46cec791df4b884` | `pjass 1.29` + `1.30` + Audit PASS |
### 5-Player (6P-Testspiel-Fixes Runde 12, `2026-12-28`)
Rückmeldung Testspiel 12 (`[6P Hex T13]`): Einheiten laufen weiter komisch, Mitte etwas besser. Lobby zeigt nur 12 Slots (pro Team 1 Mensch + 1 Computer, Farben der Slots 0–11). `-sc6`: `bots pc…pc-c…-c` (Slots 6–15 „im Spiel“, 16–23 nicht), `team bots p6 12/6 da, p12 0/0 da, p18 0/0 FEHLT`. Details: [`handover/2026-12-28_6player_playtest_round12/REPORT.md`](handover/2026-12-28_6player_playtest_round12/REPORT.md).
- **Fixed – Ursache gefunden: 12-Spieler-Modus in Legacy:** Die 6P-Legacy-`war3map.w3i` trug die Editor-Version `6059` (World Editor bis 1.28), die 4P-Legacy-Map `6060` (1.29). Mit `6059` startet WC3 1.29/1.30 die Map im alten 12-Spieler-Modus: Lobby nur Slots 0–11, `Player(12..15)` sind die neutralen Spieler (daher `p12 da`), `Player(16..23)` existieren nicht. Bis T12 gingen damit etwa 2/3 aller Lane-Einheiten an neutrale oder nicht vorhandene Spieler. Jetzt `6060` wie 4P → 24-Spieler-Modus, alle 18 Bots.
- **Added – Audit-Gate:** `audit_mpq.py --target legacy-129` verlangt Editor-Version `>= 6060`; `build_hex_w3i.py` prüft das beim Schreiben.
- **Build-Kennung:** `[6P Hex T14]`, `-sc6` beginnt mit `[sc6] T14`.
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.157.424` B | `87b344bf` | `78a1d753ea012dd2edb3595c2fd31a5bec968e09` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.251.818` B | `d22e1637` | `800e927511f6f4bb83b12e6986740921b5702cde` | `pjass 1.29` + `1.30` + Audit PASS (inkl. Editor-Version) |
### 5-Player (6P-Testspiel-Fixes Runde 11, `2026-12-28`)
Rückmeldung Testspiel 11 (Top-Player, `[6P Hex T12]`): Pathing weiter kaputt, auch mit `-sc6 wd off` (nur 4P-Mechanik). Tester: in der 4P-Lobby hat das eigene Team 3 Bots, in der 6P-Lobby nur 1. Details: [`handover/2026-12-28_6player_playtest_round11/REPORT.md`](handover/2026-12-28_6player_playtest_round11/REPORT.md).
- **Geprüft:** `war3map.w3i` und `config()` legen wie in 4P 3 Bots pro Team an (6P Team Rot: Slots 0, 6, 12, 18; 4P Team Gelb: 0, 4, 8, 12), alle als Computer, verbündet, geteilte Sicht. Gelände-Pathing (`war3map.wpm`): von der Top-Basis sind alle Wegpunkte und Basen auch mit 64 Abstand zum Rand erreichbar.
- **Changed – Besitzer der Lane-Einheiten:** Jede Einheit gehört wie in 4P zufällig einem der 3 Team-Bots (`dCu`). Fehlen Bots im Spiel (Slot nicht besetzt), bekommen jetzt nur die vorhandenen Bots Einheiten. Mit 3 Bots identisch zu 4P.
- **Added – `-sc6` Zeile `team bots`:** pro Team-Bot Anzahl Einheiten / davon ohne Befehl, `da`/`FEHLT` (Slot im Spiel) und `verb.`/`FEIND` (Bündnis mit dir und dem ersten Bot).
- **Fixed:** Umlaute im `-sc6 show`-Hinweis wurden als Latin-1 geschrieben (falsche Zeichen); Text jetzt ASCII, `war3map.j` ist wieder gültiges UTF-8.
- **Build-Kennung:** `[6P Hex T13]`, `-sc6` beginnt mit `[sc6] T13`.
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.157.425` B | `586cb94d` | `720038d11f010dc657d4526606cfe79a4d0548d2` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.251.820` B | `9fe86180` | `1c0d265ffb36443ca4432e7ee51cf0a5b5a75d64` | `pjass 1.29` + `1.30` + Audit PASS |
### 5-Player (6P-Testspiel-Fixes Runde 10, `2026-12-28`)
Rückmeldung Testspiel 10 (Top-Player, Dwarf, `[6P Hex T11]`, `-sc6 show`): Einheiten laufen weiter falsch. Beschriftungen: Wegpunkte, Spawnpunkte und Gebäude stehen wie geplant; Einheiten bei L1 stehen mit Ziel L2, Einheiten in der Basis haben Wegpunkte weit voraus oder von fremden Positionen (`P5 Basis` bei R1, `P1 M3` unter der Basis, `wp 237` = P2 L3 in 14.257 Entfernung). `-sc6`: `lane units 12 stuck 5 idle 1`, `unstuck 151 idlefix 125 stale 0`. Details: [`handover/2026-12-28_6player_playtest_round10/REPORT.md`](handover/2026-12-28_6player_playtest_round10/REPORT.md).
- **Fixed – Anti-Stuck setzte den Wegpunkt zurück:** Beim Neu-Platzieren/Versetzen feuert WC3 das Wegpunkt-Ereignis und vergibt den nächsten Wegpunkt; der Anti-Stuck überschrieb ihn danach wieder mit dem alten (Simulation: `R211 U210`). Jetzt gilt der neue.
- **Fixed – Teleport über weite Strecken:** Liegt der Wegpunkt mehr als 2500 entfernt, wird vom nächsten Knoten neu geroutet statt teleportiert.
- **Changed – Anti-Stuck sanfter:** mit Befehl erst nach 4/8/14 s, im Leerlauf nach 3/6/9 s (Gedränge an der Kaserne löst sich so meist von selbst).
- **Added – `-sc6` Verlauf:** für die festsitzende, die wartende und eine Einheit mit weit entferntem Wegpunkt die letzten Wegpunkt-Wechsel mit Quelle (`T` Spawn, `R` Wegpunkt-Ereignis, `A` erreicht, `N` nächster Knoten, `I` Leerlauf, `D` 11-s-Reroute, `U` Anti-Stuck) und Slot-Status aller 18 Bots.
- **Added – `-sc6 wd off` / `-sc6 wd on`:** schaltet 1-s-Router und Anti-Stuck im laufenden Spiel ab/an; dann steuern nur die Wegpunkt-Regionen und der 11-s-Reroute wie in 4P (A/B-Test).
- **Info Tester:** In der 4P-Legacy-Map laufen die Einheiten richtig → Ursache liegt im 6P-Umbau, nicht in der 1.29-Anpassung.
- **Build-Kennung:** `[6P Hex T12]`, `-sc6` beginnt mit `[sc6] T12`.
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.158.738` B | `7aa943ad` | `463aa0d1f0f623190162bcc5364f260eb38177f0` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.250.244` B | `9b00f775` | `636d02c8ee4a8acc541c327d434e9c03938ea346` | `pjass 1.29` + `1.30` + Audit PASS |
### 5-Player (6P Debug-Ansicht `-sc6 show`, `2026-12-28`)
- **Added – `-sc6 show` / `-sc6 hide`:** nur für den eingebenden Spieler sichtbare Beschriftungen: Wegpunkte der eigenen Position (L1–L3, R1–R3, M1–M5, Ecken, Zentrum, blau), Spawnpunkte vor den Kasernen (gelb), geplante Gebäudeplätze (weiß/hellblau/lila) und über jeder eigenen Lane-Einheit jede Sekunde ihr nächster Wegpunkt (grün, rot = steht).
- **Docs:** [`docs/hex_6p_lanes_top_base.png`](docs/hex_6p_lanes_top_base.png): Top-Basis mit Laufwegen, Wegpunkten, Spawnpunkten, geplanten und von WC3 tatsächlich gesetzten Kasernen sowie den Stellen, an denen Einheiten feststanden.
- **Build-Kennung:** `[6P Hex T11]`, `-sc6` beginnt mit `[sc6] T11`.
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.159.324` B | `ca02de6b` | `86af39ead9db1731c1a0d2449d22170017648940` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.241.921` B | `910f94e2` | `fb7ef62d9aa89e2346cbf27381ed9450c2ee4a94` | `pjass 1.29` + `1.30` + Audit PASS |
### 5-Player (6P-Testspiel-Fixes Runde 9, `2026-12-28`)
Rückmeldung Testspiel 9 (Top-Player, Venthyr, `[6P Hex T9]`): Laufen klappt weiterhin nicht, Rest sieht gut aus. `-sc6`: `lane units 12 stuck 0 idle 11`, `orders ok=1452 fail=0`, `unstuck 6 stale 0`; Mitte-Einheit steht wie in Runde 7 exakt auf `(144,6416)` (Spawnpunkt) mit `order=0`; Gebäude schon **beim Bau** verschoben (`built off cw 0/-64 ccw -192/-64 mid 128/-128 EYT -128/-256`), ohne Einheiten in der Nähe (`units near before 0`), identisch zu Runde 8. Details: [`handover/2026-12-28_6player_playtest_round9/REPORT.md`](handover/2026-12-28_6player_playtest_round9/REPORT.md).
- **Fixed – Einheiten bleiben trotz Befehl im Leerlauf:** Fast alle Lane-Einheiten nehmen den Laufbefehl an und stehen sofort wieder (WC3 findet von ihrem Platz aus keinen Weg). Der Anti-Stuck aus Runde 8 griff nur bei Einheiten mit Befehl. Jetzt auch für solche Einheiten: nach 2 s an Ort und Stelle neu platziert, nach 4 s 384 Richtung Wegpunkt, nach 6 s auf den Wegpunkt; danach laufen sie auf der freien Lane weiter (Simulation).
- **Removed – Pfad-Wiederherstellung aus Runde 7:** Die Messung zeigt, dass die Rassen-Dekoration die Wald-Wände nicht verändert; die 98.568 `SetTerrainPathable`-Aufrufe entfallen.
- **Changed – `-sc6`:** erste Zeile zeigt die Build-Kennung (`[sc6] T10`), Bau-Abweichung auch für die 4 Türme, stehende/wartende Einheit mit Typ, Umgebung und nächstem Gebäude (Name + Abstand), Zähler `idlefix`.
- **Build-Kennung:** `[6P Hex T10]` (Kartenname im Ladebildschirm/Karteninfo, jetzt auch in `-sc6`).
- **Tests:** Suite **12/12 OK**, `validate_map.py` **8/8**, Router-Simulation 36/36, Anti-Stuck-Simulation mit Einheiten, die Befehle sofort fallen lassen.
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.158.156` B | `1cdbaeed` | `c27b30350dcb3cec16ee7c51a14a29cfd1744526` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.238.262` B | `089ebe9f` | `71fa8d179576809f1d44c93a22f0bcd089897d1b` | `pjass 1.29` + `1.30` + Audit PASS |
### 5-Player (6P-Testspiel-Fixes Runde 8, `2026-12-28`)
Rückmeldung Testspiel 8 (Top-Player, Rogue, `[6P Hex T8]`): Einheiten laufen weiterhin schlecht. `-sc6` (Engine-Messung): alle drei Lanes, Spawnpunkte und Foundation-Plätze laut WC3 begeh- bzw. bebaubar, Wald unverändert geschlossen (`forest before xxxxb`) → die Rassen-Dekoration war **nicht** die Ursache. Gefunden: Kasernen gegenüber Plan verschoben (`cw 0/-64`, `ccw -192/-64`, `mid 128/-128`), festsitzende Einheiten mit Befehl auf offenem Boden, eine davon mit dem Wegpunkt einer fremden Position (`wp 272` = Position 4, 14.101 entfernt). Details: [`handover/2026-12-28_6player_playtest_round8/REPORT.md`](handover/2026-12-28_6player_playtest_round8/REPORT.md).
- **Fixed – fremde Router-Daten:** WC3 vergibt Handle-IDs entfernter Einheiten neu. Wird eine Einheit ohne Tod entfernt (ersetzt, verschmolzen), erbte die nächste Einheit mit derselben ID deren Lane/Ziel und lief quer über die Karte. Router-Daten tragen jetzt Besitzer und Typ (`sc6_Stamp`); passen sie nicht, werden sie verworfen und die Einheit neu geroutet. Jede Lane-Einheit mit Befehl, aber ohne Router-Daten wird sofort übernommen.
- **Added – Anti-Stuck:** Lane-Einheit mit Befehl, die sich ohne Gegner im Umkreis 1200 nicht bewegt: nach 3 s an Ort und Stelle neu platziert (WC3 schiebt sie aus Gebäuden/Gedränge), nach 6 s 384 Richtung Wegpunkt, nach 10 s auf den Wegpunkt. Simuliert mit einer festsitzenden Einheit.
- **Changed – Bonus-Voreinstellung:** `AutoBan Bonus 0`, `Random Bonus 0` → beide Foundations frei wählbar; im Host-Menü weiterhin änderbar.
- **Changed – `-sc6`:** zusätzlich Gebäude-Abweichung direkt beim Bau, Zahl der Einheiten im Basisbereich vor dem Bau, Zähler `unstuck`/`stale`.
- **Build-Kennung:** `[6P Hex T9]`.
- **Tests:** Suite **12/12 OK**, `validate_map.py` **8/8**, Router-Simulation 36/36, Anti-Stuck-Simulation (3/6/10 s).
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.171.946` B | `10bd7170` | `7f7aa0dc7a3230fecf46796fb59896f523e2f6ef` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.301.705` B | `1db210d1` | `d7672f482f3b4479e2a1639b84d0378cb11b61fd` | `pjass 1.29` + `1.30` + Audit PASS |
### 5-Player (6P-Testspiel-Fixes Runde 7, `2026-12-28`)
Rückmeldung Testspiel 7 (Top-Player, Venthyr, `[6P Hex T7]`): Einheiten stehen bzw. drehen sich auf der Stelle, nur eine läuft links; `-sc6`: `orders ok=210 fail=0 idle now=5 events wp=100 spawnTag=50`, stehende Einheit `(144,6416)` 440 vor dem ersten Wegpunkt; Foundations bei `(-1280,5184)` und `(-1600,5760)` statt `(-1184,5440)` / `(-1760,5440)`. Details: [`handover/2026-12-28_6player_playtest_round7/REPORT.md`](handover/2026-12-28_6player_playtest_round7/REPORT.md).
- **Fixed – Wald-Wände nach der Rassen-Dekoration:** `Lis` malt nach der Rassenwahl Boden-Tiles in bis zu 16 Tiles (2048) um das Haupthaus (`SetTerrainType`, „RaceData.decorateTerrain“) und tauscht dort die Bäume. Dabei leitet WC3 die Pfad-Flags dieser Tiles neu aus dem Tile-Typ ab. In 4P sind die Lane-Wände Klippen und bleiben; die 6P-Wände existieren nur in `war3map.wpm` und waren danach im Basis-Umkreis offen bzw. die Lichtung nicht mehr bebaubar (wahrscheinliche Ursache für das Feststecken und das Verschieben der Foundations, im Spiel noch nicht bestätigt). Jetzt setzt `sc6_ReapplyPathing` nach jeder Rassenwahl und beim Spielstart die Begehbarkeit/Bebaubarkeit aller 98.568 Zellen im Radius 2304 um die 6 Haupthäuser wieder exakt auf den Stand von `war3map.wpm` (Test: 0 Abweichungen).
- **Changed – zweite Foundation wie 4P:** `L3T` wird auf der sichtbaren `EYT` erzeugt, WC3 stellt sie direkt daneben, egal wo `EYT` landet. `EYT` steht in der Lichtungsmitte.
- **Changed – `-sc6` misst die Engine:** Begehbarkeit laut WC3 (`IsTerrainPathable`) entlang der drei Lanes, an den Spawnpunkten und im Wald neben der Basis (vor/nach der Wiederherstellung), Bebaubarkeit der Foundation-Plätze, Ist-Abweichung der Basisgebäude, Zahl festsitzender Einheiten (Befehl, aber < 24 bewegt) mit Umgebung. Nur auf Eingabe.
- **Bonus-Auswahl geprüft (Original-Skript):** 12 Optionen je Rasse, Standard `AutoBan 6` (`KS=6`) und `Random 1` (`icT=1`) → 5 freie Optionen; 6P nutzt dieselbe Ban-/Random-Logik pro Spieler.
- **Build-Kennung:** `[6P Hex T8]`.
- **Tests:** Suite **12/12 OK**, `validate_map.py` **8/8**, Router-Simulation 36/36, Probe/Restore laufen im Interpreter ohne Absturz.
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.169.032` B | `20e9c9d5` | `d5a883e8ab603102a063eb9aa1ff34afcec98289` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.291.460` B | `155cc03a` | `06367dbd5e1391dc8c0d4dc68d4bca46832427f7` | `pjass 1.29` + `1.30` + Audit PASS |
### 5-Player (6P-Testspiel-Fixes Runde 6, `2026-12-28`)
Rückmeldung Testspiel 6: Einheiten laufen kaum, die zweite „Foundation“ steht weit oben in der Lane statt neben der ersten, andere Basen wirken falsch, überall Debug-Ausgaben. Details: [`handover/2026-12-27_6player_playtest_round6/REPORT.md`](handover/2026-12-27_6player_playtest_round6/REPORT.md).
- **Fixed – Bonus-Gebäude nebeneinander:** Die Lichtung (r 460) passte nur für zwei 8×8-Foundations. Wahrscheinliche Ursache (im Spiel noch nicht bestätigt): Zwölf Bonus-Gebäude, in die eine Foundation aufgewertet werden kann, haben keinen eigenen Pfad-Footprint und erben den Standard-Footprint ihres Basis-Typs (z. B. Werkstatt, Schmiede, Werft), der größer als 8×8 sein kann; dann ist neben der aufgewerteten Foundation kein Platz, und WC3 setzt die zweite beim Einblenden (3 s nach Start) auf die nächste freie Stelle, also in die Lane. Jetzt Lichtung r 700 (lokal `-1472/-1984`), beide Gebäude 576 auseinander: Platz für zwei 16×16-Gebäude mit 64 Abstand, auch auf den 60°-Basen (achsparallele Footprints). Die Lichtung berührt keine Lane-, Tor- oder Basis-Lichtung (Test).
- **Fixed – Spawn im Gebäude:** Die 4P-Spawnpunkte (96/128/160 vor der Kaserne) liegen im 12×12-Footprint der Kaserne; WC3 schiebt die Einheit auf die nächste freie Zelle, auf den 60°-Basen seitlich in die Basis. 6P spawnt bei 288/320/352, vor allen Footprints, auf begehbarem Boden und in der Ausgangs-Region (Test). Gilt auch für die Golem-Werkstatt.
- **Changed – an der Zielbasis wie 4P:** Einheiten bleiben mit Angriffsbefehl auf dem Haupthaus der Zielbasis, statt zwischen Basismitte und erstem Wegpunkt hin und her zu laufen. Fällt die Basis, geht es zur nächsten.
- **Changed – Debug immer aus:** keine automatische `[sc6]`-Ausgabe nach 40 s; Wurst-Fehlermeldungen werden nicht mehr eingeblendet (nur gezählt). `-sc6` zeigt die Diagnose weiterhin auf Anfrage, jetzt auch Soll/Ist der zweiten Foundation.
- **Changed – Build-Kennung:** Kartenname `… [6P Hex T7]`, damit im Spiel sichtbar ist, welche Version getestet wird.
- **Tests/Simulation:** kombinierte Router-Simulation auf dem gebauten Legacy-Skript: 36/36 Spawns laufen bis zur Zielbasis. Suite **12/12 OK**, `validate_map.py` **8/8**.
| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.150.111` B | `42adc7a0` | `9d28ac42c81ae6ad3b3ee3747dec609796f8ec15` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.220.462` B | `8f8cee5d` | `001d62c335cd7b2e479d29607add624ee7014164` | `pjass 1.29` + Audit PASS |

### 5-Player (6P-Testspiel-Fixes Runde 5 + Deep Review, `2026-12-27`)

Rückmeldung Testspiel 5 (alle 6 Positionen lebend, 1 Mensch + 5 Computer): Einheiten bleiben an den Kasernen stehen; `[sc6]`: `orders ok=152 fail=1366`, stehende Einheit `(-880,7312) lane=1 target=-1`. Deep Review des gesamten `sc6_*`-Codes: [`handover/2026-12-27_6player_playtest_round5/REVIEW.md`](handover/2026-12-27_6player_playtest_round5/REVIEW.md).

- **Fixed – Notfall-Router fand nie einen Wegpunkt:** `sc6_NearestNode` startete mit dem Literal `999999999999.`. WC3 liest den Ganzzahlteil eines Real-Literals als int32, im Spiel wurde daraus `-727379969.`, kein Knoten war „näher“, der Router gab 0 zurück. Damit schlugen der 1-s-Positions-Router und der 11-s-Leerlauf-Reroute bei jeder stehenden Einheit fehl. Die Simulation mit WC3-Literal-Regel reproduziert genau die Spielwerte (`target=-1`, kein Befehl). Jetzt Start mit `-1`; ein Test verbietet Literale ≥ 2^31 in `sc6_*`.
- **Fixed – Spawn-Ausgänge:** Die Ausgangs-Regionen waren 512 breit (4P: 704 × 896); weggeschobene Spawns lagen außerhalb. Jetzt Mitte `a ±300, b -1088..-256`, Seiten `a -1088..-300, b -300..560`, ohne Überlappung.
- **Fixed – Pendeln vor der eigenen Basis:** Spurwechsel führten über die eigene Basismitte (Wegpunkt 214 liegt im Haupthaus) und durch die eigenen Ausgänge, die die Lane jedes Mal neu setzten. Die eigene Basismitte wird übersprungen; Ausgänge routen nur Einheiten ohne Lane.
- **Fixed – Rückkehr zur Wachposition:** Einheiten von Computer-Spielern laufen im Leerlauf zu ihrer Wachposition (Spawnpunkt) zurück. `RemoveGuardPosition` beim Spawn-Tag und bei jedem Router-Befehl.
- **Fixed – wiederverwendete Handle-IDs:** Router-Daten (`sc6_ht`) werden beim Tod einer Lane-Einheit gelöscht.
- **Changed – Positions-Router:** Stehende Einheiten bis 700 vor ihrem Wegpunkt zählen als angekommen; nach 3 vergeblichen Befehlen Neustart vom nächsten Knoten.
- **Changed – Diagnose:** `events wp=… exit=… spawnTag=…` zeigt, ob Region-Ereignisse und der 4P-Spawn-Befehl im Spiel ankommen.
- **Tests/Simulation:** kombinierte Simulation (Region-Ereignisse beim Laufen, 4P-Spawn-Befehl, Positions-Router, Spawns auf dem Soll- und dem weggeschobenen Punkt, WC3-Literal-Regel): 36/36 Spawns laufen ihre Lane bis zur Zielbasis, mit lebenden und mit besiegten Gegnern. Suite **12/12 OK**, `validate_map.py` **8/8**.

| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.148.443` B | `9201e394` | `8db7f83c0d5dc45dcf5d416a15937713d0cfa10c` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.216.698` B | `ae4b4983` | `405e08ee8de27f311d98155f47b6d717fd9af1a5` | `pjass 1.29` + `1.30` + Audit PASS |

### 5-Player (6P-Testspiel-Fixes Runde 4, `2026-12-27`)

Rückmeldung Testspiel 4 mit `[sc6]`-Ausgabe: `orders ok=79 fail=1155`, stehende Einheit bei `(-1409,7505)` mit `lane=1 target=-1`. Details: [`handover/2026-12-27_6player_playtest_round4/REPORT.md`](handover/2026-12-27_6player_playtest_round4/REPORT.md).

- **Fixed – Ursache „Einheiten laufen nicht“:** Die Einheiten liefen bis zum ersten Wegpunkt (`(-1424,7424)`, Kantenlane) und blieben dort stehen, weil der Router kein Ziel fand: Im Testspiel galten alle anderen Positionen als besiegt (`CuR`), und `sc6_PickTarget` lieferte dann `-1`. Die 4P-Wegpunkte hängen nicht davon ab, ob der Gegner noch lebt. Mit allen Gegnern besiegt reproduziert die Simulation des alten Builds genau das Bild (alle Spawns bleiben am ersten Wegpunkt); der neue Build läuft weiter: ohne lebenden Gegner geht die Lane zur Nachbarbasis und von dort durch die gefallenen Basen weiter um den Ring.
- **Fixed – Variablennamen:** Alle Parameter und Locals der `sc6_*`-Funktionen, die wie ein Global der Map heißen (`t`, `d`, `o`, `id`, `u`, …), heißen jetzt `sc6v_<name>` (Build-Schritt `unshadow_sc6_locals`, Test prüft 0 Überschneidungen).
- **Changed – Diagnose:** `[sc6] positions:` zeigt je Position lebend/besiegt, Slot (playing/empty/left) und user/cpu.
- **Legacy 1.29–1.30 – Spieloptionen:** Die `-`/`+`-Buttons hießen nach dem Button davor (z. B. „Double Bonus ON: +“), ändern aber **Random Bonus**, **AutoBan Bonus** und **Income / Bounty**. Jetzt: `AutoBan Bonus (now 6): - less`. Gilt auch für die 4P-Legacy-Map.
- **Tests:** Router-Fallback ohne lebende Gegner, keine Namensüberschneidung in `sc6_*`. Suite **12/12 OK**, `validate_map.py` **8/8**.

| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.147.563` B | `b6d885d5` | `fab5e459f4fcce9e0b0a6d45dd935d596727cf55` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.214.373` B | `da421119` | `48878da1ad2e7164afb3b8692f263457a5108918` | `pjass 1.29` + `1.30` + Audit PASS |
| `legacy-129` (4P, nur Legacy-Bridge) | `map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x` | `99.731.535` B | `da4c4994` | `c6b9057516756b604df0e8d657cd777794a01343` | `pjass 1.29` + `1.30` + Audit PASS |

### 5-Player (6P-Testspiel-Fixes Runde 3, `2026-12-27`)

Rückmeldung Testspiel 3: Einheiten bleiben stehen und laufen erst nach längerer Zeit los, dann schlecht (nicht wie 4P). Die Bonus-Gebäude der Rasse sollen weiter im Wald stehen, und es müssen zwei sein. Details: [`handover/2026-12-27_6player_playtest_round3/REPORT.md`](handover/2026-12-27_6player_playtest_round3/REPORT.md).

- **Fixed – Lanes ohne Region-Ereignisse:** Neuer Positions-Router (`sc6_WdUnit`, jede Sekunde, je Position ein eigener Thread): Hat eine Lane-Einheit ihren aktuellen Wegpunkt (Schlüssel 3 in `sc6_ht`) bis auf 360 erreicht, bekommt sie den nächsten Wegpunkt aus den Router-Tabellen, auch wenn kein Region-Trigger ausgelöst hat. Stehende Einheiten laufen vom nächsten Knoten aus weiter. Simulation ohne ein einziges Region-Ereignis: alle 18 Spawns laufen ihre Lane bis zur Zielbasis (408 Befehle, 0 abgelehnt).
- **Fixed – „läuft schlecht“:** Der 4P-Leerlauf-Reroute (`Dvd`/`LNu`, alle 11 s) und der Watchdog aus Runde 2 schickten stehende Einheiten per Luftlinie zur Zielbasis. Jetzt laufen sie über die Lanes weiter (`sc6_RerouteB`).
- **Changed – Bonus-Gebäude:** zwei Gebäude (`EYT` und die Doppelbonus-Kopie `L3T`) nebeneinander in einer eigenen Lichtung (r 460) tiefer im Wald, Mitte lokal `(-1472,-1472)`, ±176 entlang der Kante (Abstand zur Basismitte 1.961 / 2.210, Basisfläche r 1.250). `L3T` bekommt eine feste eigene Position statt vom Spiel verschoben zu werden. Fußabdrücke frei (0 Bäume, 0 blockierte Zellen).
- **Changed – Diagnose:** automatische `[sc6]`-Ausgabe jetzt 40 s nach Spielstart (Tick 1 s).
- **Tests:** Lichtung trägt beide 256er-Fußabdrücke mit Baumabstand. Suite **12/12 OK**, `validate_map.py` **8/8**.

| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.146.161` B | `94c4de76` | `0a6e087d296d488249e459b6e89f26d728a2d7a0` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.203.806` B | `91e660d4` | `c964124f15335fa2b6c1a3553ddd00985ef3ab22` | `pjass 1.29` + `1.30` + Audit PASS |

### 5-Player (6P-Testspiel-Fixes Runde 2, `2026-12-27`)

Rückmeldung Testspiel 2 (Legacy, mit Screenshots): Layout-Warnungen im Chat, Menü mit „Option #521/#527/#533“, Bonus-Gebäude nicht auffindbar bzw. im Weg, Einheiten laufen weiterhin nicht. Details: [`handover/2026-12-27_6player_playtest_round2/REPORT.md`](handover/2026-12-27_6player_playtest_round2/REPORT.md).

- **Fixed – Bonus-Gebäude (`EYT`) stand in der Basis:** Das Gebäude hat 8×8 Pathing (256). Die Lichtung r 160 aus Runde 1 war zu klein, Bäume lagen auf den Ecken, und WC3 hat das Gebäude an die nächste freie Stelle in der Basis geschoben. Jetzt eigene Lichtung r 300 bei lokal `(-1216,-1216)`, getrennt von der Basis-Fläche, Fußabdruck frei (0 von 64 Zellen blockiert, nächster Baum 380). `EYT` wird vor dem Anlegen der Doppelbonus-Kopie `L3T` versteckt, damit beide denselben Platz bekommen.
- **Added – Lane-Watchdog:** Alle 2 s nach Spielstart bekommen stehende Lane-Einheiten (kein Befehl) ihre Lane neu: in der eigenen Basis die nächste Kasernen-Lane, sonst Angriff auf die Zielbasis. Zählt angenommene/abgelehnte Befehle.
- **Changed – Diagnose:** 40 s nach Spielstart erscheint die `-sc6`-Auswertung automatisch bei jedem Spieler (Init-Status, Befehle ok/fail, eine stehende Einheit mit Befehl/Tempo/pausiert, Bonus-Gebäude geplant vs. tatsächlich).
- **Changed – Spawn-Ausgänge:** Exit-Rects 640 → 832 (4P: 704 × 896), weil gespawnte Einheiten aus dem Kasernen-Fußabdruck geschoben werden.
- **Legacy 1.29–1.30:** Wurst-Log zeigt nur noch Fehler (keine `Table … vertical overflow`-Warnungen mehr). Menü-Buttons ohne Text bekommen den Namen des Icons/Texts aus den Nachbar-Frames (Rassenkarten, Bonuskarten), `Editor-Random-Unit` → `Random`. Frame-IDs werden erst bei vollem Speicher wiederverwendet, damit „neueres Menü = höhere IDs“ gilt. Gilt auch für die 4P-Legacy-Map.
- **Tests:** Bonus-Gebäude-Lichtung (Fußabdruck frei, von der Basis getrennt). Suite **12/12 OK**, `validate_map.py` **8/8**. Simulation: Router 18/18 bei abgebrochenem `main`, Watchdog 18/18 stehende Einheiten neu beauftragt.

| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.144.809` B | `a54f86c8` | `a81a199cc44a744dc603ef4f72d4f53e2dda9cef` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.199.627` B | `2bc523c4` | `e65c4fc3270a792ba5ee7a65354b022a37a5e2bc` | `pjass 1.29` + `1.30` + Audit PASS |
| `legacy-129` (4P, nur Legacy-Bridge) | `map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x` | `99.733.612` B | `12a551ea` | `6e36d4904367e99bd5f145342f9fb4d1bef7d5f2` | `pjass 1.29` + `1.30` + Audit PASS |

### 5-Player (6P-Testspiel-Fixes Runde 1, `2026-12-27`)

Rückmeldung aus dem ersten Legacy-Testspiel des Rework (kein Crash): Einheiten bleiben vor der Kaserne stehen, Kasernen wirken nicht mittig, Bonus-Auswahlgebäude steht zu frei, Legacy-Menü unverständlich. Details: [`handover/2026-12-27_6player_rework_playtest/REPORT.md`](handover/2026-12-27_6player_rework_playtest/REPORT.md).

- **Fixed – Einheiten laufen nicht los:** Die Lane-Router-Trigger (`sc6_InitTriggers`) wurden erst am Ende von `main` registriert. Scheitert eine der ~850 Wurst-Paket-Initialisierungen, ruft `WKm` `I2S(1/0)` auf und beendet den `main`-Thread; danach gibt es keine Wegpunkt-Trigger. Simulation des kompilierten Legacy-Skripts (Doctor-Interpreter mit Rect/Region/Unit-Natives): alter Build **18/18 Spawns ohne Befehl**, wenn `main` abbricht; neuer Build **18/18 Spawns laufen ihre Lane bis zur Zielbasis**, auch wenn `main` abbricht. `sc6_InitTriggers` läuft jetzt direkt nach `sc6_InitRoutes` (vor den Paketen); KI-/Gate-Hooks (`sc6_InitAi`) laufen über einen 0-s-Timer (`sc6_LateInit`).
- **Added – Diagnose `-sc6`** (Chat, Spieler 1–6): zeigt, ob `main` fertig wurde, die Anzahl der Router-Trigger, die erste Paket-Init-Fehlermeldung, die letzte Fehlermeldung (`WKm` merkt sie sich) und für die eigenen Lane-Bots: Einheiten, davon ohne Befehl, pausiert, sowie Position/Lane/Ziel/Tempo einer stehenden Einheit.
- **Changed – Basisgebäude:** Haupthaus, Kasernen und Türme liegen auf dem 64er-Raster (wie alle 4P-Positionen) und sind exakt punktsymmetrisch zum Haupthaus (`hex6p_geometry.building_pos`, JASS `sc6_bldX/Y`). Vorher konnten Rasterrundungen auf den schrägen Basen bis zu 32 Einheiten Versatz erzeugen.
- **Changed – Bonus-Auswahlgebäude (`EYT`):** eine Stufe tiefer im Wald (lokal `(-1152,-1152)`, 4P `(-1152,-1088)`), Lichtung von 320 auf 160 verkleinert, zwei Baumringe (r 250/390): 18 Bäume im Umkreis 400 (vorher 3–4, 4P 8).
- **Legacy 1.29–1.30 – Menü-Bridge** ([`scripts/legacy_129_patcher.py`](scripts/legacy_129_patcher.py), gilt auch für die 4P-Legacy-Map): Wurst-Tabellen hängen Buttons an den Origin-Frame, dadurch listete der Dialog alte, versteckte Menüs mit. Jetzt nur Buttons, die nach dem angezeigten Menü erstellt wurden; ist das Menü versteckt (z. B. Rassenwahl ohne `efd`), nur neuere Buttons. `-`/`+`/`X` tragen den Namen ihrer Zeile und den Wert (`Double Bonus ON (2): + (more)`, `Close`), Tooltips nur bis zur ersten Zeile, Titel `Host: choose the game mode` / `Host: game options, then Ready`, Seitenangabe.
- **Tests:** 64er-Raster, Punktsymmetrie, Spawnpunkte in den Exit-Rects, Init-Reihenfolge in `main`. Suite **12/12 OK**, `validate_map.py` **8/8**.

| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.145.022` B | `1fe0716f` | `0dbeb33bb746674cc7cb56dd2f99158d6bb51fe9` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.197.763` B | `67a7f67c` | `4b1317e68e9b7b01a9bf18377fe1b9f52447c34c` | `pjass 1.29` + `1.30` + Audit PASS |
| `legacy-129` (4P, nur Menü-Bridge) | `map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x` | `99.730.131` B | `c6ad0f8a` | `ba68bbe6a34f8dcbf2f15d5faad44556d59ca106` | `pjass 1.29` + `1.30` + Audit PASS |

### 5-Player (6-Spieler-Hexagon-Rework, `2026-12-27`)
Der erste 6P-Build war im Legacy-Testspiel nicht spielbar: kein Haupthaus, Einheiten liefen 4P-Wege, leere Karte. Ursachen und Neuaufbau: [`docs/HEX6P_DESIGN.md`](docs/HEX6P_DESIGN.md).
- **Fixed – kein Haupthaus:** Der Basis-Bauer in `Lis()` erzeugte Haupthaus und Kasernen mit nicht gesetztem Gebäudetyp (`cis`). Neuer generischer Bauer mit dem exakten 4P-Basislayout, gedreht in 6 Positionen.
- **Changed – Geometrie** ([`scripts/hex6p_geometry.py`](scripts/hex6p_geometry.py), neu): Basen in der Mitte der 6 Hexagon-Kanten (wie 4P in der Kantenmitte), Lane-Ring über die 6 Ecken, 6 Speichen; Position = Spieler-ID `0..5`, Bots `g+6/g+12/g+18`; Spielfläche `150×130` Zellen, Kamera wie 4P.
- **Changed – Terrain** ([`scripts/generate_hex_layout.py`](scripts/generate_hex_layout.py)): Bodentexturen aus der 4P-Map gesampelt, Lane-Korridore per Pathing (`wpm`) begrenzt, 2.496 Bäume + 780 Pflanzen (`doo`, Reforged- und Classic-Layout), Vorschau `docs/hex_6p_preview.png`. `scripts/build_hex_doo.py` (leere `doo`) und `docs/hex_6p_preview.svg` entfernt.
- **Changed – Skript** ([`scripts/convert_6p_jass.py`](scripts/convert_6p_jass.py) neu geschrieben, [`scripts/hex6p_jass_lib.py`](scripts/hex6p_jass_lib.py), [`scripts/hex6p_patch.py`](scripts/hex6p_patch.py), [`scripts/data/hex6p_line_edits.json`](scripts/data/hex6p_line_edits.json)): 210 zählgeprüfte Patches + 359 verifizierte Zeilenänderungen. Neuer Lane-Router mit Ziel pro Einheit und Kürzeste-Wege-Tabellen; Niederlage/Sieg/Rang, 6 Schreine × 6 Spieler-Kopien, 12 neutrale Bonusgebäude, Einkommen, KI-Trigger für 6 Positionen, Pick-Modi, Turnier (6 Panels, Snake-Order), Multiboard (7 Spalten, Max über 6), Teleport-, Rassen- und Void-Event-Koordinaten. Hilfsspieler aus den Slots 16..23 auf Neutral-Spieler verschoben.
- **Changed:** [`scripts/build_hex_w3i.py`](scripts/build_hex_w3i.py) (Spielfläche/Kamera aus der Geometrie), [`scripts/build_hex_minimap.py`](scripts/build_hex_minimap.py) (Minimap über die Spielfläche, Pathing sichtbar), [`scripts/build_map.py`](scripts/build_map.py) (neue 6P-Asset-Pipeline).
- **Added – Tests:** `test_hex6p_geometry_router_and_pathing` (Routing ohne Schleifen für alle Ziele, Wegpunkte/Gebäude begehbar, 6-fach-Symmetrie) und `test_hex6p_converted_jass_semantics` (Haupthaus-Regression, keine 4P-Ketten in zentralen Funktionen). Suite: **12/12 OK**, `validate_map.py` **8/8**.
- **Offen:** Live-Testspiel in WC3 → [`handover/2026-12-27_6player_rework_playtest/TASK.md`](handover/2026-12-27_6player_rework_playtest/TASK.md). Ladder-Datenkanal (`BpA`/`DMm`/`hhs`) bleibt 4P-spezifisch.

| Target | Datei | Größe | CRC32 | SHA-1 | Checks |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.141.480` B | `8223926b` | `70ea596bffd6b5ebde59985606ec65d29150d895` | `pjass 3.0` + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `101.185.659` B | `e84abf5f` | `332b2fcbb0075277209f5e0fa4beb5bf64aa642b` | `pjass 1.29` + `1.30` + Audit PASS |

### Fixed
- **WC3 1.30.1 `ACCESS_VIOLATION`-Crash auf `Units\AbilityData.slk` behoben (PR-Branch `origin/sebastianreinig-patch-1`, `2026-12-27 15.33.11/`):** JASS und `war3map.w3u` liefen sauber durch; der Crash (`0xc0000005` bei `0x00ffb77b`, `CSLKFile::GetCell`) entstand durch das hartcodierte **`96`-Spalten-Limit** (`SLKRow`-Stride = `97` Dwords) in WC3 `1.30.1` gegenüber dem Reforged-**`202`-Spalten-Schema** (`B;X202;Y4489;D0`).
  - [`scripts/build_map.py`](scripts/build_map.py): `downport_ability_data_slk_95()` konvertiert `Units\AbilityData.slk` ausschließlich in den Legacy-Builds 1-zu-1 auf das exakte klassische **`95`-Spalten-Schema** (`alias..priority`, Levels `1..4`, `InBeta`; `376.754` Zellen behalten, `430.627` verworfen, CRLF/`latin1`/`B;X95;Y4489;D0` verifiziert).
  - [`scripts/audit_mpq.py`](scripts/audit_mpq.py) & [`tests/test_map_pipeline.py`](tests/test_map_pipeline.py): permanenter `<= 96`-Spalten-Gate (`ability_slk_cols == 95`) für `legacy-129`-Builds.
- **WC3 1.30.1 `ACCESS_VIOLATION`-Crash beim Spielstart behoben (aus `todo/argh.zip` `Crash.txt` + `War3.dmp`):** JASS kompilierte fehlerfrei; der Crash (`0xc0000005` bei `0x00db640c`) entstand beim Parsen von **`war3map.w3u`** ab `orig #44` (`oshy`, Bwonsamdi: **`1.226`-Byte-`utub`** überschreitet den `1.024`-Byte-String-Buffer von WC3 `1.29/1.30`).
  - [`scripts/build_map.py`](scripts/build_map.py): `sanitize_legacy_obj_strings()` kürzt in allen 7 v2-Objektdateien alle Strings `> 990` B sauber ohne zerrissene `|cXXXXXXXX`/`|r`/`|n`-Tags (`war3map.w3u`: **13 Strings** von max. `1.226` B → `985` B).
  - [`scripts/audit_mpq.py`](scripts/audit_mpq.py) & [`tests/test_map_pipeline.py`](tests/test_map_pipeline.py): permanenter `<= 1.000`-B-Check über alle 7 Objektdateien für `legacy-129`-Builds.
- **WC3 Patch 1.30.4 JASS-Kompilierfehler behoben (aus `todo/War3Log.txt`):** `devos-map-doctor` (Downport-Ziel `1.29.2`) hatte 5 Symbole gestubbed, die in WC3 `1.30.0.9655` / `1.30.4` bereits nativ existieren (`ANIM_TYPE_DEATH`, `ANIM_TYPE_DECAY`, `BlzGetUnitZ`, `BlzPlaySpecialEffect`, `ConvertAnimType`). Das führte auf Zeile 3 zu `symbol 'ANIM_TYPE_DEATH' redefined` und ~`412.000` Kaskadenfehlern.
  - [`scripts/legacy_129_patcher.py`](scripts/legacy_129_patcher.py): entfernt die `1.30.0`-Global-Deklarationen (`ANIM_TYPE_*`, `SUBANIM_TYPE_*`, `CAMERA_FIELD_NEARZ`) sowie die 3 Stub-Funktionen, leitet `BlzGetUnitZ` (4×) → `sc_l129_GetUnitZ` (via wiederverwendeter `sc_l129_zloc`) und `BlzPlaySpecialEffect` (2×) → `sc_l129_PlaySpecialEffect` mit Integer-IDs um, reduziert `unconst_handles` von `46` auf `44` und prüft per Guard-Assertion auf `0` verbleibende Vorkommen.
  - [`tools/jass/1.30/`](tools/jass/1.30/) (`common.j` & `blizzard.j`), [`scripts/validate_map.py`](scripts/validate_map.py) (`--target legacy-130`), [`scripts/build_map.py`](scripts/build_map.py) (doppelter Hard-Gate **`pjass 1.29` + `pjass 1.30`** für 4P & 6P Legacy) und [`tests/test_map_pipeline.py`](tests/test_map_pipeline.py) erweitert.

### Verifizierte Legacy-Builds nach 1.30.4-, `w3u`- & `AbilityData.slk`-Fix (`map/publish/`)

| Target | Datei | Größe | CRC32 | SHA-1 | `pjass` / Limits |
|---|---|---:|---|---|---|
| `legacy-129` (4P) | `map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x` | `99.398.783` B | `40e29d89` | `d9b7992a835235de0d80fe0b96bd3d1a648f4875` | `1.29` + `1.30` PASS · `w3u` `985` B · SLK `95` Sp. |
| `hex6p-legacy-129` (6P) | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `100.593.355` B | `bd9d1832` | `45a096922ee23483a324e34598e6369a3a38fff0` | `1.29` + `1.30` PASS · `w3u` `985` B · SLK `95` Sp. |

### Added
- `handover/`-Kollaborationssystem inkl. [`handover/README.md`](handover/README.md), [`handover/2026-12-26_5player_conversion_plan/TASK.md`](handover/2026-12-26_5player_conversion_plan/TASK.md) (ersetzt durch 6P-Hexagon) und [`handover/2026-12-26_6player_hexagon_plan/TASK.md`](handover/2026-12-26_6player_hexagon_plan/TASK.md) + [`REPORT.md`](handover/2026-12-26_6player_hexagon_plan/REPORT.md).
- Dieses [`CHANGELOG.md`](CHANGELOG.md) zur Nachverfolgung aller Änderungen gegenüber der unveränderten Baseline `v1.59c`.

### Changed
- `AGENTS.md` um verbindliche Regeln für `CHANGELOG.md`-Pflege und das `handover/`-Protokoll sowie die neuen 6-Spieler-Hexagon-Targets erweitert.
- `README.md` um Status, Build-Befehle und Artefakte der 6-Spieler-Hexagon-Variante ergänzt.

---

## [2026-12-27] — 6-Spieler-Hexagon-Umbau (Reforged & Legacy 1.29/1.30)

### Added
- Vollständige **6-Spieler-Flat-Top-Hexagon-Pipeline** (`160×160`, `161×161` Vertices, `R_hex=7168`, `R_base=5888`, `R_arena=1152`, 3 symmetrische Lanes pro Ecke, Stride-of-6 mit `24/24` Slots):
  - [`scripts/generate_hex_layout.py`](scripts/generate_hex_layout.py) → `war3map.w3e` (`v12` 8 B/V & `v11` 7 B/V, Symmetrie-Delta `9,66` U), `war3map.wpm`, `war3map.shd`, [`docs/hex_6p_layout.json`](docs/hex_6p_layout.json), [`docs/hex_6p_preview.svg`](docs/hex_6p_preview.svg).
  - [`scripts/build_hex_w3i.py`](scripts/build_hex_w3i.py) → `war3map.w3i` (`fmt=33` `1.614` B & `fmt=25` `1.382` B, `24` Spieler, `6` Forces `[p, p+6, p+12, p+18]`, `156×156` Playable).
  - [`scripts/build_hex_minimap.py`](scripts/build_hex_minimap.py) → `war3mapPreview.tga` (`256×256`, `196.626` B) & `war3mapMap.blp` (`256×256` BLP1 uncompressed paletted, `66.716` B, pure stdlib).
  - [`scripts/build_hex_doo.py`](scripts/build_hex_doo.py) → sauberes leeres `war3map.doo` (`24` B, `W3do`, `v8/sub11`, `0` Bäume / `0` Special Doodads).
  - [`scripts/convert_6p_jass.py`](scripts/convert_6p_jass.py) → **`68` strukturelle Patches** (`209.646` Zeilen, `2.620` Funktionen, `0` Duplikate, `ok=True`), Bericht in [`docs/hex_6p_jass_patch_report.json`](docs/hex_6p_jass_patch_report.json).
  - [`scripts/hex_6p_jass_report.py`](scripts/hex_6p_jass_report.py) & [`scripts/inventory_hex_routing.py`](scripts/inventory_hex_routing.py) → [`docs/hex_6p_jass_audit.json`](docs/hex_6p_jass_audit.json), [`docs/hex_6p_routing_inventory.json`](docs/hex_6p_routing_inventory.json).
- Neue Build-Targets in [`scripts/build_map.py`](scripts/build_map.py): `--target hex6p-reforged`, `--target hex6p-legacy-129`, `--target hex6p-both` (bestehende 4P-Targets unverändert).
- **2 neue automatisierte 6P-Tests** in [`tests/test_map_pipeline.py`](tests/test_map_pipeline.py) (`test_hex6p_reforged_audit_and_pjass`, `test_hex6p_legacy_129_audit_and_pjass`); Suite steht bei **10/10 PASS**.

### Changed
- [`scripts/convert_6p_jass.py`](scripts/convert_6p_jass.py) gegenüber dem importierten Entwurf korrigiert & vervollständigt (`pjass 3.0` 0 Fehler):
  - `sc_h6_*`-Helper nach `native UnitAlive` eingefügt; 6P-`Srs()` vor `sc_h6_OnArenaEnter` verschoben; `PLAYER_NEUTRAL_EXTRA` → `bj_PLAYER_NEUTRAL_EXTRA`.
  - Einheitlicher 6-Ecken-Basis-Builder in `Lis()`, `57` alte 4P-`TriggerRegisterEnterRegion` in `G3m()` deaktiviert.
  - `jfA` (`urT`), `w9s` (`jAs`, `sB/Ulu`, `3RP`-Card-Dealing), `ZMs` (44 Player-Loops ohne `eMs>3`, `LKT`-Multiboard 7 Spalten, Autopick `p4/p5`), `SVs` (Defeat `p4/p5`, Rank `<6`), `yws`, `BpA` (`upA==18`) und vollständiger Stride-4 → Stride-6 Pass inkl. `return Player(RCu+6*GetRandomInt(1,3))`.
- [`scripts/legacy_129_patcher.py`](scripts/legacy_129_patcher.py) mit `player_count=4|6` parametrisiert (`__SC_MAX_PID__`, 6 Stellen `exitwhen i > 5` / `pid > 5` im 6P-Build).

### Legacy 1.29–1.30
- `SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` erfolgreich via `devos-map-doctor` `1.29.2`-Downport + `apply_legacy_129_runtime(..., player_count=6)` erzeugt:
  - `46` Handle-Konstanten, `39` Stubs, `dsA`/`efd`-Hooks, `119` `UnitDamageTarget`-Wraps, `22+2` Cooldown-Wraps, `SCRDY`-Bypass (`YOm`).
  - `939` MDX geprüft (`0 > v800`), `0` DDS, `pjass 1.29` (`223.685` Z.) PASS, MPQ-Audit PASS.

### Verifizierte 6P-Build-Artefakte (`map/publish/`)

| Target | Datei | Größe | CRC32 | SHA-1 | Static Check / Audit |
|---|---|---:|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.045.037` B | `1ec3f499` | `3ee250b23b64e753f41680d7a4fd5e2b6ad73ecb` | `pjass 3.0` (`225.684` Z.) + Audit PASS |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `99.416.063` B | `86d5002d` | `4ac90a50ea724794ddef557e69260935410dafa6` | `pjass 1.29` (`223.685` Z.) + Audit PASS |

### Removed
- Importiertes Archiv `handover/todo/survivalchaos_6player-main.zip` (und leerer Ordner `handover/todo/`) nach vollständiger Übernahme entfernt.

---

## [2026-12-26] — Initiale Arbeitsumgebung & Legacy-1.29/1.30-Runtime-Engine (`5530740`)

### Added
- Extraktion aller **23 Kerndateien** aus der unveränderten Baseline in `map/extract/` inkl. [`map/extract/MANIFEST.json`](map/extract/MANIFEST.json).
- Komplette Build-, Analyse- & Prüf-Toolchain unter `scripts/`:
  - `setup_tools.sh` (`pjass` + JASS-Header `1.29` & `3.0`)
  - `extract_map.py` (Read-only StormLib-Extraktor & `--verify`)
  - `analyze_map.py` (`w3i` v25/v33, `w3e` v11/v12, Objektdateien, Patch-Native-Matrix, 4-Spieler-Hotspots)
  - `jass_index.py` (FourCC/Hex/Int, Funktionen, Globals, 847 Wurst-Pakete, Player-Hotspots)
  - `map_doctor_audit.py` (strikt read-only Wrapper für `devos-map-doctor`)
  - `validate_map.py` (8 automatisierte Gates inkl. CRLF, SYLK `B;X/Y`, String-Escapes & `pjass`)
  - `audit_mpq.py` (StormLib-Read-Back-Prüfung für `reforged` & `legacy-129`)
  - `build_map.py` (Build-Pipeline mit automatischem `mpqadd`-Fallback für das `read_only`-geschützte MPQ `hdr_sz=0x200102`)
- Automatisierte Test-Suite [`tests/test_map_pipeline.py`](tests/test_map_pipeline.py) (**8/8 Tests PASS**, 0 `ResourceWarning`s).

### Changed
- Unveränderte Original-Map zur Vermeidung von Verwirrung vom Repo-Root nach `map/base/SurvivalChaosReborn_v1.59c.w3x` verschoben (Repo-Root bleibt frei von `.w3x`-Dateien).

### Legacy 1.29–1.30
- Downport via `devos-map-doctor` auf **WC3 Patch 1.29.2 / 1.30.4**:
  - `war3map.w3i`: Format `33` → `25`
  - `war3map.w3e`: Version `12` → `11` (`9.409` Punkte, 7 B/Vertex)
  - `war3map.w3t` / `w3b` / `w3d`: Version `3` → `2`
  - `war3map.doo`: klassisches Layout (`3.732` Records)
  - Assets: **11/11 `.mdx` v1200 → v800**, **4/4 `.dds` → `.blp`** (`939` geprüfte MDX, `0 > v800`, `0` DDS)
- Vollständige Post-Downport-Runtime-Engine [`scripts/legacy_129_patcher.py`](scripts/legacy_129_patcher.py) (`sc_l129_*`):
  - **46** Handle-Konstanten ent-consted und in `sc_l129_Init()` mit eindeutigen `Location(0., 0.)`-Handles initialisiert.
  - **39** Stub-Funktionen durch funktionale Implementierungen ersetzt.
  - **Virtual Frame Engine + synchrone native WC3-`Dialog`- & Chat-UI-Bridge** (`-ui`, `-menu`, `-1..-N`, `-legacy`), eingehängt in `efd()`.
  - **Leak-freie DDS-Bridge** (`dsA()` → per-Unit `EVENT_UNIT_DAMAGED`, 90s Cleanup-Rebuild) + **119** gewrappte `UnitDamageTarget`-Aufrufe.
  - **Ability Cooldown Tracker** (`BlzStartUnitAbilityCooldown`, **22×** `Remaining`, **2×** `End`).
  - **Unit-/Ability-Field-Emulation** (`0.5s`-HP/Mana-Regen-Timer, Attack Range, `TARGETED_AS`, Scaling Value, Ability-Defaults).
  - Struktureller **`SCRDY`-Startup-Gate-Bypass** in `YOm` (verhindert Hängen bei `"WAITING FOR PLAYERS"`).

### Docs & Tooling
- [`AGENTS.md`](AGENTS.md), [`README.md`](README.md) und [`docs/MAP_ANALYSIS.md`](docs/MAP_ANALYSIS.md) angelegt.

### Verifizierte Build-Artefakte (`map/publish/`)

> `SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x` ist direkt im Git unter `map/publish/` getrackt (zum sofortigen Pullen & Testen). `*DEV_REFORGED*.w3x` und `map/work/` bleiben gitignored.

| Target | Datei | Größe | CRC32 | SHA-1 | Static Check / Audit |
|---|---|---:|---|---|---|
| `base` (unverändert) | `map/base/SurvivalChaosReborn_v1.59c.w3x` | `93.789.391` B | `47e5258b` | `81857163e911ad341dd188bff8451b88c7631add` | Pristine Baseline |
| `reforged` | `map/publish/SurvivalChaosReborn_v1.59c_DEV_REFORGED.w3x` | `93.789.391` B | `47e5258b` | `81857163e911ad341dd188bff8451b88c7631add` | `pjass 3.0` (`226.182` Z.) + Audit PASS |
| `legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x` | `98.221.150` B | `f0c68e60` | `d318efa2b8f81d502df3d792d25b3280e12c1ddd` | `pjass 1.29` (`224.183` Z.) + Audit PASS |
