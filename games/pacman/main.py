# games/pacman/main.py — Pac-Man for Casio fx-CG100 MicroPython

import random

from shared.display import (
    SCREEN_W,
    SCREEN_H,
    BG_COLOR,
    BLACK,
    WHITE,
    YELLOW,
    CYAN,
    RED,
    BLUE,
    GRAY,
    DARK_GRAY,
    LIGHT_GRAY,
    fill_rect,
    draw_rect,
    draw_hline,
    fill_circle,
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
    KEY_EXE,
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
    UI_HEADER_BG,
    UI_STATUS_H,
    UI_PANEL_BG,
    text_pixel_width,
    draw_header,
    draw_status_bar,
    draw_popup,
    show_game_over,
)

COLS = 21
ROWS = 17
CELL_SIZE = 10
BOARD_W = COLS * CELL_SIZE
BOARD_H = ROWS * CELL_SIZE
BOARD_X = (SCREEN_W - BOARD_W) // 2
BOARD_Y = UI_HEADER_H + 4

TUNNEL_ROW = 9
DOOR_POS = (10, 8)
HOUSE_EXIT_POS = (10, 7)
HOUSE_HOME_POS = (10, 9)
PACMAN_START = (10, 15)

TILE_EMPTY = 0
TILE_WALL = 1
TILE_PELLET = 2
TILE_POWER = 3
TILE_DOOR = 4

DIR_UP = (0, -1)
DIR_LEFT = (-1, 0)
DIR_DOWN = (0, 1)
DIR_RIGHT = (1, 0)
DIR_NONE = (0, 0)

# Classic arcade tie-break priority: UP, LEFT, DOWN, RIGHT
GHOST_DIR_ORDER = (DIR_UP, DIR_LEFT, DIR_DOWN, DIR_RIGHT)

KEY_TO_DIR = {
    KEY_UP: DIR_UP,
    KEY_DOWN: DIR_DOWN,
    KEY_LEFT: DIR_LEFT,
    KEY_RIGHT: DIR_RIGHT,
}

# Colors
PLAYFIELD_BG = (8, 10, 20)
WALL_FILL = (16, 36, 115)
WALL_EDGE = (48, 120, 248)
PELLET_COLOR = (255, 215, 175)
POWER_COLOR = (255, 230, 160)
DOOR_COLOR = (255, 165, 220)
PAC_COLOR = (250, 220, 30)
FRIGHT_BLUE = (45, 75, 235)
FRIGHT_FLASH = (240, 245, 255)
EYE_WHITE = (248, 248, 255)
EYE_PUPIL = (30, 70, 210)
PANEL_BORDER = (55, 85, 145)

BLINKY_COLOR = (240, 45, 45)
PINKY_COLOR = (255, 145, 205)
INKY_COLOR = (45, 220, 235)
CLYDE_COLOR = (245, 155, 40)

SCATTER_TARGETS = (
    (COLS - 2, 0),
    (1, 0),
    (COLS - 2, ROWS - 1),
    (1, ROWS - 1),
)

GHOST_SPECS = (
    (0, "blinky", BLINKY_COLOR, (10, 7), DIR_LEFT, 0),
    (1, "pinky", PINKY_COLOR, (10, 9), DIR_UP, 8),
    (2, "inky", INKY_COLOR, (9, 9), DIR_UP, 18),
    (3, "clyde", CLYDE_COLOR, (11, 9), DIR_UP, 28),
)

PELLET_POINTS = 10
POWER_POINTS = 50
EXTRA_LIFE_SCORE = 2500
BASE_TICK_MS = 125
MIN_TICK_MS = 80
SUB_STEPS = 5
POWER_COORDS = ((1, 1), (19, 1), (1, 15), (19, 15))

MAZE_TEMPLATE = (
    "#####################",
    "#o........#........o#",
    "#.##.###..#..###.##.#",
    "#...................#",
    "#.##.#.#######.#.##.#",
    "#....#....#....#....#",
    "####.#.##.#.##.#.####",
    "####.#.       .#.####",
    "####.# ###-### #.####",
    "    .  # GGG #  .    ",
    "####.# ####### #.####",
    "####.#         #.####",
    "####.#.#######.#.####",
    "#.........#.........#",
    "#.##.###..#..###.##.#",
    "#o........P........o#",
    "#####################",
)


def is_opposite_dir(d1, d2):
    """Return True if direction vectors d1 and d2 are 180-degree opposites."""
    return d1[0] + d2[0] == 0 and d1[1] + d2[1] == 0


def tick_interval_ms(level):
    """Compute step interval in milliseconds for the given level."""
    interval = BASE_TICK_MS - (level - 1) * 7
    if interval < MIN_TICK_MS:
        interval = MIN_TICK_MS
    return interval


def frightened_duration(level):
    """Compute frightened mode duration in ticks for the given level."""
    dur = 52 - (level - 1) * 5
    if dur < 22:
        dur = 22
    return dur


def build_grid():
    """Parse MAZE_TEMPLATE into a flat 1D tile list and count pellets."""
    grid = [TILE_EMPTY] * (COLS * ROWS)
    pellets = 0
    pac_start = PACMAN_START
    for r in range(ROWS):
        row_str = MAZE_TEMPLATE[r]
        base = r * COLS
        for c in range(COLS):
            ch = row_str[c]
            if ch == "#":
                grid[base + c] = TILE_WALL
            elif ch == ".":
                grid[base + c] = TILE_PELLET
                pellets += 1
            elif ch == "o":
                grid[base + c] = TILE_POWER
                pellets += 1
            elif ch == "-":
                grid[base + c] = TILE_DOOR
            elif ch == "P":
                pac_start = (c, r)
                grid[base + c] = TILE_EMPTY
            else:
                grid[base + c] = TILE_EMPTY
    return grid, pellets, pac_start


def get_tile(grid, col, row):
    """Return tile value at (col, row), treating out-of-bounds as wall."""
    if col < 0 or col >= COLS or row < 0 or row >= ROWS:
        return TILE_WALL
    return grid[row * COLS + col]


def set_tile(grid, col, row, val):
    """Set tile value at (col, row) if inside bounds."""
    if 0 <= col < COLS and 0 <= row < ROWS:
        grid[row * COLS + col] = val


def wrap_step(col, row, direction):
    """Advance (col, row) by direction, wrapping horizontally on TUNNEL_ROW."""
    nx = col + direction[0]
    ny = row + direction[1]
    if ny == TUNNEL_ROW:
        if nx < 0:
            nx = COLS - 1
        elif nx >= COLS:
            nx = 0
    return nx, ny


def is_house_interior(col, row):
    """Return True if (col, row) is inside the ghost house."""
    return row == 9 and 8 <= col <= 12


def is_walkable_for_pacman(grid, col, row):
    """Return True if Pac-Man can move onto (col, row)."""
    if col < 0 or col >= COLS or row < 0 or row >= ROWS:
        return False
    t = grid[row * COLS + col]
    return t != TILE_WALL and t != TILE_DOOR


def is_walkable_for_ghost(grid, col, row, allow_house=False):
    """Return True if a ghost can step onto (col, row)."""
    if col < 0 or col >= COLS or row < 0 or row >= ROWS:
        return False
    t = grid[row * COLS + col]
    if t == TILE_WALL:
        return False
    if t == TILE_DOOR:
        return allow_house
    if not allow_house and is_house_interior(col, row):
        return False
    return True


def _make_ghosts(level):
    """Create initial ghost dictionaries scaled slightly by level."""
    ghosts = []
    delay_reduce = (level - 1) * 2
    for idx in range(len(GHOST_SPECS)):
        gid, name, color, pos, d, wait = GHOST_SPECS[idx]
        adj_wait = wait - delay_reduce
        if adj_wait < 0:
            adj_wait = 0
        mode = "scatter" if gid == 0 else "house"
        ghosts.append({
            "id": gid,
            "name": name,
            "color": color,
            "pos": pos,
            "prev": pos,
            "dir": d,
            "mode": mode,
            "house_timer": adj_wait,
            "eaten_timer": 0,
        })
    return ghosts


def _build_mode_schedule(level):
    """Return deterministic (mode, ticks) phases for scatter/chase alternation."""
    s1 = 34 - (level - 1) * 3
    if s1 < 16:
        s1 = 16
    s2 = 26 - (level - 1) * 2
    if s2 < 14:
        s2 = 14
    return (
        ("scatter", s1),
        ("chase", 95),
        ("scatter", s2),
        ("chase", 100),
        ("scatter", 18),
        ("chase", 999999),
    )


def new_game(level=1, score=0, high_score=0, lives=3, extra_life_given=False):
    """Create and return a fresh Pac-Man game state dictionary."""
    grid, pellets, pac_start = build_grid()
    if score > high_score:
        high_score = score
    schedule = _build_mode_schedule(level)
    return {
        "grid": grid,
        "pellets_left": pellets,
        "total_pellets": pellets,
        "level": level,
        "score": score,
        "high_score": high_score,
        "lives": lives,
        "extra_life_given": extra_life_given,
        "pac_pos": pac_start,
        "pac_prev": pac_start,
        "pac_dir": DIR_LEFT,
        "next_dir": None,
        "ghosts": _make_ghosts(level),
        "global_mode": schedule[0][0],
        "phase_idx": 0,
        "phase_ticks": schedule[0][1],
        "schedule": schedule,
        "fright_ticks": 0,
        "ghost_combo": 0,
        "tick": 0,
        "game_over": False,
        "round_cleared": False,
        "reason": None,
    }


def reset_positions(state):
    """Reset Pac-Man and ghosts to spawn positions while preserving maze dots."""
    state["pac_pos"] = PACMAN_START
    state["pac_prev"] = PACMAN_START
    state["pac_dir"] = DIR_LEFT
    state["next_dir"] = None
    state["ghosts"] = _make_ghosts(state["level"])
    schedule = state["schedule"]
    state["global_mode"] = schedule[0][0]
    state["phase_idx"] = 0
    state["phase_ticks"] = schedule[0][1]
    state["fright_ticks"] = 0
    state["ghost_combo"] = 0


def advance_level(state):
    """Advance to the next level with a fresh maze and preserved score/lives."""
    nxt = new_game(
        level=state["level"] + 1,
        score=state["score"],
        high_score=state["high_score"],
        lives=state["lives"],
        extra_life_given=state["extra_life_given"],
    )
    for k in nxt:
        state[k] = nxt[k]
    return state


def queue_direction(state, new_dir):
    """Buffer a desired turn direction for Pac-Man."""
    if new_dir is None or state["game_over"]:
        return False
    state["next_dir"] = new_dir
    return True


def ghost_target(state, ghost):
    """Compute deterministic target tile (tx, ty) for a ghost based on its mode."""
    mode = ghost["mode"]
    gid = ghost["id"]
    if mode == "scatter":
        return SCATTER_TARGETS[gid]
    if mode == "eaten":
        gx, gy = ghost["pos"]
        if gy > 11:
            return (6, 11) if gx <= 10 else (14, 11)
        if gy > 7 and not (gy == 7 and 6 <= gx <= 14):
            return (6, 7) if gx <= 10 else (14, 7)
        return HOUSE_EXIT_POS

    # Chase mode: classic deterministic offsets
    px, py = state["pac_pos"]
    dx, dy = state["pac_dir"]
    if gid == 0:
        # Blinky targets Pac-Man directly
        return (px, py)
    if gid == 1:
        # Pinky targets 4 tiles ahead of Pac-Man
        return (px + 4 * dx, py + 4 * dy)
    if gid == 2:
        # Inky reflects Blinky's position across 2 tiles ahead of Pac-Man
        ax = px + 2 * dx
        ay = py + 2 * dy
        bx, by = state["ghosts"][0]["pos"]
        return (2 * ax - bx, 2 * ay - by)
    # Clyde chases when far (> 8 tiles), retreats to scatter corner when close
    gx, gy = ghost["pos"]
    d2 = (gx - px) * (gx - px) + (gy - py) * (gy - py)
    if d2 > 64:
        return (px, py)
    return SCATTER_TARGETS[3]


def choose_ghost_dir(state, ghost, rng=None):
    """Choose next direction for an outside ghost using 1-step deterministic rules."""
    gx, gy = ghost["pos"]
    cur_dir = ghost["dir"]
    grid = state["grid"]
    candidates = []

    for d in GHOST_DIR_ORDER:
        if is_opposite_dir(d, cur_dir):
            continue
        nx, ny = wrap_step(gx, gy, d)
        if is_walkable_for_ghost(grid, nx, ny, allow_house=False):
            candidates.append((d, nx, ny))

    # Fallback if forced to reverse (never expected on connected non-dead-end maze)
    if not candidates:
        for d in GHOST_DIR_ORDER:
            nx, ny = wrap_step(gx, gy, d)
            if is_walkable_for_ghost(grid, nx, ny, allow_house=False):
                candidates.append((d, nx, ny))
    if not candidates:
        return DIR_NONE

    if ghost["mode"] == "frightened":
        r_mod = rng if rng is not None else random
        idx = r_mod.randint(0, len(candidates) - 1)
        return candidates[idx][0]

    tx, ty = ghost_target(state, ghost)
    best_dir = candidates[0][0]
    best_dist = None
    for idx in range(len(candidates)):
        d, nx, ny = candidates[idx]
        dist = (nx - tx) * (nx - tx) + (ny - ty) * (ny - ty)
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best_dir = d
    return best_dir


def _step_single_ghost(state, ghost, rng=None):
    """Advance one ghost by one tile according to its current state."""
    ghost["prev"] = ghost["pos"]
    mode = ghost["mode"]
    gx, gy = ghost["pos"]

    if mode == "house":
        if ghost["house_timer"] > 0:
            ghost["house_timer"] -= 1
            return
        # Move step-by-step out through DOOR_POS to HOUSE_EXIT_POS
        if gx < HOUSE_HOME_POS[0]:
            ghost["pos"] = (gx + 1, gy)
            ghost["dir"] = DIR_RIGHT
        elif gx > HOUSE_HOME_POS[0]:
            ghost["pos"] = (gx - 1, gy)
            ghost["dir"] = DIR_LEFT
        elif gy > HOUSE_EXIT_POS[1]:
            ghost["pos"] = (gx, gy - 1)
            ghost["dir"] = DIR_UP
        if ghost["pos"] == HOUSE_EXIT_POS:
            ghost["dir"] = DIR_LEFT if ghost["id"] < 2 else DIR_RIGHT
            if state["fright_ticks"] > 0:
                ghost["mode"] = "frightened"
            else:
                ghost["mode"] = state["global_mode"]
        return

    if mode == "frightened":
        # Frightened ghosts move at half speed (even ticks)
        if state["tick"] % 2 != 0:
            return
        d = choose_ghost_dir(state, ghost, rng=rng)
        if d != DIR_NONE:
            ghost["dir"] = d
            ghost["pos"] = wrap_step(gx, gy, d)
        return

    if mode == "eaten":
        ghost["eaten_timer"] += 1
        if ghost["pos"] == HOUSE_EXIT_POS or ghost["eaten_timer"] > 45:
            ghost["pos"] = HOUSE_HOME_POS
            ghost["dir"] = DIR_UP
            ghost["mode"] = "house"
            ghost["house_timer"] = 4
            ghost["eaten_timer"] = 0
            return
        d = choose_ghost_dir(state, ghost, rng=rng)
        if d != DIR_NONE:
            ghost["dir"] = d
            ghost["pos"] = wrap_step(gx, gy, d)
        return

    # Scatter or Chase
    d = choose_ghost_dir(state, ghost, rng=rng)
    if d != DIR_NONE:
        ghost["dir"] = d
        ghost["pos"] = wrap_step(gx, gy, d)


def _reverse_active_ghosts(state):
    """Reverse direction of active outside ghosts on mode transition."""
    grid = state["grid"]
    ghosts = state["ghosts"]
    for idx in range(len(ghosts)):
        g = ghosts[idx]
        if g["mode"] in ("scatter", "chase", "frightened"):
            rev = (-g["dir"][0], -g["dir"][1])
            nx, ny = wrap_step(g["pos"][0], g["pos"][1], rev)
            if is_walkable_for_ghost(grid, nx, ny, allow_house=False):
                g["dir"] = rev


def _update_timers(state):
    """Advance frightened timer or global scatter/chase schedule."""
    if state["fright_ticks"] > 0:
        state["fright_ticks"] -= 1
        if state["fright_ticks"] == 0:
            ghosts = state["ghosts"]
            for idx in range(len(ghosts)):
                if ghosts[idx]["mode"] == "frightened":
                    ghosts[idx]["mode"] = state["global_mode"]
        return

    state["phase_ticks"] -= 1
    if state["phase_ticks"] <= 0:
        schedule = state["schedule"]
        if state["phase_idx"] + 1 < len(schedule):
            state["phase_idx"] += 1
            nxt_mode, nxt_ticks = schedule[state["phase_idx"]]
            prev_mode = state["global_mode"]
            state["global_mode"] = nxt_mode
            state["phase_ticks"] = nxt_ticks
            ghosts = state["ghosts"]
            for idx in range(len(ghosts)):
                if ghosts[idx]["mode"] in ("scatter", "chase"):
                    ghosts[idx]["mode"] = nxt_mode
            if nxt_mode != prev_mode:
                _reverse_active_ghosts(state)


def _add_score(state, pts):
    """Add points to score, update high_score, and grant bonus life once."""
    state["score"] += pts
    if state["score"] > state["high_score"]:
        state["high_score"] = state["score"]
    if not state["extra_life_given"] and state["score"] >= EXTRA_LIFE_SCORE:
        state["extra_life_given"] = True
        state["lives"] += 1


def _resolve_collisions(state):
    """Check Pac-Man vs ghost collisions (same tile or head-on swap)."""
    px, py = state["pac_pos"]
    ppx, ppy = state["pac_prev"]
    ghosts = state["ghosts"]
    eaten_ghosts = []
    caught = False

    for idx in range(len(ghosts)):
        g = ghosts[idx]
        mode = g["mode"]
        if mode == "house" or mode == "eaten":
            continue
        gx, gy = g["pos"]
        gpx, gpy = g["prev"]
        same_tile = (px == gx and py == gy)
        swapped = (px == gpx and py == gpy and ppx == gx and ppy == gy)
        if not (same_tile or swapped):
            continue

        if mode == "frightened":
            g["mode"] = "eaten"
            g["eaten_timer"] = 0
            bonus = 200 * (1 << state["ghost_combo"])
            if bonus > 1600:
                bonus = 1600
            state["ghost_combo"] += 1
            _add_score(state, bonus)
            eaten_ghosts.append(g["id"])
        else:
            caught = True
            break

    return caught, eaten_ghosts


def step_game(state, new_dir=None, rng=None):
    """Advance simulation by one tick and return an incremental render summary."""
    if new_dir is not None:
        queue_direction(state, new_dir)

    if state["game_over"] or state["round_cleared"]:
        return {
            "active": False,
            "dirty": [],
            "ate_pellet": False,
            "ate_power": False,
            "eaten_ghosts": [],
            "lost_life": False,
            "round_cleared": state["round_cleared"],
            "game_over": state["game_over"],
            "hud_changed": False,
        }

    state["tick"] += 1
    old_score = state["score"]
    old_lives = state["lives"]
    old_mode = "FRIGHT" if state["fright_ticks"] > 0 else state["global_mode"].upper()

    dirty = []
    grid = state["grid"]
    px, py = state["pac_pos"]
    state["pac_prev"] = (px, py)

    # 1. Move Pac-Man using queued turn if valid, else current direction
    nd = state["next_dir"]
    moved_pac = False
    if nd is not None:
        tx, ty = wrap_step(px, py, nd)
        if is_walkable_for_pacman(grid, tx, ty):
            state["pac_dir"] = nd
            state["next_dir"] = None
            state["pac_pos"] = (tx, ty)
            moved_pac = True

    if not moved_pac and state["pac_dir"] != DIR_NONE:
        tx, ty = wrap_step(px, py, state["pac_dir"])
        if is_walkable_for_pacman(grid, tx, ty):
            state["pac_pos"] = (tx, ty)
            moved_pac = True

    if state["pac_prev"] not in dirty:
        dirty.append(state["pac_prev"])

    # 2. Eat pellet / power pellet at Pac-Man's new tile
    nx, ny = state["pac_pos"]
    tile = get_tile(grid, nx, ny)
    ate_pellet = False
    ate_power = False
    if tile == TILE_PELLET:
        set_tile(grid, nx, ny, TILE_EMPTY)
        state["pellets_left"] -= 1
        _add_score(state, PELLET_POINTS)
        ate_pellet = True
    elif tile == TILE_POWER:
        set_tile(grid, nx, ny, TILE_EMPTY)
        state["pellets_left"] -= 1
        _add_score(state, POWER_POINTS)
        ate_power = True
        state["fright_ticks"] = frightened_duration(state["level"])
        state["ghost_combo"] = 0
        ghosts = state["ghosts"]
        for idx in range(len(ghosts)):
            if ghosts[idx]["mode"] in ("scatter", "chase", "frightened"):
                ghosts[idx]["mode"] = "frightened"
        _reverse_active_ghosts(state)

    if state["pellets_left"] <= 0:
        state["round_cleared"] = True
        return {
            "active": False,
            "dirty": dirty,
            "ate_pellet": ate_pellet,
            "ate_power": ate_power,
            "eaten_ghosts": [],
            "lost_life": False,
            "round_cleared": True,
            "game_over": False,
            "hud_changed": True,
        }

    # 3. Check collision after Pac-Man steps (before ghosts step too, in case swapped? Wait:
    # simultaneous step means we move ghosts first or check swap against ghost prev!)
    # Move all ghosts and record dirty previous tiles
    ghosts = state["ghosts"]
    for idx in range(len(ghosts)):
        g = ghosts[idx]
        _step_single_ghost(state, g, rng=rng)
        if g["prev"] not in dirty:
            dirty.append(g["prev"])

    # 4. Resolve collisions (same tile or simultaneous head-on swap)
    caught, eaten_ghosts = _resolve_collisions(state)
    lost_life = False
    if caught:
        lost_life = True
        state["lives"] -= 1
        if state["lives"] <= 0:
            state["game_over"] = True
            state["reason"] = "caught"
        else:
            # Record ghost positions as dirty before resetting them
            for idx in range(len(ghosts)):
                if ghosts[idx]["pos"] not in dirty:
                    dirty.append(ghosts[idx]["pos"])
            if state["pac_pos"] not in dirty:
                dirty.append(state["pac_pos"])
            reset_positions(state)
    else:
        if not ate_power:
            _update_timers(state)

    new_mode = "FRIGHT" if state["fright_ticks"] > 0 else state["global_mode"].upper()
    hud_changed = (
        state["score"] != old_score
        or state["lives"] != old_lives
        or new_mode != old_mode
        or ate_pellet
        or ate_power
    )

    return {
        "active": not state["game_over"],
        "dirty": dirty,
        "ate_pellet": ate_pellet,
        "ate_power": ate_power,
        "eaten_ghosts": eaten_ghosts,
        "lost_life": lost_life,
        "round_cleared": False,
        "game_over": state["game_over"],
        "hud_changed": hud_changed,
    }


# ---------------------------------------------------------------------------
# Rendering (384x216 incremental flicker-free)
# ---------------------------------------------------------------------------

def _header_right_text(state):
    return "Lv:%d  Sc:%d  Best:%d" % (state["level"], state["score"], state["high_score"])


def _draw_header_right(state):
    label = _header_right_text(state)
    fill_rect(130, 2, SCREEN_W - 132, UI_HEADER_H - 4, UI_HEADER_BG)
    rx = SCREEN_W - text_pixel_width(label, "small") - 6
    if rx < 132:
        rx = 132
    draw_string(rx, 5, label, LIGHT_GRAY, "small")


def _draw_side_panels(state):
    # Left panel: Score / High / Level / Dots
    lx = 6
    lw = BOARD_X - 12
    ly = BOARD_Y
    lh = BOARD_H
    fill_rect(lx, ly, lw, lh, UI_PANEL_BG)
    draw_rect(lx, ly, lw, lh, PANEL_BORDER, 1)
    draw_string(lx + 6, ly + 8, "SCORE", CYAN, "small")
    draw_string(lx + 6, ly + 46, "BEST", CYAN, "small")
    draw_string(lx + 6, ly + 84, "LEVEL", CYAN, "small")
    draw_string(lx + 6, ly + 122, "DOTS", CYAN, "small")

    # Right panel: Lives / Mode
    rx = BOARD_X + BOARD_W + 6
    rw = SCREEN_W - rx - 6
    fill_rect(rx, ly, rw, lh, UI_PANEL_BG)
    draw_rect(rx, ly, rw, lh, PANEL_BORDER, 1)
    draw_string(rx + 6, ly + 8, "LIVES", CYAN, "small")
    draw_string(rx + 6, ly + 56, "MODE", CYAN, "small")
    draw_string(rx + 6, ly + 98, "GHOSTS", CYAN, "small")
    # Static ghost legend dots
    for idx in range(len(GHOST_SPECS)):
        gy = ly + 114 + idx * 13
        fill_rect(rx + 8, gy, 7, 7, GHOST_SPECS[idx][2])
        draw_string(rx + 19, gy - 1, GHOST_SPECS[idx][1][:6].upper(), LIGHT_GRAY, "small")

    _update_side_values(state)


def _update_side_values(state, cache=None):
    lx = 6
    lw = BOARD_X - 12
    ly = BOARD_Y

    if cache is None or cache.get("score") != state["score"]:
        fill_rect(lx + 4, ly + 20, lw - 8, 14, UI_PANEL_BG)
        draw_string(lx + 6, ly + 21, str(state["score"]), WHITE, "small")

    if cache is None or cache.get("high_score") != state["high_score"]:
        fill_rect(lx + 4, ly + 58, lw - 8, 14, UI_PANEL_BG)
        draw_string(lx + 6, ly + 59, str(state["high_score"]), WHITE, "small")

    if cache is None or cache.get("level") != state["level"]:
        fill_rect(lx + 4, ly + 96, lw - 8, 14, UI_PANEL_BG)
        draw_string(lx + 6, ly + 97, str(state["level"]), YELLOW, "small")

    if cache is None or cache.get("pellets_left") != state["pellets_left"]:
        fill_rect(lx + 4, ly + 134, lw - 8, 14, UI_PANEL_BG)
        draw_string(lx + 6, ly + 135, str(state["pellets_left"]), LIGHT_GRAY, "small")

    rx = BOARD_X + BOARD_W + 6
    rw = SCREEN_W - rx - 6
    if cache is None or cache.get("lives") != state["lives"]:
        fill_rect(rx + 4, ly + 22, rw - 8, 20, UI_PANEL_BG)
        shown_lives = state["lives"]
        if shown_lives > 5:
            shown_lives = 5
        for idx in range(shown_lives):
            cx = rx + 12 + idx * 13
            cy = ly + 31
            fill_circle(cx, cy, 4, PAC_COLOR)
            fill_rect(cx + 1, cy - 1, 4, 3, UI_PANEL_BG)

    if state["fright_ticks"] > 0:
        m_txt = "FRIGHT"
        m_col = CYAN
    else:
        m_txt = state["global_mode"].upper()
        m_col = YELLOW if m_txt == "SCATTER" else RED
    if cache is None or cache.get("mode") != m_txt:
        fill_rect(rx + 4, ly + 68, rw - 8, 16, UI_PANEL_BG)
        draw_string(rx + 6, ly + 70, m_txt, m_col, "small")

    if cache is not None:
        cache["score"] = state["score"]
        cache["high_score"] = state["high_score"]
        cache["level"] = state["level"]
        cache["pellets_left"] = state["pellets_left"]
        cache["lives"] = state["lives"]
        cache["mode"] = m_txt


def _is_wall_at(grid, col, row):
    if col < 0 or col >= COLS or row < 0 or row >= ROWS:
        return False
    return grid[row * COLS + col] == TILE_WALL


def _draw_wall_cell(grid, col, row):
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    fill_rect(px, py, CELL_SIZE, CELL_SIZE, WALL_FILL)
    if not _is_wall_at(grid, col, row - 1):
        fill_rect(px, py, CELL_SIZE, 2, WALL_EDGE)
    if not _is_wall_at(grid, col, row + 1):
        fill_rect(px, py + CELL_SIZE - 2, CELL_SIZE, 2, WALL_EDGE)
    if not _is_wall_at(grid, col - 1, row):
        fill_rect(px, py, 2, CELL_SIZE, WALL_EDGE)
    if not _is_wall_at(grid, col + 1, row):
        fill_rect(px + CELL_SIZE - 2, py, 2, CELL_SIZE, WALL_EDGE)


def _draw_static_cell(grid, col, row, pulse_on=True):
    """Draw the underlying static maze tile (wall, door, pellet, power, empty)."""
    t = get_tile(grid, col, row)
    if t == TILE_WALL:
        _draw_wall_cell(grid, col, row)
        return
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    fill_rect(px, py, CELL_SIZE, CELL_SIZE, PLAYFIELD_BG)
    if t == TILE_DOOR:
        fill_rect(px, py + 4, CELL_SIZE, 2, DOOR_COLOR)
    elif t == TILE_PELLET:
        fill_rect(px + 4, py + 4, 2, 2, PELLET_COLOR)
    elif t == TILE_POWER:
        rad = 3 if pulse_on else 2
        fill_circle(px + 5, py + 5, rad, POWER_COLOR)


def _draw_pacman_px(px, py, direction, mouth_open=True):
    # Fast rounded 8x8 sprite inside 10x10 cell (4 rects instead of slow fill_circle)
    fill_rect(px + 3, py + 1, 4, 8, PAC_COLOR)
    fill_rect(px + 2, py + 2, 6, 6, PAC_COLOR)
    fill_rect(px + 1, py + 3, 8, 4, PAC_COLOR)
    if mouth_open:
        if direction == DIR_RIGHT:
            fill_rect(px + 5, py + 4, 4, 2, PLAYFIELD_BG)
            fill_rect(px + 7, py + 3, 2, 4, PLAYFIELD_BG)
        elif direction == DIR_LEFT:
            fill_rect(px + 1, py + 4, 4, 2, PLAYFIELD_BG)
            fill_rect(px + 1, py + 3, 2, 4, PLAYFIELD_BG)
        elif direction == DIR_UP:
            fill_rect(px + 4, py + 1, 2, 4, PLAYFIELD_BG)
            fill_rect(px + 3, py + 1, 4, 2, PLAYFIELD_BG)
        else:
            fill_rect(px + 4, py + 5, 2, 4, PLAYFIELD_BG)
            fill_rect(px + 3, py + 7, 4, 2, PLAYFIELD_BG)


def _draw_pacman(col, row, direction, mouth_open=True):
    _draw_pacman_px(BOARD_X + col * CELL_SIZE, BOARD_Y + row * CELL_SIZE, direction, mouth_open)


def _draw_ghost_px(px, py, ghost, fright_ticks):
    mode = ghost["mode"]

    if mode == "eaten":
        fill_rect(px + 2, py + 3, 2, 2, EYE_WHITE)
        fill_rect(px + 6, py + 3, 2, 2, EYE_WHITE)
        fill_rect(px + 3, py + 4, 1, 1, EYE_PUPIL)
        fill_rect(px + 7, py + 4, 1, 1, EYE_PUPIL)
        return

    if mode == "frightened":
        flashing = fright_ticks <= 15 and (fright_ticks % 4) < 2
        body = FRIGHT_FLASH if flashing else FRIGHT_BLUE
        eye_c = RED if flashing else EYE_WHITE
        fill_rect(px + 2, py + 1, 6, 1, body)
        fill_rect(px + 1, py + 2, 8, 5, body)
        fill_rect(px + 1, py + 7, 2, 2, body)
        fill_rect(px + 4, py + 7, 2, 2, body)
        fill_rect(px + 7, py + 7, 2, 2, body)
        fill_rect(px + 3, py + 4, 1, 1, eye_c)
        fill_rect(px + 6, py + 4, 1, 1, eye_c)
        fill_rect(px + 3, py + 6, 4, 1, eye_c)
        return

    body = ghost["color"]
    fill_rect(px + 2, py + 1, 6, 1, body)
    fill_rect(px + 1, py + 2, 8, 5, body)
    fill_rect(px + 1, py + 7, 2, 2, body)
    fill_rect(px + 4, py + 7, 2, 2, body)
    fill_rect(px + 7, py + 7, 2, 2, body)
    dx, dy = ghost["dir"]
    ox = 1 if dx > 0 else 0
    oy = 1 if dy > 0 else 0
    fill_rect(px + 2, py + 3, 2, 2, EYE_WHITE)
    fill_rect(px + 6, py + 3, 2, 2, EYE_WHITE)
    fill_rect(px + 2 + ox, py + 3 + oy, 1, 1, EYE_PUPIL)
    fill_rect(px + 6 + ox, py + 3 + oy, 1, 1, EYE_PUPIL)


def _draw_ghost(ghost, fright_ticks):
    gx, gy = ghost["pos"]
    _draw_ghost_px(BOARD_X + gx * CELL_SIZE, BOARD_Y + gy * CELL_SIZE, ghost, fright_ticks)


def _interp_px(prev_pos, cur_pos, sub):
    x0, y0 = prev_pos
    x1, y1 = cur_pos
    # Snap cleanly across horizontal tunnel wraparound
    if abs(x1 - x0) > 1 or abs(y1 - y0) > 1:
        return BOARD_X + x1 * CELL_SIZE, BOARD_Y + y1 * CELL_SIZE
    px = BOARD_X + x0 * CELL_SIZE + ((x1 - x0) * CELL_SIZE * sub) // SUB_STEPS
    py = BOARD_Y + y0 * CELL_SIZE + ((y1 - y0) * CELL_SIZE * sub) // SUB_STEPS
    return px, py


def _add_px_tiles(tiles, px, py):
    c0 = (px - BOARD_X) // CELL_SIZE
    r0 = (py - BOARD_Y) // CELL_SIZE
    c1 = (px + CELL_SIZE - 1 - BOARD_X) // CELL_SIZE
    r1 = (py + CELL_SIZE - 1 - BOARD_Y) // CELL_SIZE
    for r in range(r0, r1 + 1):
        if r < 0 or r >= ROWS:
            continue
        for c in range(c0, c1 + 1):
            if 0 <= c < COLS:
                pos = (c, r)
                if pos not in tiles:
                    tiles.append(pos)


def _draw_entities(state):
    mouth_open = (state["tick"] % 2) == 0
    _draw_pacman(
        state["pac_pos"][0],
        state["pac_pos"][1],
        state["pac_dir"],
        mouth_open=mouth_open,
    )
    ghosts = state["ghosts"]
    for idx in range(len(ghosts)):
        _draw_ghost(ghosts[idx], state["fright_ticks"])


def _draw_maze_only(state):
    """Redraw all maze tiles and sprites without clearing the whole screen."""
    grid = state["grid"]
    pulse_on = (state["tick"] % 4) < 2
    for r in range(ROWS):
        for c in range(COLS):
            _draw_static_cell(grid, c, r, pulse_on=pulse_on)
    _draw_entities(state)


def _draw_initial_board(state):
    """Draw the static header, status bar, side panels, maze, and entities once."""
    clear_screen(BG_COLOR)
    draw_header("PAC-MAN", _header_right_text(state))
    draw_status_bar("D-Pad:Steer  OK:Start  BACK:Pause")
    draw_rect(BOARD_X - 2, BOARD_Y - 2, BOARD_W + 4, BOARD_H + 4, PANEL_BORDER, 2)
    _draw_side_panels(state)
    _draw_maze_only(state)
    show_screen()


def _draw_step(state, step_res, hud_cache=None):
    """Incrementally redraw only changed tiles and updated HUD fields."""
    grid = state["grid"]
    pulse_on = (state["tick"] % 4) < 2

    to_refresh = list(step_res["dirty"])
    if state["pac_pos"] not in to_refresh:
        to_refresh.append(state["pac_pos"])
    ghosts = state["ghosts"]
    for idx in range(len(ghosts)):
        gp = ghosts[idx]["pos"]
        if gp not in to_refresh:
            to_refresh.append(gp)

    for idx in range(len(to_refresh)):
        c, r = to_refresh[idx]
        _draw_static_cell(grid, c, r, pulse_on=pulse_on)

    # Pulse only the 4 known power-pellet coordinates if still present
    for idx in range(len(POWER_COORDS)):
        c, r = POWER_COORDS[idx]
        if grid[r * COLS + c] == TILE_POWER:
            _draw_static_cell(grid, c, r, pulse_on=pulse_on)

    _draw_entities(state)

    if step_res["hud_changed"]:
        _draw_header_right(state)
        _update_side_values(state, hud_cache)

    show_screen()


def _draw_subframe(state, prev_pac, prev_ghosts, prev_drawn_px, sub, pulse_on):
    """Draw smooth sub-tile interpolated positions for Pac-Man and all ghosts."""
    grid = state["grid"]
    tiles = []
    for idx in range(len(prev_drawn_px)):
        px, py = prev_drawn_px[idx]
        _add_px_tiles(tiles, px, py)

    pac_px, pac_py = _interp_px(prev_pac, state["pac_pos"], sub)
    _add_px_tiles(tiles, pac_px, pac_py)

    ghosts = state["ghosts"]
    g_pxs = []
    for idx in range(len(ghosts)):
        gx, gy = _interp_px(prev_ghosts[idx], ghosts[idx]["pos"], sub)
        g_pxs.append((gx, gy))
        _add_px_tiles(tiles, gx, gy)

    for idx in range(len(tiles)):
        c, r = tiles[idx]
        _draw_static_cell(grid, c, r, pulse_on=pulse_on)

    mouth_open = (sub <= 2) if (state["tick"] % 2 == 0) else (sub >= 3)
    _draw_pacman_px(pac_px, pac_py, state["pac_dir"], mouth_open=mouth_open)
    for idx in range(len(ghosts)):
        gx, gy = g_pxs[idx]
        _draw_ghost_px(gx, gy, ghosts[idx], state["fright_ticks"])

    new_drawn = [(pac_px, pac_py)]
    for idx in range(len(g_pxs)):
        new_drawn.append(g_pxs[idx])
    return new_drawn


def _restore_playfield(state):
    """Redraw playfield area, border, and side panels without clear_screen()."""
    fill_rect(0, BOARD_Y - 4, SCREEN_W, BOARD_H + 8, BG_COLOR)
    draw_rect(BOARD_X - 2, BOARD_Y - 2, BOARD_W + 4, BOARD_H + 4, PANEL_BORDER, 2)
    _draw_side_panels(state)
    _draw_maze_only(state)
    _draw_header_right(state)


def _show_ready_prompt(state):
    """Display READY banner over the drawn board and wait for OK/EXE or BACK."""
    draw_popup(
        "PAC-MAN",
        ["Eat all dots & power pellets!", "OK / EXE: Start", "BACK: Exit"],
        border_color=YELLOW,
    )
    show_screen()
    while True:
        k = wait_key()
        if is_confirm_key(k):
            _restore_playfield(state)
            show_screen()
            return True
        if is_back_key(k):
            return False


def _show_pause_menu():
    """Display Pause popup. Returns 'resume', 'restart', or 'exit'."""
    draw_popup(
        "PAUSED",
        ["OK: Resume", "EXE: Restart", "BACK: Exit"],
        border_color=CYAN,
    )
    show_screen()
    while True:
        k = wait_key()
        if k == KEY_NONE:
            continue
        if is_back_key(k):
            return "exit"
        if is_confirm_key(k):
            if k == KEY_EXE:
                return "restart"
            return "resume"


def _poll_steering(state):
    """Poll queued keys and live held direction. Returns None, 'exit', 'restart', or 'resumed'."""
    held = get_held_key()
    if held in KEY_TO_DIR:
        queue_direction(state, KEY_TO_DIR[held])
    for _ in range(8):
        k = get_key()
        if k == KEY_NONE:
            break
        if is_back_key(k):
            choice = _show_pause_menu()
            if choice == "exit":
                return "exit"
            if choice == "restart":
                return "restart"
            _restore_playfield(state)
            show_screen()
            return "resumed"
        if k in KEY_TO_DIR:
            queue_direction(state, KEY_TO_DIR[k])
    return None


def _entity_px_list(state):
    res = [(BOARD_X + state["pac_pos"][0] * CELL_SIZE, BOARD_Y + state["pac_pos"][1] * CELL_SIZE)]
    ghosts = state["ghosts"]
    for idx in range(len(ghosts)):
        gp = ghosts[idx]["pos"]
        res.append((BOARD_X + gp[0] * CELL_SIZE, BOARD_Y + gp[1] * CELL_SIZE))
    return res


def _play_loop(state):
    """Run active gameplay loop with smooth sub-tile interpolation."""
    last_tick = ticks_ms()
    hud_cache = {}
    _update_side_values(state, hud_cache)
    drawn_px = _entity_px_list(state)
    last_pulse = (state["tick"] % 4) < 2

    while not state["game_over"]:
        act = _poll_steering(state)
        if act == "exit" or act == "restart":
            return act
        if act == "resumed":
            drawn_px = _entity_px_list(state)
            last_tick = ticks_ms()

        interval = tick_interval_ms(state["level"])
        now = ticks_ms()
        if ticks_diff(now, last_tick) >= interval:
            last_tick = now
            prev_pac = state["pac_pos"]
            prev_ghosts = []
            for idx in range(len(state["ghosts"])):
                prev_ghosts.append(state["ghosts"][idx]["pos"])

            res = step_game(state)
            if res["round_cleared"]:
                _draw_step(state, res, hud_cache)
                advance_level(state)
                _draw_header_right(state)
                _draw_side_panels(state)
                _update_side_values(state, hud_cache)
                _draw_maze_only(state)
                show_screen()
                drawn_px = _entity_px_list(state)
                last_tick = ticks_ms()
            elif state["game_over"]:
                return "gameover"
            elif res["lost_life"] or is_headless():
                _draw_step(state, res, hud_cache)
                drawn_px = _entity_px_list(state)
            else:
                pulse_on = (state["tick"] % 4) < 2
                sub_ms = interval // SUB_STEPS
                if sub_ms < 12:
                    sub_ms = 12
                for sub in range(1, SUB_STEPS + 1):
                    sub_t0 = ticks_ms()
                    act = _poll_steering(state)
                    if act == "exit" or act == "restart":
                        return act
                    if act == "resumed":
                        drawn_px = _entity_px_list(state)
                        break
                    drawn_px = _draw_subframe(
                        state, prev_pac, prev_ghosts, drawn_px, sub, pulse_on
                    )
                    if sub == SUB_STEPS:
                        if pulse_on != last_pulse:
                            last_pulse = pulse_on
                            grid = state["grid"]
                            for pidx in range(len(POWER_COORDS)):
                                pc, pr = POWER_COORDS[pidx]
                                if grid[pr * COLS + pc] == TILE_POWER:
                                    _draw_static_cell(grid, pc, pr, pulse_on=pulse_on)
                        if res["hud_changed"]:
                            _draw_header_right(state)
                            _update_side_values(state, hud_cache)
                    show_screen()
                    if sub < SUB_STEPS:
                        elapsed = ticks_diff(ticks_ms(), sub_t0)
                        if elapsed < sub_ms:
                            sleep_ms(sub_ms - elapsed)
                last_tick = ticks_ms()
        else:
            sleep_ms(8)
    return "gameover"


def main():
    """Run the Pac-Man game loop until the player exits via BACK."""
    high_score = 0
    while True:
        state = new_game(high_score=high_score)
        _draw_initial_board(state)
        if not _show_ready_prompt(state):
            return
        action = _play_loop(state)
        if state["high_score"] > high_score:
            high_score = state["high_score"]
        if action == "exit":
            return
        if action == "restart":
            continue
        score_text = "Score: %d   Best: %d" % (state["score"], high_score)
        if not show_game_over("GAME OVER", score_text):
            return


if __name__ == "__main__":
    main()
