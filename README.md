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
| **Build-Target `legacy-129`** | ✅ Spielbare Test-Map im Repo | [`map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x`](map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x) (`99.398.783` B, `CRC32 40e29d89`, `SHA-1 d9b7992a...`): `w3i v25`, `w3e v11`, `w3t/w3b/w3d v2`, **0 MDX > v800**, **0 DDS**, **`w3u` <= 985 B**, **`AbilityData.slk` 95 Sp.**, `1.30.4`-Kollisionsfix, `SCRDY`-Bypass, `pjass 1.29` + **`1.30`** PASS |
| **In-Game-Feinschliff (1.29/1.30)** | ⏳ Testspiel empfohlen | Statisch & strukturell komplett; reales Testspiel in WC3 1.29.2 / 1.30.4 zur Prüfung der Dialog-Labels & Shims empfohlen |
| **6-Spieler-Hexagon (`reforged`)** | ✅ Neu aufgebaut & statisch geprüft (Rework `2026-12-27`) | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x` (`95.141.480` B, `CRC32 8223926b`): Basen in der Mitte der 6 Hexagon-Kanten, Lane-Ring + 6 Speichen, Router mit Kürzeste-Wege-Tabellen, 6 Schreine, 12 Bonusgebäude, 2.496 Bäume, `pjass 3.0` & Audit PASS — Details: [`docs/HEX6P_DESIGN.md`](docs/HEX6P_DESIGN.md) |
| **6-Spieler-Hexagon (`legacy-129`)** | ✅ Neu aufgebaut & statisch geprüft (Rework `2026-12-27`) | `map/publish/SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x` (`101.185.659` B, `CRC32 e84abf5f`): `w3i fmt=25`, `w3e v11`, Classic-`doo`, `sc_l129_*` (`player_count=6`), `pjass 1.29` + `1.30` & Audit PASS |
| **6P Live-Testspiel (WC3)** | ⏳ Ausstehend | Checkliste: [`handover/2026-12-27_6player_rework_playtest/TASK.md`](handover/2026-12-27_6player_rework_playtest/TASK.md) |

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
│   ├── HEX6P_DESIGN.md              # 6P-Design, Fehlerursachen des ersten Builds, Umsetzung
│   ├── hex_6p_layout.json           # 6P-Hexagon-Geometriedaten (aus hex6p_geometry.py)
│   ├── hex_6p_preview.png           # Übersicht: Terrain, Pathing, Bäume, Wegpunkte, Gebäude
│   ├── hex_6p_minimap.tga           # Generierte 256x256 Minimap
│   ├── hex_6p_jass_audit.json       # JASS-Hotspot-Audit
│   ├── hex_6p_jass_patch_report.json# Bericht aller 6P-Patches (convert_6p_jass.py)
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
│   ├── hex6p_geometry.py            # 6P-Geometrie (Single Source of Truth)
│   ├── hex6p_jass_lib.py            # 6P-JASS-Laufzeit (Router, Regionen, Hilfsfunktionen)
│   ├── hex6p_patch.py               # Zählgeprüfte Patch-Helfer für den Konverter
│   ├── data/hex6p_line_edits.json   # Verifizierte 4P->6P-Zeilenänderungen
│   ├── generate_hex_layout.py       # 6P-Terrain (w3e v11/v12, wpm, shd, doo, Vorschau)
│   ├── build_hex_w3i.py             # 6P-Hexagon war3map.w3i (fmt 33 + fmt 25)
│   ├── build_hex_minimap.py         # 6P-Hexagon Minimap (TGA + BLP1)
│   ├── convert_6p_jass.py           # 4P->6P JASS-Konverter
│   ├── hex_6p_jass_report.py        # Audit-Generator für 6P-Hotspots
│   ├── inventory_hex_routing.py     # Inventar der Routing-Funktionen
│   └── build_map.py                 # Build-Pipeline (4P + 6P Hexagon, Reforged + Legacy)
├── tests/
│   └── test_map_pipeline.py         # 12 Unittests (4P + 6P, Audits, pjass, Routing, No-License)
└── tools/
    └── jass/                        # JASS-Header (1.29/, 3.0/) und pjass-Binary (gitignored)
```
