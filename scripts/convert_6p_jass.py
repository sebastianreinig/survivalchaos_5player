#!/usr/bin/env python3
"""Complete structural 4-player -> 6-player Flat-Top Hexagon converter for war3map.j.

Implements the Survival Chaos Reborn v1.59c 6P Hexagon architecture:
  - 24/24 playable slots (stride 6): Human 0..5, Left 6..11, Center 12..17, Right 18..23
  - Refactored helper players (zero collision with slots 16..23):
      * BsR  -> Player(bj_PLAYER_NEUTRAL_EXTRA)   [26] (+ hostile loop extended 0..23)
      * Edm  -> Player(PLAYER_NEUTRAL_PASSIVE)    [27]
      * c3A  -> Player(PLAYER_NEUTRAL_PASSIVE)    [27]
      * QeT  -> Player(PLAYER_NEUTRAL_PASSIVE)    [27]
      * Fog  -> Player(0..5)
      * FLO  -> false
  - Fixes all 3 JASS ordering/constant issues for clean pjass 3.0 & 1.29 compiles:
      * Inserts sc_h6_* helpers AFTER top-level native declarations (native UnitAlive)
      * Defines data-driven 6P Srs() BEFORE sc_h6_OnArenaEnter (original lower Srs removed)
      * Uses bj_PLAYER_NEUTRAL_EXTRA instead of undeclared PLAYER_NEUTRAL_EXTRA
  - Disables all 57 conflicting old 4P waypoint enter-region triggers inside G3m()
  - Converts all stride-4 Player(...) bot formulas to stride-6 (incl. L207482 upA loop)
  - Replaces the 4 hardcoded base branches in Lis() with ONE unified 6-corner rotated builder
  - Extends JNA, ehu, SNs, b7A, Mws, aRm, jfA, w9s, pUd, ZMs (all 4 modes, autopick,
    44 player loops, LKT Multiboard 5->7 cols), eus, SVs (defeat/rank/redirect), yws,
    jKT=6/Nj=6, and rVs<6/c2s<6 to all 6 players

NEVER modifies map/base/ or map/extract/. Outputs to map/work/hex6p_reforged/war3map.j.
"""

import argparse
import json
import os
import re
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
DEFAULT_IN = os.path.join(REPO_ROOT, "map", "extract", "war3map.j")
DEFAULT_LAYOUT = os.path.join(REPO_ROOT, "docs", "hex_6p_layout.json")
DEFAULT_OUT = os.path.join(REPO_ROOT, "map", "work", "hex6p_reforged", "war3map.j")
DEFAULT_REPORT = os.path.join(REPO_ROOT, "docs", "hex_6p_jass_patch_report.json")


def _fmt_real(v):
    s = f"{float(v):.1f}"
    return s if "." in s else f"{s}."


def build_h6_globals():
    return "\n".join([
        "// [HEX-6P] 6-player Flat-Top Hexagon globals (24/24 stride-6)",
        "player sc_h6_p4=null",
        "player sc_h6_p5=null",
        "player array sc_h6_p",
        "player array sc_h6_cp",
        "real array sc_h6_bx",
        "real array sc_h6_by",
        "real array sc_h6_sx",
        "real array sc_h6_sy",
        "real array sc_h6_wpx",
        "real array sc_h6_wpy",
        "rect array sc_h6_base",
        "rect array sc_h6_spawn",
        "rect array sc_h6_wp",
        "rect sc_h6_arena=null",
        "integer array sc_h6_pool",
        "hashtable sc_h6_ht=null",
    ])


def build_h6_functions(layout):
    lines = [
        "// [HEX-6P] Initialize 6-player Flat-Top Hexagon geometry & corner tables",
        "function sc_h6_Init takes nothing returns nothing",
        "local integer i=0",
        "local integer j=0",
        "local integer tmp=0",
        "set sc_h6_ht=InitHashtable()",
    ]
    ar = layout["hexagon"]["arena_rect"]
    lines.append(
        f"set sc_h6_arena=Rect({_fmt_real(ar['min_x'])},{_fmt_real(ar['min_y'])},{_fmt_real(ar['max_x'])},{_fmt_real(ar['max_y'])})"
    )
    for p in layout["players"]:
        pid = p["player_id"]
        bx, by = p["base_center"]
        br = p["base_rect"]
        lines.append(f"set sc_h6_bx[{pid}]={_fmt_real(bx)}")
        lines.append(f"set sc_h6_by[{pid}]={_fmt_real(by)}")
        lines.append(
            f"set sc_h6_base[{pid}]=Rect({_fmt_real(br['min_x'])},{_fmt_real(br['min_y'])},{_fmt_real(br['max_x'])},{_fmt_real(br['max_y'])})"
        )
        for lane_idx, lane_key in enumerate(("left", "center", "right")):
            sp = p["spawns"][lane_key]
            idx = pid * 3 + lane_idx
            lines.append(f"set sc_h6_sx[{idx}]={_fmt_real(sp['center'][0])}")
            lines.append(f"set sc_h6_sy[{idx}]={_fmt_real(sp['center'][1])}")
            lines.append(
                f"set sc_h6_spawn[{idx}]=Rect({_fmt_real(sp['min_x'])},{_fmt_real(sp['min_y'])},{_fmt_real(sp['max_x'])},{_fmt_real(sp['max_y'])})"
            )
            wp_key = "center_to_arena" if lane_key == "center" else lane_key
            for w_idx, wr in enumerate(p["waypoints"][wp_key]):
                wi = idx * 3 + w_idx
                lines.append(f"set sc_h6_wpx[{wi}]={_fmt_real(wr['center'][0])}")
                lines.append(f"set sc_h6_wpy[{wi}]={_fmt_real(wr['center'][1])}")
                lines.append(
                    f"set sc_h6_wp[{wi}]=Rect({_fmt_real(wr['min_x'])},{_fmt_real(wr['min_y'])},{_fmt_real(wr['max_x'])},{_fmt_real(wr['max_y'])})"
                )
    lines += [
        "loop",
        "exitwhen i>5",
        "set sc_h6_pool[i]=i",
        "set sc_h6_p[i]=Player(i)",
        "set sc_h6_cp[i]=Player(i)",
        "set i=i+1",
        "endloop",
        "set i=5",
        "loop",
        "exitwhen i<=0",
        "set j=GetRandomInt(0,i)",
        "set tmp=sc_h6_pool[i]",
        "set sc_h6_pool[i]=sc_h6_pool[j]",
        "set sc_h6_pool[j]=tmp",
        "set i=i-1",
        "endloop",
        "endfunction",
        "function sc_h6_CornerOf takes player p returns integer",
        "local integer i=0",
        "loop",
        "exitwhen i>5",
        "if sc_h6_cp[i]==p then",
        "return i",
        "endif",
        "set i=i+1",
        "endloop",
        "return -1",
        "endfunction",
        "function sc_h6_CornerOfAngle takes integer ang returns integer",
        "if ang==180 then",
        "return 0",
        "elseif ang==240 then",
        "return 1",
        "elseif ang==300 then",
        "return 2",
        "elseif ang==0 then",
        "return 3",
        "elseif ang==60 then",
        "return 4",
        "elseif ang==120 then",
        "return 5",
        "endif",
        "return 0",
        "endfunction",
        "function sc_h6_IsHumanCorner takes player p returns boolean",
        "local integer pid=GetPlayerId(p)",
        "return p!=null and pid>=0 and pid<=5",
        "endfunction",
        "function sc_h6_CornerName takes integer pos returns string",
        "if pos==0 then",
        'return "East Player"',
        "elseif pos==1 then",
        'return "NE Player"',
        "elseif pos==2 then",
        'return "NW Player"',
        "elseif pos==3 then",
        'return "West Player"',
        "elseif pos==4 then",
        'return "SW Player"',
        "elseif pos==5 then",
        'return "SE Player"',
        "endif",
        'return "Player"',
        "endfunction",
        "function sc_h6_CornerAngle takes integer pos returns integer",
        "if pos==0 then",
        "return 180",
        "elseif pos==1 then",
        "return 240",
        "elseif pos==2 then",
        "return 300",
        "elseif pos==3 then",
        "return 0",
        "elseif pos==4 then",
        "return 60",
        "elseif pos==5 then",
        "return 120",
        "endif",
        "return 0",
        "endfunction",
        "// [HEX-6P] Overwrite legacy 4-corner base/arena entries with 6-corner Hexagon coords",
        "function sc_h6_SyncBaseRects takes nothing returns nothing",
        "local integer i=0",
        "loop",
        "exitwhen i>5",
        "set HgT[53+i]=sc_h6_base[i]",
        "set HT[53+i]=sc_h6_bx[i]",
        "set vkR[53+i]=sc_h6_by[i]",
        "set i=i+1",
        "endloop",
        "set gaT=sc_h6_arena",
        "set HgT[61]=sc_h6_arena",
        "set HT[61]=0.",
        "set vkR[61]=0.",
        "endfunction",
        "// [HEX-6P] Data-driven 6-player Hexagon arena redirector (placed before sc_h6_OnArenaEnter)",
        "function Srs takes unit yrs,rect brs returns nothing",
        "local integer array alive",
        "local integer count=0",
        "local integer i=0",
        "local integer ownerP=GVR[GetPlayerId(GetOwningPlayer(yrs))]",
        "local integer pick",
        "local integer target",
        "loop",
        "exitwhen i>5",
        "if (not CuR[i]) and i!=ownerP then",
        "set alive[count]=i",
        "set count=count+1",
        "endif",
        "set i=i+1",
        "endloop",
        "if count==0 then",
        "set i=0",
        "loop",
        "exitwhen i>5",
        "if not CuR[i] then",
        "set alive[count]=i",
        "set count=count+1",
        "endif",
        "set i=i+1",
        "endloop",
        "endif",
        "if count==0 then",
        "return",
        "endif",
        "set pick=alive[GetRandomInt(0,count-1)]",
        "set target=53+pick",
        'call IssuePointOrder(yrs,"attack",sc_h6_bx[pick],sc_h6_by[pick])',
        "call SaveInteger(yYT,GetHandleId(yrs),$6d6f7665,target)",
        "endfunction",
        "// [HEX-6P] Shared enter-region callback for all 18 spawns & 54 waypoints",
        "function sc_h6_OnWpEnter takes nothing returns nothing",
        "local trigger t=GetTriggeringTrigger()",
        "local unit u=GetEnteringUnit()",
        "local integer tid=GetHandleId(t)",
        "local integer reqOwner=LoadInteger(sc_h6_ht,tid,0)",
        "if u!=null and GetPlayerId(GetOwningPlayer(u))==reqOwner then",
        'call IssuePointOrder(u,"attack",LoadReal(sc_h6_ht,tid,1),LoadReal(sc_h6_ht,tid,2))',
        "call SaveInteger(yYT,GetHandleId(u),$6d6f7665,LoadInteger(sc_h6_ht,tid,3))",
        "endif",
        "set u=null",
        "set t=null",
        "endfunction",
        "// [HEX-6P] Shared center-arena callback routing survivors to alive enemies",
        "function sc_h6_OnArenaEnter takes nothing returns nothing",
        "local unit u=GetEnteringUnit()",
        "if u!=null then",
        "call Srs(u,sc_h6_arena)",
        "endif",
        "set u=null",
        "endfunction",
        "function sc_h6_RegWp takes rect r,integer ownerSlot,real tx,real ty,integer targetId returns nothing",
        "local trigger t=CreateTrigger()",
        "local region rg=CreateRegion()",
        "local integer tid=GetHandleId(t)",
        "call RegionAddRect(rg,r)",
        "call TriggerRegisterEnterRegion(t,rg,null)",
        "call SaveInteger(sc_h6_ht,tid,0,ownerSlot)",
        "call SaveReal(sc_h6_ht,tid,1,tx)",
        "call SaveReal(sc_h6_ht,tid,2,ty)",
        "call SaveInteger(sc_h6_ht,tid,3,targetId)",
        "call TriggerAddAction(t,function sc_h6_OnWpEnter)",
        "set t=null",
        "set rg=null",
        "endfunction",
        "// [HEX-6P] Register 18 spawn + 54 waypoint + 1 center-arena trigger",
        "function sc_h6_InitLaneTriggers takes nothing returns nothing",
        "local integer p=0",
        "local integer lane=0",
        "local integer idx=0",
        "local integer ownerSlot=0",
        "local integer tgtP=0",
        "local real fx=0.",
        "local real fy=0.",
        "local integer fid=0",
        "local trigger at=CreateTrigger()",
        "local region arg=CreateRegion()",
        "call RegionAddRect(arg,sc_h6_arena)",
        "call TriggerRegisterEnterRegion(at,arg,null)",
        "call TriggerAddAction(at,function sc_h6_OnArenaEnter)",
        "set at=null",
        "set arg=null",
        "loop",
        "exitwhen p>5",
        "set lane=0",
        "loop",
        "exitwhen lane>2",
        "set idx=p*3+lane",
        "set ownerSlot=p+(lane+1)*6",
        "if lane==0 then",
        "set tgtP=ModuloInteger(p+1,6)",
        "set fx=sc_h6_bx[tgtP]",
        "set fy=sc_h6_by[tgtP]",
        "set fid=53+tgtP",
        "elseif lane==1 then",
        "set fx=0.",
        "set fy=0.",
        "set fid=61",
        "else",
        "set tgtP=ModuloInteger(p+5,6)",
        "set fx=sc_h6_bx[tgtP]",
        "set fy=sc_h6_by[tgtP]",
        "set fid=53+tgtP",
        "endif",
        "call sc_h6_RegWp(sc_h6_spawn[idx],ownerSlot,sc_h6_wpx[idx*3],sc_h6_wpy[idx*3],100+idx*3)",
        "call sc_h6_RegWp(sc_h6_wp[idx*3],ownerSlot,sc_h6_wpx[idx*3+1],sc_h6_wpy[idx*3+1],100+idx*3+1)",
        "call sc_h6_RegWp(sc_h6_wp[idx*3+1],ownerSlot,sc_h6_wpx[idx*3+2],sc_h6_wpy[idx*3+2],100+idx*3+2)",
        "call sc_h6_RegWp(sc_h6_wp[idx*3+2],ownerSlot,fx,fy,fid)",
        "set lane=lane+1",
        "endloop",
        "set p=p+1",
        "endloop",
        "endfunction",
    ]
    return "\n".join(lines)


def build_config_fn(layout):
    lines = [
        "function config takes nothing returns nothing",
        "local integer i=0",
        "local integer j=0",
        "local integer k=0",
        "local integer a=0",
        "local integer b=0",
        "// [HEX-6P] 24/24 stride-6 Flat-Top Hexagon configuration",
        'call SetMapName("|cFF00FF00Survival Chaos Reborn v1.59c [6P Hex]|r")',
        'call SetMapDescription("Join us for feedback: https://discord.gg/y9JuVjhJZA |n|nSite: https://w3battle.net")',
        "call SetPlayers(24)",
        "call SetTeams(24)",
        "call SetGamePlacement(MAP_PLACEMENT_TEAMS_TOGETHER)",
    ]
    for role_key in ("human", "bot_left", "bot_center", "bot_right"):
        for p in layout["players"]:
            slot = p["slots"][role_key]
            bx, by = p["base_center"]
            lines.append(f"call DefineStartLocation({slot},{_fmt_real(bx)},{_fmt_real(by)})")
    for p in layout["players"]:
        s = p["slots"]["human"]
        lines += [
            f"call SetPlayerStartLocation(Player({s}),{s})",
            f"call ForcePlayerStartLocation(Player({s}),{s})",
            f"call SetPlayerColor(Player({s}),ConvertPlayerColor({s}))",
            f"call SetPlayerRacePreference(Player({s}),RACE_PREF_RANDOM)",
            f"call SetPlayerRaceSelectable(Player({s}),true)",
            f"call SetPlayerController(Player({s}),MAP_CONTROL_USER)",
        ]
    for role_key in ("bot_left", "bot_center", "bot_right"):
        for p in layout["players"]:
            s = p["slots"][role_key]
            lines += [
                f"call SetPlayerStartLocation(Player({s}),{s})",
                f"call ForcePlayerStartLocation(Player({s}),{s})",
                f"call SetPlayerColor(Player({s}),ConvertPlayerColor({s}))",
                f"call SetPlayerRacePreference(Player({s}),RACE_PREF_HUMAN)",
                f"call SetPlayerRaceSelectable(Player({s}),false)",
                f"call SetPlayerController(Player({s}),MAP_CONTROL_COMPUTER)",
            ]
    lines += [
        "set i=0",
        "loop",
        "exitwhen i>5",
        "set j=0",
        "loop",
        "exitwhen j>3",
        "set a=i+j*6",
        "call SetPlayerTeam(Player(a),i)",
        "call SetPlayerState(Player(a),PLAYER_STATE_ALLIED_VICTORY,1)",
        "set k=0",
        "loop",
        "exitwhen k>3",
        "if j!=k then",
        "set b=i+k*6",
        "call SetPlayerAllianceStateAllyBJ(Player(a),Player(b),true)",
        "call SetPlayerAlliance(Player(a),Player(b),ALLIANCE_SHARED_VISION,true)",
        "endif",
        "set k=k+1",
        "endloop",
        "set j=j+1",
        "endloop",
        "set i=i+1",
        "endloop",
        "set i=0",
        "loop",
        "exitwhen i>23",
        "call SetStartLocPrioCount(i,0)",
        "call SetEnemyStartLocPrioCount(i,0)",
        "set i=i+1",
        "endloop",
        "endfunction",
    ]
    return "\n".join(lines)


def build_b3a_fn():
    return "\n".join([
        "function b3A takes nothing returns nothing",
        "local integer y3A=0",
        "// [HEX-6P] Stride-6 bot mapping (Human 0..5, Left 6..11, Center 12..17, Right 18..23)",
        "loop",
        "exitwhen y3A>5",
        "set NAR[y3A]=y3A",
        "set DvR[y3A]=Player(y3A+6)",
        "set HtR[y3A]=Player(y3A+12)",
        "set NSR[y3A]=Player(y3A+18)",
        "set y3A=y3A+1",
        "endloop",
        "set y3A=0",
        "loop",
        "exitwhen y3A>23",
        "set GVR[y3A]=ModuloInteger(y3A,6)",
        "set ZUR[y3A]=Player(GVR[y3A])",
        "set y3A=y3A+1",
        "endloop",
        "endfunction",
    ])


def replace_exact_once(text, old, new, label, log):
    cnt = text.count(old)
    if cnt != 1:
        raise RuntimeError(f"Expected exactly 1 match for [{label}], found {cnt}")
    log.append({"patch": label, "count": 1})
    return text.replace(old, new, 1)


def replace_fn_body(text, fn_name, new_fn, log):
    m = re.search(rf"(?m)^function {re.escape(fn_name)} takes [^\n]+\n.*?^endfunction", text, re.S)
    if not m:
        raise RuntimeError(f"Could not locate function {fn_name}")
    log.append({"patch": f"replace_fn:{fn_name}", "count": 1})
    return text[: m.start()] + new_fn + text[m.end() :]


def remove_fn_body(text, fn_name, log):
    m = re.search(rf"(?m)^function {re.escape(fn_name)} takes [^\n]+\n.*?^endfunction\n?", text, re.S)
    if not m:
        raise RuntimeError(f"Could not locate function {fn_name} to remove")
    log.append({"patch": f"remove_fn:{fn_name}", "count": 1})
    return text[: m.start()] + text[m.end() :]


def _patch_g3m_disable_old_wp(text, log):
    """Disables the 57 old 4-player waypoint enter-region triggers inside G3m()."""
    m = re.search(r"(?ms)^function G3m takes nothing returns boolean\n.*?^endfunction", text)
    if not m:
        raise RuntimeError("Could not locate function G3m")
    body = m.group(0)
    new_body, cnt = re.subn(
        r"(?m)^call TriggerRegisterEnterRegion\(C3m,x3m,null\)$",
        "// [HEX-6P] disabled old 4P waypoint trigger",
        body,
    )
    if cnt < 50:
        raise RuntimeError(f"Expected ~57 TriggerRegisterEnterRegion lines in G3m, found {cnt}")
    log.append({"patch": "disable_old_4p_wp_triggers_in_G3m", "count": cnt})
    return text[: m.start()] + new_body + text[m.end() :]


def _patch_lis_unified_6p_base(text, log):
    """Replaces the 4 hardcoded 90/0/270/180 base branches in Lis() with one rotated 6P builder."""
    m = re.search(
        r"(?ms)(if gl\[xis\]==90 then\n.*?set Zis=EYT\[xis\]\ncall ShowUnit\(Zis,false\)\nendif)",
        text,
    )
    if not m:
        raise RuntimeError("Could not locate 4-corner base creation block in Lis()")
    # Verify this really contains all 4 EQ[xis]=CreateUnit calls
    block = m.group(1)
    if block.count("set EQ[xis]=CreateUnit(") != 4:
        raise RuntimeError(f"Expected 4 EQ[xis]=CreateUnit branches in Lis(), found {block.count('set EQ[xis]=CreateUnit(')}")
    unified = "\n".join([
        "// [HEX-6P] Unified 6-corner rotated Hexagon base builder",
        "set Gis=gl[xis]",
        "set jis=Gis*0.0174532925",
        "set Xis=sc_h6_CornerOfAngle(Gis)",
        "set Wis=sc_h6_bx[Xis]",
        "set EQ[xis]=CreateUnit(Cis,cis,Wis,sc_h6_by[Xis],Gis*1.+180.)",
        "set Zis=EQ[xis]",
        "call SetUnitUserData(Zis,1)",
        "set Zis=EQ[xis]",
        "call SetUnitAcquireRange(Zis,0.)",
        "set vAR[xis]=CreateUnit(Cis,cis,Wis+576.*Sin(jis),sc_h6_by[Xis]-576.*Cos(jis),Gis*1.-90.)",
        "set XxR[xis]=CreateUnit(Cis,cis,Wis-576.*Sin(jis),sc_h6_by[Xis]+576.*Cos(jis),Gis*1.+90.)",
        "set o4T[xis]=CreateUnit(Cis,cis,Wis-576.*Cos(jis),sc_h6_by[Xis]-576.*Sin(jis),Gis*1.+180.)",
        "call CreateUnit(Player(xis),nS[xis],Wis-384.*Cos(jis)-384.*Sin(jis),sc_h6_by[Xis]-384.*Sin(jis)+384.*Cos(jis),Gis*1.+135.)",
        "call CreateUnit(Player(xis),nS[xis],Wis+384.*Cos(jis)-384.*Sin(jis),sc_h6_by[Xis]+384.*Sin(jis)+384.*Cos(jis),Gis*1.+45.)",
        "call CreateUnit(Player(xis),nS[xis],Wis+384.*Cos(jis)+384.*Sin(jis),sc_h6_by[Xis]+384.*Sin(jis)-384.*Cos(jis),Gis*1.-45.)",
        "call CreateUnit(Player(xis),nS[xis],Wis-384.*Cos(jis)+384.*Sin(jis),sc_h6_by[Xis]-384.*Sin(jis)-384.*Cos(jis),Gis*1.-135.)",
        "set EYT[xis]=CreateUnit(Player(xis),ayT[xis],Wis-896.*Cos(jis)-896.*Sin(jis),sc_h6_by[Xis]-896.*Sin(jis)+896.*Cos(jis),270.)",
        "set Zis=EYT[xis]",
        "call ShowUnit(Zis,false)",
        "set Zis=EYT[xis]",
        "set Gis=GetUnitTypeId(Zis)",
        "set Wis=yQA(EYT[xis])",
        "set jis=bUT",
        "set L3T[xis]=Lcm(Cis,Gis,Wis,jis,180.)",
        "set Zis=L3T[xis]",
        "call ShowUnit(Zis,false)",
        "set Zis=EYT[xis]",
        "call ShowUnit(Zis,false)",
    ])
    log.append({"patch": "Lis_unified_6p_base_builder", "count": 1})
    return text[: m.start(1)] + unified + text[m.end(1) :]


def _patch_stride4_to_stride6(text, log):
    """Converts remaining stride-4 Player(...) bot slot expressions to stride-6 safely."""
    skip_fns = {"config", "b3A", "sc_h6_Init"}
    cur_fn = None
    out = []
    repl_count = 0

    def _conv_expr(m):
        nonlocal repl_count
        expr = m.group(1)
        orig = expr
        # Single-pass simultaneous substitution inside Player(...)
        expr = re.sub(r"\+12\b", "+18", expr)
        expr = re.sub(r"\+8\b", "+12", expr)
        expr = re.sub(r"\+4\*", "+6*", expr)
        expr = re.sub(r"\+4\b", "+6", expr)
        expr = re.sub(r"\*4\b", "*6", expr)
        if expr != orig:
            repl_count += 1
        return f"Player({expr})"

    pat = re.compile(r"\bPlayer\(([A-Za-z0-9_+\-* ]+)\)")
    for line in text.splitlines(keepends=True):
        m_fn = re.match(r"^function (\w+) takes\b", line)
        if m_fn:
            cur_fn = m_fn.group(1)
        elif line.strip() == "endfunction":
            cur_fn = None
        if cur_fn in skip_fns or line.lstrip().startswith("//") or "Player(" not in line:
            out.append(line)
            continue
        # Only rewrite outside quotes
        parts = line.split('"')
        for idx in range(0, len(parts), 2):
            if "Player(" in parts[idx] and re.search(r"Player\([^)]*(?:\+4|\+8|\+12|\*4|4\*)", parts[idx]):
                parts[idx] = pat.sub(_conv_expr, parts[idx])
        out.append('"'.join(parts))

    log.append({"patch": "global_stride4_to_stride6_Player_exprs", "count": repl_count})
    return "".join(out)


def _patch_zms_loops_and_multiboard(text, log):
    """Extends all ZMs player loops (0..3 -> 0..5, keeping L126851 3-bot check!) & LKT cols 5->7."""
    m = re.search(r"(?ms)^function ZMs takes [^\n]+\n.*?^endfunction", text)
    if not m:
        raise RuntimeError("Could not locate function ZMs")
    body = m.group(0)
    # 1. Multiboard LKT column count: 5 -> 7 (1 label col + 6 player cols)
    body, mb_cnt = re.subn(r"(?m)^call MultiboardSetColumnCount\(OGs,5\)$", "call MultiboardSetColumnCount(OGs,7)", body)
    log.append({"patch": "ZMs_LKT_Multiboard_cols_5_to_7", "count": mb_cnt})

    # 2. Player loops exitwhen DMs>3 / lMs>3 -> >5 (skip eMs>3 which is 3-bot check!)
    body, loop_cnt = re.subn(r"(?m)^exitwhen (DMs|lMs)>3$", r"exitwhen \1>5", body)
    log.append({"patch": "ZMs_player_loops_gt3_to_gt5", "count": loop_cnt})

    # 3. Auto-pick chains for AllPick (LAm) and ThreeRacePick (Ies)
    body = replace_exact_once(
        body,
        "call LAm(c8T)\nset mtT=true",
        "call LAm(c8T)\ncall LAm(sc_h6_p4)\ncall LAm(sc_h6_p5)\nset mtT=true",
        "ZMs_AllPick_autopick_6p",
        log,
    )
    body = replace_exact_once(
        body,
        "call Ies(c8T)\nset oaR=true",
        "call Ies(c8T)\ncall Ies(sc_h6_p4)\ncall Ies(sc_h6_p5)\nset oaR=true",
        "ZMs_ThreeRacePick_autopick_6p",
        log,
    )

    return text[: m.start()] + body + text[m.end() :]


def _patch_svs_defeat_6p(text, log):
    """Extends SVs() defeat handling & base redirect for players 4 and 5."""
    m = re.search(r"(?ms)^function SVs takes [^\n]+\n.*?^endfunction", text)
    if not m:
        raise RuntimeError("Could not locate function SVs")
    body = m.group(0)

    # 1. Rank bounds <4 -> <6
    body, r_cnt = re.subn(r"rVs>=0 and rVs<4\b", "rVs>=0 and rVs<6", body)
    log.append({"patch": "SVs_rank_bounds_lt6", "count": r_cnt})

    # 2. Defeat tail: resolve NxR using sc_h6_base[sc_h6_CornerOf(...)] and redirect via Srs()
    old_tail_map = (
        "if AVs==mU then\nset NxR=d0T\n"
        "elseif AVs==IRT then\nset NxR=kaT\n"
        "elseif AVs==N1T then\nset NxR=Gj\n"
        "elseif AVs==c8T then\nset NxR=gM\nendif"
    )
    new_tail_map = (
        "if sc_h6_CornerOf(AVs)>=0 then\nset NxR=sc_h6_base[sc_h6_CornerOf(AVs)]\nendif"
    )
    body = replace_exact_once(body, old_tail_map, new_tail_map, "SVs_tail_AVs_base", log)

    old_bes_map = (
        "if Bes==mU then\nset NxR=d0T\n"
        "elseif Bes==IRT then\nset NxR=kaT\n"
        "elseif Bes==N1T then\nset NxR=Gj\n"
        "elseif Bes==c8T then\nset NxR=gM\nendif"
    )
    new_bes_map = (
        "if sc_h6_CornerOf(Bes)>=0 then\nset NxR=sc_h6_base[sc_h6_CornerOf(Bes)]\nendif"
    )
    bes_cnt = body.count(old_bes_map)
    if bes_cnt < 1:
        raise RuntimeError("Could not locate Bes base rect mapping in SVs()")
    body = body.replace(old_bes_map, new_bes_map)
    log.append({"patch": "SVs_tail_Bes_base", "count": bes_cnt})

    # 3. Also redirect surviving attackers in the defeated base directly using Srs(jes, sc_h6_arena)
    # (Replaces the 4-corner nested if Les==d0T/kaT/Gj/gM redirector inside SVs!)
    m_redir = re.search(
        r"(?ms)if Les==d0T then\n.*?elseif Les==gM then\n.*?\nendloop",
        body,
    )
    if m_redir:
        new_redir = (
            "// [HEX-6P] Redirect surviving attackers inside fallen base via 6P Srs()\n"
            "call Srs(jes,sc_h6_arena)\n"
            "endloop"
        )
        body = body[: m_redir.start()] + new_redir + body[m_redir.end() :]
        log.append({"patch": "SVs_redirect_via_6p_Srs", "count": 1})

    # 4. Handle Bes==sc_h6_p4 and Bes==sc_h6_p5 defeat marking right before GroupEnumUnitsInRect
    marker = "set Sa=Sa-1\ncall FogModifierStart(CreateFogModifierRect(Player(Zes),"
    extra_defeat = (
        "if Bes==sc_h6_p4 or Bes==sc_h6_p5 then\n"
        "set rVs=sc_h6_CornerOf(Bes)\n"
        "if rVs>=0 then\nset CuR[rVs]=true\nendif\n"
        "set rVs=GetPlayerId(Bes)\n"
        "if rVs>=0 and rVs<6 and vuR[rVs]==0 and(not u4T) then\n"
        "set vuR[rVs]=jKT\nset jKT=jKT-1\nset cs[rVs]=R2I(TimerGetElapsed(dUR))\n"
        "if nAR[rVs]==0 and(not u4T) then\nset nAR[rVs]=Nj\nset Nj=Nj-1\nset ygT[rVs]=R2I(TimerGetElapsed(dUR))\nendif\n"
        "endif\n"
        "if not WCT then\ncall yws()\nendif\n"
        "endif\n"
    )
    body = replace_exact_once(body, marker, extra_defeat + marker, "SVs_defeat_p4_p5", log)

    return text[: m.start()] + body + text[m.end() :]


def convert_jass(jass_text, layout):
    log = []
    text = jass_text.replace("\r\n", "\n")

    # 1. Inject sc_h6_* globals right before endglobals
    text = replace_exact_once(
        text,
        "\nendglobals\n",
        "\n" + build_h6_globals() + "\nendglobals\n",
        "inject_h6_globals",
        log,
    )

    # 2. Remove original lower Srs() BEFORE inserting 6P Srs() + helpers AFTER native UnitAlive
    text = remove_fn_body(text, "Srs", log)

    eg_pos = text.find("\nendglobals\n")
    if eg_pos < 0:
        raise RuntimeError("Missing endglobals")
    after_eg = text[eg_pos + len("\nendglobals\n") :]
    native_matches = list(re.finditer(r"(?m)^(?:constant\s+)?native\s+[^\n]*\n", after_eg))
    helper_block = build_h6_functions(layout) + "\n"
    if native_matches:
        ins = native_matches[-1].end()
        after_eg = after_eg[:ins] + "\n" + helper_block + after_eg[ins:]
    else:
        after_eg = "\n" + helper_block + after_eg
    text = text[: eg_pos + len("\nendglobals\n")] + after_eg
    log.append({"patch": "inject_h6_functions_after_natives", "count": 1})

    # 3. Call sc_h6_Init() and initialize sc_h6_p4/p5 & jKT=6/Nj=6 in main()
    m_main = re.search(r"(?m)^function main takes nothing returns nothing\n(?:local [^\n]+\n)*", text)
    if not m_main:
        raise RuntimeError("Could not locate main() body")
    text = text[: m_main.end()] + "call sc_h6_Init()\n" + text[m_main.end() :]
    log.append({"patch": "call_sc_h6_Init_in_main", "count": 1})

    text = replace_exact_once(text, "set jKT=4\nset Nj=4\n", "set jKT=6\nset Nj=6\n", "main_rank_counters_6", log)
    text = replace_exact_once(
        text,
        "set IRT=Player(1)\nset mU=Player(0)\nset N1T=Player(2)\nset c8T=Player(3)\n",
        "set mU=Player(0)\nset IRT=Player(1)\nset N1T=Player(2)\nset c8T=Player(3)\n"
        "set sc_h6_p4=Player(4)\nset sc_h6_p5=Player(5)\n",
        "main_init_p4_p5",
        log,
    )

    # 4. Rewrite config() and b3A()
    text = replace_fn_body(text, "config", build_config_fn(layout), log)
    text = replace_fn_body(text, "b3A", build_b3a_fn(), log)

    # 4b. Sync gaT & hook sc_h6_SyncBaseRects() + sc_h6_InitLaneTriggers() in LYs()
    ar = layout["hexagon"]["arena_rect"]
    text = replace_exact_once(
        text,
        "set gaT=Rect(-512.,-512.,640.,640.)",
        f"set gaT=Rect({_fmt_real(ar['min_x'])},{_fmt_real(ar['min_y'])},{_fmt_real(ar['max_x'])},{_fmt_real(ar['max_y'])})",
        "gaT_rect_hex_arena",
        log,
    )
    text = replace_exact_once(
        text,
        "set QYs=null\nset cYs=null\nset BYs=null\nset jYs=null\nreturn true",
        "set QYs=null\nset cYs=null\nset BYs=null\nset jYs=null\ncall sc_h6_SyncBaseRects()\ncall sc_h6_InitLaneTriggers()\nreturn true",
        "LYs_hook_hex6p_router",
        log,
    )

    # 4c. Disable old 4P waypoint enter-region triggers inside G3m()
    text = _patch_g3m_disable_old_wp(text, log)

    # 5. Refactor Player(16..23) helper / neutral players (using bj_PLAYER_NEUTRAL_EXTRA!)
    text = replace_exact_once(text, "set BsR=Player(19)\n", "set BsR=Player(bj_PLAYER_NEUTRAL_EXTRA)\n", "BsR_to_bj_PLAYER_NEUTRAL_EXTRA", log)
    text = replace_exact_once(text, "set Edm=Player(20)\n", "set Edm=Player(PLAYER_NEUTRAL_PASSIVE)\n", "Edm_to_NEUTRAL_PASSIVE", log)
    text = replace_exact_once(text, "set c3A=Player(19)\n", "set c3A=Player(PLAYER_NEUTRAL_PASSIVE)\n", "c3A_to_NEUTRAL_PASSIVE", log)
    text = replace_exact_once(
        text,
        "set QeT=CreateUnit(Player(23),$7564756d,1000.,1000.,0.)",
        "set QeT=CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE),$7564756d,1000.,1000.,0.)",
        "QeT_dummy_to_NEUTRAL_PASSIVE",
        log,
    )
    text = replace_exact_once(
        text,
        "set odA=0\nloop\nexitwhen odA>15\ncall SetPlayerAllianceStateBJ(BsR,Player(odA),0)\ncall SetPlayerAllianceStateBJ(Player(odA),BsR,0)\nset odA=odA+1\nendloop",
        "set odA=0\nloop\nexitwhen odA>23\ncall SetPlayerAllianceStateBJ(BsR,Player(odA),0)\ncall SetPlayerAllianceStateBJ(Player(odA),BsR,0)\nset odA=odA+1\nendloop",
        "BsR_hostile_loop_24",
        log,
    )
    text = replace_exact_once(
        text,
        'set jYs=Player(23)\nset XYs=GetPlayerName(jYs)\nset EYs=XYs=="FLO"',
        "set EYs=false",
        "FLO_check_init_false",
        log,
    )
    text = replace_exact_once(
        text,
        'set cQ=GetPlayerName(Player(23))=="FLO"',
        "set cQ=false",
        "FLO_check_BpA_false",
        log,
    )

    # 6. SetCameraBounds for 160x160 Flat-Top Hexagon
    cam = layout["map_grid"]["camera_bounds"]
    minx, miny, maxx, maxy = (_fmt_real(c) for c in cam)
    new_cam_line = (
        f"call SetCameraBounds(({minx})+GetCameraMargin(CAMERA_MARGIN_LEFT),"
        f"({miny})+GetCameraMargin(CAMERA_MARGIN_BOTTOM),"
        f"{maxx}-GetCameraMargin(CAMERA_MARGIN_RIGHT),"
        f"{maxy}-GetCameraMargin(CAMERA_MARGIN_TOP),"
        f"({minx})+GetCameraMargin(CAMERA_MARGIN_LEFT),"
        f"{maxy}-GetCameraMargin(CAMERA_MARGIN_TOP),"
        f"{maxx}-GetCameraMargin(CAMERA_MARGIN_RIGHT),"
        f"({miny})+GetCameraMargin(CAMERA_MARGIN_BOTTOM))"
    )
    text, cam_n = re.subn(r"(?m)^call SetCameraBounds\([^\n]+\)$", new_cam_line, text)
    if cam_n != 1:
        raise RuntimeError(f"Expected 1 SetCameraBounds call, got {cam_n}")
    log.append({"patch": "SetCameraBounds_hex6p", "count": cam_n})

    # 7. Alliance / camera / FogModifier / score-screen / food cap block
    old_ally_block = (
        "set NYs=0\nloop\n"
        "call SetPlayerAllianceStateBJ(Player(NYs),Player(NYs+4),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs),Player(NYs+8),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs),Player(NYs+12),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+4),Player(NYs),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+4),Player(NYs+8),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+4),Player(NYs+12),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+8),Player(NYs),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+8),Player(NYs+4),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+8),Player(NYs+12),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+12),Player(NYs),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+12),Player(NYs+4),bj_ALLIANCE_ALLIED_VISION)\n"
        "call SetPlayerAllianceStateBJ(Player(NYs+12),Player(NYs+8),bj_ALLIANCE_ALLIED_VISION)\n"
        "set NYs=NYs+1\nexitwhen NYs>3\nendloop"
    )
    new_ally_block = "\n".join([
        "// [HEX-6P] Stride-6 allied vision across 6 forces (0..5 + bots 6..23)",
        "set NYs=0",
        "loop",
        "call SetPlayerAllianceStateBJ(Player(NYs),Player(NYs+6),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs),Player(NYs+12),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs),Player(NYs+18),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+6),Player(NYs),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+6),Player(NYs+12),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+6),Player(NYs+18),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+12),Player(NYs),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+12),Player(NYs+6),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+12),Player(NYs+18),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+18),Player(NYs),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+18),Player(NYs+6),bj_ALLIANCE_ALLIED_VISION)",
        "call SetPlayerAllianceStateBJ(Player(NYs+18),Player(NYs+12),bj_ALLIANCE_ALLIED_VISION)",
        "set NYs=NYs+1",
        "exitwhen NYs>5",
        "endloop",
    ])
    text = replace_exact_once(text, old_ally_block, new_ally_block, "ally_vision_stride6", log)

    old_cam_fog = (
        "call SetCameraFieldForPlayer(Player(0),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
        "call SetCameraFieldForPlayer(Player(1),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
        "call SetCameraFieldForPlayer(Player(2),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
        "call SetCameraFieldForPlayer(Player(3),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
        "call FogModifierStart(CreateFogModifierRect(Player(16),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))\n"
        "call FogModifierStart(CreateFogModifierRect(Player(17),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))\n"
        "call FogModifierStart(CreateFogModifierRect(Player(18),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))\n"
        "call FogModifierStart(CreateFogModifierRect(Player(19),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))"
    )
    new_cam_fog = "\n".join([
        "set NYs=0",
        "loop",
        "exitwhen NYs>5",
        "call SetCameraFieldForPlayer(Player(NYs),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)",
        "call FogModifierStart(CreateFogModifierRect(Player(NYs),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))",
        "set NYs=NYs+1",
        "endloop",
    ])
    text = replace_exact_once(text, old_cam_fog, new_cam_fog, "cam_dist_and_fog_0_to_5", log)

    text = replace_exact_once(
        text,
        "set NYs=4\nloop\nset NYs=NYs+1\ncall SetPlayerOnScoreScreen(Player(NYs),false)\nexitwhen NYs>15\nendloop\n"
        "call SetPlayerState(Player(0),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\n"
        "call SetPlayerState(Player(1),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\n"
        "call SetPlayerState(Player(2),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\n"
        "call SetPlayerState(Player(3),PLAYER_STATE_RESOURCE_FOOD_CAP,60)",
        "set NYs=6\nloop\ncall SetPlayerOnScoreScreen(Player(NYs),false)\nset NYs=NYs+1\nexitwhen NYs>23\nendloop\n"
        "set NYs=0\nloop\nexitwhen NYs>5\ncall SetPlayerState(Player(NYs),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\nset NYs=NYs+1\nendloop",
        "scorescreen_and_foodcap_6p",
        log,
    )

    # 8. SCPlayer shuffle pool (0..5), stride-6 slots, corner names/angles & sc_h6_cp[0..5]
    old_shuffle_head = (
        "set NYs=qbm(0,1,2,3)\nset gYs=0\nloop\nexitwhen gYs>3\nset aYs=aCs(NYs)\n"
        "if aYs>0 then\nset aYs=aYs-1\nendif\nset aYs=GetRandomInt(0,aYs)\nset PYs=gvm(NYs,aYs)\ncall MeA(NYs,PYs)"
    )
    new_shuffle_head = (
        "// [HEX-6P] Shuffled 6-player pool from sc_h6_Init()\n"
        "set gYs=0\nloop\nexitwhen gYs>5\nset PYs=sc_h6_pool[gYs]"
    )
    text = replace_exact_once(text, old_shuffle_head, new_shuffle_head, "SCPlayer_shuffle_pool_6p", log)

    text = replace_exact_once(
        text,
        "if wYs==0 then\nset FYs=0\nelseif wYs==1 then\nset FYs=1\nelseif wYs==2 then\nset FYs=2\nelseif wYs==3 then\nset FYs=3",
        "if wYs>=0 and wYs<=5 then\nset FYs=wYs",
        "SCPlayer_pos_switch_0_to_5",
        log,
    )
    text = replace_exact_once(
        text,
        "set JeR[aYs]=PYs\nset IgR[aYs]=PYs+4\nset hiR[aYs]=PYs+8\nset doR[aYs]=PYs+12",
        "set JeR[aYs]=PYs\nset IgR[aYs]=PYs+6\nset hiR[aYs]=PYs+12\nset doR[aYs]=PYs+18",
        "SCPlayer_stride6_slots",
        log,
    )
    old_corner_if = (
        "set wYs=YkR[FYs]\nif wYs==0 then\nset jYs=Player(JeR[FYs])\n"
        'call SetPlayerName(jYs,"Top Player")\nset IRT=Player(JeR[FYs])\nset gl[JeR[FYs]]=90\n'
        "elseif wYs==1 then\nset jYs=Player(JeR[FYs])\n"
        'call SetPlayerName(jYs,"Right Player")\nset c8T=Player(JeR[FYs])\nset gl[JeR[FYs]]=0\n'
        "elseif wYs==2 then\nset jYs=Player(JeR[FYs])\n"
        'call SetPlayerName(jYs,"Bottom Player")\nset mU=Player(JeR[FYs])\nset gl[JeR[FYs]]=$10e\n'
        "elseif wYs==3 then\nset jYs=Player(JeR[FYs])\n"
        'call SetPlayerName(jYs,"Left Player")\nset N1T=Player(JeR[FYs])\nset gl[JeR[FYs]]=$b4\n'
        'else\ncall DisplayTimedTextToPlayer(uTR,0.,0.,JZ,"Error player Position -> [None]")\nendif'
    )
    new_corner_if = (
        "set wYs=YkR[FYs]\n"
        "if wYs>=0 and wYs<=5 then\n"
        "set jYs=Player(JeR[FYs])\n"
        "call SetPlayerName(jYs,sc_h6_CornerName(wYs))\n"
        "set sc_h6_p[wYs]=jYs\n"
        "set sc_h6_cp[wYs]=jYs\n"
        "set gl[JeR[FYs]]=sc_h6_CornerAngle(wYs)\n"
        "if wYs==0 then\nset c8T=jYs\nelseif wYs==1 then\nset IRT=jYs\nelseif wYs==2 then\nset sc_h6_p4=jYs\nelseif wYs==3 then\nset N1T=jYs\nelseif wYs==4 then\nset mU=jYs\nelseif wYs==5 then\nset sc_h6_p5=jYs\nendif\n"
        'else\ncall DisplayTimedTextToPlayer(uTR,0.,0.,JZ,"Error player Position -> [None]")\nendif'
    )
    text = replace_exact_once(text, old_corner_if, new_corner_if, "SCPlayer_corner_names_angles_6p", log)

    # 9. BpA() 24-slot team/alliance/SCRDY/leave loops & upA computer-slot check
    old_bpa_16 = (
        "set bpA=0\nloop\nexitwhen bpA==16\ncall SetPlayerHandicap(Player(bpA),1.)\n"
        "call SetPlayerColor(Player(bpA),ConvertPlayerColor(bpA))\n"
        "call SetPlayerTeam(Player(bpA),ModuloInteger(bpA,4))\n"
        "set opA=0\nloop\nexitwhen opA==16\n"
        "set hpA=ModuloInteger(bpA,4)==ModuloInteger(opA,4)\n"
        "call SetPlayerAlliance(Player(bpA),Player(opA),ALLIANCE_PASSIVE,hpA)\n"
        "call SetPlayerAlliance(Player(bpA),Player(opA),ALLIANCE_SHARED_VISION,hpA)\n"
        "set opA=opA+1\nendloop\nset bpA=bpA+1\nendloop\nset bpA=0\nloop\nexitwhen bpA==4"
    )
    new_bpa_24 = old_bpa_16.replace("==16", "==24").replace(",4)", ",6)").replace("==4", "==6")
    text = replace_exact_once(text, old_bpa_16, new_bpa_24, "BpA_team_alliance_slot_loops_24", log)

    text = replace_exact_once(
        text,
        'set bpA=0\nloop\nexitwhen bpA==4\nset f2[bpA]=jFR[bpA] and(not miT[bpA])\ncall BlzTriggerRegisterPlayerSyncEvent(IpA,Player(bpA),"SCRDY",false)',
        'set bpA=0\nloop\nexitwhen bpA==6\nset f2[bpA]=jFR[bpA] and(not miT[bpA])\ncall BlzTriggerRegisterPlayerSyncEvent(IpA,Player(bpA),"SCRDY",false)',
        "BpA_SCRDY_loop_6",
        log,
    )
    text = replace_exact_once(
        text,
        "set IpA=CreateTrigger()\nset bpA=0\nloop\nexitwhen bpA==4\ncall TriggerRegisterPlayerEvent(IpA,Player(bpA),EVENT_PLAYER_LEAVE)",
        "set IpA=CreateTrigger()\nset bpA=0\nloop\nexitwhen bpA==6\ncall TriggerRegisterPlayerEvent(IpA,Player(bpA),EVENT_PLAYER_LEAVE)",
        "BpA_leave_loop_6",
        log,
    )
    text = replace_exact_once(
        text,
        "exitwhen hpA or upA==12\nif GetPlayerController(Player(upA+4))!=MAP_CONTROL_COMPUTER",
        "exitwhen hpA or upA==18\nif GetPlayerController(Player(upA+4))!=MAP_CONTROL_COMPUTER",
        "BpA_upA_comp_loop_18",
        log,
    )

    # 10. Verified player-count loops (exitwhen==4 -> 6)
    safe_loop_upgrades = [
        ("exitwhen Gam==4\nif f2[Gam]", "exitwhen Gam==6\nif f2[Gam]", "loop_Gam_f2"),
        ("exitwhen Gam==4\nif f2[Gam] and(not dTT[Gam])", "exitwhen Gam==6\nif f2[Gam] and(not dTT[Gam])", "loop_Gam_dTT"),
        ("exitwhen JlA==4\nif miT[JlA] or(not jFR[JlA])", "exitwhen JlA==6\nif miT[JlA] or(not jFR[JlA])", "loop_JlA_ranked"),
        ("exitwhen llA==4\nset JlA=JlA+1\nset olA=StringLength(upT[llA])", "exitwhen llA==6\nset JlA=JlA+1\nset olA=StringLength(upT[llA])", "loop_llA_upT"),
        ("exitwhen JlA==4\ncall TriggerRegisterPlayerEvent(SlA,Player(JlA),EVENT_PLAYER_LEAVE)", "exitwhen JlA==6\ncall TriggerRegisterPlayerEvent(SlA,Player(JlA),EVENT_PLAYER_LEAVE)", "loop_JlA_leave"),
        ("exitwhen rUs==4\nif NS[rUs]!=null", "exitwhen rUs==6\nif NS[rUs]!=null", "loop_rUs_NS"),
        ("exitwhen i2m==4\nif pQ[i2m]!=null", "exitwhen i2m==6\nif pQ[i2m]!=null", "loop_i2m_pQ"),
        ("exitwhen Ytu==4\nif oNR[Ytu]", "exitwhen Ytu==6\nif oNR[Ytu]", "loop_Ytu_oNR"),
        ("exitwhen hSu==4\nif oNR[hSu]", "exitwhen hSu==6\nif oNR[hSu]", "loop_hSu_oNR"),
        ("exitwhen uhs==4\nset ndT[uhs]=false", "exitwhen uhs==6\nset ndT[uhs]=false", "loop_uhs_ndT"),
    ]
    for old_s, new_s, label in safe_loop_upgrades:
        if text.count(old_s) == 1:
            text = text.replace(old_s, new_s, 1)
            log.append({"patch": label, "count": 1})

    # 11. Core 6-player helpers (JNA, ehu, SNs, b7A, Mws, aRm, jfA, yws, c2s<6)
    text = replace_fn_body(
        text,
        "JNA",
        "function JNA takes integer bNA returns player\n"
        "if bNA>=0 and bNA<=5 then\nreturn sc_h6_cp[bNA]\nendif\nreturn sc_h6_cp[0]\nendfunction",
        log,
    )
    text = replace_fn_body(
        text,
        "ehu",
        "function ehu takes player Dhu returns string\n"
        "local integer c=sc_h6_CornerOf(Dhu)\n"
        "if c>=0 then\nreturn sc_h6_CornerName(c)\nendif\nreturn a3m(Dhu)\nendfunction",
        log,
    )
    text = replace_fn_body(
        text,
        "SNs",
        "function SNs takes player oNs returns integer\n"
        "local integer c=sc_h6_CornerOf(oNs)\n"
        "if c>=0 then\nreturn c\nendif\nreturn 6\nendfunction",
        log,
    )
    text = replace_fn_body(
        text,
        "b7A",
        "function b7A takes integer u7A returns player\n"
        "local integer r7A=ModuloInteger(u7A,6)\n"
        "if ModuloInteger(u7A,12)<6 then\nreturn sc_h6_cp[r7A]\nendif\n"
        "return sc_h6_cp[5-r7A]\nendfunction",
        log,
    )
    text = replace_fn_body(
        text,
        "Mws",
        "function Mws takes nothing returns boolean\n"
        "local integer i=0\nlocal player p\n"
        "loop\nexitwhen i>5\nset p=sc_h6_cp[i]\n"
        "if xYm(p) and GetPlayerController(p)==MAP_CONTROL_USER and(not kTT[GetPlayerId(p)]) then\n"
        "set p=null\nreturn true\nendif\nset i=i+1\nendloop\nset p=null\nreturn false\nendfunction",
        log,
    )
    text = replace_fn_body(
        text,
        "aRm",
        "function aRm takes nothing returns boolean\n"
        "local integer i=0\nlocal player p\n"
        "loop\nexitwhen i>5\nset p=sc_h6_cp[i]\n"
        "if xYm(p) and GetPlayerController(p)==MAP_CONTROL_USER and(not Zy[GetPlayerId(p)]) then\n"
        "set p=null\nreturn true\nendif\nset i=i+1\nendloop\nset p=null\nreturn false\nendfunction",
        log,
    )
    text = replace_fn_body(
        text,
        "jfA",
        "function jfA takes nothing returns boolean\n"
        "local integer i=0\nlocal player p\n"
        "loop\nexitwhen i>5\nset p=sc_h6_cp[i]\n"
        "if xYm(p) and GetPlayerController(p)==MAP_CONTROL_USER and(not urT[GetPlayerId(p)]) then\n"
        "set p=null\nreturn true\nendif\nset i=i+1\nendloop\nset p=null\nreturn false\nendfunction",
        log,
    )
    text = replace_exact_once(text, "if YY or rws<0 or rws>3 then", "if YY or rws<0 or rws>5 then", "yws_bounds_0_to_5", log)
    text = replace_exact_once(text, "if c2s>=0 and c2s<4 and nAR[c2s]==0", "if c2s>=0 and c2s<6 and nAR[c2s]==0", "rank_c2s_lt6", log)

    # 12. Lis() unified 6-corner rotated base builder + xis<=5 guard
    text = replace_exact_once(
        text,
        "if V7 and xis>=0 and xis<=3 and mLT[xis]!=0 then",
        "if V7 and xis>=0 and xis<=5 and mLT[xis]!=0 then",
        "Lis_xis_le_5",
        log,
    )
    text = _patch_lis_unified_6p_base(text, log)

    # 13. w9s (AllPick / ThreeRacePick player card & PerPlayerFrame registration)
    old_jAs = "call jAs(m9s,IRT)\ncall jAs(m9s,c8T)\ncall jAs(m9s,mU)\ncall jAs(m9s,N1T)\nif DZ==0 then"
    new_jAs = "call jAs(m9s,IRT)\ncall jAs(m9s,c8T)\ncall jAs(m9s,mU)\ncall jAs(m9s,N1T)\ncall jAs(m9s,sc_h6_p4)\ncall jAs(m9s,sc_h6_p5)\nif DZ==0 then"
    jas_cnt = text.count(old_jAs)
    if jas_cnt != 2:
        raise RuntimeError(f"Expected 2 w9s jAs blocks, found {jas_cnt}")
    text = text.replace(old_jAs, new_jAs)
    log.append({"patch": "w9s_jAs_6p", "count": jas_cnt})
    # 13b. w9s sB[]/Ulu() (AllPick) & ip[] 3-race card dealing (ThreeRacePick) for players 4 & 5
    old_ws_c8t = (
        "set e9s=c8T\nset m9s=GetPlayerId(e9s)\nset sB[m9s]=N0m(m9s)\n"
        "if sB[m9s]==0 then\nset sB[m9s]=c6s(m9s,0)\nendif\ncall Ulu(m9s)"
    )
    new_ws_c8t = (
        old_ws_c8t + "\n"
        "set e9s=sc_h6_p4\nset m9s=GetPlayerId(e9s)\nset sB[m9s]=N0m(m9s)\n"
        "if sB[m9s]==0 then\nset sB[m9s]=c6s(m9s,0)\nendif\ncall Ulu(m9s)\n"
        "set e9s=sc_h6_p5\nset m9s=GetPlayerId(e9s)\nset sB[m9s]=N0m(m9s)\n"
        "if sB[m9s]==0 then\nset sB[m9s]=c6s(m9s,0)\nendif\ncall Ulu(m9s)"
    )
    text = replace_exact_once(text, old_ws_c8t, new_ws_c8t, "w9s_sB_Ulu_6p", log)

    old_3rp_deal = (
        "set e9s=c8T\nset m9s=GetPlayerId(e9s)\nset Y9s=0\nset k9s=XPT-1\n"
        "loop\nexitwhen Y9s>k9s\ncall IPA(FB)\nset U9s=l7s(FB)\nset ip[m9s*4+Y9s]=U9s\n"
        "call MeA(FB,U9s)\ncall IPA(FB)\nset Y9s=Y9s+1\nendloop"
    )
    new_3rp_deal = (
        old_3rp_deal + "\n"
        "set e9s=sc_h6_p4\nset m9s=GetPlayerId(e9s)\nset Y9s=0\nset k9s=XPT-1\n"
        "loop\nexitwhen Y9s>k9s\ncall IPA(FB)\nset U9s=l7s(FB)\nset ip[m9s*4+Y9s]=U9s\n"
        "call MeA(FB,U9s)\ncall IPA(FB)\nset Y9s=Y9s+1\nendloop\n"
        "set e9s=sc_h6_p5\nset m9s=GetPlayerId(e9s)\nset Y9s=0\nset k9s=XPT-1\n"
        "loop\nexitwhen Y9s>k9s\ncall IPA(FB)\nset U9s=l7s(FB)\nset ip[m9s*4+Y9s]=U9s\n"
        "call MeA(FB,U9s)\ncall IPA(FB)\nset Y9s=Y9s+1\nendloop"
    )
    text = replace_exact_once(text, old_3rp_deal, new_3rp_deal, "w9s_3RP_deal_6p", log)

    # 14. pUd (click race pick & mode/debug handlers for all 6 players)
    text = replace_exact_once(
        text,
        "if VUd==IRT or VUd==c8T or VUd==mU or VUd==N1T then",
        "if sc_h6_IsHumanCorner(VUd) then",
        "pUd_race_click_6p",
        log,
    )
    text = replace_exact_once(
        text,
        "if mus>=0 and mus<=3 and j2T[mus]then",
        "if mus>=0 and mus<=5 and j2T[mus]then",
        "eus_j2T_le_5",
        log,
    )
    text = replace_exact_once(
        text,
        "if Hms==mU then\nset Jus=d0T\nelseif Hms==IRT then\nset Jus=kaT\nelseif Hms==N1T then\nset Jus=Gj\nelseif Hms==c8T then\nset Jus=gM\nelse\nset Jus=null\nendif",
        "if sc_h6_CornerOf(Hms)>=0 then\nset Jus=sc_h6_base[sc_h6_CornerOf(Hms)]\nelse\nset Jus=null\nendif",
        "eus_base_rect_6p",
        log,
    )
    text = replace_exact_once(
        text,
        "if Hms==mU then\nset mus=0\nelseif Hms==IRT then\nset mus=1\nelseif Hms==N1T then\nset mus=2\nelseif Hms==c8T then\nset mus=3\nelse\nset mus=-1\nendif",
        "set mus=sc_h6_CornerOf(Hms)",
        "eus_CuR_corner_6p",
        log,
    )

    # 15. ZMs player loops, autopick & LKT Multiboard columns (5 -> 7)
    text = _patch_zms_loops_and_multiboard(text, log)

    # 16. SVs defeat marking, rank bounds & fallen-base redirect via Srs()
    text = _patch_svs_defeat_6p(text, log)

    # 17. Global stride-4 -> stride-6 Player(...) expressions (MUST run after explicit blocks!)
    text = _patch_stride4_to_stride6(text, log)
    text = replace_exact_once(
        text,
        "return Player(RCu+4*GetRandomInt(1,3))",
        "return Player(RCu+6*GetRandomInt(1,3))",
        "stride6_RCu_random_bot",
        log,
    )

    return text, log


def validate_jass_structure(jass_text):
    errors = []
    g_open = len(re.findall(r"(?m)^\s*globals\b", jass_text))
    g_close = len(re.findall(r"(?m)^\s*endglobals\b", jass_text))
    if g_open != 1 or g_close != 1:
        errors.append(f"Unbalanced globals/endglobals: {g_open}/{g_close}")

    fn_names = re.findall(r"(?m)^(?:constant\s+)?function\s+(\w+)\s+takes\b", jass_text)
    end_cnt = len(re.findall(r"(?m)^\s*endfunction\b", jass_text))
    if len(fn_names) != end_cnt:
        errors.append(f"Unbalanced function/endfunction: {len(fn_names)}/{end_cnt}")

    dups = [n for n, c in Counter(fn_names).items() if c > 1]
    if dups:
        errors.append(f"Duplicate functions: {dups[:10]}")

    for req in (
        "config", "main", "b3A", "Srs",
        "sc_h6_Init", "sc_h6_CornerOf", "sc_h6_SyncBaseRects",
        "sc_h6_OnWpEnter", "sc_h6_OnArenaEnter", "sc_h6_InitLaneTriggers",
    ):
        if req not in fn_names:
            errors.append(f"Missing required function: {req}")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "lines": len(jass_text.splitlines()),
        "functions": len(fn_names),
        "duplicates": len(dups),
    }


def main():
    parser = argparse.ArgumentParser(description="Convert Survival Chaos Reborn war3map.j to 6P Flat-Top Hexagon (24/24 stride 6).")
    parser.add_argument("--in-jass", default=DEFAULT_IN)
    parser.add_argument("--layout", default=DEFAULT_LAYOUT)
    parser.add_argument("--out-jass", default=DEFAULT_OUT)
    parser.add_argument("--report", default=DEFAULT_REPORT)
    args = parser.parse_args()

    with open(args.in_jass, "r", encoding="latin1") as f:
        raw = f.read()
    with open(args.layout, "r", encoding="utf-8") as f:
        layout = json.load(f)
    out_text, log = convert_jass(raw, layout)
    checks = validate_jass_structure(out_text)

    os.makedirs(os.path.dirname(args.out_jass), exist_ok=True)
    with open(args.out_jass, "w", encoding="latin1", newline="\n") as f:
        f.write(out_text)

    report = {
        "schema": "hex6p-jass-patch-report-v2",
        "source": args.in_jass,
        "output": args.out_jass,
        "patches_applied": len(log),
        "patches": log,
        "validation": checks,
    }
    os.makedirs(os.path.dirname(args.report), exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"[OK] Wrote {args.out_jass} ({checks['lines']} lines, {checks['functions']} functions, {len(log)} structural patches)")
    print(f"[OK] Structural validation: ok={checks['ok']}, duplicates={checks['duplicates']}, errors={checks['errors']}")
    print(f"[OK] Report: {args.report}")
    if not checks["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
