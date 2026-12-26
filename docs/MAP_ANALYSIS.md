# Technische Kartenanalyse — Survival Chaos Reborn v1.59c

> **Inoffizielle Analyse / Nur zu Testzwecken.**  
> Das Originalwerk *Survival Chaos Reborn* stammt von **Stvel** ([w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)) und basiert historisch auf *Survival Chaos OZ* von *Sur5al*.

---

## 1. Archiv- & MPQ-Metadaten

| Eigenschaft | Wert |
|---|---|
| **Datei** | `map/base/SurvivalChaosReborn_v1.59c.w3x` (unveränderte Baseline) |
| **Größe** | `93.789.391` Bytes (89,4 MiB) |
| **CRC32 / SHA-1** | `47e5258b` / `81857163e911ad341dd188bff8451b88c7631add` |
| **HM3W-Name** | `\|cFF00FF00Survival Chaos Reborn v1.59c\|r` |
| **HM3W-Flags / Max Players** | `0x00009c73` / `16` |
| **MPQ-Struktur** | Header-Offset `0x200`, Sector Size `4096`, Hash-Entries `16.384`, Block-Entries `4.196` |
| **Schutzstatus** | Geschützt (`read_only`, kein `(listfile)`, Header-Feld `hdr_sz = 0x200102`) |

> **Hinweis zum Schreibschutz:** Normale `StormLib`-Schreibaufrufe (`SFileAddFileEx`) scheitern bei der geschützten Baseline mit Fehler `1`. `scripts/build_map.py` nutzt daher automatisch einen Fallback auf `mpqadd.add_files()` aus `devos-map-doctor`, um Deltas sicher zu injizieren.

---

## 2. Binärformate (Original Reforged 2.0.4 vs. Legacy 1.29/1.30)

| Datei | Original (`v1.59c`) | Legacy (`--target legacy-129`) | Hinweise |
|---|---|---|---|
| `war3map.w3i` | Format **`33`**, Editor `6117`, Game `2.0.4.23745`, `script_lang=0` (JASS), `supported_modes=0x1` (Classic SD) | Format **`25`** | Reforged-Felder (`game_version`, `enemy_prio`, `supported_modes`, `v33_extra`) entfernt |
| `war3map.w3e` | Version **`12`**, Tileset `L`, `97×97` Vertices (`96×96` Zellen, `92×92` spielbar), **8,0 B/Vertex** | Version **`11`** (7,0 B/Vertex) | 9.409 Terrain-Punkte konvertiert |
| `war3map.w3u` | Version `2` (390 Einträge, 1,58 MB) | Version `2` | Unverändert kompatibel |
| `war3map.w3a` | Version `2` (186 Einträge, 3,13 MB) | Version `2` | Unverändert kompatibel |
| `war3map.w3t` | Version **`3`** (169 Einträge, 165 KB) | Version **`2`** | 498 Objekte herunterkonvertiert |
| `war3map.w3b` | Version **`3`** (1 Eintrag, 586 B) | Version **`2`** | 3 Objekte herunterkonvertiert |
| `war3map.w3d` | Version **`3`** (21 Einträge, 3,5 KB) | Version **`2`** | 21 Objekte herunterkonvertiert |
| `war3map.w3h` | Version `2` (64 Einträge, 163 KB) | Version `2` | Unverändert kompatibel |
| `war3map.w3q` | Version `2` (81 Einträge, 1,36 MB) | Version `2` | Unverändert kompatibel |
| `war3map.doo` | Version `8`, Subver `11` (3.732 Bäume, 202 KB) | Klassisches Layout | 3.732 Records konvertiert |
| `war3map.wpm` | Magic `MP3W`, Version `0`, `384×384` (147 KB) | Unverändert | Passend zu `96×96` Terrain (×4) |
| `war3map.j` | Root-MPQ (`4.871.928` B, 210.131 Zeilen, 2.609 Funktionen, 9.893 Global-Zeilen) | `4.914.770` B | `sc_l129_*` Runtime-Engine + `SCRDY`-Bypass, `pjass 1.29` OK (`224.183` Zeilen) |
| `Units\AbilityData.slk` | `10,23 MB`, `B;X202;Y4489;D0`, CRLF | Unverändert | Achtung: `B;X/Y`-Reihenfolge (nicht `B;Y/X`) |
| `Units\CampaignAbilityFunc.txt` | `1,71 MB`, CRLF | Unverändert | Enthält 12 halb ausgefüllte `Buttonpos=,2`-Einträge (für 3.0 optional `--fix-30-buttonpos`) |
| `TableLayout.toc` / `.fdf` | `19 B` / `12.396 B`, CRLF | Vorhanden (Frame-UI in 1.29 stubbed) | Basis für die Custom-UI |

### Assets (Scan über MPQ)
- **Modelle (`.mdx`):** Im Original **720× v800** und **11× v1200** (Reforged-Format). Im Legacy-Build wurden **alle 11 v1200-Modelle auf v800 konvertiert** (`audit_mpq.py`: 939 geprüfte MDX, **0 > v800**):
  - `Draconid\Draconid_ArmorBuff_Target.mdx`, `Dwarf\Petrify.mdx`, `Hero_ThunderLizard.mdx`, `Satyr\CorruptedAncientProtector.mdx` (+ `_portrait`), `Satyr\CorruptedAncientofWar.mdx` (+ `_portrait`), `Satyr\CorruptedTreeofLife.mdx` (+ `_portrait`), `Satyr\Hero_Ilginot.mdx`, `Spells\BlindTarget.mdx`.
- **Texturen (`.blp` / `.dds`):** 1.071 `.blp` + **4× `.dds`** (`bar-active.dds`, `bar-bg.dds`, `bar-low.dds`, `bar-mid.dds`). Im Legacy-Build wurden **alle 4 DDS nach BLP konvertiert** (`0 DDS` verbleibend).
- **Audio (`.mp3`):** 99 Dateien (keine FLAC/OGG-Konvertierung nötig).
- **Bekannte Original-Hinweise aus `devos-map-doctor` (nicht blockierend):** 8 Modelle mit ungültigen internen Referenzen/NaNs, 20 BLP-Texturen mit Header/Mip-Warnung, 43 fehlende `DISBTN`-Icons, 17 fehlende Modellpfade in `war3map.w3u`.

---

## 3. Script-Architektur (`war3map.j`)

- **Herkunft:** Kompiliert aus **847 WurstScript-Paketen** (erkennbar an `"Could not initialize package <Name>."`), Name-Obfuskation aktiv (`YOm`, `hcT`, `f2`, `jFR`, …).
- **Umfang:** 210.131 Zeilen, 2.609 Funktionen (`0` Duplikate), 9.893 Zeilen `globals`.
- **Chat-Befehle (Auszug):** `-random`, `-duel`, `-duels`, `-duelshow`, `-duellog`, `-rank`, `-end`, `-rmk`, `-draw`, `-stats`, `-clear`, `-pos`, `-panel`, `-snon`, `-snoff`, `-shtest`, `-debug`, …
- **Externe/Ladder-Hooks:** `LadderHooks`, `LadderTimelineHooks`, `results.w3battle.net`, `Player(23) == "FLO"`.
- **Wichtige UI-/Pick-Pakete:** `AllPickRace`, `PickRace`, `PickRaceFrames`, `ThreeRacePick`, `TournamentMode`, `ShrineHud`, `ShrineScripts`, `RaceHistory`.

---

## 4. WC3 Legacy 1.29.2 / 1.30.4 Kompatibilitätsmatrix

Auswertung über `doctor/ref/natives_patch.json` (ohne Strings/Kommentare):

| Minimum-Patch | Unique Symbole | Vorkommen | Status in `legacy-129`-Build |
|---|---:|---:|---|
| `1.29.0` (`EVENT_PLAYER_MOUSE_*`) | 3 | 3 | **Nativ** in 1.29 & 1.30 |
| `1.29.2` (`Blz*` Unit/Ability/FX/Colors) | 59 | 285 | **Nativ** in 1.29.2 & 1.30.4 |
| `1.30.0` (`BlzGetUnitZ`, `BlzPlaySpecialEffect`, `ANIM_TYPE_*`) | 4 | 8 | **Emuliert/Stub** (nativ ab 1.30.0) |
| `1.31.0` (`framehandle`/`BlzFrame*`, `BlzGroup*`, `EVENT_PLAYER_UNIT_DAMAGED`/`DAMAGING`, `BlzSendSyncData`, `UNIT_RF_*`, `ABILITY_RLF_*`) | 119 | 2.887 | `BlzGroup*`/`BlzPauseUnitEx`/`BlzBit*` emuliert, Damage-Events über `dv_dmg_register`, **Frame-UI gestubbed** |
| `1.31.1` (`BlzGetTriggerFrameValue`) | 1 | 1 | Stub |
| `1.32.0` (`SetEnemyStartLocPrioCount`, `BlzCreateDestructableWithSkin`, `BlzSetUnitSkin`, `BlzStartUnitAbilityCooldown`, `BlzGetEventIsAttack`, `ORIGIN_FRAME_SIMPLE_UI_PARENT`) | 6 | 71 | Emuliert/Stub |
| `1.32.10` (`BlzFrameGetChild*`, `BlzGetAbilityId`) | 3 | 3 | Stub |

### Implementierte Legacy-1.29/1.30-Runtime-Engine (`scripts/legacy_129_patcher.py`)
1. **Eindeutige Handle-Konstanten:** Alle `46` generierten Handle-Konstanten werden ent-consted und in `sc_l129_Init()` mit eindeutigen `Location(0., 0.)`-Handles initialisiert (keine `0`-Kollisionen in `GetHandleId()`).
2. **`SCRDY`-Startup-Gate (gelöst):** `YOm` (Zeile `100340`: `BlzSendSyncData("SCRDY", "1:startup")`) wird strukturell gepatcht, sodass `hcT` sofort auf `true` gesetzt wird, sobald `Rs` bereit ist.
3. **Virtual Frame Engine + Native Dialog-/Chat-UI-Bridge (gelöst):** 39 Frame-/Runtime-Stubs wurden durch eine funktionale Virtual-Frame-Schicht ersetzt und synchron in `efd()` eingehängt. Spieler `0..3` bedienen Mode-Select, Race-Pick, Bans, Shrines & Golem Workshop über paginierte native WC3-`Dialog`-Fenster oder Chat-Befehle (`-ui`, `-menu`, `-1..-N`, `-legacy`).
4. **Leak-freier Damage-Engine-Bridge (DDS):** `dsA()` leitet `EVENT_PLAYER_UNIT_DAMAGING`/`DAMAGED` auf per-Unit `EVENT_UNIT_DAMAGED` (inkl. 90s Cleanup-Rebuild) um; `119` `UnitDamageTarget`-Stellen werden über `sc_l129_UnitDamageTarget` für `BlzGetEventIsAttack()` / `AttackType` / `DamageType` / `WeaponType` getrackt.
5. **Ability Cooldown Tracker:** `BlzStartUnitAbilityCooldown`, `BlzGetUnitAbilityCooldownRemaining` (`22` Stellen) und `BlzEndUnitAbilityCooldown` (`2` Stellen) sind über eine gemeinsame Timer-/Hashtable-Uhr verbunden.
6. **Field-/Regen-Emulation:** `0.5s`-Regen-Timer für HP/Mana-Regen-Boni, `UNIT_WEAPON_RF_ATTACK_RANGE`, `UNIT_IF_TARGETED_AS` (Structure-Bit `16`), `UNIT_RF_SCALING_VALUE` (`1.0`) und `ABILITY_RLF_*`-Defaults.
7. **Nächster Praxisschritt:** Ein echtes Testspiel in **WC3 1.29.2 / 1.30.4** zur Prüfung von Dialog-Beschriftungen, Balance-Details der Shims und Multiplayer-Desync-Freiheit.

---

## 5. Verifizierte Build-Ergebnisse

| Target | Datei (`map/publish/`) | Größe | CRC32 | SHA-1 | `pjass` | Audit |
|---|---|---:|---|---|---|---|
| `reforged` | `SurvivalChaosReborn_v1.59c_DEV_REFORGED.w3x` | `93.789.391` B | `47e5258b` | `81857163e911ad341dd188bff8451b88c7631add` | `3.0`: `226.182` Zeilen OK | PASS |
| `legacy-129` | `SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x` | `98.221.150` B | `f0c68e60` | `d318efa2b8f81d502df3d792d25b3280e12c1ddd` | `1.29`: `224.183` Zeilen OK | PASS (`939 MDX`, `0 > v800`, `0 DDS`) |

---

## 6. Voranalyse für den geplanten 5-Spieler-Umbau (noch nicht gestartet)

### Aktuelle 4-Spieler-Architektur (Stride of 4)
- **Force `Yellow`:** Slots `[0, 4, 8, 12]`
- **Force `Red`:** Slots `[1, 5, 9, 13]`
- **Force `Blue`:** Slots `[2, 6, 10, 14]`
- **Force `Green`:** Slots `[3, 7, 11, 15]`
- **Neutral/Extra:** Slots `16..23` (u. a. `Player(16..19)` als alliierte/Sicht-Hilfsspieler, `Player(23)` für `"FLO"`-Check & Dummy-Unit `$7564756d`)

### Machbarkeit von 5 Spielern
- **Spieler-Slots:** WC3 **1.29+, 1.30+ und Reforged** unterstützen nativ **24 Slots (`0..23`)**.
  - **Modell A (1:1 wie Original, Stride of 5):** 5 menschliche Spieler + 15 Lane-Bots = **20 Slots** (`0..19`). Slots `20..23` bleiben frei für Neutral/Dummy.
  - **Modell B (Schlank):** 5 menschliche Spieler + 5 oder 10 Bots.
- **Terrain-Geometrie:** Das aktuelle Terrain ist ein **96×96-Quadrat** (`97×97` Vertices, `92×92` spielbar) mit symmetrischen 4 Ecken. Ein fairer 5-Spieler-Umbau erfordert ein **eigenes Fünfeck-/Stern- oder erweitertes 128×128-/160×160-Layout** (Base-Positionen, Pfad-Waypoints, neutrale Gebäude/Shrines, Arena/Mitte).
- **Script-Hotspots (per `python3 scripts/jass_index.py players`):**
  - `exitwhen <var> ==/>= 4`: **26 Stellen** (u. a. `L33249`, `L33257`, `L154426`, `L154573`, `L208074`, `L208184`, `L208198`)
  - `<= 3`-Grenzen: **36 Stellen**
  - Literale `Player(0..3)`-Aufrufe: je `31..40`×; `Player(4..15)`: je `20..21`×
  - `config()`-Teams/Allianzen & `war3map.w3i`-Spieler-/Force-Tabellen
  - Arrays wie `f2[0..3]`, `jFR[0..3]`, `miT[0..3]`, `dTT[0..3]`, `NS[0..3]`, `RkT[0..3]`
