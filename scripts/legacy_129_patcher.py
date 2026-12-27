#!/usr/bin/env python3
"""Post-downport JASS runtime patcher for WC3 Legacy 1.29.2 / 1.30.4.

Upgrades devos-map-doctor's 1.29.2 stubbed war3map.j into a fully playable
1.29.2 / 1.30.4 runtime without modifying the pristine baseline archive:
  1. Un-consts doctor-generated handle constants & initializes each with a
     distinct Location() handle in sc_l129_Init().
  2. Virtual Frame Engine + synchronous native WC3 Dialog & Chat UI Bridge
     (-ui, -menu, -1..-99, -legacy) hooked cleanly into efd().
  3. Leak-free Damage Detection System (DDS) bridge wiring dsA's
     EVENT_PLAYER_UNIT_DAMAGING / DAMAGED to per-unit EVENT_UNIT_DAMAGED with
     periodic dead-unit cleanup + sc_l129_UnitDamageTarget call-stack tracking.
  4. Ability Cooldown Tracker bridging BlzStartUnitAbilityCooldown,
     BlzGetUnitAbilityCooldownRemaining, and BlzEndUnitAbilityCooldown.
  5. Unit/Ability Field emulation (HP/Mana regen bonus timer, attack range,
     TARGETED_AS structure bit, scaling value, ability real/string defaults).
  6. Structural SCRDY startup-gate bypass (prevents "WAITING FOR PLAYERS" hang).

All injected identifiers use the `sc_l129_` prefix to avoid collisions with
Wurst-obfuscated map symbols.
"""

import re

HANDLE_CONST_PREFIXES = (
    "ORIGIN_FRAME_",
    "FRAMEPOINT_",
    "TEXT_JUSTIFY_",
    "FRAMEEVENT_",
    "ABILITY_BF_",
    "ABILITY_RLF_",
    "ABILITY_SLF_",
    "UNIT_IF_",
    "UNIT_RF_",
    "UNIT_WEAPON_RF_",
)

# Symbols introduced in WC3 Patch 1.30.0.9655 that devos-map-doctor stubs when
# downporting to 1.29.2. Keeping them breaks compilation on WC3 1.30.4 with
# "symbol 'ANIM_TYPE_DEATH' redefined on line 3" cascading across the file.
COLLIDING_130_GLOBAL_PREFIXES = ("ANIM_TYPE_", "SUBANIM_TYPE_")
COLLIDING_130_GLOBALS = ("CAMERA_FIELD_NEARZ",)
COLLIDING_130_FUNCS = ("BlzGetUnitZ", "BlzPlaySpecialEffect", "ConvertAnimType")
COLLIDING_130_GUARD_SYMS = (
    "ANIM_TYPE_DEATH",
    "ANIM_TYPE_DECAY",
    "BlzGetUnitZ",
    "BlzPlaySpecialEffect",
    "ConvertAnimType",
)
ANIM_TYPE_CONST_IDS = {
    "ANIM_TYPE_BIRTH": 0,
    "ANIM_TYPE_DEATH": 1,
    "ANIM_TYPE_DECAY": 2,
    "ANIM_TYPE_DISSIPATE": 3,
    "ANIM_TYPE_STAND": 4,
    "ANIM_TYPE_WALK": 5,
    "ANIM_TYPE_ATTACK": 6,
    "ANIM_TYPE_MORPH": 7,
    "ANIM_TYPE_SLEEP": 8,
    "ANIM_TYPE_SPELL": 9,
    "ANIM_TYPE_PORTRAIT": 10,
}

RUNTIME_GLOBALS = """// === [LEGACY-129] Survival Chaos Runtime Globals ===
timer sc_l129_clock = null
location sc_l129_zloc = null
hashtable sc_l129_cd_ht = null
hashtable sc_l129_stat_ht = null
group sc_l129_regen_grp = null
timer sc_l129_regen_tmr = null
trigger sc_l129_dmg_master = null
trigger sc_l129_dmg_enter = null
trigger sc_l129_dmg_t_pre = null
trigger sc_l129_dmg_t_post = null
group sc_l129_dmg_seen = null
integer sc_l129_dmg_count = 0
timer sc_l129_dmg_tmr = null
integer sc_l129_udt_sp = 0
boolean array sc_l129_udt_atk
attacktype array sc_l129_udt_at
damagetype array sc_l129_udt_dt
weapontype array sc_l129_udt_wt
hashtable sc_l129_ui_ht = null
integer sc_l129_f_count = 0
integer array sc_l129_f_free
integer sc_l129_f_free_n = 0
agent array sc_l129_f_handle
integer array sc_l129_f_parent
string array sc_l129_f_name
string array sc_l129_f_text
string array sc_l129_f_tex
integer array sc_l129_f_tip
real array sc_l129_f_w
real array sc_l129_f_h
boolean array sc_l129_f_vis
boolean array sc_l129_f_en
boolean array sc_l129_f_alive
trigger array sc_l129_f_trig
agent sc_l129_cur_frame = null
handle sc_l129_cur_event = null
dialog array sc_l129_dlg
trigger array sc_l129_dlg_trig
timer array sc_l129_ui_tmr
integer array sc_l129_p_root
integer array sc_l129_p_rootMax
integer array sc_l129_f_hint
integer array sc_l129_rowVal
integer array sc_l129_p_page
integer array sc_l129_p_nitems
boolean sc_l129_inited = false
// === [/LEGACY-129] ===
"""


def _build_runtime_functions(handle_names):
    init_handles = "\n".join(f"    set {name} = Location(0., 0.)" for name in handle_names)
    return f"""// === [LEGACY-129] Survival Chaos Runtime Functions ===
function sc_l129_InitHandles takes nothing returns nothing
{init_handles}
endfunction

function sc_l129_GetUnitZ takes unit u returns real
    if u == null then
        return 0.
    endif
    if sc_l129_zloc == null then
        set sc_l129_zloc = Location(0., 0.)
    endif
    call MoveLocation(sc_l129_zloc, GetUnitX(u), GetUnitY(u))
    return GetLocationZ(sc_l129_zloc) + GetUnitFlyHeight(u)
endfunction

function sc_l129_PlaySpecialEffect takes effect fx, integer animId returns nothing
endfunction

function sc_l129_UI_AllocFrame takes string fname, agent parentAgent returns agent
    local integer id
    local integer pid = 0
    local location loc = Location(0., 0.)
    if parentAgent != null and sc_l129_ui_ht != null then
        set pid = LoadInteger(sc_l129_ui_ht, GetHandleId(parentAgent), 0)
    endif
    // ids grow monotonically (newer menu = higher ids, used by the dialog bridge); freed ids are only
    // reused once the table is full
    if sc_l129_f_free_n > 0 and sc_l129_f_count >= 8180 then
        set sc_l129_f_free_n = sc_l129_f_free_n - 1
        set id = sc_l129_f_free[sc_l129_f_free_n]
    else
        if sc_l129_f_count >= 8180 then
            return loc
        endif
        set sc_l129_f_count = sc_l129_f_count + 1
        set id = sc_l129_f_count
    endif
    set sc_l129_f_handle[id] = loc
    set sc_l129_f_parent[id] = pid
    set sc_l129_f_name[id] = fname
    set sc_l129_f_text[id] = ""
    set sc_l129_f_tex[id] = ""
    set sc_l129_f_tip[id] = 0
    set sc_l129_f_w[id] = 0.04
    set sc_l129_f_h[id] = 0.04
    set sc_l129_f_vis[id] = true
    set sc_l129_f_en[id] = true
    set sc_l129_f_alive[id] = true
    set sc_l129_f_trig[id] = null
    set sc_l129_f_hint[id] = 0
    if sc_l129_ui_ht != null then
        call SaveInteger(sc_l129_ui_ht, GetHandleId(loc), 0, id)
    endif
    return loc
endfunction

function sc_l129_UI_FrameId takes agent f returns integer
    if f == null or sc_l129_ui_ht == null then
        return 0
    endif
    return LoadInteger(sc_l129_ui_ht, GetHandleId(f), 0)
endfunction

function sc_l129_StripColors takes string s returns string
    local integer i = 0
    local integer n = StringLength(s)
    local string out = ""
    local string ch
    loop
        exitwhen i >= n
        set ch = SubString(s, i, i + 1)
        if ch == "|" and i + 1 < n then
            set ch = SubString(s, i + 1, i + 2)
            if ch == "c" or ch == "C" then
                set i = i + 10
            elseif ch == "r" or ch == "R" then
                set i = i + 2
            elseif ch == "n" or ch == "N" then
                set out = out + " "
                set i = i + 2
            else
                set out = out + "|"
                set i = i + 1
            endif
        else
            set out = out + ch
            set i = i + 1
        endif
    endloop
    return out
endfunction

function sc_l129_CleanTexLabel takes string tex returns string
    local integer i = StringLength(tex) - 1
    local integer start = 0
    local string name
    local integer dotPos
    if tex == null or tex == "" then
        return ""
    endif
    loop
        exitwhen i < 0
        if SubString(tex, i, i + 1) == "\\\\" or SubString(tex, i, i + 1) == "/" then
            set start = i + 1
            exitwhen true
        endif
        set i = i - 1
    endloop
    set name = SubString(tex, start, StringLength(tex))
    set dotPos = StringLength(name) - 4
    if dotPos > 0 and (SubString(name, dotPos, dotPos + 4) == ".blp" or SubString(name, dotPos, dotPos + 4) == ".BLP" or SubString(name, dotPos, dotPos + 4) == ".dds" or SubString(name, dotPos, dotPos + 4) == ".tga") then
        set name = SubString(name, 0, dotPos)
    endif
    if StringLength(name) > 3 and SubString(name, 0, 3) == "BTN" then
        set name = SubString(name, 3, StringLength(name))
    endif
    if StringLength(name) > 4 and SubString(name, StringLength(name) - 4, StringLength(name)) == "Pick" then
        set name = SubString(name, 0, StringLength(name) - 4)
    endif
    if name == "Editor-Random-Unit" or name == "Random" or name == "RandomIncome" then
        return "Random"
    endif
    if name == "SelectHeroOn" then
        return "Pick"
    endif
    return name
endfunction

// first line of a (tooltip) text without colour codes, max 40 characters
function sc_l129_FirstLine takes string raw returns string
    local integer i = 0
    local integer n = StringLength(raw)
    loop
        exitwhen i + 1 >= n
        if SubString(raw, i, i + 2) == "|n" or SubString(raw, i, i + 2) == "|N" then
            set raw = SubString(raw, 0, i)
            exitwhen true
        endif
        set i = i + 1
    endloop
    set raw = sc_l129_StripColors(raw)
    if StringLength(raw) > 40 then
        set raw = SubString(raw, 0, 40)
    endif
    return raw
endfunction

// a frame name is an internal identifier (no blank): not useful as a dialog title or label
function sc_l129_IsPlainName takes string s returns boolean
    local integer i = 0
    local integer n = StringLength(s)
    loop
        exitwhen i >= n
        if SubString(s, i, i + 1) == " " then
            return false
        endif
        set i = i + 1
    endloop
    return true
endfunction

function sc_l129_GetFrameLabel takes integer fid returns string
    local string s = ""
    local integer tipId
    local integer pId
    local integer j
    if fid <= 0 then
        return ""
    endif
    set s = sc_l129_StripColors(sc_l129_f_text[fid])
    if s != "" and s != " " then
        return s
    endif
    set tipId = sc_l129_f_tip[fid]
    if tipId > 0 then
        set s = sc_l129_FirstLine(sc_l129_f_text[tipId])
        if s != "" then
            return s
        endif
    endif
    set pId = sc_l129_f_parent[fid]
    if pId > 0 then
        set s = sc_l129_StripColors(sc_l129_f_text[pId])
        if s != "" and s != " " then
            return s
        endif
    endif
    set s = sc_l129_CleanTexLabel(sc_l129_f_tex[fid])
    if s != "" then
        return s
    endif
    if pId > 0 then
        set s = sc_l129_CleanTexLabel(sc_l129_f_tex[pId])
        if s != "" then
            return s
        endif
    endif
    set j = 1
    loop
        exitwhen j > sc_l129_f_count
        if sc_l129_f_alive[j] and sc_l129_f_parent[j] == fid then
            set s = sc_l129_StripColors(sc_l129_f_text[j])
            if s != "" and s != " " then
                return s
            endif
        endif
        set j = j + 1
    endloop
    // icon cards (race / bonus picks): the icon or caption is a frame created right before or after
    // the clickable overlay; the table layout re-parents the frames, so look at the neighbours by id
    set j = fid - 1
    loop
        exitwhen j < 1 or j < fid - 6
        if sc_l129_f_alive[j] then
            if j < fid - 1 and sc_l129_f_trig[j] != null then
                exitwhen true
            endif
            set s = sc_l129_CleanTexLabel(sc_l129_f_tex[j])
            if s != "" then
                return s
            endif
            set s = sc_l129_StripColors(sc_l129_f_text[j])
            if StringLength(s) > 2 then
                return s
            endif
        endif
        set j = j - 1
    endloop
    set j = fid + 1
    loop
        exitwhen j > sc_l129_f_count or j > fid + 3
        if sc_l129_f_alive[j] and sc_l129_f_trig[j] == null then
            set s = sc_l129_CleanTexLabel(sc_l129_f_tex[j])
            if s != "" then
                return s
            endif
            set s = sc_l129_StripColors(sc_l129_f_text[j])
            if StringLength(s) > 2 then
                return s
            endif
        endif
        set j = j + 1
    endloop
    if sc_l129_f_name[fid] != "" and sc_l129_f_name[fid] != "TableUiOverlayButton" then
        return sc_l129_f_name[fid]
    endif
    return "Option #" + I2S(fid)
endfunction

// label for the dialog: one/two character buttons ("-", "+", "X", "<", ">") are named after the
// closest preceding real button of the same menu and its value text, e.g. "Double Bonus ON (2): +"
// game options rows (mode settings): the -/+ buttons change Random Bonus, AutoBan Bonus and
// Income / Bounty; their caption frames are laid out by a table, so the rows are tagged at creation
function sc_l129_RowName takes integer row returns string
    if row == 0 then
        return "Random Bonus"
    elseif row == 1 then
        return "AutoBan Bonus"
    endif
    return "Income / Bounty"
endfunction

function sc_l129_HintVal takes agent f, integer row returns nothing
    local integer id = sc_l129_UI_FrameId(f)
    if id > 0 and row >= 0 and row <= 2 then
        set sc_l129_rowVal[row] = id
    endif
endfunction

function sc_l129_HintRow takes agent f, integer row, integer more returns nothing
    local integer id = sc_l129_UI_FrameId(f)
    if id > 0 and row >= 0 and row <= 2 then
        set sc_l129_f_hint[id] = 1 + row + 10 * more
    endif
endfunction

function sc_l129_GetButtonLabel takes integer fid returns string
    local string s = sc_l129_GetFrameLabel(fid)
    local integer hint = sc_l129_f_hint[fid]
    local integer row
    local string v = ""
    local string ctx = ""
    local string val = ""
    local string t
    local integer j = fid - 1
    if hint > 0 then
        set row = ModuloInteger(hint - 1, 10)
        if sc_l129_rowVal[row] > 0 then
            set v = sc_l129_StripColors(sc_l129_f_text[sc_l129_rowVal[row]])
        endif
        if v != "" then
            set v = " (now " + v + ")"
        endif
        if hint > 10 then
            return sc_l129_RowName(row) + v + ": + more"
        endif
        return sc_l129_RowName(row) + v + ": - less"
    endif
    if StringLength(s) > 2 then
        return s
    endif
    if s == "X" or s == "x" then
        return "Close"
    endif
    loop
        exitwhen j < 1 or j < fid - 8 or ctx != ""
        if sc_l129_f_alive[j] then
            set t = sc_l129_StripColors(sc_l129_f_text[j])
            if sc_l129_f_trig[j] != null then
                if StringLength(t) > 2 then
                    set ctx = t
                endif
            elseif val == "" and t != "" and t != " " and StringLength(t) <= 12 then
                set val = t
            endif
        endif
        set j = j - 1
    endloop
    if ctx == "" then
        return s
    endif
    if val != "" then
        set ctx = ctx + " (" + val + ")"
    endif
    if s == "-" or s == "<" then
        return ctx + ": - (less)"
    elseif s == "+" or s == ">" then
        return ctx + ": + (more)"
    endif
    return ctx + ": " + s
endfunction

function sc_l129_IsDescendantOf takes integer fid, integer rootId returns boolean
    local integer cur = fid
    local integer depth = 0
    if rootId <= 0 then
        return true
    endif
    loop
        exitwhen cur <= 0 or depth > 16
        if cur == rootId then
            return true
        endif
        set cur = sc_l129_f_parent[cur]
        set depth = depth + 1
    endloop
    return false
endfunction

function sc_l129_IsEffectivelyVisible takes integer fid, integer rootId returns boolean
    local integer cur = fid
    local integer depth = 0
    loop
        exitwhen cur <= 0 or depth > 16
        if not sc_l129_f_alive[cur] or not sc_l129_f_vis[cur] then
            return false
        endif
        if cur == rootId then
            return true
        endif
        set cur = sc_l129_f_parent[cur]
        set depth = depth + 1
    endloop
    return rootId <= 0
endfunction

function sc_l129_UI_RefreshPlayer takes integer pid returns nothing
    local integer rootId
    local integer i
    local integer total = 0
    local integer page
    local integer perPage = 8
    local integer startIdx
    local integer endIdx
    local integer slot
    local integer fid
    local string lbl
    local button btn
    local string title = "Survival Chaos"
    local integer lowBound = 0
    if pid < 0 or pid > __SC_MAX_PID__ then
        return
    endif
    if GetPlayerSlotState(Player(pid)) != PLAYER_SLOT_STATE_PLAYING or GetPlayerController(Player(pid)) != MAP_CONTROL_USER then
        return
    endif
    if sc_l129_dlg[pid] == null then
        return
    endif
    set rootId = sc_l129_p_root[pid]
    call FlushChildHashtable(sc_l129_ui_ht, 100000 + pid)
    call FlushChildHashtable(sc_l129_ui_ht, 200000 + pid)
    // The shown menu was hidden again and the next one (e.g. the race pick grid) is visible without
    // efd(): list only buttons created after the hidden menu, so its stale buttons are left out.
    if rootId > 0 and not sc_l129_IsEffectivelyVisible(rootId, 0) then
        set lowBound = sc_l129_p_rootMax[pid]
        set rootId = 0
        set i = lowBound + 1
        loop
            exitwhen i > sc_l129_f_count
            if sc_l129_f_alive[i] and sc_l129_f_trig[i] != null and sc_l129_f_en[i] then
                if sc_l129_IsEffectivelyVisible(i, 0) then
                    set total = total + 1
                    call SaveInteger(sc_l129_ui_ht, 100000 + pid, total, i)
                endif
            endif
            set i = i + 1
        endloop
    endif
    // Pass 1: collect enabled, visible clickable frames under rootId
    set i = 1
    if total > 0 then
        set i = sc_l129_f_count + 1
    endif
    loop
        exitwhen i > sc_l129_f_count
        if sc_l129_f_alive[i] and sc_l129_f_trig[i] != null and sc_l129_f_en[i] then
            if sc_l129_IsDescendantOf(i, rootId) and sc_l129_IsEffectivelyVisible(i, rootId) then
                set total = total + 1
                call SaveInteger(sc_l129_ui_ht, 100000 + pid, total, i)
            endif
        endif
        set i = i + 1
    endloop
    // Fallback 1: Wurst table layouts keep buttons parented to the origin frame. The buttons of the
    // shown menu are created after its root frame, so older (stale) menus are left out.
    if total == 0 and rootId > 0 then
        set i = rootId + 1
        loop
            exitwhen i > sc_l129_f_count
            if sc_l129_f_alive[i] and sc_l129_f_trig[i] != null and sc_l129_f_en[i] then
                if sc_l129_IsEffectivelyVisible(i, 0) then
                    set total = total + 1
                    call SaveInteger(sc_l129_ui_ht, 100000 + pid, total, i)
                endif
            endif
            set i = i + 1
        endloop
    endif
    // Fallback 2: scan all visible clickable frames
    if total == 0 and (rootId > 0 or lowBound > 0) then
        set i = 1
        loop
            exitwhen i > sc_l129_f_count
            if sc_l129_f_alive[i] and sc_l129_f_trig[i] != null and sc_l129_f_en[i] then
                if sc_l129_IsEffectivelyVisible(i, 0) then
                    set total = total + 1
                    call SaveInteger(sc_l129_ui_ht, 100000 + pid, total, i)
                endif
            endif
            set i = i + 1
        endloop
    endif
    set sc_l129_p_nitems[pid] = total
    if total == 0 then
        call DialogClear(sc_l129_dlg[pid])
        call DialogDisplay(Player(pid), sc_l129_dlg[pid], false)
        return
    endif
    set page = sc_l129_p_page[pid]
    if page < 0 then
        set page = 0
    endif
    if page * perPage >= total then
        set page = (total - 1) / perPage
    endif
    set sc_l129_p_page[pid] = page
    set startIdx = page * perPage + 1
    set endIdx = startIdx + perPage - 1
    if endIdx > total then
        set endIdx = total
    endif
    if rootId > 0 then
        set lbl = sc_l129_StripColors(sc_l129_f_text[rootId])
        if lbl != "" and not sc_l129_IsPlainName(lbl) then
            set title = lbl
        endif
    endif
    set i = 1
    loop
        exitwhen i > total
        set lbl = sc_l129_GetFrameLabel(LoadInteger(sc_l129_ui_ht, 100000 + pid, i))
        if lbl == "All Pick" or lbl == "Three Race Pick" then
            set title = "Host: choose the game mode"
        elseif lbl == "Ready" and title == "Survival Chaos" then
            set title = "Host: game options, then Ready"
        endif
        set i = i + 1
    endloop
    if total > perPage then
        set title = title + " - page " + I2S(page + 1) + "/" + I2S((total - 1) / perPage + 1)
    endif
    call DialogClear(sc_l129_dlg[pid])
    call DialogSetMessage(sc_l129_dlg[pid], title + " | click or type -1..-" + I2S(total))
    set slot = startIdx
    loop
        exitwhen slot > endIdx
        set fid = LoadInteger(sc_l129_ui_ht, 100000 + pid, slot)
        set lbl = "[" + I2S(slot) + "] " + sc_l129_GetButtonLabel(fid)
        if StringLength(lbl) > 48 then
            set lbl = SubString(lbl, 0, 48)
        endif
        set btn = DialogAddButton(sc_l129_dlg[pid], lbl, 0)
        call SaveInteger(sc_l129_ui_ht, 200000 + pid, GetHandleId(btn), fid)
        set slot = slot + 1
    endloop
    if page > 0 then
        set btn = DialogAddButton(sc_l129_dlg[pid], "<< Prev Page", 0)
        call SaveInteger(sc_l129_ui_ht, 200000 + pid, GetHandleId(btn), -1)
    endif
    if endIdx < total then
        set btn = DialogAddButton(sc_l129_dlg[pid], "Next Page >>", 0)
        call SaveInteger(sc_l129_ui_ht, 200000 + pid, GetHandleId(btn), -2)
    endif
    set btn = DialogAddButton(sc_l129_dlg[pid], "Hide menu (-ui shows it again)", 0)
    call SaveInteger(sc_l129_ui_ht, 200000 + pid, GetHandleId(btn), -3)
    call DialogDisplay(Player(pid), sc_l129_dlg[pid], true)
    set btn = null
endfunction

function sc_l129_UI_OnTimer takes nothing returns nothing
    local timer t = GetExpiredTimer()
    local integer pid = LoadInteger(sc_l129_ui_ht, GetHandleId(t), 99)
    call sc_l129_UI_RefreshPlayer(pid)
    set t = null
endfunction

function sc_l129_UI_Schedule takes integer pid returns nothing
    if pid < 0 or pid > __SC_MAX_PID__ then
        return
    endif
    if sc_l129_ui_tmr[pid] == null then
        return
    endif
    call TimerStart(sc_l129_ui_tmr[pid], 0.15, false, function sc_l129_UI_OnTimer)
endfunction

function sc_l129_UI_OnShow takes agent f, player targetP, boolean show returns nothing
    local integer fid = sc_l129_UI_FrameId(f)
    local integer i = 0
    if fid <= 0 then
        return
    endif
    if targetP == null then
        loop
            exitwhen i > __SC_MAX_PID__
            if show then
                set sc_l129_p_root[i] = fid
                set sc_l129_p_rootMax[i] = sc_l129_f_count
                set sc_l129_p_page[i] = 0
                call sc_l129_UI_Schedule(i)
            elseif sc_l129_p_root[i] == fid then
                set sc_l129_p_root[i] = 0
                if sc_l129_dlg[i] != null then
                    call DialogDisplay(Player(i), sc_l129_dlg[i], false)
                endif
            endif
            set i = i + 1
        endloop
    else
        set i = GetPlayerId(targetP)
        if i >= 0 and i <= __SC_MAX_PID__ then
            if show then
                set sc_l129_p_root[i] = fid
                set sc_l129_p_rootMax[i] = sc_l129_f_count
                set sc_l129_p_page[i] = 0
                call sc_l129_UI_Schedule(i)
            elseif sc_l129_p_root[i] == fid then
                set sc_l129_p_root[i] = 0
                if sc_l129_dlg[i] != null then
                    call DialogDisplay(Player(i), sc_l129_dlg[i], false)
                endif
            endif
        endif
    endif
endfunction

function sc_l129_UI_FireClick takes integer pid, integer fid returns nothing
    if fid <= 0 or fid > sc_l129_f_count then
        return
    endif
    if not sc_l129_f_alive[fid] or sc_l129_f_trig[fid] == null then
        return
    endif
    set sc_l129_cur_frame = sc_l129_f_handle[fid]
    set sc_l129_cur_event = FRAMEEVENT_CONTROL_CLICK
    call TriggerExecute(sc_l129_f_trig[fid])
    call sc_l129_UI_Schedule(pid)
endfunction

function sc_l129_UI_OnDialogClick takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local button btn = GetClickedButton()
    local integer val = LoadInteger(sc_l129_ui_ht, 200000 + pid, GetHandleId(btn))
    set btn = null
    if val == -1 then
        set sc_l129_p_page[pid] = sc_l129_p_page[pid] - 1
        call sc_l129_UI_RefreshPlayer(pid)
    elseif val == -2 then
        set sc_l129_p_page[pid] = sc_l129_p_page[pid] + 1
        call sc_l129_UI_RefreshPlayer(pid)
    elseif val == -3 then
        call DialogDisplay(Player(pid), sc_l129_dlg[pid], false)
    elseif val > 0 then
        call sc_l129_UI_FireClick(pid, val)
    endif
endfunction

function sc_l129_UI_OnChat takes nothing returns nothing
    local player p = GetTriggerPlayer()
    local integer pid = GetPlayerId(p)
    local string msg = GetEventPlayerChatString()
    local integer idx
    local integer fid
    if pid < 0 or pid > __SC_MAX_PID__ then
        set p = null
        return
    endif
    if msg == "-legacy" then
        call DisplayTimedTextToPlayer(p, 0., 0., 12., "|cff00ff00[Legacy 1.29/1.30 Bridge]|r Commands: |cffffcc00-ui|r (open menu), |cffffcc00-1..-N|r (click item), |cffffcc00-legacy|r (this help).")
    elseif msg == "-ui" or msg == "-menu" then
        call sc_l129_UI_RefreshPlayer(pid)
        if sc_l129_p_nitems[pid] == 0 then
            call DisplayTimedTextToPlayer(p, 0., 0., 6., "|cffffcc00[Legacy UI]|r No active menu buttons right now.")
        endif
    elseif SubString(msg, 0, 1) == "-" then
        set idx = S2I(SubString(msg, 1, StringLength(msg)))
        if idx >= 1 and idx <= sc_l129_p_nitems[pid] then
            set fid = LoadInteger(sc_l129_ui_ht, 100000 + pid, idx)
            if fid > 0 then
                call DisplayTimedTextToPlayer(p, 0., 0., 4., "|cff00ff00[Legacy UI]|r Selected #" + I2S(idx) + ": " + sc_l129_GetButtonLabel(fid))
                call sc_l129_UI_FireClick(pid, fid)
            endif
        endif
    endif
    set p = null
endfunction

function sc_l129_GetUnitAbilityCooldownRemaining takes unit u, integer abil returns real
    local real nativeRem = BlzGetUnitAbilityCooldownRemaining(u, abil)
    local real endT
    local real emuRem = 0.
    if u != null and sc_l129_cd_ht != null and sc_l129_clock != null then
        set endT = LoadReal(sc_l129_cd_ht, GetHandleId(u), abil)
        set emuRem = endT - TimerGetElapsed(sc_l129_clock)
        if emuRem < 0. then
            set emuRem = 0.
        endif
    endif
    if emuRem > nativeRem then
        return emuRem
    endif
    return nativeRem
endfunction

function sc_l129_EndUnitAbilityCooldown takes unit u, integer abil returns nothing
    if u != null and sc_l129_cd_ht != null then
        call SaveReal(sc_l129_cd_ht, GetHandleId(u), abil, 0.)
    endif
    call BlzEndUnitAbilityCooldown(u, abil)
endfunction

function sc_l129_UnitDamageTarget takes unit src, widget tgt, real dmg, boolean atk, boolean rng, attacktype at, damagetype dt, weapontype wt returns boolean
    local boolean res
    set sc_l129_udt_sp = sc_l129_udt_sp + 1
    set sc_l129_udt_atk[sc_l129_udt_sp] = atk
    set sc_l129_udt_at[sc_l129_udt_sp] = at
    set sc_l129_udt_dt[sc_l129_udt_sp] = dt
    set sc_l129_udt_wt[sc_l129_udt_sp] = wt
    set res = UnitDamageTarget(src, tgt, dmg, atk, rng, at, dt, wt)
    set sc_l129_udt_sp = sc_l129_udt_sp - 1
    return res
endfunction

function sc_l129_dmg_on_hit takes nothing returns nothing
    if sc_l129_dmg_t_pre != null then
        if TriggerEvaluate(sc_l129_dmg_t_pre) then
            call TriggerExecute(sc_l129_dmg_t_pre)
        endif
    endif
    if sc_l129_dmg_t_post != null then
        if TriggerEvaluate(sc_l129_dmg_t_post) then
            call TriggerExecute(sc_l129_dmg_t_post)
        endif
    endif
endfunction

function sc_l129_dmg_add_unit takes unit u returns nothing
    if u == null or sc_l129_dmg_seen == null or sc_l129_dmg_master == null then
        return
    endif
    if IsUnitInGroup(u, sc_l129_dmg_seen) then
        return
    endif
    call GroupAddUnit(sc_l129_dmg_seen, u)
    call TriggerRegisterUnitEvent(sc_l129_dmg_master, u, EVENT_UNIT_DAMAGED)
    set sc_l129_dmg_count = sc_l129_dmg_count + 1
endfunction

function sc_l129_dmg_on_enter takes nothing returns nothing
    call sc_l129_dmg_add_unit(GetTriggerUnit())
endfunction

function sc_l129_dmg_pick takes nothing returns nothing
    local unit u = GetEnumUnit()
    if GetWidgetLife(u) > 0.405 then
        call sc_l129_dmg_add_unit(u)
    endif
    set u = null
endfunction

function sc_l129_dmg_refresh takes nothing returns nothing
    local group g
    if sc_l129_dmg_count <= 400 then
        return
    endif
    if sc_l129_dmg_master != null then
        call DestroyTrigger(sc_l129_dmg_master)
    endif
    set sc_l129_dmg_master = CreateTrigger()
    call TriggerAddAction(sc_l129_dmg_master, function sc_l129_dmg_on_hit)
    call GroupClear(sc_l129_dmg_seen)
    set sc_l129_dmg_count = 0
    set g = CreateGroup()
    call GroupEnumUnitsInRect(g, GetWorldBounds(), null)
    call ForGroup(g, function sc_l129_dmg_pick)
    call DestroyGroup(g)
    set g = null
endfunction

function sc_l129_dmg_register takes trigger t, boolean isDamaging returns nothing
    local group g
    if isDamaging then
        set sc_l129_dmg_t_pre = t
    else
        set sc_l129_dmg_t_post = t
    endif
    if sc_l129_dmg_seen == null then
        set sc_l129_dmg_seen = CreateGroup()
        set sc_l129_dmg_master = CreateTrigger()
        call TriggerAddAction(sc_l129_dmg_master, function sc_l129_dmg_on_hit)
        set sc_l129_dmg_enter = CreateTrigger()
        call TriggerRegisterEnterRectSimple(sc_l129_dmg_enter, GetWorldBounds())
        call TriggerAddAction(sc_l129_dmg_enter, function sc_l129_dmg_on_enter)
        set g = CreateGroup()
        call GroupEnumUnitsInRect(g, GetWorldBounds(), null)
        call ForGroup(g, function sc_l129_dmg_pick)
        call DestroyGroup(g)
        set g = null
        set sc_l129_dmg_tmr = CreateTimer()
        call TimerStart(sc_l129_dmg_tmr, 90.0, true, function sc_l129_dmg_refresh)
    endif
endfunction

function sc_l129_regen_each takes nothing returns nothing
    local unit u = GetEnumUnit()
    local integer hid
    local real hp
    local real mp
    if u == null or GetWidgetLife(u) <= 0.405 then
        call GroupRemoveUnit(sc_l129_regen_grp, u)
        set u = null
        return
    endif
    set hid = GetHandleId(u)
    set hp = LoadReal(sc_l129_stat_ht, hid, 1)
    set mp = LoadReal(sc_l129_stat_ht, hid, 2)
    if hp == 0. and mp == 0. then
        call GroupRemoveUnit(sc_l129_regen_grp, u)
    else
        if hp != 0. then
            call SetWidgetLife(u, GetWidgetLife(u) + hp * 0.5)
        endif
        if mp != 0. then
            call SetUnitState(u, UNIT_STATE_MANA, GetUnitState(u, UNIT_STATE_MANA) + mp * 0.5)
        endif
    endif
    set u = null
endfunction

function sc_l129_regen_tick takes nothing returns nothing
    if sc_l129_regen_grp != null then
        call ForGroup(sc_l129_regen_grp, function sc_l129_regen_each)
    endif
endfunction

function sc_l129_Init takes nothing returns nothing
    local integer i = 0
    local trigger chatT
    if sc_l129_inited then
        return
    endif
    set sc_l129_inited = true
    call sc_l129_InitHandles()
    set sc_l129_zloc = Location(0., 0.)
    set sc_l129_clock = CreateTimer()
    call TimerStart(sc_l129_clock, 36000., false, null)
    set sc_l129_cd_ht = InitHashtable()
    set sc_l129_stat_ht = InitHashtable()
    set sc_l129_ui_ht = InitHashtable()
    set sc_l129_regen_grp = CreateGroup()
    set sc_l129_regen_tmr = CreateTimer()
    call TimerStart(sc_l129_regen_tmr, 0.5, true, function sc_l129_regen_tick)
    set chatT = CreateTrigger()
    loop
        exitwhen i > __SC_MAX_PID__
        set sc_l129_dlg[i] = DialogCreate()
        set sc_l129_dlg_trig[i] = CreateTrigger()
        call TriggerRegisterDialogEvent(sc_l129_dlg_trig[i], sc_l129_dlg[i])
        call TriggerAddAction(sc_l129_dlg_trig[i], function sc_l129_UI_OnDialogClick)
        set sc_l129_ui_tmr[i] = CreateTimer()
        call SaveInteger(sc_l129_ui_ht, GetHandleId(sc_l129_ui_tmr[i]), 99, i)
        call TriggerRegisterPlayerChatEvent(chatT, Player(i), "-", false)
        set i = i + 1
    endloop
    call TriggerAddAction(chatT, function sc_l129_UI_OnChat)
    set chatT = null
endfunction
// === [/LEGACY-129] ===
"""


STUB_REPLACEMENTS = {
    "BlzStartUnitAbilityCooldown": """function BlzStartUnitAbilityCooldown takes unit dv_a0, integer dv_a1, real dv_a2 returns nothing
    if dv_a0 != null and sc_l129_cd_ht != null and sc_l129_clock != null then
        call SaveReal(sc_l129_cd_ht, GetHandleId(dv_a0), dv_a1, TimerGetElapsed(sc_l129_clock) + dv_a2)
    endif
endfunction""",
    "BlzGetEventIsAttack": """function BlzGetEventIsAttack takes nothing returns boolean
    if sc_l129_udt_sp > 0 then
        return sc_l129_udt_atk[sc_l129_udt_sp]
    endif
    return true
endfunction""",
    "BlzGetEventAttackType": """function BlzGetEventAttackType takes nothing returns attacktype
    if sc_l129_udt_sp > 0 then
        return sc_l129_udt_at[sc_l129_udt_sp]
    endif
    return ATTACK_TYPE_MELEE
endfunction""",
    "BlzGetEventDamageType": """function BlzGetEventDamageType takes nothing returns damagetype
    if sc_l129_udt_sp > 0 then
        return sc_l129_udt_dt[sc_l129_udt_sp]
    endif
    return DAMAGE_TYPE_NORMAL
endfunction""",
    "BlzGetEventWeaponType": """function BlzGetEventWeaponType takes nothing returns weapontype
    if sc_l129_udt_sp > 0 then
        return sc_l129_udt_wt[sc_l129_udt_sp]
    endif
    return WEAPON_TYPE_WHOKNOWS
endfunction""",
    "BlzSetUnitRealField": """function BlzSetUnitRealField takes unit dv_a0, handle dv_a1, real dv_a2 returns boolean
    local integer hid
    if dv_a0 == null or sc_l129_stat_ht == null then
        return false
    endif
    set hid = GetHandleId(dv_a0)
    if dv_a1 == UNIT_RF_HIT_POINTS_REGENERATION_RATE then
        call SaveReal(sc_l129_stat_ht, hid, 1, dv_a2)
        if dv_a2 != 0. and sc_l129_regen_grp != null then
            call GroupAddUnit(sc_l129_regen_grp, dv_a0)
        endif
        return true
    elseif dv_a1 == UNIT_RF_MANA_REGENERATION then
        call SaveReal(sc_l129_stat_ht, hid, 2, dv_a2)
        if dv_a2 != 0. and sc_l129_regen_grp != null then
            call GroupAddUnit(sc_l129_regen_grp, dv_a0)
        endif
        return true
    endif
    return false
endfunction""",
    "BlzGetUnitRealField": """function BlzGetUnitRealField takes unit dv_a0, handle dv_a1 returns real
    if dv_a0 == null or sc_l129_stat_ht == null then
        if dv_a1 == UNIT_RF_SCALING_VALUE then
            return 1.0
        endif
        return 0.0
    endif
    if dv_a1 == UNIT_RF_HIT_POINTS_REGENERATION_RATE then
        return LoadReal(sc_l129_stat_ht, GetHandleId(dv_a0), 1)
    elseif dv_a1 == UNIT_RF_MANA_REGENERATION then
        return LoadReal(sc_l129_stat_ht, GetHandleId(dv_a0), 2)
    elseif dv_a1 == UNIT_RF_SCALING_VALUE then
        return 1.0
    endif
    return 0.0
endfunction""",
    "BlzSetUnitWeaponRealField": """function BlzSetUnitWeaponRealField takes unit dv_a0, handle dv_a1, integer dv_a2, real dv_a3 returns boolean
    if dv_a0 == null or sc_l129_stat_ht == null then
        return false
    endif
    if dv_a1 == UNIT_WEAPON_RF_ATTACK_RANGE then
        call SaveReal(sc_l129_stat_ht, GetHandleId(dv_a0), 3, dv_a3)
        return true
    endif
    return false
endfunction""",
    "BlzGetUnitWeaponRealField": """function BlzGetUnitWeaponRealField takes unit dv_a0, handle dv_a1, integer dv_a2 returns real
    local integer hid
    if dv_a0 == null then
        return 0.0
    endif
    if dv_a1 == UNIT_WEAPON_RF_ATTACK_RANGE then
        set hid = GetHandleId(dv_a0)
        if sc_l129_stat_ht != null and HaveSavedReal(sc_l129_stat_ht, hid, 3) then
            return LoadReal(sc_l129_stat_ht, hid, 3)
        endif
        if IsUnitType(dv_a0, UNIT_TYPE_RANGED_ATTACKER) then
            return 500.0
        endif
        return 128.0
    endif
    return 0.0
endfunction""",
    "BlzSetUnitIntegerField": """function BlzSetUnitIntegerField takes unit dv_a0, handle dv_a1, integer dv_a2 returns boolean
    if dv_a0 == null or sc_l129_stat_ht == null or dv_a1 == null then
        return false
    endif
    call SaveInteger(sc_l129_stat_ht, GetHandleId(dv_a0), 100 + GetHandleId(dv_a1), dv_a2)
    return true
endfunction""",
    "BlzGetUnitIntegerField": """function BlzGetUnitIntegerField takes unit dv_a0, handle dv_a1 returns integer
    local integer key
    if dv_a0 == null or dv_a1 == null then
        return 0
    endif
    set key = 100 + GetHandleId(dv_a1)
    if sc_l129_stat_ht != null and HaveSavedInteger(sc_l129_stat_ht, GetHandleId(dv_a0), key) then
        return LoadInteger(sc_l129_stat_ht, GetHandleId(dv_a0), key)
    endif
    if dv_a1 == UNIT_IF_TARGETED_AS then
        if IsUnitType(dv_a0, UNIT_TYPE_STRUCTURE) then
            return 16
        endif
        return 0
    endif
    return 0
endfunction""",
    "BlzGetAbilityRealLevelField": """function BlzGetAbilityRealLevelField takes ability dv_a0, handle dv_a1, integer dv_a2 returns real
    if dv_a1 == ABILITY_RLF_DAMAGE_DEALT_ESF1 then
        return 50.0
    elseif dv_a1 == ABILITY_RLF_DAMAGE_INTERVAL_ESF2 then
        return 1.0
    elseif dv_a1 == ABILITY_RLF_BUILDING_REDUCTION_ESF3 then
        return 0.5
    elseif dv_a1 == ABILITY_RLF_AREA_OF_EFFECT then
        return 600.0
    elseif dv_a1 == ABILITY_RLF_DURATION_NORMAL or dv_a1 == ABILITY_RLF_DURATION_HERO then
        return 10.0
    endif
    return 0.0
endfunction""",
    "BlzGetAbilityStringLevelField": """function BlzGetAbilityStringLevelField takes ability dv_a0, handle dv_a1, integer dv_a2 returns string
    return I2S(GetHandleId(dv_a1)) + "_" + I2S(dv_a2)
endfunction""",
    "BlzGetLocalClientWidth": """function BlzGetLocalClientWidth takes nothing returns integer
    return 1920
endfunction""",
    "BlzGetLocalClientHeight": """function BlzGetLocalClientHeight takes nothing returns integer
    return 1080
endfunction""",
    "BlzCreateFrame": """function BlzCreateFrame takes string dv_a0, agent dv_a1, integer dv_a2, integer dv_a3 returns agent
    return sc_l129_UI_AllocFrame(dv_a0, dv_a1)
endfunction""",
    "BlzCreateFrameByType": """function BlzCreateFrameByType takes string dv_a0, string dv_a1, agent dv_a2, string dv_a3, integer dv_a4 returns agent
    return sc_l129_UI_AllocFrame(dv_a1, dv_a2)
endfunction""",
    "BlzCreateSimpleFrame": """function BlzCreateSimpleFrame takes string dv_a0, agent dv_a1, integer dv_a2 returns agent
    return sc_l129_UI_AllocFrame(dv_a0, dv_a1)
endfunction""",
    "BlzGetOriginFrame": """function BlzGetOriginFrame takes handle dv_a0, integer dv_a1 returns agent
    return sc_l129_UI_AllocFrame("OriginFrame", null)
endfunction""",
    "BlzGetFrameByName": """function BlzGetFrameByName takes string dv_a0, integer dv_a1 returns agent
    return sc_l129_UI_AllocFrame(dv_a0, null)
endfunction""",
    "BlzDestroyFrame": """function BlzDestroyFrame takes agent dv_a0 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        set sc_l129_f_alive[id] = false
        set sc_l129_f_vis[id] = false
        set sc_l129_f_en[id] = false
        set sc_l129_f_trig[id] = null
        if sc_l129_ui_ht != null then
            call RemoveSavedInteger(sc_l129_ui_ht, GetHandleId(dv_a0), 0)
        endif
        if sc_l129_f_free_n < 8180 then
            set sc_l129_f_free[sc_l129_f_free_n] = id
            set sc_l129_f_free_n = sc_l129_f_free_n + 1
        endif
    endif
endfunction""",
    "BlzFrameSetText": """function BlzFrameSetText takes agent dv_a0, string dv_a1 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        set sc_l129_f_text[id] = dv_a1
    endif
endfunction""",
    "BlzFrameSetTexture": """function BlzFrameSetTexture takes agent dv_a0, string dv_a1, integer dv_a2, boolean dv_a3 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        set sc_l129_f_tex[id] = dv_a1
    endif
endfunction""",
    "BlzFrameSetTooltip": """function BlzFrameSetTooltip takes agent dv_a0, agent dv_a1 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    local integer tid = sc_l129_UI_FrameId(dv_a1)
    if id > 0 then
        set sc_l129_f_tip[id] = tid
    endif
endfunction""",
    "BlzFrameSetVisible": """function BlzFrameSetVisible takes agent dv_a0, boolean dv_a1 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        set sc_l129_f_vis[id] = dv_a1
    endif
endfunction""",
    "BlzFrameIsVisible": """function BlzFrameIsVisible takes agent dv_a0 returns boolean
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        return sc_l129_f_vis[id]
    endif
    return false
endfunction""",
    "BlzFrameSetEnable": """function BlzFrameSetEnable takes agent dv_a0, boolean dv_a1 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        set sc_l129_f_en[id] = dv_a1
    endif
endfunction""",
    "BlzFrameGetEnable": """function BlzFrameGetEnable takes agent dv_a0 returns boolean
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        return sc_l129_f_en[id]
    endif
    return false
endfunction""",
    "BlzFrameSetParent": """function BlzFrameSetParent takes agent dv_a0, agent dv_a1 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    local integer pid = sc_l129_UI_FrameId(dv_a1)
    if id > 0 then
        set sc_l129_f_parent[id] = pid
    endif
endfunction""",
    "BlzFrameGetParent": """function BlzFrameGetParent takes agent dv_a0 returns agent
    local integer id = sc_l129_UI_FrameId(dv_a0)
    local integer pid
    if id > 0 then
        set pid = sc_l129_f_parent[id]
        if pid > 0 then
            return sc_l129_f_handle[pid]
        endif
    endif
    return null
endfunction""",
    "BlzFrameSetSize": """function BlzFrameSetSize takes agent dv_a0, real dv_a1, real dv_a2 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        set sc_l129_f_w[id] = dv_a1
        set sc_l129_f_h[id] = dv_a2
    endif
endfunction""",
    "BlzFrameGetWidth": """function BlzFrameGetWidth takes agent dv_a0 returns real
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        return sc_l129_f_w[id]
    endif
    return 0.0
endfunction""",
    "BlzFrameGetHeight": """function BlzFrameGetHeight takes agent dv_a0 returns real
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 then
        return sc_l129_f_h[id]
    endif
    return 0.0
endfunction""",
    "BlzFrameGetChildrenCount": """function BlzFrameGetChildrenCount takes agent dv_a0 returns integer
    local integer pid = sc_l129_UI_FrameId(dv_a0)
    local integer i = 1
    local integer n = 0
    if pid <= 0 then
        return 0
    endif
    loop
        exitwhen i > sc_l129_f_count
        if sc_l129_f_alive[i] and sc_l129_f_parent[i] == pid then
            set n = n + 1
        endif
        set i = i + 1
    endloop
    return n
endfunction""",
    "BlzFrameGetChild": """function BlzFrameGetChild takes agent dv_a0, integer dv_a1 returns agent
    local integer pid = sc_l129_UI_FrameId(dv_a0)
    local integer i = 1
    local integer n = 0
    if pid <= 0 or dv_a1 < 0 then
        return null
    endif
    loop
        exitwhen i > sc_l129_f_count
        if sc_l129_f_alive[i] and sc_l129_f_parent[i] == pid then
            if n == dv_a1 then
                return sc_l129_f_handle[i]
            endif
            set n = n + 1
        endif
        set i = i + 1
    endloop
    return null
endfunction""",
    "BlzTriggerRegisterFrameEvent": """function BlzTriggerRegisterFrameEvent takes trigger dv_a0, agent dv_a1, handle dv_a2 returns event
    local integer id = sc_l129_UI_FrameId(dv_a1)
    if id > 0 and dv_a2 == FRAMEEVENT_CONTROL_CLICK then
        set sc_l129_f_trig[id] = dv_a0
    endif
    return null
endfunction""",
    "BlzGetTriggerFrame": """function BlzGetTriggerFrame takes nothing returns agent
    return sc_l129_cur_frame
endfunction""",
    "BlzGetTriggerFrameEvent": """function BlzGetTriggerFrameEvent takes nothing returns handle
    return sc_l129_cur_event
endfunction""",
    "BlzFrameClick": """function BlzFrameClick takes agent dv_a0 returns nothing
    local integer id = sc_l129_UI_FrameId(dv_a0)
    if id > 0 and sc_l129_f_alive[id] and sc_l129_f_trig[id] != null then
        set sc_l129_cur_frame = dv_a0
        set sc_l129_cur_event = FRAMEEVENT_CONTROL_CLICK
        call TriggerExecute(sc_l129_f_trig[id])
    endif
endfunction""",
}


def _replace_function(text, fn_name, new_body):
    pat = re.compile(rf"(?ms)^function\s+{re.escape(fn_name)}\s+takes\b.*?^endfunction")
    matches = list(pat.finditer(text))
    if len(matches) != 1:
        raise RuntimeError(f"Expected 1 definition of '{fn_name}', found {len(matches)}")
    m = matches[0]
    return text[: m.start()] + new_body + text[m.end() :]


def _patch_scrdy_gate(text):
    if "// [LEGACY-129] SCRDY startup gate bypassed" in text:
        return text, "already patched"
    send_matches = list(re.finditer(r'BlzSendSyncData\([^)]*"SCRDY"|"SCRDY"\s*,\s*"1:startup"', text))
    if len(send_matches) != 1:
        raise RuntimeError(f"Expected 1 SCRDY send call, found {len(send_matches)}")
    pos = send_matches[0].start()
    fn_start = text.rfind("\nfunction ", 0, pos)
    if fn_start < 0:
        raise RuntimeError("Could not find enclosing function start for SCRDY gate")
    fn_start += 1
    fn_end = text.find("\nendfunction", pos)
    if fn_end < 0:
        raise RuntimeError("Could not find enclosing endfunction for SCRDY gate")
    fn_end += len("\nendfunction")
    orig_fn = text[fn_start:fn_end]
    m_hdr = re.match(r"function\s+(\w+)\s+takes\s+nothing\s+returns\s+boolean\b", orig_fn)
    m_rs = re.search(r"if\s+not\s+(\w+)\s+then\s+return\s+false\s+endif", orig_fn)
    m_ret = re.search(r"\nreturn\s+(\w+)\s*\nendfunction$", orig_fn)
    if not m_hdr or not m_rs or not m_ret:
        raise RuntimeError(f"Unexpected SCRDY gate function:\n{orig_fn}")
    fn_name, rs_var, hct_var = m_hdr.group(1), m_rs.group(1), m_ret.group(1)
    patched = (
        f"function {fn_name} takes nothing returns boolean\n"
        f"// [LEGACY-129] SCRDY startup gate bypassed (no BlzSendSyncData on 1.29/1.30)\n"
        f"if not {rs_var} then\n"
        f"return false\n"
        f"endif\n"
        f"set {hct_var}=true\n"
        f"return true\n"
        f"endfunction"
    )
    return text[:fn_start] + patched + text[fn_end:], f"patched {fn_name} (prep={rs_var}, ready={hct_var})"


def _patch_dsa(text):
    """Hooks dsA() so EVENT_PLAYER_UNIT_DAMAGED/DAMAGING route through sc_l129_dmg_register."""
    pat = re.compile(r"(?ms)^function\s+dsA\s+takes\s+playerunitevent\s+(\w+),.*?^endfunction")
    m = pat.search(text)
    if not m:
        raise RuntimeError("Could not locate function dsA for DDS hook")
    ev_var = m.group(1)
    body = m.group(0)
    # Match the player-unit registration loop inside dsA
    loop_pat = re.compile(
        r"(set\s+(\w+)=bj_MAX_PLAYER_SLOTS-1\s*\nloop\s*\nexitwhen\s+\2<0\s*\n"
        r"set\s+(\w+)=aVT\[(\w+)\].*?call\s+TriggerRegisterPlayerUnitEvent\(\3,\w+,\w+,\w+\)\s*\n"
        r"set\s+\2=\2-1\s*\nendloop)",
        re.S,
    )
    lm = loop_pat.search(body)
    if not lm:
        raise RuntimeError("Could not locate TriggerRegisterPlayerUnitEvent loop inside dsA")
    trig_var = lm.group(3)
    idx_var = lm.group(4)
    replacement = (
        f"if {ev_var}==EVENT_PLAYER_UNIT_DAMAGED or {ev_var}==EVENT_PLAYER_UNIT_DAMAGING then\n"
        f"set {trig_var}=aVT[{idx_var}]\n"
        f"call sc_l129_dmg_register({trig_var},{ev_var}==EVENT_PLAYER_UNIT_DAMAGING)\n"
        f"else\n"
        f"{lm.group(1)}\n"
        f"endif"
    )
    new_body = body[: lm.start()] + replacement + body[lm.end() :]
    return text[: m.start()] + new_body + text[m.end() :]


def _patch_efd(text):
    """Hooks efd(ofd, Sfd, Dfd) so Legacy Dialog/Chat UI updates synchronously."""
    pat = re.compile(
        r"(?ms)^function\s+efd\s+takes\s+framehandle\s+(\w+),player\s+(\w+),boolean\s+(\w+)\s+returns\s+nothing\s*\n(.*?)^endfunction"
    )
    # Note: version_downport rewrites framehandle -> agent
    pat_agent = re.compile(
        r"(?ms)^function\s+efd\s+takes\s+agent\s+(\w+),player\s+(\w+),boolean\s+(\w+)\s+returns\s+nothing\s*\n(.*?)^endfunction"
    )
    m = pat_agent.search(text) or pat.search(text)
    if not m:
        raise RuntimeError("Could not locate function efd for Legacy UI hook")
    f_arg, p_arg, b_arg, inner = m.group(1), m.group(2), m.group(3), m.group(4)
    new_fn = (
        f"function efd takes agent {f_arg},player {p_arg},boolean {b_arg} returns nothing\n"
        f"{inner.rstrip()}\n"
        f"call sc_l129_UI_OnShow({f_arg},{p_arg},{b_arg})\n"
        f"endfunction"
    )
    return text[: m.start()] + new_fn + text[m.end() :]


def _patch_log_level(text):
    """Wurst's log function prints developer warnings (e.g. 'Table Place0 vertical overflow') to every
    player. The legacy virtual frames report fixed sizes, so the table layout warns on every menu; on
    1.29/1.30 only errors (level 4) are shown."""
    m = re.search(r'(?ms)^function\s+(\w+)\s+takes\s+player\s+\w+,integer\s+(\w+),string\s+\w+\s+returns\s+nothing\n'
                  r'(?:local[^\n]*\n)*if\s+(\w+)<=\2\s+then\n(?:(?!^endfunction).)*?"\|cffF47E3Ewarning\|r"', text)
    if not m:
        raise RuntimeError("Could not locate the Wurst log function for the legacy log-level patch")
    head = text[m.start():m.end()]
    lvl, cur = m.group(3), m.group(2)
    new_head = head.replace(f"if {lvl}<={cur} then\n", f"if {lvl}<={cur} and {cur}>=4 then\n", 1)
    return text[:m.start()] + new_head + text[m.end():], m.group(1)


def _patch_option_rows(text):
    """Tags the -/+ buttons of the three game-option rows (see sc_l129_HintRow)."""
    rx = re.compile(r'(set (\w+)\[(\w+)\]=MTA\("h3",""\)\n)((?:[^\n]*\n){0,12}?)(set (\w+)\[\3\]=(\w+)\n)'
                    r'((?:[^\n]*\n){0,6}?)(set \6\[\3\+3\]=(\w+)\n)')

    def rep(m):
        return (m.group(1) + f"call sc_l129_HintVal({m.group(2)}[{m.group(3)}],{m.group(3)})\n" + m.group(4)
                + m.group(5) + f"call sc_l129_HintRow({m.group(7)},{m.group(3)},0)\n" + m.group(8)
                + m.group(9) + f"call sc_l129_HintRow({m.group(10)},{m.group(3)},1)\n")
    text, n = rx.subn(rep, text)
    return text, n


def _remove_function(text, fn_name):
    """Removes a top-level function definition by exact name; returns (new_text, removed_bool)."""
    pat = re.compile(rf"(?ms)^(?:constant\s+)?function\s+{re.escape(fn_name)}\s+takes\b.*?^endfunction\s*\n?")
    new_text, n = pat.subn("", text, count=1)
    return new_text, n > 0


def _replace_call_sites(text, old_fn, new_fn, skip_fn_names=()):
    """Replaces `<old_fn>(` call sites outside string literals, comments, and skip_fn_names."""
    pat = re.compile(rf"\b{re.escape(old_fn)}\s*\(")
    count = 0
    out_lines = []
    cur_fn = None
    for line in text.splitlines(keepends=True):
        m_fn = re.match(r"^function\s+(\w+)\s+takes\b", line)
        if m_fn:
            cur_fn = m_fn.group(1)
        elif line.strip() == "endfunction":
            cur_fn = None
        if cur_fn in skip_fn_names or cur_fn == old_fn or cur_fn == new_fn:
            out_lines.append(line)
            continue
        # Only replace outside comments and string literals
        if old_fn not in line:
            out_lines.append(line)
            continue
        new_line = []
        i = 0
        n = len(line)
        in_str = False
        while i < n:
            ch = line[i]
            if not in_str:
                if ch == "/" and i + 1 < n and line[i + 1] == "/":
                    new_line.append(line[i:])
                    break
                if ch == '"':
                    in_str = True
                    new_line.append(ch)
                    i += 1
                    continue
                m = pat.match(line, i)
                if m:
                    new_line.append(f"{new_fn}(")
                    count += 1
                    i = m.end()
                    continue
                new_line.append(ch)
                i += 1
            else:
                new_line.append(ch)
                if ch == "\\" and i + 1 < n:
                    new_line.append(line[i + 1])
                    i += 2
                    continue
                if ch == '"':
                    in_str = False
                i += 1
        out_lines.append("".join(new_line))
    return "".join(out_lines), count


def apply_legacy_129_runtime(jass_text, bypass_scrdy=True, player_count=4):
    """Applies the complete WC3 Legacy 1.29.2 / 1.30.4 runtime engine to downported war3map.j."""
    if player_count not in (4, 6):
        raise ValueError(f"Unsupported player_count={player_count}; expected 4 or 6")
    if "sc_l129_Init" in jass_text:
        raise RuntimeError("Legacy 1.29 runtime engine already applied to war3map.j")

    text = jass_text.replace("\r\n", "\n")
    stats = {"player_count": player_count}

    # 1. Un-const doctor-generated handle constants inside globals block
    eg_pos = text.find("\nendglobals")
    if eg_pos < 0:
        raise RuntimeError("Missing endglobals in war3map.j")
    g_part = text[:eg_pos]
    rest = text[eg_pos:]

    handle_names = []
    dropped_130_globals = []
    new_g_lines = []
    for line in g_part.splitlines(keepends=True):
        m = re.match(r"^constant\s+handle\s+(\w+)\s*=\s*null\s*$", line)
        if m and (m.group(1) in COLLIDING_130_GLOBALS or m.group(1).startswith(COLLIDING_130_GLOBAL_PREFIXES)):
            dropped_130_globals.append(m.group(1))
            continue
        if m and m.group(1).startswith(HANDLE_CONST_PREFIXES):
            handle_names.append(m.group(1))
            new_g_lines.append(f"handle {m.group(1)} = null\n")
        else:
            new_g_lines.append(line)
    g_part = "".join(new_g_lines)
    stats["unconst_handles"] = len(handle_names)
    stats["dropped_130_globals"] = dropped_130_globals

    # 2. Inject runtime globals right before endglobals and runtime helpers after any top-level native declarations
    g_part = g_part + "\n" + RUNTIME_GLOBALS
    after_eg = rest[len("\nendglobals"):]
    native_matches = list(re.finditer(r"(?m)^(?:constant\s+)?native\s+[^\n]*\n", after_eg))
    helper_funcs = _build_runtime_functions(handle_names).replace("__SC_MAX_PID__", str(player_count - 1))
    if native_matches:
        insert_pos = native_matches[-1].end()
        after_eg = after_eg[:insert_pos] + "\n" + helper_funcs + after_eg[insert_pos:]
    else:
        after_eg = "\n" + helper_funcs + after_eg
    text = g_part + "endglobals\n" + after_eg

    # 3. Upgrade doctor-generated stub functions in-place
    upgraded = 0
    for fn_name, new_body in STUB_REPLACEMENTS.items():
        text = _replace_function(text, fn_name, new_body)
        upgraded += 1
    stats["stubs_upgraded"] = upgraded

    # 3b. Remove doctor stub functions that collide with WC3 1.30.0.9655 natives
    removed_130_funcs = []
    for fn_name in COLLIDING_130_FUNCS:
        text, removed = _remove_function(text, fn_name)
        if removed:
            removed_130_funcs.append(fn_name)
    stats["removed_130_funcs"] = removed_130_funcs

    # 4. Patch dsA() for DDS, efd() for Legacy Dialog/Chat UI
    text = _patch_dsa(text)
    stats["dsa_hooked"] = True
    text = _patch_efd(text)
    stats["efd_hooked"] = True
    text, log_fn = _patch_log_level(text)
    stats["log_level_patched"] = log_fn
    text, rows_n = _patch_option_rows(text)
    stats["option_rows_tagged"] = rows_n

    # 5. Wrap UnitDamageTarget / Cooldown / 1.30-colliding call sites
    skip = (
        "sc_l129_UnitDamageTarget",
        "sc_l129_GetUnitAbilityCooldownRemaining",
        "sc_l129_EndUnitAbilityCooldown",
        "sc_l129_GetUnitZ",
        "sc_l129_PlaySpecialEffect",
    )
    text, udt_n = _replace_call_sites(text, "UnitDamageTarget", "sc_l129_UnitDamageTarget", skip_fn_names=skip)
    text, cd_rem_n = _replace_call_sites(
        text, "BlzGetUnitAbilityCooldownRemaining", "sc_l129_GetUnitAbilityCooldownRemaining", skip_fn_names=skip
    )
    text, cd_end_n = _replace_call_sites(
        text, "BlzEndUnitAbilityCooldown", "sc_l129_EndUnitAbilityCooldown", skip_fn_names=skip
    )
    text, z_n = _replace_call_sites(text, "BlzGetUnitZ", "sc_l129_GetUnitZ", skip_fn_names=skip)
    text, fx_n = _replace_call_sites(text, "BlzPlaySpecialEffect", "sc_l129_PlaySpecialEffect", skip_fn_names=skip)

    def _replace_anim_const(m):
        return f"{m.group(1)}{ANIM_TYPE_CONST_IDS[m.group(2)]}{m.group(3)}"

    anim_names_alt = "|".join(re.escape(k) for k in ANIM_TYPE_CONST_IDS)
    text = re.sub(
        rf"(sc_l129_PlaySpecialEffect\s*\([^,\n]+,\s*)({anim_names_alt})(\s*\))",
        _replace_anim_const,
        text,
    )
    stats["wrapped_UnitDamageTarget"] = udt_n
    stats["wrapped_CdRemaining"] = cd_rem_n
    stats["wrapped_EndCd"] = cd_end_n
    stats["wrapped_GetUnitZ"] = z_n
    stats["wrapped_PlaySpecialEffect"] = fx_n

    # 6. Call sc_l129_Init() right after locals at the top of main()
    m_main = re.search(r"(?ms)^function\s+main\s+takes\s+nothing\s+returns\s+nothing\n((?:\s*local\b[^\n]*\n)*)", text)
    if not m_main:
        raise RuntimeError("Could not locate function main() to insert sc_l129_Init()")
    insert_at = m_main.end()
    text = text[:insert_at] + "call sc_l129_Init()\n" + text[insert_at:]
    stats["main_init_injected"] = True

    # 7. Structural SCRDY startup-gate bypass
    if bypass_scrdy:
        text, scrdy_status = _patch_scrdy_gate(text)
        stats["scrdy_status"] = scrdy_status
    else:
        stats["scrdy_status"] = "disabled"

    # 8. Guard against any remaining WC3 1.30.0.9655 colliding symbol identifiers
    leftover = [sym for sym in COLLIDING_130_GUARD_SYMS if re.search(rf"\b{re.escape(sym)}\b", text)]
    if leftover:
        raise RuntimeError(f"Remaining WC3 1.30.0 colliding symbols after patch: {leftover}")

    return text, stats
