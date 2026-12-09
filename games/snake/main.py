# games/snake/main.py — Snake for Casio fx-CG100 MicroPython

import random

from shared.display import (
    SCREEN_W,
    BG_COLOR,
    GREEN,
    LIGHT_GRAY,
    fill_rect,
    draw_rect,
    set_pixel,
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
    is_back_key,
    get_key,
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
    show_game_over,
)

COLS = 36
ROWS = 16
CELL_SIZE = 10
BOARD_W = COLS * CELL_SIZE
BOARD_H = ROWS * CELL_SIZE
BOARD_X = (SCREEN_W - BOARD_W) // 2
BOARD_Y = UI_HEADER_H + 9

PLAYFIELD_BG = (12, 16, 24)
BORDER_COLOR = (70, 130, 200)
SNAKE_HEAD_COLOR = (110, 245, 95)
SNAKE_BODY_COLOR = (36, 175, 65)
SNAKE_EYE_COLOR = (12, 24, 16)
FOOD_COLOR = (235, 65, 55)
FOOD_HIGHLIGHT = (255, 160, 120)

BASE_TICK_MS = 150
SPEED_STEP_MS = 3
MIN_TICK_MS = 65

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


def is_opposite_dir(d1, d2):
    """Return True if direction vectors d1 and d2 are 180-degree opposites."""
    return d1[0] + d2[0] == 0 and d1[1] + d2[1] == 0


def tick_interval_ms(score):
    """Compute step interval in milliseconds, speeding up as score rises."""
    interval = BASE_TICK_MS - score * SPEED_STEP_MS
    if interval < MIN_TICK_MS:
        interval = MIN_TICK_MS
    return interval


def spawn_food(snake, cols=COLS, rows=ROWS, rng=None):
    """Return a random unoccupied (col, row) tuple, or None if board is full."""
    occupied = set(snake)
    free = []
    for r in range(rows):
        for c in range(cols):
            pos = (c, r)
            if pos not in occupied:
                free.append(pos)
    if not free:
        return None
    r_mod = rng if rng is not None else random
    idx = r_mod.randint(0, len(free) - 1)
    return free[idx]


def new_game(cols=COLS, rows=ROWS, high_score=0, rng=None):
    """Create and return a fresh Snake game state dictionary."""
    cx = cols // 2
    if cols >= 3 and cx < 2:
        cx = 2
    cy = rows // 2
    snake = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
    food = spawn_food(snake, cols, rows, rng)
    return {
        "cols": cols,
        "rows": rows,
        "snake": snake,
        "dir": DIR_RIGHT,
        "turns": [],
        "food": food,
        "score": 0,
        "high_score": high_score,
        "game_over": False,
        "won": False,
        "reason": None,
    }


def queue_direction(state, new_dir):
    """Buffer a direction turn while preventing 180-degree self-reversal."""
    if new_dir is None or state["game_over"]:
        return False
    turns = state["turns"]
    ref = turns[-1] if turns else state["dir"]
    if new_dir == ref or is_opposite_dir(new_dir, ref):
        return False
    if len(turns) < 2:
        turns.append(new_dir)
        return True
    return False


def step_snake(state, new_dir=None, rng=None):
    """Advance the snake by one grid cell and return an incremental render event dict."""
    if new_dir is not None:
        queue_direction(state, new_dir)

    if state["game_over"]:
        return {
            "alive": False,
            "ate": False,
            "won": state["won"],
            "reason": state["reason"],
            "old_head": None,
            "new_head": None,
            "popped_tail": None,
            "new_food": None,
        }

    if state["turns"]:
        state["dir"] = state["turns"].pop(0)

    snake = state["snake"]
    hx, hy = snake[0]
    dx, dy = state["dir"]
    nhx = hx + dx
    nhy = hy + dy

    if nhx < 0 or nhx >= state["cols"] or nhy < 0 or nhy >= state["rows"]:
        state["game_over"] = True
        state["reason"] = "wall"
        return {
            "alive": False,
            "ate": False,
            "won": False,
            "reason": "wall",
            "old_head": None,
            "new_head": None,
            "popped_tail": None,
            "new_food": None,
        }

    new_head = (nhx, nhy)
    ate = state["food"] is not None and new_head == state["food"]

    # On a non-growing tick, the tail cell vacates simultaneously so moving into it is legal.
    body_to_check = snake if ate else snake[:-1]
    if new_head in body_to_check:
        state["game_over"] = True
        state["reason"] = "self"
        return {
            "alive": False,
            "ate": False,
            "won": False,
            "reason": "self",
            "old_head": None,
            "new_head": None,
            "popped_tail": None,
            "new_food": None,
        }

    old_head = snake[0]
    snake.insert(0, new_head)

    if ate:
        popped_tail = None
        state["score"] += 1
        if state["score"] > state["high_score"]:
            state["high_score"] = state["score"]
        state["food"] = spawn_food(snake, state["cols"], state["rows"], rng)
        if state["food"] is None:
            state["won"] = True
            state["game_over"] = True
            state["reason"] = "win"
    else:
        popped_tail = snake.pop()

    return {
        "alive": not state["game_over"],
        "ate": ate,
        "won": state["won"],
        "reason": state["reason"],
        "old_head": old_head,
        "new_head": new_head,
        "popped_tail": popped_tail,
        "new_food": state["food"] if ate else None,
    }


def _score_label(score, high_score):
    return "Score:%d  Best:%d" % (score, high_score)


def _draw_score(score, high_score):
    label = _score_label(score, high_score)
    fill_rect(180, 2, SCREEN_W - 182, UI_HEADER_H - 4, UI_HEADER_BG)
    rx = SCREEN_W - text_pixel_width(label, "small") - 6
    if rx < 182:
        rx = 182
    draw_string(rx, 5, label, LIGHT_GRAY, "small")


def _draw_empty_cell(col, row):
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    fill_rect(px + 1, py + 1, CELL_SIZE - 2, CELL_SIZE - 2, PLAYFIELD_BG)


def _draw_body_cell(col, row):
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    fill_rect(px + 1, py + 1, CELL_SIZE - 2, CELL_SIZE - 2, SNAKE_BODY_COLOR)


def _draw_head_cell(col, row, direction):
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    fill_rect(px + 1, py + 1, CELL_SIZE - 2, CELL_SIZE - 2, SNAKE_HEAD_COLOR)
    if direction == DIR_RIGHT:
        e1 = (px + 6, py + 2)
        e2 = (px + 6, py + 6)
    elif direction == DIR_LEFT:
        e1 = (px + 2, py + 2)
        e2 = (px + 2, py + 6)
    elif direction == DIR_UP:
        e1 = (px + 2, py + 2)
        e2 = (px + 6, py + 2)
    else:
        e1 = (px + 2, py + 6)
        e2 = (px + 6, py + 6)
    set_pixel(e1[0], e1[1], SNAKE_EYE_COLOR)
    set_pixel(e2[0], e2[1], SNAKE_EYE_COLOR)


def _draw_food_cell(col, row):
    px = BOARD_X + col * CELL_SIZE
    py = BOARD_Y + row * CELL_SIZE
    fill_rect(px + 2, py + 2, CELL_SIZE - 4, CELL_SIZE - 4, FOOD_COLOR)
    fill_rect(px + 3, py + 3, 2, 2, FOOD_HIGHLIGHT)
    fill_rect(px + 4, py + 1, 2, 1, GREEN)


def _draw_initial_board(state):
    clear_screen(BG_COLOR)
    draw_header("SNAKE", _score_label(state["score"], state["high_score"]))
    draw_status_bar("D-Pad:Steer  BACK:Exit")
    draw_rect(BOARD_X - 2, BOARD_Y - 2, BOARD_W + 4, BOARD_H + 4, BORDER_COLOR, 2)
    fill_rect(BOARD_X, BOARD_Y, BOARD_W, BOARD_H, PLAYFIELD_BG)
    snake = state["snake"]
    for idx in range(1, len(snake)):
        _draw_body_cell(snake[idx][0], snake[idx][1])
    _draw_head_cell(snake[0][0], snake[0][1], state["dir"])
    if state["food"] is not None:
        _draw_food_cell(state["food"][0], state["food"][1])
    show_screen()


def _draw_step(state, step_res):
    popped = step_res["popped_tail"]
    new_head = step_res["new_head"]
    old_head = step_res["old_head"]
    if popped is not None and popped != new_head:
        _draw_empty_cell(popped[0], popped[1])
    if old_head is not None:
        _draw_body_cell(old_head[0], old_head[1])
    if new_head is not None:
        _draw_head_cell(new_head[0], new_head[1], state["dir"])
    if step_res["ate"]:
        if step_res["new_food"] is not None:
            _draw_food_cell(step_res["new_food"][0], step_res["new_food"][1])
        _draw_score(state["score"], state["high_score"])
    show_screen()


def _play_loop(state):
    last_tick = ticks_ms()
    while not state["game_over"]:
        for _ in range(8):
            k = get_key()
            if k == KEY_NONE:
                break
            if is_back_key(k):
                return "exit"
            if k in KEY_TO_DIR:
                queue_direction(state, KEY_TO_DIR[k])

        interval = tick_interval_ms(state["score"])
        now = ticks_ms()
        if ticks_diff(now, last_tick) >= interval:
            last_tick = now
            step_res = step_snake(state)
            if step_res["alive"] or step_res["won"]:
                _draw_step(state, step_res)
            if state["game_over"]:
                return "gameover"
        else:
            sleep_ms(10)
    return "gameover"


def main():
    """Run the Snake game loop until the player exits via BACK."""
    high_score = 0
    while True:
        state = new_game(high_score=high_score)
        _draw_initial_board(state)
        action = _play_loop(state)
        if state["high_score"] > high_score:
            high_score = state["high_score"]
        if action == "exit":
            return
        title = "YOU WIN!" if state["won"] else "GAME OVER"
        score_text = "Score: %d   Best: %d" % (state["score"], high_score)
        if not show_game_over(title, score_text):
            return


if __name__ == "__main__":
    main()
