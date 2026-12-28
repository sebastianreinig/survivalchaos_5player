#!/usr/bin/env python3
"""JASS runtime library for the 6-player hexagon conversion (prefix sc6_).

Generated from scripts/hex6p_geometry.py.  Split into
  * GLOBALS  - inserted at the end of the globals block
  * PART_A   - inserted directly after the native declarations (no calls into map code,
               only globals + natives + blizzard.j), usable by every patched function
  * PART_B   - inserted directly before `function main` (may call map functions such as
               uGm, wum, Y4s, j9A); contains trigger callbacks and trigger registration

Waypoint id space (HgT/HT/vkR, also used for the saved 'move' index):
  id(g,k) = 200 + 16*g + k, g = position 0..5
     k 0 exit centre (o4T), 1 exit CCW (XxR), 2 exit CW (vAR)
     k 3..5 CCW half-edge wp1..3, k 6..8 CW half-edge wp1..3
     k 9..13 spoke wp1..5, k 14 base centre (small rect), k 15 big base rect (not routed)
  corner of sector s: 296 + s;  centre: 302
The old 4P ids 1..61 are left untouched (dead), so no old code can collide with them.
"""

import hex6p_geometry as geo

WP_BASE = 200
CORNER_BASE = 296
CENTER_ID = 302
NSPOKE = geo.N_SPOKE


def jr(v):
    s = f"{float(v):.1f}"
    return s


def rect_expr(r):
    return f"Rect({jr(r[0])},{jr(r[1])},{jr(r[2])},{jr(r[3])})"


GLOBALS = r"""
// ================= [HEX-6P] sc6 runtime globals =================
hashtable sc6_ht=null
rect array sc6_wpRect
rect array sc6_bigRect
rect sc6_centerRect=null
rect sc6_tmpRect=null
real array sc6_bx
real array sc6_by
real array sc6_ux
real array sc6_uy
real array sc6_tx
real array sc6_ty
real array sc6_ang
real array sc6_cornerX
real array sc6_cornerY
real sc6_shrineCapR=0.
real array sc6_gateX
real array sc6_gateY
real array sc6_gateLX
real array sc6_gateLY
region array sc6_gateRegion
real array sc6_dragX
real array sc6_dragY
string array sc6_posName
string array sc6_dirName
string array sc6_shrineName
boolean array sc6_shrineOff
integer array sc6_stolen
integer array sc6_aiTrig
trigger array sc6_aiMain
trigger array sc6_aiBarracks
group sc6_grp=null
integer array sc6_hop
boolean array sc6_rf
integer array sc6_cbShrineA
integer array sc6_cbShrineB
integer array sc6_bag
integer array sc6_pool
integer array sc6_dist
boolean sc6_ready=false
real array sc6_bldX
real array sc6_bldY
boolean sc6_mainDone=false
boolean sc6_trigDone=false
boolean sc6_lateDone=false
integer sc6_trigN=0
integer sc6_errN=0
string sc6_lastErr=""
string sc6_firstPkgErr=""
unit sc6_dU=null
integer sc6_wdG=0
integer sc6_wdIdle=0
integer sc6_wdOk=0
integer sc6_wdFail=0
integer sc6_wdTicks=0
group sc6_wdGrp=null
unit sc6_rrU=null
integer sc6_evN=0
integer sc6_exN=0
integer sc6_tagN=0
"""


def part_a(layout):
    pos = layout["positions"]
    sec = layout["sectors"]
    L = []
    a = L.append
    a("// ================= [HEX-6P] sc6 runtime part A (pure helpers) =================")
    a("function sc6_M takes integer i returns integer")
    a("return ModuloInteger(i,6)")
    a("endfunction")
    a("function sc6_Wp takes integer g,integer k returns integer")
    a(f"return {WP_BASE}+ModuloInteger(g,6)*16+k")
    a("endfunction")
    a("function sc6_Corner takes integer s returns integer")
    a(f"return {CORNER_BASE}+ModuloInteger(s,6)")
    a("endfunction")
    a("function sc6_Dist takes integer x,integer y returns integer")
    a("local integer d=ModuloInteger(x-y,6)")
    a("if d>3 then")
    a("set d=6-d")
    a("endif")
    a("return d")
    a("endfunction")
    a("function sc6_Pos takes player p returns integer")
    a("local integer i")
    a("if p==null then")
    a("return -1")
    a("endif")
    a("set i=GetPlayerId(p)")
    a("if i<0 or i>23 then")
    a("return -1")
    a("endif")
    a("return ModuloInteger(i,6)")
    a("endfunction")
    a("function sc6_Human takes integer i returns player")
    a("return Player(ModuloInteger(i,6))")
    a("endfunction")
    a("function sc6_Dead takes integer g returns boolean")
    a("return CuR[ModuloInteger(g,6)]")
    a("endfunction")
    a("// first alive target of a centre-lane unit of owner o: opposite, then o-2, o+2, o-1, o+1")
    a("function sc6_CenterTarget takes integer o returns integer")
    a("if o<0 or o>5 then")
    a("return -1")
    a("endif")
    a("if not CuR[ModuloInteger(o+3,6)] then")
    a("return ModuloInteger(o+3,6)")
    a("elseif not CuR[ModuloInteger(o+4,6)] then")
    a("return ModuloInteger(o+4,6)")
    a("elseif not CuR[ModuloInteger(o+2,6)] then")
    a("return ModuloInteger(o+2,6)")
    a("elseif not CuR[ModuloInteger(o+5,6)] then")
    a("return ModuloInteger(o+5,6)")
    a("elseif not CuR[ModuloInteger(o+1,6)] then")
    a("return ModuloInteger(o+1,6)")
    a("endif")
    a("// no living enemy (e.g. test game with empty slots): keep walking the lane like 4P")
    a("return ModuloInteger(o+3,6)")
    a("endfunction")
    a("function sc6_RandomAlive takes nothing returns integer")
    a("local integer array c")
    a("local integer n=0")
    a("local integer i=0")
    a("loop")
    a("exitwhen i>5")
    a("if not CuR[i] then")
    a("set c[n]=i")
    a("set n=n+1")
    a("endif")
    a("set i=i+1")
    a("endloop")
    a("if n==0 then")
    a("return -1")
    a("endif")
    a("return c[GetRandomInt(0,n-1)]")
    a("endfunction")
    a("function sc6_AnyEnemyAlive takes integer o returns boolean")
    a("local integer i=0")
    a("loop")
    a("exitwhen i>5")
    a("if i!=o and not CuR[i] then")
    a("return true")
    a("endif")
    a("set i=i+1")
    a("endloop")
    a("return false")
    a("endfunction")
    a("function sc6_Order takes unit u,integer id,boolean save returns nothing")
    a("if id<=0 or u==null then")
    a("return")
    a("endif")
    a("call RemoveGuardPosition(u)")
    a('call IssuePointOrder(u,"attack",HT[id],vkR[id])')
    a("call SaveInteger(sc6_ht,GetHandleId(u),3,id)")
    a("if save then")
    a("call SaveInteger(yYT,GetHandleId(u),$6d6f7665,id)")
    a("endif")
    a("endfunction")
    a("// sector index of a world point (between base s and s+1) or -1 near a spoke / the centre")
    a("function sc6_SectorOf takes real x,real y returns integer")
    a("local real ang=Atan2(y,x)*bj_RADTODEG")
    a("local integer s")
    a("local real d1")
    a("local real d2")
    a("if x*x+y*y<700.*700. then")
    a("return -1")
    a("endif")
    a("set ang=ang-90.")
    a("loop")
    a("exitwhen ang>=0.")
    a("set ang=ang+360.")
    a("endloop")
    a("set s=R2I(ang/60.)")
    a("if s>5 then")
    a("set s=5")
    a("endif")
    a("set d1=RAbsBJ(x*sc6_tx[s]+y*sc6_ty[s])")
    a("set d2=RAbsBJ(x*sc6_tx[ModuloInteger(s+1,6)]+y*sc6_ty[ModuloInteger(s+1,6)])")
    a("if d1<448. or d2<448. then")
    a("return -1")
    a("endif")
    a("return s")
    a("endfunction")
    a("function sc6_PosName takes integer g returns string")
    a("if g<0 or g>5 then")
    a('return "Player"')
    a("endif")
    a("return sc6_posName[g]")
    a("endfunction")
    a("// barracks index helpers (xFd: 0 centre o4T, 1 CCW XxR, 2 CW vAR)")
    a("function sc6_LaneFirstWp takes integer g,integer lane returns integer")
    a("if lane==0 then")
    a("return sc6_Wp(g,9)")
    a("elseif lane==1 then")
    a("return sc6_Wp(g,3)")
    a("elseif lane==2 then")
    a("return sc6_Wp(g,6)")
    a("endif")
    a("return 0")
    a("endfunction")
    a("// lane tag (lgT key 0) of a lane: sector id 1..6 for edge lanes, 7 centre lane")
    a("function sc6_LaneTag takes integer g,integer lane returns integer")
    a("if lane==1 then")
    a("return ModuloInteger(g,6)+1")
    a("elseif lane==2 then")
    a("return ModuloInteger(g+5,6)+1")
    a("endif")
    a("return 7")
    a("endfunction")
    a("// gate (XX) index 1..12 of sector s: 2s+1 lies on base s (CCW edge), 2s+2 on base s+1 (CW edge)")
    a("function sc6_Gate takes integer s,integer which returns integer")
    a("return ModuloInteger(s,6)*2+1+which")
    a("endfunction")
    a("function sc6_PosAdjGate takes integer g,integer k returns integer")
    a("// the 4 gates next to position g: sectors g-1 and g")
    a("if k==0 then")
    a("return sc6_Gate(g-1,0)")
    a("elseif k==1 then")
    a("return sc6_Gate(g-1,1)")
    a("elseif k==2 then")
    a("return sc6_Gate(g,0)")
    a("endif")
    a("return sc6_Gate(g,1)")
    a("endfunction")

    a("function sc6_TagLane takes unit u,integer firstWp returns nothing")
    a(f"local integer g=(firstWp-{WP_BASE})/16")
    a(f"local integer k=firstWp-{WP_BASE}-g*16")
    a(f"if u==null or firstWp<{WP_BASE} or firstWp>={CORNER_BASE} then")
    a("return")
    a("endif")
    a("if k==9 then")
    a("call SaveInteger(sc6_ht,GetHandleId(u),2,3)")
    a("elseif k==3 then")
    a("call SaveInteger(sc6_ht,GetHandleId(u),2,1)")
    a("elseif k==6 then")
    a("call SaveInteger(sc6_ht,GetHandleId(u),2,2)")
    a("endif")
    a("call SaveInteger(sc6_ht,GetHandleId(u),1,0)")
    a("call SaveInteger(sc6_ht,GetHandleId(u),3,firstWp)")
    a("// computer-owned units walk back to their guard position (spawn point) when idle")
    a("call RemoveGuardPosition(u)")
    a("set sc6_tagN=sc6_tagN+1")
    a("endfunction")
    a("// target base of a lane unit; lane 1=CCW edge lane, 2=CW edge lane, 3=centre lane, 0=unknown")
    a("function sc6_PickTarget takes integer o,integer lane,integer id returns integer")
    a("local integer i=1")
    a("local integer best=-1")
    a("local integer bd=999999")
    a("local integer t")
    a("if o<0 or o>5 then")
    a("return -1")
    a("endif")
    a("if lane==3 then")
    a("return sc6_CenterTarget(o)")
    a("endif")
    a("if lane==1 or lane==2 then")
    a("loop")
    a("exitwhen i>5")
    a("if lane==1 then")
    a("set t=ModuloInteger(o+i,6)")
    a("else")
    a("set t=ModuloInteger(o-i,6)")
    a("endif")
    a("if not CuR[t] then")
    a("return t")
    a("endif")
    a("set i=i+1")
    a("endloop")
    a("// no living enemy: the lane still leads to the neighbour base (4P waypoints ignore defeats)")
    a("if lane==1 then")
    a("return ModuloInteger(o+1,6)")
    a("endif")
    a("return ModuloInteger(o+5,6)")
    a("endif")
    a("set i=0")
    a("loop")
    a("exitwhen i>5")
    a("if i!=o and(not CuR[i]) and sc6_dist[i*320+id]<bd then")
    a("set bd=sc6_dist[i*320+id]")
    a("set best=i")
    a("endif")
    a("set i=i+1")
    a("endloop")
    a("if best<0 then")
    a("return ModuloInteger(o+3,6)")
    a("endif")
    a("return best")
    a("endfunction")
    # ------------------------------------------------------------- geometry init
    a("function sc6_InitGeometry takes nothing returns nothing")
    a("local integer i=0")
    a("set sc6_ht=InitHashtable()")
    a("set sc6_grp=CreateGroup()")
    a("set sc6_tmpRect=Rect(0.,0.,32.,32.)")
    a(f"set sc6_centerRect={rect_expr(layout['center']['rect'])}")
    for p in pos:
        g = p["g"]
        a(f"set sc6_bx[{g}]={jr(p['base'][0])}")
        a(f"set sc6_by[{g}]={jr(p['base'][1])}")
        a(f"set sc6_ux[{g}]={p['u'][0]:.6f}")
        a(f"set sc6_uy[{g}]={p['u'][1]:.6f}")
        a(f"set sc6_tx[{g}]={p['t'][0]:.6f}")
        a(f"set sc6_ty[{g}]={p['t'][1]:.6f}")
        a(f"set sc6_ang[{g}]={jr(p['angle'])}")
        a(f'set sc6_posName[{g}]="{p["name"]} Player"')
        a(f'set sc6_dirName[{g}]="{p["name"]}"')
        a(f"set sc6_bigRect[{g}]={rect_expr(p['base_big'])}")
        # base buildings (64 grid, point-symmetric): 0 main, 1 vAR (cw), 2 XxR (ccw), 3 o4T, 4-7 towers, 8 EYT, 9 L3T
        bl = p["buildings"]
        pts = [bl["main"], bl["cw_barracks"], bl["ccw_barracks"], bl["center_barracks"], *bl["towers"], bl["marker"], bl["marker2"]]
        for i, bp in enumerate(pts):
            a(f"set sc6_bldX[{g * 10 + i}]={jr(bp[0])}")
            a(f"set sc6_bldY[{g * 10 + i}]={jr(bp[1])}")
        ids = {}
        ids[0] = p["exits"]["center"]
        ids[1] = p["exits"]["ccw"]
        ids[2] = p["exits"]["cw"]
        for k in range(3):
            c = p["ccw_wps"][k]
            ids[3 + k] = geo.sq(c[0], c[1], geo.WP_RECT)
            c = p["cw_wps"][k]
            ids[6 + k] = geo.sq(c[0], c[1], geo.WP_RECT)
        for k in range(NSPOKE):
            c = p["spoke_wps"][k]
            ids[9 + k] = geo.sq(c[0], c[1], geo.WP_RECT)
        ids[14] = p["base_small"]
        ids[15] = p["base_big"]
        for k, r in sorted(ids.items()):
            wid = WP_BASE + 16 * g + k
            a(f"set sc6_wpRect[{wid}]={rect_expr(r)}")
        # dragon keep points
        for j, dp in enumerate(p["dragon_points"]):
            a(f"set sc6_dragX[{g*6+j}]={jr(dp[0])}")
            a(f"set sc6_dragY[{g*6+j}]={jr(dp[1])}")
    for s in sec:
        sid = CORNER_BASE + s["s"]
        a(f"set sc6_wpRect[{sid}]={rect_expr(s['corner_rect'])}")
        a(f"set sc6_cornerX[{s['s']}]={jr(s['corner'][0])}")
        a(f"set sc6_cornerY[{s['s']}]={jr(s['corner'][1])}")
    a(f"set sc6_wpRect[{CENTER_ID}]=sc6_centerRect")
    a(f"set sc6_shrineCapR={jr(geo.SHRINE_CAPTURE_R)}")
    # gates: sector s -> XX[2s+1] on base s CCW edge, XX[2s+2] on base s+1 CW edge
    for s in range(6):
        g0 = pos[s]["gates"]["ccw"]
        g1 = pos[(s + 1) % 6]["gates"]["cw"]
        for which, gt in ((0, g0), (1, g1)):
            k = 2 * s + 1 + which
            a(f"set sc6_gateX[{k}]={jr(gt['building'][0])}")
            a(f"set sc6_gateY[{k}]={jr(gt['building'][1])}")
            a(f"set sc6_gateLX[{k}]={jr(gt['line_center'][0])}")
            a(f"set sc6_gateLY[{k}]={jr(gt['line_center'][1])}")
    a("loop")
    a("exitwhen i>302")
    a("if sc6_wpRect[i]!=null then")
    a("set HgT[i]=sc6_wpRect[i]")
    a("set HT[i]=GetRectCenterX(sc6_wpRect[i])")
    a("set vkR[i]=GetRectCenterY(sc6_wpRect[i])")
    a("endif")
    a("set i=i+1")
    a("endloop")
    names = ["Pig Farm", "Fountain", "Scout Tower", "Walking Barracks", "Pig Farm II", "Fountain II"]
    for i, n in enumerate(names):
        a(f'set sc6_shrineName[{i}]="{n}"')
    a("set sc6_ready=true")
    a("endfunction")
    return "\n".join(L) + "\n" + route_init_fn(layout)


def route_graph(layout):
    """Waypoint graph (ids) with euclidean edge lengths."""
    import math
    pos = layout["positions"]
    sec = layout["sectors"]
    xy = {}
    for p in pos:
        g = p["g"]
        for k in range(3):
            xy[WP_BASE + 16 * g + 3 + k] = p["ccw_wps"][k]
            xy[WP_BASE + 16 * g + 6 + k] = p["cw_wps"][k]
        for k in range(NSPOKE):
            xy[WP_BASE + 16 * g + 9 + k] = p["spoke_wps"][k]
        xy[WP_BASE + 16 * g + 14] = p["base"]
    for s in sec:
        xy[CORNER_BASE + s["s"]] = s["corner"]
    xy[CENTER_ID] = [0.0, 0.0]
    adj = {n: [] for n in xy}

    def link(a, b):
        d = math.hypot(xy[a][0] - xy[b][0], xy[a][1] - xy[b][1])
        adj[a].append((b, d))
        adj[b].append((a, d))

    for g in range(6):
        W = lambda k: WP_BASE + 16 * g + k
        link(W(14), W(3)); link(W(3), W(4)); link(W(4), W(5)); link(W(5), CORNER_BASE + g)
        link(W(14), W(6)); link(W(6), W(7)); link(W(7), W(8)); link(W(8), CORNER_BASE + (g - 1) % 6)
        link(W(14), W(9))
        for k in range(9, 9 + NSPOKE - 1):
            link(W(k), W(k + 1))
        link(W(9 + NSPOKE - 1), CENTER_ID)
    return xy, adj


def route_tables(layout):
    import heapq
    xy, adj = route_graph(layout)
    hop, dist = {}, {}
    for t in range(6):
        src = WP_BASE + 16 * t + 14
        D = {src: 0.0}
        pq = [(0.0, src)]
        while pq:
            d, n = heapq.heappop(pq)
            if d > D[n]:
                continue
            for m, w in adj[n]:
                nd = d + w
                if nd < D.get(m, 1e18) - 1e-6:
                    D[m] = nd
                    heapq.heappush(pq, (nd, m))
        for n in xy:
            dist[(t, n)] = int(round(D[n]))
            if n == src:
                continue
            # rotation-symmetric tie-break: round, then prefer the neighbour with the smaller
            # position index relative to the target (independent of absolute ids / float noise)
            def owner(m):
                if m == CENTER_ID:
                    return 6
                if m >= CORNER_BASE:
                    return (m - CORNER_BASE - t) % 6
                return ((m - WP_BASE) // 16 - t) % 6
            best = min(adj[n], key=lambda mw: (int(round(D[mw[0]] + mw[1])), owner(mw[0]), (mw[0] - WP_BASE) % 16))
            hop[(t, n)] = best[0]
    return hop, dist


def route_init_fn(layout):
    hop, dist = route_tables(layout)
    L = ["function sc6_InitRoutes takes nothing returns nothing"]
    for (t, n), m in sorted(hop.items()):
        L.append(f"set sc6_hop[{t * 320 + n}]={m}")
    for (t, n), d in sorted(dist.items()):
        L.append(f"set sc6_dist[{t * 320 + n}]={d}")
    L.append("endfunction")
    return "\n".join(L) + "\n"


def wp_regions(layout):
    """Trigger regions per waypoint id: rectangles spanning the whole lane corridor (4P rects also
    spanned the corridor), built from axis-aligned strips for the slanted lanes."""
    pos = layout["positions"]
    out = []
    ha, hx = 256.0, 512.0
    for p in pos:
        g = p["g"]
        a_edge = p["angle"] - 90.0
        a_spoke = p["angle"]
        ex = p["exit_points"]
        # spawn exits: as large as the 4P exit rects (units are pushed out of the barracks footprint),
        # centre exit a in [-300,300] x b in [-1088,-256], side exits a in [-1088,-300] x b in [-300,560]
        ce = geo.local(g, 0.0, -672.0)
        cc = geo.local(g, -694.0, 130.0)
        cw = geo.local(g, 694.0, 130.0)
        out.append((WP_BASE + 16 * g + 0, geo.rot_rect_rects(ce[0], ce[1], a_spoke, 416.0, 300.0)))
        out.append((WP_BASE + 16 * g + 1, geo.rot_rect_rects(cc[0], cc[1], a_edge, 394.0, 430.0)))
        out.append((WP_BASE + 16 * g + 2, geo.rot_rect_rects(cw[0], cw[1], a_edge, 394.0, 430.0)))
        for k in range(3):
            c = p["ccw_wps"][k]
            out.append((WP_BASE + 16 * g + 3 + k, geo.rot_rect_rects(c[0], c[1], a_edge, ha, hx)))
            c = p["cw_wps"][k]
            out.append((WP_BASE + 16 * g + 6 + k, geo.rot_rect_rects(c[0], c[1], a_edge, ha, hx)))
        for k in range(NSPOKE):
            c = p["spoke_wps"][k]
            out.append((WP_BASE + 16 * g + 9 + k, geo.rot_rect_rects(c[0], c[1], a_spoke, ha, hx)))
        out.append((WP_BASE + 16 * g + 14, [p["base_small"]]))
    for sc in layout["sectors"]:
        out.append((CORNER_BASE + sc["s"], [sc["corner_rect"]]))
    out.append((CENTER_ID, [layout["center"]["rect"]]))
    return out


def region_cells_fn(name, cells_by_index):
    """Builds a function that returns a region for index i built from many square cells."""
    L = [f"function {name} takes integer i returns region", "local region r=CreateRegion()"]
    first = True
    for idx, cells in cells_by_index:
        L.append(("if" if first else "elseif") + f" i=={idx} then")
        first = False
        for c in cells:
            L.append(f"call SetRect(sc6_tmpRect,{jr(c[0])},{jr(c[1])},{jr(c[2])},{jr(c[3])})")
            L.append("call RegionAddRect(r,sc6_tmpRect)")
    L.append("endif")
    L.append("return r")
    L.append("endfunction")
    return L


def part_b(layout):
    pos = layout["positions"]
    sec = layout["sectors"]
    L = []
    a = L.append
    a("// ================= [HEX-6P] sc6 runtime part B (router, fences, gates) =================")
    # ------------------------------------------------------------------ router
    a("// next waypoint for a unit u of human position o entering waypoint id (0 = no order)")
    a("function sc6_Next takes unit u,integer id,integer o returns integer")
    a("local integer h=GetHandleId(u)")
    a("local integer lane=LoadInteger(sc6_ht,h,2)")
    a("local integer t=LoadInteger(sc6_ht,h,1)-1")
    a("local integer g")
    a("local integer k")
    a("local integer d")
    a(f"if id<{CORNER_BASE} then")
    a(f"set g=(id-{WP_BASE})/16")
    a(f"set k=id-{WP_BASE}-g*16")
    a("if k<=2 then")
    a("if o!=g then")
    a("return 0")
    a("endif")
    a("if k==0 then")
    a("set lane=3")
    a("else")
    a("set lane=k")
    a("endif")
    a("call SaveInteger(sc6_ht,h,2,lane)")
    a("set t=sc6_PickTarget(o,lane,id)")
    a("call SaveInteger(sc6_ht,h,1,t+1)")
    a("return sc6_LaneFirstWp(g,k)")
    a("endif")
    a("endif")
    a("if t<0 or t==o or(CuR[t] and sc6_AnyEnemyAlive(o)) then")
    a("set t=sc6_PickTarget(o,lane,id)")
    a("call SaveInteger(sc6_ht,h,1,t+1)")
    a("endif")
    a("if t<0 then")
    a("return 0")
    a("endif")
    a("if id==sc6_Wp(t,14) and CuR[t] then")
    a("// fallen base and nobody else alive (test games): march on to the next base of the ring")
    a("if lane==2 then")
    a("set t=ModuloInteger(t+5,6)")
    a("else")
    a("set t=ModuloInteger(t+1,6)")
    a("endif")
    a("if t==o then")
    a("if lane==2 then")
    a("set t=ModuloInteger(t+5,6)")
    a("else")
    a("set t=ModuloInteger(t+1,6)")
    a("endif")
    a("endif")
    a("call SaveInteger(sc6_ht,h,1,t+1)")
    a("set d=sc6_hop[t*320+id]")
    a("if d==sc6_Wp(o,14) then")
    a("// own main building: the next waypoint behind it (diagonal through the base clearing)")
    a("set d=sc6_hop[t*320+d]")
    a("endif")
    a("return d")
    a("endif")
    a("if id==sc6_Wp(t,14) then")
    a("// at the target base: sweep through it (4P behaviour), the next waypoint turns the unit back")
    a("set d=ModuloInteger(o-t,6)")
    a("if d==1 or d==2 then")
    a("return sc6_Wp(t,6)")
    a("elseif d==4 or d==5 then")
    a("return sc6_Wp(t,3)")
    a("elseif (not CuR[ModuloInteger(t+1,6)]) and(not CuR[ModuloInteger(t+5,6)]) then")
    a("return sc6_Wp(t,6)")
    a("endif")
    a("return 0")
    a("endif")
    a("set d=sc6_hop[t*320+id]")
    a("if d==sc6_Wp(o,14) then")
    a("// own main building: the next waypoint behind it (diagonal through the base clearing)")
    a("set d=sc6_hop[t*320+d]")
    a("endif")
    a("return d")
    a("endfunction")
    a("// Void (BsR) units: attack the base of the area they are in, or a random alive base")
    a("function sc6_BsrNext takes integer id returns integer")
    a("local integer g")
    a("local integer s")
    a("local integer x")
    a(f"if id=={CENTER_ID} then")
    a("set x=sc6_RandomAlive()")
    a("if x>=0 then")
    a("return sc6_Wp(x,14)")
    a("endif")
    a("return 0")
    a("endif")
    a(f"if id>={CORNER_BASE} then")
    a(f"set s=id-{CORNER_BASE}")
    a("if GetRandomInt(0,1)==0 then")
    a("set x=s")
    a("else")
    a("set x=ModuloInteger(s+1,6)")
    a("endif")
    a("if CuR[x] then")
    a("if x==s then")
    a("set x=ModuloInteger(s+1,6)")
    a("else")
    a("set x=s")
    a("endif")
    a("endif")
    a("if CuR[x] then")
    a("set x=sc6_RandomAlive()")
    a("endif")
    a("if x>=0 then")
    a("return sc6_Wp(x,14)")
    a("endif")
    a("return 0")
    a("endif")
    a(f"set g=(id-{WP_BASE})/16")
    a("if CuR[g] then")
    a(f"return {CENTER_ID}")
    a("endif")
    a("return sc6_Wp(g,14)")
    a("endfunction")
    a("function sc6_OnWp takes nothing returns nothing")
    a("local unit u=GetTriggerUnit()")
    a("local integer id=LoadInteger(sc6_ht,GetHandleId(GetTriggeringTrigger()),0)")
    a("local player q=ZUR[GetPlayerId(GetOwningPlayer(u))]")
    a("local integer o=-1")
    a("local integer n=0")
    a("set sc6_evN=sc6_evN+1")
    a(f"if id<{CORNER_BASE} and ModuloInteger(id-{WP_BASE},16)<=2 then")
    a("set sc6_exN=sc6_exN+1")
    a("endif")
    a("if q==BsR then")
    a("if GetUnitTypeId(u)!=$484d3064 and(not wum(u)) then")
    a("set n=sc6_BsrNext(id)")
    a("call sc6_Order(u,n,true)")
    a("endif")
    a("set u=null")
    a("set q=null")
    a("return")
    a("endif")
    a("if q!=null then")
    a("set o=GetPlayerId(q)")
    a("endif")
    a("if o>=0 and o<=5 then")
    a("set n=sc6_Next(u,id,o)")
    a("if n>0 then")
    a("call sc6_Order(u,n,IsUnitType(u,UNIT_TYPE_HERO))")
    a("endif")
    a("endif")
    a("set u=null")
    a("set q=null")
    a("endfunction")
    a("function sc6_ExitCond takes nothing returns boolean")
    a("local unit u=GetTriggerUnit()")
    a("local integer id=LoadInteger(sc6_ht,GetHandleId(GetTriggeringTrigger()),0)")
    a("local boolean b=false")
    a(f"if GetPlayerId(ZUR[GetPlayerId(GetOwningPlayer(u))])==(id-{WP_BASE})/16 and uGm(GetUnitTypeId(u)) then")
    a("set b=(not LoadBoolean(DuT,GetHandleId(u),0)) and LoadInteger(sc6_ht,GetHandleId(u),2)==0")
    a("endif")
    a("set u=null")
    a("return b")
    a("endfunction")
    a("function sc6_OnFence takes nothing returns nothing")
    a("local integer id=LoadInteger(sc6_ht,GetHandleId(GetTriggeringTrigger()),0)")
    a('call IssuePointOrder(GetTriggerUnit(),"attack",HT[id],vkR[id])')
    a("endfunction")
    # fence regions
    cells = []
    targets = []
    idx = 0
    for s in sec:
        for f in s["fences"]:
            tg = f["target"]
            if tg["lane"] == "ccw":
                wid = WP_BASE + 16 * tg["g"] + 3 + tg["wp"]
            elif tg["lane"] == "cw":
                wid = WP_BASE + 16 * tg["g"] + 6 + tg["wp"]
            else:
                wid = WP_BASE + 16 * tg["g"] + 9 + tg["wp"]
            cells.append((idx, f["cells"]))
            targets.append(wid)
            idx += 1
    L += region_cells_fn("sc6_FenceRegion", cells)
    a("function sc6_FenceTarget takes integer i returns integer")
    for i, t in enumerate(targets):
        a(("if" if i == 0 else "elseif") + f" i=={i} then")
        a(f"return {t}")
    a("endif")
    a("return 0")
    a("endfunction")
    # gate line regions
    gcells = []
    for s in range(6):
        g0 = pos[s]["gates"]["ccw"]
        g1 = pos[(s + 1) % 6]["gates"]["cw"]
        gcells.append((2 * s + 1, g0["line_cells"]))
        gcells.append((2 * s + 2, g1["line_cells"]))
    L += region_cells_fn("sc6_GateLineRegion", gcells)
    L += region_cells_fn("sc6_WpRegion", wp_regions(layout))
    a("function sc6_RegWp takes integer id returns nothing")
    a("local trigger t=CreateTrigger()")
    a("local region r=sc6_WpRegion(id)")
    a(f"local integer k=ModuloInteger(id-{WP_BASE},16)")
    a("call TriggerRegisterEnterRegion(t,r,null)")
    a("set sc6_trigN=sc6_trigN+1")
    a("call SaveInteger(sc6_ht,GetHandleId(t),0,id)")
    a(f"if id<{CORNER_BASE} and k<=2 then")
    a("call TriggerAddCondition(t,Condition(function sc6_ExitCond))")
    a("else")
    a("call TriggerAddCondition(t,Condition(function Y4s))")
    a("endif")
    a("call TriggerAddAction(t,function sc6_OnWp)")
    a("set t=null")
    a("set r=null")
    a("endfunction")
    # ------------------------------------------------------------------ lane watchdog + -sc6 diagnostics
    a("// lane watchdog (every 2 s after game start): idle lane units of position sc6_wdG get their lane again")
    a("// nearest routing node to (x,y) for human position o (own exits included, foreign exits excluded)")
    a("function sc6_NearestNode takes real x,real y,integer o returns integer")
    a("local integer i=200")
    a("local integer k")
    a("local integer best=0")
    a("// WC3 reads the integer part of a real literal as int32: never use literals >= 2^31")
    a("local real bd=-1.")
    a("local real d")
    a("loop")
    a(f"exitwhen i>{CENTER_ID}")
    a("set k=ModuloInteger(i-200,16)")
    a(f"if sc6_wpRect[i]!=null and(i>={CORNER_BASE} or(k!=15 and(k>2 or(i-200)/16==o))) then")
    a("set d=(x-HT[i])*(x-HT[i])+(y-vkR[i])*(y-vkR[i])")
    a("if bd<0. or d<bd then")
    a("set bd=d")
    a("set best=i")
    a("endif")
    a("endif")
    a("set i=i+1")
    a("endloop")
    a("return best")
    a("endfunction")
    a("// treat node id as reached: next waypoint from the router tables, order the unit there")
    a("function sc6_Advance takes unit u,integer o,integer id returns boolean")
    a("local integer n=sc6_Next(u,id,o)")
    a("if n<=0 then")
    a("return false")
    a("endif")
    a("call RemoveGuardPosition(u)")
    a('if IssuePointOrder(u,"attack",HT[n],vkR[n]) then')
    a("call SaveInteger(sc6_ht,GetHandleId(u),3,n)")
    a("call SaveInteger(sc6_ht,GetHandleId(u),4,0)")
    a("return true")
    a("endif")
    a("return false")
    a("endfunction")
    a("// idle lane unit anywhere: continue along the lanes from the nearest node (4P Dvd/LNu replacement)")
    a("function sc6_RerouteB takes nothing returns nothing")
    a("local unit u=sc6_rrU")
    a("local player q=ZUR[GetPlayerId(GetOwningPlayer(u))]")
    a("local integer o=GetPlayerId(q)")
    a("if u!=null and q!=null and o>=0 and o<=5 then")
    a("call sc6_Advance(u,o,sc6_NearestNode(GetUnitX(u),GetUnitY(u),o))")
    a("endif")
    a("set u=null")
    a("set q=null")
    a("endfunction")
    a("// position router (every second, every lane unit of position sc6_wdG): advances units that reached")
    a("// their waypoint without a region event and gives idle units their lane again")
    a("function sc6_WdUnit takes nothing returns nothing")
    a("local unit u=GetEnumUnit()")
    a("local integer g=sc6_wdG")
    a("local integer h")
    a("local integer cur")
    a("local real x")
    a("local real y")
    a("local boolean ok=true")
    a("if GetWidgetLife(u)<=.405 or IsUnitType(u,UNIT_TYPE_STRUCTURE) or IsUnitType(u,UNIT_TYPE_HERO) then")
    a("set u=null")
    a("return")
    a("endif")
    a("if (not uGm(GetUnitTypeId(u))) or GetUnitAbilityLevel(u,$416c6f63)>0 or LoadBoolean(DuT,GetHandleId(u),0) then")
    a("set u=null")
    a("return")
    a("endif")
    a("set h=GetHandleId(u)")
    a("set x=GetUnitX(u)")
    a("set y=GetUnitY(u)")
    a("set cur=LoadInteger(sc6_ht,h,3)")
    a("if cur==0 and GetUnitCurrentOrder(u)!=0 and(x-sc6_bx[g])*(x-sc6_bx[g])+(y-sc6_by[g])*(y-sc6_by[g])<1800.*1800. then")
    a("// fresh spawn (only the 4P spawn order so far): take over with the router right away")
    a("set ok=sc6_Advance(u,g,sc6_NearestNode(x,y,g))")
    a("elseif cur>0 and(x-HT[cur])*(x-HT[cur])+(y-vkR[cur])*(y-vkR[cur])<360.*360. then")
    a("if not sc6_Advance(u,g,cur) then")
    a("// end of the route (target base sweep): no further waypoint, the attack-move keeps fighting")
    a("call SaveInteger(sc6_ht,h,3,0)")
    a("set u=null")
    a("return")
    a("endif")
    a("elseif GetUnitCurrentOrder(u)==0 then")
    a("set sc6_wdIdle=sc6_wdIdle+1")
    a("if sc6_dU==null then")
    a("set sc6_dU=u")
    a("endif")
    a("if cur>0 and(x-HT[cur])*(x-HT[cur])+(y-vkR[cur])*(y-vkR[cur])<700.*700. then")
    a("// idle close to the waypoint (crowd, building in the way): treat as reached")
    a("set ok=sc6_Advance(u,g,cur)")
    a("elseif cur>0 and LoadInteger(sc6_ht,h,4)<3 then")
    a("call SaveInteger(sc6_ht,h,4,LoadInteger(sc6_ht,h,4)+1)")
    a('set ok=IssuePointOrder(u,"attack",HT[cur],vkR[cur])')
    a("else")
    a("set ok=sc6_Advance(u,g,sc6_NearestNode(x,y,g))")
    a("endif")
    a("else")
    a("set u=null")
    a("return")
    a("endif")
    a("if ok then")
    a("set sc6_wdOk=sc6_wdOk+1")
    a("else")
    a("set sc6_wdFail=sc6_wdFail+1")
    a("endif")
    a("set u=null")
    a("endfunction")
    a("function sc6_WdScanCur takes nothing returns nothing")
    a("local integer k=1")
    a("loop")
    a("exitwhen k>3")
    a("call GroupEnumUnitsOfPlayer(sc6_wdGrp,Player(sc6_wdG+6*k),null)")
    a("call ForGroup(sc6_wdGrp,function sc6_WdUnit)")
    a("call GroupClear(sc6_wdGrp)")
    a("set k=k+1")
    a("endloop")
    a("endfunction")
    a("function sc6_WdScan takes integer g returns nothing")
    a("set sc6_wdG=g")
    a('call ExecuteFunc("sc6_WdScanCur")')
    a("endfunction")
    a("// alive/defeated, slot playing/empty/left, user/computer: e.g. 'alive,playing,user'")
    a("function sc6_SlotTag takes integer i returns string")
    a('local string r="alive"')
    a("local player p=Player(i)")
    a("if CuR[i] then")
    a('set r="DEFEATED"')
    a("endif")
    a("if GetPlayerSlotState(p)==PLAYER_SLOT_STATE_PLAYING then")
    a('set r=r+",playing"')
    a("elseif GetPlayerSlotState(p)==PLAYER_SLOT_STATE_LEFT then")
    a('set r=r+",left"')
    a("else")
    a('set r=r+",empty"')
    a("endif")
    a("if GetPlayerController(p)==MAP_CONTROL_COMPUTER then")
    a('set r=r+",cpu"')
    a("else")
    a('set r=r+",user"')
    a("endif")
    a("set p=null")
    a("return r")
    a("endfunction")
    a("function sc6_DiagFor takes player p returns nothing")
    a("local integer g=GetPlayerId(p)")
    a("local integer h")
    a("local string s")
    a("if g<0 or g>5 then")
    a("return")
    a("endif")
    a("set sc6_wdIdle=0")
    a("set sc6_dU=null")
    a("call sc6_WdScan(g)")
    a('set s="|cffffcc00[sc6]|r main="+I2S(IntegerTertiaryOp(sc6_mainDone,1,0))')
    a('set s=s+" trig="+I2S(sc6_trigN)+"/"+I2S(IntegerTertiaryOp(sc6_trigDone,1,0))')
    a('set s=s+" late="+I2S(IntegerTertiaryOp(sc6_lateDone,1,0))+" err="+I2S(sc6_errN)')
    a('set s=s+" orders ok="+I2S(sc6_wdOk)+" fail="+I2S(sc6_wdFail)+" idle now="+I2S(sc6_wdIdle)+" events wp="+I2S(sc6_evN)+" exit="+I2S(sc6_exN)+" spawnTag="+I2S(sc6_tagN)')
    a("call DisplayTimedTextToPlayer(p,0.,0.,60.,s)")
    a('set s="|cffffcc00[sc6]|r positions:"')
    a("set h=0")
    a("loop")
    a("exitwhen h>5")
    a('set s=s+" "+I2S(h)+"="+sc6_SlotTag(h)')
    a("set h=h+1")
    a("endloop")
    a("call DisplayTimedTextToPlayer(p,0.,0.,60.,s)")
    a("if sc6_dU!=null then")
    a("set h=GetHandleId(sc6_dU)")
    a('call DisplayTimedTextToPlayer(p,0.,0.,60.,"|cffffcc00[sc6]|r idle unit ("+I2S(R2I(GetUnitX(sc6_dU)))+","+I2S(R2I(GetUnitY(sc6_dU)))+") owner="+I2S(GetPlayerId(GetOwningPlayer(sc6_dU)))+" lane="+I2S(LoadInteger(sc6_ht,h,2))+" target="+I2S(LoadInteger(sc6_ht,h,1)-1)+" order="+I2S(GetUnitCurrentOrder(sc6_dU))+" speed="+I2S(R2I(GetUnitMoveSpeed(sc6_dU)))+" paused="+I2S(IntegerTertiaryOp(IsUnitPaused(sc6_dU),1,0)))')
    a("endif")
    a("if EYT[g]!=null then")
    a('call DisplayTimedTextToPlayer(p,0.,0.,60.,"|cffffcc00[sc6]|r bonus building ("+I2S(R2I(GetUnitX(EYT[g])))+","+I2S(R2I(GetUnitY(EYT[g])))+") planned ("+I2S(R2I(sc6_bldX[g*10+8]))+","+I2S(R2I(sc6_bldY[g*10+8]))+")")')
    a("endif")
    a('if sc6_firstPkgErr!="" then')
    a('call DisplayTimedTextToPlayer(p,0.,0.,60.,"|cffffcc00[sc6]|r first init error: "+sc6_firstPkgErr)')
    a("endif")
    a('if sc6_lastErr!="" then')
    a('call DisplayTimedTextToPlayer(p,0.,0.,60.,"|cffffcc00[sc6]|r last error: "+sc6_lastErr)')
    a("endif")
    a("set sc6_dU=null")
    a("endfunction")
    a("function sc6_Diag takes nothing returns nothing")
    a("call sc6_DiagFor(GetTriggerPlayer())")
    a("endfunction")
    a("// 1 s tick: position router for all 6 positions; 40 s after the start the diagnostics are shown once")
    a("function sc6_WdTick takes nothing returns nothing")
    a("local integer g=0")
    a("if not L7T then")
    a("return")
    a("endif")
    a("set sc6_wdTicks=sc6_wdTicks+1")
    a("loop")
    a("exitwhen g>5")
    a("call sc6_WdScan(g)")
    a("set g=g+1")
    a("endloop")
    a("if sc6_wdTicks==40 then")
    a("set g=0")
    a("loop")
    a("exitwhen g>5")
    a("if GetPlayerSlotState(Player(g))==PLAYER_SLOT_STATE_PLAYING and GetPlayerController(Player(g))==MAP_CONTROL_USER then")
    a("call sc6_DiagFor(Player(g))")
    a("endif")
    a("set g=g+1")
    a("endloop")
    a("endif")
    a("endfunction")
    a("// handle ids are reused: drop the router data of dead lane units")
    a("function sc6_OnDeath takes nothing returns nothing")
    a("call FlushChildHashtable(sc6_ht,GetHandleId(GetTriggerUnit()))")
    a("endfunction")
    a("function sc6_InitTriggers takes nothing returns nothing")
    a("local integer g=0")
    a("local integer k")
    a("local trigger t")
    a("loop")
    a("exitwhen g>5")
    a("set k=0")
    a("loop")
    a("exitwhen k>14")
    a("call sc6_RegWp(sc6_Wp(g,k))")
    a("set k=k+1")
    a("endloop")
    a("call sc6_RegWp(sc6_Corner(g))")
    a("set g=g+1")
    a("endloop")
    a(f"call sc6_RegWp({CENTER_ID})")
    a("set k=0")
    a("loop")
    a(f"exitwhen k>{len(targets) - 1}")
    a("set t=CreateTrigger()")
    a("call TriggerRegisterEnterRegion(t,sc6_FenceRegion(k),null)")
    a("call SaveInteger(sc6_ht,GetHandleId(t),0,sc6_FenceTarget(k))")
    a("call TriggerAddCondition(t,Condition(function j9A))")
    a("call TriggerAddAction(t,function sc6_OnFence)")
    a("set k=k+1")
    a("endloop")
    a("set k=1")
    a("loop")
    a("exitwhen k>12")
    a("set sc6_gateRegion[k]=sc6_GateLineRegion(k)")
    a("set k=k+1")
    a("endloop")
    a("set t=CreateTrigger()")
    a("set k=0")
    a("loop")
    a("exitwhen k>5")
    a('call TriggerRegisterPlayerChatEvent(t,Player(k),"-sc6",true)')
    a("set k=k+1")
    a("endloop")
    a("call TriggerAddAction(t,function sc6_Diag)")
    a("set t=CreateTrigger()")
    a("set k=6")
    a("loop")
    a("exitwhen k>23")
    a("call TriggerRegisterPlayerUnitEvent(t,Player(k),EVENT_PLAYER_UNIT_DEATH,null)")
    a("set k=k+1")
    a("endloop")
    a("call TriggerAddAction(t,function sc6_OnDeath)")
    a("set sc6_wdGrp=CreateGroup()")
    a("call TimerStart(CreateTimer(),1.,true,function sc6_WdTick)")
    a("set sc6_trigDone=true")
    a("set t=null")
    a("endfunction")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    lay = geo.build_layout()
    print(len(part_a(lay).splitlines()), len(part_b(lay).splitlines()))
