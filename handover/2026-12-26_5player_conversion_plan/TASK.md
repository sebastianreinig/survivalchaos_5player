# Handover TASK — 5-Spieler-Umbauplan & Legacy-Abnahme (Survival Chaos Reborn v1.59c)

- **Status:** `OPEN`
- **Erstellt:** `2026-12-26`
- **Zielversionen:** Warcraft III **Legacy 1.29.2 / 1.30.4** & **Reforged**
- **Repo:** `sebastianreinig/survivalchaos_5player` (inoffiziell / nur zu Testzwecken, **keine `LICENSE`**, Credit: **Stvel** · [w3battle.net/map](https://w3battle.net/map))
- **Grundlage:** Commit `5530740`, [`docs/MAP_ANALYSIS.md`](../../docs/MAP_ANALYSIS.md), [`CHANGELOG.md`](../../CHANGELOG.md)

> **Auftrag für Empfänger (Mitentwickler / Tester / Agent):**  
> 1. Lies §1–§4 sorgfältig.  
> 2. Triff bzw. prüfe die Entscheidungen **D1–D4** (§2) und führe nach Möglichkeit **Phase 0** (§3, Live-Test der aktuellen Legacy-4-Spieler-Map) durch.  
> 3. Dokumentiere Ergebnisse und Entscheidungen in `handover/2026-12-26_5player_conversion_plan/REPORT.md` (Template in §5).  
> 4. **Noch nicht blind `war3map.j` massenhaft umschreiben**, bevor D1–D3 im `REPORT.md` festgezurrt sind!

---

## 1. Ausgangslage & verifizierte Engine-Fakten

- **Unveränderte Baseline:** `map/base/SurvivalChaosReborn_v1.59c.w3x` (`93.789.391` B, `CRC32 47e5258b`, `SHA-1 81857163e911ad341dd188bff8451b88c7631add`)
- **Aktueller Legacy-Build (4 Spieler):** [`map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x`](../../map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x) (direkt im Git verfügbar; lokal auch via `python3 scripts/build_map.py --target legacy-129` reproduzierbar; `CRC32 f0c68e60`, `pjass 1.29` `224.183` Zeilen PASS, `w3i=25`, `w3e=11`, alle Objekte `v2`, `0 MDX > v800`, `0 DDS`).
- **Script:** `map/extract/war3map.j` — `210.131` Zeilen, `2.609` Funktionen, **847 obfuskierte WurstScript-Pakete**.
- **Spieler-Globals (4 menschliche Spieler):**
  - `mU` = `Player(0)` Yellow (`148` Referenzen)
  - `IRT` = `Player(1)` Red (`149` Referenzen)
  - `N1T` = `Player(2)` Blue (`147` Referenzen)
  - `c8T` = `Player(3)` Green (`147` Referenzen)
  - Shuffle-/Zuweisungsblock bei `L76455–L76470` sowie Initialisierung in `main()` bei `L200129–L200132`.
- **Aktuelle Slot-Architektur (Stride of 4, 16 aktive Slots):**
  - Yellow: `[0, 4, 8, 12]` · Red: `[1, 5, 9, 13]` · Blue: `[2, 6, 10, 14]` · Green: `[3, 7, 11, 15]`
  - Extra-/Neutral-Slots `16..23`:
    - `Player(16..19)`: Fog-/Vision- & Allianz-Hilfsspieler (`L75977–L75980`, `L191325–L191328`, `L209851–L209858`)
    - `Player(19)`: `c3A` (`L145617`) & `BsR` (`L200123`)
    - `Player(20)`: `Edm` (`L77074`)
    - `Player(23)`: `jYs` (`L76367`), `"FLO"`-Check (`L208036`), Dummy-Unit `$7564756d` (`L210126`)
- **Code-Hotspots (verifiziert per `scripts/jass_index.py`):**
  - `exitwhen <var> ==/>= 4`: **`26` Stellen**
  - `<= 3`-Grenzen: **`36` Stellen**
  - `set X = Player(0..15)`: **`106` Zeilen**
  - `Rect(...)`-Aufrufe: **`350` Stellen**
  - `CreateMultiboard`: **`8` Stellen**
- **Terrain:** `war3map.w3e` Version `12` (`11` in Legacy), Tileset `L`, quadratisch **`97×97` Vertices (`96×96` Zellen, `92×92` spielbar)**.
- **Legacy-1.29/1.30-Limit:** WC3 1.29+, 1.30+ und Reforged unterstützen nativ **24 Spieler-Slots (`0..23`)**. In `scripts/legacy_129_patcher.py` laufen die Dialog-/Chat-UI-Schleifen aktuell über `0..3` (`sc_l129_Init`, `sc_l129_UI_OnShow`, `sc_l129_UI_RefreshPlayer`, `sc_l129_UI_OnChat`) und müssen für 5 Spieler auf `0..4` erweitert werden.

---

## 2. Offene Design-Entscheidungen (vor Umbau abstimmen)

### D1 — Slot- & Lane-Bot-Architektur (max. 24 Slots `0..23`)
| Option | Slot-Aufteilung | Gesamt | Bewertung |
|---|---|---:|---|
| **A (Empfohlen): Stride of 5 (3 Lanes/Spieler)** | 5 Human (`0..4`) + 15 Lane-Bots (`5..19`, je `[p, p+5, p+10, p+15]`) | **20 / 24** | Passt sauber in 1.29/1.30 & Reforged; `20..23` bleiben frei (`Player(23)` unverändert). **Folge:** 3 statt 4 Lane-Streams pro Spieler (Pentagon-Routing: Links, Mitte/Arena, Rechts). **Achtung:** `Player(16..19)` muss von Vision-Hilfe auf `20..22` umgelegt werden! |
| **B: Schlanke Bot-Aufteilung (1–2 Bots/Spieler)** | 5 Human (`0..4`) + 5 oder 10 Bots (`5..14`) | **10–15 / 24** | Lässt `Player(16..19)` unangetastet, erfordert aber Umbau der Lane-Besitz-/Wave-Zuweisung pro Welle. |
| **C: 4 Lanes/Spieler (1:1 wie 4er)** | 5 Human + 20 Bots | **25 / 24** | ❌ **Technisch unmöglich** (überschreitet das WC3-24-Slot-Limit). |

### D2 — Terrain- & Basen-Geometrie
- **Option A (Empfohlen):** Neues symmetrisches **Fünfeck-Terrain auf `128×128` oder `160×160`** (gleicher Abstand aller 5 Basen zur Mitte und zu den Nachbarn). Erzeugt neues `war3map.w3e`, `war3map.wpm`, `war3map.shd`, `war3map.doo` + Minimap `war3mapMap.blp` und eine vollständige Koordinaten-/Rect-Tabelle.
- **Option B (Prototyp):** Schneller Test auf bestehendem quadratischem `96×96`-Terrain — geometrisch asymmetrisch, nur sinnvoll für einen ersten Slot-/Script-Smoke-Test.

### D3 — Draft-, Mode-, Ban- & Scoreboard-Regeln für 5 Spieler
- **Three Race Pick:** Reichen die vorhandenen Rassen für `5 × 3 = 15` eindeutige Angebote + Bans/Pool? (Anzahl in `R8d`/`IBA` prüfen.)
- **All Pick / Random / Bans:** Ban-Reihenfolge & Timer für 5 Spieler festlegen.
- **Victory / Defeat / Redirection:** Wie werden Eliminationen & Redirects im 5er-Ring/Stern gehandhabt, wenn ein Spieler ausscheidet?
- **Scoreboard / Multiboard:** Layout-Spalten für 5 Spieler in `CreateMultiboard` (und in Reforged `TableLayout`).

### D4 — Legacy-1.29/1.30-Gate vor 5-Spieler-Start
- Soll **Phase 0** (reales In-Game-Testspiel der aktuellen 4-Spieler-Legacy-Map) zwingend abgeschlossen sein, bevor die 5-Spieler-Änderungen beginnen? *(Empfohlen: ja, damit Baseline-Bugs in `legacy_129_patcher.py` nicht mit 5-Spieler-Bugs vermischt werden.)*

---

## 3. Phasenplan (Arbeitspakete)

### Phase 0 — Legacy 1.29/1.30 In-Game-Abnahme (4 Spieler)
Map bauen (`python3 scripts/build_map.py --target legacy-129`) und in WC3 1.29.2 / 1.30.4 testen:
- [ ] Map lädt ohne Crash / ohne Load-Hang (`w3i v25`, `w3e v11`, MDX v800, BLP).
- [ ] Start bleibt **nicht** bei `"WAITING FOR PLAYERS"` hängen (`SCRDY`-Bypass).
- [ ] Mode-Select-Dialog erscheint & reagiert (Button-Klick sowie Chat `-ui` / `-1..-N` / `-legacy`).
- [ ] Race-Pick (All Pick & Three Race Pick) zeigt lesbare Labels & sperrt die gewählte Rasse korrekt.
- [ ] Ban-Menüs, Shrines & Golem Workshop sind per Dialog/Chat bedienbar.
- [ ] Waves spawnen normal, Kämpfe, Crit/Lifesteal/Spell-Trigger (`dsA` / `sc_l129_UnitDamageTarget`) funktionieren.
- [ ] Ability-Cooldowns (`sc_l129_GetUnitAbilityCooldownRemaining`) und HP/Mana-Regen-Boni funktionieren.
- [ ] Multiplayer-Smoke-Test (2+ Spieler): keine Desyncs, Dialoge sind pro Spieler getrennt.

### Phase 1 — Architektur-Freeze & Slot-Mapping
- [ ] Entscheidungen **D1–D4** in `REPORT.md` finalisieren.
- [ ] Eindeutige Slot-Tabelle (`0..23`) festschreiben (inkl. Umzug der Vision-/Hilfsspieler `Player(16..19)` bei Option D1-A).
- [ ] `war3map.w3i` + `config()`-Teams/Allianzen auf 5 Forces erweitern.

### Phase 2 — Terrain, Pathing, Doodads & Koordinaten-Tabelle
- [ ] Terrain gemäß **D2** erstellen (`w3e`, `wpm`, `shd`, `doo`, `war3mapMap.blp`).
- [ ] Vollständige Koordinaten-/Rect-Tabelle für alle 5 Basen dokumentieren (Start/Kamera, Fortress, Tower-Plätze, Spawn-Punkte, Waypoints, Neutral Buildings, Shrines, Arena/Mitte).
- [ ] Falls Terrain im Reforged-World-Editor gespeichert wird: anschließend `legacy-129`-Downport testen (`w3e v12 → v11`).

### Phase 3 — JASS 5-Spieler-Erweiterung
- [ ] 5. Spieler-Global analog zu `mU`/`IRT`/`N1T`/`c8T` anlegen und alle Referenzen systematisch über `scripts/jass_index.py` abarbeiten (Shuffle `L76455`, `main()` Init `L200129`).
- [ ] Alle `26`× `exitwhen ==/>= 4` und `36`× `<= 3` prüfen und gezielt auf `5` / `<= 4` anheben (nur Spieler-Schleifen, nicht versehentlich Rassen-/Upgrade-/Array-Konstanten!).
- [ ] Spieler-Arrays prüfen/erweitern (`f2`, `jFR`, `miT`, `dTT`, `kTT`, `CuR`, `NS`, `RkT`, …).
- [ ] `scripts/legacy_129_patcher.py`: Schleifen & Checks von `0..3` auf `0..4` erweitern.
- [ ] `scripts/validate_map.py` & `tests/test_map_pipeline.py` um 5-Spieler-Checks erweitern.

### Phase 4 — Dual-Target-Build, Audit & 5-Spieler-Playtest
- [ ] `python3 scripts/build_map.py --target both` (`pjass 3.0` + `pjass 1.29` + `audit_mpq.py`).
- [ ] `python3 -m unittest discover -s tests -v` (100 % grün).
- [ ] 5-Spieler-Testspiel in Reforged **und** Legacy 1.29.2 / 1.30.4.
- [ ] `CHANGELOG.md` mit allen Änderungen und exakten `CRC32`-/SHA-1-Hashes aktualisieren.

---

## 4. Bekannte Risiken & Fallstricke

1. **Obfuskierter WurstScript-Code:** `mU`, `IRT`, `N1T`, `c8T` kommen jeweils ~148× vor. **Niemals blindes Suchen/Ersetzen** — immer Kontext über `scripts/jass_index.py` prüfen.
2. **Slot-Kollision `Player(16..19)`:** Bei Stride-of-5 belegen Lane-Bots die Slots `16..19`. Die aktuellen Vision-/Allianz-Aufrufe (`L75977–L75980`, `L191325–L191328`, `L209851–L209858`) sowie `c3A`/`BsR` (`Player(19)`) müssen vorher sauber auf `20..22` (oder `Player(23)`) verlegt werden.
3. **Hardcoded `4` vs. Nicht-Spieler-Konstanten:** Nicht jede `exitwhen == 4` oder `<= 3` ist eine Spieler-Schleife (manche betreffen 4 Upgrades, 4 Runden, 4 Seiten). Jede Stelle einzeln verifizieren.
4. **Terrain-Kompatibilität:** Ein im World Editor 2.0.4 neu gespeichertes `war3map.w3e` ist Format `12`; nach jeder Terrain-Änderung muss der `legacy-129`-Downport (`w3e v11`) erneut geprüft werden.
5. **UI-Skalierung:** Reforged `TableLayout` & Multiboard-Spalten sowie Legacy-Dialog-Paginierung auf 5 Spieler prüfen.

---

## 5. `REPORT.md`-Template (bitte kopieren und im selben Ordner speichern)

```markdown
# REPORT — 5-Spieler-Umbauplan & Legacy-Abnahme

- **Bearbeiter / System:** <Name / Maschine / Agent>
- **Datum:** <YYYY-MM-DD>
- **Getesteter WC3-Patch:** <z. B. 1.29.2 / 1.30.4 / Reforged 2.0.x>

## Entscheidungen (D1–D4)
- **D1 (Slots/Bots):** <Option A / B + Begründung>
- **D2 (Terrain):** <Option A / B + Zielgröße>
- **D3 (Draft/Modes/Scoreboard):** <Festlegungen>
- **D4 (Phase-0-Gate):** <ja / nein>

## Phase-0 Legacy-Testergebnisse (4 Spieler)
- Lobby & Map-Load: <PASS/FAIL + Details>
- Start / SCRDY-Bypass: <PASS/FAIL + Details>
- Mode-/Race-/Ban-/Shrine-/Golem-Dialoge & Chat (`-ui`, `-1..-N`): <PASS/FAIL + Screenshots/Logs>
- DDS / Schaden / Cooldowns / Regen: <PASS/FAIL + Abweichungen>
- Multiplayer-Desync-Check: <PASS/FAIL + Spieleranzahl>

## Gefundene Bugs / Offene Punkte
- <Liste>

## Nächster konkreter Schritt
- <z. B. Start Phase 1 in neuem Handover-Paket oder Branch>
```
