# games/breakout/main.py — Breakout for Casio fx-CG100 MicroPython

import math

from shared.display import (
    SCREEN_W,
    BG_COLOR,
    WHITE,
    LIGHT_GRAY,
    fill_rect,
    draw_rect,
    fill_circle,
    draw_string,
    clear_screen,
    show_screen,
)
from shared.input import (
    KEY_NONE,
    KEY_LEFT,
    KEY_RIGHT,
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
    text_pixel_width,
    draw_header,
    draw_status_bar,
    draw_popup,
    show_game_over,
)

# Arena geometry (inside 384x216 display, between header and status bar)
ARENA_X = 12
ARENA_Y = 24
ARENA_W = 360
ARENA_H = 170
ARENA_RIGHT = ARENA_X + ARENA_W - 1
ARENA_BOTTOM = ARENA_Y + ARENA_H - 1

PLAYFIELD_BG = (12, 16, 24)
BORDER_COLOR = (70, 130, 200)

# Brick layout: 6 rows x 10 cols
BRICK_ROWS = 6
BRICK_COLS = 10
BRICK_W = 33
BRICK_H = 10
BRICK_GAP_X = 2
BRICK_GAP_Y = 2
BRICK_X0 = ARENA_X + (ARENA_W - (BRICK_COLS * BRICK_W + (BRICK_COLS - 1) * BRICK_GAP_X)) // 2
BRICK_Y0 = ARENA_Y + 14

# (fill_color, highlight_color, points) ordered top row -> bottom row
ROW_SPECS = (
    ((225, 50, 50), (255, 135, 135), 60),
    ((240, 135, 30), (255, 195, 110), 50),
    ((235, 210, 40), (255, 240, 140), 40),
    ((45, 195, 75), (130, 240, 150), 30),
    ((40, 205, 225), (140, 240, 250), 20),
    ((65, 130, 240), (145, 190, 255), 10),
)

# Paddle constants
BASE_PADDLE_W = 54
MIN_PADDLE_W = 36
PADDLE_SHRINK_PER_LEVEL = 3
PADDLE_H = 6
PADDLE_Y = ARENA_Y + ARENA_H - 12
PADDLE_STEP = 12
PADDLE_COLOR = (220, 230, 245)
PADDLE_EDGE_COLOR = (80, 175, 255)

# Ball & gameplay constants
_DEG_TO_RAD = 3.141592653589793 / 180.0
BALL_R = 3
BALL_COLOR = WHITE
BASE_BALL_SPEED = 3.2
SPEED_STEP_PER_LEVEL = 0.35
MAX_BALL_SPEED = 5.5
MAX_BOUNCE_RAD = 62 * _DEG_TO_RAD
LAUNCH_ANGLE_RAD = 25 * _DEG_TO_RAD
INITIAL_LIVES = 3
FRAME_MS = 30


def _ceil_int(val):
    i = int(val)
    return i + 1 if val > i else i


def _to_px(val):
    return int(val + 0.5)


def paddle_width_for_level(level):
    """Return paddle width for the given 1-based level."""
    w = BASE_PADDLE_W - (level - 1) * PADDLE_SHRINK_PER_LEVEL
    if w < MIN_PADDLE_W:
        w = MIN_PADDLE_W
    return w


def ball_speed_for_level(level):
    """Return ball speed (pixels/tick) for the given 1-based level."""
    spd = BASE_BALL_SPEED + (level - 1) * SPEED_STEP_PER_LEVEL
    if spd > MAX_BALL_SPEED:
        spd = MAX_BALL_SPEED
    return spd


def brick_rect(row, col):
    """Return (x, y, w, h) pixel rectangle for the brick at (row, col)."""
    x = BRICK_X0 + col * (BRICK_W + BRICK_GAP_X)
    y = BRICK_Y0 + row * (BRICK_H + BRICK_GAP_Y)
    return (x, y, BRICK_W, BRICK_H)


def brick_points(row):
    """Return point value for breaking a brick in the given row."""
    if 0 <= row < len(ROW_SPECS):
        return ROW_SPECS[row][2]
    return 10


def create_bricks(rows=BRICK_ROWS, cols=BRICK_COLS):
    """Create a fresh intact brick grid (1 = intact, 0 = broken)."""
    grid = []
    for _ in range(rows):
        grid.append([1] * cols)
    return grid


def count_bricks(bricks):
    """Return the number of intact bricks remaining in the grid."""
    total = 0
    for row in bricks:
        for cell in row:
            if cell:
                total += 1
    return total


def attach_ball(state):
    """Snap the ball centered on top of the paddle in pre-launch state."""
    state["ball_attached"] = True
    state["ball_x"] = float(state["paddle_x"] + state["paddle_w"] / 2.0)
    state["ball_y"] = float(PADDLE_Y - BALL_R - 1)
    state["vx"] = 0.0
    state["vy"] = 0.0


def new_game(high_score=0):
    """Create and return a fresh Breakout game state dictionary."""
    level = 1
    pw = paddle_width_for_level(level)
    px = ARENA_X + (ARENA_W - pw) // 2
    bricks = create_bricks()
    state = {
        "level": level,
        "score": 0,
        "high_score": high_score,
        "lives": INITIAL_LIVES,
        "bricks": bricks,
        "bricks_left": count_bricks(bricks),
        "paddle_x": px,
        "paddle_w": pw,
        "last_move_dir": 1,
        "speed": ball_speed_for_level(level),
        "ball_attached": True,
        "ball_x": 0.0,
        "ball_y": 0.0,
        "vx": 0.0,
        "vy": 0.0,
        "game_over": False,
        "reason": None,
    }
    attach_ball(state)
    return state


def move_paddle(state, dx):
    """Move paddle horizontally by dx, clamped inside arena bounds. Return True if moved."""
    if state["game_over"] or dx == 0:
        return False
    old_x = state["paddle_x"]
    new_x = old_x + int(dx)
    min_x = ARENA_X
    max_x = ARENA_X + ARENA_W - state["paddle_w"]
    if new_x < min_x:
        new_x = min_x
    elif new_x > max_x:
        new_x = max_x
    state["paddle_x"] = new_x
    if dx < 0:
        state["last_move_dir"] = -1
    elif dx > 0:
        state["last_move_dir"] = 1
    if state["ball_attached"]:
        state["ball_x"] = float(new_x + state["paddle_w"] / 2.0)
        state["ball_y"] = float(PADDLE_Y - BALL_R - 1)
    return new_x != old_x


def launch_ball(state):
    """Launch the attached ball upward. Return True if launched."""
    if state["game_over"] or not state["ball_attached"]:
        return False
    state["ball_attached"] = False
    direction = 1 if state["last_move_dir"] >= 0 else -1
    spd = state["speed"]
    state["vx"] = spd * math.sin(LAUNCH_ANGLE_RAD) * direction
    state["vy"] = -spd * math.cos(LAUNCH_ANGLE_RAD)
    return True


def _apply_paddle_bounce(state):
    """Reflect ball off paddle with horizontal angle determined by offset from center."""
    pw = state["paddle_w"]
    paddle_cx = state["paddle_x"] + pw / 2.0
    half_w = pw / 2.0
    rel = (state["ball_x"] - paddle_cx) / half_w
    if rel < -1.0:
        rel = -1.0
    elif rel > 1.0:
        rel = 1.0
    angle = rel * MAX_BOUNCE_RAD
    spd = state["speed"]
    state["vx"] = spd * math.sin(angle)
    state["vy"] = -spd * math.cos(angle)
    state["ball_y"] = float(PADDLE_Y - BALL_R - 1)


def _advance_level(state):
    """Advance to the next level with fresh bricks, higher speed, and re-attached ball."""
    state["level"] += 1
    state["speed"] = ball_speed_for_level(state["level"])
    state["paddle_w"] = paddle_width_for_level(state["level"])
    max_x = ARENA_X + ARENA_W - state["paddle_w"]
    if state["paddle_x"] > max_x:
        state["paddle_x"] = max_x
    state["bricks"] = create_bricks()
    state["bricks_left"] = count_bricks(state["bricks"])
    attach_ball(state)


def _find_hit_brick(bricks, bx, by):
    """Return (row, col, rx, ry, rw, rh) of the first intact brick overlapping the ball."""
    r = BALL_R
    for row in range(len(bricks)):
        row_cells = bricks[row]
        for col in range(len(row_cells)):
            if not row_cells[col]:
                continue
            rx, ry, rw, rh = brick_rect(row, col)
            if bx + r > rx and bx - r < rx + rw and by + r > ry and by - r < ry + rh:
                return (row, col, rx, ry, rw, rh)
    return None


def step_ball(state):
    """Advance ball physics by one tick and return an incremental render event dict."""
    old_bx = _to_px(state["ball_x"])
    old_by = _to_px(state["ball_y"])
    res = {
        "moved": False,
        "old_bx": old_bx,
        "old_by": old_by,
        "new_bx": old_bx,
        "new_by": old_by,
        "broken_bricks": [],
        "bounced_paddle": False,
        "bounced_wall": False,
        "lost_life": False,
        "level_cleared": False,
        "game_over": state["game_over"],
        "score_changed": False,
        "hud_changed": False,
    }
    if state["game_over"] or state["ball_attached"]:
        return res

    r = BALL_R
    bricks = state["bricks"]
    max_comp = max(abs(state["vx"]), abs(state["vy"]))
    steps = _ceil_int(max_comp / 2.0)
    if steps < 1:
        steps = 1

    sub_vx = state["vx"] / steps
    sub_vy = state["vy"] / steps

    for _ in range(steps):
        # 1. Horizontal movement & wall/brick checks
        state["ball_x"] += sub_vx
        bx = state["ball_x"]
        by = state["ball_y"]

        if bx - r < ARENA_X:
            state["ball_x"] = float(ARENA_X + r)
            if state["vx"] < 0:
                state["vx"] = -state["vx"]
                sub_vx = -sub_vx
            res["bounced_wall"] = True
        elif bx + r > ARENA_RIGHT:
            state["ball_x"] = float(ARENA_RIGHT - r)
            if state["vx"] > 0:
                state["vx"] = -state["vx"]
                sub_vx = -sub_vx
            res["bounced_wall"] = True

        hit = _find_hit_brick(bricks, state["ball_x"], state["ball_y"])
        if hit is not None:
            row, col, rx, ry, rw, rh = hit
            bricks[row][col] = 0
            state["bricks_left"] -= 1
            state["score"] += brick_points(row)
            if state["score"] > state["high_score"]:
                state["high_score"] = state["score"]
            res["broken_bricks"].append((row, col))
            res["score_changed"] = True
            res["hud_changed"] = True
            if sub_vx > 0:
                state["ball_x"] = float(rx - r)
            elif sub_vx < 0:
                state["ball_x"] = float(rx + rw + r)
            state["vx"] = -state["vx"]
            sub_vx = -sub_vx
            if state["bricks_left"] <= 0:
                _advance_level(state)
                res["level_cleared"] = True
                res["hud_changed"] = True
                break

        # 2. Vertical movement & ceiling/brick/paddle/bottom checks
        state["ball_y"] += sub_vy
        by = state["ball_y"]

        if by - r < ARENA_Y:
            state["ball_y"] = float(ARENA_Y + r)
            if state["vy"] < 0:
                state["vy"] = -state["vy"]
                sub_vy = -sub_vy
            res["bounced_wall"] = True

        hit = _find_hit_brick(bricks, state["ball_x"], state["ball_y"])
        if hit is not None:
            row, col, rx, ry, rw, rh = hit
            bricks[row][col] = 0
            state["bricks_left"] -= 1
            state["score"] += brick_points(row)
            if state["score"] > state["high_score"]:
                state["high_score"] = state["score"]
            res["broken_bricks"].append((row, col))
            res["score_changed"] = True
            res["hud_changed"] = True
            if sub_vy > 0:
                state["ball_y"] = float(ry - r)
            elif sub_vy < 0:
                state["ball_y"] = float(ry + rh + r)
            state["vy"] = -state["vy"]
            sub_vy = -sub_vy
            if state["bricks_left"] <= 0:
                _advance_level(state)
                res["level_cleared"] = True
                res["hud_changed"] = True
                break

        # Paddle collision (only when descending)
        if state["vy"] > 0:
            px = state["paddle_x"]
            pw = state["paddle_w"]
            bx = state["ball_x"]
            by = state["ball_y"]
            if (
                bx + r >= px
                and bx - r <= px + pw
                and by + r >= PADDLE_Y
                and by - r <= PADDLE_Y + PADDLE_H
            ):
                _apply_paddle_bounce(state)
                res["bounced_paddle"] = True
                break

        # Missed ball at bottom of arena
        if state["ball_y"] + r > ARENA_BOTTOM:
            state["lives"] -= 1
            res["lost_life"] = True
            res["hud_changed"] = True
            if state["lives"] <= 0:
                state["lives"] = 0
                state["game_over"] = True
                state["reason"] = "no_lives"
                res["game_over"] = True
            else:
                attach_ball(state)
            break

    res["new_bx"] = _to_px(state["ball_x"])
    res["new_by"] = _to_px(state["ball_y"])
    res["moved"] = (res["new_bx"] != old_bx) or (res["new_by"] != old_by)
    return res


def _hud_label(state):
    return "Lv:%d  Score:%d  Lives:%d" % (state["level"], state["score"], state["lives"])


def _draw_hud(state):
    label = _hud_label(state)
    fill_rect(120, 2, SCREEN_W - 122, UI_HEADER_H - 4, UI_HEADER_BG)
    rx = SCREEN_W - text_pixel_width(label, "small") - 6
    if rx < 122:
        rx = 122
    draw_string(rx, 5, label, LIGHT_GRAY, "small")


def _draw_brick(row, col):
    bx, by, bw, bh = brick_rect(row, col)
    color, hi, _ = ROW_SPECS[row]
    fill_rect(bx, by, bw, bh, color)
    fill_rect(bx, by, bw, 2, hi)


def _draw_all_bricks(bricks):
    for row in range(len(bricks)):
        row_cells = bricks[row]
        for col in range(len(row_cells)):
            if row_cells[col]:
                _draw_brick(row, col)


def _draw_paddle(px, pw):
    fill_rect(px, PADDLE_Y, pw, PADDLE_H, PADDLE_COLOR)
    fill_rect(px, PADDLE_Y, 4, PADDLE_H, PADDLE_EDGE_COLOR)
    fill_rect(px + pw - 4, PADDLE_Y, 4, PADDLE_H, PADDLE_EDGE_COLOR)


def _draw_ball(bx, by):
    fill_circle(bx, by, BALL_R, BALL_COLOR)


def _redraw_arena_interior(state):
    fill_rect(ARENA_X, ARENA_Y, ARENA_W, ARENA_H, PLAYFIELD_BG)
    _draw_all_bricks(state["bricks"])
    _draw_paddle(state["paddle_x"], state["paddle_w"])
    if not state["game_over"]:
        _draw_ball(_to_px(state["ball_x"]), _to_px(state["ball_y"]))


def _draw_initial_board(state):
    clear_screen(BG_COLOR)
    draw_header("BREAKOUT", _hud_label(state))
    draw_status_bar("L/R:Move  OK:Launch  BACK:Pause")
    draw_rect(ARENA_X - 2, ARENA_Y - 2, ARENA_W + 4, ARENA_H + 4, BORDER_COLOR, 2)
    _redraw_arena_interior(state)
    show_screen()


def _redraw_bricks_in_rect(bricks, x0, y0, x1, y1):
    for row in range(len(bricks)):
        row_cells = bricks[row]
        for col in range(len(row_cells)):
            if not row_cells[col]:
                continue
            rx, ry, rw, rh = brick_rect(row, col)
            if x1 > rx and x0 < rx + rw and y1 > ry and y0 < ry + rh:
                _draw_brick(row, col)


def _draw_frame(state, old_px, old_bx, old_by, step_res=None):
    if step_res is not None and step_res["level_cleared"]:
        _redraw_arena_interior(state)
        _draw_hud(state)
        show_screen()
        return

    new_px = state["paddle_x"]
    pw = state["paddle_w"]
    new_bx = _to_px(state["ball_x"])
    new_by = _to_px(state["ball_y"])
    broken = step_res["broken_bricks"] if step_res is not None else []
    lost_life = step_res["lost_life"] if step_res is not None else False
    hud_changed = step_res["hud_changed"] if step_res is not None else False
    ball_moved = (new_bx != old_bx) or (new_by != old_by)
    paddle_moved = new_px != old_px

    if not (ball_moved or paddle_moved or broken or lost_life or hud_changed):
        return

    # Erase old ball bounding box (clamped inside arena interior)
    erase_overlapped_paddle = False
    if ball_moved or lost_life:
        ex0 = old_bx - BALL_R
        ey0 = old_by - BALL_R
        ex1 = old_bx + BALL_R + 1
        ey1 = old_by + BALL_R + 1
        if ex0 < ARENA_X:
            ex0 = ARENA_X
        if ey0 < ARENA_Y:
            ey0 = ARENA_Y
        if ex1 > ARENA_RIGHT + 1:
            ex1 = ARENA_RIGHT + 1
        if ey1 > ARENA_BOTTOM + 1:
            ey1 = ARENA_BOTTOM + 1
        if ex1 > ex0 and ey1 > ey0:
            fill_rect(ex0, ey0, ex1 - ex0, ey1 - ey0, PLAYFIELD_BG)
            _redraw_bricks_in_rect(state["bricks"], ex0, ey0, ex1, ey1)
            if ey1 > PADDLE_Y and ey0 < PADDLE_Y + PADDLE_H:
                erase_overlapped_paddle = True

    for row, col in broken:
        rx, ry, rw, rh = brick_rect(row, col)
        fill_rect(rx, ry, rw, rh, PLAYFIELD_BG)

    if paddle_moved:
        fill_rect(old_px, PADDLE_Y, pw, PADDLE_H, PLAYFIELD_BG)
        _draw_paddle(new_px, pw)
    elif erase_overlapped_paddle:
        _draw_paddle(new_px, pw)

    if not state["game_over"]:
        _draw_ball(new_bx, new_by)

    if hud_changed:
        _draw_hud(state)

    show_screen()


def _pause_menu(state):
    """Display pause dialog. Return True to resume, False to exit."""
    draw_popup("PAUSED", ["Score: %d" % state["score"], "", "OK:Resume  BACK:Exit"])
    show_screen()
    while True:
        k = wait_key()
        if is_confirm_key(k):
            _redraw_arena_interior(state)
            _draw_hud(state)
            show_screen()
            return True
        if is_back_key(k):
            return False


def _play_loop(state):
    last_tick = ticks_ms()
    while not state["game_over"]:
        old_px = state["paddle_x"]
        old_bx = _to_px(state["ball_x"])
        old_by = _to_px(state["ball_y"])
        moved_or_launched = False

        for _ in range(8):
            k = get_key()
            if k == KEY_NONE:
                break
            if is_back_key(k):
                if not _pause_menu(state):
                    return "exit"
                last_tick = ticks_ms()
                old_px = state["paddle_x"]
                old_bx = _to_px(state["ball_x"])
                old_by = _to_px(state["ball_y"])
            elif k == KEY_LEFT:
                if move_paddle(state, -PADDLE_STEP):
                    moved_or_launched = True
            elif k == KEY_RIGHT:
                if move_paddle(state, PADDLE_STEP):
                    moved_or_launched = True
            elif is_confirm_key(k):
                if launch_ball(state):
                    moved_or_launched = True

        now = ticks_ms()
        if ticks_diff(now, last_tick) >= FRAME_MS:
            last_tick = now
            held = get_held_key()
            if held == KEY_LEFT:
                move_paddle(state, -6)
            elif held == KEY_RIGHT:
                move_paddle(state, 6)
            step_res = step_ball(state)
            _draw_frame(state, old_px, old_bx, old_by, step_res)
            if state["game_over"]:
                return "gameover"
        else:
            if moved_or_launched:
                _draw_frame(state, old_px, old_bx, old_by, None)
            sleep_ms(8)
    return "gameover"


def main():
    """Run the Breakout game loop until the player exits via BACK."""
    high_score = 0
    while True:
        state = new_game(high_score=high_score)
        _draw_initial_board(state)
        action = _play_loop(state)
        if state["high_score"] > high_score:
            high_score = state["high_score"]
        if action == "exit":
            return
        score_text = "Score: %d   Best: %d" % (state["score"], high_score)
        if not show_game_over("GAME OVER", score_text):
            return


if __name__ == "__main__":
    main()
