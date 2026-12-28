# AGENTS.md — Survival Chaos Reborn v1.59c (Unofficial Dev & Test Workspace)

## 1. Unofficial Status, Attribution & NO LICENSE Rule
- **Strictly Unofficial / Private Testing Only:** This workspace exists solely for technical testing (Legacy Warcraft III Patch 1.29.2 / 1.30.4 compatibility research and a planned experimental 5-player prototype).
- **DO NOT CREATE A `LICENSE` FILE:** Never add `LICENSE`, `LICENSE.md`, or open-source license claims to this repository. The underlying map belongs to its original author and contributors.
- **Preserve Attribution:** Always retain clear credit to **Stvel** and `https://w3battle.net/map` (plus the official Discord `https://discord.gg/y9JuVjhJZA` and historical roots in *Survival Chaos OZ* by *Sur5al*):
  > "Survival Chaos Reborn wird von Stvel entwickelt. Diese Website verfolgt jedes Survival Chaos Reborn-Spiel, das im Ladder-Modus gehostet wird." — https://w3battle.net/map
- **Do not commit or push** to Git remotes unless explicitly requested by the user.

---

## 2. Hard Repository Isolation
- This workspace is **strictly isolated** in `/Users/sebastian/Documents/survivalchaos_5player`.
- **NEVER** create, edit, delete, or overwrite files in `/Users/sebastian/Documents/hellhalt_map_dev`, `/Users/sebastian/Documents/hellhalt_elo`, or any other sibling repository.
- Sibling tools (`hellhalt_map_dev/tools/devos-map-doctor`, `hellhalt_map_dev/tools/jass/pjass`) may only be referenced **read-only** as fallbacks during setup/downporting.

---

## 3. Pristine Base Archive Immutability
- `map/base/SurvivalChaosReborn_v1.59c.w3x` is the **pristine, read-only baseline** (`93,789,391` bytes, `CRC32 47e5258b`, `SHA-1 81857163e911ad341dd188bff8451b88c7631add`).
- **NEVER** modify, overwrite, or inject files into `map/base/SurvivalChaosReborn_v1.59c.w3x`.
- Keep the repository root completely free of `.w3x` files to avoid confusion between the pristine baseline (`map/base/`) and built outputs (`map/publish/`).
- Always verify baseline integrity via `python3 scripts/extract_map.py --verify` (Gate 1 of `scripts/validate_map.py`).
- All outputs go exclusively to `map/publish/` via single-pass StormLib delta injection (`scripts/build_map.py`, with automatic `mpqadd` fallback for the `read_only`-protected MPQ header). `map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x` is **tracked in Git** so testers can pull and play directly; `*DEV_REFORGED*.w3x` and `map/work/` remain gitignored. Never rebuild MPQs from scratch.

---

## 4. Target Warcraft III Versions & Compatibility Rules

### Reforged / 2.0.4 Baseline (`--target reforged`)
- Original map metadata: `war3map.w3i` format `33`, World Editor `6117`, game version `2.0.4.23745`, `script_lang=0` (JASS), `supported_modes=0x1` (Classic SD), `war3map.w3e` version `12` (`97×97`, 8 B/vertex), `war3map.w3t`/`w3b`/`w3d` format `3`.
- Static type checking uses `tools/jass/3.0/{common.j,blizzard.j}` with `tools/jass/pjass`.
- `war3map.j` is located at the MPQ root (`war3map.j`), compiled from **847 WurstScript packages** (210,131 lines, 2,609 functions).

### Legacy Classic (`--target legacy-129` — Patch 1.29.2 / 1.30.4)
- Target: the **24-player pre-1.31 Classic WC3** line (`1.29.2` / `1.30.4`), **NOT** Patch 1.26a/1.28.5 (which only support 12 players and lack 1.29 `Blz*` unit/ability stat natives).
- Binary format requirements enforced by `scripts/audit_mpq.py --target legacy-129`:
  - `war3map.w3i`: format `25`
  - `war3map.w3e`: version `11` (7 bytes/vertex)
  - `war3map.{w3u,w3a,w3t,w3b,w3d,w3h,w3q}`: version `<= 2`
  - Models: all scanned `.mdx` must be version `<= 800` (11 v1200 models are downgraded during build)
  - Textures: 0 referenced `.dds` files (4 `.dds` bars are converted to `.blp` during build)
- JASS compatibility & known runtime caveats:
  - Patch 1.29.2 natively supports the 62 `1.29.x` symbols used by the map (288 occ.).
  - Post-1.29 symbols (1.30/1.31/1.32+) are shimmed by `devos-map-doctor`'s `version_downport` (including `dv_dmg_register` for `EVENT_PLAYER_UNIT_DAMAGED`/`DAMAGING`) and statically verified with `pjass` against `tools/jass/1.29/{common.j,blizzard.j}`.
  - **`scripts/legacy_129_patcher.py` Runtime Engine (`sc_l129_*`):** Applied automatically after `devos-map-doctor`'s `1.29.2` downport:
    - Un-consts & initializes 46 handle constants with distinct `Location(0., 0.)` handles in `sc_l129_Init()` (called at top of `main()`).
    - **Virtual Frame Engine + Synchronous Native Dialog/Chat UI Bridge** (`-ui`, `-menu`, `-1..-N`, `-legacy`) hooked into `efd()` so Mode Select, Race Pick, Ban menus, Shrines, and Golem Workshop work without 1.31 `framehandle`s.
    - **Leak-free DDS Bridge** wiring `dsA()`'s `EVENT_PLAYER_UNIT_DAMAGING`/`DAMAGED` to per-unit `EVENT_UNIT_DAMAGED` with 90s dead-unit cleanup + `sc_l129_UnitDamageTarget` call-stack tracking (119 call sites wrapped).
    - **Ability Cooldown Tracker** bridging `BlzStartUnitAbilityCooldown`, `BlzGetUnitAbilityCooldownRemaining` (22 sites), and `BlzEndUnitAbilityCooldown` (2 sites).
    - **Unit/Ability Field Emulation** (0.5s HP/Mana regen bonus timer, `UNIT_WEAPON_RF_ATTACK_RANGE`, `UNIT_IF_TARGETED_AS` structure bit, `UNIT_RF_SCALING_VALUE`, `ABILITY_RLF_*` defaults).
    - **`SCRDY` Startup Gate Bypass:** Structurally patches `YOm` so games do not hang on `"WAITING FOR PLAYERS"` (disable with `--no-bypass-scrdy`).
  - Statically verified with `pjass` against `tools/jass/1.29/{common.j,blizzard.j}` (0 errors, `224,183` lines) and StormLib MPQ read-back (`audit_mpq.py --target legacy-129`).
  - Live in-game playtesting in WC3 1.29.2 / 1.30.4 is still recommended to verify dialog button label clarity and balance behavior on every sub-menu.

---

## 5. JASS, SLK & Text Table Safety Rules
1. **Zero Duplicate Functions:** `war3map.j` must maintain strictly balanced `globals`/`endglobals`, balanced `function`/`endfunction`, zero duplicate function names, and both `config()` and `main()`.
2. **String Escape Safety:** Never introduce unescaped single backslashes inside JASS string literals (use `\\` for paths).
3. **Strict Windows CRLF (`\r\n`):** Keep CRLF line endings on `war3map.wts`, `war3mapSkin.txt`, `war3mapMisc.txt`, `TableLayout.toc`, `TableLayout.fdf`, `Units/AbilityData.slk`, and `Units/CampaignAbilityFunc.txt`.
4. **SYLK `B;X/Y` Bounds:** `Units/AbilityData.slk` uses `B;X<cols>;Y<rows>;D0` ordering (both `X;Y` and `Y;X` are valid in our checker). Always keep `B;X >= max C;X` and `B;Y >= max C;Y` to avoid WC3 load hangs.
5. **Read-Only External QA:** Always invoke `devos-map-doctor` through `scripts/map_doctor_audit.py` for inspection; never run mutating doctor commands directly on the pristine archive or `map/extract/`.
6. **Mandatory Build Hashes:** Every build run emits CRC32 + SHA-1 JSON metadata for each output `.w3x`.

---

## 6. Standard Workspace Commands

```bash
# 1. Provision pjass and Patch 1.29 / 3.0 JASS headers (add --with-doctor to clone locally)
bash scripts/setup_tools.sh

# 2. Extract core editable sources from pristine base archive (or verify hashes)
python3 scripts/extract_map.py
python3 scripts/extract_map.py --verify

# 3. Analyze archive metadata, patch symbol breakdown, and 4-player hotspots
python3 scripts/analyze_map.py
python3 scripts/analyze_map.py --json

# 4. Fast JASS symbol lookup (FourCC <-> decimal <-> Wurst $hex, functions, globals, packages)
python3 scripts/jass_index.py summary
python3 scripts/jass_index.py fourcc '$7564756d'
python3 scripts/jass_index.py package Race
python3 scripts/jass_index.py players

# 5. Read-only DevosMapDoctor audit
python3 scripts/map_doctor_audit.py check
python3 scripts/map_doctor_audit.py card

# 6. Validate extracted workspace (8 gates incl. pjass 3.0)
python3 scripts/validate_map.py

# 7. Build Reforged dev, Legacy 1.29/1.30 & 6-Player Hexagon test archives
python3 scripts/build_map.py --target reforged
python3 scripts/build_map.py --target legacy-129
python3 scripts/build_map.py --target both
python3 scripts/build_map.py --target hex6p-reforged
python3 scripts/build_map.py --target hex6p-legacy-129
python3 scripts/build_map.py --target hex6p-both

# 8. Post-build StormLib MPQ integrity audit
python3 scripts/audit_mpq.py --target reforged
python3 scripts/audit_mpq.py --target legacy-129

# 9. Automated test suite
python3 -m unittest discover -s tests -v
```

---

## 7. Changelog & Handover Collaboration Protocol
1. **`CHANGELOG.md` (mandatory on changes):** Every functional change to `map/extract/`, `scripts/`, the Legacy 1.29/1.30 runtime engine, tests, or future 5-player work MUST be recorded in root [`CHANGELOG.md`](CHANGELOG.md) under `[Unreleased]` or a dated heading (`YYYY-MM-DD`), grouped into **Added / Changed / Fixed / Legacy 1.29–1.30 / 5-Player / Docs & Tooling**. Whenever a `.w3x` output changes, log its filename, byte size, `CRC32`, and `SHA-1`.
2. **`handover/` (collaboration between developers, testers, machines & agents):**
   - Put every self-contained task, review, playtest checklist, or design plan in `handover/<YYYY-MM-DD>_<slug>/TASK.md` (never inside `map/`), and index it in [`handover/README.md`](handover/README.md).
   - Receivers answer with `REPORT.md` in the same folder and update `Status:` (`OPEN` → `IN PROGRESS` → `DONE` / `BLOCKED` / `OBSOLETE`).
   - Exchange solely via Git; **never place secrets, tokens, or credentials** in `handover/`.

---

## 8. 6-Player Hexagon Conversion (Rework 2026-12-27, statically verified)
- The earlier 5-player plan and the first 6P hexagon build (`handover/2026-12-26_*`) are **OBSOLETE**. The first build was not playable (no main building, 4P routing, empty terrain); causes and the new design are in [`docs/HEX6P_DESIGN.md`](docs/HEX6P_DESIGN.md).
- **Geometry source of truth:** `scripts/hex6p_geometry.py`. Bases sit in the middle of the 6 hexagon edges (`R_BASE=7424`, angle `90+60*g`), lane ring through the 6 corners, 6 spokes to the centre, playable `150x130` cells.
- **Slots (12, since T15):** position `g` == human player id `0..5`; one lane bot `g+6` per team owns all lane units; 6 forces `{g, g+6}`. WC3 1.30.1 Classic offers this map 12 lobby slots (the 4P map: 4 humans + 8 bots), so slots 12..23 must not be used. Helper players moved off slots 16..23: `BsR` -> `bj_PLAYER_NEUTRAL_EXTRA`, `Edm`/`c3A`/`QeT` -> `PLAYER_NEUTRAL_PASSIVE`, `"FLO"` checks -> `false`.
- **Script:** `scripts/convert_6p_jass.py` (count-checked patches via `scripts/hex6p_patch.py`, verified line edits in `scripts/data/hex6p_line_edits.json`) plus runtime library `scripts/hex6p_jass_lib.py` (prefix `sc6_`: router, waypoint ids `200+16*g+k`, corners `296+s`, centre `302`). Every patch must fail loudly if the original text does not match.
- **Terrain:** `scripts/generate_hex_layout.py` (w3e v12/v11, wpm corridors, doo trees/plants, preview `docs/hex_6p_preview.png`).
- **Outputs:** `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` and `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` (`pjass 3.0` / `1.29` + `1.30`, audit PASS). Hashes in `CHANGELOG.md`.
- Live in-game WC3 playtesting is still pending: [`handover/2026-12-27_6player_rework_playtest/TASK.md`](handover/2026-12-27_6player_rework_playtest/TASK.md).
