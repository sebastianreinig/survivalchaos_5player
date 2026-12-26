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

### Added
- `handover/`-Kollaborationssystem inkl. [`handover/README.md`](handover/README.md) und erstem Paket [`handover/2026-12-26_5player_conversion_plan/TASK.md`](handover/2026-12-26_5player_conversion_plan/TASK.md) (vollständiger Umbauplan für 5 Spieler).
- Dieses [`CHANGELOG.md`](CHANGELOG.md) zur Nachverfolgung aller Änderungen gegenüber der unveränderten Baseline `v1.59c`.

### Changed
- `AGENTS.md` um verbindliche Regeln für `CHANGELOG.md`-Pflege und das `handover/`-Protokoll erweitert.
- `README.md` um Links auf `CHANGELOG.md`, `handover/README.md` und den 5-Spieler-Plan ergänzt.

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
