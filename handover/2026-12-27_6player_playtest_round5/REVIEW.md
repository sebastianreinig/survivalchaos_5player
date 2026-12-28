# Review round 5: sc6 runtime in `/tmp/sc6/review6.j` (Legacy 1.29/1.30 focus)

Scope: every `sc6_*` function in `review6.j` (lines 9955–11980, 195034–199530), their call sites
(`M1A` 51502, `Ris` 51532, `Ges` 52173–52335, `pZA` 108990, `Lis` 14407–14432, `main` 202184–202187,
`los` 151574, `Dvd`/`LNu`/`s7m` 37192/87643/181944, gates/shrines), compared against the tested Legacy
build `legacy6q.j` and the 4P original `map/extract/war3map.j`. Read-only; this file is the only output.

Line numbers refer to `review6.j` unless marked `L:` (= `legacy6q.j`) or `4P:` (= original `war3map.j`).

---

## 0. What the round-5 numbers actually say (legacy6q)

`orders ok=152 fail=1366 idle now=12`, idle unit `(-880,7312) owner=12 lane=1 target=-1 order=0`.

* In legacy6q `sc6_NearestNode` always returns 0 (L:200661 `local real sc6v_bd=999999999999.`; the
  `_wc3lit` copy shows WC3 reads it as `-727379969.`). `sc6_Advance(u,g,0)` → `sc6_Next(u,0,o)`:
  `g=(0-200)/16=-12`, `k=-8<=2`, `o!=g` → `return 0` → counted as **fail**. So every idle unit with
  `key3==0` (never got an `sc6_Order`) is one fail per second. In legacy6q `sc6_TagLane` does not write
  key 3 (L:11577–11591), so `key3==0` means **no sc6 routing order ever reached that unit**
  (neither the exit event nor any waypoint event). `ok` only comes from idle units with `key3>0`
  being re-ordered (L:200702 `sc6_WdUnit`). Ratio ≈ 9:1 → for most spawns the exit event did not route them.
* `target=-1` means key 1 is 0. In legacy6q the last writer is `sc6_TagLane` (L:11590
  `SaveInteger(...,1,0)`), called by `M1A` right after the spawn. Any later `sc6_Next` (at the exit
  or at 203) would have written `t+1>=1`. So after `M1A` this unit never reached waypoint 203
  (region 203 starts at x=-1168; the unit stands at -880, 288 short, practically at its spawn point).
* Conclusion: in live WC3 the units are left standing **at spawn** with (a) no exit event routing for
  most of them and (b) the `M1A` attack order to 203 not leading to movement. The Python evaluator
  cannot reproduce either because it has no pathing, no unit displacement and no computer-player AI.
  The NearestNode fix (review6 199157) and the new `key3=firstWp` in `sc6_TagLane` (10111–10126) make
  the watchdog re-order these units every second; findings 1–4 below explain why they can still stall.

---

## Findings (prioritized)

### 1. HIGH – Own-base transit routes pass the own exit regions and the main building: ping-pong / stall at the base

Evidence:
* Hop table (`sc6_InitRoutes` 11037–11980), decoded: for owner base 0
  `t=3 from 203: [203, 214, 209, 210, …]`, `t=4 from 203: [203, 214, 209, …]`,
  `t=5 from 203: [203, 214, 206, 207, …]`, `t=1/2/3 from 206: [206, 214, …]`. Same pattern for every base
  (hop index `t*320+id`). Any route that changes lane inside the own base goes `203/206 → 214 → 209/206/203`.
* 214 is the base centre: `sc6_wpRect[214]=Rect(-256,7168,256,7680)` (10648), region 214
  `SetRect(-256,7168,256,7680)` (197128). The main building is created exactly there:
  `set EQ[xis]=CreateUnit(...,sc6_bldX[xis*10],sc6_bldY[xis*10],...)` (14407) with `bldX[0]=0, bldY[0]=7424`
  (10614–10615). A 512×512 town hall covers region 214 completely, so ground units can never enter it.
  (4P used the same rect only as an *enemy* target, 4P:202720 `Gt=Rect(-192,4800,320,5312)` on the main
  building at (64,5056); 4P routes never crossed the own base.)
* The straight path 203→214 (y≈7424, x −1424→0) crosses exit region 201 (`SetRect(-928,6944,-416,7968)`,
  197088–197090) which spans almost the whole corridor (trees at y=6804 and y=8064 in `war3map.doo`).
  `sc6_ExitCond` (195165) accepts **every** own unit on every entry (no "already routed" check), and
  `sc6_Next` (195044–195056) then resets `lane:=k`, re-picks the target by lane and returns
  `LaneFirstWp` = 203 again.
* Result: a lane-1 unit whose target is not on its lane walks 203 → (enters 201) → back to 203 → 214 →
  201 → 203 … forever, or stops idle at the edge of the main building (214 unreachable). The watchdog's
  "reached" test `<360.*360.` (199226) is borderline for 214: closest approach to the centre of a 512 building
  is ≥ ~280 on the axes and ≥ ~362 diagonally, more in a crowd.

When it triggers: lane 1 with o+1 and o+2 defeated (PickTarget 10141–10151 → t=o+3), lane 2 with o+5 and
o+4 defeated, any stale/wrong key 1 (finding 2), units re-tagged by `pZA`/`JLd`/`Ryu` far from their lane.
Not the cause in round 5 (all alive), but it reproduces the symptom "units stay at the buildings" later.

Fix:
* Never route through the own base centre: add a transit node outside the exits (e.g. use the free
  slot k=15, or link 203/206 directly with 209 via a point south of the exits) and regenerate the hop
  table so that `Wp(o,14)` only appears as a final target of *other* owners.
* Make exits one-shot: in `sc6_ExitCond` accept only units that are not routed yet
  (`LoadInteger(sc6_ht,h,3)==0`), or in `sc6_Next`'s exit branch `return 0` when key 2 is already >0.
  (With review6's `TagLane` writing key 3 at spawn, use a dedicated "spawned" flag instead, see 2.)

### 2. HIGH – Per-unit router state is never cleared; WC3 recycles handle ids

Evidence:
* sc6 stores target/lane/current waypoint in `sc6_ht` keys 1/2/3 of `GetHandleId(unit)`
  (10037–10043, 10111–10126, 195034–195057, 199179–199188, 199203–199253). There is no
  `FlushChildHashtable(sc6_ht, …)` anywhere.
* The map itself flushes its lane tag on death because handles are recycled:
  `tCA` (183970–183980) `call FlushChildHashtable(KCA,GetHandleId(iCA))` with `KCA=lgT`.
  The Python evaluator does not reuse handle ids, so it cannot show this.
* review6 changed `sc6_TagLane` to keep key 1 ("keep a target the router already chose at the exit",
  10124–10125). That is only safe if the exit event ran for this unit in this frame. Units whose spawn
  point is displaced outside the exit region (finding 3), and units ordered by `M1A` from `pZA` (108990),
  `JLd` (71105) or `Ryu` (89976–89988), inherit key 1 of a dead unit: an arbitrary base, possibly one
  that sends them through the own base (finding 1). `sc6_Next` only re-picks when `t<0`, `t==o` or `t`
  is dead (195059).
* Also inherited: key 3 → the watchdog idle branch (199239–199241) sends a new unit straight toward a
  dead unit's waypoint anywhere on the map (the "moves badly / straight line" effect from round 3).

Fix: on death of bot-owned units `FlushChildHashtable(sc6_ht,GetHandleId(u))` (one
`EVENT_PLAYER_UNIT_DEATH` trigger for players 6..23, or hook the existing death handling that feeds
`tCA`). In `sc6_TagLane` reset key 1 to 0 again (as in legacy6q L:11590) and keep the new key 3 write:
for lanes 1/2/3 `PickTarget` at 203/206/209 returns the same target the exit would have chosen, so
nothing is lost.

### 3. HIGH (likely part of the live root cause) – Spawn points lie inside the barracks; exit regions are smaller than in 4P, so displaced spawns miss the exit event

Evidence:
* Spawn point = barracks position + 160 along the barracks facing (`Ges` 52205–52209:
  `tes=OSd(jas(..),q4s(..),ies*.017453293,160.)`; `jas/q4s` = `GetUnitX/Y` of the barracks, 112933–112948).
  For position 0 CCW: barracks `XxR` at (-576,7424) (`bldX[2]`, 10618) facing 180° → spawn (-736,7424),
  which is inside the barracks footprint (a 384–512 wide building spans x ≈ -768…-384 or -832…-320).
  WC3 places the unit at the nearest free spot; each wave spawns `T` units on the same point (52215–52220),
  so they spread out (loop 52218–52223).
* sc6 exit regions are 512×1024 (`WpRegion` 200–202: 197085–197093, e.g. 201 = x −928…−416), and the
  barracks occupies most of that width. 4P exit rects were 704×896 (4P:202660 `wL=Rect(-960,-5408,-256,-4512)`).
  Units placed west of x=−928 (the idle unit is at −880, 48 inside) never fire the exit event. Since they
  then walk west, away from region 201, they never enter it later either.
* That matches section 0: most idle units have key 3 == 0.

Fix: make exit regions at least as large as `sc6_wpRect[200..202]` (832×832, 10634–10636) or larger,
covering the whole area around each barracks; and/or spawn further out (offset ≥ 288) so the spawn point is
outside the footprint but inside the exit region. Do not rely on the exit event for the first order
(see 4).

### 4. MEDIUM-HIGH (open root cause) – Spawn-time orders do not stick in live play; computer-player guard positions are the most plausible mechanism

Evidence:
* Round 3 report (`handover/2026-12-27_6player_playtest_round3/REPORT.md`): units only moved after the
  watchdog / 11-s reroute. Round 5: the idle unit never got from its spawn point to 203 although `M1A`
  (51509–51511) issued `IssuePointOrder(v1A,"attack",HT[F1A],vkR[F1A])` with `F1A=203`
  (`TagLane` proved `F1A=203`, lane=1). Later orders from the watchdog do work (round 4 unit reached 203).
* All lane bot slots 6..23 are `computer` in both 6P `war3map.w3i` files (checked with
  `scripts/analyze_map.parse_w3i`). The map calls `RemoveGuardPosition` only for heroes
  (71165, 71317, 71436, 71588, 71710, 71831, 71983, 72060). Computer-owned units return to their guard
  position (their creation point) when an order is interrupted or after they chase a target. The creation
  point is inside (or right next to) the exit region they are already standing in, so no new enter
  event fires and the unit idles. In 4P this was masked by the 4P exit rects + the 11-s idle reroute
  `s7m`→`Dvd` (4P:35381) that re-ordered idle units every 11 s; in legacy6q both fallbacks were dead
  (NearestNode bug, `Dvd`→`sc6_Reroute`→`sc6_RerouteB`→`Advance(…,0)`).
* No map code issues `stop`/point orders to fresh lane units: checked all `IssueImmediateOrder(…"stop")`
  sites (20292, 67076, 69518, 84826, 99405, 141346, 169738, 177468), all 70 "enters playable map"
  triggers, the `ISSUED_*ORDER` handlers (`kJd` 148758, `Bid` 33538: heroes only), and everything
  reachable from `l3m`, `Lcm`, `XJA` (no `Issue*Order`, `PauseUnit`, `SetUnitPosition`, `ShowUnit`).
  No Legacy shim touches orders (`IssuePointOrder`/`CreateUnit`/`TriggerRegisterEnterRegion` are not
  redefined in legacy6q; `BlzSetUnitSkin` is a no-op, L:11361).

Fix / test (cheap, safe on 1.29):
* `call RemoveGuardPosition(sc6v_u)` in `sc6_TagLane` (and in `sc6_Order` for non-heroes).
* Issue the first lane order again from a 0-s timer after `M1A` (or let the watchdog's first tick do it,
  which review6 now does via key 3).
* Extend the diagnostics: count exit events separately from waypoint events, store the return value of
  `M1A`'s `IssuePointOrder`, and print key 3 and `GetUnitCurrentOrder` 1 s after spawn for one sample unit.
  `wpEvents` alone does not separate "event never fired" from "event fired but order lost".

### 5. MEDIUM – Watchdog "reached" radius 360 cannot advance crowded or blocked units

Evidence: `sc6_WdUnit` advances only when the unit is within 360 of the waypoint centre (199226); otherwise
an idle unit gets the same order again (199239–199241). Waypoint regions are 512 wide (half-width 256)
and are entered before 360, so normally the region event does the work. When the event is missed
(findings 3/4) and a wave of 10–20 units arrives at one point, units at the back stop more than 360 away
and are re-ordered to the same point every second without moving. Same for 214 (finding 1).

Fix: treat "idle and inside `sc6_wpRect[cur]`" (or idle within ~600) as reached; or advance when an idle
unit's distance to `cur` did not shrink since the last tick.

### 6. LOW-MEDIUM – Exit regions overlap each other

Overlapping registered regions (computed from `sc6_WpRegion`): (200,201), (200,202), (216,217),
(216,218), (232,233), (232,234), (248,249), (248,250), (264,265), (264,266), (280,281), (280,282).
E.g. 200 = (−512…512, 6496…7008) and 201 = (−928…−416, 6944…7968) share x −512…−416, y 6944…7008.
A unit pushed into the corner fires both exits; the last `sc6_Next` wins and the unit can change lane
(lane/target swap, not a stall).

### 7. LOW – Diagnostic counters mix real failures with normal end-of-route

`fail` also counts `Advance` returning false at the end of a route (target base sweep, `sc6_Next` 195083–195094
returns 0 for d==3 with a dead neighbour) and every idle unit at an enemy base centre, once per second.
`sc6_DiagFor` (199290) runs an extra `sc6_WdScan` in the same second as `sc6_WdTick` (199340, 199348), so that
tick issues orders twice. Harmless, but it inflates `ok/fail`. The "fallen base, march on" branch of
`sc6_Next` (195066–195080) is not idempotent: if both the region event and the watchdog handle the
same arrival, the target skips one base.

### 8. LOW – Op limit in the watchdog

`sc6_NearestNode` (199157) loops 103 nodes with a `ModuloInteger` call each (~2–3k ops) and is called
per unit from the `ForGroup` callback `sc6_WdUnit` inside one `ExecuteFunc("sc6_WdScanCur")` thread per
position. If 1.29 counts `ForGroup` callbacks against the caller's 300k budget, ~100+ unrouted units of
one position would kill the scan thread silently. With key 3 now set at spawn, NearestNode only runs for
unrouted units, so the risk is small; precomputing `k` (`sc6v_i-200-16*g`) and skipping exits early
would cut the cost by half.

---

## Category checklist (requested items)

1. **Numeric literals**: review6 has no integer or real literal ≥ 2^31 (scanned the whole file, strings
   excluded). The only one in the tested build was L:200661 (fixed at 199162). `999999999.` in
   `sc6_Reroute` (10194, dead code after `if true then return`) is below 2^31. Real formats such as `.405`,
   `-0.0`, `390.0`, `0.000000` are valid. FourCC hex literals are all < 0x7f7f7f7f. Products like
   `1800.*1800.` and `700.*700.` are computed at runtime as reals and are fine.
2. **Precedence / integer division**: no unparenthesized `and`/`or` mix and no `not x==y` pattern in any
   sc6 line or converter-touched line (scripted check). The doctor evaluator uses `and:1, or:2, ==:3, <:4`
   (`tools/devos-map-doctor/doctor/script/jass_ast.py:35`), so it would not hide such a bug anyway.
   Negative integer division only in `sc6_TagLane` (10112, computed before the range check, unused) and in
   `sc6_Next` for id<200 (only compared, never used as an index). `ModuloInteger` handles negatives correctly.
3. **Locals/arrays**: no sc6 parameter or local shadows a global (scripted check over 9,949 globals); no
   `local` after a statement. The converter did add shadowing locals in map functions (`SNs`, `ehu`, `Mws`,
   `aRm`, `jfA`, `L5d`, `XNs`, `xNm`, `config`, `ykd`, `FlA`, `LGA`, `Opd`, `tMm`, `ptu`; names `i`, `p`, `u`, `k`,
   where `k` is `framehandle array` and `p` is `real`), but the Legacy downporter renames them (`k_kkl`
   in L:`xNm` 196472), so legacy is clean. Highest array index: `sc6_hop`/`sc6_dist` 1902, `HT/vkR/HgT/sc6_wpRect`
   302; no negative index reachable (`sc6_rf[sc6sk*3…]` call sites check `sc6sk>=0`).
4. **Thread crashes**: no read of an unassigned local found (checked every branch of `sc6_Next`,
   `sc6_BsrNext`, `sc6_RedirectFallen`, `sc6_SectorOf`, `sc6_WdUnit`, `sc6_GateCond`, `sc6_CreateGates`); no
   division by a variable; null handles only reach natives that tolerate them (`GetHandleId`, `IssuePointOrder`,
   `GetPlayerId`). Init op counts are far below the limit, and `trig=97/1` confirms `sc6_InitTriggers` finished.
5. **Events / threads**: `GetTriggerUnit` and `GetTriggeringTrigger` are valid in enter-region conditions and
   actions. `RegionAddRect` copies cells, so reusing `sc6_tmpRect` with `SetRect` is safe. The Legacy split of
   the long `elseif` chain in `sc6_WpRegion` (`dv_ec`) yields the same rect list for all ids 200–302
   (simulated). `ExecuteFunc` targets all take nothing and exist. The `ForGroup` callbacks issue orders that
   only fire hero-filtered order events, so `sc6_wdG`/`sc6_dU`/`sc6_rrU` are not clobbered. Units created
   inside an exit region fire the exit event synchronously inside `CreateUnit` (inside `l3m`, before `M1A`).
   That is harmless because `M1A` orders the same waypoint, but it only works for units that end up inside the
   512-wide region (finding 3).
6. **Order overrides**: nothing in the map re-orders fresh lane units (see finding 4 evidence). The `'move'` key
   (`$6d6f7665`) is written by sc6 only for heroes and Void units (10042) and read only by hero/Void logic
   (19277, 46492, 67487, 137178, 157164, 176751). The 4P waypoint triggers in `G3m` are unregistered
   (41599, "[HEX-6P] 4P waypoint trigger disabled"). Keys 1/2/3 are written only by sc6 (see finding 2).
7. **Router data**: `HT/vkR/HgT[200..302]` are written only in `sc6_InitGeometry` (11020–11028). No map code
   writes them with a variable index, and none calls `MoveRectTo`/`SetRect`/`RemoveRect` on `HgT` or sc6 rects.
   The hop and dist tables are complete for every (target, node) pair. Every waypoint centre lies inside its
   region and on walkable `war3map.wpm` cells (checked 96 nodes with a 192×192 neighbourhood).
   `sc6_InitLaneTables` runs from `los` (151574) after `sc6_InitGeometry`.
8. **Other**: `sc6_OnWp` routes any own unit entering a waypoint, including the human's own army and heroes
   (same as 4P `khd`, 4P:154146). This is not a bug, but it is the reason exits must be one-shot (finding 1).

## Suggested order of changes
1. In `sc6_TagLane`: reset key 1 to 0, keep key 3, add `RemoveGuardPosition`. Flush `sc6_ht` on death.
2. Make the exit regions as large as the 832×832 `wpRect` exits and make exits one-shot.
3. Remove own-base transit through `Wp(o,14)` from the hop graph.
4. Relax the watchdog "reached" test and split the diagnostic counters (exit events, waypoint events,
   spawn-order result).
