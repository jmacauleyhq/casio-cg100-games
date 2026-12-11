# games/pong/main.py — 2P Local Duel & Solo Wall-Rally Pong for Casio fx-CG100

import math
import random

from shared.display import (
    SCREEN_W,
    WHITE,
    RED,
    YELLOW,
    CYAN,
    ORANGE,
    DARK_GRAY,
    BG_COLOR,
    fill_rect,
    draw_string,
    clear_screen,
    show_screen,
)
from shared.input import (
    KEY_NONE,
    KEY_UP,
    KEY_DOWN,
    KEY_P2_UP,
    KEY_P2_DOWN,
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
    text_pixel_width,
    draw_header,
    draw_status_bar,
    draw_popup,
    run_menu,
    show_game_over,
)

MODE_DUEL = "duel"
MODE_SOLO = "solo"

WIN_SCORE = 7

# Court dimensions inside 384x216 display
COURT_X = 8
COURT_W = 368
COURT_Y = UI_HEADER_H + 4
COURT_BOTTOM = 216 - UI_STATUS_H - 4
COURT_H = COURT_BOTTOM - COURT_Y
WALL_THICKNESS = 2
RIGHT_WALL_X = COURT_X + COURT_W

# Center dashed net
NET_X = COURT_X + COURT_W // 2 - 1
NET_W = 2
NET_DASH = 6
NET_GAP = 6

# Paddles & ball geometry
PADDLE_W = 6
PADDLE_H = 34
P1_X = COURT_X + 8
P2_X = COURT_X + COURT_W - 8 - PADDLE_W
PADDLE_STEP = 10

BALL_SIZE = 6

# Physics constants (pixels per tick at TICK_MS)
_DEG_TO_RAD = 3.141592653589793 / 180.0
TICK_MS = 25
BASE_BALL_SPEED = 3.2
SPEED_INC = 0.22
MAX_BALL_SPEED = 6.5
MAX_BOUNCE_RAD = 52 * _DEG_TO_RAD

# Colors
PLAYFIELD_BG = (12, 16, 24)
WALL_COLOR = (90, 140, 210)
SOLO_WALL_COLOR = ORANGE
NET_COLOR = (55, 70, 96)
P1_COLOR = CYAN
P2_COLOR = RED
PADDLE_HILIGHT = WHITE
BALL_COLOR = YELLOW


def clamp_paddle_y(y):
    """Clamp paddle top y strictly within the playable court bounds."""
    min_y = COURT_Y
    max_y = COURT_BOTTOM - PADDLE_H
    if y < min_y:
        return min_y
    if y > max_y:
        return max_y
    return int(y)


def new_game(mode=MODE_DUEL, target_score=None, best_rally=0, rng=None):
    """Create and return a fresh Pong state dictionary."""
    if mode not in (MODE_DUEL, MODE_SOLO):
        mode = MODE_DUEL
    if target_score is None:
        target_score = WIN_SCORE
    mid_pad_y = clamp_paddle_y(COURT_Y + (COURT_H - PADDLE_H) // 2)
    ball_x = float(COURT_X + (COURT_W - BALL_SIZE) // 2)
    ball_y = float(COURT_Y + (COURT_H - BALL_SIZE) // 2)
    r_mod = rng if rng is not None else random
    serve_dir = 1 if mode == MODE_SOLO else (1 if r_mod.randint(0, 1) == 1 else -1)
    return {
        "mode": mode,
        "target_score": int(target_score),
        "p1_y": mid_pad_y,
        "p2_y": mid_pad_y,
        "ball_x": ball_x,
        "ball_y": ball_y,
        "ball_vx": 0.0,
        "ball_vy": 0.0,
        "speed": BASE_BALL_SPEED,
        "serving": True,
        "serve_dir": serve_dir,
        "p1_score": 0,
        "p2_score": 0,
        "rally": 0,
        "best_rally": int(best_rally),
        "game_over": False,
        "winner": 0,
    }


def reset_ball(state, serve_dir=1):
    """Center the ball and enter serve-ready pause state."""
    state["ball_x"] = float(COURT_X + (COURT_W - BALL_SIZE) // 2)
    state["ball_y"] = float(COURT_Y + (COURT_H - BALL_SIZE) // 2)
    state["ball_vx"] = 0.0
    state["ball_vy"] = 0.0
    state["speed"] = BASE_BALL_SPEED
    state["serving"] = True
    state["serve_dir"] = 1 if serve_dir >= 0 else -1


def launch_serve(state, rng=None):
    """Launch the ball from the center if currently waiting to serve."""
    if not state["serving"] or state["game_over"]:
        return False
    r_mod = rng if rng is not None else random
    # Pick a gentle non-zero vertical angle between 12 and 28 degrees
    deg = r_mod.randint(12, 28)
    if r_mod.randint(0, 1) == 0:
        deg = -deg
    rad = deg * _DEG_TO_RAD
    spd = BASE_BALL_SPEED
    state["speed"] = spd
    state["ball_vx"] = state["serve_dir"] * spd * math.cos(rad)
    state["ball_vy"] = spd * math.sin(rad)
    state["serving"] = False
    return True


def move_paddle(state, player, delta_y):
    """Move player 1 or 2 paddle vertically and clamp to court bounds."""
    if player == 1:
        old_y = state["p1_y"]
        new_y = clamp_paddle_y(old_y + delta_y)
        state["p1_y"] = new_y
        return new_y != old_y
    if player == 2 and state["mode"] == MODE_DUEL:
        old_y = state["p2_y"]
        new_y = clamp_paddle_y(old_y + delta_y)
        state["p2_y"] = new_y
        return new_y != old_y
    return False


def handle_gameplay_key(state, key):
    """Apply a single keypad input to paddles or serve launch. Returns True if handled."""
    if key == KEY_UP:
        move_paddle(state, 1, -PADDLE_STEP)
        return True
    if key == KEY_DOWN:
        move_paddle(state, 1, PADDLE_STEP)
        return True
    if key == KEY_P2_UP:
        if state["mode"] == MODE_DUEL:
            move_paddle(state, 2, -PADDLE_STEP)
            return True
        return False
    if key == KEY_P2_DOWN:
        if state["mode"] == MODE_DUEL:
            move_paddle(state, 2, PADDLE_STEP)
            return True
        return False
    if is_confirm_key(key):
        if state["serving"] and not state["game_over"]:
            launch_serve(state)
            return True
        return False
    return False


def _paddle_deflect(state, paddle_y, facing_right):
    """Reflect ball off a paddle with hit-offset angle deflection and slight speed-up."""
    ball_cy = state["ball_y"] + BALL_SIZE * 0.5
    pad_cy = paddle_y + PADDLE_H * 0.5
    rel = (ball_cy - pad_cy) / (PADDLE_H * 0.5)
    if rel < -1.0:
        rel = -1.0
    elif rel > 1.0:
        rel = 1.0

    angle = rel * MAX_BOUNCE_RAD
    spd = state["speed"] + SPEED_INC
    if spd > MAX_BALL_SPEED:
        spd = MAX_BALL_SPEED
    state["speed"] = spd

    vx = spd * math.cos(angle)
    vy = spd * math.sin(angle)
    state["ball_vx"] = vx if facing_right else -vx
    state["ball_vy"] = vy


def step_ball(state):
    """Advance ball physics by one tick and return an event string."""
    if state["game_over"] or state["serving"]:
        return "idle"

    prev_x = state["ball_x"]
    prev_y = state["ball_y"]
    nx = prev_x + state["ball_vx"]
    ny = prev_y + state["ball_vy"]

    event = "move"

    # Top and bottom wall bounce
    if ny < COURT_Y:
        ny = COURT_Y + (COURT_Y - ny)
        if ny > COURT_BOTTOM - BALL_SIZE:
            ny = float(COURT_BOTTOM - BALL_SIZE)
        state["ball_vy"] = abs(state["ball_vy"])
        event = "wall"
    elif ny + BALL_SIZE > COURT_BOTTOM:
        max_y = COURT_BOTTOM - BALL_SIZE
        ny = max_y - (ny - max_y)
        if ny < COURT_Y:
            ny = float(COURT_Y)
        state["ball_vy"] = -abs(state["ball_vy"])
        event = "wall"

    state["ball_y"] = ny

    # Left paddle (P1) swept collision when moving left
    p1_face = float(P1_X + PADDLE_W)
    if state["ball_vx"] < 0.0 and prev_x + BALL_SIZE > P1_X and nx <= p1_face and prev_x >= P1_X:
        if ny + BALL_SIZE >= state["p1_y"] and ny <= state["p1_y"] + PADDLE_H:
            nx = p1_face
            state["ball_x"] = nx
            _paddle_deflect(state, state["p1_y"], True)
            if state["mode"] == MODE_SOLO:
                state["rally"] += 1
                if state["rally"] > state["best_rally"]:
                    state["best_rally"] = state["rally"]
            return "hit_p1"

    # Right side: P2 paddle in duel mode, or solid wall in solo mode
    if state["mode"] == MODE_DUEL:
        p2_face = float(P2_X)
        if (
            state["ball_vx"] > 0.0
            and prev_x < P2_X + PADDLE_W
            and nx + BALL_SIZE >= p2_face
            and prev_x + BALL_SIZE <= P2_X + PADDLE_W
        ):
            if ny + BALL_SIZE >= state["p2_y"] and ny <= state["p2_y"] + PADDLE_H:
                nx = p2_face - BALL_SIZE
                state["ball_x"] = nx
                _paddle_deflect(state, state["p2_y"], False)
                return "hit_p2"
    else:
        if state["ball_vx"] > 0.0 and nx + BALL_SIZE >= RIGHT_WALL_X:
            nx = float(RIGHT_WALL_X - BALL_SIZE)
            state["ball_x"] = nx
            state["ball_vx"] = -abs(state["ball_vx"])
            return "wall_right"

    # Goal / miss check
    if nx + BALL_SIZE <= COURT_X:
        if state["mode"] == MODE_DUEL:
            state["p2_score"] += 1
            if state["p2_score"] >= state["target_score"]:
                state["game_over"] = True
                state["winner"] = 2
                state["ball_x"] = float(COURT_X)
                return "win_p2"
            reset_ball(state, serve_dir=-1)
            return "score_p2"
        else:
            state["rally"] = 0
            reset_ball(state, serve_dir=1)
            return "miss_solo"

    if state["mode"] == MODE_DUEL and nx >= COURT_X + COURT_W:
        state["p1_score"] += 1
        if state["p1_score"] >= state["target_score"]:
            state["game_over"] = True
            state["winner"] = 1
            state["ball_x"] = float(COURT_X + COURT_W - BALL_SIZE)
            return "win_p1"
        reset_ball(state, serve_dir=1)
        return "score_p1"

    state["ball_x"] = nx
    return event


def _is_net_y(py):
    if py < COURT_Y or py >= COURT_BOTTOM:
        return False
    return ((py - COURT_Y) % (NET_DASH + NET_GAP)) < NET_DASH


def _restore_net_in_rect(rx, ry, rw, rh):
    x0 = rx if rx > NET_X else NET_X
    x1 = rx + rw
    if x1 > NET_X + NET_W:
        x1 = NET_X + NET_W
    if x0 >= x1:
        return
    y0 = ry if ry > COURT_Y else COURT_Y
    y1 = ry + rh
    if y1 > COURT_BOTTOM:
        y1 = COURT_BOTTOM
    w = x1 - x0
    for py in range(y0, y1):
        if _is_net_y(py):
            fill_rect(x0, py, w, 1, NET_COLOR)


def _draw_net():
    y = COURT_Y
    while y < COURT_BOTTOM:
        h = NET_DASH
        if y + h > COURT_BOTTOM:
            h = COURT_BOTTOM - y
        fill_rect(NET_X, y, NET_W, h, NET_COLOR)
        y += NET_DASH + NET_GAP


def _draw_paddle(x, y, color):
    fill_rect(x, y, PADDLE_W, PADDLE_H, color)
    fill_rect(x + 1, y + 2, 1, PADDLE_H - 4, PADDLE_HILIGHT)


def _erase_paddle_diff(x, old_y, new_y):
    if new_y > old_y:
        h = new_y - old_y
        if h > PADDLE_H:
            h = PADDLE_H
        fill_rect(x, old_y, PADDLE_W, h, PLAYFIELD_BG)
    elif new_y < old_y:
        h = old_y - new_y
        if h > PADDLE_H:
            h = PADDLE_H
        fill_rect(x, old_y + PADDLE_H - h, PADDLE_W, h, PLAYFIELD_BG)


def _draw_ball(bx, by):
    fill_rect(bx, by, BALL_SIZE, BALL_SIZE, BALL_COLOR)


def _hud_score_text(state):
    if state["mode"] == MODE_DUEL:
        return "P1:%d  P2:%d  Goal:%d" % (
            state["p1_score"],
            state["p2_score"],
            state["target_score"],
        )
    return "Rally:%d  Best:%d" % (state["rally"], state["best_rally"])


def _draw_header_score(state):
    label = _hud_score_text(state)
    fill_rect(120, 2, SCREEN_W - 122, UI_HEADER_H - 4, UI_HEADER_BG)
    rx = SCREEN_W - text_pixel_width(label, "small") - 6
    if rx < 122:
        rx = 122
    draw_string(rx, 5, label, YELLOW, "small")


def _status_text(state):
    if state["mode"] == MODE_DUEL:
        if state["serving"]:
            return "OK:Serve  UP/DN:P1  I/K:P2  BACK:Pause"
        return "UP/DN:P1  I/K:P2  BACK:Pause"
    if state["serving"]:
        return "OK:Serve  UP/DN:Move  BACK:Pause"
    return "UP/DN:Move  BACK:Pause"


def draw_static_court(state):
    """Draw the static court, walls, net, HUD, paddles, and ball once."""
    clear_screen(BG_COLOR)
    title = "PONG - 2P" if state["mode"] == MODE_DUEL else "PONG - SOLO"
    draw_header(title)
    _draw_header_score(state)
    draw_status_bar(_status_text(state))

    # Top and bottom walls
    wall_w = COURT_W + 4
    fill_rect(COURT_X - 2, COURT_Y - WALL_THICKNESS, wall_w, WALL_THICKNESS, WALL_COLOR)
    fill_rect(COURT_X - 2, COURT_BOTTOM, wall_w, WALL_THICKNESS, WALL_COLOR)

    # Playfield
    fill_rect(COURT_X, COURT_Y, COURT_W, COURT_H, PLAYFIELD_BG)

    # Solid bounce wall on right in solo mode
    if state["mode"] == MODE_SOLO:
        fill_rect(RIGHT_WALL_X, COURT_Y - WALL_THICKNESS, 4, COURT_H + WALL_THICKNESS * 2, SOLO_WALL_COLOR)
    else:
        fill_rect(COURT_X - 2, COURT_Y, 2, COURT_H, DARK_GRAY)
        fill_rect(RIGHT_WALL_X, COURT_Y, 2, COURT_H, DARK_GRAY)

    _draw_net()

    _draw_paddle(P1_X, state["p1_y"], P1_COLOR)
    if state["mode"] == MODE_DUEL:
        _draw_paddle(P2_X, state["p2_y"], P2_COLOR)

    bx = int(round(state["ball_x"]))
    by = int(round(state["ball_y"]))
    _draw_ball(bx, by)
    show_screen()

    return {
        "p1_y": state["p1_y"],
        "p2_y": state["p2_y"],
        "ball_x": bx,
        "ball_y": by,
        "p1_score": state["p1_score"],
        "p2_score": state["p2_score"],
        "rally": state["rally"],
        "best_rally": state["best_rally"],
        "serving": state["serving"],
    }


def draw_frame(state, rendered):
    """Incrementally erase and redraw only changed paddles, ball, and HUD."""
    bx = int(round(state["ball_x"]))
    by = int(round(state["ball_y"]))
    if bx < COURT_X:
        bx = COURT_X
    elif bx > RIGHT_WALL_X - BALL_SIZE:
        bx = RIGHT_WALL_X - BALL_SIZE
    if by < COURT_Y:
        by = COURT_Y
    elif by > COURT_BOTTOM - BALL_SIZE:
        by = COURT_BOTTOM - BALL_SIZE

    old_bx = rendered["ball_x"]
    old_by = rendered["ball_y"]
    ball_moved = bx != old_bx or by != old_by
    p1_moved = state["p1_y"] != rendered["p1_y"]
    p2_moved = state["mode"] == MODE_DUEL and state["p2_y"] != rendered["p2_y"]
    score_changed = (
        state["p1_score"] != rendered["p1_score"]
        or state["p2_score"] != rendered["p2_score"]
        or state["rally"] != rendered["rally"]
        or state["best_rally"] != rendered["best_rally"]
    )
    serve_changed = state["serving"] != rendered["serving"]

    if not (ball_moved or p1_moved or p2_moved or score_changed or serve_changed):
        return False

    if ball_moved:
        fill_rect(old_bx, old_by, BALL_SIZE, BALL_SIZE, PLAYFIELD_BG)
        _restore_net_in_rect(old_bx, old_by, BALL_SIZE, BALL_SIZE)

    # Redraw P1 if it moved or if old ball clipped its column
    if p1_moved or (ball_moved and old_bx < P1_X + PADDLE_W and old_bx + BALL_SIZE > P1_X):
        if p1_moved:
            _erase_paddle_diff(P1_X, rendered["p1_y"], state["p1_y"])
            rendered["p1_y"] = state["p1_y"]
        _draw_paddle(P1_X, state["p1_y"], P1_COLOR)

    # Redraw P2 if in duel mode and it moved or old ball clipped its column
    if state["mode"] == MODE_DUEL and (
        p2_moved or (ball_moved and old_bx < P2_X + PADDLE_W and old_bx + BALL_SIZE > P2_X)
    ):
        if p2_moved:
            _erase_paddle_diff(P2_X, rendered["p2_y"], state["p2_y"])
            rendered["p2_y"] = state["p2_y"]
        _draw_paddle(P2_X, state["p2_y"], P2_COLOR)

    if ball_moved:
        _draw_ball(bx, by)
        rendered["ball_x"] = bx
        rendered["ball_y"] = by
    elif p1_moved or p2_moved:
        _draw_ball(bx, by)

    if score_changed:
        _draw_header_score(state)
        rendered["p1_score"] = state["p1_score"]
        rendered["p2_score"] = state["p2_score"]
        rendered["rally"] = state["rally"]
        rendered["best_rally"] = state["best_rally"]

    if serve_changed:
        draw_status_bar(_status_text(state))
        rendered["serving"] = state["serving"]

    show_screen()
    return True


def _pause_dialog():
    """Display pause overlay and return True to resume or False to exit to menu."""
    draw_popup(
        "PAUSED",
        ["OK / EXE : Resume", "BACK     : Exit to Menu"],
        border_color=CYAN,
    )
    show_screen()
    while True:
        k = wait_key()
        if is_confirm_key(k):
            return True
        if is_back_key(k):
            return False


def _play_loop(state, rendered):
    """Run the main Pong gameplay loop until game over or exit to menu."""
    last_tick = ticks_ms()
    while not state["game_over"]:
        for _ in range(8):
            k = get_key()
            if k == KEY_NONE:
                break
            if is_back_key(k):
                if not _pause_dialog():
                    return "menu"
                rendered = draw_static_court(state)
                last_tick = ticks_ms()
                break
            handle_gameplay_key(state, k)

        now = ticks_ms()
        if ticks_diff(now, last_tick) >= TICK_MS:
            last_tick = now
            held = get_held_key()
            if held == KEY_UP:
                move_paddle(state, 1, -5)
            elif held == KEY_DOWN:
                move_paddle(state, 1, 5)
            elif held == KEY_P2_UP and state["mode"] == MODE_DUEL:
                move_paddle(state, 2, -5)
            elif held == KEY_P2_DOWN and state["mode"] == MODE_DUEL:
                move_paddle(state, 2, 5)
            step_ball(state)
            draw_frame(state, rendered)
            if state["game_over"]:
                return "gameover"
        else:
            draw_frame(state, rendered)
            sleep_ms(5)
    return "gameover"


def main():
    """Run the Pong mode menu and gameplay loops."""
    best_rally = 0
    while True:
        choice = run_menu(
            "PONG",
            ["2-Player Local Duel", "Solo Wall-Rally"],
            subtitle="OK:Select  BACK:Exit",
        )
        if choice < 0:
            return
        mode = MODE_DUEL if choice == 0 else MODE_SOLO
        while True:
            state = new_game(mode=mode, best_rally=best_rally)
            rendered = draw_static_court(state)
            action = _play_loop(state, rendered)
            if state["best_rally"] > best_rally:
                best_rally = state["best_rally"]
            if action == "menu":
                break
            win_title = "PLAYER %d WINS!" % state["winner"]
            score_txt = "Final Score: %d - %d" % (state["p1_score"], state["p2_score"])
            if not show_game_over(win_title, score_txt, prompt="OK:Rematch  BACK:Menu"):
                break


if __name__ == "__main__":
    main()
