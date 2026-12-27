# Survival Chaos Reborn v1.59c — Inoffizielle Dev- & Test-Arbeitsumgebung

> **⚠️ INOFFIZIELL / NUR ZU TESTZWECKEN — KEINE LIZENZ**  
> Dieses Repository ist ein rein privates, inoffizielles Testprojekt für **Legacy-Kompatibilität (WC3 1.29.2 / 1.30.4)** und eine **experimentelle 6-Spieler-Hexagon-Variante** (der frühere 5-Spieler-Plan wurde zugunsten der symmetrischen 6-Ecken-Hexagon-Geometrie verworfen).  
> Es wird bewusst **keine `LICENSE`-Datei** bereitgestellt, und es besteht keine offizielle Verbindung zu den Entwicklern der Map.

---

## Attribution / Quelle

> „Survival Chaos Reborn wird von **Stvel** entwickelt. Diese Website verfolgt jedes Survival Chaos Reborn-Spiel, das im Ladder-Modus gehostet wird.“  
> — [https://w3battle.net/map](https://w3battle.net/map)

- **Entwickler:** **Stvel** (`Stvel#2381`)
- **Offizielle Website & Ladder:** [https://w3battle.net/map](https://w3battle.net/map)
- **Offizieller Discord:** [https://discord.gg/y9JuVjhJZA](https://discord.gg/y9JuVjhJZA)
- **Historische Basis:** *Survival Chaos OZ* von *Sur5al*

---

## Aktueller Status

| Bereich | Status | Details |
|---|---|---|
| **Basis-Map (`v1.59c`)** | ✅ Unverändert gesichert | `map/base/SurvivalChaosReborn_v1.59c.w3x` (`93.789.391` B, `CRC32 47e5258b`) — Repo-Root frei von `.w3x` |
| **Analyse & Extraktion** | ✅ Fertig | 23 Kerndateien in `map/extract/` + [`docs/MAP_ANALYSIS.md`](docs/MAP_ANALYSIS.md) |
| **Build-Target `reforged`** | ✅ Verifiziert | `map/publish/SurvivalChaosReborn_v1.59c_DEV_REFORGED.w3x`, `pjass 3.0` (`226.182` Zeilen) & MPQ-Audit PASS |
| **Build-Target `legacy-129`** | ✅ Spielbare Test-Map im Repo | [`map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x`](map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x) (`98.222.026` B, `CRC32 c4663fb2`, `SHA-1 ae1b8fb2...`): `w3i v25`, `w3e v11`, `w3t/w3b/w3d v2`, **0 MDX > v800**, **0 DDS**, `1.30.4`-Kollisionsfix (`ANIM_TYPE_*` / `BlzGetUnitZ` / `BlzPlaySpecialEffect` / `ConvertAnimType` entfernt/umgeleitet), `SCRDY`-Bypass, **Virtual Frame → Dialog/Chat-UI-Bridge**, **DDS-Bridge**, **Cooldown-Tracker**, `pjass 1.29` (`224.183` Z.) + **`pjass 1.30` (`224.265` Z.)** PASS |
| **In-Game-Feinschliff (1.29/1.30)** | ⏳ Testspiel empfohlen | Statisch & strukturell komplett; reales Testspiel in WC3 1.29.2 / 1.30.4 zur Prüfung der Dialog-Labels & Shims empfohlen |
| **6-Spieler-Hexagon (`reforged`)** | ✅ Gebaut & statisch geprüft | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` (`95.045.037` B, `CRC32 1ec3f499`, `SHA-1 3ee250b2...`): `160×160` Flat-Top-Hexagon, `w3i fmt=33`, `24` Spieler / `6` Forces, `w3e v12` (`161×161`), `68` JASS-Patches, `pjass 3.0` (`225.684` Z.) & Audit PASS |
| **6-Spieler-Hexagon (`legacy-129`)** | ✅ Gebaut & statisch geprüft | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` (`99.416.598` B, `CRC32 d3855aca`, `SHA-1 c7253059...`): `w3i fmt=25`, `24` Spieler / `6` Forces, `w3e v11` (`161×161`), `0 MDX > v800`, `0 DDS`, `1.30.4`-Kollisionsfix, `sc_l129_*` (`player_count=6`), `pjass 1.29` (`223.685` Z.) + **`pjass 1.30` (`223.767` Z.)** & Audit PASS |
| **6P Live-Testspiel (WC3)** | ⏳ Ausstehend | Checkliste & Follow-up-Hinweise in [`handover/2026-12-26_6player_hexagon_plan/REPORT.md`](handover/2026-12-26_6player_hexagon_plan/REPORT.md) (älterer 5P-Plan: [`handover/2026-12-26_5player_conversion_plan/TASK.md`](handover/2026-12-26_5player_conversion_plan/TASK.md)) |

Eine vollständige technische Auswertung (Binärformate, Patch-Native-Matrix, WurstScript-Pakete und 5-Spieler-Hotspots) findest du in **[`docs/MAP_ANALYSIS.md`](docs/MAP_ANALYSIS.md)**. Änderungen und Build-Hashes werden in **[`CHANGELOG.md`](CHANGELOG.md)** geführt; Zusammenarbeit & Aufgabenpakete laufen über **[`handover/`](handover/README.md)**. Die verbindlichen Arbeitsregeln stehen in **[`AGENTS.md`](AGENTS.md)**.

---

## Schnellstart

### Voraussetzungen (macOS)
- **Python 3.10+**
- **StormLib:** `brew install stormlib` (`/opt/homebrew/lib/libStorm.dylib`)
- Optional **`bison`** (falls `pjass` lokal neu gebaut wird)
- **`devos-map-doctor`** (wird für den `legacy-129`-Downport & `mpqadd`-Fallback genutzt; entweder lokal via `--with-doctor` installieren oder automatisch aus `../hellhalt_map_dev/tools/devos-map-doctor` bzw. `MAP_DOCTOR_DIR` verwenden)

### Befehle

```bash
# 1. Tools & JASS-Header (1.29 und 3.0) einrichten
bash scripts/setup_tools.sh

# 2. Kerndateien extrahieren oder Integrität prüfen
python3 scripts/extract_map.py
python3 scripts/extract_map.py --verify

# 3. Map analysieren (MD oder JSON)
python3 scripts/analyze_map.py
python3 scripts/analyze_map.py --json

# 4. Schnelle JASS-Suche (FourCC <-> Hex <-> Int, Funktionen, Pakete, 4-Spieler-Hotspots)
python3 scripts/jass_index.py summary
python3 scripts/jass_index.py fourcc '$7564756d'
python3 scripts/jass_index.py package Race
python3 scripts/jass_index.py players

# 5. Read-only DevosMapDoctor-Check
python3 scripts/map_doctor_audit.py check

# 6. Automatisierte 8-Gate-Validierung (inkl. pjass 3.0)
python3 scripts/validate_map.py

# 7. Test-Maps bauen (Outputs in map/publish/)
python3 scripts/build_map.py --target both          # 4P Reforged + Legacy 1.29/1.30
python3 scripts/build_map.py --target hex6p-reforged
python3 scripts/build_map.py --target hex6p-legacy-129
python3 scripts/build_map.py --target hex6p-both    # 6P Hexagon Reforged + Legacy 1.29/1.30

# 8. MPQ-Integrität nach dem Build prüfen
python3 scripts/audit_mpq.py --target reforged
python3 scripts/audit_mpq.py --target legacy-129

# 9. Automatisierte Test-Suite ausführen
python3 -m unittest discover -s tests -v
```

---

## Projektstruktur

```text
survivalchaos_5player/
├── AGENTS.md                        # Regeln für Entwicklung, Isolation, Changelog & Handover
├── CHANGELOG.md                     # Änderungs- & Build-Hash-Log gegenüber Baseline v1.59c
├── README.md                        # Diese Übersicht
├── docs/
│   ├── MAP_ANALYSIS.md              # Vollständige technische Analyse & Voranalyse
│   ├── hex_6p_layout.json           # 6P-Hexagon-Geometriedaten (160x160)
│   ├── hex_6p_preview.svg           # Vektor-Vorschau des Hexagons
│   ├── hex_6p_minimap.tga           # Generierte 256x256 Minimap
│   ├── hex_6p_jass_audit.json       # JASS-Hotspot-Audit
│   ├── hex_6p_jass_patch_report.json# Bericht der 68 strukturellen 6P-Patches
│   └── hex_6p_routing_inventory.json# Klassifikation der 91 Routing-Funktionen
├── handover/
│   ├── README.md                    # Protokoll für Zusammenarbeit (TASK.md -> REPORT.md)
│   ├── 2026-12-26_5player_conversion_plan/
│   │   └── TASK.md                  # Historischer 5-Spieler-Plan (OBSOLETE)
│   └── 2026-12-26_6player_hexagon_plan/
│       ├── TASK.md                  # 6-Spieler-Hexagon-Umbauplan
│       └── REPORT.md                # Build-Report, Hashes & WC3-Playtest-Checkliste
├── map/
│   ├── base/
│   │   └── SurvivalChaosReborn_v1.59c.w3x  # Unveränderte, schreibgeschützte Baseline-Map
│   ├── extract/                     # Extrahierte Kerndateien + MANIFEST.json (23 Dateien)
│   └── publish/                     # Gebaute Test-Maps (4P Legacy im Git tracked)
├── scripts/
│   ├── setup_tools.sh               # Provisioniert pjass + JASS-Header (1.29 & 3.0)
│   ├── extract_map.py               # Read-only StormLib-Extraktor & Hash-Prüfung
│   ├── analyze_map.py               # w3i (v25/v33), w3e (v11/v12), Patch- & Script-Analyse
│   ├── jass_index.py                # Schnelle FourCC-, Paket-, Funktions- & Player-Suche
│   ├── map_doctor_audit.py          # Read-only-Wrapper für devos-map-doctor
│   ├── validate_map.py              # 8-Gate-Validator inkl. CRLF, SYLK-Bounds & pjass
│   ├── audit_mpq.py                 # Post-Build-StormLib-Audit (reforged / legacy-129)
│   ├── legacy_129_patcher.py        # Legacy-1.29/1.30-Runtime-Engine (player_count=4|6)
│   ├── generate_hex_layout.py       # 6P-Hexagon-Terrain (w3e v11/v12, wpm, shd, SVG, JSON)
│   ├── build_hex_w3i.py             # 6P-Hexagon war3map.w3i (fmt 33 + fmt 25)
│   ├── build_hex_minimap.py         # 6P-Hexagon Minimap (TGA + BLP1)
│   ├── build_hex_doo.py             # Sauberes leeres 6P war3map.doo (24 B)
│   ├── convert_6p_jass.py           # Struktureller 4P->6P JASS-Konverter (68 Patches)
│   ├── hex_6p_jass_report.py        # Audit-Generator für 6P-Hotspots
│   ├── inventory_hex_routing.py     # Inventar der Routing-Funktionen
│   └── build_map.py                 # Build-Pipeline (4P + 6P Hexagon, Reforged + Legacy)
├── tests/
│   └── test_map_pipeline.py         # 10 Unittests (4P + 6P, Audits, pjass, No-License)
└── tools/
    └── jass/                        # JASS-Header (1.29/, 3.0/) und pjass-Binary (gitignored)
```
