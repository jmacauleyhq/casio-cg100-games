# games/minesweeper/main.py — Minesweeper for Casio fx-CG100 MicroPython

import random

from shared.display import (
    BLACK,
    WHITE,
    RED,
    GREEN,
    BLUE,
    YELLOW,
    CYAN,
    ORANGE,
    GRAY,
    DARK_GRAY,
    LIGHT_GRAY,
    BG_COLOR,
    fill_rect,
    draw_rect,
    draw_hline,
    draw_vline,
    fill_circle,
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
    KEY_OK,
    KEY_EXE,
    KEY_SHIFT,
    is_back_key,
    wait_key,
)
from shared.ui import (
    UI_HEADER_H,
    UI_HEADER_BG,
    draw_header,
    draw_status_bar,
    draw_popup,
    show_game_over,
)

# Grid geometry for 384x216 display (header y=0..20, status y=198..216)
DEFAULT_COLS = 16
DEFAULT_ROWS = 8
DEFAULT_MINES = 20
CELL_SIZE = 20
GRID_X = (384 - DEFAULT_COLS * CELL_SIZE) // 2  # 32
GRID_Y = UI_HEADER_H + ((216 - UI_HEADER_H - 18) - DEFAULT_ROWS * CELL_SIZE) // 2  # 29

# Cell states
STATE_HIDDEN = 0
STATE_REVEALED = 1
STATE_FLAGGED = 2

# Colors
BOARD_BORDER = (90, 104, 132)
CELL_BORDER = (36, 42, 56)
HIDDEN_FILL = (72, 84, 108)
HIDDEN_HI = (106, 122, 152)
HIDDEN_LO = (42, 50, 66)
REVEALED_FILL = (28, 34, 46)
MINE_BG = (88, 34, 42)
HIT_MINE_BG = (175, 36, 36)

DIGIT_COLORS = (
    WHITE,
    (80, 155, 255),   # 1: Blue
    (70, 210, 90),    # 2: Green
    (245, 80, 80),    # 3: Red
    (165, 110, 255),  # 4: Purple
    (240, 150, 50),   # 5: Orange
    (50, 220, 220),   # 6: Cyan
    (240, 240, 240),  # 7: White
    (180, 185, 195),  # 8: Gray
)


def create_game(cols=DEFAULT_COLS, rows=DEFAULT_ROWS, num_mines=DEFAULT_MINES):
    """Create a fresh Minesweeper game state using flat 1D lists."""
    total = cols * rows
    if num_mines < 0:
        num_mines = 0
    if num_mines >= total:
        num_mines = total - 1 if total > 0 else 0
    return {
        "cols": cols,
        "rows": rows,
        "num_mines": num_mines,
        "mines": [0] * total,
        "counts": [0] * total,
        "states": [STATE_HIDDEN] * total,
        "mines_placed": False,
        "flags": 0,
        "revealed_count": 0,
        "game_over": False,
        "won": False,
        "hit_idx": -1,
        "cursor_c": cols // 2,
        "cursor_r": rows // 2,
    }


def compute_counts(game):
    """Compute adjacent mine counts (0..8) for every cell on the board."""
    cols = game["cols"]
    rows = game["rows"]
    mines = game["mines"]
    counts = game["counts"]
    for r in range(rows):
        for c in range(cols):
            idx = r * cols + c
            if mines[idx]:
                counts[idx] = 0
                continue
            total = 0
            for dr in (-1, 0, 1):
                nr = r + dr
                if 0 <= nr < rows:
                    row_off = nr * cols
                    for dc in (-1, 0, 1):
                        if dc == 0 and dr == 0:
                            continue
                        nc = c + dc
                        if 0 <= nc < cols and mines[row_off + nc]:
                            total += 1
            counts[idx] = total


def place_mines(game, safe_c, safe_r, rng=None):
    """Place mines after first click, keeping (safe_c, safe_r) and neighbors safe if possible."""
    cols = game["cols"]
    rows = game["rows"]
    total = cols * rows
    num_mines = game["num_mines"]
    mines = game["mines"]

    for i in range(total):
        mines[i] = 0

    safe_idx = safe_r * cols + safe_c
    safe_zone = {}
    for dr in (-1, 0, 1):
        nr = safe_r + dr
        if 0 <= nr < rows:
            for dc in (-1, 0, 1):
                nc = safe_c + dc
                if 0 <= nc < cols:
                    safe_zone[nr * cols + nc] = True

    if total - len(safe_zone) >= num_mines:
        excluded = safe_zone
    else:
        excluded = {safe_idx: True}

    candidates = [i for i in range(total) if i not in excluded]
    to_place = num_mines if num_mines <= len(candidates) else len(candidates)

    rand_int = rng.randint if rng is not None else random.randint
    n = len(candidates)
    for i in range(to_place):
        j = rand_int(i, n - 1)
        candidates[i], candidates[j] = candidates[j], candidates[i]
        mines[candidates[i]] = 1

    game["mines_placed"] = True
    compute_counts(game)


def check_win(game):
    """Return True if all non-mine cells are revealed and no mine was triggered."""
    if not game["mines_placed"]:
        return False
    total = game["cols"] * game["rows"]
    mines = game["mines"]
    states = game["states"]
    mine_total = 0
    for i in range(total):
        if mines[i]:
            mine_total += 1
            if states[i] == STATE_REVEALED:
                return False
    return game["revealed_count"] >= (total - mine_total)


def toggle_flag(game, c, r):
    """Toggle flag on a hidden cell. Returns True if state changed."""
    if game["game_over"]:
        return False
    cols = game["cols"]
    rows = game["rows"]
    if c < 0 or c >= cols or r < 0 or r >= rows:
        return False
    idx = r * cols + c
    states = game["states"]
    if states[idx] == STATE_HIDDEN:
        states[idx] = STATE_FLAGGED
        game["flags"] += 1
        return True
    if states[idx] == STATE_FLAGGED:
        states[idx] = STATE_HIDDEN
        game["flags"] -= 1
        return True
    return False


def reveal_cell(game, c, r, rng=None):
    """Reveal cell (c, r) with iterative flood-fill. Returns list of changed (c, r) cells."""
    if game["game_over"]:
        return []
    cols = game["cols"]
    rows = game["rows"]
    if c < 0 or c >= cols or r < 0 or r >= rows:
        return []

    idx = r * cols + c
    states = game["states"]
    if states[idx] != STATE_HIDDEN:
        return []

    if not game["mines_placed"]:
        place_mines(game, c, r, rng=rng)

    mines = game["mines"]
    counts = game["counts"]
    changed = []

    if mines[idx]:
        game["game_over"] = True
        game["won"] = False
        game["hit_idx"] = idx
        total = cols * rows
        for i in range(total):
            if mines[i] and states[i] != STATE_REVEALED:
                states[i] = STATE_REVEALED
                changed.append((i % cols, i // cols))
        return changed

    # Iterative stack-based flood-fill to protect MicroPython stack depth
    stack = [idx]
    while stack:
        cur = stack.pop()
        if states[cur] != STATE_HIDDEN or mines[cur]:
            continue
        states[cur] = STATE_REVEALED
        game["revealed_count"] += 1
        cc = cur % cols
        cr = cur // cols
        changed.append((cc, cr))
        if counts[cur] == 0:
            for dr in (-1, 0, 1):
                nr = cr + dr
                if 0 <= nr < rows:
                    row_off = nr * cols
                    for dc in (-1, 0, 1):
                        if dc == 0 and dr == 0:
                            continue
                        nc = cc + dc
                        if 0 <= nc < cols:
                            nidx = row_off + nc
                            if states[nidx] == STATE_HIDDEN and not mines[nidx]:
                                stack.append(nidx)

    if check_win(game):
        game["won"] = True
        game["game_over"] = True

    return changed


def _header_counter_text(game):
    left = game["num_mines"] - game["flags"]
    return "Left:%d  F:%d/%d" % (left, game["flags"], game["num_mines"])


def _draw_header_counter(game):
    fill_rect(180, 2, 200, UI_HEADER_H - 4, UI_HEADER_BG)
    rt = _header_counter_text(game)
    rx = 384 - len(rt) * 6 - 6
    if rx < 180:
        rx = 180
    draw_string(rx, 5, rt, LIGHT_GRAY, "small")


def _draw_cell(game, c, r, is_cursor=False):
    cols = game["cols"]
    idx = r * cols + c
    px = GRID_X + c * CELL_SIZE
    py = GRID_Y + r * CELL_SIZE
    state = game["states"][idx]

    draw_rect(px, py, CELL_SIZE, CELL_SIZE, CELL_BORDER, 1)

    if state == STATE_HIDDEN or state == STATE_FLAGGED:
        fill_rect(px + 1, py + 1, CELL_SIZE - 2, CELL_SIZE - 2, HIDDEN_FILL)
        draw_hline(px + 1, py + 1, CELL_SIZE - 2, HIDDEN_HI)
        draw_vline(px + 1, py + 1, CELL_SIZE - 2, HIDDEN_HI)
        draw_hline(px + 1, py + CELL_SIZE - 2, CELL_SIZE - 2, HIDDEN_LO)
        draw_vline(px + CELL_SIZE - 2, py + 1, CELL_SIZE - 2, HIDDEN_LO)
        if state == STATE_FLAGGED:
            # Flag pole + base + red pennant
            fill_rect(px + 7, py + 4, 2, 12, WHITE)
            fill_rect(px + 5, py + 15, 7, 2, LIGHT_GRAY)
            fill_rect(px + 9, py + 4, 6, 3, RED)
            fill_rect(px + 9, py + 7, 4, 2, RED)
    elif game["mines"][idx]:
        bg = HIT_MINE_BG if idx == game["hit_idx"] else MINE_BG
        fill_rect(px + 1, py + 1, CELL_SIZE - 2, CELL_SIZE - 2, bg)
        cx = px + CELL_SIZE // 2
        cy = py + CELL_SIZE // 2
        draw_hline(cx - 6, cy, 13, BLACK)
        draw_vline(cx, cy - 6, 13, BLACK)
        fill_circle(cx, cy, 4, BLACK)
        set_pixel(cx - 2, cy - 2, WHITE)
    else:
        fill_rect(px + 1, py + 1, CELL_SIZE - 2, CELL_SIZE - 2, REVEALED_FILL)
        cnt = game["counts"][idx]
        if cnt > 0:
            col = DIGIT_COLORS[cnt] if cnt < len(DIGIT_COLORS) else WHITE
            draw_string(px + 6, py + 4, str(cnt), col, "medium")

    if is_cursor:
        draw_rect(px, py, CELL_SIZE, CELL_SIZE, YELLOW, 2)


def _draw_full_board(game):
    clear_screen(BG_COLOR)
    draw_header("Minesweeper", _header_counter_text(game))
    draw_status_bar("OK:Reveal  EXE/SHIFT:Flag  BACK:Menu")
    board_w = game["cols"] * CELL_SIZE
    board_h = game["rows"] * CELL_SIZE
    draw_rect(GRID_X - 2, GRID_Y - 2, board_w + 4, board_h + 4, BOARD_BORDER, 2)
    cur_c = game["cursor_c"]
    cur_r = game["cursor_r"]
    for r in range(game["rows"]):
        for c in range(game["cols"]):
            _draw_cell(game, c, r, is_cursor=(c == cur_c and r == cur_r))
    show_screen()


def _run_pause_popup():
    """Show pause/action popup. Returns 'resume', 'flag', or 'exit'."""
    draw_popup("PAUSED", ["OK: Resume", "EXE: Toggle Flag", "BACK: Exit"], CYAN)
    show_screen()
    while True:
        k = wait_key()
        if k == KEY_NONE:
            return "exit"
        if k == KEY_OK:
            return "resume"
        if k == KEY_EXE or k == KEY_SHIFT:
            return "flag"
        if is_back_key(k):
            return "exit"


def _handle_end_screen(game):
    """Display Win/Loss popup. Returns True to retry, False to exit."""
    if game["won"]:
        title = "YOU WIN!"
        summary = "Cleared %d mines!" % game["num_mines"]
    else:
        title = "GAME OVER"
        summary = "Hit a mine! Flags: %d" % game["flags"]
    return show_game_over(title, summary)


def main():
    """Main interactive game loop for Minesweeper."""
    game = create_game()
    _draw_full_board(game)

    while True:
        k = wait_key()
        if k == KEY_NONE:
            break

        cols = game["cols"]
        rows = game["rows"]
        old_c = game["cursor_c"]
        old_r = game["cursor_r"]

        if k == KEY_UP:
            game["cursor_r"] = (old_r - 1) % rows
        elif k == KEY_DOWN:
            game["cursor_r"] = (old_r + 1) % rows
        elif k == KEY_LEFT:
            game["cursor_c"] = (old_c - 1) % cols
        elif k == KEY_RIGHT:
            game["cursor_c"] = (old_c + 1) % cols
        elif k == KEY_OK:
            changed = reveal_cell(game, old_c, old_r)
            if changed:
                for cc, cr in changed:
                    _draw_cell(game, cc, cr, is_cursor=(cc == old_c and cr == old_r))
                _draw_header_counter(game)
                show_screen()
            if game["game_over"]:
                if _handle_end_screen(game):
                    game = create_game()
                    _draw_full_board(game)
                    continue
                break
            continue
        elif k == KEY_EXE or k == KEY_SHIFT:
            if toggle_flag(game, old_c, old_r):
                _draw_cell(game, old_c, old_r, is_cursor=True)
                _draw_header_counter(game)
                show_screen()
            continue
        elif is_back_key(k):
            action = _run_pause_popup()
            if action == "exit":
                break
            if action == "flag":
                toggle_flag(game, old_c, old_r)
            _draw_full_board(game)
            continue
        else:
            continue

        new_c = game["cursor_c"]
        new_r = game["cursor_r"]
        if new_c != old_c or new_r != old_r:
            _draw_cell(game, old_c, old_r, is_cursor=False)
            _draw_cell(game, new_c, new_r, is_cursor=True)
            show_screen()


if __name__ == "__main__":
    main()
