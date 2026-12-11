# games/space_invaders/main.py — Space Invaders for Casio fx-CG100 MicroPython

from shared.display import (
    SCREEN_W,
    WHITE,
    RED,
    GREEN,
    YELLOW,
    CYAN,
    MAGENTA,
    ORANGE,
    DARK_GRAY,
    LIGHT_GRAY,
    BG_COLOR,
    fill_rect,
    draw_rect,
    draw_hline,
    draw_string,
    clear_screen,
    show_screen,
)
from shared.input import (
    KEY_NONE,
    KEY_UP,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_OK,
    KEY_EXE,
    is_back_key,
    get_key,
    wait_key,
    sleep_ms,
    ticks_ms,
    ticks_diff,
)
from shared.ui import (
    UI_HEADER_BG,
    draw_status_bar,
    draw_popup,
    show_game_over,
)

# Display & playfield geometry (384x216)
HUD_H = 20
PLAY_X = 8
PLAY_Y = 21
PLAY_W = 368
PLAY_H = 175
PLAY_LEFT = PLAY_X
PLAY_RIGHT = PLAY_X + PLAY_W
PLAY_TOP = PLAY_Y
PLAY_BOTTOM = PLAY_Y + PLAY_H
GROUND_Y = 193

PLAYFIELD_BG = (8, 10, 18)
BORDER_COLOR = (60, 100, 165)
SHIELD_COLOR = (50, 215, 85)
PLAYER_COLOR = (80, 240, 120)
PLAYER_TRIM = (180, 255, 200)
LASER_COLOR = (245, 255, 255)
BOMB_COLOR = (255, 90, 60)
UFO_COLOR = RED
UFO_LIGHT = YELLOW

# Alien formation parameters (5 rows x 10 columns)
ALIEN_ROWS = 5
ALIEN_COLS = 10
ALIEN_COUNT = ALIEN_ROWS * ALIEN_COLS
ALIEN_W = 16
ALIEN_H = 10
ALIEN_X_STRIDE = 24
ALIEN_Y_STRIDE = 13
ALIEN_START_X = PLAY_X + (PLAY_W - ((ALIEN_COLS - 1) * ALIEN_X_STRIDE + ALIEN_W)) // 2
ALIEN_START_Y = 36
MARCH_STEP_X = 4
MARCH_DROP_Y = 8

# Tier definitions by row: (points, color, sprite_key)
ALIEN_TIERS = (
    (30, MAGENTA, "squid"),
    (20, CYAN, "crab"),
    (20, CYAN, "crab"),
    (10, YELLOW, "octopus"),
    (10, YELLOW, "octopus"),
)

# 8x5 bitmasks rendered at 2x2 pixels (16x10)
ALIEN_SPRITES = {
    "squid": (
        (0x18, 0x3C, 0x7E, 0xDB, 0x24),
        (0x18, 0x3C, 0x7E, 0xDB, 0x42),
    ),
    "crab": (
        (0x42, 0x3C, 0x7E, 0xDB, 0xBD),
        (0x42, 0xBD, 0xFF, 0xA5, 0x24),
    ),
    "octopus": (
        (0x3C, 0x7E, 0xDB, 0xFF, 0x5A),
        (0x3C, 0x7E, 0xDB, 0xFF, 0x99),
    ),
}

# Shields (4 destructible bunkers of 7x4 cells of 4x4 px)
SHIELD_COUNT = 4
SHIELD_COLS = 7
SHIELD_ROWS = 4
SHIELD_CELL_W = 4
SHIELD_CELL_H = 4
SHIELD_W = SHIELD_COLS * SHIELD_CELL_W
SHIELD_H = SHIELD_ROWS * SHIELD_CELL_H
SHIELD_Y = 152
SHIELD_TEMPLATE = (
    (0, 1, 1, 1, 1, 1, 0),
    (1, 1, 1, 1, 1, 1, 1),
    (1, 1, 1, 1, 1, 1, 1),
    (1, 1, 0, 0, 0, 1, 1),
)

# Player cannon
PLAYER_W = 18
PLAYER_H = 10
PLAYER_Y = 180
PLAYER_MIN_X = PLAY_LEFT
PLAYER_MAX_X = PLAY_RIGHT - PLAYER_W
PLAYER_START_X = PLAY_X + (PLAY_W - PLAYER_W) // 2
PLAYER_SPEED = 6
START_LIVES = 3
INVULN_TICKS = 20

# Projectiles & UFO
LASER_W = 2
LASER_H = 6
LASER_SPEED = 7
BOMB_W = 3
BOMB_H = 6
BOMB_SPEED = 3

UFO_Y = 24
UFO_W = 22
UFO_H = 9
UFO_SPEED = 3
UFO_INTERVAL_MS = 14000
UFO_BONUS_TABLE = (50, 100, 150, 100, 300, 50, 150, 100)

TICK_MS = 35
MIN_MARCH_MS = 60
BASE_MARCH_MS = 520


def is_fire_key(keycode):
    """Return True if keycode fires the player laser."""
    return keycode == KEY_OK or keycode == KEY_EXE or keycode == KEY_UP


def march_interval_ms(alive_count, total_count=ALIEN_COUNT, wave=1):
    """Compute deterministic alien march interval that speeds up as aliens are cleared."""
    if alive_count <= 1:
        return MIN_MARCH_MS
    wave_base = BASE_MARCH_MS - (wave - 1) * 45
    if wave_base < 220:
        wave_base = 220
    denom = total_count - 1 if total_count > 1 else 1
    span = wave_base - MIN_MARCH_MS
    interval = MIN_MARCH_MS + (span * (alive_count - 1)) // denom
    if interval < MIN_MARCH_MS:
        interval = MIN_MARCH_MS
    return interval


def bomb_interval_ms(wave=1):
    """Return deterministic alien bomb firing interval in milliseconds."""
    interval = 1150 - (wave - 1) * 90
    if interval < 450:
        interval = 450
    return interval


def max_bombs_for_wave(wave=1):
    """Return maximum simultaneous alien bombs allowed on screen."""
    cap = 2 + (wave - 1) // 2
    if cap > 4:
        cap = 4
    return cap


def ufo_bonus_points(shot_count):
    """Return deterministic mystery saucer score based on player shot count."""
    idx = shot_count % len(UFO_BONUS_TABLE)
    return UFO_BONUS_TABLE[idx]


def create_aliens(wave=1):
    """Create the 5x10 marching alien formation for the given wave."""
    y_offset = (wave - 1) * 4
    if y_offset > 16:
        y_offset = 16
    start_y = ALIEN_START_Y + y_offset
    aliens = []
    for r in range(ALIEN_ROWS):
        points, color, kind = ALIEN_TIERS[r]
        ay = start_y + r * ALIEN_Y_STRIDE
        for c in range(ALIEN_COLS):
            ax = ALIEN_START_X + c * ALIEN_X_STRIDE
            aliens.append({
                "row": r,
                "col": c,
                "x": ax,
                "y": ay,
                "points": points,
                "color": color,
                "kind": kind,
                "alive": True,
            })
    return aliens


def create_shields():
    """Create 4 destructible bunker shields evenly spaced above the cannon."""
    total_w = SHIELD_COUNT * SHIELD_W
    gap = (PLAY_W - total_w) // (SHIELD_COUNT + 1)
    shields = []
    for idx in range(SHIELD_COUNT):
        sx = PLAY_X + gap + idx * (SHIELD_W + gap)
        cells = []
        for r in range(SHIELD_ROWS):
            row_cells = []
            for c in range(SHIELD_COLS):
                row_cells.append(SHIELD_TEMPLATE[r][c])
            cells.append(row_cells)
        shields.append({
            "x": sx,
            "y": SHIELD_Y,
            "cells": cells,
        })
    return shields


def count_alive_aliens(state):
    """Count how many aliens are currently alive."""
    count = 0
    for alien in state["aliens"]:
        if alien["alive"]:
            count += 1
    return count


def new_game(high_score=0, wave=1):
    """Create and return a fresh Space Invaders game state."""
    return {
        "player_x": PLAYER_START_X,
        "lives": START_LIVES,
        "score": 0,
        "high_score": high_score,
        "wave": wave,
        "aliens": create_aliens(wave),
        "march_dir": 1,
        "anim_frame": 0,
        "march_seq": 0,
        "march_steps": 0,
        "march_elapsed_ms": 0,
        "shields": create_shields(),
        "laser": None,
        "bombs": [],
        "bomb_elapsed_ms": 0,
        "fire_seq": 0,
        "shot_count": 0,
        "ufo": None,
        "ufo_dir": 1,
        "ufo_elapsed_ms": 0,
        "ufo_bonus_text": "",
        "ufo_bonus_x": 0,
        "ufo_bonus_timer": 0,
        "invuln_ticks": 0,
        "game_over": False,
        "reason": None,
    }


def move_player(state, dx):
    """Move player cannon horizontally by dx pixels, clamped inside playfield."""
    if state["game_over"]:
        return state["player_x"]
    nx = state["player_x"] + dx
    if nx < PLAYER_MIN_X:
        nx = PLAYER_MIN_X
    elif nx > PLAYER_MAX_X:
        nx = PLAYER_MAX_X
    state["player_x"] = nx
    return nx


def fire_player_laser(state):
    """Fire one laser bolt from the cannon barrel if none is active."""
    if state["game_over"] or state["laser"] is not None:
        return False
    lx = state["player_x"] + (PLAYER_W - LASER_W) // 2
    ly = PLAYER_Y - LASER_H
    state["laser"] = [lx, ly]
    state["shot_count"] += 1
    return True


def _rects_overlap(ax, ay, aw, ah, bx, by, bw, bh):
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


def _erode_shields_with_rect(shields, rx, ry, rw, rh):
    """Destroy all intact shield cells overlapping the given rectangle; return count hit."""
    hit_count = 0
    for shield in shields:
        sx = shield["x"]
        sy = shield["y"]
        if not _rects_overlap(rx, ry, rw, rh, sx, sy, SHIELD_W, SHIELD_H):
            continue
        cells = shield["cells"]
        for r in range(SHIELD_ROWS):
            cy = sy + r * SHIELD_CELL_H
            if cy >= ry + rh or cy + SHIELD_CELL_H <= ry:
                continue
            row = cells[r]
            for c in range(SHIELD_COLS):
                if row[c] == 0:
                    continue
                cx = sx + c * SHIELD_CELL_W
                if _rects_overlap(rx, ry, rw, rh, cx, cy, SHIELD_CELL_W, SHIELD_CELL_H):
                    row[c] = 0
                    hit_count += 1
    return hit_count


def step_aliens(state):
    """Advance the alien formation one step, handling wall bounce, drop, and invasion."""
    if state["game_over"]:
        return {"moved": False, "dropped": False, "invaded": False}

    min_x = PLAY_RIGHT
    max_x = PLAY_LEFT
    any_alive = False
    for alien in state["aliens"]:
        if alien["alive"]:
            any_alive = True
            ax = alien["x"]
            if ax < min_x:
                min_x = ax
            if ax + ALIEN_W > max_x:
                max_x = ax + ALIEN_W

    if not any_alive:
        return {"moved": False, "dropped": False, "invaded": False}

    direction = state["march_dir"]
    hit_edge = (direction > 0 and max_x + MARCH_STEP_X > PLAY_RIGHT) or (
        direction < 0 and min_x - MARCH_STEP_X < PLAY_LEFT
    )

    dropped = False
    invaded = False
    if hit_edge:
        state["march_dir"] = -direction
        dropped = True
        for alien in state["aliens"]:
            if alien["alive"]:
                alien["y"] += MARCH_DROP_Y
    else:
        dx = direction * MARCH_STEP_X
        for alien in state["aliens"]:
            if alien["alive"]:
                alien["x"] += dx

    state["anim_frame"] ^= 1
    state["march_seq"] += 1
    state["march_steps"] += 1

    for alien in state["aliens"]:
        if not alien["alive"]:
            continue
        _erode_shields_with_rect(state["shields"], alien["x"], alien["y"], ALIEN_W, ALIEN_H)
        if alien["y"] + ALIEN_H >= PLAYER_Y:
            invaded = True

    if invaded:
        state["game_over"] = True
        state["reason"] = "invaded"

    return {"moved": True, "dropped": dropped, "invaded": invaded}


def _bottom_shooters(state):
    """Return the bottom-most alive alien in each column."""
    by_col = {}
    for alien in state["aliens"]:
        if not alien["alive"]:
            continue
        col = alien["col"]
        if col not in by_col or alien["row"] > by_col[col]["row"]:
            by_col[col] = alien
    cols = sorted(by_col.keys())
    shooters = []
    for c in cols:
        shooters.append(by_col[c])
    return shooters


def spawn_alien_bomb(state):
    """Deterministically fire a bomb from a bottom-most alive alien."""
    if state["game_over"]:
        return False
    if len(state["bombs"]) >= max_bombs_for_wave(state["wave"]):
        return False
    shooters = _bottom_shooters(state)
    if not shooters:
        return False
    idx = (state["fire_seq"] * 3 + state["march_steps"]) % len(shooters)
    state["fire_seq"] += 1
    shooter = shooters[idx]
    bx = shooter["x"] + (ALIEN_W - BOMB_W) // 2
    by = shooter["y"] + ALIEN_H
    state["bombs"].append([bx, by])
    return True


def spawn_ufo(state):
    """Spawn a mystery bonus saucer at the top lane if none is active."""
    if state["game_over"] or state["ufo"] is not None:
        return False
    direction = state["ufo_dir"]
    state["ufo_dir"] = -direction
    start_x = PLAY_LEFT if direction > 0 else PLAY_RIGHT - UFO_W
    state["ufo"] = {"x": start_x, "y": UFO_Y, "dir": direction}
    return True


def advance_wave(state):
    """Progress to the next wave with fresh shields and a slightly lower formation."""
    state["wave"] += 1
    state["aliens"] = create_aliens(state["wave"])
    state["shields"] = create_shields()
    state["march_dir"] = 1
    state["anim_frame"] = 0
    state["march_seq"] += 1
    state["march_steps"] = 0
    state["march_elapsed_ms"] = 0
    state["laser"] = None
    state["bombs"] = []
    state["bomb_elapsed_ms"] = 0
    state["ufo"] = None
    state["ufo_elapsed_ms"] = 0


def _add_score(state, pts):
    state["score"] += pts
    if state["score"] > state["high_score"]:
        state["high_score"] = state["score"]


def step_projectiles(state):
    """Move laser, bombs, and UFO; resolve collisions, scoring, wave clear, and player hits."""
    result = {
        "hit_alien": False,
        "hit_ufo": False,
        "hit_shield": False,
        "hit_player": False,
        "wave_cleared": False,
    }
    if state["game_over"]:
        return result

    # 1. Move UFO
    ufo = state["ufo"]
    if ufo is not None:
        ufo["x"] += ufo["dir"] * UFO_SPEED
        if ufo["x"] + UFO_W < PLAY_LEFT or ufo["x"] > PLAY_RIGHT:
            state["ufo"] = None

    # 2. Move player laser
    laser = state["laser"]
    if laser is not None:
        laser[1] -= LASER_SPEED
        lx, ly = laser[0], laser[1]
        if ly < PLAY_TOP:
            state["laser"] = None
        else:
            # Laser vs shield
            if _erode_shields_with_rect(state["shields"], lx, ly, LASER_W, LASER_H) > 0:
                state["laser"] = None
                result["hit_shield"] = True
            # Laser vs UFO
            elif state["ufo"] is not None and _rects_overlap(
                lx, ly, LASER_W, LASER_H, state["ufo"]["x"], state["ufo"]["y"], UFO_W, UFO_H
            ):
                bonus = ufo_bonus_points(state["shot_count"])
                _add_score(state, bonus)
                state["ufo_bonus_text"] = "+" + str(bonus)
                state["ufo_bonus_x"] = state["ufo"]["x"]
                state["ufo_bonus_timer"] = 20
                state["ufo"] = None
                state["laser"] = None
                result["hit_ufo"] = True
            else:
                # Laser vs alien bomb
                new_bombs = []
                intercepted = False
                for b in state["bombs"]:
                    if not intercepted and _rects_overlap(
                        lx, ly, LASER_W, LASER_H, b[0], b[1], BOMB_W, BOMB_H
                    ):
                        intercepted = True
                    else:
                        new_bombs.append(b)
                if intercepted:
                    state["bombs"] = new_bombs
                    state["laser"] = None
                else:
                    # Laser vs aliens
                    for alien in state["aliens"]:
                        if alien["alive"] and _rects_overlap(
                            lx, ly, LASER_W, LASER_H, alien["x"], alien["y"], ALIEN_W, ALIEN_H
                        ):
                            alien["alive"] = False
                            _add_score(state, alien["points"])
                            state["laser"] = None
                            result["hit_alien"] = True
                            if count_alive_aliens(state) == 0:
                                advance_wave(state)
                                result["wave_cleared"] = True
                            break

    # 3. Move alien bombs
    surviving_bombs = []
    px = state["player_x"]
    for bomb in state["bombs"]:
        bomb[1] += BOMB_SPEED
        bx, by = bomb[0], bomb[1]
        if by + BOMB_H >= GROUND_Y:
            continue
        if _erode_shields_with_rect(state["shields"], bx, by, BOMB_W, BOMB_H) > 0:
            result["hit_shield"] = True
            continue
        if _rects_overlap(bx, by, BOMB_W, BOMB_H, px, PLAYER_Y, PLAYER_W, PLAYER_H):
            if state["invuln_ticks"] == 0:
                state["lives"] -= 1
                result["hit_player"] = True
                if state["lives"] <= 0:
                    state["lives"] = 0
                    state["game_over"] = True
                    state["reason"] = "destroyed"
                else:
                    state["invuln_ticks"] = INVULN_TICKS
                    state["laser"] = None
                    surviving_bombs = []
                break
            continue
        surviving_bombs.append(bomb)

    if not result["hit_player"] and not result["wave_cleared"]:
        state["bombs"] = surviving_bombs
    elif result["hit_player"]:
        state["bombs"] = []

    return result


def step_tick(state, dt_ms=TICK_MS):
    """Advance one simulation tick (projectiles, alien march timer, bomb/UFO timers)."""
    if state["game_over"]:
        return {"game_over": True, "wave_cleared": False}

    if state["invuln_ticks"] > 0:
        state["invuln_ticks"] -= 1
    if state["ufo_bonus_timer"] > 0:
        state["ufo_bonus_timer"] -= 1

    proj = step_projectiles(state)
    if state["game_over"]:
        return {"game_over": True, "wave_cleared": proj["wave_cleared"]}

    if not proj["wave_cleared"]:
        alive = count_alive_aliens(state)
        state["march_elapsed_ms"] += dt_ms
        interval = march_interval_ms(alive, ALIEN_COUNT, state["wave"])
        if state["march_elapsed_ms"] >= interval:
            state["march_elapsed_ms"] -= interval
            step_aliens(state)

        if not state["game_over"]:
            state["bomb_elapsed_ms"] += dt_ms
            b_int = bomb_interval_ms(state["wave"])
            if state["bomb_elapsed_ms"] >= b_int:
                state["bomb_elapsed_ms"] -= b_int
                spawn_alien_bomb(state)

            if state["ufo"] is None:
                state["ufo_elapsed_ms"] += dt_ms
                if state["ufo_elapsed_ms"] >= UFO_INTERVAL_MS:
                    state["ufo_elapsed_ms"] -= UFO_INTERVAL_MS
                    spawn_ufo(state)

    return {"game_over": state["game_over"], "wave_cleared": proj["wave_cleared"]}


# ---------------------------------------------------------------------------
# Flicker-free incremental renderer
# ---------------------------------------------------------------------------

def _draw_sprite_8x5(x, y, rows_mask, color):
    for r in range(5):
        mask = rows_mask[r]
        py = y + r * 2
        c = 0
        while c < 8:
            if (mask >> (7 - c)) & 1:
                run = 1
                while c + run < 8 and ((mask >> (7 - (c + run))) & 1):
                    run += 1
                fill_rect(x + c * 2, py, run * 2, 2, color)
                c += run
            else:
                c += 1


def _draw_alien(alien, anim_frame):
    sprite = ALIEN_SPRITES[alien["kind"]][anim_frame]
    _draw_sprite_8x5(alien["x"], alien["y"], sprite, alien["color"])


def _erase_rect(x, y, w, h):
    fill_rect(x, y, w, h, PLAYFIELD_BG)


def _draw_player(x, visible=True):
    if not visible:
        _erase_rect(x, PLAYER_Y, PLAYER_W, PLAYER_H)
        return
    fill_rect(x + 8, PLAYER_Y, 2, 3, PLAYER_COLOR)
    fill_rect(x + 5, PLAYER_Y + 3, 8, 2, PLAYER_COLOR)
    fill_rect(x, PLAYER_Y + 5, PLAYER_W, 5, PLAYER_COLOR)
    fill_rect(x + 2, PLAYER_Y + 7, PLAYER_W - 4, 1, PLAYER_TRIM)


def _draw_ufo(x, y):
    fill_rect(x + 6, y, 10, 2, UFO_COLOR)
    fill_rect(x + 2, y + 2, 18, 4, UFO_COLOR)
    fill_rect(x, y + 4, UFO_W, 2, UFO_COLOR)
    fill_rect(x + 5, y + 3, 2, 2, UFO_LIGHT)
    fill_rect(x + 10, y + 3, 2, 2, UFO_LIGHT)
    fill_rect(x + 15, y + 3, 2, 2, UFO_LIGHT)
    fill_rect(x + 4, y + 6, 3, 2, ORANGE)
    fill_rect(x + 15, y + 6, 3, 2, ORANGE)


def _draw_shield_cell(shield, r, c, alive):
    cx = shield["x"] + c * SHIELD_CELL_W
    cy = shield["y"] + r * SHIELD_CELL_H
    color = SHIELD_COLOR if alive else PLAYFIELD_BG
    fill_rect(cx, cy, SHIELD_CELL_W, SHIELD_CELL_H, color)


def _draw_hud_score(score):
    fill_rect(80, 3, 70, 14, UI_HEADER_BG)
    draw_string(82, 5, "SC:%05d" % score, WHITE, "small")


def _draw_hud_high(high_score):
    fill_rect(152, 3, 64, 14, UI_HEADER_BG)
    draw_string(154, 5, "HI:%05d" % high_score, LIGHT_GRAY, "small")


def _draw_hud_wave(wave):
    fill_rect(218, 3, 52, 14, UI_HEADER_BG)
    draw_string(220, 5, "WV:%d" % wave, CYAN, "small")


def _draw_hud_lives(lives):
    fill_rect(274, 3, 106, 14, UI_HEADER_BG)
    draw_string(276, 5, "LV:%d" % lives, GREEN, "small")
    icons = lives if lives <= 4 else 4
    for i in range(icons):
        ix = 308 + i * 16
        fill_rect(ix + 4, 5, 2, 2, PLAYER_COLOR)
        fill_rect(ix, 7, 10, 4, PLAYER_COLOR)


def _copy_shields_snapshot(shields):
    snap = []
    for s in shields:
        rows = []
        for r in range(SHIELD_ROWS):
            rows.append(list(s["cells"][r]))
        snap.append(rows)
    return snap


def _init_rendered(state):
    alien_snap = []
    for a in state["aliens"]:
        alien_snap.append((a["x"], a["y"], a["alive"]))
    return {
        "player_x": state["player_x"],
        "player_vis": True,
        "aliens": alien_snap,
        "anim_frame": state["anim_frame"],
        "march_seq": state["march_seq"],
        "shields": _copy_shields_snapshot(state["shields"]),
        "laser": None,
        "bombs": [],
        "ufo": None,
        "ufo_bonus": "",
        "ufo_bonus_x": 0,
        "score": state["score"],
        "high_score": state["high_score"],
        "wave": state["wave"],
        "lives": state["lives"],
    }


def _draw_playfield_contents(state):
    fill_rect(PLAY_X, PLAY_Y, PLAY_W, PLAY_H, PLAYFIELD_BG)
    draw_hline(PLAY_X, GROUND_Y, PLAY_W, GREEN)
    for shield in state["shields"]:
        for r in range(SHIELD_ROWS):
            for c in range(SHIELD_COLS):
                if shield["cells"][r][c]:
                    _draw_shield_cell(shield, r, c, 1)
    for alien in state["aliens"]:
        if alien["alive"]:
            _draw_alien(alien, state["anim_frame"])
    if state["ufo"] is not None:
        _draw_ufo(state["ufo"]["x"], state["ufo"]["y"])
    _draw_player(state["player_x"], True)
    if state["laser"] is not None:
        fill_rect(state["laser"][0], state["laser"][1], LASER_W, LASER_H, LASER_COLOR)
    for b in state["bombs"]:
        fill_rect(b[0], b[1], BOMB_W, BOMB_H, BOMB_COLOR)


def _draw_initial_board(state):
    clear_screen(BG_COLOR)
    fill_rect(0, 0, SCREEN_W, HUD_H - 1, UI_HEADER_BG)
    draw_hline(0, HUD_H - 1, SCREEN_W, DARK_GRAY)
    draw_string(6, 3, "INVADERS", YELLOW, "medium")
    _draw_hud_score(state["score"])
    _draw_hud_high(state["high_score"])
    _draw_hud_wave(state["wave"])
    _draw_hud_lives(state["lives"])
    draw_rect(PLAY_X - 1, PLAY_Y - 1, PLAY_W + 2, PLAY_H + 2, BORDER_COLOR, 1)
    draw_status_bar("L/R:Move  OK/UP:Fire  BACK:Pause")
    _draw_playfield_contents(state)
    show_screen()
    return _init_rendered(state)


def _draw_frame(state, rendered):
    # 1. Erase old laser & bombs
    old_laser = rendered["laser"]
    if old_laser is not None:
        _erase_rect(old_laser[0], old_laser[1], LASER_W, LASER_H)
    for b in rendered["bombs"]:
        _erase_rect(b[0], b[1], BOMB_W, BOMB_H)

    # 2. Erase old UFO & bonus popup if changed
    old_ufo = rendered["ufo"]
    cur_ufo = state["ufo"]
    if old_ufo is not None:
        if cur_ufo is None or cur_ufo["x"] != old_ufo[0] or cur_ufo["y"] != old_ufo[1]:
            _erase_rect(old_ufo[0], old_ufo[1], UFO_W, UFO_H)
    if rendered["ufo_bonus"] and state["ufo_bonus_timer"] == 0:
        _erase_rect(rendered["ufo_bonus_x"], UFO_Y, 36, 10)
        rendered["ufo_bonus"] = ""

    # 3. Aliens: full march pass only when formation marched/reset; else erase newly killed
    aliens = state["aliens"]
    r_aliens = rendered["aliens"]
    if state["march_seq"] != rendered["march_seq"]:
        for idx in range(len(r_aliens)):
            ox, oy, was_alive = r_aliens[idx]
            if was_alive:
                _erase_rect(ox, oy, ALIEN_W, ALIEN_H)
        for idx in range(len(aliens)):
            a = aliens[idx]
            if a["alive"]:
                _draw_alien(a, state["anim_frame"])
            r_aliens[idx] = (a["x"], a["y"], a["alive"])
        rendered["march_seq"] = state["march_seq"]
        rendered["anim_frame"] = state["anim_frame"]
    else:
        for idx in range(len(aliens)):
            a = aliens[idx]
            ox, oy, was_alive = r_aliens[idx]
            if was_alive and not a["alive"]:
                _erase_rect(ox, oy, ALIEN_W, ALIEN_H)
                r_aliens[idx] = (a["x"], a["y"], False)

    # 4. Changed shield cells
    shields = state["shields"]
    r_shields = rendered["shields"]
    for si in range(SHIELD_COUNT):
        sh = shields[si]
        r_sh = r_shields[si]
        for r in range(SHIELD_ROWS):
            row = sh["cells"][r]
            r_row = r_sh[r]
            for c in range(SHIELD_COLS):
                val = row[c]
                if val != r_row[c]:
                    _draw_shield_cell(sh, r, c, val)
                    r_row[c] = val

    # 5. Draw UFO & bonus label
    if cur_ufo is not None:
        if old_ufo is None or cur_ufo["x"] != old_ufo[0] or cur_ufo["y"] != old_ufo[1]:
            _draw_ufo(cur_ufo["x"], cur_ufo["y"])
        rendered["ufo"] = (cur_ufo["x"], cur_ufo["y"])
    else:
        rendered["ufo"] = None

    if state["ufo_bonus_timer"] > 0 and state["ufo_bonus_text"] and not rendered["ufo_bonus"]:
        bx = state["ufo_bonus_x"]
        if bx + 36 > PLAY_RIGHT:
            bx = PLAY_RIGHT - 36
        draw_string(bx, UFO_Y, state["ufo_bonus_text"], YELLOW, "small")
        rendered["ufo_bonus"] = state["ufo_bonus_text"]
        rendered["ufo_bonus_x"] = bx

    # 6. Player cannon (blink while invulnerable)
    p_vis = (state["invuln_ticks"] == 0) or ((state["invuln_ticks"] // 2) % 2 == 0)
    if state["player_x"] != rendered["player_x"] or p_vis != rendered["player_vis"]:
        if rendered["player_vis"]:
            _erase_rect(rendered["player_x"], PLAYER_Y, PLAYER_W, PLAYER_H)
        if p_vis:
            _draw_player(state["player_x"], True)
        rendered["player_x"] = state["player_x"]
        rendered["player_vis"] = p_vis

    # 7. Active laser & bombs
    if state["laser"] is not None:
        lx, ly = state["laser"][0], state["laser"][1]
        fill_rect(lx, ly, LASER_W, LASER_H, LASER_COLOR)
        rendered["laser"] = (lx, ly)
    else:
        rendered["laser"] = None

    new_r_bombs = []
    for b in state["bombs"]:
        bx, by = b[0], b[1]
        fill_rect(bx, by, BOMB_W, BOMB_H, BOMB_COLOR)
        new_r_bombs.append((bx, by))
    rendered["bombs"] = new_r_bombs

    # 8. Incremental HUD updates
    if state["score"] != rendered["score"]:
        _draw_hud_score(state["score"])
        rendered["score"] = state["score"]
    if state["high_score"] != rendered["high_score"]:
        _draw_hud_high(state["high_score"])
        rendered["high_score"] = state["high_score"]
    if state["wave"] != rendered["wave"]:
        _draw_hud_wave(state["wave"])
        rendered["wave"] = state["wave"]
    if state["lives"] != rendered["lives"]:
        _draw_hud_lives(state["lives"])
        rendered["lives"] = state["lives"]

    show_screen()


def _run_pause_popup():
    """Show pause popup and return 'resume', 'restart', or 'exit'."""
    draw_popup("PAUSED", ["OK: Resume", "EXE: Restart", "BACK: Exit"], CYAN)
    show_screen()
    while True:
        k = wait_key()
        if k == KEY_OK:
            return "resume"
        if k == KEY_EXE:
            return "restart"
        if is_back_key(k):
            return "exit"


def _play_loop(state, rendered):
    last_tick = ticks_ms()
    while not state["game_over"]:
        for _ in range(8):
            k = get_key()
            if k == KEY_NONE:
                break
            if is_back_key(k):
                action = _run_pause_popup()
                if action == "exit":
                    return "exit"
                if action == "restart":
                    return "restart"
                _draw_playfield_contents(state)
                rendered = _init_rendered(state)
                show_screen()
                last_tick = ticks_ms()
                break
            if k == KEY_LEFT:
                move_player(state, -PLAYER_SPEED)
            elif k == KEY_RIGHT:
                move_player(state, PLAYER_SPEED)
            elif is_fire_key(k):
                fire_player_laser(state)

        now = ticks_ms()
        elapsed = ticks_diff(now, last_tick)
        if elapsed >= TICK_MS:
            if elapsed > TICK_MS * 3:
                elapsed = TICK_MS * 3
            last_tick = now
            step_tick(state, elapsed)
            _draw_frame(state, rendered)
            if state["game_over"]:
                return "gameover"
        else:
            sleep_ms(10)
    return "gameover"


def main():
    """Run the Space Invaders arcade game until the player exits."""
    high_score = 0
    while True:
        state = new_game(high_score=high_score)
        rendered = _draw_initial_board(state)
        action = _play_loop(state, rendered)
        if state["high_score"] > high_score:
            high_score = state["high_score"]
        if action == "exit":
            return
        if action == "restart":
            continue
        title = "INVADED!" if state["reason"] == "invaded" else "GAME OVER"
        score_text = "Score: %d   Wave: %d" % (state["score"], state["wave"])
        if not show_game_over(title, score_text):
            return


if __name__ == "__main__":
    main()
