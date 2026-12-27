# Handover TASK: 6-Spieler-Hexagon-Rework, Live-Testspiel

- **Status:** `DONE` (Runde 1 gespielt, Befunde in [`REPORT.md`](REPORT.md), Folgepaket [`../2026-12-27_6player_playtest_round2/`](../2026-12-27_6player_playtest_round2/TASK.md))
- **Erstellt:** `2026-12-27`
- **Bezug:** [`docs/HEX6P_DESIGN.md`](../../docs/HEX6P_DESIGN.md), älteres Paket [`../2026-12-26_6player_hexagon_plan/`](../2026-12-26_6player_hexagon_plan/TASK.md) (Rework ersetzt dessen Build)
- **Inoffiziell / nur zu Testzwecken, keine `LICENSE`.** Original-Map: **Stvel** · [w3battle.net/map](https://w3battle.net/map) · [Discord](https://discord.gg/y9JuVjhJZA)

## Kontext

Der erste 6P-Build lief im Legacy-WC3 an, war aber nicht spielbar (kein Haupthaus, Einheiten ohne sinnvolle Wege, leere Karte). Ursachen und Neuaufbau stehen in `docs/HEX6P_DESIGN.md`. Die neuen Builds sind statisch geprüft (`pjass 3.0/1.29/1.30`, StormLib-Audit, 12 Unittests inkl. Routing-Simulation über alle 64 Niederlage-Kombinationen), aber **noch nie in WC3 gestartet worden**.

Test-Maps (`map/publish/`):
- Legacy 1.29.2 / 1.30.4: `SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x`
- Reforged: `SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x`

## Checkliste (bitte mit 2+ Menschen oder 1 Mensch + Computer-Slots testen)

1. **Lobby:** 24 Slots, 6 Teams (je 1 Mensch + 3 Computer). Plätze 1–6 sind die Spieler, 7–24 die Lane-Bots (Computer). Minimap/Vorschau zeigen das Hexagon.
2. **Start:** Kein Hängen bei „Waiting for players“. Modusauswahl erscheint beim ersten Menschen (Legacy: Dialog bzw. `-ui`).
3. **Basis:** Jeder Spieler hat **Haupthaus, 3 Kasernen, 4 Türme** an seiner Hexagon-Kante; Kamera startet dort.
4. **Lanes:** Einheiten aus der linken/rechten Kaserne laufen entlang der Kante über die Ecke zum Nachbarn, die mittlere über das Zentrum zum gegenüberliegenden Spieler. Keine Einheiten bleiben stehen oder laufen durch Waldflächen.
5. **Niederlage:** Fällt ein Spieler, laufen Einheiten zum nächsten lebenden Gegner weiter. Die Kasernen der Nachbarn, die auf ihn zeigten, spawnen langsamer (wie 4P).
6. **Schreine (6):** Eroberung, wenn nur Helden eines Teams im Kreis um die Lane-Ecke stehen. HUD „Shrines“ zeigt 6 Felder (3×2).
7. **Neutrale Gebäude (12):** Eroberung beim Überqueren der Linie davor (Held oder Stufe ≥ 7), +75 Gold.
8. **Modi:** All Pick, All Random, Three Race Pick, Tournament mit 6 Spielern; Auto-Pick für Spieler, die nicht wählen.
9. **Ende:** Letzter Überlebender gewinnt, Multiboard mit 6 Spalten.
10. **Fehlerfall:** `War3Log.txt` bzw. `Errors/*.txt` mit Crash-Adresse und Zeitpunkt in `REPORT.md` anhängen.

## REPORT.md-Vorlage

```markdown
# REPORT
- WC3-Version / Map-Datei:
- Spieler / Computer:
- Ergebnis je Checklistenpunkt (OK / Fehler + Beschreibung):
- Screenshots / Logs:
```
