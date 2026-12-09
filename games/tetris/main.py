# games/tetris/main.py — Classic Tetris for Casio fx-CG100 MicroPython

import random

from shared.display import (
    SCREEN_W,
    WHITE,
    RED,
    GREEN,
    BLUE,
    YELLOW,
    CYAN,
    MAGENTA,
    ORANGE,
    DARK_GRAY,
    LIGHT_GRAY,
    BG_COLOR,
    set_pixel,
    fill_rect,
    draw_hline,
    draw_vline,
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
    is_back_key,
    get_key,
    sleep_ms,
    ticks_ms,
    ticks_diff,
)
from shared.ui import (
    UI_HEADER_BG,
    UI_PANEL_BG,
    draw_status_bar,
    draw_box,
    show_game_over,
)

BOARD_W = 10
BOARD_H = 20

CELL_SIZE = 9
WELL_X = 90
WELL_Y = 18
WELL_W = BOARD_W * CELL_SIZE
WELL_H = BOARD_H * CELL_SIZE
WELL_BG = (12, 15, 22)
GRID_DOT = (30, 36, 50)

PIECES = ("I", "O", "T", "S", "Z", "J", "L")
PIECE_IDS = {
    "I": 1,
    "O": 2,
    "T": 3,
    "S": 4,
    "Z": 5,
    "J": 6,
    "L": 7,
}
PIECE_COLORS = {
    1: CYAN,
    2: YELLOW,
    3: MAGENTA,
    4: GREEN,
    5: RED,
    6: BLUE,
    7: ORANGE,
}

# 4 clockwise rotations per tetromino as (dx, dy) offsets
SHAPES = {
    "I": (
        ((0, 0), (1, 0), (2, 0), (3, 0)),
        ((2, 0), (2, 1), (2, 2), (2, 3)),
        ((0, 1), (1, 1), (2, 1), (3, 1)),
        ((1, 0), (1, 1), (1, 2), (1, 3)),
    ),
    "O": (
        ((0, 0), (1, 0), (0, 1), (1, 1)),
        ((0, 0), (1, 0), (0, 1), (1, 1)),
        ((0, 0), (1, 0), (0, 1), (1, 1)),
        ((0, 0), (1, 0), (0, 1), (1, 1)),
    ),
    "T": (
        ((1, 0), (0, 1), (1, 1), (2, 1)),
        ((1, 0), (1, 1), (2, 1), (1, 2)),
        ((0, 1), (1, 1), (2, 1), (1, 2)),
        ((1, 0), (0, 1), (1, 1), (1, 2)),
    ),
    "S": (
        ((1, 0), (2, 0), (0, 1), (1, 1)),
        ((1, 0), (1, 1), (2, 1), (2, 2)),
        ((1, 1), (2, 1), (0, 2), (1, 2)),
        ((0, 0), (0, 1), (1, 1), (1, 2)),
    ),
    "Z": (
        ((0, 0), (1, 0), (1, 1), (2, 1)),
        ((2, 0), (1, 1), (2, 1), (1, 2)),
        ((0, 1), (1, 1), (1, 2), (2, 2)),
        ((1, 0), (0, 1), (1, 1), (0, 2)),
    ),
    "J": (
        ((0, 0), (0, 1), (1, 1), (2, 1)),
        ((1, 0), (2, 0), (1, 1), (1, 2)),
        ((0, 1), (1, 1), (2, 1), (2, 2)),
        ((1, 0), (1, 1), (0, 2), (1, 2)),
    ),
    "L": (
        ((2, 0), (0, 1), (1, 1), (2, 1)),
        ((1, 0), (1, 1), (1, 2), (2, 2)),
        ((0, 1), (1, 1), (2, 1), (0, 2)),
        ((0, 0), (1, 0), (1, 1), (1, 2)),
    ),
}

WALL_KICK_OFFSETS = (0, -1, 1, -2, 2)
LINE_SCORES = (0, 100, 300, 500, 800)


def create_board():
    """Return an empty 20x10 Tetris playfield."""
    return [[0] * BOARD_W for _ in range(BOARD_H)]


def new_bag():
    """Return a Fisher-Yates shuffled 7-bag of all standard tetrominoes."""
    bag = list(PIECES)
    i = len(bag) - 1
    while i > 0:
        j = random.randint(0, i)
        bag[i], bag[j] = bag[j], bag[i]
        i -= 1
    return bag


def next_from_bag(state):
    """Pop the next tetromino kind from the 7-bag, refilling when empty."""
    if not state["bag"]:
        state["bag"] = new_bag()
    return state["bag"].pop(0)


def spawn_x_for(kind):
    """Return centered spawn column for a piece kind."""
    if kind == "O":
        return 4
    return 3


def get_cells(kind, rot=0, x=0, y=0):
    """Return list of (col, row) coordinates for piece at rotation and offset."""
    offsets = SHAPES[kind][rot % 4]
    return [(x + dx, y + dy) for dx, dy in offsets]


def can_place(board, kind, rot, x, y):
    """Return True if all 4 cells are inside the well and unoccupied."""
    for cx, cy in SHAPES[kind][rot % 4]:
        px = x + cx
        py = y + cy
        if px < 0 or px >= BOARD_W or py < 0 or py >= BOARD_H:
            return False
        if board[py][px] != 0:
            return False
    return True


def new_state(seed=None):
    """Create and return a fresh Tetris game state."""
    if seed is not None:
        random.seed(seed)
    state = {
        "board": create_board(),
        "bag": [],
        "piece": "",
        "rot": 0,
        "x": 0,
        "y": 0,
        "next_piece": "",
        "score": 0,
        "level": 1,
        "lines": 0,
        "game_over": False,
    }
    first = next_from_bag(state)
    state["piece"] = first
    state["x"] = spawn_x_for(first)
    state["y"] = 0
    state["next_piece"] = next_from_bag(state)
    return state


def move_piece(state, dx, dy):
    """Try to shift the active piece by (dx, dy); return True if moved."""
    if state["game_over"]:
        return False
    nx = state["x"] + dx
    ny = state["y"] + dy
    if can_place(state["board"], state["piece"], state["rot"], nx, ny):
        state["x"] = nx
        state["y"] = ny
        return True
    return False


def rotate_piece(state, direction=1):
    """Rotate the active piece with horizontal wall kicks; return True if rotated."""
    if state["game_over"]:
        return False
    new_rot = (state["rot"] + direction) % 4
    board = state["board"]
    piece = state["piece"]
    base_x = state["x"]
    base_y = state["y"]
    for kick in WALL_KICK_OFFSETS:
        if can_place(board, piece, new_rot, base_x + kick, base_y):
            state["rot"] = new_rot
            state["x"] = base_x + kick
            return True
    return False


def soft_drop(state):
    """Move piece down by 1 row and award +1 score if it moved."""
    if move_piece(state, 0, 1):
        state["score"] += 1
        return True
    return False


def hard_drop(state):
    """Drop piece to lowest valid row, award +2 score per cell, return drop distance."""
    if state["game_over"]:
        return 0
    dropped = 0
    board = state["board"]
    piece = state["piece"]
    rot = state["rot"]
    x = state["x"]
    y = state["y"]
    while can_place(board, piece, rot, x, y + 1):
        y += 1
        dropped += 1
    state["y"] = y
    state["score"] += dropped * 2
    return dropped


def lock_and_clear(state):
    """Lock active piece into board, clear full lines, update score/level, spawn next."""
    board = state["board"]
    pid = PIECE_IDS[state["piece"]]
    for cx, cy in get_cells(state["piece"], state["rot"], state["x"], state["y"]):
        if 0 <= cx < BOARD_W and 0 <= cy < BOARD_H:
            board[cy][cx] = pid

    kept = [row for row in board if 0 in row]
    cleared = BOARD_H - len(kept)
    if cleared > 0:
        new_rows = [[0] * BOARD_W for _ in range(cleared)]
        state["board"] = new_rows + kept
        bonus = LINE_SCORES[cleared] if cleared < len(LINE_SCORES) else LINE_SCORES[4]
        state["score"] += bonus * state["level"]
        state["lines"] += cleared
        state["level"] = 1 + (state["lines"] // 10)

    nxt = state["next_piece"]
    state["piece"] = nxt
    state["rot"] = 0
    state["x"] = spawn_x_for(nxt)
    state["y"] = 0
    state["next_piece"] = next_from_bag(state)

    if not can_place(state["board"], state["piece"], 0, state["x"], state["y"]):
        state["game_over"] = True
    return cleared


def gravity_interval_ms(level):
    """Return gravity step interval in milliseconds for the given level."""
    interval = 700 - (level - 1) * 60
    if interval < 100:
        return 100
    return interval


def _draw_block_px(px, py, pid):
    if pid == 0:
        fill_rect(px, py, CELL_SIZE, CELL_SIZE, WELL_BG)
        set_pixel(px + 4, py + 4, GRID_DOT)
    else:
        color = PIECE_COLORS[pid]
        fill_rect(px, py, CELL_SIZE - 1, CELL_SIZE - 1, color)
        draw_hline(px, py + CELL_SIZE - 1, CELL_SIZE, WELL_BG)
        draw_vline(px + CELL_SIZE - 1, py, CELL_SIZE - 1, WELL_BG)


def _draw_well_cell(col, row, pid):
    px = WELL_X + col * CELL_SIZE
    py = WELL_Y + row * CELL_SIZE
    _draw_block_px(px, py, pid)


def _draw_static():
    clear_screen(BG_COLOR)
    # Compact 18px header (y=0..17) so 180px well fits cleanly at y=18..197
    fill_rect(0, 0, SCREEN_W, 17, UI_HEADER_BG)
    draw_hline(0, 17, SCREEN_W, DARK_GRAY)
    draw_string(6, 2, "TETRIS", WHITE, "medium")
    draw_string(SCREEN_W - 36, 4, "CG100", LIGHT_GRAY, "small")

    draw_status_bar("L/R:Move UP/OK:Rot DN:Soft EXE:Drop BACK:Exit")

    # Playfield walls & empty well background
    fill_rect(WELL_X - 2, WELL_Y, 2, WELL_H, LIGHT_GRAY)
    fill_rect(WELL_X + WELL_W, WELL_Y, 2, WELL_H, LIGHT_GRAY)
    fill_rect(WELL_X, WELL_Y, WELL_W, WELL_H, WELL_BG)
    for r in range(BOARD_H):
        py = WELL_Y + r * CELL_SIZE + 4
        for c in range(BOARD_W):
            set_pixel(WELL_X + c * CELL_SIZE + 4, py, GRID_DOT)

    # Left controls legend
    draw_box(6, 22, 76, 112, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(12, 27, "CONTROLS", CYAN, "small")
    draw_hline(10, 38, 68, DARK_GRAY)
    draw_string(10, 43, "L/R: Move", LIGHT_GRAY, "small")
    draw_string(10, 57, "DN:  Soft", LIGHT_GRAY, "small")
    draw_string(10, 71, "UP:  Rot", LIGHT_GRAY, "small")
    draw_string(10, 85, "OK:  Rot", LIGHT_GRAY, "small")
    draw_string(10, 99, "EXE: Drop", LIGHT_GRAY, "small")
    draw_string(10, 113, "BCK: Exit", LIGHT_GRAY, "small")

    # Right side panel: Next Piece, Score, Level, Lines
    draw_box(196, 22, 180, 62, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(204, 27, "NEXT", CYAN, "small")

    draw_box(196, 90, 180, 31, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(204, 94, "SCORE", LIGHT_GRAY, "small")

    draw_box(196, 127, 180, 31, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(204, 131, "LEVEL", LIGHT_GRAY, "small")

    draw_box(196, 164, 180, 31, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(204, 168, "LINES", LIGHT_GRAY, "small")


def _init_rendered():
    return {
        "board": create_board(),
        "active": [],
        "piece_id": 0,
        "next": "",
        "score": -1,
        "level": -1,
        "lines": -1,
    }


def _draw_next_preview(kind):
    fill_rect(204, 40, 164, 40, UI_PANEL_BG)
    if not kind:
        return
    cells = SHAPES[kind][0]
    max_x = max(dx for dx, _ in cells)
    max_y = max(dy for _, dy in cells)
    pw = (max_x + 1) * CELL_SIZE
    ph = (max_y + 1) * CELL_SIZE
    ox = 204 + (164 - pw) // 2
    oy = 40 + (40 - ph) // 2
    pid = PIECE_IDS[kind]
    color = PIECE_COLORS[pid]
    for dx, dy in cells:
        px = ox + dx * CELL_SIZE
        py = oy + dy * CELL_SIZE
        fill_rect(px, py, CELL_SIZE - 1, CELL_SIZE - 1, color)


def _draw_frame(state, rendered):
    board = state["board"]
    r_board = rendered["board"]
    cur_pid = PIECE_IDS[state["piece"]]
    new_active = [] if state["game_over"] else get_cells(state["piece"], state["rot"], state["x"], state["y"])
    new_set = set(new_active)
    old_set = set(rendered["active"])
    old_pid = rendered["piece_id"]

    # Track cells whose pixel contents changed because the locked board changed
    board_changed = set()
    for r in range(BOARD_H):
        row = board[r]
        r_row = r_board[r]
        for c in range(BOARD_W):
            val = row[c]
            if val != r_row[c]:
                _draw_well_cell(c, r, val)
                r_row[c] = val
                board_changed.add((c, r))

    # Erase previous active cells no longer covered by active piece
    for c, r in rendered["active"]:
        if (c, r) not in new_set and (c, r) not in board_changed:
            _draw_well_cell(c, r, board[r][c])

    # Draw newly occupied active cells (or cells overwritten by board/color change)
    for c, r in new_active:
        if (c, r) not in old_set or old_pid != cur_pid or (c, r) in board_changed:
            _draw_well_cell(c, r, cur_pid)

    rendered["active"] = new_active
    rendered["piece_id"] = cur_pid

    if state["next_piece"] != rendered["next"]:
        _draw_next_preview(state["next_piece"])
        rendered["next"] = state["next_piece"]

    if state["score"] != rendered["score"]:
        fill_rect(204, 105, 164, 14, UI_PANEL_BG)
        draw_string(204, 105, str(state["score"]), YELLOW, "medium")
        rendered["score"] = state["score"]

    if state["level"] != rendered["level"]:
        fill_rect(204, 142, 164, 14, UI_PANEL_BG)
        draw_string(204, 142, str(state["level"]), GREEN, "medium")
        rendered["level"] = state["level"]

    if state["lines"] != rendered["lines"]:
        fill_rect(204, 179, 164, 14, UI_PANEL_BG)
        draw_string(204, 179, str(state["lines"]), WHITE, "medium")
        rendered["lines"] = state["lines"]

    show_screen()


def _handle_key(state, k):
    """Process one gameplay key; return (changed, reset_gravity)."""
    if k == KEY_LEFT:
        return move_piece(state, -1, 0), False
    if k == KEY_RIGHT:
        return move_piece(state, 1, 0), False
    if k == KEY_DOWN:
        return soft_drop(state), False
    if k == KEY_UP or k == KEY_OK:
        return rotate_piece(state, 1), False
    if k == KEY_EXE:
        hard_drop(state)
        lock_and_clear(state)
        return True, True
    return False, False


def main():
    while True:
        state = new_state()
        rendered = _init_rendered()
        _draw_static()
        _draw_frame(state, rendered)
        last_drop = ticks_ms()

        while not state["game_over"]:
            k = get_key()
            if k != KEY_NONE:
                if is_back_key(k):
                    return
                changed, reset_grav = _handle_key(state, k)
                if reset_grav:
                    last_drop = ticks_ms()
                if changed:
                    _draw_frame(state, rendered)
                    if state["game_over"]:
                        break

            now = ticks_ms()
            if ticks_diff(now, last_drop) >= gravity_interval_ms(state["level"]):
                last_drop = now
                if not move_piece(state, 0, 1):
                    lock_and_clear(state)
                _draw_frame(state, rendered)

            if k == KEY_NONE:
                sleep_ms(20)

        retry = show_game_over(
            "GAME OVER",
            "Score: %d  Lines: %d" % (state["score"], state["lines"]),
        )
        if not retry:
            return


if __name__ == "__main__":
    main()
