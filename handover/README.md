# Handover & Zusammenarbeit (`handover/`)

Dieser Ordner koordiniert Arbeitspakete asynchron zwischen **Mitentwicklern, Testern, verschiedenen Rechnern und AI-Agenten**.

| Rolle | Typische Aufgaben |
|---|---|
| **Map-Dev / JASS & Build** | Änderungen an `map/extract/`, `scripts/`, `legacy_129_patcher.py`, Builds via `build_map.py`, Tests & `pjass` |
| **WC3 1.29/1.30 Live-Tester** | In-Game-Tests von `map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x`, Bug-/Desync-/UI-Protokolle |
| **Terrain / World Editor** | 5-Basen-Geometrie (`war3map.w3e`, `wpm`, `shd`, `doo`, Minimap) & Koordinatenlisten |
| **Reviewer / Agent** | Code-/Architektur-Reviews, Abstimmung offener Design-Entscheidungen, Doku- & Test-Checks |

---

## Verbindliche Regeln
1. **Austausch nur über Git** (`git pull` / `git push`). **Niemals Secrets, Tokens, Passwörter oder Zugangsdaten** hier ablegen.
2. **Keine `LICENSE`-Datei** erstellen. Alle Pakete behalten den Hinweis auf den inoffiziellen Testcharakter und die Attribution an **Stvel** ([w3battle.net/map](https://w3battle.net/map)).
3. **`map/base/SurvivalChaosReborn_v1.59c.w3x` bleibt unangetastet.** Task-Pakete gehören ausschließlich in `handover/<YYYY-MM-DD>_<slug>/` (nicht in `map/`).
4. **Sobald Code, Assets oder Builds geändert werden:** [`CHANGELOG.md`](../CHANGELOG.md) aktualisieren und `python3 scripts/validate_map.py` sowie `python3 -m unittest discover -s tests -v` ausführen.

---

## Protokoll (4 Schritte)
1. **Auftrag anlegen:** Sender erstellt `handover/<YYYY-MM-DD>_<slug>/TASK.md` als in sich geschlossene Aufgabenstellung (Kontext, Entscheidungen, Akzeptanzkriterien, `REPORT.md`-Template) und trägt sie unten im Index ein.
2. **Bearbeiten:** Empfänger führt `git pull` aus, bearbeitet `TASK.md` (z. B. mit Prompt *„Führe handover/<ordner>/TASK.md aus“*).
3. **Antwort dokumentieren:** Empfänger legt `REPORT.md` im selben Ordner an, aktualisiert `Status:` in `TASK.md` und im Index unten (`OPEN` → `IN PROGRESS` → `DONE` / `BLOCKED` / `OBSOLETE`).
4. **Nachverfolgen:** Sender zieht die Änderungen (`git pull`) und liest `REPORT.md`. Abgeschlossene Ordner bleiben als Historie erhalten; Folgeaufgaben erhalten einen neuen Ordner.

## Status-Werte
- `OPEN` — bereit zur Abstimmung oder Bearbeitung
- `IN PROGRESS` — aktuell in Arbeit
- `DONE` — abgeschlossen (`REPORT.md` vorhanden)
- `BLOCKED` — blockiert (Grund in `REPORT.md`)
- `OBSOLETE` — durch ein neueres Paket ersetzt

---

## Aktive Aufgaben
- `[OPEN]` [`2026-12-28_6player_playtest_round14/TASK.md`](2026-12-28_6player_playtest_round14/TASK.md) — **Testspiel Runde 14 (Legacy)**: 12 Slots, ein Bot pro Team, Build `[6P Hex T15]`.
- `[DONE]` [`2026-12-28_6player_playtest_round13/TASK.md`](2026-12-28_6player_playtest_round13/TASK.md) — Testspiel Runde 13, [`REPORT.md`](2026-12-28_6player_playtest_round13/REPORT.md).
- `[DONE]` [`2026-12-28_6player_playtest_round12/TASK.md`](2026-12-28_6player_playtest_round12/TASK.md) — Testspiel Runde 12, [`REPORT.md`](2026-12-28_6player_playtest_round12/REPORT.md).
- `[DONE]` [`2026-12-28_6player_playtest_round11/TASK.md`](2026-12-28_6player_playtest_round11/TASK.md) — Testspiel Runde 11, [`REPORT.md`](2026-12-28_6player_playtest_round11/REPORT.md).
- `[DONE]` [`2026-12-28_6player_playtest_round10/TASK.md`](2026-12-28_6player_playtest_round10/TASK.md) — Testspiel Runde 10, [`REPORT.md`](2026-12-28_6player_playtest_round10/REPORT.md).
- `[DONE]` [`2026-12-28_6player_playtest_round9/TASK.md`](2026-12-28_6player_playtest_round9/TASK.md) — Testspiel Runde 9, [`REPORT.md`](2026-12-28_6player_playtest_round9/REPORT.md).
- `[DONE]` [`2026-12-28_6player_playtest_round8/TASK.md`](2026-12-28_6player_playtest_round8/TASK.md) — Testspiel Runde 8, [`REPORT.md`](2026-12-28_6player_playtest_round8/REPORT.md).
- `[DONE]` [`2026-12-28_6player_playtest_round7/TASK.md`](2026-12-28_6player_playtest_round7/TASK.md) — Testspiel Runde 7, [`REPORT.md`](2026-12-28_6player_playtest_round7/REPORT.md).
- `[DONE]` [`2026-12-27_6player_playtest_round6/TASK.md`](2026-12-27_6player_playtest_round6/TASK.md) — Testspiel Runde 6, [`REPORT.md`](2026-12-27_6player_playtest_round6/REPORT.md).

## Abgeschlossene / Ersetzte Aufgaben
- `[DONE]` [`2026-12-27_6player_playtest_round5/TASK.md`](2026-12-27_6player_playtest_round5/TASK.md) — Testspiel Runde 5 + Deep Review, [`REPORT.md`](2026-12-27_6player_playtest_round5/REPORT.md), [`REVIEW.md`](2026-12-27_6player_playtest_round5/REVIEW.md).
- `[DONE]` [`2026-12-27_6player_playtest_round4/TASK.md`](2026-12-27_6player_playtest_round4/TASK.md) — Testspiel Runde 4, Befunde in [`REPORT.md`](2026-12-27_6player_playtest_round4/REPORT.md).
- `[DONE]` [`2026-12-27_6player_playtest_round3/TASK.md`](2026-12-27_6player_playtest_round3/TASK.md) — Testspiel Runde 3, Befunde in [`REPORT.md`](2026-12-27_6player_playtest_round3/REPORT.md).
- `[DONE]` [`2026-12-27_6player_playtest_round2/TASK.md`](2026-12-27_6player_playtest_round2/TASK.md) — Testspiel Runde 2, Befunde in [`REPORT.md`](2026-12-27_6player_playtest_round2/REPORT.md).
- `[DONE]` [`2026-12-27_6player_rework_playtest/TASK.md`](2026-12-27_6player_rework_playtest/TASK.md) — Testspiel Runde 1 des 6P-Rework (Legacy, kein Crash), Befunde in [`REPORT.md`](2026-12-27_6player_rework_playtest/REPORT.md).
- `[OBSOLETE]` [`2026-12-26_6player_hexagon_plan/TASK.md`](2026-12-26_6player_hexagon_plan/TASK.md) · [`REPORT.md`](2026-12-26_6player_hexagon_plan/REPORT.md) — Erster 6-Spieler-Hexagon-Build. Im Legacy-Test nicht spielbar (kein Haupthaus, 4P-Routing); ersetzt durch den Rework (siehe `docs/HEX6P_DESIGN.md`).
- `[OBSOLETE]` [`2026-12-26_5player_conversion_plan/TASK.md`](2026-12-26_5player_conversion_plan/TASK.md) — Älterer 5-Spieler-Plan (ersetzt durch den symmetrischen **6-Spieler-Hexagon-Umbau**; Phase-0-Legacy-Checkliste bleibt als Referenz erhalten).
