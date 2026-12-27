# Handover REPORT — 6-Spieler-Hexagon-Umbau (Survival Chaos Reborn v1.59c)

- **Status:** `OBSOLETE` *(Build war im Legacy-Test nicht spielbar; ersetzt durch den Rework 2026-12-27, siehe [`../../docs/HEX6P_DESIGN.md`](../../docs/HEX6P_DESIGN.md))*
- **Datum:** `2026-12-27`
- **Bezug:** [`TASK.md`](TASK.md)
- **Attribution:** Inoffiziell / nur zu Testzwecken, **keine `LICENSE`**. Alle Rechte an der Original-Map liegen bei **Stvel** ([https://w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)) — historische Basis: *Survival Chaos OZ* von *Sur5al*.

---

## 1. Gebaute & verifizierte `.w3x`-Artefakte (`map/publish/`)

| Target | Datei | Größe | CRC32 | SHA-1 | `pjass` | MPQ-Audit |
|---|---|---:|---|---|---|---|
| `hex6p-reforged` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` | `95.045.037` B | `1ec3f499` | `3ee250b23b64e753f41680d7a4fd5e2b6ad73ecb` | `pjass 3.0`: `225.684` Z. PASS | PASS (`w3i=33`, `w3e=12`, `161×161`, `24`P/`6`F, `doo=24` B) |
| `hex6p-legacy-129` | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` | `100.593.355` B | `bd9d1832` | `45a096922ee23483a324e34598e6369a3a38fff0` | `pjass 1.29` (`223.685` Z.) + `1.30` (`223.767` Z.) PASS | PASS (`w3i=25`, `w3e=11`, `161×161`, `24`P/`6`F, obj `<=2`, `w3u` `985` B, SLK `95` Sp., `939` MDX `0 > v800`, `0` DDS) |

> **Pristine Baseline (`map/base/SurvivalChaosReborn_v1.59c.w3x`)** ist unverändert (`93.789.391` B, `CRC32 47e5258b`, `SHA-1 81857163e911ad341dd188bff8451b88c7631add`).  
> Die bestehenden 4-Spieler-Targets (`reforged`, `legacy-129`, `both`) blieben unangetastet und bestehen alle Tests.

---

## 2. Umgesetzte Pipeline & Korrekturen

- **Assets & Geometrie (`160×160` Flat-Top-Hexagon, `R_hex=7168`, `R_base=5888`, `R_arena=1152`):**
  - `scripts/generate_hex_layout.py`: `war3map.w3e` (`v12` 8 B/V & `v11` 7 B/V, Symmetrie-Delta `9,66` U = `0,16 %`), `war3map.wpm` (`640×640`), `war3map.shd` (`640×640`).
  - `scripts/build_hex_w3i.py`: `war3map.w3i` (`fmt=33` `1.614` B & `fmt=25` `1.382` B, `24` Spieler, `6` Forces `[p, p+6, p+12, p+18]`, `156×156` Playable).
  - `scripts/build_hex_minimap.py`: `war3mapPreview.tga` (`196.626` B) und neu ergänzte pure-stdlib `BLP1`-Generierung für `war3mapMap.blp` (`256×256`, `66.716` B).
  - `scripts/build_hex_doo.py`: sauberes leeres `war3map.doo` (`24` B, `W3do`, `v8/sub11`, `0` Bäume / `0` Special Doodads).
- **JASS-Konvertierung (`scripts/convert_6p_jass.py`, Bericht: `docs/hex_6p_jass_patch_report.json`):**
  - **68 strukturelle Patches** (`209.646` Zeilen, `2.620` Funktionen, `0` Duplikate, `ok=True`).
  - Alle 3 ursprünglichen `pjass 3.0`-Fehler behoben (`sc_h6_*` nach `native UnitAlive`, 6P-`Srs()` vor `sc_h6_OnArenaEnter`, `bj_PLAYER_NEUTRAL_EXTRA`).
  - Einheitlicher 6-Ecken-Basis-Builder in `Lis()`, `57` alte 4P-`TriggerRegisterEnterRegion` in `G3m()` deaktiviert.
  - `jfA` (`urT`), `w9s` (`jAs`, `sB/Ulu`, `3RP`-Card-Dealing `ip[]`), `ZMs` (44 Player-Loops ohne `eMs>3`, `LKT` Multiboard 7 Spalten, Autopick `p4/p5`), `SVs` (Defeat `p4/p5`, Rank `<6`), `yws`, `BpA` (`upA==18`).
  - Stride-4 → Stride-6 Pass inkl. `return Player(RCu+6*GetRandomInt(1,3))` (einzige verbleibende `+12`-Ausdrücke sind die Nicht-Spieler-Offsets `Lvd+12` und `y3A+12`).
- **Legacy 1.29/1.30 Runtime-Engine (`scripts/legacy_129_patcher.py`, `player_count=6`):**
  - `unconst_handles`: `44`, `dropped_130_globals`: `["ANIM_TYPE_DEATH", "ANIM_TYPE_DECAY"]`, `removed_130_funcs`: `["BlzGetUnitZ", "BlzPlaySpecialEffect", "ConvertAnimType"]`, `stubs_upgraded`: `39`, `dsa_hooked`: `true`, `efd_hooked`: `true`, `wrapped_UnitDamageTarget`: `119`, `wrapped_CdRemaining`: `22`, `wrapped_EndCd`: `2`, `wrapped_GetUnitZ`: `4`, `wrapped_PlaySpecialEffect`: `2`, `main_init_injected`: `true`, `scrdy_status`: `patched YOm (prep=Rs, ready=hcT)`.
  - Alle 6 Player-Indexgrenzen auf `0..5` (`exitwhen i > 5`, `if pid < 0 or pid > 5 then`).
  - **WC3 1.30.4-Kollisionsfix (`todo/War3Log.txt`):** `ANIM_TYPE_DEATH`/`DECAY`, `BlzGetUnitZ`, `BlzPlaySpecialEffect` und `ConvertAnimType` kollidierten mit Patch `1.30.0.9655`; entfernt/umgeleitet und nun zusätzlich mit **`pjass 1.30`** (`tools/jass/1.30/{common.j,blizzard.j}`) abgesichert.
  - **WC3 1.30.1 `war3map.w3u` 1.024-Byte-Buffer-Crashfix (`todo/argh.zip`):** `ACCESS_VIOLATION` beim Start auf `orig #44 oshy` (`utub` = `1.226` B); `sanitize_legacy_obj_strings()` kürzt **13 Strings** in `war3map.w3u` auf `<= 985` B (permanenter `<= 1.000`-B-Audit-Gate in `audit_mpq.py` + `test_map_pipeline.py`).
  - **WC3 1.30.1 `Units\AbilityData.slk` `96`-Spalten-Crashfix (PR-Branch `origin/sebastianreinig-patch-1`):** `ACCESS_VIOLATION` bei `0x00ffb77b` (`CSLKFile::GetCell`, `SLKRow`-Stride `97` Dwords vs. `202` Spalten); `downport_ability_data_slk_95()` konvertiert die Legacy-SLK 1-zu-1 auf das klassische **`95`-Spalten-Schema** (`376.754` Zellen behalten, `430.627` verworfen, CRLF/`latin1`/`B;X95;Y4489;D0`, permanenter `<= 96`-Spalten-Gate in `audit_mpq.py` + `test_map_pipeline.py`).
- **Build-Integration (`scripts/build_map.py`):**
  - Neue CLI-Targets: `--target hex6p-reforged`, `--target hex6p-legacy-129`, `--target hex6p-both`.
  - Downport via `devos-map-doctor` (`1.29.2`, `6 file(s) rewritten, 0 removed`, `1` Warnung: `"pjass was not run (no pjass)"` — durch unseren eigenen `pjass 1.29`-Hard-Gate abgedeckt).
- **Tests (`tests/test_map_pipeline.py`):**
  - `python3 -m unittest discover -s tests -v`: **10/10 OK** (`4,244s`, inkl. neuer `test_hex6p_reforged_audit_and_pjass` und `test_hex6p_legacy_129_audit_and_pjass`).
  - `python3 scripts/validate_map.py`: **8/8 Gates PASS**.
  - `python3 scripts/extract_map.py --verify`: **`[OK]`**.
- **Aufräumen:** `handover/todo/survivalchaos_6player-main.zip` (und leerer Ordner `handover/todo/`) entfernt.

---

## 3. Ausstehendes Live-WC3-Testspiel (Checkliste)

> **Wichtig:** Es wurde **kein** Live-In-Game-Playtest in Warcraft III durchgeführt — alle bisherigen Nachweise sind statisch/binär (`pjass`, StormLib-Audit, `unittest`).

Bitte in **Reforged** und **Legacy 1.29.2 / 1.30.4** gegenprüfen:
1. **Laden & Lobby:** 24 Slots / 6 Forces korrekt sichtbar, Minimap (`war3mapMap.blp`) & Ladebildschirm-Vorschau (`war3mapPreview.tga`) ohne Artefakte, kein Hängen bei `"WAITING FOR PLAYERS"`.
2. **Allianzen & Event-Gegner (`BsR`):** Prüfen, ob `BsR = Player(bj_PLAYER_NEUTRAL_EXTRA)` (`26`) sauber feindlich zu `0..23` ist und Einheiten **ohne Creep-Leash** normal angreifen/verfolgen.
3. **Spielmodi & Auswahl (inkl. Spieler `4` & `5`):**
   - Mode Select, All Pick (`jAs`), Three Race Pick (`6×3 = 18` eindeutige Karten), Autopick (`LAm`/`Ies`) für `p4`/`p5`.
   - Legacy-UI-Bridge (`-ui`, `-menu`, `-1..-N`, `-legacy`) für alle 6 Spieler (`0..5`).
4. **Routing & Symmetrie:** Spawns aller 6 Basen, gerade Rand-Lanes (`(p+1)%6`, `(p+5)%6`), diagonale Speichen durch die zentrale Arena `(0, 0)` zum Gegenüber `(p+3)%6`, kein Steckenbleiben an Kanten.
5. **Multiboard, Defeat & Sieg:** 7-Spalten-Multiboard (`LKT`), korrekte Niederlagen-Erkennung & Rangfolge (`0..5`), Spielende bei letztem Überlebenden.
6. **Bekannte kleinere Follow-up-Stellen für ein späteres Polish-Update:**
   - `HPd` und `ZMs` `UnitShareVision`-Zeilen (`XX[1..8]`, `SX[0..3]`), `IUA`, `Jid` und `L5d` listen weiterhin nur die ursprünglichen 4 Basis-Globals — im Live-Test prüfen, ob Vision-Sharing oder Sonderfähigkeiten für `p4`/`p5` davon betroffen sind.
