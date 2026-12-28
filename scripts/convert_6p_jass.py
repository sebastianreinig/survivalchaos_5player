#!/usr/bin/env python3
"""4-player -> 6-player hexagon converter for Survival Chaos Reborn v1.59c war3map.j.

Design (see docs/HEX6P_DESIGN.md):
  * Position g = human player id 0..5 (no random seat shuffle). One lane bot per team: g+6 (12 slots).
  * Geometry comes from scripts/hex6p_geometry.py; JASS helpers (prefix sc6_) from
    scripts/hex6p_jass_lib.py.
  * Every 4-position code path is rewritten to a generic 6-position form. The old 4P
    waypoint/fence/gate triggers are disabled and replaced by the sc6 router.
  * Mechanical "4 players -> 6 players" bound changes come from the verified line edit
    list scripts/data/hex6p_line_edits.json (each edit checks the original line text).

Never touches map/base or map/extract. Output: map/work/hex6p_reforged/war3map.j
"""

import argparse
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import hex6p_geometry as geo  # noqa: E402
import hex6p_jass_lib as lib  # noqa: E402
from hex6p_patch import PatchError, Script, collapse_chains, expand_blocks, structural_check, _if_end  # noqa: E402

DEFAULT_IN = os.path.join(REPO_ROOT, "map", "extract", "war3map.j")
DEFAULT_OUT = os.path.join(REPO_ROOT, "map", "work", "hex6p_reforged", "war3map.j")
DEFAULT_REPORT = os.path.join(REPO_ROOT, "docs", "hex_6p_jass_patch_report.json")
LINE_EDITS = os.path.join(SCRIPT_DIR, "data", "hex6p_line_edits.json")

SHRINE_TYPES = ["$6f303446", "$6f30344c", "$6f30344b", "$6f30344a", "$6f303446", "$6f30344c"]
GATE_TYPES = ["$6e676f6c", "$6e676d65", "$6e676164", "$6e776774", "$6e64727a", "$6e647272", "$6e647275",
              "$6e647267", "$6e64726f", "$6e30344c", "$6e666f68", "$6e6d7232", "$6e30344b"]


# =============================================================== stage 1: line edits
def apply_line_edits(text):
    with open(LINE_EDITS, encoding="utf-8") as f:
        edits = json.load(f)
    lines = text.split("\n")
    for e in edits:
        i = e["line"] - 1
        if lines[i] != e["old"]:
            raise PatchError(f"line edit {e['line']}: original text mismatch: {lines[i][:80]!r}")
        lines[i] = e["new"]
    return "\n".join(lines), len(edits)


# =============================================================== stage 2: library
def inject_library(S, layout):
    S.sub("inject_globals", "\nendglobals\n", "\n" + lib.GLOBALS.strip("\n") + "\nendglobals\n")
    # part A right after the last native declaration following endglobals
    eg = S.text.index("\nendglobals\n") + len("\nendglobals\n")
    natives = list(re.finditer(r"(?m)^(?:constant\s+)?native\s+[^\n]*\n", S.text[eg:]))
    ins = eg + (natives[-1].end() if natives else 0)
    S.text = S.text[:ins] + lib.part_a(layout) + S.text[ins:]
    S.log.append({"patch": "inject_part_a", "count": 1})
    S.insert_before_fn("main", lib.part_b(layout), "inject_part_b")


# =============================================================== stage 3: patches
def patch_main(S, layout):
    S.sub("main_rank_counters", "set jKT=4\nset Nj=4\n", "set jKT=6\nset Nj=6\n", fn="main")
    S.sub("main_BsR_neutral_extra", "set BsR=Player(19)\n", "set BsR=Player(bj_PLAYER_NEUTRAL_EXTRA)\n", fn="main")
    S.sub("main_position_globals",
          "set IRT=Player(1)\nset mU=Player(0)\nset N1T=Player(2)\nset c8T=Player(3)\n",
          "set IRT=Player(0)\nset N1T=Player(1)\nset mU=Player(3)\nset c8T=Player(4)\n", fn="main")
    cam = layout["map"]["playable_rect"]
    minx, miny, maxx, maxy = (lib.jr(c) for c in cam)
    new_cam = (f"call SetCameraBounds(({minx})+GetCameraMargin(CAMERA_MARGIN_LEFT),({miny})+GetCameraMargin(CAMERA_MARGIN_BOTTOM),"
               f"{maxx}-GetCameraMargin(CAMERA_MARGIN_RIGHT),{maxy}-GetCameraMargin(CAMERA_MARGIN_TOP),"
               f"({minx})+GetCameraMargin(CAMERA_MARGIN_LEFT),{maxy}-GetCameraMargin(CAMERA_MARGIN_TOP),"
               f"{maxx}-GetCameraMargin(CAMERA_MARGIN_RIGHT),({miny})+GetCameraMargin(CAMERA_MARGIN_BOTTOM))")
    S.resub("main_camera_bounds", r"(?m)^call SetCameraBounds\(\(-5888\.\)[^\n]*$", new_cam, count=1, fn="main")
    # sc6 init runs BEFORE the ~850 package inits: a Wurst package that fails to initialise calls
    # WKm -> I2S(1/0) and kills the main thread, so nothing at the end of main is guaranteed to run.
    # The router triggers only need sc6 data; the AI/gate hooks need package triggers and therefore
    # run from a 0 s timer (fires once map init is over, even if main died).
    S.sub("main_sc6_init_geometry", "\ncall xNm()\n",
          '\ncall ExecuteFunc("sc6_InitGeometry")\ncall ExecuteFunc("sc6_InitRoutes")\n'
          'call ExecuteFunc("sc6_InitTriggers")\ncall TimerStart(CreateTimer(),0.,false,function sc6_LateInit)\n'
          'call xNm()\n', fn="main")
    s, e = S.fn_span("main")
    body = S.text[s:e]
    assert body.endswith("\nendfunction")
    body = body[: -len("\nendfunction")] + '\nset sc6_mainDone=true\nendfunction'
    S.text = S.text[:s] + body + S.text[e:]
    S.log.append({"patch": "main_sc6_done_flag", "count": 1})
    # remember init errors for the -sc6 diagnostics (WKm is Wurst's error(), it crashes the thread)
    S.sub("WKm_sc6_error_log", "local real ZKm\nif RiR then\n",
          "local real ZKm\nset sc6_errN=sc6_errN+1\nset sc6_lastErr=MKm\n"
          "if sc6_firstPkgErr==\"\" and SubString(MKm,0,26)==\"Could not initialize packa\" then\n"
          "set sc6_firstPkgErr=MKm\nendif\nif RiR then\n", fn="WKm")
    # helper players that collided with 6P bot slots
    S.sub("Edm_neutral_passive", "set Edm=Player(20)\n", "set Edm=Player(PLAYER_NEUTRAL_PASSIVE)\n")
    S.sub("c3A_neutral_passive", "set c3A=Player(19)\n", "set c3A=Player(PLAYER_NEUTRAL_PASSIVE)\n")
    S.sub("QeT_neutral_passive", "set QeT=CreateUnit(Player(23),$7564756d,1000.,1000.,0.)",
          "set QeT=CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE),$7564756d,1000.,1000.,0.)")


def build_config(layout):
    L = [
        "function config takes nothing returns nothing",
        "local integer i=0",
        "local integer j",
        "local integer k",
        'call SetMapName("|cFF00FF00Survival Chaos Reborn v1.59c [6P Hex T15]|r")',
        'call SetMapDescription("Join us for feedback: https://discord.gg/y9JuVjhJZA |n|nSite: https://w3battle.net")',
        "call SetPlayers(12)",
        "call SetTeams(12)",
        "call SetGamePlacement(MAP_PLACEMENT_TEAMS_TOGETHER)",
    ]
    for p in layout["positions"]:
        bx, by = p["base"]
        for k in range(2):
            L.append(f"call DefineStartLocation({p['g'] + 6 * k},{lib.jr(bx)},{lib.jr(by)})")
    L += [
        "loop",
        "exitwhen i>11",
        "call SetPlayerStartLocation(Player(i),i)",
        "call ForcePlayerStartLocation(Player(i),i)",
        "call SetPlayerColor(Player(i),ConvertPlayerColor(i))",
        "call SetPlayerTeam(Player(i),ModuloInteger(i,6))",
        "call SetPlayerState(Player(i),PLAYER_STATE_ALLIED_VICTORY,1)",
        "if i<6 then",
        "call SetPlayerRacePreference(Player(i),RACE_PREF_RANDOM)",
        "call SetPlayerRaceSelectable(Player(i),true)",
        "call SetPlayerController(Player(i),MAP_CONTROL_USER)",
        "else",
        "call SetPlayerRacePreference(Player(i),RACE_PREF_HUMAN)",
        "call SetPlayerRaceSelectable(Player(i),false)",
        "call SetPlayerController(Player(i),MAP_CONTROL_COMPUTER)",
        "endif",
        "set i=i+1",
        "endloop",
        "set i=0",
        "loop",
        "exitwhen i>11",
        "set j=0",
        "loop",
        "exitwhen j>11",
        "if i!=j and ModuloInteger(i,6)==ModuloInteger(j,6) then",
        "call SetPlayerAllianceStateAllyBJ(Player(i),Player(j),true)",
        "call SetPlayerAllianceStateVisionBJ(Player(i),Player(j),true)",
        "endif",
        "set j=j+1",
        "endloop",
        "set i=i+1",
        "endloop",
        "set i=0",
        "loop",
        "exitwhen i>11",
        "call SetStartLocPrioCount(i,0)",
        "set i=i+1",
        "endloop",
        "endfunction",
    ]
    return "\n".join(L)


def patch_config_b3a(S, layout):
    S.replace_fn("config", build_config(layout))
    S.replace_fn("b3A", "\n".join([
        "function b3A takes nothing returns nothing",
        "local integer y3A=0",
        "// [HEX-6P] 12 slots: human g, one lane bot g+6 (DvR; HtR/NSR = same bot, 4P had 3 bots)",
        "loop",
        "exitwhen y3A>5",
        "set NAR[y3A]=y3A",
        "set DvR[y3A]=Player(y3A+6)",
        "set HtR[y3A]=Player(y3A+6)",
        "set NSR[y3A]=Player(y3A+6)",
        "set y3A=y3A+1",
        "endloop",
        "set y3A=0",
        "loop",
        "exitwhen y3A>11",
        "set GVR[y3A]=ModuloInteger(y3A,6)",
        "set ZUR[y3A]=Player(GVR[y3A])",
        "set y3A=y3A+1",
        "endloop",
        "loop",
        "exitwhen y3A>27",
        "set GVR[y3A]=y3A",
        "set ZUR[y3A]=Player(y3A)",
        "set y3A=y3A+1",
        "endloop",
        "endfunction",
    ]))


def patch_position_helpers(S):
    S.replace_fn("SNs", "\n".join([
        "function SNs takes player oNs returns integer",
        "local integer i=GetPlayerId(oNs)",
        "if oNs!=null and i>=0 and i<=5 then",
        "return i",
        "endif",
        "return 6",
        "endfunction",
    ]))
    # callers test the 'none' sentinel 4
    S.sub("Ris_sentinel", "if Tis!=4 and qKs!=3 then", "if Tis!=6 and qKs!=3 then", fn="Ris")
    S.sub("rDm_sentinel", "if mDm!=4 and uDm!=3 then", "if mDm!=6 and uDm!=3 then", fn="rDm")
    S.sub("ZMs_dlR_sentinel", "if DMs!=4 and SGs!=3 then\nset EM[DGs]=dlR[DMs*3+SGs]",
          "if DMs!=6 and SGs!=3 then\nset EM[DGs]=dlR[DMs*3+SGs]", fn="ZMs")
    # JNA: index -> player, clockwise from the top (4P order T,R,B,L)
    S.replace_fn("JNA", "\n".join([
        "function JNA takes integer bNA returns player",
        "return Player(ModuloInteger(-bNA,6))",
        "endfunction",
    ]))
    S.replace_fn("ehu", "\n".join([
        "function ehu takes player Dhu returns string",
        "local integer i=GetPlayerId(Dhu)",
        "if Dhu!=null and i>=0 and i<=5 then",
        "return sc6_posName[i]",
        "endif",
        "return a3m(Dhu)",
        "endfunction",
    ]))
    # tournament snake order over 6 players (4P: mod 4 / mod 8 / 3-r)
    S.replace_fn("b7A", "\n".join([
        "function b7A takes integer u7A returns player",
        "local integer r7A=ModuloInteger(u7A,6)",
        "if ModuloInteger(u7A,12)>=6 then",
        "set r7A=5-r7A",
        "endif",
        "set wd=JNA(r7A)",
        "return wd",
        "endfunction",
    ]))
    for fn, flag in (("Mws", "kTT"), ("aRm", "Zy"), ("jfA", "urT")):
        S.replace_fn(fn, "\n".join([
            f"function {fn} takes nothing returns boolean",
            "local integer i=0",
            "local player p",
            "loop",
            "exitwhen i>5",
            "set p=Player(i)",
            f"if xYm(p) and GetPlayerController(p)==MAP_CONTROL_USER and(not {flag}[i]) then",
            "set p=null",
            "return true",
            "endif",
            "set i=i+1",
            "endloop",
            "set p=null",
            "return false",
            "endfunction",
        ]))
    # Lane unit owner: the team bot g+6 (4P: one of 3 bots Player(p+4*rand(1,3)); the WC3 1.29/1.30 lobby
    # gives this map 12 slots = one bot per team)
    S.replace_fn("dCu", "\n".join([
        "function dCu takes player TCu returns player",
        "local integer RCu=GetPlayerId(TCu)",
        "if RCu>=0 and RCu<=5 then",
        "return Player(RCu+6)",
        "endif",
        "return TCu",
        "endfunction",
    ]))
def patch_lanes(S):
    # INR (first lane waypoint), tKR (lane tag), dlR (spawn exit rect) for 6 positions x 3 lanes
    old_start = "set yos=UX\nset INR[0]=17\n"
    old_end = "set tKR[11]=6\nset dlR[11]=yos\n"
    new = "\n".join([
        "set yos=null",
        "set bos=null",
        "call sc6_InitLaneTables()",
    ]) + "\n"
    S.between("los_lane_tables_6p", old_start, old_end, new, fn="los")
    # tag every lane spawn with its lane (router target selection)
    S.sub("M1A_tag_lane", "call SaveInteger(lgT,GetHandleId(v1A),0,a1A)\n",
          "call SaveInteger(lgT,GetHandleId(v1A),0,a1A)\ncall sc6_TagLane(v1A,F1A)\n", fn="M1A")
    # disable every old 4P waypoint trigger registration (replaced by sc6_InitTriggers)
    S.resub("G3m_disable_4p_waypoints", r"(?m)^call TriggerRegisterEnterRegion\(C3m,x3m,null\)$",
            "// [HEX-6P] 4P waypoint trigger disabled (sc6 router)", count=57, fn="G3m")
    # Dvd / LNu: idle re-route by sector instead of 4P quadrant rects
    for fn, unit_expr, local in (("Dvd", "GetEnumUnit()", "bvd"), ("LNu", None, "ENu")):
        if fn == "Dvd":
            head = ["function Dvd takes nothing returns nothing", "local unit bvd=GetEnumUnit()"]
        else:
            head = ["function LNu takes unit ENu returns nothing"]
        body = head + [
            f"call sc6_Reroute({local})",
        ]
        if fn == "Dvd":
            body.append("set bvd=null")
        body.append("endfunction")
        S.replace_fn(fn, "\n".join(body))


def patch_lys(S):
    fn = "LYs"
    S.sub("LYs_CuR_YdT_6",
          "set CuR[0]=false\nset CuR[1]=false\nset CuR[2]=false\nset CuR[3]=false\n"
          "set YdT[0]=8\nset YdT[1]=8\nset YdT[2]=8\nset YdT[3]=8\n",
          "set NYs=0\nloop\nexitwhen NYs>5\nset CuR[NYs]=false\nset YdT[NYs]=8\nset NYs=NYs+1\nendloop\n", fn=fn)
    S.sub("LYs_camera_fog",
          "call SetCameraFieldForPlayer(Player(0),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
          "call SetCameraFieldForPlayer(Player(1),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
          "call SetCameraFieldForPlayer(Player(2),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
          "call SetCameraFieldForPlayer(Player(3),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
          "call FogModifierStart(CreateFogModifierRect(Player(16),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))\n"
          "call FogModifierStart(CreateFogModifierRect(Player(17),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))\n"
          "call FogModifierStart(CreateFogModifierRect(Player(18),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))\n"
          "call FogModifierStart(CreateFogModifierRect(Player(19),FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))\n",
          "set NYs=0\nloop\nexitwhen NYs>5\n"
          "call SetCameraFieldForPlayer(Player(NYs),CAMERA_FIELD_TARGET_DISTANCE,2900.,0.)\n"
          "set NYs=NYs+1\nendloop\n"
          "call FogModifierStart(CreateFogModifierRect(BsR,FOG_OF_WAR_VISIBLE,bj_mapInitialPlayableArea,true,false))\n",
          fn=fn)
    S.sub("LYs_scorescreen_foodcap",
          "set NYs=4\nloop\nset NYs=NYs+1\ncall SetPlayerOnScoreScreen(Player(NYs),false)\nexitwhen NYs>23\nendloop\n"
          "call SetPlayerState(Player(0),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\n"
          "call SetPlayerState(Player(1),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\n"
          "call SetPlayerState(Player(2),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\n"
          "call SetPlayerState(Player(3),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\n",
          "set NYs=5\nloop\nset NYs=NYs+1\ncall SetPlayerOnScoreScreen(Player(NYs),false)\nexitwhen NYs>10\nendloop\n"
          "set NYs=0\nloop\nexitwhen NYs>5\ncall SetPlayerState(Player(NYs),PLAYER_STATE_RESOURCE_FOOD_CAP,60)\n"
          "set NYs=NYs+1\nendloop\n", fn=fn)
    # old 4P flyer fences (Lk..luT) are replaced by sc6 fences
    for r in ("Lk", "Mr", "Zt", "vTR", "Sr", "GNT", "RSR", "iBT", "h7T", "dY", "kN", "ts", "kTR", "SHT", "Jm", "luT"):
        S.sub(f"LYs_disable_fence_{r}",
              f"set nYs={r}\nset hYs=CreateRegion()\ncall RegionAddRect(hYs,nYs)\ncall TriggerRegisterEnterRegion(tYs,hYs,null)\n",
              f"set nYs={r}\nset hYs=CreateRegion()\ncall RegionAddRect(hYs,nYs)\n", fn=fn)
    # shrine copies: 6 shrines x 6 players
    S.between("LYs_shrine_copies_6x6", "set lvR[0]=-3070.\n", "set SI[33]=yxT[3]\nset QYs=yxT[3]\ncall ShowUnit(QYs,false)\n",
              "call sc6_CreateShrineCopies()\n", fn=fn)
    # seat assignment: position == player id (no shuffle), 6 players
    S.sub("LYs_seat_identity",
          "set NYs=qbm(0,1,2,3)\nset gYs=0\nloop\nexitwhen gYs>5\nset aYs=aCs(NYs)\nif aYs>0 then\nset aYs=aYs-1\nendif\n"
          "set aYs=GetRandomInt(0,aYs)\nset PYs=gvm(NYs,aYs)\ncall MeA(NYs,PYs)\n",
          "set gYs=0\nloop\nexitwhen gYs>5\nset PYs=gYs\n", fn=fn)
    S.sub("LYs_seat_pos_switch",
          "if wYs==0 then\nset FYs=0\nelseif wYs==1 then\nset FYs=1\nelseif wYs==2 then\nset FYs=2\nelseif wYs==3 then\nset FYs=3\nelse\n",
          "if wYs>=0 and wYs<=5 then\nset FYs=PYs\nelse\n", fn=fn)
    S.sub("LYs_seat_names",
          'set wYs=YkR[FYs]\nif wYs==0 then\nset jYs=Player(JeR[FYs])\ncall SetPlayerName(jYs,"Top Player")\nset IRT=Player(JeR[FYs])\nset gl[JeR[FYs]]=90\n'
          'elseif wYs==1 then\nset jYs=Player(JeR[FYs])\ncall SetPlayerName(jYs,"Right Player")\nset c8T=Player(JeR[FYs])\nset gl[JeR[FYs]]=0\n'
          'elseif wYs==2 then\nset jYs=Player(JeR[FYs])\ncall SetPlayerName(jYs,"Bottom Player")\nset mU=Player(JeR[FYs])\nset gl[JeR[FYs]]=$10e\n'
          'elseif wYs==3 then\nset jYs=Player(JeR[FYs])\ncall SetPlayerName(jYs,"Left Player")\nset N1T=Player(JeR[FYs])\nset gl[JeR[FYs]]=$b4\n'
          'else\ncall DisplayTimedTextToPlayer(uTR,0.,0.,JZ,"Error player Position -> [None]")\nendif\n',
          "set wYs=YkR[FYs]\nif wYs>=0 and wYs<=5 then\nset jYs=Player(JeR[FYs])\n"
          "call SetPlayerName(jYs,sc6_posName[wYs])\nset gl[JeR[FYs]]=R2I(sc6_ang[wYs])\n"
          'else\ncall DisplayTimedTextToPlayer(uTR,0.,0.,JZ,"Error player Position -> [None]")\nendif\n', fn=fn)
    # neutral bonus buildings: create the 12 directly (bC test mode branch)
    S.between("LYs_gates_bC", "call GroupEnumUnitsInRect(BYs,bj_mapInitialPlayableArea,Condition(C2))\nloop\n",
              "call GroupClear(BYs)\ncall DestroyGroup(BYs)\n",
              "call sc6_CreateGates()\ncall DestroyGroup(BYs)\n", fn=fn)
    S.sub("LYs_shrine_tiers", "set NYs=0\nloop\nexitwhen NYs>5\nset SDT[NYs]=1\n",
          "set NYs=0\nloop\nexitwhen NYs>5\nset SDT[NYs]=1\n", fn=fn)


def patch_lis(S):
    fn = "Lis"
    s, e = S.fn_span(fn)
    body = S.text[s:e]
    a = body.index("if gl[xis]==90 then\nset Zis=sd[1]\n")
    b = body.index("call AddUnitToStock(vAR[xis],NkT[xis],2,4)")
    block = body[a:b]
    if block.count("set EQ[xis]=CreateUnit(") != 4:
        raise PatchError("Lis: unexpected base builder block")
    new = "\n".join([
        "// [HEX-6P] generic base builder (4P layout rotated into the 6 hexagon positions)",
        "set Gis=gl[xis]",
        "set Cis=Player(xis)",
        "set cis=QmT[xis]",
        "call sc6_PreBuild(xis)",
        "set EQ[xis]=CreateUnit(Cis,cis,sc6_bldX[xis*10],sc6_bldY[xis*10],Gis*1.+180.)",
        "set Zis=EQ[xis]",
        "set Gis=rRR[xis]",
        "call UnitAddAbility(Zis,Gis)",
        "set Zis=EQ[xis]",
        "set Gis=rRR[xis]",
        "call UnitMakeAbilityPermanent(Zis,true,Gis)",
        "set Gis=gl[xis]",
        "set cis=NwT[xis]",
        "set vAR[xis]=CreateUnit(Cis,cis,sc6_bldX[xis*10+1],sc6_bldY[xis*10+1],Gis*1.-90.)",
        "set XxR[xis]=CreateUnit(Cis,cis,sc6_bldX[xis*10+2],sc6_bldY[xis*10+2],Gis*1.+90.)",
        "set o4T[xis]=CreateUnit(Cis,cis,sc6_bldX[xis*10+3],sc6_bldY[xis*10+3],Gis*1.+180.)",
        "set sc6_twr[xis*4+0]=CreateUnit(Cis,nS[xis],sc6_bldX[xis*10+4],sc6_bldY[xis*10+4],Gis*1.+135.)",
        "set sc6_twr[xis*4+1]=CreateUnit(Cis,nS[xis],sc6_bldX[xis*10+5],sc6_bldY[xis*10+5],Gis*1.+45.)",
        "set sc6_twr[xis*4+2]=CreateUnit(Cis,nS[xis],sc6_bldX[xis*10+6],sc6_bldY[xis*10+6],Gis*1.-45.)",
        "set sc6_twr[xis*4+3]=CreateUnit(Cis,nS[xis],sc6_bldX[xis*10+7],sc6_bldY[xis*10+7],Gis*1.-135.)",
        "set EYT[xis]=CreateUnit(Cis,ayT[xis],sc6_bldX[xis*10+8],sc6_bldY[xis*10+8],270.)",
        "call sc6_PostBuild(xis,EQ[xis],vAR[xis],XxR[xis],o4T[xis],EYT[xis])",
        "if AFT then",
        "set Zis=EYT[xis]",
        "set Cis=GetOwningPlayer(Zis)",
        "set Zis=EYT[xis]",
        "set Gis=GetUnitTypeId(Zis)",
        "// [HEX-6P] exactly like 4P: L3T is created on the (still visible) EYT and WC3 puts it right next to it,",
        "// wherever EYT ended up (playtest 6: two fixed spots ended up 660 apart)",
        "set Wis=yQA(EYT[xis])",
        "set jis=bUT",
        "set L3T[xis]=Lcm(Cis,Gis,Wis,jis,180.)",
        "set Zis=L3T[xis]",
        "call ShowUnit(Zis,false)",
        "endif",
        "set Zis=EYT[xis]",
        "call ShowUnit(Zis,false)",
        "",
    ])
    body = body[:a] + new + body[b:]
    S.text = S.text[:s] + body + S.text[e:]
    S.log.append({"patch": "Lis_generic_base_builder", "count": 1})
    # bounds already changed by the line edit list; assert them
    S.sub("Lis_xis_le_5", "if V7 and xis>=0 and xis<=5 and mLT[xis]!=0 then",
          "if V7 and xis>=0 and xis<=5 and mLT[xis]!=0 then", fn=fn)
    # the race terrain decoration below re-derives the terrain pathing; restore the 6P forest walls afterwards
    S.sub("Lis_restore_pathing", "if V7 and xis>=0 and xis<=5 and mLT[xis]!=0 then",
          "if V7 and xis>=0 and xis<=5 and mLT[xis]!=0 then", fn=fn)
    S.sub("Lis_chosen_msg_loop", "exitwhen Bis or cis>5\n", "exitwhen Bis or cis>5\n", fn=fn)


def patch_xnm_gates(S, layout):
    # xNm: shrines from the 6 hexagon sectors, no beastiary placeholders, centre ward at (0,0)
    lines = ["function xNm takes nothing returns nothing", "local player wNm=Player(PLAYER_NEUTRAL_PASSIVE)",
             "local integer k=0"]
    for s in layout["sectors"]:
        k = s["s"]
        sx, sy = s["shrine"]
        r = s["shrine_rect"]
        lines += [
            f"set O4T[{k}]={lib.jr(sx)}",
            f"set IhT[{k}]={lib.jr(sy)}",
            f"set SX[{k}]=CreateUnit(wNm,{SHRINE_TYPES[k]},O4T[{k}],IhT[{k}],270.)",
            f"set VrR[{k}]={lib.rect_expr(r)}",
            f"set SI[{100 + k}]=SX[{k}]",
            f"set QGR[{k}]=$64",
        ]
    lines += [
        'if GetLocalizedString("REFORGED")!="REFORGED" then',
        "set ebT=CreateUnit(wNm,$6f30365a,0.,0.,360.)",
        "else",
        "set ebT=CreateUnit(wNm,$6f303342,0.,0.,90.)",
        "call DisableTrigger(RM)",
        "endif",
        "set wNm=null",
        "endfunction",
    ]
    S.replace_fn("xNm", "\n".join(lines))
    # M4d: create the 12 neutral bonus buildings directly by index
    s, e = S.fn_span("M4d")
    body = S.text[s:e]
    a = body.index("call GroupEnumUnitsInRect(a4d,bj_mapInitialPlayableArea,Condition(C2))\nloop\n")
    b = body.index("endloop\n", body.index("set XX[v4d]=F4d", a)) + len("endloop\n")
    body = body[:a] + "call sc6_CreateGates()\n" + body[b:]
    S.text = S.text[:s] + body + S.text[e:]
    S.log.append({"patch": "M4d_create_12_gates", "count": 1})


def patch_svs(S):
    fn = "SVs"
    # extra locals
    s, e = S.fn_span(fn)
    body = S.text[s:e]
    last_local = list(re.finditer(r"(?m)^local [^\n]*\n", body))[-1]
    body = body[:last_local.end()] + "local integer sc6g\nlocal integer sc6k0\nlocal integer sc6k1\nlocal integer sc6k2\nlocal integer sc6k3\nlocal integer sc6s\n" + body[last_local.end():]
    # lost-barracks label by neighbour direction
    a = body.index('if Oes==0 then\nset Hes="Middle"\nelseif Oes==2 then\nset mVs=SNs(Bes)\n')
    b = body.index('else\nset Hes=""\nendif\n', a) + len('else\nset Hes=""\nendif\n')
    body = body[:a] + ('if Oes==0 then\nset Hes="Middle"\nelseif Oes==2 then\n'
                       'set Hes=sc6_dirName[ModuloInteger(GetPlayerId(Bes)+5,6)]\nelseif Oes==1 then\n'
                       'set Hes=sc6_dirName[ModuloInteger(GetPlayerId(Bes)+1,6)]\nelse\nset Hes=""\nendif\n') + body[b:]
    # the four per-position defeat blocks -> one generic block (template: Bottom block)
    a = body.index("if Bes==mU then\nset CuR[0]=true\nset AVs=mU\n")
    b_t = body.index("if Bes==IRT then\nset CuR[1]=true\nset AVs=IRT\n")
    end = body.index("call qps(Yw[Zes])\n", b_t)
    tpl = body[a:b_t]
    if not tpl.endswith("call Pgu(AVs)\nendif\n"):
        raise PatchError("SVs: unexpected end of the Bottom defeat block")
    tpl = tpl.replace("if Bes==mU then\nset CuR[0]=true\nset AVs=mU\n",
                      "set sc6g=GetPlayerId(Bes)\nset sc6k0=sc6_PosAdjGate(sc6g,0)\nset sc6k1=sc6_PosAdjGate(sc6g,1)\n"
                      "set sc6k2=sc6_PosAdjGate(sc6g,2)\nset sc6k3=sc6_PosAdjGate(sc6g,3)\n"
                      "if Bes!=null and sc6g>=0 and sc6g<=5 then\nset CuR[sc6g]=true\nset AVs=Bes\n", 1)
    tpl, n = re.subn(r"\b(XX|BA|UZ)\[([3-6])\]", lambda m: f"{m.group(1)}[sc6k{int(m.group(2)) - 3}]", tpl)
    if n != 92:
        raise PatchError(f"SVs: {n} gate index rewrites (expected 92)")
    ho_a = tpl.index("set Oes=GetPlayerId(AVs)\nset jes=c8[Oes]\n")
    ho_b = tpl.index("call Pgu(AVs)\nendif\n", ho_a)
    tpl = tpl[:ho_a] + ("set Oes=GetPlayerId(AVs)\nset sc6s=0\nloop\nexitwhen sc6s>5\nset jes=SI[sc6s*10+Oes]\n"
                        "if jes!=null and not IsUnitHidden(jes) then\nset dVs=Player(Oes+6)\ncall SetUnitOwner(jes,dVs,false)\nendif\n"
                        "set sc6s=sc6s+1\nendloop\n") + tpl[ho_b:]
    if re.search(r"(?<![A-Za-z0-9_])(mU|IRT|N1T|c8T)(?![A-Za-z0-9_])", tpl):
        raise PatchError("SVs: position global left in generic block")
    body = body[:a] + tpl + body[end:]
    # units inside the fallen base pass through to the far side
    a = body.index("set Xes=Filter(sDT)\nset AVs=Sj\nif AVs==mU then\n")
    b = body.index("endloop\ncall GroupClear(Wes)\ncall DestroyBoolExpr(Xes)\nset ZvT[Zes]=true\n", a)
    body = body[:a] + ("set Xes=Filter(sDT)\ncall GroupEnumUnitsInRect(Wes,sc6_bigRect[Zes],Xes)\nset Ees=Wes\nloop\n"
                       "exitwhen FirstOfGroup(Ees)==null\nset jes=FirstOfGroup(Ees)\ncall GroupRemoveUnit(Ees,jes)\n"
                       "call sc6_RedirectFallen(jes,Zes)\n") + body[b:]
    # camp flag at the fallen base
    a = body.index("set AVs=dCu(Player(Zes))\nif Bes==mU then\n")
    b = body.index("call CreateUnit(AVs,$6e737063,RVs,GetRectCenterY(NxR),90.)\n", a) + len("call CreateUnit(AVs,$6e737063,RVs,GetRectCenterY(NxR),90.)\n")
    body = body[:a] + "set AVs=dCu(Player(Zes))\ncall CreateUnit(AVs,$6e737063,GetRectCenterX(sc6_bigRect[Zes]),GetRectCenterY(sc6_bigRect[Zes]),90.)\n" + body[b:]
    # close the neighbour lanes that pointed at the fallen base
    a = body.index("set Xes=Filter(Ek)\nif Bes==mU then\n")
    b = body.index("endloop\ncall GroupClear(Wes)\ncall DestroyBoolExpr(Xes)\nset fes=EYT[Zes]\n", a)
    body = body[:a] + "set Xes=Filter(Ek)\ncall sc6_CloseLanes(Zes)\n" + body[b + len("endloop\ncall GroupClear(Wes)\n"):]
    # two players left: keep two opposite shrines
    a = body.index("call VDd(Les,Zes)\nif GetRandomInt(1,2)==1 then\nset fes=SX[1]\n")
    b = body.index("set lt=true\nset nP=true\nendif\n", a) + len("set lt=true\nset nP=true\nendif\n")
    body = body[:a] + "call VDd(Les,Zes)\ncall sc6_ReduceShrines()\n" + body[b:]
    # last player standing wins
    old = ("if not CuR[0]then\ncall obm(mU)\nelseif not CuR[1]then\ncall obm(IRT)\nelseif not CuR[2]then\n"
           "call obm(N1T)\nelseif not CuR[3]then\ncall obm(c8T)\nendif\n")
    if body.count(old) != 1:
        raise PatchError("SVs: obm chain not found")
    body = body.replace(old, "set sc6s=0\nloop\nexitwhen sc6s>5\nif not CuR[sc6s] then\ncall obm(Player(sc6s))\nset sc6s=6\nendif\n"
                             "set sc6s=sc6s+1\nendloop\n")
    S.text = S.text[:s] + body + S.text[e:]
    S.log.append({"patch": "SVs_generic_6p_defeat", "count": 1})
    bad = re.findall(r"(?<![A-Za-z0-9_])(mU|IRT|N1T|c8T|d0T|kaT|Gj|gM)(?![A-Za-z0-9_])", S.fn_text(fn))
    if bad:
        raise PatchError(f"SVs: 4P references left: {sorted(set(bad))}")


def replace_if_chain(S, fn, head, new, label, count=None, find_fn=None):
    """Replaces each complete if-chain whose first line equals `head` by `new`."""
    if fn is None:
        idx = S.text.index("\n" + find_fn + "\n")
        fn = re.findall(r"(?m)^function (\w+) takes", S.text[:idx])[-1]
    s, e = S.fn_span(fn)
    lines = S.text[s:e].split("\n")
    i, n = 0, 0
    nl = new.rstrip("\n").split("\n")
    while i < len(lines):
        if lines[i] == head:
            _, end = _if_end(lines, i)
            lines[i:end + 1] = nl
            n += 1
            i += len(nl)
        else:
            i += 1
    if count is not None and n != count:
        raise PatchError(f"[{label}] replaced {n} chains, expected {count}")
    if n == 0:
        raise PatchError(f"[{label}] no chain found")
    S.text = S.text[:s] + "\n".join(lines) + S.text[e:]
    S.log.append({"patch": label, "fn": fn, "count": n})


def patch_game_flow(S):
    # loser score / winner (4P: 1000/2000/3000 + 4000)
    S.sub("Pgu_bounds", "if Qgu<0 or Qgu>3 or j2T[Qgu] or rwT then", "if Qgu<0 or Qgu>5 or j2T[Qgu] or rwT then", fn="Pgu")
    S.sub("Pgu_rank_gold", "set Qgu=(5-Ngu)*$3e8\n", "set Qgu=(7-Ngu)*$3e8\n", fn="Pgu")
    S.sub("obm_players", "set Abm[0]=mU\nset Abm[1]=IRT\nset Abm[2]=N1T\nset Abm[3]=c8T\n",
          "set Abm[0]=Player(0)\nset Abm[1]=Player(1)\nset Abm[2]=Player(2)\nset Abm[3]=Player(3)\nset Abm[4]=Player(4)\nset Abm[5]=Player(5)\n", fn="obm")
    S.sub("obm_loops", "set sbm=0\nloop\nexitwhen sbm>3\n", "set sbm=0\nloop\nexitwhen sbm>5\n", count=2, fn="obm")
    S.sub("obm_winner_gold", "call SetPlayerState(dbm,ybm,$fa0)\n", "call SetPlayerState(dbm,ybm,$1770)\n", fn="obm")
    S.sub("obm_result_loop", "exitwhen Jbm or sbm==4\n", "exitwhen Jbm or sbm==6\n", fn="obm")
    # teleport (A0R5): target must not stand in a living enemy base
    replace_if_chain(S, "sVd", "if Qed==mU then", "set hed=sc6_TeleportAllowed(GetPlayerId(Qed),ged,Ped)", "sVd_base_check_6p", count=2)
    # base rect / defeat-flag chains
    for fn in ("eus", "pUd"):
        collapse_chains(S, fn, f"{fn}_pos_chains")
        S.resub(f"{fn}_cur_index_chain",
                r"if (\w+)==mU then\nset (\w+)=0\nelseif \1==IRT then\nset \2=1\nelseif \1==N1T then\nset \2=2\nelseif \1==c8T then\nset \2=3\nelse\nset \2=-1\nendif",
                r"set \2=GetPlayerId(\1)\nif \1==null or \2<0 or \2>5 then\nset \2=-1\nendif", count=1, fn=fn)
    # FWd scanned the Bottom base for every computer (4P bug) -> own base
    S.sub("FWd_own_base", "call GroupEnumUnitsInRect(nWd,d0T,hWd)", "call GroupEnumUnitsInRect(nWd,sc6_bigRect[tWd],hWd)", fn="FWd")


def patch_bonus_lists(S):
    S.replace_fn("XNs", "\n".join([
        "function XNs takes nothing returns boolean",
        "local integer i=0",
        "loop",
        "exitwhen i>5",
        "set sc6_bag[i]=Y9d()",
        "set sc6_pool[i]=Y9d()",
        "call Ylu(sc6_pool[i],1,2,3,4,5,6,7,8,9,10,11,12)",
        "set i=i+1",
        "endloop",
        "set meT=sc6_bag[0]",
        "set qU=sc6_pool[0]",
        "set eiT=sc6_bag[3]",
        "set MTR=sc6_pool[3]",
        "set xaT=sc6_bag[1]",
        "set pMT=sc6_pool[1]",
        "set D2=sc6_bag[4]",
        "set P3T=sc6_pool[4]",
        "return true",
        "endfunction",
    ]))
    for fn, n in (("onu", 1), ("K7m", 1), ("bKd", 1), ("cSA", 1), ("ZMs", None)):
        collapse_chains(S, fn, f"{fn}_bonus_lists", expect=n)


def patch_income_ai_vision(S):
    # IUA $7f1: steal 100 gold from every living enemy position
    first = ("set CkA=mU\nif IsPlayerEnemy(CkA,FkA) and(not CuR[0]) then\nset CkA=mU\nset gkA=GetPlayerId(CkA)\n"
             "set NkA=$64\ncall eas(mU,-$64)\n")
    S.sub("IUA_7f1_first_block", first, first.replace("set NkA=$64\n", "set NkA=NkA+$64\n"), fn="IUA")
    tpl = ("set CkA=mU\nif IsPlayerEnemy(CkA,FkA) and(not CuR[0]) then\nset CkA=mU\nset gkA=GetPlayerId(CkA)\n"
           "set NkA=NkA+$64\ncall eas(mU,-$64)\nset EH[gkA]=EH[gkA]-$64\nset StT[gkA]=StT[gkA]-$64\nset inT[gkA]=inT[gkA]-$64\nendif\n")
    expand_blocks(S, "IUA", "IUA_7f1_6p", tpl)
    tpl = ("set FkA=mU\nset LkA=PLAYER_STATE_RESOURCE_FOOD_USED\nif GetPlayerState(FkA,LkA)==60 then\nset FkA=mU\n"
           "set LkA=PLAYER_STATE_RESOURCE_FOOD_USED\ncall SetPlayerState(FkA,LkA,0)\ncall i9A(mU,1)\nendif\n")
    expand_blocks(S, "IUA", "IUA_815_income_6p", tpl)
    tpl = ("if not CuR[0]then\nset FkA=mU\nset LkA=PLAYER_STATE_RESOURCE_FOOD_CAP\ncall SetPlayerState(FkA,LkA,60)\n"
           "set FkA=mU\nset LkA=PLAYER_STATE_RESOURCE_FOOD_USED\nset CkA=mU\nset qkA=PLAYER_STATE_RESOURCE_FOOD_USED\n"
           "set NkA=GetPlayerState(CkA,qkA)+1\ncall SetPlayerState(FkA,LkA,NkA)\nendif\n")
    expand_blocks(S, "IUA", "IUA_815_clock_6p", tpl)
    # periodic +60 gold for every living position
    S.replace_fn("cjA", "\n".join([
        "function cjA takes nothing returns nothing",
        "local integer GjA=0",
        "loop",
        "exitwhen GjA>5",
        "if not CuR[GjA] then",
        "call eas(Player(GjA),60)",
        "set StT[GjA]=StT[GjA]+60",
        "set EH[GjA]=EH[GjA]+60",
        "endif",
        "set GjA=GjA+1",
        "endloop",
        "set ML=ML+60",
        "endfunction",
    ]))
    # computer AI defence of barracks: one block per position
    s, e = S.fn_span("Jid")
    body = S.text[s:e]
    lines = body.split("\n")
    i0 = lines.index("set qKd=mU")
    _, end0 = _if_end(lines, i0 + 1)
    tpl_lines = lines[i0:end0 + 1]
    # end of the 4th block
    j = end0 + 1
    for pos in ("IRT", "N1T", "c8T"):
        if lines[j] != f"set qKd={pos}":
            raise PatchError(f"Jid: expected block for {pos}, got {lines[j]!r}")
        _, endj = _if_end(lines, j + 1)
        j = endj + 1
    tpl = "\n".join(tpl_lines)
    new = []
    for k in range(6):
        new.append(re.sub(r"(?<![A-Za-z0-9_$])mU(?![A-Za-z0-9_])", f"Player({k})", tpl))
    lines[i0:j] = "\n".join(new).split("\n")
    S.text = S.text[:s] + "\n".join(lines) + S.text[e:]
    S.log.append({"patch": "Jid_6_blocks", "count": 1})
    # enabling the per-position AI triggers
    S.resub("ZMs_ai_any_computer",
            r"(?m)^elseif GetPlayerController\(mU\)==MAP_CONTROL_COMPUTER or GetPlayerController\(IRT\)==MAP_CONTROL_COMPUTER or GetPlayerController\(N1T\)==MAP_CONTROL_COMPUTER or GetPlayerController\(c8T\)==MAP_CONTROL_COMPUTER then$",
            "elseif sc6_AnyComputer() then", count=4, fn="ZMs")
    S.resub("ZMs_ai_enable_6p",
            r"if GetPlayerController\(mU\)==MAP_CONTROL_COMPUTER then\nset (\w+)=pRR\n(?:.*\n)*?set \1=elR\ncall EnableTrigger\(\1\)\nendif\n",
            "call sc6_EnableAiAll()\n", count=4, fn="ZMs")
    S.resub("Shu_ai_enable_6p",
            r"if Ku==mU then\nset ohu=pRR\n(?:.*\n)*?set ohu=elR\ncall EnableTrigger\(ohu\)\nendif\n",
            "call sc6_EnableAi(GetPlayerId(Ku))\n", count=1, fn="Shu")
    # pick-phase vision of the neutral buildings and shrines (and its revoke at game start)
    old = "".join(f"call UnitShareVision({u},{p},true)\n" for p, us in (
        ("IRT", ("XX[1]", "XX[2]", "XX[7]", "XX[8]", "SX[0]", "SX[1]")),
        ("mU", ("XX[3]", "XX[4]", "XX[5]", "XX[6]", "SX[2]", "SX[3]")),
        ("N1T", ("XX[5]", "XX[6]", "XX[7]", "XX[8]", "SX[0]", "SX[2]")),
        ("c8T", ("XX[1]", "XX[2]", "XX[3]", "XX[4]", "SX[1]", "SX[3]"))) for u in us)
    S.sub("HPd_intro_vision_6p", old, "call sc6_IntroVision(true)\n", fn="HPd")
    S.sub("HPd_gate_anim_12", "set EPd=1\nloop\nexitwhen EPd>8\nif XX[EPd]!=null then\ncall SetUnitAnimation(XX[EPd],\"Work\")",
          "set EPd=1\nloop\nexitwhen EPd>12\nif XX[EPd]!=null then\ncall SetUnitAnimation(XX[EPd],\"Work\")", fn="HPd")
    S.sub("HPd_shrine_ability_chain_6p", "else\ncall Pku(SX[3],3)\nendif\n",
          "else\ncall Pku(SX[3],3)\ncall Pku(SX[4],4)\ncall Pku(SX[5],5)\nendif\n", fn="HPd")
    S.resub("ZMs_revoke_intro_vision_6p",
            r"call UnitShareVision\(XX\[1\],IRT,false\)\n(?:call UnitShareVision\(XX\[\d\],(?:IRT|mU|N1T|c8T),false\)\n){15}",
            "call sc6_IntroVision(false)\n", count=4, fn="ZMs")


def patch_misc_positions(S):
    # Vulpera gold steal: per-victim counters
    replace_if_chain(S, "Ktd", "if Vtd==IRT then",
                     "if GetPlayerId(Vtd)>=0 and GetPlayerId(Vtd)<=5 then\n"
                     "set sc6_stolen[GetPlayerId(Vtd)]=sc6_stolen[GetPlayerId(Vtd)]+TZ\nendif", "Ktd_stolen_6p", count=1)
    S.replace_fn("L5d", "\n".join([
        "function L5d takes nothing returns nothing",
        "local player E5d=GetTriggerPlayer()",
        "local integer i=0",
        "if E5d==aST then",
        'call DisplayTextToPlayer(aST,0.,0.,"You have stolen: "+I2S(IeR)+" gold")',
        "loop",
        "exitwhen i>5",
        "if Player(i)!=aST then",
        'call DisplayTextToPlayer(aST,0.,0.,"You have stolen: "+I2S(sc6_stolen[i])+" from "+SSA(Player(i)))',
        "endif",
        "set i=i+1",
        "endloop",
        "else",
        'call DisplayTextToPlayer(E5d,0.,0.,"This command only works on Vulpera race!")',
        "endif",
        "set E5d=null",
        "endfunction",
    ]))
    # Dragon Keep (A0V6): 6 dragons around the caster's own base
    replace_if_chain(S, "xYA", "if kYA==IRT then", "\n".join([
        "if GetPlayerId(kYA)>=0 and GetPlayerId(kYA)<=5 then",
        "set VYA=0",
        "loop",
        "exitwhen VYA>5",
        "set vYA=dCu(kYA)",
        "set iYA=sc6_dragX[GetPlayerId(kYA)*6+VYA]",
        "set tYA=sc6_dragY[GetPlayerId(kYA)*6+VYA]",
        "call viu(kYA,vYA,iYA,tYA,270.,75.)",
        "set VYA=VYA+1",
        "endloop",
        "endif"]), "xYA_dragon_keep_6p", count=1)
    S.sub("xYA_pid_bound", "if VYA>=0 and VYA<=3 then", "if VYA>=0 and VYA<=5 then", fn="xYA")
    # Kobold Slaves: distance to own castle, nearest own first lane waypoint
    replace_if_chain(S, "pfm", "if gl[ifm]==90 then", "set Pfm=sc6_bx[ifm]\nset vfm=sc6_by[ifm]", "pfm_base_centre", count=1)
    S.between("pfm_nearest_first_wp", "set Cfm=13\nif afm==IRT then\n", "set Ffm=Ffm+1\nendloop\n",
              "set Qfm=sc6_NearestFirstWp(ifm,Pfm,vfm)\nset Ffm=Qfm\nset Cfm=Qfm\n", fn="pfm")
    # Void 'Madness': drop 30 Arakkoa on random lane points
    S.between("RIs_madness_drops", "set Lcs=GetRandomInt(1,6)\nif Lcs==1 then\n", "-4700.,0.)\nendif\n",
              "call sc6_DropOnLane(BsR,$68303149)\n", fn="RIs")
    S.between("tjm_madness_drops", "set Vjm=GetRandomInt(1,6)\nif Vjm==1 then\n", "-4700.,0.)\nendif\n",
              "call sc6_DropOnLane(BsR,$68303149)\n", fn="tjm")
    replace_if_chain(S, "btu", "if rtu==1 then",
                     "set ytu=sc6_DropOnLane(HG,$6f303255)\ncall UnitApplyTimedLife(ytu,$42544c46,60.)", "btu_lane_drops", count=1)
    S.sub("btu_random_unused", "set rtu=GetRandomInt(1,6)\n", "", fn="btu")
    replace_if_chain(S, None, "if pUm==90 then", "if RKm>=1 and RKm<=6 then\nset dKm=sc6_dirName[RKm-1]\nelse\nset dKm=\"?\"\nendif",
                     "debug_player_label_6", count=1, find_fn="if pUm==90 then")
    S.sub("midboss_centre_1", "set qcs=CreateUnit(BsR,$484d3064,60.,80.,0.)", "set qcs=CreateUnit(BsR,$484d3064,0.,0.,0.)", fn="RIs")
    S.sub("midboss_centre_2", "set Yjm=CreateUnit(BsR,$484d3064,60.,80.,0.)", "set Yjm=CreateUnit(BsR,$484d3064,0.,0.,0.)", fn="tjm")
    S.sub("rift_centre", "set U7T=CreateUnit(dCu(E1A),$6e303142,65.7,112.8,150.74)", "set U7T=CreateUnit(dCu(E1A),$6e303142,0.,0.,150.74)")
    S.sub("rift_capture_rect", "set GFR=Rect(-576.,-544.,704.,672.)", "set GFR=Rect(-640.,-608.,640.,608.)", fn="main")


SHRINE_ALIAS = ("c8", "RRR", "nSR", "yxT")
SHRINE_FLAGS = (("ONR", "gKR", "gc"), ("oDR", "iYR", "rlR"), ("jJT", "Ju", "kx"), ("AA", "wB", "wsT"))
_SHEAD = re.compile(r"^(?:if|elseif) (\w+)==(?:(c8|RRR|nSR|yxT)\[(\w+)\](?: or \1==SX\[([0-3])\])?|SX\[([0-3])\] or \1==(c8|RRR|nSR|yxT)\[(\w+)\])(?: )?then$")


def _shrine_norm(lines, k):
    out = []
    w = lambda n: r"(?<![A-Za-z0-9_$])" + re.escape(n) + r"(?![A-Za-z0-9_])"
    for l in lines:
        l = re.sub(w(SHRINE_ALIAS[k]) + r"\[", "@A[", l)
        for slot, f in enumerate(SHRINE_FLAGS[k]):
            l = re.sub(w(f), "@F" + "QWE"[slot], l)
        for other in range(4):
            if other != k and (re.search(w(SHRINE_ALIAS[other]) + r"\[", l) or any(re.search(w(f), l) for f in SHRINE_FLAGS[other])):
                return None
        l = l.replace(f"SX[{k}]", "SX[@K]").replace(f"O4T[{k}]", "O4T[@K]").replace(f"IhT[{k}]", "IhT[@K]")
        out.append(l)
    return out


def collapse_shrine_chains(S, fn, label, expect):
    """Collapses 'if U==c8[P] (or U==SX[0]) then .. elseif U==RRR[P] ..' chains into one generic branch."""
    s, e = S.fn_span(fn)
    lines = S.text[s:e].split("\n")
    # add the local shrine index after the last local
    li = max(i for i, l in enumerate(lines) if l.startswith("local "))
    lines.insert(li + 1, "local integer sc6sk")
    i, done = 0, 0
    while i < len(lines):
        m = _SHEAD.match(lines[i]) if lines[i].startswith("if ") else None
        if not m:
            i += 1
            continue
        u = m.group(1)
        pexpr = m.group(3) or m.group(7)
        branches, end = _if_end(lines, i)
        kinds = []
        for (h, a, b) in branches:
            mm = _SHEAD.match(lines[h])
            if not mm or mm.group(1) != u:
                kinds = None
                break
            alias = mm.group(2) or mm.group(6)
            kinds.append((SHRINE_ALIAS.index(alias), a, b))
        if not kinds or sorted(k for k, _, _ in kinds) != [0, 1, 2, 3]:
            i += 1
            continue
        norms = [_shrine_norm(lines[a:b], k) for k, a, b in kinds]
        if any(n is None or n != norms[0] for n in norms):
            raise PatchError(f"[{label}] shrine branches differ in {fn} at line {i}")
        body = []
        for l in norms[0]:
            l = l.replace("@A[", "SI[sc6sk*10+").replace("SX[@K]", "SX[sc6sk]")
            l = l.replace("O4T[@K]", "O4T[sc6sk]").replace("IhT[@K]", "IhT[sc6sk]")
            l = l.replace("@FQ", "sc6_rf[sc6sk*3]").replace("@FW", "sc6_rf[sc6sk*3+1]").replace("@FE", "sc6_rf[sc6sk*3+2]")
            body.append(l)
        new = [f"set sc6sk=sc6_ShrineOf({u},{pexpr})", "if sc6sk>=0 then"] + body + ["endif"]
        lines[i:end + 1] = new
        done += 1
        i += len(new)
    if done != expect:
        raise PatchError(f"[{label}] collapsed {done} shrine chains in {fn}, expected {expect}")
    S.text = S.text[:s] + "\n".join(lines) + S.text[e:]
    S.log.append({"patch": label, "fn": fn, "count": done})


CB_SINGLE_ALLOC = (
    "if PKT==0 then\nif H3R<JASS_MAX_ARRAY_SIZE then\nset H3R=H3R+1\nset {v}=H3R\nset LvT[{v}]={cb}\nelse\n"
    'call WKm("Out of memory: Could not create CallbackSingle_doAfter_ShrineScripts.")\nset {v}=0\nendif\n'
    "else\nset PKT=PKT-1\nset {v}=YbR[PKT]\nset LvT[{v}]={cb}\nendif\n")
CB_ALLOC = (
    "if xYT==0 then\nif udT<JASS_MAX_ARRAY_SIZE then\nset udT=udT+1\nset {v}=udT\nset FQ[{v}]={cb}\nelse\n"
    'call WKm("Out of memory: Could not create Callback_introWarmupAfter_ShrineScripts.")\nset {v}=0\nendif\n'
    "else\nset xYT=xYT-1\nset {v}=yS[xYT]\nset FQ[{v}]={cb}\nendif\n")


def patch_shrines(S):
    S.replace_fn("ptu", "function ptu takes unit Otu,integer jtu returns nothing\n"
                 "local integer Xtu\nlocal timer qtu\nlocal integer k=sc6_ShrineOf(Otu,jtu)\n"
                 "if k<0 or jtu<0 or jtu>5 or sc6_shrineOff[k] then\nreturn\nendif\n"
                 "set Otu=SI[k*10+jtu]\ncall SetUnitPosition(Otu,O4T[k],IhT[k])\ncall ShowUnit(Otu,true)\n"
                 + CB_SINGLE_ALLOC.format(v="Xtu", cb="$99e") +
                 "set MB[Xtu]=jtu\nset sc6_cbShrineB[Xtu]=k\nset qtu=ygd()\ncall Ehs(Xtu,qtu,.2)\nset qtu=null\nendfunction")
    S.sub("ZMs_shrine_item_refresh_generic", "c8[MB[TGs]]", "SI[sc6_cbShrineB[TGs]*10+MB[TGs]]", count=8, fn="ZMs")
    S.replace_fn("ykd", "\n".join([
        "function ykd takes unit skd,integer mkd returns nothing",
        "local integer k=sc6_ShrineOf(skd,mkd)",
        "local integer p=0",
        "local unit u",
        "if k<0 then",
        "return",
        "endif",
        "loop",
        "exitwhen p>5",
        "set u=SI[k*10+p]",
        "if u!=null and not IsUnitHidden(u) then",
        "call ShowUnit(u,false)",
        "call SetUnitPosition(u,lvR[k*10+p],LtR[k*10+p])",
        "endif",
        "set p=p+1",
        "endloop",
        "set u=null",
        "endfunction"]))
    S.replace_fn("FlA", "function FlA takes unit vlA,integer alA returns unit\nlocal integer k=sc6_ShrineOf(vlA,alA)\n"
                 "if k>=0 and alA>=0 and alA<=5 then\nset sIT=SI[k*10+alA]\nendif\nreturn sIT\nendfunction")
    S.replace_fn("Opd", "function Opd takes unit Zpd,integer Wpd returns integer\nlocal integer k=sc6_ShrineOf(Zpd,Wpd)\n"
                 "if k>=0 then\nset uP=k\nendif\nreturn uP\nendfunction")
    S.replace_fn("YBA", "function YBA takes integer eBA,integer VBA returns unit\nreturn SI[eBA*10+VBA]\nendfunction")
    S.replace_fn("LGA", "function LGA takes real XGA,real EGA returns string\nlocal integer k=0\nloop\nexitwhen k>5\n"
                 "if XGA==O4T[k] and EGA==IhT[k] then\nset NQT=sc6_shrineName[k]\nendif\nset k=k+1\nendloop\nreturn NQT\nendfunction")
    S.replace_fn("BdA", "function BdA takes integer IdA,string fdA returns boolean\nif fdA==\"Q\" then\nreturn sc6_rf[IdA*3]\n"
                 "elseif fdA==\"W\" then\nreturn sc6_rf[IdA*3+1]\nendif\nreturn sc6_rf[IdA*3+2]\nendfunction")
    # add ability to every player copy of the shrine
    S.replace_fn("tMm", "function tMm takes unit eMm,integer VMm,integer YMm,real kMm returns nothing\n"
                 "local unit UMm\nlocal real KMm\nlocal integer iMm\nlocal integer k=sc6_ShrineOf(eMm,VMm)\n"
                 "if k<0 then\nreturn\nendif\nset VMm=0\nloop\nexitwhen VMm>5\nset UMm=SI[k*10+VMm]\n"
                 "call UnitAddAbility(UMm,YMm)\nif kMm>0. then\nset KMm=BlzGetUnitAbilityCooldown(UMm,YMm,0)*kMm\n"
                 "call BlzStartUnitAbilityCooldown(UMm,YMm,KMm)\nendif\n"
                 + CB_ALLOC.format(v="iMm", cb="$7d4") +
                 "set lu[iMm]=VMm\nset sc6_cbShrineA[iMm]=k\ncall bAA(.2,iMm)\nset VMm=VMm+1\nendloop\nset UMm=null\nendfunction")
    S.sub("HPd_shrine_item_refresh_generic", "c8[lu[EPd]]", "SI[sc6_cbShrineA[EPd]*10+lu[EPd]]", count=9, fn="HPd")
    for fn, n in (("IOm", 1), ("Zhs", 1), ("ojd", 1), ("sXs", 1)):
        collapse_shrine_chains(S, fn, f"{fn}_shrines_6", n)
    # capture: exactly one team with living heroes inside the capture square
    S.sub("rcm_reset_6", "set WbR[0]=0\nset WbR[1]=0\nset WbR[2]=0\nset WbR[3]=0\n",
          "set WbR[0]=0\nset WbR[1]=0\nset WbR[2]=0\nset WbR[3]=0\nset WbR[4]=0\nset WbR[5]=0\n", fn="rcm")
    S.sub("rcm_capture_circle", "call GroupEnumUnitsInRect(qxR,VrR[Tcm],Condition(fiT))",
          "call GroupEnumUnitsInRange(qxR,sc6_cornerX[Tcm],sc6_cornerY[Tcm],sc6_shrineCapR,Condition(fiT))", fn="rcm")
    replace_if_chain(S, "rcm", "if WbR[0]>0 and WbR[1]==0 and WbR[2]==0 and WbR[3]==0 then",
                     "set Rcm=sc6_SoleTeam()", "rcm_sole_team_6", count=1)
    # reroll spell: unit -> shrine index by unit, not by unit type (6 shrines, 2 duplicated types)
    replace_if_chain(S, "Cxd", "if hxd==$6f30344c then",
                     "set hxd=sc6_ShrineOf(txd,-1)\nif hxd<0 then\nset hxd=0\nendif", "Cxd_shrine_by_unit", count=1)
    # chains that walk the shrines one by one: append shrines 4 and 5 to the last step
    S.sub("ZMs_reroll_chain_6", "call sXs(SX[3],3)\nelse\ncall sXs(yxT[3],3)\nendif\n",
          "call sXs(SX[3],3)\nelse\ncall sXs(yxT[3],3)\nendif\ncall sXs(Fgu(4),4)\ncall sXs(Fgu(5),5)\n", fn="ZMs")
    S.sub("ZMs_ability_chain_6", "call Pku(SX[3],3)\nelse\ncall Pku(yxT[3],3)\nendif\n",
          "call Pku(SX[3],3)\nelse\ncall Pku(yxT[3],3)\nendif\ncall Pku(Fgu(4),4)\ncall Pku(Fgu(5),5)\n", fn="ZMs")


GATE_RECTS = ("jvR", "vnR", "mDR", "DYR", "KKR", "rLT", "k7", "NPT")


def loopify_indexed_blocks(S, fn, label, head_tpl, var, n_old=8, n_new=12):
    """The 8 consecutive per-gate blocks 'if <head k> then .. endif' (k=1..8) are replaced by one loop
    over k=1..12 built from block 1 (gate index and its line-rect centre become loop-indexed)."""
    s, e = S.fn_span(fn)
    lines = S.text[s:e].split("\n")
    first = lines.index(head_tpl.format(k=1))
    j = first
    for k in range(1, n_old + 1):
        if lines[j] != head_tpl.format(k=k):
            raise PatchError(f"[{label}] block {k} head mismatch: {lines[j]!r}")
        _, end = _if_end(lines, j)
        if k == 1:
            tpl = lines[first:end + 1]
        j = end + 1
    body = []
    for l in tpl:
        l = re.sub(r"\b(XX|BA|UZ)\[1\]", r"\1[" + var + "]", l)
        l = l.replace("GetRectCenterX(jvR)", f"sc6_gateLX[{var}]").replace("GetRectCenterY(jvR)", f"sc6_gateLY[{var}]")
        if "jvR" in l:
            raise PatchError(f"[{label}] unexpected rect use: {l}")
        body.append(l)
    new = [f"set {var}=1", "loop", f"exitwhen {var}>{n_new}"] + body + [f"set {var}={var}+1", "endloop"]
    lines[first:j] = new
    li = max(i for i, l in enumerate(lines) if l.startswith("local "))
    if f"local integer {var}" not in lines:
        lines.insert(li + 1, f"local integer {var}")
    S.text = S.text[:s] + "\n".join(lines) + S.text[e:]
    S.log.append({"patch": label, "fn": fn, "count": n_old})


def patch_gates(S):
    # old 4P line regions off; sc6_InitGates registers the 12 new crossing lines
    S.resub("m5s_disable_4p_lines", r"(?m)^call TriggerRegisterEnterRegion\(d5s,s5s,null\)$", "// [HEX-6P] 4P gate line disabled", count=8, fn="m5s")
    S.resub("t1s_disable_4p_lines", r"(?m)^call TriggerRegisterEnterRegion\(U1s,i1s,null\)$", "// [HEX-6P] 4P gate line disabled", count=8, fn="t1s")
    for r in GATE_RECTS:
        S.sub(f"Xfd_disable_{r}", f"set Ofd={r}\nset jfd=CreateRegion()\ncall RegionAddRect(jfd,Ofd)\ncall TriggerRegisterEnterRegion(Wfd,jfd,null)\n",
              f"set Ofd={r}\nset jfd=CreateRegion()\ncall RegionAddRect(jfd,Ofd)\n", fn="Xfd")
    loopify_indexed_blocks(S, "fPm", "fPm_BA_spawns_12", "if BA[{k}]!=null and(not QtR) then", "sc6gk")
    loopify_indexed_blocks(S, "fPm", "fPm_UZ_spawns_12", "if UZ[{k}]!=null and QtR then", "sc6gk")
    for fn, f in (("HMm", "Vgm"), ("XNd", "Vgm"), ("kkm", "sRm")):
        S.resub(f"{fn}_{f}_12", r"(?m)^call " + f + r"\((\w+),8\)$",
                lambda m: "\n".join(f"call {f}({m.group(1)},{k})" for k in range(8, 13)), count=1, fn=fn)
    S.resub("Q6d_UZ_12", r"set h6d=UZ\[8\]\ncall RemoveUnit\(h6d\)\nset UZ\[8\]=null\n",
            "".join(f"set h6d=UZ[{k}]\ncall RemoveUnit(h6d)\nset UZ[{k}]=null\n" for k in range(8, 13)), count=1, fn="Q6d")
    S.sub("IUA_gate_loop_12", "exitwhen gkA>8\nset HkA=XX[gkA]", "exitwhen gkA>12\nset HkA=XX[gkA]", fn="IUA")
    S.sub("W1m_gate_loop_12", "exitwhen o1m or r1m>8\nif XX[r1m]==M1m then", "exitwhen o1m or r1m>12\nif XX[r1m]==M1m then", fn="W1m")
    # shrine names / HUD 3x2 grid
    S.resub("shrine_names_6",
            r'if (\w+)==0 then\nset (\w+)="Pig Farm"\nelseif \1==1 then\nset \2="Fountain"\nelseif \1==2 then\nset \2="Scout Tower"\nelse\nset \2="Walking Barracks"\nendif',
            r"set \2=sc6_shrineName[\1]")
    S.resub("shrine_hud_grid_3x2",
            r"set (\w+)=0\nif O4T\[(\w+)\]>0\. then\nset \1=1\nendif\nset (\w+)=0\nif IhT\[\2\]<0\. then\nset \3=1\nendif\n",
            r"set \1=ModuloInteger(\2,2)\nset \3=\2/2\n", count=4, fn="ZMs")
    S.resub("shrine_hud_footer_3_rows", r"(?m)^set (\w+)=\(-sXT\)-p-2\.\*sYT-Po-LE$", r"set \1=(-sXT)-p-3.*sYT-2.*Po-LE", count=4, fn="ZMs")
    S.sub("shrine_hud_height_3_rows", "set o9=sXT*2.+p+2.*sYT+Po+LE+2.*GB", "set o9=sXT*2.+p+3.*sYT+2.*Po+LE+2.*GB", fn="AGA")


def patch_ui_modes(S):
    # auto-pick for players that did not pick: chains cover mU, IRT, N1T, c8T (=3,0,1,4) -> add 2 and 5
    for f in ("LAm", "xWd", "Ies"):
        S.sub(f"ZMs_autopick_{f}_6", f"call {f}(c8T)\n", f"call {f}(c8T)\ncall {f}(Player(2))\ncall {f}(Player(5))\n", count=1, fn="ZMs")
    # end of game (-end / draw): every position
    old = ("call s1A(IRT,1)\nset nGs=IRT\nset HGs=PLAYER_STATE_GAME_RESULT\ncall SetPlayerState(nGs,HGs,1)\n"
           "call s1A(mU,1)\nset nGs=mU\nset HGs=PLAYER_STATE_GAME_RESULT\ncall SetPlayerState(nGs,HGs,1)\n"
           "call s1A(N1T,1)\nset nGs=N1T\nset HGs=PLAYER_STATE_GAME_RESULT\ncall SetPlayerState(nGs,HGs,1)\n"
           "call s1A(c8T,1)\ncall EndGame(true)\n")
    new = ("set DMs=0\nloop\nexitwhen DMs>5\ncall s1A(Player(DMs),1)\nset nGs=Player(DMs)\nset HGs=PLAYER_STATE_GAME_RESULT\n"
           "call SetPlayerState(nGs,HGs,1)\nset DMs=DMs+1\nendloop\ncall EndGame(true)\n")
    S.sub("ZMs_endgame_6", old, new, count=2, fn="ZMs")
    # bonus auto-random chains: append positions 4 and 5 to the last step
    S.resub("ZMs_bonus_random_bKd_6", r"set (\w+)=EYT\[3\]\nif GetUnitTypeId\(\1\)==ayT\[3\]then\ncall bKd\(3\)\nendif\n",
            lambda m: "".join(f"set {m.group(1)}=EYT[{k}]\nif GetUnitTypeId({m.group(1)})==ayT[{k}]then\ncall bKd({k})\nendif\n" for k in (3, 4, 5)),
            count=1, fn="ZMs")
    S.resub("ZMs_bonus_random_cSA_6", r"set (\w+)=L3T\[3\]\nif GetUnitTypeId\(\1\)==ayT\[3\] and L3T\[3\]!=null then\ncall cSA\(3\)\nendif\n",
            lambda m: "".join(f"set {m.group(1)}=L3T[{k}]\nif GetUnitTypeId({m.group(1)})==ayT[{k}] and L3T[{k}]!=null then\ncall cSA({k})\nendif\n" for k in (3, 4, 5)),
            count=2, fn="ZMs")
    S.sub("ZMs_bonus_random_cSA2_6", "elseif LvT[TGs]<=$985 then\ncall cSA(3)\nelse\n",
          "elseif LvT[TGs]<=$985 then\ncall cSA(3)\ncall cSA(4)\ncall cSA(5)\nelse\n", fn="ZMs")
    # pick phase (w9s): every position gets its New-Random preview and its 3 race cards; timer strip lists 6
    tpl = ("set e9s=mU\nset m9s=GetPlayerId(e9s)\nset sB[m9s]=N0m(m9s)\nif sB[m9s]==0 then\nset sB[m9s]=c6s(m9s,0)\nendif\ncall Ulu(m9s)\n")
    expand_blocks(S, "w9s", "w9s_newrandom_6", tpl)
    tpl = ("set e9s=mU\nset m9s=GetPlayerId(e9s)\nset Y9s=0\nset k9s=XPT-1\nloop\nexitwhen Y9s>k9s\ncall IPA(FB)\n"
           "set U9s=l7s(FB)\nset ip[m9s*4+Y9s]=U9s\ncall MeA(FB,U9s)\ncall IPA(FB)\nset Y9s=Y9s+1\nendloop\n")
    expand_blocks(S, "w9s", "w9s_three_race_cards_6", tpl)
    S.sub("w9s_timer_lists_6", "call jAs(m9s,IRT)\ncall jAs(m9s,c8T)\ncall jAs(m9s,mU)\ncall jAs(m9s,N1T)\n",
          "".join(f"call jAs(m9s,JNA({k}))\n" for k in range(6)), count=2, fn="w9s")
    S.sub("w9s_ban_text_5_opp", '"|r x |cffffcc003|r opp"', '"|r x |cffffcc005|r opp"', fn="w9s")
    # tournament: 6 bonus-ban panels (3x2) instead of 2x2
    patch_tournament_panels(S)
    # tournament turn indices (round*players + turn)
    S.sub("N8A_turn_stride_6", "(XBT+1+fK)*4", "(XBT+1+fK)*6", fn="N8A")
    S.sub("WCA_turn_stride_6", "(XBT+1)*4", "(XBT+1)*6", fn="WCA")
    S.sub("ZEs_turn_stride_6", "XBT*4+wEs", "XBT*6+wEs", fn="ZEs")
    # (GY>=4*.. round sizes are already 6 via the line edit list)
    # own position -> JNA index (inverse of JNA)
    replace_if_chain(S, "pUd", "if VUd==IRT then", "set YUd=ModuloInteger(-GetPlayerId(VUd),6)", "pUd_7c5_jna_index", count=1)
    S.sub("pUd_7c5_one_ban_per_opponent", "if HSR>=3 then", "if HSR>=5 then", fn="pUd")
    replace_if_chain(S, "IUA", "if FkA==IRT then", "set NkA=ModuloInteger(-GetPlayerId(FkA),6)", "IUA_851_jna_index", count=1)
    # tournament settings clamp keeps 6 races in reserve: XBT <= (12-peT)/6, peT <= 6
    S.sub("pUd_settings_clamp_6", "(14-peT)*1./4.", "(12-peT)*1./6.", count=None, fn="pUd")
    S.sub("pUd_autoban_cap_6", "if peT<10 then", "if peT<6 then", count=None, fn="pUd")
    S.sub("pUd_race_click_6", "if VUd==IRT or VUd==c8T or VUd==mU or VUd==N1T then",
          "if GetPlayerId(VUd)>=0 and GetPlayerId(VUd)<=5 then", fn="pUd")
    tpl = "if not CuR[0]then\ncall i9A(mU,KUd)\nendif\n"
    expand_blocks(S, "pUd", "pUd_debug_timeskip_6", tpl)
    # New Random MMD reroll value per position
    s0, e0 = S.fn_span("eLA")
    body = S.text[s0:e0]
    a = body.index("set JLA=IRT\nif xYm(JLA)")
    b = body.index("set JLA=c8T\nif xYm(JLA)")
    tpl = body[a:b]
    S.sub("eLA_mmd_order_check", "".join(tpl.replace("JLA=IRT", f"JLA={x}") for x in ("IRT", "c8T", "mU", "N1T")),
          "".join(tpl.replace("JLA=IRT", f"JLA=Player({k})") for k in range(6)), fn="eLA")
    # first user is the host (mode select)
    host_old = ("if GetPlayerController(Player(0))==MAP_CONTROL_USER then\ncall efd({v},Player(0),true)\n"
                "elseif GetPlayerController(Player(1))==MAP_CONTROL_USER then\ncall efd({v},Player(1),true)\n"
                "elseif GetPlayerController(Player(2))==MAP_CONTROL_USER then\ncall efd({v},Player(2),true)\n"
                "else\ncall efd({v},Player(3),true)\nendif\n")
    host_new = ("if GetPlayerController(Player(0))==MAP_CONTROL_USER then\ncall efd({v},Player(0),true)\n"
                "elseif GetPlayerController(Player(1))==MAP_CONTROL_USER then\ncall efd({v},Player(1),true)\n"
                "elseif GetPlayerController(Player(2))==MAP_CONTROL_USER then\ncall efd({v},Player(2),true)\n"
                "elseif GetPlayerController(Player(3))==MAP_CONTROL_USER then\ncall efd({v},Player(3),true)\n"
                "elseif GetPlayerController(Player(4))==MAP_CONTROL_USER then\ncall efd({v},Player(4),true)\n"
                "else\ncall efd({v},Player(5),true)\nendif\n")
    S.sub("pxs_host_6", host_old.format(v="jxs"), host_new.format(v="jxs"), fn="pxs")
    S.sub("pUd_host_K2_6", host_old.format(v="K2"), host_new.format(v="K2"), count=3, fn="pUd")
    S.sub("pUd_host_oOT_6", host_old.format(v="oOT"), host_new.format(v="oOT"), count=1, fn="pUd")
    # debug cheat 'warpten': gold for the 6 humans
    S.sub("vhA_warpten_6", "set nhA=Player(3)\nset hhA=PLAYER_STATE_RESOURCE_GOLD\ncall SetPlayerState(nhA,hhA,GetPlayerState(nhA,hhA)+$186a0)\n",
          "".join(f"set nhA=Player({k})\nset hhA=PLAYER_STATE_RESOURCE_GOLD\ncall SetPlayerState(nhA,hhA,GetPlayerState(nhA,hhA)+$186a0)\n" for k in (3, 4, 5)), fn="vhA")
    # 'FLO' host checks used slot 23 (a lane bot in 6P)
    S.sub("LYs_FLO_off", 'set jYs=Player(23)\nset XYs=GetPlayerName(jYs)\nset EYs=XYs=="FLO"\n', "set EYs=false\n", fn="LYs")
    S.sub("BpA_FLO_off", 'set cQ=GetPlayerName(Player(23))=="FLO"', "set cQ=false", fn="BpA")
    # shared stats multiboard: max over 6 players (41 inlined max-of-4 blocks in gCd)
    patch_gcd_max(S)


def patch_tournament_panels(S):
    s, e = S.fn_span("w9s")
    body = S.text[s:e]
    pts = [".205,.58", ".385,.58", ".205,.40", ".385,.40"]
    found = [body.count(p) for p in pts]
    if found != [1, 1, 1, 1]:
        raise PatchError(f"w9s panel anchors {found}")
    a = body.index(pts[0])
    # locate the if-chain that selects the anchor by panel index
    ls = body[:a].rfind("\nif ")
    seg_start = ls + 1
    seg_end = body.index("endif\n", body.index(pts[3])) + len("endif\n")
    seg = body[seg_start:seg_end]
    m = re.match(r"if (\w+)==0 then\n", seg)
    if not m:
        raise PatchError("w9s panel chain head: " + seg[:60])
    var = m.group(1)
    lines = seg.split("\n")
    # generic: x = .115 + (i mod 3)*.18, y = .58 - (i/3)*.18
    tpl_line = [l for l in lines if pts[0] in l][0]
    gen = tpl_line.replace(".205,.58", f".115+ModuloInteger({var},3)*.18,.58-({var}/3)*.18")
    S.text = S.text[:s] + body[:seg_start] + gen + "\n" + body[seg_end:] + S.text[e:]
    S.log.append({"patch": "w9s_tournament_panels_3x2", "count": 1})


def patch_gcd_max(S):
    s, e = S.fn_span("gCd")
    body = S.text[s:e]
    pat = re.compile(r"set (\w+)=(\w+)\[0\]\n((?:.*\n){1,40}?)set (\w+)=\2\[3\]\n")
    n = 0
    lines = body.split("\n")
    out = []
    i = 0
    while i < len(lines):
        out.append(lines[i])
        i += 1
    body2 = "\n".join(out)
    # insert two extra compares right before the 'set hCd=<max var>' of each max-of-4 block
    blocks = list(re.finditer(r"(?m)^set (\w+)=(\w+)\[3\]\n((?:(?!^set \w+=\w+\[0\]$).*\n){0,30}?)^set hCd=\1$", body2))
    for m in reversed(blocks):
        mx, arr = m.group(1), m.group(2)
        ins = (f"if {mx}<{arr}[4] then\nset {mx}={arr}[4]\nendif\nif {mx}<{arr}[5] then\nset {mx}={arr}[5]\nendif\n")
        pos = m.end() - len(f"set hCd={mx}")
        body2 = body2[:pos] + ins + body2[pos:]
        n += 1
    if n != 41:
        raise PatchError(f"gCd: patched {n} max blocks, expected 41")
    S.text = S.text[:s] + body2 + S.text[e:]
    S.log.append({"patch": "gCd_max_of_6", "count": n})


def patch_bpa(S):
    # BpA runs at every map start: it resets teams/alliances (4P: slot mod 4) -> 12 slots, mod 6
    S.sub("BpA_team_reset_12_mod6",
          "exitwhen bpA==16\ncall SetPlayerHandicap(Player(bpA),1.)\ncall SetPlayerColor(Player(bpA),ConvertPlayerColor(bpA))\n"
          "call SetPlayerTeam(Player(bpA),ModuloInteger(bpA,4))\nset opA=0\nloop\nexitwhen opA==16\n"
          "set hpA=ModuloInteger(bpA,4)==ModuloInteger(opA,4)\n",
          "exitwhen bpA==12\ncall SetPlayerHandicap(Player(bpA),1.)\ncall SetPlayerColor(Player(bpA),ConvertPlayerColor(bpA))\n"
          "call SetPlayerTeam(Player(bpA),ModuloInteger(bpA,6))\nset opA=0\nloop\nexitwhen opA==12\n"
          "set hpA=ModuloInteger(bpA,6)==ModuloInteger(opA,6)\n", fn="BpA")
    S.sub("BpA_player_state_6", "exitwhen bpA==4\nset jFR[bpA]=GetPlayerSlotState(Player(bpA))==PLAYER_SLOT_STATE_PLAYING",
          "exitwhen bpA==6\nset jFR[bpA]=GetPlayerSlotState(Player(bpA))==PLAYER_SLOT_STATE_PLAYING", fn="BpA")
    S.resub("BpA_sync_leave_loops_6", r"(?m)^exitwhen bpA==4$", "exitwhen bpA==6", count=2, fn="BpA")


def patch_team_strides(S):
    """Loops over a human and its 3 lane bots: Player(h+4*k), k=0..3 -> Player(h+6*k)."""
    for fn, n in (("eus", 22), ("pUd", 22), ("IUA", 1), ("PUu", 3), ("xpm", 1)):
        S.resub(f"{fn}_team_stride_6", r"Player\((\w+)\+4\*(\w+)\)", r"Player(\1+6*\2)", count=n, fn=fn)


def patch_review_fixes(S):
    """Findings of the independent JASS review (remaining stride-4 / 16-slot assumptions)."""
    S.sub("SrA_golem_first_bot", "set Xq=Player(GetPlayerId(rrA)+4)", "set Xq=Player(GetPlayerId(rrA)+6)", fn="SrA")
    S.sub("aFd_unit_first_bot", "set tFd=Player(GetPlayerId(tFd)+4)", "set tFd=Player(GetPlayerId(tFd)+6)", fn="aFd")
    S.sub("pRs_bot_3", "set ERs=LRs==Player(GetPlayerId(jRs)+12)", "set ERs=LRs==Player(GetPlayerId(jRs)+6)", fn="pRs")
    S.sub("pRs_bot_2", "set ERs=LRs==Player(GetPlayerId(jRs)+8)", "set ERs=LRs==Player(GetPlayerId(jRs)+6)", fn="pRs")
    S.sub("pRs_bot_1", "if LRs==Player(GetPlayerId(jRs)+4) then", "if LRs==Player(GetPlayerId(jRs)+6) then", fn="pRs")
    S.sub("mZd_owner_fortress", "set dZd=GetPlayerId(sZd)-4\n", "set dZd=GVR[GetPlayerId(sZd)]\n", fn="mZd")
    S.sub("R2s_slots_12", "if X5s>15 then", "if X5s>11 then", fn="R2s")
    S.sub("RUu_slots_12", "if fku>15 then", "if fku>11 then", fn="RUu")
    S.sub("Vvu_slots_12", "if ovu>=16 then", "if ovu>=12 then", fn="Vvu")
    S.replace_fn("cMd", "function cMd takes integer MMd returns string\nif MMd>=0 and MMd<=5 then\nreturn sc6_shrineName[MMd]\nendif\nreturn \"\"\nendfunction")
    # disabled shrines (two players left) cannot be captured any more
    S.sub("rcm_skip_disabled", "if Rcm>-1 then\nset dcm=Player(Rcm)\n", "if Rcm>-1 and(not sc6_shrineOff[Tcm]) then\nset dcm=Player(Rcm)\n", fn="rcm")


def patch_slot_guards(S):
    """Guards that limited player ids to the 16 lobby slots of the 4P map -> 12 slots."""
    for old, new, n in (
        ("if u1m<16 then\nset M1m=EQ[ModuloInteger(u1m,6)]", "if u1m<12 then\nset M1m=EQ[ModuloInteger(u1m,6)]", 1),
        ("set o1m=GetPlayerId(g1m)<16\n", "set o1m=GetPlayerId(g1m)<12\n", 3),
        ("if UnitAlive(y1m) and r1m<16 then\nset r1m=GVR[r1m]", "if UnitAlive(y1m) and r1m<12 then\nset r1m=GVR[r1m]", 1),
        ("if gVd<16 then\nset gVd=ModuloInteger(gVd,6)", "if gVd<12 then\nset gVd=ModuloInteger(gVd,6)", 1),
        ("if UYd<16 then\nset UYd=ModuloInteger(UYd,6)", "if UYd<12 then\nset UYd=ModuloInteger(UYd,6)", 1),
        ("return mom<16 and UyT[GVR[mom]]", "return mom<12 and UyT[GVR[mom]]", 1),
        ("set rps=Tps<16 and GVR[Tps]==Zqs", "set rps=Tps<12 and GVR[Tps]==Zqs", 1),
    ):
        S.sub("slot_guard_12", old, new, count=n)
    S.sub("Sds_slot_guard_12", "if sds<16 then", "if sds<12 then", fn="Sds")
    S.sub("pUd_debug_gold_12", "exitwhen lUd>15\n", "exitwhen lUd>11\n", fn="pUd")


def patch_playtest6(S):
    """Playtest round 6: spawn in front of the barracks, no on-screen error/debug output."""
    # lane spawn points (4P: 96/128/160 along the facing, inside the 12x12 barracks footprint; WC3 pushes
    # the unit to the nearest free cell, which on the 60 degree bases is a side of the barracks / the base)
    d96, d128, d160 = (f"{v:.0f}." for v in geo.SPAWN_OFFSETS)
    for var, d_old, d_new in (("YKm", "160.", d160), ("kKm", "160.", d160), ("UKm", "128.", d128),
                              ("KKm", "128.", d128), ("iKm", "96.", d96), ("eKm", "96.", d96)):
        src = "iKm" if var in ("YKm", "UKm", "iKm") else "eKm"
        trig = "Cos" if src == "iKm" else "Sin"
        S.sub(f"CKm_spawn_offset_{var}", f"set {var}={src}+{d_old}*{trig}(DKm*bj_DEGTORAD)\n",
              f"set {var}={src}+{d_new}*{trig}(DKm*bj_DEGTORAD)\n", count=3, fn="CKm")
    # golem workshop spawns (same barracks facing, 160)
    S.sub("Ges_spawn_offset", "set tes=OSd(tes,nes,ies*.017453293,160.)\n",
          f"set tes=OSd(tes,nes,ies*.017453293,{d160})\n", count=4, fn="Ges")
    # Wurst error() messages are not shown on screen (they are counted for the hidden -sc6 command)
    # (only the display is skipped; the error listeners and the thread crash of error() stay as in 4P)
    # bonus defaults (user request): no AutoBan, no random bonus -> both Foundations are a free pick;
    # the host can still change both in the options menu
    S.sub("KTm_bonus_defaults", "set uFT=true\nset KA=true\nset JFR=false\nset lL=false\nset icT=1\nset KS=6\n",
          "set uFT=false\nset KA=true\nset JFR=false\nset lL=false\nset icT=0\nset KS=0\n", fn="KTm")
    S.sub("KTm_bonus_labels", 'set H3T=" |cffffff001 Bonus|r"\nset HB=" |cff00ff00ON|r |cffffff00(6 Bonus)|r"\n',
          'set H3T=" |cffffff000 Bonus|r"\nset HB=" |cffffff000 Bonus|r"\n', fn="KTm")
    S.sub("WKm_quiet", "if RiR then\nelse\nif not U5 then\n",
          "if RiR then\nelse\nif not U5 and not sc6_quiet then\n", fn="WKm")


def part_a_extra(layout):
    """Additional part-A helpers that need map globals only."""
    L = []
    a = L.append
    # lane tables
    a("function sc6_InitLaneTables takes nothing returns nothing")
    a("local integer g=0")
    a("loop")
    a("exitwhen g>5")
    a("set INR[g*3]=sc6_Wp(g,9)")
    a("set INR[g*3+1]=sc6_Wp(g,3)")
    a("set INR[g*3+2]=sc6_Wp(g,6)")
    a("set tKR[g*3]=sc6_LaneTag(g,0)")
    a("set tKR[g*3+1]=sc6_LaneTag(g,1)")
    a("set tKR[g*3+2]=sc6_LaneTag(g,2)")
    a("set dlR[g*3]=sc6_wpRect[sc6_Wp(g,0)]")
    a("set dlR[g*3+1]=sc6_wpRect[sc6_Wp(g,1)]")
    a("set dlR[g*3+2]=sc6_wpRect[sc6_Wp(g,2)]")
    a("set g=g+1")
    a("endloop")
    a("endfunction")
    # idle re-route (4P Dvd/LNu by quadrant rects): lane units continue to their target base,
    # Void units to a random living base; the corridors make the pathing follow the lanes
    a("function sc6_Reroute takes unit u returns nothing")
    a("local integer h=GetHandleId(u)")
    a("local player q=ZUR[GetPlayerId(GetOwningPlayer(u))]")
    a("local integer o=-1")
    a("local integer t")
    a("local integer i=0")
    a("local real bd=999999999.")
    a("local real d")
    a("if q==BsR then")
    a("set t=sc6_RandomAlive()")
    a("if t>=0 then")
    a('call IssuePointOrder(u,"attack",sc6_bx[t],sc6_by[t])')
    a("endif")
    a("set q=null")
    a("return")
    a("endif")
    a("if q!=null then")
    a("set o=GetPlayerId(q)")
    a("endif")
    a("if o<0 or o>5 then")
    a("set q=null")
    a("return")
    a("endif")
    a("// lane units continue along the lanes (router tables, sc6_RerouteB is defined before main)")
    a("set sc6_rrU=u")
    a('call ExecuteFunc("sc6_RerouteB")')
    a("set sc6_rrU=null")
    a("set q=null")
    a("if true then")
    a("return")
    a("endif")
    a("set t=LoadInteger(sc6_ht,h,1)-1")
    a("if t<0 or t==o or CuR[t] then")
    a("set t=-1")
    a("if LoadInteger(sc6_ht,h,2)>0 then")
    a("set t=sc6_PickTarget(o,LoadInteger(sc6_ht,h,2),0)")
    a("endif")
    a("if t<0 then")
    a("loop")
    a("exitwhen i>5")
    a("if i!=o and(not CuR[i]) then")
    a("set d=(GetUnitX(u)-sc6_bx[i])*(GetUnitX(u)-sc6_bx[i])+(GetUnitY(u)-sc6_by[i])*(GetUnitY(u)-sc6_by[i])")
    a("if d<bd then")
    a("set bd=d")
    a("set t=i")
    a("endif")
    a("endif")
    a("set i=i+1")
    a("endloop")
    a("endif")
    a("call SaveInteger(sc6_ht,h,1,t+1)")
    a("endif")
    a("if t>=0 then")
    a('call IssuePointOrder(u,"attack",sc6_bx[t],sc6_by[t])')
    a("endif")
    a("set q=null")
    a("endfunction")
    # shrine copies 6x6
    a("function sc6_CreateShrineCopies takes nothing returns nothing")
    a("local integer s=0")
    a("local integer p")
    a("local integer i")
    for sec in layout["sectors"]:
        k = sec["s"]
        for pid, (px, py) in enumerate(sec["shrine_park"]):
            a(f"set lvR[{k * 10 + pid}]={lib.jr(px)}")
            a(f"set LtR[{k * 10 + pid}]={lib.jr(py)}")
    a("loop")
    a("exitwhen s>5")
    a("set p=0")
    a("loop")
    a("exitwhen p>5")
    a("set i=s*10+p")
    for k, t in enumerate(SHRINE_TYPES):
        a(("if" if k == 0 else "elseif") + f" s=={k} then")
        a(f"set SI[i]=CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE),{t},lvR[i],LtR[i],270.)")
    a("endif")
    a("call ShowUnit(SI[i],false)")
    a("set p=p+1")
    a("endloop")
    a("set s=s+1")
    a("endloop")
    a("set p=0")
    a("loop")
    a("exitwhen p>5")
    a("set c8[p]=SI[p]")
    a("set RRR[p]=SI[10+p]")
    a("set nSR[p]=SI[20+p]")
    a("set yxT[p]=SI[30+p]")
    a("set jgT[p]=lvR[p]")
    a("set bsR[p]=LtR[p]")
    a("set TFT[p]=lvR[10+p]")
    a("set ecT[p]=LtR[10+p]")
    a("set CVR[p]=lvR[20+p]")
    a("set fUR[p]=LtR[20+p]")
    a("set UJR[p]=lvR[30+p]")
    a("set FiT[p]=LtR[30+p]")
    a("set p=p+1")
    a("endloop")
    a("endfunction")
    # gates (XX) 12, random unique types out of 13
    a("function sc6_CreateGates takes nothing returns nothing")
    a("local integer array t")
    a("local integer k=1")
    a("local integer w")
    for i, gt in enumerate(GATE_TYPES, 1):
        a(f"set t[{i}]={gt}")
    a("loop")
    a("exitwhen k>12")
    a("loop")
    a("set w=GetRandomInt(1,13)")
    a("exitwhen t[w]!=0")
    a("endloop")
    a("set XX[k]=CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE),t[w],sc6_gateX[k],sc6_gateY[k],270.)")
    a('call SetUnitAnimation(XX[k],"Work")')
    a("set t[w]=0")
    a("set k=k+1")
    a("endloop")
    a("endfunction")
    # teleport check: inside a living enemy base?
    a("function sc6_TeleportAllowed takes integer me,real x,real y returns boolean")
    a("local integer q=0")
    a("local rect r")
    a("loop")
    a("exitwhen q>5")
    a("if q!=me then")
    a("set r=sc6_bigRect[q]")
    a("if x>GetRectMinX(r) and x<GetRectMaxX(r) and y>GetRectMinY(r) and y<GetRectMaxY(r) then")
    a("set r=null")
    a("return CuR[q]")
    a("endif")
    a("endif")
    a("set q=q+1")
    a("endloop")
    a("set r=null")
    a("return true")
    a("endfunction")
    a("function sc6_AnyComputer takes nothing returns boolean")
    a("local integer g=0")
    a("loop")
    a("exitwhen g>5")
    a("if GetPlayerController(Player(g))==MAP_CONTROL_COMPUTER then")
    a("return true")
    a("endif")
    a("set g=g+1")
    a("endloop")
    a("return false")
    a("endfunction")
    a("function sc6_EnableAi takes integer g returns nothing")
    a("if g<0 or g>5 then")
    a("return")
    a("endif")
    a("if sc6_aiMain[g]!=null then")
    a("call EnableTrigger(sc6_aiMain[g])")
    a("endif")
    a("if sc6_aiBarracks[g]!=null then")
    a("call EnableTrigger(sc6_aiBarracks[g])")
    a("endif")
    a("endfunction")
    a("function sc6_EnableAiAll takes nothing returns nothing")
    a("local integer g=0")
    a("loop")
    a("exitwhen g>5")
    a("if GetPlayerController(Player(g))==MAP_CONTROL_COMPUTER then")
    a("call sc6_EnableAi(g)")
    a("endif")
    a("set g=g+1")
    a("endloop")
    a("endfunction")
    # each position sees its 4 neighbouring bonus buildings and 2 neighbouring shrines
    a("function sc6_IntroVision takes boolean on returns nothing")
    a("local integer g=0")
    a("local integer k")
    a("loop")
    a("exitwhen g>5")
    a("set k=0")
    a("loop")
    a("exitwhen k>3")
    a("if XX[sc6_PosAdjGate(g,k)]!=null then")
    a("call UnitShareVision(XX[sc6_PosAdjGate(g,k)],Player(g),on)")
    a("endif")
    a("set k=k+1")
    a("endloop")
    a("if on then")
    a("call UnitShareVision(SX[ModuloInteger(g+5,6)],Player(g),true)")
    a("call UnitShareVision(SX[g],Player(g),true)")
    a("endif")
    a("set g=g+1")
    a("endloop")
    a("endfunction")
    a("function sc6_ShrineOf takes unit u,integer p returns integer")
    a("local integer k=0")
    a("if u==null then")
    a("return -1")
    a("endif")
    a("loop")
    a("exitwhen k>5")
    a("if u==SX[k] then")
    a("return k")
    a("endif")
    a("if p>=0 and p<=5 and u==SI[k*10+p] then")
    a("return k")
    a("endif")
    a("set k=k+1")
    a("endloop")
    a("set k=0")
    a("loop")
    a("exitwhen k>55")
    a("if ModuloInteger(k,10)<=5 and SI[k]==u then")
    a("return k/10")
    a("endif")
    a("set k=k+1")
    a("endloop")
    a("return -1")
    a("endfunction")
    a("function sc6_SoleTeam takes nothing returns integer")
    a("local integer i=0")
    a("local integer r=-1")
    a("loop")
    a("exitwhen i>5")
    a("if WbR[i]>0 then")
    a("if r>=0 then")
    a("return -1")
    a("endif")
    a("set r=i")
    a("endif")
    a("set i=i+1")
    a("endloop")
    a("return r")
    a("endfunction")
    a("function sc6_NearestFirstWp takes integer g,real x,real y returns integer")
    a("local integer best=sc6_Wp(g,3)")
    a("local real bd=(HT[best]-x)*(HT[best]-x)+(vkR[best]-y)*(vkR[best]-y)")
    a("local integer id=sc6_Wp(g,6)")
    a("local real d=(HT[id]-x)*(HT[id]-x)+(vkR[id]-y)*(vkR[id]-y)")
    a("if d<bd then")
    a("set bd=d")
    a("set best=id")
    a("endif")
    a("set id=sc6_Wp(g,9)")
    a("set d=(HT[id]-x)*(HT[id]-x)+(vkR[id]-y)*(vkR[id]-y)")
    a("if d<bd then")
    a("set best=id")
    a("endif")
    a("return best")
    a("endfunction")
    a("// random point on one of the 6 ring edges or 3 diameters (4P: 4 edges + 2 diameters)")
    a("function sc6_DropOnLane takes player p,integer typ returns unit")
    a("local integer k=GetRandomInt(0,8)")
    a("local real f")
    a("local real x")
    a("local real y")
    a("if k<6 then")
    a(f"set f=GetRandomReal(-{lib.jr(geo.EDGE_HALF - 300)},{lib.jr(geo.EDGE_HALF - 300)})")
    a("set x=sc6_bx[k]+f*sc6_tx[k]")
    a("set y=sc6_by[k]+f*sc6_ty[k]")
    a("else")
    a(f"set f=GetRandomReal(-{lib.jr(geo.R_BASE - 700)},{lib.jr(geo.R_BASE - 700)})")
    a("set x=f*sc6_ux[k-6]")
    a("set y=f*sc6_uy[k-6]")
    a("endif")
    a("set bj_lastCreatedUnit=CreateUnit(p,typ,x,y,0.)")
    a("return bj_lastCreatedUnit")
    a("endfunction")
    # fallen base: enemy units inside pass through to the far side (4P SVs tail rule)
    a("function sc6_RedirectFallen takes unit u,integer g returns nothing")
    a("local player q=ZUR[GetPlayerId(GetOwningPlayer(u))]")
    a("local integer o")
    a("local integer id")
    a("if q==null then")
    a("return")
    a("endif")
    a("set o=GetPlayerId(q)")
    a("if o<0 or o>5 then")
    a("set q=null")
    a("return")
    a("endif")
    a("if o==ModuloInteger(g+5,6) then")
    a("set id=sc6_Wp(g,3)")
    a("elseif o==ModuloInteger(g+1,6) then")
    a("set id=sc6_Wp(g,6)")
    a("elseif CuR[ModuloInteger(g+5,6)] and(not CuR[ModuloInteger(g+1,6)]) then")
    a("set id=sc6_Wp(g,3)")
    a("else")
    a("set id=sc6_Wp(g,6)")
    a("endif")
    a("call sc6_Order(u,id,IsUnitType(u,UNIT_TYPE_HERO))")
    a("set q=null")
    a("endfunction")
    # neighbour lanes that pointed at the fallen base spawn slower ('SLOW')
    a("function sc6_CloseLanes takes integer g returns nothing")
    a("local integer n=ModuloInteger(g+1,6)")
    a("local integer w=ModuloInteger(g+5,6)")
    a("local unit b=vAR[n]")
    a("if b!=null and UnitAlive(b) and(not IsUnitAlly(b,Player(g))) then")
    a("call UnitAddAbility(b,$534c4f57)")
    a("set nOT[n]=true")
    a("endif")
    a("set b=XxR[w]")
    a("if b!=null and UnitAlive(b) and(not IsUnitAlly(b,Player(g))) then")
    a("call UnitAddAbility(b,$534c4f57)")
    a("set M6T[w]=true")
    a("endif")
    a("set b=null")
    a("endfunction")
    # two players left: keep two opposite shrines, disable the other four
    a("function sc6_ReduceShrines takes nothing returns nothing")
    a("local integer keep=GetRandomInt(0,2)")
    a("local integer k=0")
    a("local integer p")
    a("loop")
    a("exitwhen k>5")
    a("if k!=keep and k!=keep+3 then")
    a("if GetWidgetLife(SX[k])>=.405 then")
    a("call RemoveUnit(SX[k])")
    a("endif")
    a("if NET[k]!=null then")
    a("call GroupClear(NET[k])")
    a("endif")
    a("set p=0")
    a("loop")
    a("exitwhen p>5")
    a("call ShowUnit(SI[k*10+p],false)")
    a("set p=p+1")
    a("endloop")
    a("set sc6_shrineOff[k]=true")
    a("endif")
    a("set k=k+1")
    a("endloop")
    a("endfunction")
    return "\n".join(L) + "\n"


def part_b_extra():
    L = [
        "function sc6_AiMainAct takes nothing returns nothing",
        "call MAs(LoadInteger(sc6_ht,GetHandleId(GetTriggeringTrigger()),0))",
        "endfunction",
        "function sc6_AiBarracksAct takes nothing returns nothing",
        "call FWd(LoadInteger(sc6_ht,GetHandleId(GetTriggeringTrigger()),0))",
        "endfunction",
        "function sc6_GateCond takes nothing returns boolean",
        "local unit u=GetTriggerUnit()",
        "local integer k=LoadInteger(sc6_ht,GetHandleId(GetTriggeringTrigger()),0)",
        "local player o=GetOwningPlayer(XX[k])",
        "local boolean b",
        "local player q=ZUR[GetPlayerId(GetOwningPlayer(u))]",
        "if q==null or(GetPlayerId(q)>5 and q!=BsR) then",
        "set u=null",
        "set o=null",
        "set q=null",
        "return false",
        "endif",
        "set q=null",
        "if IsPlayerEnemy(GetOwningPlayer(u),o) then",
        "set b=true",
        "else",
        "set b=o==Player(PLAYER_NEUTRAL_PASSIVE)",
        "endif",
        "if b then",
        "set b=IsUnitType(u,UNIT_TYPE_HERO) or GetUnitLevel(u)>=7",
        "endif",
        "set b=b and xcd(u)",
        "set u=null",
        "set o=null",
        "return b",
        "endfunction",
        "function sc6_GateAct takes nothing returns nothing",
        "local trigger pcd=GetTriggeringTrigger()",
        "local integer k=LoadInteger(sc6_ht,GetHandleId(pcd),0)",
        "local player TId=ZUR[GetPlayerId(GetOwningPlayer(GetTriggerUnit()))]",
        "local integer RId=GetPlayerId(TId)",
        "call DisableTrigger(pcd)",
        "if GetOwningPlayer(XX[k])==Player(PLAYER_NEUTRAL_PASSIVE) then",
        "call StartSound(bj_questUpdatedSound)",
        "call SetUnitOwner(XX[k],TId,false)",
        "call i3u(XX[k],75)",
        "call eas(TId,75)",
        'call DisplayTimedTextToPlayer(uTR,0.,0.,10.,UI[RId]+(GetPlayerName(TId)+"|r")+" has captured neutral building!")',
        "set EH[RId]=EH[RId]+75",
        "set StT[RId]=StT[RId]+75",
        "set XO[RId]=XO[RId]+75",
        "else",
        "call SetUnitOwner(XX[k],TId,false)",
        "endif",
        "if TId==aST and GetPlayerTechCount(aST,$52303644,true)>0 then",
        "call sRm(XX[k],k)",
        "elseif TId!=aST and BA[k]!=null then",
        "call RemoveUnit(BA[k])",
        "set BA[k]=null",
        "endif",
        "if TId==aST and QtR then",
        "call Vgm(XX[k],k)",
        "elseif TId!=aST and UZ[k]!=null then",
        "call RemoveUnit(UZ[k])",
        "set UZ[k]=null",
        "endif",
        "if PKT==0 then",
        "if H3R<JASS_MAX_ARRAY_SIZE then",
        "set H3R=H3R+1",
        "set RId=H3R",
        "set LvT[RId]=$95a",
        "else",
        'call WKm("Out of memory: Could not create CallbackSingle_doAfter_NeutralStructures.")',
        "set RId=0",
        "endif",
        "else",
        "set PKT=PKT-1",
        "set RId=YbR[PKT]",
        "set LvT[RId]=$95a",
        "endif",
        "set wDR[RId]=pcd",
        "call tHm(2.,RId)",
        "set pcd=null",
        "set TId=null",
        "endfunction",
        "function sc6_InitGates takes nothing returns nothing",
        "local integer k=1",
        "local trigger t",
        "loop",
        "exitwhen k>12",
        "set t=CreateTrigger()",
        "call TriggerRegisterEnterRegion(t,sc6_gateRegion[k],null)",
        "call SaveInteger(sc6_ht,GetHandleId(t),0,k)",
        "call TriggerAddCondition(t,Condition(function sc6_GateCond))",
        "call TriggerAddAction(t,function sc6_GateAct)",
        "call TriggerRegisterEnterRegion(Ok,sc6_gateRegion[k],null)",
        "call TriggerRegisterEnterRegion(AqT,sc6_gateRegion[k],null)",
        "set k=k+1",
        "endloop",
        "set t=null",
        "endfunction",
        "function sc6_InitAi takes nothing returns nothing",
        "local integer g=2",
        "if sc6_lateDone then",
        "return",
        "endif",
        "set sc6_lateDone=true",
        "// 4P triggers: IRT->0 (PtT/xQT), N1T->1 (RO/KjT), mU->3 (pRR/vYR), c8T->4 (C5T/g4)",
        "set sc6_aiMain[0]=PtT",
        "set sc6_aiBarracks[0]=xQT",
        "set sc6_aiMain[1]=RO",
        "set sc6_aiBarracks[1]=KjT",
        "set sc6_aiMain[3]=pRR",
        "set sc6_aiBarracks[3]=vYR",
        "set sc6_aiMain[4]=C5T",
        "set sc6_aiBarracks[4]=g4",
        "loop",
        "exitwhen g>5",
        "set sc6_aiMain[g]=CreateTrigger()",
        "call DisableTrigger(sc6_aiMain[g])",
        "call TriggerRegisterTimerEvent(sc6_aiMain[g],5.7+.1*g,true)",
        "call SaveInteger(sc6_ht,GetHandleId(sc6_aiMain[g]),0,g)",
        "call TriggerAddAction(sc6_aiMain[g],function sc6_AiMainAct)",
        "set sc6_aiBarracks[g]=CreateTrigger()",
        "call DisableTrigger(sc6_aiBarracks[g])",
        "call TriggerRegisterTimerEvent(sc6_aiBarracks[g],6.9-.1*g,true)",
        "call SaveInteger(sc6_ht,GetHandleId(sc6_aiBarracks[g]),0,g)",
        "call TriggerAddAction(sc6_aiBarracks[g],function sc6_AiBarracksAct)",
        "set g=g+3",
        "endloop",
        "call sc6_InitGates()",
        "endfunction",
        "function sc6_LateInit takes nothing returns nothing",
        "call DestroyTimer(GetExpiredTimer())",
        "call ExecuteFunc(\"sc6_InitAi\")",
        "endfunction",
    ]
    return "\n".join(L) + "\n"


_RX_NOT_CODE = re.compile(r'"(?:[^"\\]|\\.)*"|//[^\n]*')


def unshadow_sc6_locals(text):
    """Renames every parameter/local of the injected sc6_* functions that has the name of a global
    (t, d, o, id, u, ...) to sc6v_<name>. The obfuscated 4P script uses short global names; the
    doctor only fixes locals that shadow global arrays, and the 6P router must not depend on how
    the 1.29/1.30 VM resolves shadowed non-array globals (playtest: routed units got no target)."""
    gm = re.search(r"(?ms)^globals\s*$(.*?)^endglobals", text)
    gnames = set(re.findall(r"(?m)^\s*(?:constant\s+)?\w+\s+(?:array\s+)?(\w+)", gm.group(1)))
    out, pos, n = [], 0, 0
    for m in re.finditer(r"(?ms)^function (sc6_\w+) takes (.*?) returns \w+\n.*?^endfunction", text):
        params = [p.split()[-1] for p in m.group(2).split(",") if p.strip() != "nothing"]
        locs = re.findall(r"(?m)^local\s+\w+\s+(?:array\s+)?(\w+)", m.group(0))
        clash = sorted({v for v in params + locs if v in gnames})
        if not clash:
            continue
        rx = re.compile(r"\b(%s)\b" % "|".join(map(re.escape, clash)))
        body = m.group(0)
        hdr_end = body.index("\n")
        head, rest = body[:hdr_end], body[hdr_end:]
        fname_part, takes_part = head.split(" takes ", 1)

        def sub_code(seg):
            res, p0 = [], 0
            for q in _RX_NOT_CODE.finditer(seg):
                res.append(rx.sub(lambda z: "sc6v_" + z.group(1), seg[p0:q.start()]))
                res.append(q.group(0))
                p0 = q.end()
            res.append(rx.sub(lambda z: "sc6v_" + z.group(1), seg[p0:]))
            return "".join(res)

        new_body = fname_part + " takes " + sub_code(takes_part) + sub_code(rest)
        out.append(text[pos:m.start()])
        out.append(new_body)
        pos = m.end()
        n += len(clash)
    out.append(text[pos:])
    return "".join(out), n


def patch_twelve_slots(S):
    """12 slots (human g + one bot g+6): loops over a team, Player(h+6*k) with k up to 3 (4P: human and
    3 bots), stop after the first bot. Without this, k=2,3 reach Player(12..23), which in the WC3
    1.29/1.30 lobby of this map are the neutral players or not in the game."""
    rx = re.compile(r"(?m)^exitwhen (\w+)>3\n((?:[^\n]*\n){0,3}?[^\n]*Player\(\w+\+6\*\1\))")
    S.text, n = rx.subn(lambda m: "exitwhen %s>1\n%s" % (m.group(1), m.group(2)), S.text)
    left = [m.group(0) for m in re.finditer(r"Player\(\w+\+6\*\w+\)", S.text)]
    S.log.append({"patch": "twelve_slot_team_loops", "count": n, "stride_refs": len(left)})
    # explicit 2nd/3rd bot of a team (Player(x+12), Player(x+18)): drop the statement
    S.text, n_name = re.subn(r"(?m)^set (\w+)=Player\(\w+\+(?:12|18)\)\ncall SetPlayerName\(\1,\w+\)\n", "", S.text)
    S.text, n_call = re.subn(r"(?m)^call [^\n]*Player\(\w+\+(?:12|18)\)[^\n]*\n", "", S.text)
    # cheat command (vhA): shared control of slots 12..23 (neutral or absent with 12 slots)
    S.text, n_vha = re.subn(r"(?m)^call SetPlayerAlliance\(Player\((?:1[2-9]|2[0-3])\),GetTriggerPlayer\(\),ConvertAllianceType\(6\),true\)\n", "", S.text)
    S.sub("jtA_slots_12", "set OtA=7\nloop\nexitwhen OtA>23\n", "set OtA=7\nloop\nexitwhen OtA>11\n", fn="jtA")
    # loops that touch every player slot (techs OlA, BsR alliances idA, debug gold pUd/qLs): 12 slots
    S.text, n_loops = re.subn(r"(?m)^exitwhen (WlA|odA|rUd|jLs)>23$", r"exitwhen \1>11", S.text)
    if n_loops != 4:
        raise SystemExit(f"twelve_slot player loops: expected 4, got {n_loops}")
    S.log.append({"patch": "twelve_slot_extra_bots", "names": n_name, "calls": n_call, "vhA": n_vha})
    if n_name != 2 or n_call != 10 or n_vha != 12:
        raise SystemExit(f"twelve_slot_extra_bots: unexpected counts names={n_name} calls={n_call} vhA={n_vha}")
    left = re.findall(r"Player\(\w+\+(?:12|18)\)", S.text)
    if left:
        raise SystemExit(f"twelve_slot_extra_bots: {len(left)} references to bots 12..23 left: {left[:5]}")
    # every remaining stride reference must sit in a loop that stops after the first bot
    bad = []
    for m in re.finditer(r"Player\((\w+)\+6\*(\w+)\)", S.text):
        head = S.text[max(0, m.start() - 400):m.start()]
        bounds = re.findall(r"exitwhen %s>(\d+)\n" % re.escape(m.group(2)), head)
        if not bounds or bounds[-1] != "1":
            bad.append(m.group(0))
    if bad:
        raise SystemExit(f"twelve_slot_team_loops: {len(bad)} stride references outside 1-bot loops: {bad[:5]}")


def convert_jass(text, layout, stop_after=None):
    text, n_line = apply_line_edits(text)
    S = Script(text)
    S.log.append({"patch": "line_edits", "count": n_line})
    inject_library(S, layout)
    # extra part-A helpers go right after the library part A
    marker = "function sc6_InitGeometry takes nothing returns nothing"
    S.text = S.text.replace(marker, part_a_extra(layout) + marker, 1)
    patch_main(S, layout)
    patch_config_b3a(S, layout)
    patch_position_helpers(S)
    patch_lanes(S)
    patch_lys(S)
    patch_lis(S)
    patch_xnm_gates(S, layout)
    patch_svs(S)
    patch_game_flow(S)
    patch_bonus_lists(S)
    patch_income_ai_vision(S)
    patch_misc_positions(S)
    patch_shrines(S)
    patch_gates(S)
    patch_ui_modes(S)
    patch_bpa(S)
    patch_slot_guards(S)
    patch_team_strides(S)
    patch_review_fixes(S)
    patch_playtest6(S)
    S.insert_before_fn("main", part_b_extra(), "inject_part_b_extra")
    patch_twelve_slots(S)
    S.text, n_unshadow = unshadow_sc6_locals(S.text)
    S.log.append({"patch": "unshadow_sc6_locals", "count": n_unshadow})
    return S


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--in-jass", default=DEFAULT_IN)
    ap.add_argument("--out-jass", default=DEFAULT_OUT)
    ap.add_argument("--report", default=DEFAULT_REPORT)
    args = ap.parse_args()
    layout = geo.write_layout()
    with open(args.in_jass, encoding="latin1") as f:
        src = f.read()
    S = convert_jass(src, layout)
    errs = structural_check(S.text)
    os.makedirs(os.path.dirname(args.out_jass), exist_ok=True)
    with open(args.out_jass, "w", encoding="latin1", newline="\n") as f:
        f.write(S.text)
    rep = {"ok": not errs, "errors": errs, "lines": S.text.count("\n") + 1, "patches": S.log}
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1)
        f.write("\n")
    print(f"[OK] wrote {args.out_jass} ({rep['lines']} lines, {len(S.log)} patches)")
    if errs:
        print("[FAIL] structural:", errs)
        sys.exit(1)


if __name__ == "__main__":
    main()
