# games/dig_dug/main.py — Dig Dug for Casio fx-CG100 MicroPython

import random

from shared.display import (
    SCREEN_W,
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
    set_pixel,
    fill_rect,
    draw_rect,
    draw_string,
    clear_screen,
    show_screen,
)
from shared.input import (
    KEY_NONE,
    KEY_UP,
    KEY_DOWN,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_OK,
    KEY_EXE,
    is_confirm_key,
    is_back_key,
    get_key,
    wait_key,
    sleep_ms,
    ticks_ms,
    ticks_diff,
)
from shared.ui import (
    UI_HEADER_H,
    UI_HEADER_BG,
    text_pixel_width,
    draw_header,
    draw_status_bar,
    draw_popup,
    show_game_over,
)

COLS = 26
ROWS = 12
CELL_SIZE = 14
BOARD_W = COLS * CELL_SIZE
BOARD_H = ROWS * CELL_SIZE
BOARD_X = (SCREEN_W - BOARD_W) // 2
BOARD_Y = UI_HEADER_H + 5

# Tile types
TILE_SKY = 0
TILE_EMPTY = 1
TILE_DIRT = 2

# Rock states
ROCK_IDLE = 0
ROCK_WOBBLE = 1
ROCK_FALLING = 2
ROCK_SHATTER = 3

# Directions
DIR_UP = (0, -1)
DIR_DOWN = (0, 1)
DIR_LEFT = (-1, 0)
DIR_RIGHT = (1, 0)

KEY_TO_DIR = {
    KEY_UP: DIR_UP,
    KEY_DOWN: DIR_DOWN,
    KEY_LEFT: DIR_LEFT,
    KEY_RIGHT: DIR_RIGHT,
}

# Tuning constants
PUMP_RANGE = 3
INFLATE_POP_STAGE = 4
DEFLATE_TICKS = 7
ROCK_WOBBLE_TICKS = 3
ROCK_SHATTER_TICKS = 2
PATROL_TICKS = 14
GHOST_TICKS = 5
FYGAR_CHARGE_TICKS = 2
FYGAR_COOLDOWN_TICKS = 10
BASE_TICK_MS = 130
MIN_TICK_MS = 75
ENEMY_MOVE_DIV = 2

# Palette
FRAME_COLOR = (90, 145, 210)
SKY_COLOR = (72, 168, 240)
GRASS_COLOR = (56, 185, 70)
TUNNEL_BG = (20, 14, 16)

# Depth layers: (max_row_inclusive, main_rgb, speckle_rgb, dig_points)
SOIL_LAYERS = (
    (3, (200, 140, 68), (172, 114, 48), 10),
    (6, (170, 95, 42), (140, 74, 30), 20),
    (9, (135, 62, 34), (108, 46, 24), 30),
    (99, (96, 40, 32), (72, 28, 22), 40),
)

SUIT_VISOR = (40, 120, 235)
SUIT_FACE = (255, 205, 165)
POOKA_RED = (230, 55, 45)
FYGAR_GREEN = (45, 195, 65)
FYGAR_LIGHT = (75, 225, 90)
ROCK_COLOR = (145, 140, 132)
ROCK_LIGHT = (205, 200, 190)
ROCK_DARK = (82, 76, 70)
GHOST_BLUE = (130, 220, 255)


def tick_interval_ms(stage):
    """Return simulation tick interval in ms for the given stage number."""
    ms = BASE_TICK_MS - (stage - 1) * 10
    if ms < MIN_TICK_MS:
        ms = MIN_TICK_MS
    return ms


def soil_layer_index(row):
    """Return soil depth layer index (0..3) for a given underground row."""
    if row <= 0:
        return 0
    for idx in range(len(SOIL_LAYERS)):
        if row <= SOIL_LAYERS[idx][0]:
            return idx
    return len(SOIL_LAYERS) - 1


def dig_points_for_row(row):
    """Return points awarded for digging a dirt cell at row."""
    if row <= 0:
        return 0
    return SOIL_LAYERS[soil_layer_index(row)][3]


def enemy_pop_points(kind, row):
    """Return bonus points for popping an enemy at row."""
    base = 400 if kind == "fygar" else 200
    return base + soil_layer_index(row) * 100


def get_tile(state, col, row):
    """Return tile value at (col, row), or -1 if out of bounds."""
    cols = state["cols"]
    rows = state["rows"]
    if col < 0 or col >= cols or row < 0 or row >= rows:
        return -1
    return state["grid"][row * cols + col]


def set_tile(state, col, row, val):
    """Set tile value at (col, row) if in bounds and mark cell dirty."""
    cols = state["cols"]
    rows = state["rows"]
    if col < 0 or col >= cols or row < 0 or row >= rows:
        return
    state["grid"][row * cols + col] = val
    state["dirty"].append((col, row))


def _mark_dirty(state, col, row):
    if 0 <= col < state["cols"] and 0 <= row < state["rows"]:
        state["dirty"].append((col, row))


def _rock_at(state, col, row, blocking_only=True):
    """Return the first alive rock at (col, row), or None."""
    rocks = state["rocks"]
    for idx in range(len(rocks)):
        r = rocks[idx]
        if not r["alive"]:
            continue
        if r["x"] == col and r["y"] == row:
            if not blocking_only or r["state"] in (ROCK_IDLE, ROCK_WOBBLE):
                return r
    return None


def _enemy_at(state, col, row):
    """Return index of first alive enemy at (col, row), or -1."""
    enemies = state["enemies"]
    for idx in range(len(enemies)):
        e = enemies[idx]
        if e["alive"] and e["x"] == col and e["y"] == row:
            return idx
    return -1


def _make_enemy(kind, x, y, direction):
    return {
        "kind": kind,
        "x": x,
        "y": y,
        "home_x": x,
        "home_y": y,
        "dir": direction,
        "mode": "patrol",
        "mode_timer": PATROL_TICKS,
        "inflate": 0,
        "deflate_timer": 0,
        "fire_state": 0,
        "fire_timer": 0,
        "fire_cooldown": 0,
        "fire_cells": [],
        "alive": True,
    }


def _make_rock(x, y):
    return {
        "x": x,
        "y": y,
        "state": ROCK_IDLE,
        "timer": 0,
        "crushed": 0,
        "alive": True,
    }


def _build_stage(state, stage):
    """Populate grid tunnels, rocks, and enemies for the given stage."""
    cols = state["cols"]
    rows = state["rows"]
    grid = [TILE_DIRT] * (cols * rows)
    for c in range(cols):
        grid[c] = TILE_SKY
    state["grid"] = grid

    cx = cols // 2
    cy = rows // 2
    state["px"] = cx
    state["py"] = cy
    state["pdir"] = DIR_RIGHT
    state["start_x"] = cx
    state["start_y"] = cy

    # Center vertical shaft and starting horizontal pocket
    for r in range(1, cy + 1):
        grid[r * cols + cx] = TILE_EMPTY
    if cx - 1 >= 0:
        grid[cy * cols + (cx - 1)] = TILE_EMPTY
    if cx + 1 < cols:
        grid[cy * cols + (cx + 1)] = TILE_EMPTY

    def carve_h(x0, x1, y):
        if 0 <= y < rows:
            for x in range(max(0, x0), min(cols, x1 + 1)):
                grid[y * cols + x] = TILE_EMPTY

    def carve_v(x, y0, y1):
        if 0 <= x < cols:
            for y in range(max(1, y0), min(rows, y1 + 1)):
                grid[y * cols + x] = TILE_EMPTY

    enemies = []
    # Pocket A: top-left
    carve_h(3, 6, 2)
    enemies.append(_make_enemy("pooka", 4, 2, DIR_RIGHT))
    # Pocket B: top-right
    carve_h(cols - 7, cols - 4, 3)
    enemies.append(_make_enemy("pooka", cols - 5, 3, DIR_LEFT))
    # Pocket C: bottom-left
    carve_v(5, 7, 10)
    enemies.append(_make_enemy("fygar", 5, 9, DIR_UP))
    # Pocket D: bottom-right
    carve_h(cols - 8, cols - 4, 9)
    enemies.append(_make_enemy("pooka", cols - 6, 9, DIR_LEFT))

    if stage >= 2:
        carve_v(2, 4, 6)
        enemies.append(_make_enemy("fygar", 2, 5, DIR_DOWN))
    if stage >= 3:
        carve_v(cols - 3, 5, 7)
        enemies.append(_make_enemy("pooka", cols - 3, 6, DIR_UP))
    if stage >= 4:
        carve_h(8, 11, 10)
        enemies.append(_make_enemy("fygar", 9, 10, DIR_RIGHT))

    rocks = []
    rock_coords = [(8, 2), (17, 2), (9, 6)]
    if stage >= 2:
        rock_coords.append((16, 6))
    for rx, ry in rock_coords:
        if 0 <= rx < cols and 1 <= ry < rows - 1:
            grid[ry * cols + rx] = TILE_EMPTY
            grid[(ry + 1) * cols + rx] = TILE_DIRT
            rocks.append(_make_rock(rx, ry))

    state["enemies"] = enemies
    state["rocks"] = rocks
    state["pump"] = None
    state["stage"] = stage
    state["stage_cleared"] = False
    state["tick"] = 0
    state["dirty"] = []


def new_game(cols=COLS, rows=ROWS, high_score=0, stage=1):
    """Create and return a fresh Dig Dug game state dictionary."""
    state = {
        "cols": cols,
        "rows": rows,
        "grid": [],
        "px": cols // 2,
        "py": rows // 2,
        "pdir": DIR_RIGHT,
        "start_x": cols // 2,
        "start_y": rows // 2,
        "lives": 3,
        "score": 0,
        "high_score": high_score,
        "stage": stage,
        "stage_cleared": False,
        "game_over": False,
        "reason": None,
        "tick": 0,
        "enemies": [],
        "rocks": [],
        "pump": None,
        "dirty": [],
        "respawned": False,
    }
    _build_stage(state, stage)
    return state


def advance_stage(state):
    """Advance to the next stage while preserving score, high_score, and lives."""
    next_st = state["stage"] + 1
    _build_stage(state, next_st)
    return state


def _add_score(state, pts):
    if pts <= 0:
        return
    state["score"] += pts
    if state["score"] > state["high_score"]:
        state["high_score"] = state["score"]


def _clear_pump(state):
    pump = state["pump"]
    if pump is None:
        return
    cells = pump["cells"]
    for idx in range(len(cells)):
        _mark_dirty(state, cells[idx][0], cells[idx][1])
    state["pump"] = None


def _clear_enemy_fire(state, enemy):
    fcells = enemy["fire_cells"]
    for idx in range(len(fcells)):
        _mark_dirty(state, fcells[idx][0], fcells[idx][1])
    enemy["fire_cells"] = []
    enemy["fire_state"] = 0
    enemy["fire_timer"] = 0


def _handle_player_hit(state):
    """Apply a lethal hit to the player: lose a life and either game over or respawn."""
    _clear_pump(state)
    state["lives"] -= 1
    if state["lives"] <= 0:
        state["lives"] = 0
        state["game_over"] = True
        state["reason"] = "dead"
        return

    # Respawn player and reset alive enemies to their home tunnel positions
    _mark_dirty(state, state["px"], state["py"])
    state["px"] = state["start_x"]
    state["py"] = state["start_y"]
    state["pdir"] = DIR_RIGHT
    _mark_dirty(state, state["px"], state["py"])

    enemies = state["enemies"]
    for idx in range(len(enemies)):
        e = enemies[idx]
        if not e["alive"]:
            continue
        _mark_dirty(state, e["x"], e["y"])
        _clear_enemy_fire(state, e)
        e["x"] = e["home_x"]
        e["y"] = e["home_y"]
        e["inflate"] = 0
        e["deflate_timer"] = 0
        e["mode"] = "patrol"
        e["mode_timer"] = PATROL_TICKS
        e["fire_cooldown"] = 4
        _mark_dirty(state, e["x"], e["y"])

    rocks = state["rocks"]
    for idx in range(len(rocks)):
        r = rocks[idx]
        if r["alive"] and r["state"] == ROCK_SHATTER:
            r["alive"] = False
            _mark_dirty(state, r["x"], r["y"])

    state["respawned"] = True


def _check_stage_clear(state):
    """Check if all enemies are defeated and mark stage_cleared if so."""
    enemies = state["enemies"]
    for idx in range(len(enemies)):
        if enemies[idx]["alive"]:
            return False
    if not state["stage_cleared"]:
        state["stage_cleared"] = True
        _add_score(state, 500 * state["stage"])
        _clear_pump(state)
    return True


def move_player(state, direction):
    """Face and move player 1 grid cell in direction, digging dirt if present."""
    if state["game_over"] or state["stage_cleared"] or direction is None:
        return False

    old_dir = state["pdir"]
    state["pdir"] = direction
    _mark_dirty(state, state["px"], state["py"])

    if state["pump"] is not None:
        _clear_pump(state)

    nx = state["px"] + direction[0]
    ny = state["py"] + direction[1]
    if nx < 0 or nx >= state["cols"] or ny < 0 or ny >= state["rows"]:
        return old_dir != direction

    if _rock_at(state, nx, ny, blocking_only=True) is not None:
        return old_dir != direction

    _mark_dirty(state, state["px"], state["py"])
    state["px"] = nx
    state["py"] = ny
    _mark_dirty(state, nx, ny)

    if get_tile(state, nx, ny) == TILE_DIRT:
        set_tile(state, nx, ny, TILE_EMPTY)
        _add_score(state, dig_points_for_row(ny))

    # Check collision with falling rock or active un-inflated enemy or fire
    f_rock = _rock_at(state, nx, ny, blocking_only=False)
    if f_rock is not None and f_rock["state"] == ROCK_FALLING:
        _handle_player_hit(state)
        return True

    e_idx = _enemy_at(state, nx, ny)
    if e_idx >= 0 and state["enemies"][e_idx]["inflate"] == 0:
        _handle_player_hit(state)
        return True

    enemies = state["enemies"]
    for idx in range(len(enemies)):
        e = enemies[idx]
        if e["alive"] and e["fire_state"] == 2 and (nx, ny) in e["fire_cells"]:
            _handle_player_hit(state)
            return True

    return True


def _pop_enemy(state, enemy):
    """Pop an inflated enemy, award bonus points, and check for stage clear."""
    _clear_enemy_fire(state, enemy)
    enemy["alive"] = False
    enemy["inflate"] = INFLATE_POP_STAGE
    _mark_dirty(state, enemy["x"], enemy["y"])
    _add_score(state, enemy_pop_points(enemy["kind"], enemy["y"]))
    _clear_pump(state)
    _check_stage_clear(state)


def shoot_or_pump(state):
    """Fire the pump hose in facing direction or pump a latched enemy."""
    if state["game_over"] or state["stage_cleared"]:
        return {"hit": False, "popped": False, "target_idx": None}

    pump = state["pump"]
    pdir = state["pdir"]

    # Continue pumping if already latched onto a living enemy in front
    if pump is not None and pump["target_idx"] is not None:
        t_idx = pump["target_idx"]
        target = state["enemies"][t_idx]
        if target["alive"] and target["inflate"] > 0 and pump["dir"] == pdir:
            target["inflate"] += 1
            target["deflate_timer"] = DEFLATE_TICKS
            _mark_dirty(state, target["x"], target["y"])
            if target["inflate"] >= INFLATE_POP_STAGE:
                _pop_enemy(state, target)
                return {"hit": True, "popped": True, "target_idx": t_idx}
            pump["timer"] = 4
            return {"hit": True, "popped": False, "target_idx": t_idx}
        _clear_pump(state)

    _clear_pump(state)
    dx, dy = pdir
    px = state["px"]
    py = state["py"]
    hose_cells = []

    for step in range(1, PUMP_RANGE + 1):
        tx = px + dx * step
        ty = py + dy * step
        if tx < 0 or tx >= state["cols"] or ty < 0 or ty >= state["rows"]:
            break
        if _rock_at(state, tx, ty, blocking_only=True) is not None:
            break

        e_idx = _enemy_at(state, tx, ty)
        if e_idx >= 0:
            hose_cells.append((tx, ty))
            target = state["enemies"][e_idx]
            _clear_enemy_fire(state, target)
            target["inflate"] += 1
            target["deflate_timer"] = DEFLATE_TICKS
            for idx in range(len(hose_cells)):
                _mark_dirty(state, hose_cells[idx][0], hose_cells[idx][1])
            state["pump"] = {
                "cells": hose_cells,
                "target_idx": e_idx,
                "dir": pdir,
                "timer": 4,
            }
            if target["inflate"] >= INFLATE_POP_STAGE:
                _pop_enemy(state, target)
                return {"hit": True, "popped": True, "target_idx": e_idx}
            return {"hit": True, "popped": False, "target_idx": e_idx}

        tile = get_tile(state, tx, ty)
        if tile == TILE_DIRT:
            break
        hose_cells.append((tx, ty))

    if hose_cells:
        for idx in range(len(hose_cells)):
            _mark_dirty(state, hose_cells[idx][0], hose_cells[idx][1])
        state["pump"] = {
            "cells": hose_cells,
            "target_idx": None,
            "dir": pdir,
            "timer": 1,
        }
    return {"hit": False, "popped": False, "target_idx": None}


def _update_rocks(state):
    """Update rock wobble, vertical falling, crushing, and shattering."""
    rocks = state["rocks"]
    rows = state["rows"]
    enemies = state["enemies"]

    for idx in range(len(rocks)):
        r = rocks[idx]
        if not r["alive"]:
            continue

        rx = r["x"]
        ry = r["y"]

        if r["state"] == ROCK_IDLE:
            if ry + 1 < rows:
                below_tile = get_tile(state, rx, ry + 1)
                below_rock = _rock_at(state, rx, ry + 1, blocking_only=True)
                if below_tile != TILE_DIRT and below_rock is None:
                    r["state"] = ROCK_WOBBLE
                    r["timer"] = ROCK_WOBBLE_TICKS
                    _mark_dirty(state, rx, ry)

        elif r["state"] == ROCK_WOBBLE:
            r["timer"] -= 1
            _mark_dirty(state, rx, ry)
            if r["timer"] <= 0:
                r["state"] = ROCK_FALLING
                r["crushed"] = 0

        elif r["state"] == ROCK_FALLING:
            ny = ry + 1
            can_fall = (
                ny < rows
                and get_tile(state, rx, ny) != TILE_DIRT
                and _rock_at(state, rx, ny, blocking_only=True) is None
            )
            if can_fall:
                _mark_dirty(state, rx, ry)
                r["y"] = ny
                _mark_dirty(state, rx, ny)

                # Crush any enemy in the newly entered cell
                for e_idx in range(len(enemies)):
                    e = enemies[e_idx]
                    if e["alive"] and e["x"] == rx and e["y"] == ny:
                        _clear_enemy_fire(state, e)
                        e["alive"] = False
                        r["crushed"] += 1
                        _add_score(state, 1000 * r["crushed"])
                        if state["pump"] is not None and state["pump"]["target_idx"] == e_idx:
                            _clear_pump(state)
                        _mark_dirty(state, rx, ny)

                # Crush player if caught underneath
                if state["px"] == rx and state["py"] == ny:
                    _handle_player_hit(state)
                    if state["game_over"]:
                        return
            else:
                r["state"] = ROCK_SHATTER
                r["timer"] = ROCK_SHATTER_TICKS
                _mark_dirty(state, rx, ry)

        elif r["state"] == ROCK_SHATTER:
            r["timer"] -= 1
            _mark_dirty(state, rx, ry)
            if r["timer"] <= 0:
                r["alive"] = False


def _is_patrol_open(state, col, row):
    """Return True if an enemy in patrol mode can walk into (col, row)."""
    tile = get_tile(state, col, row)
    if tile not in (TILE_EMPTY, TILE_SKY):
        return False
    if _rock_at(state, col, row, blocking_only=True) is not None:
        return False
    return True


def _choose_patrol_dir(state, enemy):
    """Choose next deterministic patrol direction using local neighbor checks only."""
    ex = enemy["x"]
    ey = enemy["y"]
    px = state["px"]
    py = state["py"]
    cur = enemy["dir"]

    dx_p = 1 if px > ex else (-1 if px < ex else 0)
    dy_p = 1 if py > ey else (-1 if py < ey else 0)

    # Order perpendicular turns toward player first
    if cur[0] != 0:
        perp1 = (0, dy_p) if dy_p != 0 else DIR_DOWN
        perp2 = (0, -perp1[1])
    else:
        perp1 = (dx_p, 0) if dx_p != 0 else DIR_RIGHT
        perp2 = (-perp1[0], 0)
    rev = (-cur[0], -cur[1])

    # At intersections where player aligns on perpendicular axis, allow deterministic turn
    candidates = [cur, perp1, perp2, rev]
    if (cur[0] != 0 and ex == px and dy_p != 0) or (cur[1] != 0 and ey == py and dx_p != 0):
        candidates = [perp1, cur, perp2, rev]

    for idx in range(len(candidates)):
        d = candidates[idx]
        if _is_patrol_open(state, ex + d[0], ey + d[1]):
            return d
    return cur


def _choose_ghost_step(state, enemy):
    """Choose 1-step deterministic ghost-phase delta toward player's row/col."""
    ex = enemy["x"]
    ey = enemy["y"]
    px = state["px"]
    py = state["py"]
    adx = abs(px - ex)
    ady = abs(py - ey)
    sx = 1 if px > ex else (-1 if px < ex else 0)
    sy = 1 if py > ey else (-1 if py < ey else 0)

    options = []
    if adx >= ady:
        if sx != 0:
            options.append((sx, 0))
        if sy != 0:
            options.append((0, sy))
    else:
        if sy != 0:
            options.append((0, sy))
        if sx != 0:
            options.append((sx, 0))

    for idx in range(len(options)):
        d = options[idx]
        nx = ex + d[0]
        ny = ey + d[1]
        if 0 <= nx < state["cols"] and 0 <= ny < state["rows"]:
            if _rock_at(state, nx, ny, blocking_only=True) is None:
                return d
    return (0, 0)


def _can_fygar_fire(state, enemy):
    """Return horizontal fire direction if Fygar can breathe flame at player, else None."""
    if enemy["kind"] != "fygar" or enemy["mode"] != "patrol":
        return None
    if enemy["inflate"] > 0 or enemy["fire_cooldown"] > 0:
        return None
    ex = enemy["x"]
    ey = enemy["y"]
    px = state["px"]
    py = state["py"]
    if ey != py or ex == px:
        return None
    dist = abs(px - ex)
    if dist > 2:
        return None
    fdx = 1 if px > ex else -1
    for step in range(1, dist + 1):
        cx = ex + fdx * step
        if not _is_patrol_open(state, cx, ey):
            return None
    return (fdx, 0)


def _update_fygar_fire(state, enemy):
    """Advance Fygar fire breath state machine; return True if player was hit."""
    if enemy["fire_cooldown"] > 0:
        enemy["fire_cooldown"] -= 1

    if enemy["fire_state"] == 1:
        enemy["fire_timer"] -= 1
        _mark_dirty(state, enemy["x"], enemy["y"])
        if enemy["fire_timer"] <= 0:
            enemy["fire_state"] = 2
            enemy["fire_timer"] = 1
            fdx = enemy["dir"][0]
            if fdx == 0:
                fdx = 1 if state["px"] >= enemy["x"] else -1
                enemy["dir"] = (fdx, 0)
            fcells = []
            for step in (1, 2):
                fx = enemy["x"] + fdx * step
                fy = enemy["y"]
                if _is_patrol_open(state, fx, fy):
                    fcells.append((fx, fy))
                    _mark_dirty(state, fx, fy)
                else:
                    break
            enemy["fire_cells"] = fcells
            if (state["px"], state["py"]) in fcells:
                _handle_player_hit(state)
                return True
        return False

    if enemy["fire_state"] == 2:
        enemy["fire_timer"] -= 1
        if enemy["fire_timer"] <= 0:
            _clear_enemy_fire(state, enemy)
            enemy["fire_cooldown"] = FYGAR_COOLDOWN_TICKS
        return False

    fdir = _can_fygar_fire(state, enemy)
    if fdir is not None:
        enemy["dir"] = fdir
        enemy["fire_state"] = 1
        enemy["fire_timer"] = FYGAR_CHARGE_TICKS
        _mark_dirty(state, enemy["x"], enemy["y"])
    return False


def step_enemy(state, enemy):
    """Advance one alive, un-inflated enemy by one deterministic step."""
    if not enemy["alive"] or enemy["inflate"] > 0 or enemy["fire_state"] > 0:
        return

    ex = enemy["x"]
    ey = enemy["y"]
    enemy["mode_timer"] -= 1

    if enemy["mode"] == "patrol":
        if enemy["mode_timer"] <= 0:
            enemy["mode"] = "ghost"
            enemy["mode_timer"] = GHOST_TICKS
            _mark_dirty(state, ex, ey)
        else:
            ndir = _choose_patrol_dir(state, enemy)
            enemy["dir"] = ndir
            nx = ex + ndir[0]
            ny = ey + ndir[1]
            if _is_patrol_open(state, nx, ny):
                _mark_dirty(state, ex, ey)
                enemy["x"] = nx
                enemy["y"] = ny
                _mark_dirty(state, nx, ny)
            return

    # Ghost / phase mode: drift smoothly toward player without modifying dirt
    d = _choose_ghost_step(state, enemy)
    if d != (0, 0):
        _mark_dirty(state, ex, ey)
        enemy["x"] = ex + d[0]
        enemy["y"] = ey + d[1]
        if d[0] != 0:
            enemy["dir"] = d
        _mark_dirty(state, enemy["x"], enemy["y"])

    cur_tile = get_tile(state, enemy["x"], enemy["y"])
    if enemy["mode_timer"] <= 0 and cur_tile in (TILE_EMPTY, TILE_SKY):
        enemy["mode"] = "patrol"
        enemy["mode_timer"] = PATROL_TICKS
        _mark_dirty(state, enemy["x"], enemy["y"])


def step_world(state):
    """Advance simulation by one world tick (rocks, deflation, fire, enemies)."""
    if state["game_over"] or state["stage_cleared"]:
        return

    state["tick"] += 1

    # 1. Whiff pump fade-out
    pump = state["pump"]
    if pump is not None and pump["target_idx"] is None:
        pump["timer"] -= 1
        if pump["timer"] <= 0:
            _clear_pump(state)

    # 2. Deflation for partially inflated enemies
    enemies = state["enemies"]
    for idx in range(len(enemies)):
        e = enemies[idx]
        if not e["alive"]:
            continue
        if e["inflate"] > 0:
            e["deflate_timer"] -= 1
            if e["deflate_timer"] <= 0:
                e["inflate"] -= 1
                _mark_dirty(state, e["x"], e["y"])
                if e["inflate"] > 0:
                    e["deflate_timer"] = DEFLATE_TICKS
                elif state["pump"] is not None and state["pump"]["target_idx"] == idx:
                    _clear_pump(state)

    # 3. Falling rocks (may crush enemies or player)
    _update_rocks(state)
    if state["game_over"]:
        return
    if _check_stage_clear(state):
        return

    # 4. Fygar fire state machine
    for idx in range(len(enemies)):
        e = enemies[idx]
        if not e["alive"] or e["inflate"] > 0:
            continue
        if e["kind"] == "fygar":
            if _update_fygar_fire(state, e):
                return

    # 5. Enemy patrol / ghost steps
    if state["tick"] % ENEMY_MOVE_DIV == 0:
        for idx in range(len(enemies)):
            e = enemies[idx]
            if not e["alive"] or e["inflate"] > 0 or e["fire_state"] > 0:
                continue
            step_enemy(state, e)
            if e["x"] == state["px"] and e["y"] == state["py"]:
                _handle_player_hit(state)
                if state["game_over"]:
                    return


def _hud_label(state):
    return "S:%05d ST:%d L:%d" % (state["score"], state["stage"], state["lives"])


def _draw_hud(state, rendered):
    key = (state["score"], state["stage"], state["lives"])
    if rendered.get("hud") == key:
        return
    rendered["hud"] = key
    label = _hud_label(state)
    fill_rect(130, 2, SCREEN_W - 132, UI_HEADER_H - 4, UI_HEADER_BG)
    rx = SCREEN_W - text_pixel_width(label, "small") - 6
    if rx < 132:
        rx = 132
    draw_string(rx, 5, label, LIGHT_GRAY, "small")


def _draw_tile(state, col, row):
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    tile = get_tile(state, col, row)
    if tile == TILE_SKY:
        fill_rect(px, py, CELL_SIZE, CELL_SIZE - 2, SKY_COLOR)
        fill_rect(px, py + CELL_SIZE - 2, CELL_SIZE, 2, GRASS_COLOR)
    elif tile == TILE_EMPTY:
        fill_rect(px, py, CELL_SIZE, CELL_SIZE, TUNNEL_BG)
    else:
        layer = SOIL_LAYERS[soil_layer_index(row)]
        fill_rect(px, py, CELL_SIZE, CELL_SIZE, layer[1])
        sp = layer[2]
        ox = (col * 5 + row * 3) % 9 + 2
        oy = (col * 3 + row * 7) % 9 + 2
        set_pixel(px + ox, py + oy, sp)
        set_pixel(px + ((ox + 4) % 10) + 2, py + ((oy + 5) % 10) + 2, sp)


def _draw_rock_sprite(rock):
    px = BOARD_X + rock["x"] * CELL_SIZE
    py = BOARD_Y + rock["y"] * CELL_SIZE
    if rock["state"] == ROCK_SHATTER:
        fill_rect(px + 2, py + 2, 4, 4, ROCK_COLOR)
        fill_rect(px + 8, py + 3, 4, 3, ROCK_DARK)
        fill_rect(px + 3, py + 8, 3, 4, ROCK_LIGHT)
        fill_rect(px + 8, py + 8, 4, 4, ROCK_COLOR)
        return
    ox = -1 if (rock["state"] == ROCK_WOBBLE and rock["timer"] % 2 == 1) else 0
    if rock["state"] == ROCK_WOBBLE and rock["timer"] % 2 == 0:
        ox = 1
    fill_rect(px + 2 + ox, py + 1, 10, 12, ROCK_COLOR)
    fill_rect(px + 1 + ox, py + 3, 12, 8, ROCK_COLOR)
    fill_rect(px + 3 + ox, py + 2, 4, 2, ROCK_LIGHT)
    fill_rect(px + 4 + ox, py + 9, 6, 2, ROCK_DARK)
    set_pixel(px + 7 + ox, py + 6, ROCK_DARK)


def _draw_enemy_sprite(enemy):
    px = BOARD_X + enemy["x"] * CELL_SIZE
    py = BOARD_Y + enemy["y"] * CELL_SIZE
    inf = enemy["inflate"]

    if inf > 0:
        if inf == 1:
            col = ORANGE if enemy["kind"] == "pooka" else (140, 220, 60)
            fill_rect(px + 2, py + 2, 10, 10, col)
            fill_rect(px + 4, py + 4, 6, 2, WHITE)
        elif inf == 2:
            col = YELLOW if enemy["kind"] == "pooka" else (190, 240, 90)
            fill_rect(px + 1, py + 1, 12, 12, col)
            fill_rect(px + 4, py + 4, 6, 2, WHITE)
        else:
            fill_rect(px, py, CELL_SIZE, CELL_SIZE, (255, 190, 210))
            fill_rect(px + 2, py + 2, 10, 10, WHITE)
        set_pixel(px + 5, py + 5, BLACK)
        set_pixel(px + 8, py + 5, BLACK)
        return

    if enemy["mode"] == "ghost":
        g_col = GHOST_BLUE if enemy["kind"] == "pooka" else FYGAR_LIGHT
        draw_rect(px + 2, py + 3, 10, 8, g_col, 1)
        fill_rect(px + 4, py + 5, 2, 2, WHITE)
        fill_rect(px + 8, py + 5, 2, 2, WHITE)
        return

    if enemy["kind"] == "pooka":
        fill_rect(px + 2, py + 3, 10, 8, POOKA_RED)
        fill_rect(px + 3, py + 2, 8, 10, POOKA_RED)
        fill_rect(px + 3, py + 4, 8, 3, YELLOW)
        set_pixel(px + 5, py + 5, BLACK)
        set_pixel(px + 8, py + 5, BLACK)
        fill_rect(px + 4, py + 12, 2, 1, YELLOW)
        fill_rect(px + 8, py + 12, 2, 1, YELLOW)
    else:
        body_col = ORANGE if enemy["fire_state"] == 1 else FYGAR_GREEN
        fill_rect(px + 2, py + 4, 10, 7, body_col)
        fill_rect(px + 4, py + 2, 7, 5, FYGAR_LIGHT)
        fill_rect(px + 4, py + 7, 6, 3, YELLOW)
        ex_eye = px + 8 if enemy["dir"][0] >= 0 else px + 5
        set_pixel(ex_eye, py + 3, RED)


def _draw_flame_cell(col, row):
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    fill_rect(px + 1, py + 4, CELL_SIZE - 2, 6, ORANGE)
    fill_rect(px + 2, py + 5, CELL_SIZE - 4, 4, YELLOW)


def _draw_pump_cell(col, row, direction, is_tip):
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    if direction[0] != 0:
        fill_rect(px, py + 6, CELL_SIZE, 2, CYAN)
        if is_tip:
            tx = px + 9 if direction[0] > 0 else px + 2
            fill_rect(tx, py + 5, 3, 4, WHITE)
    else:
        fill_rect(px + 6, py, 2, CELL_SIZE, CYAN)
        if is_tip:
            ty = py + 9 if direction[1] > 0 else py + 2
            fill_rect(px + 5, ty, 4, 3, WHITE)


def _draw_player_sprite(state):
    px = BOARD_X + state["px"] * CELL_SIZE
    py = BOARD_Y + state["py"] * CELL_SIZE
    pdir = state["pdir"]

    # Helmet & body
    fill_rect(px + 3, py + 1, 8, 5, WHITE)
    vx = px + 5 if pdir == DIR_RIGHT else (px + 3 if pdir == DIR_LEFT else px + 4)
    fill_rect(vx, py + 3, 6, 3, SUIT_VISOR)
    fill_rect(vx + 1, py + 4, 4, 2, SUIT_FACE)
    fill_rect(px + 4, py + 6, 6, 5, WHITE)
    fill_rect(px + 4, py + 8, 6, 2, SUIT_VISOR)
    fill_rect(px + 4, py + 11, 2, 2, RED)
    fill_rect(px + 8, py + 11, 2, 2, RED)


def _draw_cell_composite(state, col, row):
    _draw_tile(state, col, row)

    rocks = state["rocks"]
    for idx in range(len(rocks)):
        r = rocks[idx]
        if r["alive"] and r["x"] == col and r["y"] == row:
            _draw_rock_sprite(r)

    enemies = state["enemies"]
    for idx in range(len(enemies)):
        e = enemies[idx]
        if not e["alive"]:
            continue
        if e["fire_state"] == 2 and (col, row) in e["fire_cells"]:
            _draw_flame_cell(col, row)
        if e["x"] == col and e["y"] == row:
            _draw_enemy_sprite(e)

    pump = state["pump"]
    if pump is not None:
        pcells = pump["cells"]
        last_idx = len(pcells) - 1
        for idx in range(len(pcells)):
            if pcells[idx][0] == col and pcells[idx][1] == row:
                _draw_pump_cell(col, row, pump["dir"], idx == last_idx)

    if not state["game_over"] and state["px"] == col and state["py"] == row:
        _draw_player_sprite(state)


def _draw_initial_board(state, rendered):
    clear_screen(BG_COLOR)
    draw_header("DIG DUG", _hud_label(state))
    draw_status_bar("D-Pad:Dig  OK:Pump  BACK:Pause")
    draw_rect(BOARD_X - 2, BOARD_Y - 2, BOARD_W + 4, BOARD_H + 4, FRAME_COLOR, 2)
    for r in range(state["rows"]):
        for c in range(state["cols"]):
            _draw_cell_composite(state, c, r)
    rendered["hud"] = (state["score"], state["stage"], state["lives"])
    state["dirty"] = []
    state["respawned"] = False
    show_screen()


def _render_dirty(state, rendered):
    if state["respawned"]:
        _draw_initial_board(state, rendered)
        return

    dirty = state["dirty"]
    seen = set()
    for idx in range(len(dirty)):
        cell = dirty[idx]
        if cell not in seen:
            seen.add(cell)
            _draw_cell_composite(state, cell[0], cell[1])
    state["dirty"] = []
    _draw_hud(state, rendered)
    show_screen()


def _pause_menu(state, rendered):
    draw_popup("PAUSED", ["OK: Resume Game", "BACK: Exit Game"])
    show_screen()
    while True:
        k = wait_key()
        if is_confirm_key(k):
            _draw_initial_board(state, rendered)
            return True
        if is_back_key(k):
            return False


def _play_stage_loop(state, rendered):
    last_tick = ticks_ms()
    while not state["game_over"] and not state["stage_cleared"]:
        moved = False
        for _ in range(8):
            k = get_key()
            if k == KEY_NONE:
                break
            if is_back_key(k):
                if not _pause_menu(state, rendered):
                    return "exit"
                last_tick = ticks_ms()
                continue
            if k in KEY_TO_DIR:
                move_player(state, KEY_TO_DIR[k])
                moved = True
                if state["game_over"] or state["stage_cleared"]:
                    break
            elif is_confirm_key(k):
                shoot_or_pump(state)
                moved = True
                if state["game_over"] or state["stage_cleared"]:
                    break

        if moved and (state["dirty"] or state["respawned"]):
            _render_dirty(state, rendered)

        if state["game_over"]:
            return "gameover"
        if state["stage_cleared"]:
            return "cleared"

        now = ticks_ms()
        interval = tick_interval_ms(state["stage"])
        if ticks_diff(now, last_tick) >= interval:
            last_tick = now
            step_world(state)
            if state["dirty"] or state["respawned"] or (
                rendered.get("hud") != (state["score"], state["stage"], state["lives"])
            ):
                _render_dirty(state, rendered)
            if state["game_over"]:
                return "gameover"
            if state["stage_cleared"]:
                return "cleared"
        else:
            sleep_ms(10)
    return "gameover"


def main():
    """Run the Dig Dug arcade game loop until the player exits."""
    high_score = 0
    while True:
        state = new_game(high_score=high_score)
        rendered = {}
        while True:
            _draw_initial_board(state, rendered)
            action = _play_stage_loop(state, rendered)
            if state["high_score"] > high_score:
                high_score = state["high_score"]
            if action == "exit":
                return
            if action == "cleared":
                draw_popup(
                    "STAGE %d CLEAR!" % state["stage"],
                    ["Bonus: +%d" % (500 * state["stage"]), "", "OK: Next Stage  BACK: Exit"],
                )
                show_screen()
                while True:
                    k = wait_key()
                    if is_confirm_key(k):
                        advance_stage(state)
                        break
                    if is_back_key(k):
                        return
                continue
            break

        score_text = "Score: %d   Best: %d" % (state["score"], high_score)
        if not show_game_over("GAME OVER", score_text):
            return


if __name__ == "__main__":
    main()
