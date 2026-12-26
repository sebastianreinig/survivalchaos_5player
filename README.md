# Survival Chaos Reborn v1.59c — Inoffizielle Dev- & Test-Arbeitsumgebung

> **⚠️ INOFFIZIELL / NUR ZU TESTZWECKEN — KEINE LIZENZ**  
> Dieses Repository ist ein rein privates, inoffizielles Testprojekt für **Legacy-Kompatibilität (WC3 1.29.2 / 1.30.4)** und eine geplante **experimentelle 5-Spieler-Variante**.  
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
| **Build-Target `legacy-129`** | ✅ Spielbare Test-Map im Repo | [`map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x`](map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x) (`98.221.150` B, `CRC32 f0c68e60`, `SHA-1 d318efa2...`): `w3i v25`, `w3e v11`, `w3t/w3b/w3d v2`, **0 MDX > v800**, **0 DDS**, `SCRDY`-Bypass, **Virtual Frame → Dialog/Chat-UI-Bridge (`-ui`, `-1..-N`, `-legacy`)**, **DDS-Bridge**, **Cooldown-Tracker**, **Field-/Regen-Emulation**, `pjass 1.29` (`224.183` Zeilen) PASS |
| **In-Game-Feinschliff (1.29/1.30)** | ⏳ Testspiel empfohlen | Statisch & strukturell komplett; reales Testspiel in WC3 1.29.2 / 1.30.4 zur Prüfung der Dialog-Labels & Shims empfohlen |
| **5-Spieler-Umbau** | ⏳ Geplant | Vollständiger Plan & Design-Entscheidungen im Handover: [`handover/2026-12-26_5player_conversion_plan/TASK.md`](handover/2026-12-26_5player_conversion_plan/TASK.md) |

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

# 7. Beide Test-Maps bauen (outputs in map/publish/, gitignored)
python3 scripts/build_map.py --target both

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
│   └── MAP_ANALYSIS.md              # Vollständige technische Analyse & 5-Spieler-Voranalyse
├── handover/
│   ├── README.md                    # Protokoll für Zusammenarbeit (TASK.md -> REPORT.md)
│   └── 2026-12-26_5player_conversion_plan/
│       └── TASK.md                  # 5-Spieler-Umbauplan & Phase-0 Legacy-Abnahme
├── map/
│   ├── base/
│   │   └── SurvivalChaosReborn_v1.59c.w3x  # Unveränderte, schreibgeschützte Baseline-Map
│   ├── extract/                     # Extrahierte Kerndateien + MANIFEST.json (23 Dateien)
│   └── publish/                     # Legacy-Test-Map im Git tracked (*DEV_REFORGED*.w3x gitignored)
├── scripts/
│   ├── setup_tools.sh               # Provisioniert pjass + JASS-Header (1.29 & 3.0)
│   ├── extract_map.py               # Read-only StormLib-Extraktor & Hash-Prüfung
│   ├── analyze_map.py               # w3i (v25/v33), w3e (v11/v12), Patch- & Script-Analyse
│   ├── jass_index.py                # Schnelle FourCC-, Paket-, Funktions- & Player-Suche
│   ├── map_doctor_audit.py          # Read-only-Wrapper für devos-map-doctor
│   ├── validate_map.py              # 8-Gate-Validator inkl. CRLF, SYLK-Bounds & pjass
│   ├── audit_mpq.py                 # Post-Build-StormLib-Audit (reforged / legacy-129)
│   ├── legacy_129_patcher.py        # Legacy-1.29/1.30-Runtime-Engine (UI, DDS, Cooldowns, Fields, SCRDY)
│   └── build_map.py                 # Build-Pipeline (Reforged + Legacy 1.29/1.30)
├── tests/
│   └── test_map_pipeline.py         # Unittests für Extraktion, Parser, Runtime-Hooks & No-License-Regel
└── tools/
    └── jass/                        # JASS-Header (1.29/, 3.0/) und pjass-Binary (gitignored)
```
