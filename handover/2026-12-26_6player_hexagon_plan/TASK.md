# Handover TASK — 6-Spieler-Hexagon-Umbauplan (Survival Chaos Reborn v1.59c)

- **Status:** `OBSOLETE` *(ersetzt durch den Rework 2026-12-27, siehe [`../../docs/HEX6P_DESIGN.md`](../../docs/HEX6P_DESIGN.md) und [`../2026-12-27_6player_rework_playtest/TASK.md`](../2026-12-27_6player_rework_playtest/TASK.md))*
- **Erstellt:** `2026-12-26`
- **Zielversionen:** Warcraft III **Reforged** **und** **Legacy 1.29.2 / 1.30.4** *(festgelegt)*
- **Repo:** `survivalchaos_5player` (inoffiziell / nur zu Testzwecken, **keine `LICENSE`**, Credit: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA))
- **Grundlage:** User-Spezifikation (Hexagon-Map, 6 Ecken-Basen, je 3 Lanes: 2 Nachbar-Ecken + 1 Gegenüber durch die Mitte) sowie verifizierte Analyse von [`map/extract/war3map.j`](../../map/extract/war3map.j)

> **Abgrenzung zum älteren 5-Spieler-Plan:** [`../2026-12-26_5player_conversion_plan/TASK.md`](../2026-12-26_5player_conversion_plan/TASK.md) bleibt als Historie/Phase-0-Checkliste erhalten. Dieses Paket beschreibt den konkreten **6-Spieler-Hexagon-Umbau**.

---

## 1. Verbindliche Geometrie-Vorgabe (User-Spezifikation)

- **Map-Form:** Reguläres **Hexagon** (eingeschnitten in ein rechteckiges WC3-Terrain-Raster über unpassierbares Pathing / Klippen / schwarze Maske).
- **Spieler-Basen:** **6 Basen** exakt in den **6 Ecken** des Hexagons (`60°` Abstand um das Zentrum `(0, 0)`).
- **3 Lanes pro Basis (identisch zur Grundidee von Survival Chaos):**
  1. **Linke Rand-Lane:** entlang der Hexagon-Kante zum Nachbarn `(p + 1) mod 6`
  2. **Mittel-Lane (Diagonale/Speiche):** geradeaus durch die **zentrale Arena `(0, 0)`** zum direkt gegenüberliegenden Spieler `(p + 3) mod 6`
  3. **Rechte Rand-Lane:** entlang der Hexagon-Kante zum Nachbarn `(p - 1) mod 6`
- **Zentrum:** Alle **6 diagonalen Speichen** treffen sich symmetrisch in der **Hexagon-Mitte `(0, 0)`**.

### Geometrischer Vorteil gegenüber dem 4-Spieler-Quadrat
In einem regulären Hexagon gilt **Seitenlänge = Umkreisradius ($R$)**:
- Abstand einer Basis zu **beiden Nachbarn** = **$R$**
- Abstand einer Basis zur **Mitte `(0, 0)`** = **$R$**
- Abstand einer Basis zum **gegenüberliegenden Spieler** = **$2R$**
- Alle 6 Außen-Lanes sind **gerade** (kein `90°`-Knick wie an den Ecken `B8T`/`jI`/`fL`/`cW` der 4-Spieler-Map!).

---

## 2. Vorgeschlagene Koordinaten (Flat-Top Hexagon auf `160×160`)

- **Terrain-Raster:** `160×160` Zellen (`161×161` Vertices, `20.480 × 20.480` World Units, `[-10.240, +10.240]`)
  - *Alternative kompakt:* `128×128` (`16.384 × 16.384`, `[-8.192, +8.192]`) — dann weniger Kamerarand an den Ecken.
- **Hexagon-Außenwand:** $R_{\text{hex}} = 7.168$ (`56` Tiles) → Randabstand Ost/West `3.072` (`24` Tiles), Nord/Süd `4.032` (`31,5` Tiles).
- **Basis-Zentren:** $R_{\text{base}} = 5.888$ (`46` Tiles) → `1.280` (`10` Tiles) Tiefe hinter jedem Basiszentrum für Fortress, Shrines, Türme & Spawns.
- **Zentrale Arena:** Hexagon/Kreis um `(0, 0)` mit Radius `~1.024–1.280` (`8–10` Tiles).
- **Alle Werte auf das 32-Unit-WC3-Raster ausgerichtet** (Symmetrieabweichung < 0,2 %):

| Spieler | Ecke | Winkel | Außen-Ecke `(x, y)` | Basis-Zentrum `(x, y)` | Nachbar Links | Gegenüber (Mitte) | Nachbar Rechts |
|---:|---|---:|---|---|---|---|---|
| `0` | Ost (Right) | `0°` | `(7168, 0)` | `(5888, 0)` | `1` (NO) | `3` (West) | `5` (SO) |
| `1` | Nordost (NE) | `60°` | `(3584, 6208)` | `(2944, 5088)` | `2` (NW) | `4` (SW) | `0` (Ost) |
| `2` | Nordwest (NW) | `120°` | `(-3584, 6208)` | `(-2944, 5088)` | `3` (West) | `5` (SO) | `1` (NO) |
| `3` | West (Left) | `180°` | `(-7168, 0)` | `(-5888, 0)` | `4` (SW) | `0` (Ost) | `2` (NW) |
| `4` | Südwest (SW) | `240°` | `(-3584, -6208)` | `(-2944, -5088)` | `5` (SO) | `1` (NO) | `3` (West) |
| `5` | Südost (SE) | `300°` | `(3584, -6208)` | `(2944, -5088)` | `0` (Ost) | `2` (NW) | `4` (SW) |

> **Lane-Längen (Basis-Zentrum zu Ziel):**  
> - Nachbar-Lane (gerade Kante): `~5.888` Units (`46` Tiles)  
> - Speiche bis Mitte `(0, 0)`: `~5.888` Units (`46` Tiles)  
> - Gegenüberliegender Spieler (durch Mitte): `~11.776` Units (`92` Tiles)  
> *(Vergleich Original 4-Spieler-Map: Basis → Mitte `~4.960`, Basis → Nachbar über `90°`-Ecke `~9.920`.)*

```text
                V2 (NW) ───────────── V1 (NE)
               /   \                     /   \
              /     \                   /     \
             /       \                 /       \
        V3 (West) ─────── [Arena] ─────── V0 (Ost)
             \       /                 \       /
              \     /                   \     /
               \   /                     \   /
                V4 (SW) ───────────── V5 (SO)
```

---

## 3. Festgelegte Architekturentscheidungen (`2026-12-26`)

- **D1 — Slots (`24/24`, Stride of 6):** **6 Human (`0..5`) + 18 Lane-Bots** (`Left`: `6..11`, `Center`: `12..17`, `Right`: `18..23`). **0 freie Observer-Slots** im vollen 6er-Spiel.
  - **Pflicht-Refactoring `Player(16..23)`:**
    - `BsR` (`L200123`, ~100+ Referenzen — neutraler Event-/Mid-Boss-Gegner `$484d3064`, `$68303149`, Techs `$52303933..$52303936`) → **`Player(PLAYER_NEUTRAL_EXTRA)` (`26`)** *(feindliche Allianz zu `0..23` setzen; kein Creep-Leash wie `NEUTRAL_AGGRESSIVE` — in WC3 live gegenprüfen!)*
    - `Edm` (`L77074`), `c3A` (`L145617`), Dummy `QeT` (`$7564756d`, `L210126`) → **`Player(PLAYER_NEUTRAL_PASSIVE)` (`27`)**
    - `FogModifier` (`L75977–75980`) → `Player(0..5)` oder entfernen
    - `"FLO"`-Check (`L76367`, `L208036`) → `false`
- **D2 — Zielversionen:** **Beide** (`Reforged` mit `w3e v12` + `Legacy 1.29.2 / 1.30.4` mit `w3e v11`).
  - `scripts/legacy_129_patcher.py` hat genau **6** Stellen mit `0..3` (`L297`, `L396`, `L413`, `L428`, `L480`, `L670`), die für den 6-Spieler-Legacy-Build auf `0..5` erweitert werden.
- **D3 — Geometrie:** **`160×160` Flat-Top-Hexagon** (`R_hex=7168`, `R_base=5888`, `R_arena=1152`).
- **Bereits erstellt & mit Python 3.15.3 ausgeführt/verifiziert (`map/base/` unverändert):**
  - [`scripts/generate_hex_layout.py`](../../scripts/generate_hex_layout.py) → `war3map.w3e` (`v12` 8 B/V & `v11` 7 B/V, Symmetrie-Delta `9,66` U = `0,16 %`), `war3map.wpm` (`640×640`), `war3map.shd` (`640×640`), `docs/hex_6p_layout.json`, `docs/hex_6p_preview.svg`.
  - [`scripts/build_hex_w3i.py`](../../scripts/build_hex_w3i.py) → `war3map.w3i` (`fmt=33` `1.614` B & `fmt=25` `1.382` B, `24` Spieler, `6` Forces `[p, p+6, p+12, p+18]`, `156×156` Playable).
  - [`scripts/build_hex_minimap.py`](../../scripts/build_hex_minimap.py) → `war3mapPreview.tga` (`256×256`, `196.626` B) & `docs/hex_6p_minimap.tga`.
  - [`scripts/hex_6p_jass_report.py`](../../scripts/hex_6p_jass_report.py) → `docs/hex_6p_jass_audit.json`.
  - [`scripts/convert_6p_jass.py`](../../scripts/convert_6p_jass.py) → `map/work/hex6p_reforged/war3map.j` (**35 strukturelle Patches** inkl. `SCPlayer`-Shuffle `sc_h6_pool[0..5]`, datengetriebenem 6P-`Srs()`, `sc_h6_SyncBaseRects()` & `sc_h6_InitLaneTriggers()`, `210.004` Z., `2.617` Fkt., `loop=1272/1272`, `if=19204/19204`, `0` Duplikate, `ok=True`) & `docs/hex_6p_jass_patch_report.json`.
  - [`scripts/inventory_hex_routing.py`](../../scripts/inventory_hex_routing.py) → `docs/hex_6p_routing_inventory.json` (`61` `HgT[]`-Rects, **`91`** Routing-Funktionen klassifiziert: `LYs`, `Srs`, `14` attack-move, `73` enter-trigger, `1` corner logic, `main`).
  - [`scripts/legacy_129_patcher.py`](../../scripts/legacy_129_patcher.py) → parametrisiert mit `player_count=4|6` (Standard `4` unverändert; alle `6` Grenzen via `__SC_MAX_PID__` verifiziert).

---

## 4. Verifizierte Code-Hotspots in `map/extract/war3map.j`

- **Spieler-Start / `config()` (`L207008–L207350`):** `SetPlayers(16)` / `SetTeams(16)` → anpassen auf 6 Forces (`12` oder `24` Slots).
- **Position-Globals (`L76453–L76472`, `L200129–L200132`, `L52164–L52170`):** aktuell 4 Spieler (`mU`, `IRT`, `N1T`, `c8T`, `"Top/Right/Bottom/Left Player"`) → auf **6 Spieler** / Array `0..5` umbauen.
- **`SCPlayer` & Bot-Zuordnung:**
  - `JeR[aYs]`, `IgR[aYs]`, `hiR[aYs]`, `doR[aYs]` (`L76356–L76359`, `L76432–L76435`)
  - `b3A()` (`L209840–L209866`): `ModuloInteger(y3A, 4)`, `GVR[]`, `ZUR[]`, `DvR[]`, `HtR[]`, `NSR[]`
  - **Nur 18 case-sensitive Referenzen** auf `DvR`/`HtR`/`NSR`/`IgR`/`hiR`/`doR` im gesamten Script (`L11619–L11627`, `L76356–L76359`, `L76432–L76435`, `L173016–L173050`, `L209861–L209863`)!
- **Allianz-Initialisierung (`L75955–L75980`):** 4-Spieler-Loop + `FogModifier` für `Player(16..19)` → auf 6 Spieler + Option D1 anpassen.
- **Geometrie- & Lane-Rects (`L202660–L202740`, `HgT[1..61]` bei `L75767–L75827`):**
  - Aktuell: `12` Spawn-Rects (`4 × 3`), `36` Waypoint-Rects (`4 × 9`), `4` Eck-Umlenk-Rects (entfallen im Hexagon!), `4` Base-Rects, `1` Center-Arena (`gaT`).
  - Neu im Hexagon: **`18` Spawn-Rects (`6 × 3`)**, **`54` Waypoint-Rects (`6 × 3 × 3`)** (oder parametrisiert per Koordinate), **`6` Base-Rects**, **`1` hexagonale Center-Arena**.
- **Kameragrenzen (`L201931`):** `SetCameraBounds(-5888..+5888)` → anpassen an `160×160`-Hexagon-Grenzen.
- **Hilfsspieler `Player(16..23)`:** `L75977–75980`, `L76367`, `L77074`, `L145617`, `L191325–191332`, `L200123`, `L208036`, `L209851–209858`, `L210126`.
- **UI / Race-Pick / Multiboard:** `CreateMultiboard`, `TableLayout`, `AllPickRace`, `ThreeRacePick` (prüfen, ob genug Rassen für `6 × 3 = 18` eindeutige Angebote vorhanden sind!).

---

## 5. Lokale Toolchain-Voraussetzung (dieser Windows-PC)

Aktuell sind in dieser Umgebung **nicht** installiert:
- **Python 3.10+** (aktuell nur WindowsApps-Stub)
- **StormLib** (`StormLib.dll` / `libStorm`)
- **`pjass.exe`** (`tools/jass/` enthält aktuell nur die Header `1.29/` & `3.0/`)
- **`devos-map-doctor`** (nur für `legacy-129`-Downport & `mpqadd`-Fallback nötig)

Sobald Python 3.10+ (plus StormLib/`pjass`) verfügbar ist, lassen sich der **Hexagon-Terrain-Generator** (`war3map.w3e`, `wpm`, `shd`, `doo`, `war3mapMap.blp`), die JASS-Transformationen und die Dual-Target-Builds vollständig automatisiert ausführen und prüfen.

---

## 6. Nächste Schritte (nach Klärung D1–D2)

1. **Hexagon-Geometrie-Generator (`scripts/generate_hex_layout.py`):** Erzeugt alle 6 Basen, 18 Spawns, 54 Waypoints, Arena, Minimap und Binär-Terrain (`w3e`, `wpm`, `shd`) exakt symmetrisch.
2. **JASS-Konvertierung (`scripts/convert_6p_hex.py`):** Strukturell (ohne blindes Suchen/Ersetzen) `config()`, `SCPlayer`, `b3A()`, Allianzen, `HgT[]`, Spawn-/Routing-Tabellen, Scoreboard und `Player(16..23)`-Handling auf 6 Spieler umstellen.
3. **Optional Legacy 1.29/1.30:** `legacy_129_patcher.py` auf `0..5` erweitern.
4. **Validierung & Playtest:** `validate_map.py`, `pjass`, `audit_mpq.py`, Testspiel mit 6 Spielern/Bots.
