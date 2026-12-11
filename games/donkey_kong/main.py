# games/donkey_kong/main.py — Donkey Kong for Casio fx-CG100 MicroPython

import random

from shared.display import (
    SCREEN_W,
    SCREEN_H,
    BLACK,
    WHITE,
    RED,
    GREEN,
    BLUE,
    YELLOW,
    CYAN,
    ORANGE,
    DARK_GRAY,
    LIGHT_GRAY,
    BG_COLOR,
    fill_rect,
    draw_hline,
    draw_string,
    clear_screen,
    show_screen,
    is_headless,
)
from shared.input import (
    KEY_NONE,
    KEY_UP,
    KEY_DOWN,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_OK,
    is_confirm_key,
    is_back_key,
    get_key,
    get_held_key,
    wait_key,
    sleep_ms,
    ticks_ms,
    ticks_diff,
)
from shared.ui import (
    UI_HEADER_H,
    UI_STATUS_H,
    UI_HEADER_BG,
    text_pixel_width,
    draw_header,
    draw_status_bar,
    draw_popup,
    show_game_over,
)

PLAY_X = 0
PLAY_Y = UI_HEADER_H
PLAY_W = SCREEN_W
PLAY_H = SCREEN_H - UI_HEADER_H - UI_STATUS_H
PLAY_BOTTOM = PLAY_Y + PLAY_H

PLAYFIELD_BG = (10, 12, 20)
GIRDER_TOP_COLOR = (225, 65, 90)
GIRDER_MID_COLOR = (145, 35, 55)
GIRDER_TRUSS_COLOR = (245, 115, 135)
LADDER_COLOR = (75, 200, 240)
DRUM_COLOR = (45, 115, 215)
DRUM_BAND_COLOR = (160, 210, 250)
FLAME_COLOR = (250, 155, 35)

KONG_FUR = (155, 85, 40)
KONG_SKIN = (220, 165, 110)
PAULINE_DRESS = (240, 100, 180)
PAULINE_HAIR = (245, 215, 70)
PLAYER_RED = (235, 50, 45)
PLAYER_BLUE = (55, 120, 235)
PLAYER_SKIN = (245, 195, 145)
BARREL_WOOD = (195, 115, 40)
BARREL_HOOP = (245, 190, 75)
HAMMER_HEAD = (205, 210, 225)
HAMMER_HANDLE = (220, 150, 45)

PLAYER_W = 10
PLAYER_H = 12
BARREL_W = 10
BARREL_H = 10
KONG_W = 24
KONG_H = 22
PAULINE_W = 10
PAULINE_H = 13

FRAME_MS = 28
RUN_SPEED = 2.0
RUN_IMPULSE_FRAMES = 5
CLIMB_SPEED = 2.0
CLIMB_IMPULSE_FRAMES = 5
JUMP_VY = -3.6
GRAVITY = 0.45
MAX_FALL_SPEED = 5.0
LADDER_SNAP_TOL = 7
GIRDER_EDGE_TOL = 3

MAX_BARRELS = 8
HAMMER_DURATION = 220
INVULN_DURATION = 45
BONUS_START = 5000
BONUS_STEP = 100
BONUS_TICK_FRAMES = 50
JUMP_SCORE = 100
SMASH_SCORE = 300
STAGE_CLEAR_BONUS = 500
INITIAL_LIVES = 3

STAGE_NAMES = ("25M GIRDERS", "FACTORY RIVETS")


def girder_y(girder, x):
    """Return integer top-surface Y of a girder segment at horizontal coordinate x."""
    x0 = girder["x0"]
    x1 = girder["x1"]
    y0 = girder["y0"]
    y1 = girder["y1"]
    if x1 <= x0:
        return y0
    if x <= x0:
        return y0
    if x >= x1:
        return y1
    return int(round(y0 + (y1 - y0) * float(x - x0) / float(x1 - x0)))


def _make_girder(x0, x1, y0, y1, level):
    return {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "level": level}


def _make_ladder(x, g_top_idx, g_bot_idx, girders):
    y_top = girder_y(girders[g_top_idx], x)
    y_bot = girder_y(girders[g_bot_idx], x)
    return {
        "x": x,
        "y_top": y_top,
        "y_bot": y_bot,
        "g_top": g_top_idx,
        "g_bot": g_bot_idx,
    }


def build_stage(stage_num):
    """Build stage geometry, Kong/Pauline positions, ladders, and hammers."""
    layout_idx = (stage_num - 1) % 2
    if layout_idx == 0:
        girders = [
            _make_girder(4, 380, 192, 188, 0),    # 0: bottom (slopes down-left to drum)
            _make_girder(16, 340, 161, 165, 1),   # 1: slopes down-right
            _make_girder(44, 368, 138, 134, 2),   # 2: slopes down-left
            _make_girder(16, 340, 108, 112, 3),   # 3: slopes down-right
            _make_girder(44, 368, 85, 81, 4),     # 4: slopes down-left
            _make_girder(16, 340, 56, 60, 5),     # 5: Kong perch (slopes down-right)
            _make_girder(128, 208, 33, 33, 6),    # 6: Pauline goal alcove
        ]
        ladder_specs = [
            (140, 1, 0),
            (316, 1, 0),
            (68, 2, 1),
            (220, 2, 1),
            (160, 3, 2),
            (316, 3, 2),
            (68, 4, 3),
            (250, 4, 3),
            (190, 5, 4),
            (316, 5, 4),
            (168, 6, 5),
        ]
        kong = {
            "x": 28,
            "y": girder_y(girders[5], 28),
            "throw_dir": 1,
            "spawn_x": 48,
            "spawn_y": girder_y(girders[5], 48),
            "girder_idx": 5,
        }
        pauline = {"x": 146, "y": 33}
        drums = [{"x": 18, "y": girder_y(girders[0], 18)}]
        hammer_specs = [(88, 1), (260, 3)]
        spawn_x = 56
        spawn_girder = 0
        goal_girder = 6
    else:
        girders = [
            _make_girder(4, 380, 191, 191, 0),    # 0: bottom flat
            _make_girder(28, 352, 165, 161, 1),   # 1: slopes down-left
            _make_girder(16, 176, 135, 139, 2),   # 2: L2 left (slopes down-right to gap)
            _make_girder(206, 368, 139, 135, 3),  # 3: L2 right (slopes down-left to gap)
            _make_girder(20, 356, 109, 113, 4),   # 4: L3 (slopes down-right)
            _make_girder(36, 172, 85, 82, 5),     # 5: L4 left (slopes down-left)
            _make_girder(204, 344, 82, 85, 6),    # 6: L4 right (slopes down-right)
            _make_girder(44, 368, 59, 56, 7),     # 7: L5 Kong perch (slopes down-left)
            _make_girder(60, 140, 33, 33, 8),     # 8: Pauline goal alcove
        ]
        ladder_specs = [
            (108, 1, 0),
            (304, 1, 0),
            (64, 2, 1),
            (248, 3, 1),
            (144, 4, 2),
            (320, 4, 3),
            (96, 5, 4),
            (280, 6, 4),
            (48, 7, 5),
            (232, 7, 6),
            (100, 8, 7),
        ]
        kong = {
            "x": 348,
            "y": girder_y(girders[7], 348),
            "throw_dir": -1,
            "spawn_x": 326,
            "spawn_y": girder_y(girders[7], 326),
            "girder_idx": 7,
        }
        pauline = {"x": 78, "y": 33}
        drums = [
            {"x": 18, "y": girder_y(girders[0], 18)},
            {"x": 364, "y": girder_y(girders[0], 364)},
        ]
        hammer_specs = [(190, 1), (190, 4)]
        spawn_x = 48
        spawn_girder = 0
        goal_girder = 8

    ladders = []
    for lx, g_top, g_bot in ladder_specs:
        ladders.append(_make_ladder(lx, g_top, g_bot, girders))

    hammers = []
    for hx, g_idx in hammer_specs:
        hy = girder_y(girders[g_idx], hx) - 10
        hammers.append({"x": hx, "y": hy, "active": True})

    return {
        "stage_num": stage_num,
        "layout_idx": layout_idx,
        "name": STAGE_NAMES[layout_idx],
        "girders": girders,
        "ladders": ladders,
        "kong": kong,
        "pauline": pauline,
        "drums": drums,
        "hammers": hammers,
        "spawn_x": spawn_x,
        "spawn_y": girder_y(girders[spawn_girder], spawn_x),
        "spawn_girder": spawn_girder,
        "goal_girder": goal_girder,
    }


def _barrel_interval(stage_num):
    iv = 76 - (stage_num - 1) * 10
    if iv < 40:
        iv = 40
    return iv


def _barrel_speed(stage_num):
    spd = 2.0 + (stage_num - 1) * 0.22
    if spd > 3.2:
        spd = 3.2
    return spd


def _create_player(stage):
    return {
        "x": float(stage["spawn_x"]),
        "y": float(stage["spawn_y"]),
        "vx": 0.0,
        "vy": 0.0,
        "facing": 1,
        "grounded": True,
        "girder_idx": stage["spawn_girder"],
        "on_ladder": False,
        "ladder_idx": -1,
        "move_timer": 0,
        "climb_timer": 0,
        "climb_dir": 0,
        "hammer_timer": 0,
        "invuln_timer": 0,
        "walk_frame": 0,
    }


def new_game(stage_num=1, high_score=0, rng=None):
    """Create and return a fresh Donkey Kong game state dictionary."""
    stage = build_stage(stage_num)
    return {
        "stage_num": stage_num,
        "stage": stage,
        "player": _create_player(stage),
        "barrels": [],
        "next_barrel_id": 1,
        "kong_timer": 24,
        "kong_throw_anim": 0,
        "score": 0,
        "high_score": high_score,
        "lives": INITIAL_LIVES,
        "bonus_points": BONUS_START,
        "bonus_tick": 0,
        "tick": 0,
        "jumps_scored": 0,
        "barrels_smashed": 0,
        "popup_text": "",
        "popup_x": 0,
        "popup_y": 0,
        "popup_timer": 0,
        "stage_cleared": False,
        "game_over": False,
        "rng": rng,
    }


def advance_stage(state):
    """Advance to the next stage while preserving score, high score, and lives."""
    next_num = state["stage_num"] + 1
    stage = build_stage(next_num)
    state["stage_num"] = next_num
    state["stage"] = stage
    state["player"] = _create_player(stage)
    state["barrels"] = []
    state["kong_timer"] = 24
    state["kong_throw_anim"] = 0
    state["bonus_points"] = BONUS_START
    state["bonus_tick"] = 0
    state["popup_text"] = ""
    state["popup_timer"] = 0
    state["stage_cleared"] = False
    return state


def _reset_after_hit(state):
    """Reset player and barrels after losing a life with lives remaining."""
    stage = state["stage"]
    state["player"] = _create_player(stage)
    state["player"]["invuln_timer"] = INVULN_DURATION
    state["barrels"] = []
    state["kong_timer"] = 24
    state["kong_throw_anim"] = 0
    state["popup_text"] = ""
    state["popup_timer"] = 0


def _add_score(state, points):
    state["score"] += points
    if state["score"] > state["high_score"]:
        state["high_score"] = state["score"]


def _set_popup(state, text, x, y):
    ix = int(round(x)) - 12
    iy = int(round(y)) - 22
    if ix < 4:
        ix = 4
    elif ix > SCREEN_W - 32:
        ix = SCREEN_W - 32
    if iy < PLAY_Y + 2:
        iy = PLAY_Y + 2
    state["popup_text"] = text
    state["popup_x"] = ix
    state["popup_y"] = iy
    state["popup_timer"] = 22


def _girder_covers_x(girder, x, tol=GIRDER_EDGE_TOL):
    return girder["x0"] - tol <= x <= girder["x1"] + tol


def _find_landing_girder(girders, x, prev_y, new_y):
    """Return index of first one-way girder crossed downward from prev_y to new_y, or -1."""
    best_idx = -1
    best_gy = 9999
    for idx in range(len(girders)):
        g = girders[idx]
        if _girder_covers_x(g, x):
            gy = girder_y(g, x)
            if prev_y <= gy + 3 and new_y >= gy:
                if gy < best_gy:
                    best_gy = gy
                    best_idx = idx
    return best_idx


def _find_supporting_girder(girders, x, y):
    """Return index of a girder directly under (x, y) within small snap tolerance, or -1."""
    for idx in range(len(girders)):
        g = girders[idx]
        if _girder_covers_x(g, x):
            gy = girder_y(g, x)
            if abs(y - gy) <= 3:
                return idx
    return -1


def _find_ladder_up(ladders, x, y):
    """Return index of a ladder climbable upward from (x, y), or -1."""
    best_idx = -1
    best_dist = LADDER_SNAP_TOL + 1
    for idx in range(len(ladders)):
        lad = ladders[idx]
        dx = abs(x - lad["x"])
        if dx <= LADDER_SNAP_TOL and lad["y_top"] < y <= lad["y_bot"] + 4:
            if dx < best_dist:
                best_dist = dx
                best_idx = idx
    return best_idx


def _find_ladder_down(ladders, x, y):
    """Return index of a ladder climbable downward from (x, y), or -1."""
    best_idx = -1
    best_dist = LADDER_SNAP_TOL + 1
    for idx in range(len(ladders)):
        lad = ladders[idx]
        dx = abs(x - lad["x"])
        if dx <= LADDER_SNAP_TOL and lad["y_top"] - 4 <= y < lad["y_bot"]:
            if dx < best_dist:
                best_dist = dx
                best_idx = idx
    return best_idx


def _slope_dir(girder, fallback_dir=1):
    if girder["y1"] > girder["y0"]:
        return 1
    if girder["y1"] < girder["y0"]:
        return -1
    return fallback_dir


def spawn_barrel(state):
    """Spawn a barrel next to Donkey Kong if below MAX_BARRELS."""
    if len(state["barrels"]) >= MAX_BARRELS:
        return None
    kong = state["stage"]["kong"]
    bid = state["next_barrel_id"]
    state["next_barrel_id"] = bid + 1
    barrel = {
        "id": bid,
        "x": float(kong["spawn_x"]),
        "y": float(kong["spawn_y"]),
        "vx": 0.0,
        "vy": 0.0,
        "dir": kong["throw_dir"],
        "mode": "roll",
        "girder_idx": kong["girder_idx"],
        "ladder_idx": -1,
        "jumped": False,
        "roll_frame": 0,
    }
    state["barrels"].append(barrel)
    state["kong_throw_anim"] = 12
    return barrel


def _handle_player_input(state, key):
    p = state["player"]
    ladders = state["stage"]["ladders"]
    can_climb = p["hammer_timer"] == 0

    if key == KEY_LEFT:
        if p["on_ladder"]:
            lad = ladders[p["ladder_idx"]]
            if abs(p["y"] - lad["y_top"]) <= 3:
                p["y"] = float(lad["y_top"])
                p["on_ladder"] = False
                p["grounded"] = True
                p["girder_idx"] = lad["g_top"]
            elif abs(p["y"] - lad["y_bot"]) <= 3:
                p["y"] = float(lad["y_bot"])
                p["on_ladder"] = False
                p["grounded"] = True
                p["girder_idx"] = lad["g_bot"]
            else:
                return
        p["facing"] = -1
        p["vx"] = -RUN_SPEED
        p["move_timer"] = RUN_IMPULSE_FRAMES
        return

    if key == KEY_RIGHT:
        if p["on_ladder"]:
            lad = ladders[p["ladder_idx"]]
            if abs(p["y"] - lad["y_top"]) <= 3:
                p["y"] = float(lad["y_top"])
                p["on_ladder"] = False
                p["grounded"] = True
                p["girder_idx"] = lad["g_top"]
            elif abs(p["y"] - lad["y_bot"]) <= 3:
                p["y"] = float(lad["y_bot"])
                p["on_ladder"] = False
                p["grounded"] = True
                p["girder_idx"] = lad["g_bot"]
            else:
                return
        p["facing"] = 1
        p["vx"] = RUN_SPEED
        p["move_timer"] = RUN_IMPULSE_FRAMES
        return

    if key == KEY_UP:
        if can_climb:
            lad_idx = p["ladder_idx"] if p["on_ladder"] else _find_ladder_up(ladders, p["x"], p["y"])
            if lad_idx >= 0:
                lad = ladders[lad_idx]
                p["on_ladder"] = True
                p["ladder_idx"] = lad_idx
                p["grounded"] = False
                p["x"] = float(lad["x"])
                p["vx"] = 0.0
                p["vy"] = 0.0
                p["move_timer"] = 0
                p["climb_dir"] = -1
                p["climb_timer"] = CLIMB_IMPULSE_FRAMES
                return
        if p["grounded"] and not p["on_ladder"]:
            p["vy"] = JUMP_VY
            p["grounded"] = False
        return

    if key == KEY_DOWN:
        if can_climb:
            lad_idx = p["ladder_idx"] if p["on_ladder"] else _find_ladder_down(ladders, p["x"], p["y"])
            if lad_idx >= 0:
                lad = ladders[lad_idx]
                p["on_ladder"] = True
                p["ladder_idx"] = lad_idx
                p["grounded"] = False
                p["x"] = float(lad["x"])
                p["vx"] = 0.0
                p["vy"] = 0.0
                p["move_timer"] = 0
                p["climb_dir"] = 1
                p["climb_timer"] = CLIMB_IMPULSE_FRAMES
        return

    if key == KEY_OK:
        if p["grounded"] and not p["on_ladder"]:
            p["vy"] = JUMP_VY
            p["grounded"] = False


def _step_player_physics(state):
    p = state["player"]
    girders = state["stage"]["girders"]
    ladders = state["stage"]["ladders"]

    if p["on_ladder"]:
        lad = ladders[p["ladder_idx"]]
        if p["climb_timer"] > 0:
            p["y"] += p["climb_dir"] * CLIMB_SPEED
            p["climb_timer"] -= 1
            p["walk_frame"] = (p["walk_frame"] + 1) % 8
        if p["y"] <= lad["y_top"]:
            p["y"] = float(lad["y_top"])
            p["on_ladder"] = False
            p["grounded"] = True
            p["girder_idx"] = lad["g_top"]
            p["climb_timer"] = 0
        elif p["y"] >= lad["y_bot"]:
            p["y"] = float(lad["y_bot"])
            p["on_ladder"] = False
            p["grounded"] = True
            p["girder_idx"] = lad["g_bot"]
            p["climb_timer"] = 0
        return

    if p["move_timer"] > 0:
        p["x"] += p["vx"]
        p["move_timer"] -= 1
        p["walk_frame"] = (p["walk_frame"] + 1) % 8
    elif p["grounded"]:
        p["vx"] = 0.0

    min_x = PLAY_X + PLAYER_W // 2
    max_x = PLAY_X + PLAY_W - PLAYER_W // 2
    if p["x"] < min_x:
        p["x"] = float(min_x)
        p["vx"] = 0.0
    elif p["x"] > max_x:
        p["x"] = float(max_x)
        p["vx"] = 0.0

    if p["grounded"]:
        g_idx = p["girder_idx"]
        if 0 <= g_idx < len(girders) and _girder_covers_x(girders[g_idx], p["x"]):
            p["y"] = float(girder_y(girders[g_idx], p["x"]))
        else:
            alt = _find_supporting_girder(girders, p["x"], p["y"])
            if alt >= 0:
                p["girder_idx"] = alt
                p["y"] = float(girder_y(girders[alt], p["x"]))
            else:
                p["grounded"] = False
                p["girder_idx"] = -1
                p["vy"] = 0.0
    else:
        prev_y = p["y"]
        p["vy"] += GRAVITY
        if p["vy"] > MAX_FALL_SPEED:
            p["vy"] = MAX_FALL_SPEED
        new_y = prev_y + p["vy"]
        if p["vy"] >= 0:
            land_idx = _find_landing_girder(girders, p["x"], prev_y, new_y)
            if land_idx >= 0:
                p["y"] = float(girder_y(girders[land_idx], p["x"]))
                p["vy"] = 0.0
                p["grounded"] = True
                p["girder_idx"] = land_idx
                return
        p["y"] = new_y


def _should_take_ladder(barrel, state):
    rng = state["rng"]
    if rng is not None:
        return rng.randint(0, 3) == 0
    return (barrel["id"] + state["tick"]) % 4 == 0


def _step_barrels(state):
    girders = state["stage"]["girders"]
    ladders = state["stage"]["ladders"]
    drums = state["stage"]["drums"]
    spd = _barrel_speed(state["stage_num"])
    kept = []

    for b in state["barrels"]:
        b["roll_frame"] = (b["roll_frame"] + 1) % 8
        mode = b["mode"]

        if mode == "roll":
            prev_x = b["x"]
            b["x"] += b["dir"] * spd
            g_idx = b["girder_idx"]
            g = girders[g_idx]

            # Check deterministic ladder drop
            took_lad = False
            for l_idx in range(len(ladders)):
                lad = ladders[l_idx]
                if lad["g_top"] == g_idx:
                    lx = lad["x"]
                    if (prev_x <= lx <= b["x"]) or (b["x"] <= lx <= prev_x):
                        if _should_take_ladder(b, state):
                            b["x"] = float(lx)
                            b["mode"] = "ladder"
                            b["ladder_idx"] = l_idx
                            took_lad = True
                            break
            if took_lad:
                kept.append(b)
                continue

            if _girder_covers_x(g, b["x"], tol=0):
                b["y"] = float(girder_y(g, b["x"]))
            else:
                b["mode"] = "fall"
                b["vy"] = 0.5
                b["girder_idx"] = -1

        elif mode == "ladder":
            lad = ladders[b["ladder_idx"]]
            b["y"] += spd * 1.15
            if b["y"] >= lad["y_bot"]:
                b["y"] = float(lad["y_bot"])
                b["mode"] = "roll"
                b["girder_idx"] = lad["g_bot"]
                b["ladder_idx"] = -1
                b["dir"] = _slope_dir(girders[b["girder_idx"]], -b["dir"])

        else:
            prev_y = b["y"]
            b["vy"] += GRAVITY * 0.85
            if b["vy"] > MAX_FALL_SPEED:
                b["vy"] = MAX_FALL_SPEED
            new_y = prev_y + b["vy"]
            land_idx = _find_landing_girder(girders, b["x"], prev_y, new_y)
            if land_idx >= 0:
                b["y"] = float(girder_y(girders[land_idx], b["x"]))
                b["vy"] = 0.0
                b["mode"] = "roll"
                b["girder_idx"] = land_idx
                b["dir"] = _slope_dir(girders[land_idx], -b["dir"])
            else:
                b["y"] = new_y

        # Despawn at oil drums or off bottom/sides
        hit_drum = False
        if b["girder_idx"] == 0:
            for d in drums:
                if abs(b["x"] - d["x"]) <= 8:
                    hit_drum = True
                    break
        if hit_drum or b["y"] > PLAY_BOTTOM + 10 or b["x"] < -8 or b["x"] > SCREEN_W + 8:
            continue
        kept.append(b)

    state["barrels"] = kept


def _boxes_overlap(ax0, ay0, ax1, ay1, bx0, by0, bx1, by1):
    return ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0


def _hammer_hitbox(p):
    """Return active hammer swing box (x0, y0, x1, y1), or None if hammer inactive."""
    if p["hammer_timer"] <= 0:
        return None
    swing_up = (p["hammer_timer"] // 4) % 2 == 0
    px = p["x"]
    py = p["y"]
    if swing_up:
        return (px - 6, py - 21, px + 6, py - 8)
    if p["facing"] >= 0:
        return (px + 2, py - 14, px + 16, py)
    return (px - 16, py - 14, px - 2, py)


def _check_hammers_and_collisions(state):
    p = state["player"]
    px = p["x"]
    py = p["y"]
    px0, py0, px1, py1 = px - 4, py - 11, px + 4, py

    # Hammer pickup
    for h in state["stage"]["hammers"]:
        if h["active"]:
            if _boxes_overlap(px0, py0, px1, py1, h["x"] - 5, h["y"] - 5, h["x"] + 5, h["y"] + 5):
                h["active"] = False
                p["hammer_timer"] = HAMMER_DURATION
                if p["on_ladder"]:
                    p["on_ladder"] = False

    hbox = _hammer_hitbox(p)
    remaining_barrels = []
    player_hit = False

    for b in state["barrels"]:
        bx = b["x"]
        by = b["y"]
        bx0, by0, bx1, by1 = bx - 4, by - 9, bx + 4, by

        # Smash barrel if hammer active and barrel overlaps hammer OR player+hammer reach
        if hbox is not None:
            smashed = _boxes_overlap(hbox[0], hbox[1], hbox[2], hbox[3], bx0 - 2, by0 - 2, bx1 + 2, by1 + 2)
            if not smashed:
                smashed = _boxes_overlap(px0 - 3, py0 - 3, px1 + 3, py1, bx0, by0, bx1, by1)
            if smashed:
                _add_score(state, SMASH_SCORE)
                state["barrels_smashed"] += 1
                _set_popup(state, "+300", bx, by)
                continue

        # Barrel-jump scoring when airborne above a barrel
        if not p["grounded"] and not p["on_ladder"]:
            if not b["jumped"] and abs(px - bx) <= 10 and py <= by and (by - py) <= 32:
                b["jumped"] = True
                _add_score(state, JUMP_SCORE)
                state["jumps_scored"] += 1
                _set_popup(state, "+100", px, py)
        elif b["jumped"] and abs(px - bx) > 18:
            b["jumped"] = False

        if p["invuln_timer"] == 0 and _boxes_overlap(px0, py0, px1, py1, bx0, by0, bx1, by1):
            player_hit = True
        remaining_barrels.append(b)

    state["barrels"] = remaining_barrels

    # Check Donkey Kong collision
    if not player_hit and p["invuln_timer"] == 0:
        kong = state["stage"]["kong"]
        kx0 = kong["x"] - KONG_W // 2 + 2
        ky0 = kong["y"] - KONG_H + 2
        kx1 = kong["x"] + KONG_W // 2 - 2
        ky1 = kong["y"]
        if _boxes_overlap(px0, py0, px1, py1, kx0, ky0, kx1, ky1):
            player_hit = True

    # Fell off bottom of screen
    if p["y"] > PLAY_BOTTOM + 8:
        player_hit = True

    return player_hit


def _check_goal_reached(state):
    p = state["player"]
    stage = state["stage"]
    if p["grounded"] and p["girder_idx"] == stage["goal_girder"]:
        return True
    pauline = stage["pauline"]
    px0, py0, px1, py1 = p["x"] - 5, p["y"] - 12, p["x"] + 5, p["y"]
    gx0, gy0, gx1, gy1 = pauline["x"] - 10, pauline["y"] - 14, pauline["x"] + 10, pauline["y"] + 2
    return _boxes_overlap(px0, py0, px1, py1, gx0, gy0, gx1, gy1)


def step_game(state, key=KEY_NONE, rng=None):
    """Advance Donkey Kong state by one frame and return event dict."""
    if rng is not None:
        state["rng"] = rng
    if state["game_over"] or state["stage_cleared"]:
        return {
            "alive": not state["game_over"],
            "lost_life": False,
            "stage_cleared": state["stage_cleared"],
            "game_over": state["game_over"],
        }

    state["tick"] += 1
    p = state["player"]

    # Timers
    if p["hammer_timer"] > 0:
        p["hammer_timer"] -= 1
    if p["invuln_timer"] > 0:
        p["invuln_timer"] -= 1
    if state["kong_throw_anim"] > 0:
        state["kong_throw_anim"] -= 1
    if state["popup_timer"] > 0:
        state["popup_timer"] -= 1
        if state["popup_timer"] == 0:
            state["popup_text"] = ""

    state["bonus_tick"] += 1
    if state["bonus_tick"] >= BONUS_TICK_FRAMES:
        state["bonus_tick"] = 0
        if state["bonus_points"] > 0:
            state["bonus_points"] -= BONUS_STEP
            if state["bonus_points"] < 0:
                state["bonus_points"] = 0

    if key != KEY_NONE:
        _handle_player_input(state, key)

    _step_player_physics(state)

    # Kong barrel spawn timer
    state["kong_timer"] -= 1
    if state["kong_timer"] <= 0:
        spawn_barrel(state)
        state["kong_timer"] = _barrel_interval(state["stage_num"])

    _step_barrels(state)

    if _check_goal_reached(state):
        _add_score(state, STAGE_CLEAR_BONUS + state["bonus_points"])
        state["stage_cleared"] = True
        return {
            "alive": True,
            "lost_life": False,
            "stage_cleared": True,
            "game_over": False,
        }

    lost_life = _check_hammers_and_collisions(state)
    if lost_life:
        state["lives"] -= 1
        if state["lives"] <= 0:
            state["lives"] = 0
            state["game_over"] = True
        else:
            _reset_after_hit(state)
        return {
            "alive": not state["game_over"],
            "lost_life": True,
            "stage_cleared": False,
            "game_over": state["game_over"],
        }

    return {
        "alive": True,
        "lost_life": False,
        "stage_cleared": False,
        "game_over": False,
    }


def _clip_rect(rx, ry, rw, rh, bx, by, bw, bh):
    """Return clipped (x, y, w, h) inside [bx, bx+bw) x [by, by+bh), or None."""
    x0 = rx if rx > bx else bx
    y0 = ry if ry > by else by
    x1 = rx + rw
    bx1 = bx + bw
    if x1 > bx1:
        x1 = bx1
    y1 = ry + rh
    by1 = by + bh
    if y1 > by1:
        y1 = by1
    if x0 >= x1 or y0 >= y1:
        return None
    return (x0, y0, x1 - x0, y1 - y0)


def _fill_clipped(x, y, w, h, color, clip):
    c = _clip_rect(x, y, w, h, clip[0], clip[1], clip[2], clip[3])
    if c is not None:
        fill_rect(c[0], c[1], c[2], c[3], color)


def _draw_girder_clipped(g, clip):
    cx, cy, cw, ch = clip
    gx0 = g["x0"] if g["x0"] > cx else cx
    gx1 = g["x1"] if g["x1"] < cx + cw - 1 else cx + cw - 1
    if gx0 > gx1:
        return
    # Batch adjacent columns that share the same integer Y for fast rendering
    run_x = gx0
    run_y = girder_y(g, gx0)
    for x in range(gx0 + 1, gx1 + 2):
        cur_y = girder_y(g, x) if x <= gx1 else -9999
        if cur_y != run_y:
            span = x - run_x
            _fill_clipped(run_x, run_y, span, 1, GIRDER_TOP_COLOR, clip)
            _fill_clipped(run_x, run_y + 1, span, 3, GIRDER_MID_COLOR, clip)
            _fill_clipped(run_x, run_y + 4, span, 1, GIRDER_TOP_COLOR, clip)
            # Truss rivets along the span
            tx = run_x + ((6 - (run_x % 6)) % 6)
            while tx < x:
                _fill_clipped(tx, run_y + 2, 2, 1, GIRDER_TRUSS_COLOR, clip)
                tx += 6
            run_x = x
            run_y = cur_y


def _draw_ladder_clipped(lad, clip):
    lx = lad["x"]
    y_top = lad["y_top"]
    y_bot = lad["y_bot"]
    h = y_bot - y_top + 1
    if h <= 0:
        return
    _fill_clipped(lx - 4, y_top, 1, h, LADDER_COLOR, clip)
    _fill_clipped(lx + 4, y_top, 1, h, LADDER_COLOR, clip)
    ry = y_top + 3
    while ry < y_bot:
        _fill_clipped(lx - 3, ry, 7, 1, LADDER_COLOR, clip)
        ry += 5


def _draw_drum_clipped(drum, clip):
    dx = drum["x"]
    dy = drum["y"]
    _fill_clipped(dx - 5, dy - 10, 10, 10, DRUM_COLOR, clip)
    _fill_clipped(dx - 5, dy - 8, 10, 1, DRUM_BAND_COLOR, clip)
    _fill_clipped(dx - 5, dy - 3, 10, 1, DRUM_BAND_COLOR, clip)
    _fill_clipped(dx - 3, dy - 13, 6, 3, FLAME_COLOR, clip)
    _fill_clipped(dx - 1, dy - 15, 2, 2, YELLOW, clip)


def _draw_pauline_clipped(pauline, clip):
    px = pauline["x"]
    py = pauline["y"]
    _fill_clipped(px - 3, py - 13, 6, 3, PAULINE_HAIR, clip)
    _fill_clipped(px - 2, py - 10, 4, 3, PLAYER_SKIN, clip)
    _fill_clipped(px - 4, py - 7, 8, 5, PAULINE_DRESS, clip)
    _fill_clipped(px - 2, py - 2, 1, 2, PLAYER_SKIN, clip)
    _fill_clipped(px + 1, py - 2, 1, 2, PLAYER_SKIN, clip)


def _draw_playfield_rect(state, rx, ry, rw, rh):
    """Redraw background, girders, ladders, drums, and Pauline inside clipped rect."""
    clip = _clip_rect(rx, ry, rw, rh, PLAY_X, PLAY_Y, PLAY_W, PLAY_H)
    if clip is None:
        return
    cx0, cy0, cw, ch = clip
    cx1 = cx0 + cw
    cy1 = cy0 + ch
    fill_rect(cx0, cy0, cw, ch, PLAYFIELD_BG)
    stage = state["stage"]
    for lad in stage["ladders"]:
        if lad["x"] + 5 >= cx0 and lad["x"] - 5 < cx1:
            if lad["y_bot"] >= cy0 and lad["y_top"] < cy1:
                _draw_ladder_clipped(lad, clip)
    for g in stage["girders"]:
        if g["x1"] >= cx0 and g["x0"] < cx1:
            gy_min = g["y0"] if g["y0"] < g["y1"] else g["y1"]
            gy_max = g["y1"] if g["y1"] > g["y0"] else g["y0"]
            if gy_max + 5 >= cy0 and gy_min < cy1:
                _draw_girder_clipped(g, clip)
    for d in stage["drums"]:
        if d["x"] + 6 >= cx0 and d["x"] - 6 < cx1 and d["y"] >= cy0 and d["y"] - 16 < cy1:
            _draw_drum_clipped(d, clip)
    pl = stage["pauline"]
    if pl["x"] + 5 >= cx0 and pl["x"] - 5 < cx1 and pl["y"] >= cy0 and pl["y"] - 14 < cy1:
        _draw_pauline_clipped(pl, clip)


def _draw_kong(state):
    kong = state["stage"]["kong"]
    kx = kong["x"]
    ky = kong["y"]
    throwing = state["kong_throw_anim"] > 0
    # Torso & legs
    fill_rect(kx - 9, ky - 15, 18, 11, KONG_FUR)
    fill_rect(kx - 6, ky - 13, 12, 7, KONG_SKIN)
    fill_rect(kx - 8, ky - 4, 5, 4, KONG_FUR)
    fill_rect(kx + 3, ky - 4, 5, 4, KONG_FUR)
    # Head & eyes
    fill_rect(kx - 6, ky - 22, 12, 7, KONG_FUR)
    fill_rect(kx - 4, ky - 19, 8, 4, KONG_SKIN)
    fill_rect(kx - 3, ky - 20, 2, 2, WHITE)
    fill_rect(kx + 1, ky - 20, 2, 2, WHITE)
    fill_rect(kx - 2, ky - 20, 1, 1, BLACK)
    fill_rect(kx + 2, ky - 20, 1, 1, BLACK)
    # Tie
    fill_rect(kx - 1, ky - 14, 2, 5, RED)
    # Arms
    if throwing:
        fill_rect(kx - 12, ky - 21, 3, 9, KONG_FUR)
        fill_rect(kx + 9, ky - 21, 3, 9, KONG_FUR)
    else:
        fill_rect(kx - 12, ky - 14, 3, 9, KONG_FUR)
        fill_rect(kx + 9, ky - 14, 3, 9, KONG_FUR)


def _draw_hammer_pickup(h):
    if not h["active"]:
        return
    hx = h["x"]
    hy = h["y"]
    fill_rect(hx - 4, hy - 5, 8, 4, HAMMER_HEAD)
    fill_rect(hx - 1, hy - 1, 2, 6, HAMMER_HANDLE)


def _draw_barrel(b):
    bx = int(round(b["x"]))
    by = int(round(b["y"]))
    fill_rect(bx - 4, by - 9, 8, 9, BARREL_WOOD)
    fill_rect(bx - 3, by - 10, 6, 1, BARREL_WOOD)
    fill_rect(bx - 4, by - 7, 8, 1, BARREL_HOOP)
    fill_rect(bx - 4, by - 3, 8, 1, BARREL_HOOP)
    if (b["roll_frame"] // 2) % 2 == 0:
        fill_rect(bx - 1, by - 6, 2, 3, YELLOW)
    else:
        fill_rect(bx + 1, by - 6, 2, 3, ORANGE)


def _draw_player(p):
    if p["invuln_timer"] > 0 and (p["invuln_timer"] // 3) % 2 == 1:
        return
    px = int(round(p["x"]))
    py = int(round(p["y"]))
    # Cap & head
    fill_rect(px - 3, py - 12, 6, 2, PLAYER_RED)
    fill_rect(px - 2, py - 10, 5, 3, PLAYER_SKIN)
    # Torso & overalls
    fill_rect(px - 3, py - 7, 6, 4, PLAYER_BLUE)
    fill_rect(px - 2, py - 6, 4, 3, PLAYER_RED)
    # Legs (2-frame stride)
    stride = 1 if (p["walk_frame"] // 2) % 2 == 0 else 0
    fill_rect(px - 3, py - 3, 2, 3, PLAYER_BLUE)
    fill_rect(px + 1 + stride - 1, py - 3, 2, 3, PLAYER_BLUE)
    # Active hammer
    if p["hammer_timer"] > 0:
        swing_up = (p["hammer_timer"] // 4) % 2 == 0
        if swing_up:
            fill_rect(px - 1, py - 16, 2, 5, HAMMER_HANDLE)
            fill_rect(px - 4, py - 20, 8, 4, HAMMER_HEAD)
        elif p["facing"] >= 0:
            fill_rect(px + 3, py - 8, 6, 2, HAMMER_HANDLE)
            fill_rect(px + 9, py - 11, 5, 7, HAMMER_HEAD)
        else:
            fill_rect(px - 9, py - 8, 6, 2, HAMMER_HANDLE)
            fill_rect(px - 14, py - 11, 5, 7, HAMMER_HEAD)


def _draw_header_stats(state):
    right_txt = "STG:%d  B:%04d  L:%d  SC:%d" % (
        state["stage_num"],
        state["bonus_points"],
        state["lives"],
        state["score"],
    )
    title = "DONKEY KONG"
    title_end = 6 + text_pixel_width(title, "medium") + 4
    fill_rect(title_end, 0, SCREEN_W - title_end, UI_HEADER_H - 1, UI_HEADER_BG)
    rx = SCREEN_W - text_pixel_width(right_txt, "small") - 6
    if rx < title_end:
        rx = title_end
    draw_string(rx, 5, right_txt, LIGHT_GRAY, "small")


def _snapshot(state):
    p = state["player"]
    barrels_pos = []
    for b in state["barrels"]:
        barrels_pos.append((int(round(b["x"])), int(round(b["y"]))))
    hammers_active = []
    for h in state["stage"]["hammers"]:
        hammers_active.append((h["x"], h["y"], h["active"]))
    return {
        "px": int(round(p["x"])),
        "py": int(round(p["y"])),
        "hammer_on": p["hammer_timer"] > 0,
        "invuln_on": p["invuln_timer"] > 0,
        "walk_frame": p["walk_frame"],
        "barrels": barrels_pos,
        "hammers": hammers_active,
        "kong_anim": state["kong_throw_anim"] > 0,
        "popup": (state["popup_text"], state["popup_x"], state["popup_y"], state["popup_timer"] > 0),
        "score": state["score"],
        "lives": state["lives"],
        "bonus": state["bonus_points"],
        "stage_num": state["stage_num"],
    }


def draw_full_scene(state):
    """Draw static stage, HUD, and all active sprites once."""
    clear_screen(BG_COLOR)
    draw_header("DONKEY KONG")
    _draw_header_stats(state)
    draw_status_bar("L/R:Run U/D:Climb OK:Jump BACK:Pause")
    _draw_playfield_rect(state, PLAY_X, PLAY_Y, PLAY_W, PLAY_H)
    for h in state["stage"]["hammers"]:
        _draw_hammer_pickup(h)
    _draw_kong(state)
    for b in state["barrels"]:
        _draw_barrel(b)
    _draw_player(state["player"])
    show_screen()
    return _snapshot(state)


def render_frame(state, prev):
    """Incrementally erase only moved sprite boxes, redraw sprites, and flip screen."""
    p = state["player"]
    cur_px = int(round(p["x"]))
    cur_py = int(round(p["y"]))
    cur_hammer = p["hammer_timer"] > 0
    cur_invuln = p["invuln_timer"] > 0
    player_dirty = (
        cur_px != prev["px"]
        or cur_py != prev["py"]
        or cur_hammer
        or prev.get("hammer_on", False)
        or cur_invuln
        or prev.get("invuln_on", False)
        or p["walk_frame"] != prev.get("walk_frame", -1)
    )

    erased = []
    if player_dirty:
        if prev.get("hammer_on", False):
            ex, ey, ew, eh = prev["px"] - 15, prev["py"] - 21, 30, 23
        else:
            ex, ey, ew, eh = prev["px"] - 4, prev["py"] - 13, 9, 14
        _draw_playfield_rect(state, ex, ey, ew, eh)
        erased.append((ex, ey, ex + ew, ey + eh))

    for bx, by in prev["barrels"]:
        ex, ey, ew, eh = bx - 5, by - 11, 10, 12
        _draw_playfield_rect(state, ex, ey, ew, eh)
        erased.append((ex, ey, ex + ew, ey + eh))

    hammers = state["stage"]["hammers"]
    for idx in range(len(hammers)):
        if prev["hammers"][idx][2] and not hammers[idx]["active"]:
            hx = hammers[idx]["x"]
            hy = hammers[idx]["y"]
            _draw_playfield_rect(state, hx - 5, hy - 6, 10, 12)
            erased.append((hx - 5, hy - 6, hx + 5, hy + 6))

    pop_txt, pop_x, pop_y, pop_was_on = prev["popup"]
    if pop_was_on:
        pw = len(pop_txt) * 6 + 2
        _draw_playfield_rect(state, pop_x, pop_y, pw, 10)
        erased.append((pop_x, pop_y, pop_x + pw, pop_y + 10))

    kong = state["stage"]["kong"]
    kx = kong["x"]
    ky = kong["y"]
    kong_dirty = prev["kong_anim"] != (state["kong_throw_anim"] > 0)
    if kong_dirty:
        _draw_playfield_rect(state, kx - 13, ky - 23, 26, 24)
    else:
        for e in erased:
            if _boxes_overlap(e[0], e[1], e[2], e[3], kx - 13, ky - 23, kx + 13, ky + 1):
                kong_dirty = True
                break

    for h in hammers:
        if h["active"]:
            hx = h["x"]
            hy = h["y"]
            for e in erased:
                if _boxes_overlap(e[0], e[1], e[2], e[3], hx - 5, hy - 6, hx + 5, hy + 6):
                    _draw_hammer_pickup(h)
                    break
    if kong_dirty:
        _draw_kong(state)
    for b in state["barrels"]:
        _draw_barrel(b)
    if player_dirty:
        _draw_player(p)
    else:
        for e in erased:
            if _boxes_overlap(e[0], e[1], e[2], e[3], cur_px - 5, cur_py - 13, cur_px + 5, cur_py + 1):
                _draw_player(p)
                break

    if state["popup_timer"] > 0 and state["popup_text"]:
        draw_string(state["popup_x"], state["popup_y"], state["popup_text"], YELLOW, "small")

    if (
        state["score"] != prev["score"]
        or state["lives"] != prev["lives"]
        or state["bonus_points"] != prev["bonus"]
        or state["stage_num"] != prev["stage_num"]
    ):
        _draw_header_stats(state)

    show_screen()
    return _snapshot(state)


def _pause_menu():
    draw_popup("PAUSED", ["OK: Resume", "BACK: Exit"])
    show_screen()
    while True:
        k = wait_key()
        if is_confirm_key(k):
            return True
        if is_back_key(k):
            return False


def main():
    while True:
        state = new_game()
        prev = draw_full_scene(state)
        last_tick = ticks_ms()
        pending_key = KEY_NONE

        while not state["game_over"]:
            k = get_key()
            if k != KEY_NONE and is_back_key(k):
                if not _pause_menu():
                    return
                prev = draw_full_scene(state)
                last_tick = ticks_ms()
                pending_key = KEY_NONE
                continue
            if k != KEY_NONE:
                if k == KEY_OK or pending_key == KEY_NONE:
                    pending_key = k

            now = ticks_ms()
            step_now = ticks_diff(now, last_tick) >= FRAME_MS or (is_headless() and pending_key != KEY_NONE)
            if step_now:
                last_tick = now
                step_k = pending_key
                pending_key = KEY_NONE
                if step_k == KEY_NONE:
                    held = get_held_key()
                    if held in (KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN):
                        step_k = held
                ev = step_game(state, step_k)
                if ev["stage_cleared"]:
                    draw_popup(
                        "STAGE %d CLEAR!" % state["stage_num"],
                        ["Score: %d" % state["score"], "Next: %s" % STAGE_NAMES[state["stage_num"] % 2]],
                    )
                    show_screen()
                    wait_key(timeout_ms=900)
                    advance_stage(state)
                    prev = draw_full_scene(state)
                    last_tick = ticks_ms()
                    pending_key = KEY_NONE
                    continue
                if ev["lost_life"] and not ev["game_over"]:
                    _draw_playfield_rect(state, PLAY_X, PLAY_Y, PLAY_W, PLAY_H)
                    _draw_kong(state)
                    for h in state["stage"]["hammers"]:
                        _draw_hammer_pickup(h)
                    _draw_player(state["player"])
                    _draw_header_stats(state)
                    show_screen()
                    prev = _snapshot(state)
                    last_tick = ticks_ms()
                    pending_key = KEY_NONE
                    continue
                prev = render_frame(state, prev)
            else:
                sleep_ms(6)

        retry = show_game_over(
            "GAME OVER",
            "Score: %d  Stage: %d" % (state["score"], state["stage_num"]),
        )
        if not retry:
            return


if __name__ == "__main__":
    main()
