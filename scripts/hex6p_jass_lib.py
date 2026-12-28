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
boolean sc6_quiet=true
integer array sc6_stuck
integer array sc6_laneN
integer array sc6_idleG
unit array sc6_stuckU
unit array sc6_idleU
boolean array sc6_rpPending
boolean sc6_rpStart=false
string array sc6_rpBefore
real array sc6_fx
real array sc6_fy
group sc6_eGrp=null
player sc6_eP=null
string array sc6_bOff
integer array sc6_preN
integer sc6_unstuckN=0
integer sc6_staleN=0
unit array sc6_twr
integer sc6_idleFixN=0
boolean sc6_show=false
integer sc6_showG=-1
player sc6_showP=null
texttag array sc6_mk
integer sc6_mkN=0
integer sc6_showN=0
string sc6_src="?"
boolean sc6_wdOn=true
unit array sc6_farU
unit sc6_nsU=null
real sc6_rx=0.
real sc6_ry=0.
real sc6_nsD=0.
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
    a("// waypoint history per unit for -sc6 (source letter + waypoint id): T spawn, R region, A reached, N nearest, I idle, D 11 s reroute, U unstuck")
    a("function sc6_Hist takes unit u,string src,integer id returns nothing")
    a("local integer h=GetHandleId(u)")
    a("local string r=LoadStr(sc6_ht,h,20)")
    a("if r==null then")
    a('set r=""')
    a("endif")
    a('set r=r+src+I2S(id)+" "')
    a("if StringLength(r)>56 then")
    a("set r=SubString(r,StringLength(r)-56,StringLength(r))")
    a("endif")
    a("call SaveStr(sc6_ht,h,20,r)")
    a("endfunction")
    a("function sc6_Order takes unit u,integer id,boolean save returns nothing")
    a("if id<=0 or u==null then")
    a("return")
    a("endif")
    a("call RemoveGuardPosition(u)")
    a('call IssuePointOrder(u,"attack",HT[id],vkR[id])')
    a("call SaveInteger(sc6_ht,GetHandleId(u),3,id)")
    a("call sc6_Hist(u,sc6_src,id)")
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

    a("// handle ids of removed units are reused: router data of another unit (other owner or type) is dropped")
    a("function sc6_Stamp takes unit u returns boolean")
    a("local integer h=GetHandleId(u)")
    a("local integer o=GetPlayerId(GetOwningPlayer(u))+1")
    a("local integer t=GetUnitTypeId(u)")
    a("local boolean f=false")
    a("if HaveSavedInteger(sc6_ht,h,10) and(LoadInteger(sc6_ht,h,10)!=o or LoadInteger(sc6_ht,h,11)!=t) then")
    a("call FlushChildHashtable(sc6_ht,h)")
    a("set sc6_staleN=sc6_staleN+1")
    a("set f=true")
    a("endif")
    a("call SaveInteger(sc6_ht,h,10,o)")
    a("call SaveInteger(sc6_ht,h,11,t)")
    a("return f")
    a("endfunction")
    a("function sc6_TagLane takes unit u,integer firstWp returns nothing")
    a(f"local integer g=(firstWp-{WP_BASE})/16")
    a(f"local integer k=firstWp-{WP_BASE}-g*16")
    a(f"if u==null or firstWp<{WP_BASE} or firstWp>={CORNER_BASE} then")
    a("return")
    a("endif")
    a("call sc6_Stamp(u)")
    a("call SaveInteger(sc6_ht,GetHandleId(u),12,0)")
    a("if k==9 then")
    a("call SaveInteger(sc6_ht,GetHandleId(u),2,3)")
    a("elseif k==3 then")
    a("call SaveInteger(sc6_ht,GetHandleId(u),2,1)")
    a("elseif k==6 then")
    a("call SaveInteger(sc6_ht,GetHandleId(u),2,2)")
    a("endif")
    a("call SaveInteger(sc6_ht,GetHandleId(u),1,0)")
    a("call SaveInteger(sc6_ht,GetHandleId(u),3,firstWp)")
    a('call sc6_Hist(u,"T",firstWp)')
    a("// computer-owned units walk back to their guard position (spawn point) when idle")
    a("call RemoveGuardPosition(u)")
    a("set sc6_tagN=sc6_tagN+1")
    a("endfunction")
    a("function sc6_PreBuild takes integer g returns nothing")
    a("local group q")
    a("local unit u")
    a("local integer n=0")
    a("if g<0 or g>5 then")
    a("return")
    a("endif")
    a("set q=CreateGroup()")
    a("call GroupEnumUnitsInRange(q,sc6_bldX[g*10],sc6_bldY[g*10],900.,null)")
    a("loop")
    a("set u=FirstOfGroup(q)")
    a("exitwhen u==null")
    a("call GroupRemoveUnit(q,u)")
    a("if not IsUnitType(u,UNIT_TYPE_STRUCTURE) then")
    a("set n=n+1")
    a("endif")
    a("endloop")
    a("call DestroyGroup(q)")
    a("set sc6_preN[g]=n")
    a("set q=null")
    a("endfunction")
    a("function sc6_O takes unit u,integer i returns string")
    a("if u==null then")
    a('return "?"')
    a("endif")
    a('return I2S(R2I(GetUnitX(u)-sc6_bldX[i]))+"/"+I2S(R2I(GetUnitY(u)-sc6_bldY[i]))')
    a("endfunction")
    a("function sc6_PostBuild takes integer g,unit m,unit cw,unit ccw,unit mid,unit e returns nothing")
    a("if g<0 or g>5 then")
    a("return")
    a("endif")
    a('set sc6_bOff[g]="main "+sc6_O(m,g*10)+" cw "+sc6_O(cw,g*10+1)+" ccw "+sc6_O(ccw,g*10+2)+" mid "+sc6_O(mid,g*10+3)+" tw "+sc6_O(sc6_twr[g*4],g*10+4)+" "+sc6_O(sc6_twr[g*4+1],g*10+5)+" "+sc6_O(sc6_twr[g*4+2],g*10+6)+" "+sc6_O(sc6_twr[g*4+3],g*10+7)+" EYT "+sc6_O(e,g*10+8)')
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


RESTORE_R = 2304.0   # race terrain decoration (SetTerrainType up to 16 tiles = 2048 around the main building)
RESTORE_SPLIT = 3
# playtest 8: the race decoration does not touch the 6P forest walls (-sc6 forest before xxxx) -> no restore
RESTORE_PATHING = False


def restore_cells(layout, g):
    """Runs of 32x32 pathing cells around base g with the state of war3map.wpm (True = walkable+buildable)."""
    import math
    pk = geo.pockets(layout)
    bx, by = layout["positions"][g]["buildings"]["main"][:2]
    half = geo.HALF_WORLD
    rows = []
    j0 = int((by - RESTORE_R + half) // 32)
    j1 = int((by + RESTORE_R + half) // 32)
    for j in range(j0, j1 + 1):
        y = -half + (j + 0.5) * 32.0
        dy = y - by
        if abs(dy) > RESTORE_R:
            continue
        w = math.sqrt(RESTORE_R * RESTORE_R - dy * dy)
        i0 = int((bx - w + half) // 32)
        i1 = int((bx + w + half) // 32)
        runs = []
        for i in range(i0, i1 + 1):
            x = -half + (i + 0.5) * 32.0
            st = geo.inside_hex(x, y, geo.R_PLAYABLE) and geo.walkable(x, y, pk)
            if runs and runs[-1][2] == st and runs[-1][0] + 32.0 * runs[-1][1] == x:
                runs[-1][1] += 1
            else:
                runs.append([x, 1, st])
        rows.append((y, runs))
    return rows


def forest_probe_points(layout):
    """4 points per base in the forest next to the base (unwalkable in war3map.wpm, >= 150 from any tree)."""
    import math
    import generate_hex_layout as gen
    trees, _ = gen.place_doodads(layout, gen.read_doo(gen.DEFAULT_BASE_DOO))
    pk = geo.pockets(layout)
    out = {}
    for p in layout["positions"]:
        g = p["g"]
        pts = []
        for side in (-1.0, 1.0):
            cands = []
            for a in range(700, 2100, 32):
                for b in range(-2100, -500, 32):
                    x, y = geo.local(g, side * a, b)
                    d = math.hypot(side * a, b)
                    if not (1300 <= d <= 2000) or geo.walkable(x, y, pk):
                        continue
                    tmin = min(math.hypot(x - tx, y - ty) for tx, ty in trees if abs(tx - x) < 400 and abs(ty - y) < 400) \
                        if any(abs(tx - x) < 400 and abs(ty - y) < 400 for tx, ty in trees) else 999.0
                    if tmin >= 150:
                        cands.append((-tmin, d, x, y))
            cands.sort()
            pts += [(c[2], c[3]) for c in cands[:2]]
        out[g] = pts
    return out


def part_b(layout):
    pos = layout["positions"]
    sec = layout["sectors"]
    L = []
    a = L.append
    a("// ================= [HEX-6P] sc6 runtime part B (router, fences, gates) =================")
    a("// race terrain decoration (Lis -> SetTerrainType around the main building) re-derives the terrain pathing")
    a("// of the painted tiles; 4P walls are cliffs, the 6P forest walls only exist in war3map.wpm. Restore them.")
    a("function sc6_RpRun takes real x,real y,integer n,boolean w returns nothing")
    a("local integer i=0")
    a("loop")
    a("exitwhen i>=n")
    a("call SetTerrainPathable(x+32.*i,y,PATHING_TYPE_WALKABILITY,w)")
    a("call SetTerrainPathable(x+32.*i,y,PATHING_TYPE_BUILDABILITY,w)")
    a("set i=i+1")
    a("endloop")
    a("endfunction")
    for g in (range(6) if RESTORE_PATHING else ()):
        rows = restore_cells(layout, g)
        k = (len(rows) + RESTORE_SPLIT - 1) // RESTORE_SPLIT
        for part in range(RESTORE_SPLIT):
            a(f"function sc6_Rp{g}_{part} takes nothing returns nothing")
            for y, runs in rows[part * k:(part + 1) * k]:
                for x, n, st in runs:
                    a(f"call sc6_RpRun({jr(x)},{jr(y)},{n},{'true' if st else 'false'})")
            a("endfunction")
    fp = forest_probe_points(layout)
    a("function sc6_InitForestProbe takes nothing returns nothing")
    for g in range(6):
        for i, (x, y) in enumerate(fp[g]):
            a(f"set sc6_fx[{g * 4 + i}]={jr(x)}")
            a(f"set sc6_fy[{g * 4 + i}]={jr(y)}")
    a("endfunction")
    a("function sc6_ForestState takes integer g returns string")
    a('local string r=""')
    a("local integer i=0")
    a("loop")
    a("exitwhen i>3")
    a("if IsTerrainPathable(sc6_fx[g*4+i],sc6_fy[g*4+i],PATHING_TYPE_WALKABILITY) then")
    a('set r=r+"x"')
    a("else")
    a('set r=r+"."')
    a("endif")
    a("set i=i+1")
    a("endloop")
    a("if IsTerrainPathable(sc6_bldX[g*10+8],sc6_bldY[g*10+8],PATHING_TYPE_BUILDABILITY) then")
    a('set r=r+"-"')
    a("else")
    a('set r=r+"b"')
    a("endif")
    a("return r")
    a("endfunction")
    a("function sc6_ReapplyPathing takes integer g returns nothing")
    a("if g<0 or g>5 then")
    a("return")
    a("endif")
    a("set sc6_rpBefore[g]=sc6_ForestState(g)")
    for part in (range(RESTORE_SPLIT) if RESTORE_PATHING else ()):
        a(f'call ExecuteFunc("sc6_Rp"+I2S(g)+"_{part}")')
    a("endfunction")
    a("function sc6_RpTick takes nothing returns nothing")
    a("local integer g=0")
    a("if L7T and not sc6_rpStart then")
    a("// game start: once more for every base (all races are decorated by now)")
    a("set sc6_rpStart=true")
    a("loop")
    a("exitwhen g>5")
    a("set sc6_rpPending[g]=true")
    a("set g=g+1")
    a("endloop")
    a("set g=0")
    a("endif")
    a("loop")
    a("exitwhen g>5")
    a("if sc6_rpPending[g] then")
    a("set sc6_rpPending[g]=false")
    a("call sc6_ReapplyPathing(g)")
    a("endif")
    a("set g=g+1")
    a("endloop")
    a("endfunction")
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
    a("// at the target base: keep the attack-move on its main building (4P hQA etc. order the base rect")
    a("// centre again); no back-and-forth through the base. When the base falls the router picks the next one.")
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
    a('set sc6_src="R"')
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
    a("call sc6_Stamp(u)")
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
    a("call sc6_Hist(u,sc6_src,n)")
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
    a('set sc6_src="D"')
    a("call sc6_Advance(u,o,sc6_NearestNode(GetUnitX(u),GetUnitY(u),o))")
    a("endif")
    a("set u=null")
    a("set q=null")
    a("endfunction")
    a("// position router (every second, every lane unit of position sc6_wdG): advances units that reached")
    a("// their waypoint without a region event and gives idle units their lane again")
    a("// ---- -sc6 show: labels for waypoints, spawn points, planned buildings and the lane units of one position")
    a("function sc6_WpName takes integer id returns string")
    a("local integer g")
    a("local integer k")
    a("if id<=0 then")
    a('return "-"')
    a("endif")
    a(f"if id>={CENTER_ID} then")
    a('return "Zentrum"')
    a("endif")
    a(f"if id>={CORNER_BASE} then")
    a(f'return "Ecke"+I2S(id-{CORNER_BASE})')
    a("endif")
    a(f"set g=(id-{WP_BASE})/16")
    a(f"set k=id-{WP_BASE}-g*16")
    a("if k==0 then")
    a('return "P"+I2S(g)+" Ausgang M"')
    a("elseif k==1 then")
    a('return "P"+I2S(g)+" Ausgang L"')
    a("elseif k==2 then")
    a('return "P"+I2S(g)+" Ausgang R"')
    a("elseif k<=5 then")
    a('return "P"+I2S(g)+" L"+I2S(k-2)')
    a("elseif k<=8 then")
    a('return "P"+I2S(g)+" R"+I2S(k-5)')
    a("elseif k<=13 then")
    a('return "P"+I2S(g)+" M"+I2S(k-8)')
    a("endif")
    a('return "P"+I2S(g)+" Basis"')
    a("endfunction")
    a("function sc6_Mark takes real x,real y,string t,integer r,integer gg,integer b,boolean perm returns nothing")
    a("local texttag tt=CreateTextTag()")
    a("call SetTextTagText(tt,t,.021)")
    a("call SetTextTagPos(tt,x,y,40.)")
    a("call SetTextTagColor(tt,r,gg,b,255)")
    a("call SetTextTagVelocity(tt,0.,0.)")
    a("call SetTextTagVisibility(tt,GetLocalPlayer()==sc6_showP)")
    a("if perm then")
    a("call SetTextTagPermanent(tt,true)")
    a("set sc6_mk[sc6_mkN]=tt")
    a("set sc6_mkN=sc6_mkN+1")
    a("else")
    a("call SetTextTagPermanent(tt,false)")
    a("call SetTextTagLifespan(tt,1.1)")
    a("call SetTextTagFadepoint(tt,1.)")
    a("endif")
    a("set tt=null")
    a("endfunction")
    a("function sc6_ShowOff takes nothing returns nothing")
    a("loop")
    a("exitwhen sc6_mkN<=0")
    a("set sc6_mkN=sc6_mkN-1")
    a("call DestroyTextTag(sc6_mk[sc6_mkN])")
    a("set sc6_mk[sc6_mkN]=null")
    a("endloop")
    a("set sc6_show=false")
    a("endfunction")
    a("function sc6_MarkSpawn takes unit b,string n returns nothing")
    a("local real f")
    a("if b==null then")
    a("return")
    a("endif")
    a("set f=GetUnitFacing(b)*bj_DEGTORAD")
    a('call sc6_Mark(GetUnitX(b)+320.*Cos(f),GetUnitY(b)+320.*Sin(f),"Spawn "+n,255,220,0,true)')
    a("endfunction")
    a("function sc6_ShowOn takes player p returns nothing")
    a("local integer g=GetPlayerId(p)")
    a("local integer k=0")
    a("local integer id")
    a("if g<0 or g>5 then")
    a("return")
    a("endif")
    a("call sc6_ShowOff()")
    a("set sc6_showP=p")
    a("set sc6_showG=g")
    a("set sc6_show=true")
    a("loop")
    a("exitwhen k>13")
    a("set id=sc6_Wp(g,k)")
    a("if k>=3 then")
    a("call sc6_Mark(HT[id],vkR[id],sc6_WpName(id),0,255,255,true)")
    a("endif")
    a("set k=k+1")
    a("endloop")
    a("set id=sc6_Corner(g)")
    a("call sc6_Mark(HT[id],vkR[id],sc6_WpName(id),0,255,255,true)")
    a("set id=sc6_Corner(g-1)")
    a("call sc6_Mark(HT[id],vkR[id],sc6_WpName(id),0,255,255,true)")
    a(f'call sc6_Mark(HT[{CENTER_ID}],vkR[{CENTER_ID}],"Zentrum",0,255,255,true)')
    a('call sc6_MarkSpawn(vAR[g],"R")')
    a('call sc6_MarkSpawn(XxR[g],"L")')
    a('call sc6_MarkSpawn(o4T[g],"M")')
    a('call sc6_Mark(sc6_bldX[g*10],sc6_bldY[g*10],"Plan Haupthaus",255,255,255,true)')
    a('call sc6_Mark(sc6_bldX[g*10+1],sc6_bldY[g*10+1],"Plan Kaserne R",255,255,255,true)')
    a('call sc6_Mark(sc6_bldX[g*10+2],sc6_bldY[g*10+2],"Plan Kaserne L",255,255,255,true)')
    a('call sc6_Mark(sc6_bldX[g*10+3],sc6_bldY[g*10+3],"Plan Kaserne M",255,255,255,true)')
    a("set k=4")
    a("loop")
    a("exitwhen k>7")
    a('call sc6_Mark(sc6_bldX[g*10+k],sc6_bldY[g*10+k],"Plan Turm",190,190,255,true)')
    a("set k=k+1")
    a("endloop")
    a('call sc6_Mark(sc6_bldX[g*10+8],sc6_bldY[g*10+8],"Plan Foundation",255,0,255,true)')
    a('call DisplayTimedTextToPlayer(p,0.,0.,20.,"|cffffcc00[sc6]|r show an: blau = Wegpunkte, gelb = Spawnpunkte, weiss = geplante Gebaeude, an jeder Einheit: naechster Wegpunkt (rot = steht). -sc6 hide schaltet aus.")')
    a("endfunction")
    a("function sc6_WdCmd takes nothing returns nothing")
    a('set sc6_wdOn=GetEventPlayerChatString()=="-sc6 wd on"')
    a("if sc6_wdOn then")
    a('call DisplayTimedTextToPlayer(GetTriggerPlayer(),0.,0.,15.,"|cffffcc00[sc6]|r 1-s-Router + Anti-Stuck: AN")')
    a("else")
    a('call DisplayTimedTextToPlayer(GetTriggerPlayer(),0.,0.,15.,"|cffffcc00[sc6]|r 1-s-Router + Anti-Stuck: AUS (nur Wegpunkt-Regionen wie 4P)")')
    a("endif")
    a("endfunction")
    a("function sc6_ShowCmd takes nothing returns nothing")
    a('if GetEventPlayerChatString()=="-sc6 hide" then')
    a("if GetTriggerPlayer()==sc6_showP then")
    a("call sc6_ShowOff()")
    a("endif")
    a("else")
    a("call sc6_ShowOn(GetTriggerPlayer())")
    a("endif")
    a("endfunction")
    a("function sc6_EnemyF takes nothing returns boolean")
    a("return IsUnitEnemy(GetFilterUnit(),sc6_eP) and GetWidgetLife(GetFilterUnit())>.405 and not IsUnitHidden(GetFilterUnit())")
    a("endfunction")
    a("function sc6_EnemyNear takes unit u,real x,real y returns boolean")
    a("local boolean b")
    a("set sc6_eP=GetOwningPlayer(u)")
    a("call GroupEnumUnitsInRange(sc6_eGrp,x,y,1200.,Filter(function sc6_EnemyF))")
    a("set b=FirstOfGroup(sc6_eGrp)!=null")
    a("call GroupClear(sc6_eGrp)")
    a("return b")
    a("endfunction")
    a("// anti-stuck: a lane unit with an order that has not moved for n seconds without an enemy nearby")
    a("// 3 s: re-placed on its own spot (WC3 moves it out of buildings/crowds), 6 s: 384 towards its waypoint,")
    a("// 10 s: onto its waypoint (or the nearest routing node)")
    a("function sc6_Unstuck takes unit u,integer g,integer h,integer n,integer cur returns nothing")
    a("local real x=GetUnitX(u)")
    a("local real y=GetUnitY(u)")
    a("local real d")
    a("if cur<=0 then")
    a("set cur=sc6_NearestNode(x,y,g)")
    a("endif")
    a("if cur<=0 then")
    a("return")
    a("endif")
    a("if (HT[cur]-x)*(HT[cur]-x)+(vkR[cur]-y)*(vkR[cur]-y)>2500.*2500. then")
    a("// waypoint far away (should not happen): route again from the nearest node instead of teleporting")
    a("set cur=sc6_NearestNode(x,y,g)")
    a("if cur<=0 then")
    a("return")
    a("endif")
    a("endif")
    a("set sc6_unstuckN=sc6_unstuckN+1")
    a("if n==3 then")
    a("call SetUnitPosition(u,x,y)")
    a("elseif n==6 then")
    a("set d=SquareRoot((HT[cur]-x)*(HT[cur]-x)+(vkR[cur]-y)*(vkR[cur]-y))")
    a("if d>1. then")
    a("call SetUnitPosition(u,x+(HT[cur]-x)/d*RMinBJ(384.,d),y+(vkR[cur]-y)/d*RMinBJ(384.,d))")
    a("endif")
    a("else")
    a("call SetUnitPosition(u,HT[cur],vkR[cur])")
    a("call SaveInteger(sc6_ht,h,12,0)")
    a("endif")
    a("// re-placing can fire a waypoint region event that already set the next waypoint")
    a("if LoadInteger(sc6_ht,h,3)>0 and LoadInteger(sc6_ht,h,3)!=cur then")
    a("set cur=LoadInteger(sc6_ht,h,3)")
    a("endif")
    a("call RemoveGuardPosition(u)")
    a('call IssuePointOrder(u,"attack",HT[cur],vkR[cur])')
    a("call SaveInteger(sc6_ht,h,3,cur)")
    a('call sc6_Hist(u,"U",cur)')
    a("call SaveReal(sc6_ht,h,5,GetUnitX(u))")
    a("call SaveReal(sc6_ht,h,6,GetUnitY(u))")
    a("endfunction")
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
    a("call sc6_Stamp(u)")
    a("set cur=LoadInteger(sc6_ht,h,3)")
    a('set sc6_src="A"')
    a("if sc6_farU[g]==null and cur>0 and(x-HT[cur])*(x-HT[cur])+(y-vkR[cur])*(y-vkR[cur])>4000.*4000. then")
    a("set sc6_farU[g]=u")
    a("endif")
    a("if sc6_show and g==sc6_showG and sc6_showN<45 then")
    a("set sc6_showN=sc6_showN+1")
    a("if GetUnitCurrentOrder(u)==0 or LoadInteger(sc6_ht,h,12)>0 or LoadInteger(sc6_ht,h,13)>0 then")
    a('call sc6_Mark(x,y,"> "+sc6_WpName(cur)+" (steht)",255,60,60,false)')
    a("else")
    a('call sc6_Mark(x,y,"> "+sc6_WpName(cur),120,255,120,false)')
    a("endif")
    a("endif")
    a("// movement tracking: a unit with an order that moved less than 24 since the last tick is stuck")
    a("set sc6_laneN[g]=sc6_laneN[g]+1")
    a("if GetUnitCurrentOrder(u)!=0 and HaveSavedReal(sc6_ht,h,5) and(x-LoadReal(sc6_ht,h,5))*(x-LoadReal(sc6_ht,h,5))+(y-LoadReal(sc6_ht,h,6))*(y-LoadReal(sc6_ht,h,6))<24.*24. then")
    a("set sc6_stuck[g]=sc6_stuck[g]+1")
    a("if sc6_stuckU[g]==null then")
    a("set sc6_stuckU[g]=u")
    a("endif")
    a("if sc6_EnemyNear(u,x,y) then")
    a("call SaveInteger(sc6_ht,h,12,0)")
    a("else")
    a("call SaveInteger(sc6_ht,h,12,LoadInteger(sc6_ht,h,12)+1)")
    a("if LoadInteger(sc6_ht,h,12)==4 or LoadInteger(sc6_ht,h,12)==8 or LoadInteger(sc6_ht,h,12)>=14 then")
    a("if LoadInteger(sc6_ht,h,12)==4 then")
    a("call sc6_Unstuck(u,g,h,3,cur)")
    a("elseif LoadInteger(sc6_ht,h,12)==8 then")
    a("call sc6_Unstuck(u,g,h,6,cur)")
    a("else")
    a("call sc6_Unstuck(u,g,h,10,cur)")
    a("endif")
    a("set u=null")
    a("return")
    a("endif")
    a("endif")
    a("else")
    a("call SaveInteger(sc6_ht,h,12,0)")
    a("if GetUnitCurrentOrder(u)!=0 then")
    a("call SaveInteger(sc6_ht,h,13,0)")
    a("endif")
    a("endif")
    a("call SaveReal(sc6_ht,h,5,x)")
    a("call SaveReal(sc6_ht,h,6,y)")
    a("if cur==0 and GetUnitCurrentOrder(u)!=0 then")
    a("// lane unit without router data (fresh spawn, replaced unit, reused handle): take over right away")
    a('set sc6_src="N"')
    a("set ok=sc6_Advance(u,g,sc6_NearestNode(x,y,g))")
    a("elseif cur>0 and(x-HT[cur])*(x-HT[cur])+(y-vkR[cur])*(y-vkR[cur])<360.*360. then")
    a("if not sc6_Advance(u,g,cur) then")
    a("// end of the route (target base centre): the attack-move keeps fighting there; the waypoint stays so")
    a("// the unit is sent back to it when it is pushed away, and moves on when that base falls")
    a("set u=null")
    a("return")
    a("endif")
    a("elseif GetUnitCurrentOrder(u)==0 then")
    a("// idle again although it got orders: free it like a stuck unit (2 s re-place, 4 s 384 ahead, 6 s onto the waypoint)")
    a("if cur>0 and not sc6_EnemyNear(u,x,y) then")
    a("call SaveInteger(sc6_ht,h,13,LoadInteger(sc6_ht,h,13)+1)")
    a("if LoadInteger(sc6_ht,h,13)==3 or LoadInteger(sc6_ht,h,13)==6 or LoadInteger(sc6_ht,h,13)>=9 then")
    a("set sc6_idleFixN=sc6_idleFixN+1")
    a("if LoadInteger(sc6_ht,h,13)==3 then")
    a("call sc6_Unstuck(u,g,h,3,cur)")
    a("elseif LoadInteger(sc6_ht,h,13)==6 then")
    a("call sc6_Unstuck(u,g,h,6,cur)")
    a("else")
    a("call sc6_Unstuck(u,g,h,10,cur)")
    a("call SaveInteger(sc6_ht,h,13,0)")
    a("endif")
    a("set u=null")
    a("return")
    a("endif")
    a("endif")
    a("set sc6_wdIdle=sc6_wdIdle+1")
    a("set sc6_idleG[g]=sc6_idleG[g]+1")
    a("if sc6_idleU[g]==null then")
    a("set sc6_idleU[g]=u")
    a("endif")
    a("if cur>0 and(x-HT[cur])*(x-HT[cur])+(y-vkR[cur])*(y-vkR[cur])<700.*700. then")
    a("// idle close to the waypoint (crowd, building in the way): treat as reached")
    a("set ok=sc6_Advance(u,g,cur)")
    a("elseif cur>0 and LoadInteger(sc6_ht,h,4)<3 then")
    a("call SaveInteger(sc6_ht,h,4,LoadInteger(sc6_ht,h,4)+1)")
    a('set ok=IssuePointOrder(u,"attack",HT[cur],vkR[cur])')
    a("else")
    a('set sc6_src="I"')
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
    a("set sc6_stuck[g]=0")
    a("set sc6_laneN[g]=0")
    a("set sc6_idleG[g]=0")
    a("set sc6_stuckU[g]=null")
    a("set sc6_idleU[g]=null")
    a("set sc6_farU[g]=null")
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
    a("// engine pathing probe (IsTerrainPathable is true when the point is NOT pathable)")
    a("function sc6_Pc takes real x,real y returns string")
    a("if IsTerrainPathable(x,y,PATHING_TYPE_WALKABILITY) then")
    a('return "x"')
    a("endif")
    a('return "."')
    a("endfunction")
    a("function sc6_Bc takes real x,real y returns string")
    a("if IsTerrainPathable(x,y,PATHING_TYPE_BUILDABILITY) then")
    a('return "-"')
    a("endif")
    a('return "b"')
    a("endfunction")
    a("// lane profile of position g: n samples from local (a0,b0) in steps (da,db); per sample the number of")
    a("// blocked points among centre and +-300 across the lane (0 = open, 3 = closed)")
    a("function sc6_Profile takes integer g,real a0,real b0,real da,real db,integer n returns string")
    a('local string r=""')
    a("local integer i=0")
    a("local integer c")
    a("local real a")
    a("local real b")
    a("local real cx")
    a("local real cy")
    a("local real ox")
    a("local real oy")
    a("loop")
    a("exitwhen i>=n")
    a("set a=a0+da*i")
    a("set b=b0+db*i")
    a("set cx=sc6_bx[g]+a*sc6_tx[g]+b*sc6_ux[g]")
    a("set cy=sc6_by[g]+a*sc6_ty[g]+b*sc6_uy[g]")
    a("if db==0. then")
    a("set ox=300.*sc6_ux[g]")
    a("set oy=300.*sc6_uy[g]")
    a("else")
    a("set ox=300.*sc6_tx[g]")
    a("set oy=300.*sc6_ty[g]")
    a("endif")
    a("set c=0")
    a("if IsTerrainPathable(cx,cy,PATHING_TYPE_WALKABILITY) then")
    a("set c=c+1")
    a("endif")
    a("if IsTerrainPathable(cx+ox,cy+oy,PATHING_TYPE_WALKABILITY) then")
    a("set c=c+1")
    a("endif")
    a("if IsTerrainPathable(cx-ox,cy-oy,PATHING_TYPE_WALKABILITY) then")
    a("set c=c+1")
    a("endif")
    a("set r=r+I2S(c)")
    a("set i=i+1")
    a("endloop")
    a("return r")
    a("endfunction")
    a("function sc6_NsF takes nothing returns boolean")
    a("local unit f=GetFilterUnit()")
    a("local real d")
    a("if IsUnitType(f,UNIT_TYPE_STRUCTURE) and GetWidgetLife(f)>.405 and not IsUnitHidden(f) then")
    a("set d=(GetUnitX(f)-sc6_rx)*(GetUnitX(f)-sc6_rx)+(GetUnitY(f)-sc6_ry)*(GetUnitY(f)-sc6_ry)")
    a("if sc6_nsU==null or d<sc6_nsD then")
    a("set sc6_nsU=f")
    a("set sc6_nsD=d")
    a("endif")
    a("endif")
    a("set f=null")
    a("return false")
    a("endfunction")
    a("// nearest visible structure to (x,y): name and offset")
    a("function sc6_NearStruct takes real x,real y returns string")
    a("local group q=CreateGroup()")
    a('local string r="none"')
    a("set sc6_nsU=null")
    a("set sc6_rx=x")
    a("set sc6_ry=y")
    a("call GroupEnumUnitsInRange(q,x,y,700.,Filter(function sc6_NsF))")
    a("if sc6_nsU!=null then")
    a('set r=GetUnitName(sc6_nsU)+" "+I2S(R2I(GetUnitX(sc6_nsU)-x))+"/"+I2S(R2I(GetUnitY(sc6_nsU)-y))')
    a("endif")
    a("call DestroyGroup(q)")
    a("set q=null")
    a("set sc6_nsU=null")
    a("return r")
    a("endfunction")
    a("function sc6_Ring takes real x,real y returns string")
    a('local string r=""')
    a("local integer i=0")
    a("loop")
    a("exitwhen i>7")
    a("set r=r+sc6_Pc(x+64.*Cos(i*45.*bj_DEGTORAD),y+64.*Sin(i*45.*bj_DEGTORAD))")
    a("set i=i+1")
    a("endloop")
    a("return r")
    a("endfunction")
    a("function sc6_Off takes unit u,integer i returns string")
    a("if u==null then")
    a('return "?"')
    a("endif")
    a('return I2S(R2I(GetUnitX(u)-sc6_bldX[i]))+"/"+I2S(R2I(GetUnitY(u)-sc6_bldY[i]))')
    a("endfunction")
    a("function sc6_BuildSpot takes integer i returns string")
    a("local real x=sc6_bldX[i]")
    a("local real y=sc6_bldY[i]")
    a("return sc6_Bc(x,y)+sc6_Bc(x-112.,y-112.)+sc6_Bc(x+112.,y-112.)+sc6_Bc(x-112.,y+112.)+sc6_Bc(x+112.,y+112.)")
    a("endfunction")
    # lane units per team bot: total / without order, plus slot state and alliance to the human
    a("function sc6_OwnerStat takes integer g returns string")
    a('local string s="|cffffcc00[sc6]|r team bots (Einheiten/ohne Befehl)"')
    a("local group sc6v_grp=CreateGroup()")
    a("local unit sc6v_u")
    a("local integer sc6v_k=1")
    a("local integer sc6v_n")
    a("local integer sc6v_i")
    a("local player sc6v_b")
    a("if g<0 or g>5 then")
    a("call DestroyGroup(sc6v_grp)")
    a("set sc6v_grp=null")
    a("return s")
    a("endif")
    a("loop")
    a("exitwhen sc6v_k>3")
    a("set sc6v_b=Player(g+6*sc6v_k)")
    a("set sc6v_n=0")
    a("set sc6v_i=0")
    a("call GroupEnumUnitsOfPlayer(sc6v_grp,sc6v_b,null)")
    a("loop")
    a("set sc6v_u=FirstOfGroup(sc6v_grp)")
    a("exitwhen sc6v_u==null")
    a("call GroupRemoveUnit(sc6v_grp,sc6v_u)")
    a("if GetWidgetLife(sc6v_u)>.405 and not IsUnitType(sc6v_u,UNIT_TYPE_STRUCTURE) then")
    a("set sc6v_n=sc6v_n+1")
    a("if GetUnitCurrentOrder(sc6v_u)==0 then")
    a("set sc6v_i=sc6v_i+1")
    a("endif")
    a("endif")
    a("endloop")
    a('set s=s+" p"+I2S(g+6*sc6v_k)+" "+I2S(sc6v_n)+"/"+I2S(sc6v_i)')
    a("if GetPlayerSlotState(sc6v_b)==PLAYER_SLOT_STATE_PLAYING then")
    a('set s=s+" da"')
    a("else")
    a('set s=s+" FEHLT"')
    a("endif")
    a("if IsPlayerAlly(sc6v_b,Player(g)) and IsPlayerAlly(sc6v_b,Player(g+6)) then")
    a('set s=s+" verb."')
    a("else")
    a('set s=s+" FEIND"')
    a("endif")
    a("set sc6v_k=sc6v_k+1")
    a("endloop")
    a("call DestroyGroup(sc6v_grp)")
    a("set sc6v_grp=null")
    a("set sc6v_b=null")
    a("return s")
    a("endfunction")
    a("function sc6_Probe takes player p,integer g returns nothing")
    a("local string s")
    a("local unit u")
    a("local unit b")
    a("local integer k=1")
    a("local real f")
    a("local integer h")
    a("local integer cur")
    a('call DisplayTimedTextToPlayer(p,0.,0.,90.,"|cffffcc00[sc6]|r walk CCW "+sc6_Profile(g,-400.,0.,-200.,0.,18)+" CW "+sc6_Profile(g,400.,0.,200.,0.,18))')
    a('call DisplayTimedTextToPlayer(p,0.,0.,90.,"|cffffcc00[sc6]|r walk centre "+sc6_Profile(g,0.,-400.,0.,-300.,19)+" forest before "+sc6_rpBefore[g]+" now "+sc6_ForestState(g))')
    a('set s="|cffffcc00[sc6]|r spawn"')
    a("loop")
    a("exitwhen k>3")
    a("if k==1 then")
    a("set b=vAR[g]")
    a("elseif k==2 then")
    a("set b=XxR[g]")
    a("else")
    a("set b=o4T[g]")
    a("endif")
    a("if b!=null then")
    a("set f=GetUnitFacing(b)*bj_DEGTORAD")
    a('set s=s+" "+sc6_Pc(GetUnitX(b)+288.*Cos(f),GetUnitY(b)+288.*Sin(f))+sc6_Pc(GetUnitX(b)+320.*Cos(f),GetUnitY(b)+320.*Sin(f))+sc6_Pc(GetUnitX(b)+352.*Cos(f),GetUnitY(b)+352.*Sin(f))')
    a("endif")
    a("set k=k+1")
    a("endloop")
    a('set s=s+" base off main "+sc6_Off(EQ[g],g*10)+" cw "+sc6_Off(vAR[g],g*10+1)+" ccw "+sc6_Off(XxR[g],g*10+2)+" mid "+sc6_Off(o4T[g],g*10+3)')
    a('set s=s+" build EYT "+sc6_BuildSpot(g*10+8)+" L3T "+sc6_BuildSpot(g*10+9)')
    a("call DisplayTimedTextToPlayer(p,0.,0.,90.,s)")
    a('call DisplayTimedTextToPlayer(p,0.,0.,90.,"|cffffcc00[sc6]|r built off "+sc6_bOff[g]+" units near before "+I2S(sc6_preN[g])+" unstuck "+I2S(sc6_unstuckN)+" idlefix "+I2S(sc6_idleFixN)+" stale "+I2S(sc6_staleN))')
    a("if sc6_idleU[g]!=null and GetWidgetLife(sc6_idleU[g])>.405 then")
    a('call DisplayTimedTextToPlayer(p,0.,0.,90.,"|cffffcc00[sc6]|r idle ("+I2S(R2I(GetUnitX(sc6_idleU[g])))+","+I2S(R2I(GetUnitY(sc6_idleU[g])))+") "+GetUnitName(sc6_idleU[g])+" ring "+sc6_Ring(GetUnitX(sc6_idleU[g]),GetUnitY(sc6_idleU[g]))+" near "+sc6_NearStruct(GetUnitX(sc6_idleU[g]),GetUnitY(sc6_idleU[g])))')
    a("endif")
    a('set s="|cffffcc00[sc6]|r lane units "+I2S(sc6_laneN[g])+" stuck "+I2S(sc6_stuck[g])+" idle "+I2S(sc6_idleG[g])')
    a("set u=sc6_stuckU[g]")
    a("if u!=null and GetWidgetLife(u)>.405 then")
    a("set h=GetHandleId(u)")
    a("set cur=LoadInteger(sc6_ht,h,3)")
    a('set s=s+" | stuck ("+I2S(R2I(GetUnitX(u)))+","+I2S(R2I(GetUnitY(u)))+") p"+I2S(GetPlayerId(GetOwningPlayer(u)))+" lane "+I2S(LoadInteger(sc6_ht,h,2))+" order "+I2S(GetUnitCurrentOrder(u))+" wp "+I2S(cur)')
    a("if cur>0 then")
    a('set s=s+" dist "+I2S(R2I(SquareRoot((GetUnitX(u)-HT[cur])*(GetUnitX(u)-HT[cur])+(GetUnitY(u)-vkR[cur])*(GetUnitY(u)-vkR[cur]))))')
    a("endif")
    a('set s=s+" ring "+sc6_Ring(GetUnitX(u),GetUnitY(u))+" here "+sc6_Pc(GetUnitX(u),GetUnitY(u))+" near "+sc6_NearStruct(GetUnitX(u),GetUnitY(u))')
    a("endif")
    a("call DisplayTimedTextToPlayer(p,0.,0.,90.,s)")
    a("if u!=null then")
    a('call DisplayTimedTextToPlayer(p,0.,0.,90.,"|cffffcc00[sc6]|r stuck hist "+LoadStr(sc6_ht,GetHandleId(u),20))')
    a("endif")
    a("if sc6_idleU[g]!=null then")
    a('call DisplayTimedTextToPlayer(p,0.,0.,90.,"|cffffcc00[sc6]|r idle hist "+LoadStr(sc6_ht,GetHandleId(sc6_idleU[g]),20))')
    a("endif")
    a("set u=sc6_farU[g]")
    a("if u!=null and GetWidgetLife(u)>.405 then")
    a("set h=GetHandleId(u)")
    a('call DisplayTimedTextToPlayer(p,0.,0.,90.,"|cffffcc00[sc6]|r far ("+I2S(R2I(GetUnitX(u)))+","+I2S(R2I(GetUnitY(u)))+") p"+I2S(GetPlayerId(GetOwningPlayer(u)))+" "+GetUnitName(u)+" lane "+I2S(LoadInteger(sc6_ht,h,2))+" wp "+I2S(LoadInteger(sc6_ht,h,3))+" hist "+LoadStr(sc6_ht,h,20))')
    a("endif")
    a('set s="|cffffcc00[sc6]|r bots "')
    a("set k=6")
    a("loop")
    a("exitwhen k>23")
    a("if GetPlayerSlotState(Player(k))==PLAYER_SLOT_STATE_PLAYING then")
    a('set s=s+"p"')
    a("else")
    a('set s=s+"-"')
    a("endif")
    a("if GetPlayerController(Player(k))==MAP_CONTROL_COMPUTER then")
    a('set s=s+"c"')
    a("else")
    a('set s=s+"u"')
    a("endif")
    a("set k=k+1")
    a("endloop")
    a("call DisplayTimedTextToPlayer(p,0.,0.,90.,s)")
    a("call DisplayTimedTextToPlayer(p,0.,0.,90.,sc6_OwnerStat(g))")
    a("set u=null")
    a("set b=null")
    a("endfunction")
    a("function sc6_DiagFor takes player p returns nothing")
    a("local integer g=GetPlayerId(p)")
    a("local integer h")
    a("local string s")
    a("if g<0 or g>5 then")
    a("return")
    a("endif")
    a("set sc6_dU=sc6_idleU[g]")
    a('set s="|cffffcc00[sc6] T13|r main="+I2S(IntegerTertiaryOp(sc6_mainDone,1,0))')
    a('set s=s+" trig="+I2S(sc6_trigN)+"/"+I2S(IntegerTertiaryOp(sc6_trigDone,1,0))')
    a('set s=s+" late="+I2S(IntegerTertiaryOp(sc6_lateDone,1,0))+" err="+I2S(sc6_errN)')
    a('set s=s+" orders ok="+I2S(sc6_wdOk)+" fail="+I2S(sc6_wdFail)+" idle now="+I2S(sc6_idleG[g])+" events wp="+I2S(sc6_evN)+" exit="+I2S(sc6_exN)+" spawnTag="+I2S(sc6_tagN)')
    a("call DisplayTimedTextToPlayer(p,0.,0.,60.,s)")
    a("if sc6_dU!=null then")
    a("set h=GetHandleId(sc6_dU)")
    a('call DisplayTimedTextToPlayer(p,0.,0.,60.,"|cffffcc00[sc6]|r idle unit ("+I2S(R2I(GetUnitX(sc6_dU)))+","+I2S(R2I(GetUnitY(sc6_dU)))+") owner="+I2S(GetPlayerId(GetOwningPlayer(sc6_dU)))+" lane="+I2S(LoadInteger(sc6_ht,h,2))+" target="+I2S(LoadInteger(sc6_ht,h,1)-1)+" order="+I2S(GetUnitCurrentOrder(sc6_dU))+" speed="+I2S(R2I(GetUnitMoveSpeed(sc6_dU)))+" paused="+I2S(IntegerTertiaryOp(IsUnitPaused(sc6_dU),1,0)))')
    a("endif")
    a("if L3T[g]!=null then")
    a('call DisplayTimedTextToPlayer(p,0.,0.,60.,"|cffffcc00[sc6]|r 2nd bonus building ("+I2S(R2I(GetUnitX(L3T[g])))+","+I2S(R2I(GetUnitY(L3T[g])))+") planned ("+I2S(R2I(sc6_bldX[g*10+9]))+","+I2S(R2I(sc6_bldY[g*10+9]))+")")')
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
    a("call sc6_Probe(p,g)")
    a("endfunction")
    a("function sc6_Diag takes nothing returns nothing")
    a("call sc6_DiagFor(GetTriggerPlayer())")
    a("endfunction")
    a("// 1 s tick: position router for all 6 positions (no automatic on-screen output; -sc6 shows the diagnostics)")
    a("function sc6_WdTick takes nothing returns nothing")
    a("local integer g=0")
    a("if not L7T then")
    a("return")
    a("endif")
    a("if not sc6_wdOn then")
    a("// -sc6 wd off: only the 4P mechanics (region waypoints + 11 s idle reroute) steer the units")
    a("return")
    a("endif")
    a("set sc6_wdTicks=sc6_wdTicks+1")
    a("set sc6_showN=0")
    a("loop")
    a("exitwhen g>5")
    a("call sc6_WdScan(g)")
    a("set g=g+1")
    a("endloop")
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
    a("set k=0")
    a("loop")
    a("exitwhen k>5")
    a('call TriggerRegisterPlayerChatEvent(t,Player(k),"-sc6 show",true)')
    a('call TriggerRegisterPlayerChatEvent(t,Player(k),"-sc6 hide",true)')
    a("set k=k+1")
    a("endloop")
    a("call TriggerAddAction(t,function sc6_ShowCmd)")
    a("set t=CreateTrigger()")
    a("set k=0")
    a("loop")
    a("exitwhen k>5")
    a('call TriggerRegisterPlayerChatEvent(t,Player(k),"-sc6 wd on",true)')
    a('call TriggerRegisterPlayerChatEvent(t,Player(k),"-sc6 wd off",true)')
    a("set k=k+1")
    a("endloop")
    a("call TriggerAddAction(t,function sc6_WdCmd)")
    a("set t=CreateTrigger()")
    a("set k=6")
    a("loop")
    a("exitwhen k>23")
    a("call TriggerRegisterPlayerUnitEvent(t,Player(k),EVENT_PLAYER_UNIT_DEATH,null)")
    a("set k=k+1")
    a("endloop")
    a("call TriggerAddAction(t,function sc6_OnDeath)")
    a("set sc6_wdGrp=CreateGroup()")
    a("set sc6_eGrp=CreateGroup()")
    a("call TimerStart(CreateTimer(),1.,true,function sc6_WdTick)")
    a("call sc6_InitForestProbe()")
    if RESTORE_PATHING:
        a("call TimerStart(CreateTimer(),.25,true,function sc6_RpTick)")
    a("set sc6_trigDone=true")
    a("set t=null")
    a("endfunction")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    lay = geo.build_layout()
    print(len(part_a(lay).splitlines()), len(part_b(lay).splitlines()))
