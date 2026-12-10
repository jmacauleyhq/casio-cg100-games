# games/game2048/main.py — 2048 sliding tile puzzle for Casio fx-CG100

import random

from shared.display import (
    SCREEN_W,
    SCREEN_H,
    BG_COLOR,
    WHITE,
    YELLOW,
    CYAN,
    LIGHT_GRAY,
    DARK_GRAY,
    fill_rect,
    draw_rect,
    clear_screen,
    show_screen,
    draw_string,
    is_calculator,
    is_headless,
)
from shared.input import (
    KEY_UP,
    KEY_DOWN,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_NONE,
    is_confirm_key,
    is_back_key,
    wait_key,
    sleep_ms,
)
from shared.ui import (
    UI_HEADER_H,
    UI_STATUS_H,
    UI_PANEL_BG,
    draw_header,
    draw_status_bar,
    draw_box,
    draw_popup,
    draw_centered_text,
    show_game_over,
)

GRID_SIZE = 4
CELL_COUNT = GRID_SIZE * GRID_SIZE
WIN_TARGET = 2048

# Layout geometry for 384x216 display
BOARD_X = 12
BOARD_Y = UI_HEADER_H + 3
TILE_SIZE = 38
TILE_GAP = 4
BOARD_W = GRID_SIZE * TILE_SIZE + (GRID_SIZE + 1) * TILE_GAP  # 172
BOARD_H = BOARD_W

PANEL_X = BOARD_X + BOARD_W + 12  # 196
PANEL_W = SCREEN_W - PANEL_X - 12  # 176
SCORE_Y = BOARD_Y
BEST_Y = BOARD_Y + 48
CTRL_Y = BOARD_Y + 96

BOARD_BG = (42, 48, 62)
BOARD_BORDER = (80, 92, 116)

# (bg_color, fg_color, highlight_border_or_None)
_TILE_PALETTE = {
    0: ((60, 68, 86), None, None),
    2: ((238, 228, 218), (55, 50, 45), None),
    4: ((237, 224, 195), (55, 50, 45), None),
    8: ((242, 177, 121), WHITE, None),
    16: ((245, 149, 99), WHITE, None),
    32: ((246, 124, 95), WHITE, None),
    64: ((246, 94, 59), WHITE, None),
    128: ((235, 205, 115), (35, 30, 25), None),
    256: ((228, 192, 82), (35, 30, 25), None),
    512: ((220, 176, 52), (30, 25, 20), None),
    1024: ((230, 152, 36), WHITE, None),
    2048: ((40, 185, 115), WHITE, WHITE),
}
_HIGH_TILE_STYLE = ((145, 70, 210), WHITE, YELLOW)

_DIR_MAP = {
    KEY_LEFT: "left",
    KEY_RIGHT: "right",
    KEY_UP: "up",
    KEY_DOWN: "down",
    "left": "left",
    "right": "right",
    "up": "up",
    "down": "down",
}


def tile_style(value):
    """Return (bg_color, fg_color, border_color) for a tile value."""
    if value in _TILE_PALETTE:
        return _TILE_PALETTE[value]
    return _HIGH_TILE_STYLE


def spawn_tile(board, rng=None):
    """Place a 2 (90%) or 4 (10%) on a random empty cell. Returns True if spawned."""
    empty = [i for i in range(CELL_COUNT) if board[i] == 0]
    if not empty:
        return False
    r = rng if rng is not None else random
    idx = empty[r.randint(0, len(empty) - 1)]
    board[idx] = 4 if r.randint(0, 9) == 0 else 2
    return True


def new_board(rng=None):
    """Create a fresh 4x4 board (flat 16-element list) with two starting tiles."""
    board = [0] * CELL_COUNT
    spawn_tile(board, rng)
    spawn_tile(board, rng)
    return board


def _slide_line_tracked(line):
    """Slide and merge a 4-element line toward index 0 with movement tracking.

    Returns (merged_line, points, moves, merged_slots) where each entry in
    moves is (src_pos, dst_pos, orig_val) for every non-zero input element.
    """
    items = []
    for i in range(GRID_SIZE):
        if line[i] != 0:
            items.append((i, line[i]))
    merged = []
    moves = []
    merged_slots = []
    points = 0
    i = 0
    n = len(items)
    while i < n:
        dst = len(merged)
        if i + 1 < n and items[i][1] == items[i + 1][1]:
            val = items[i][1] * 2
            merged.append(val)
            points += val
            moves.append((items[i][0], dst, items[i][1]))
            moves.append((items[i + 1][0], dst, items[i + 1][1]))
            merged_slots.append(dst)
            i += 2
        else:
            merged.append(items[i][1])
            moves.append((items[i][0], dst, items[i][1]))
            i += 1
    while len(merged) < GRID_SIZE:
        merged.append(0)
    return merged, points, moves, merged_slots


def slide_line(line):
    """Slide and merge a 4-element line toward index 0; return (new_line, points)."""
    merged, points, _, _ = _slide_line_tracked(line)
    return merged, points


def slide_board_moves(board, direction):
    """Slide board and return (new_board, points, moved, tile_moves, merged_indices).

    tile_moves is a list of (from_idx, to_idx, val) for tiles that changed position.
    merged_indices is a list of destination indices where a merge happened.
    """
    d = _DIR_MAP.get(direction)
    if d is None:
        raise ValueError("Invalid direction: " + str(direction))

    out = [0] * CELL_COUNT
    total_points = 0
    tile_moves = []
    merged_indices = []

    if d == "left":
        for r in range(GRID_SIZE):
            base = r * GRID_SIZE
            line = [board[base], board[base + 1], board[base + 2], board[base + 3]]
            res, pts, lmoves, mslots = _slide_line_tracked(line)
            total_points += pts
            for c in range(GRID_SIZE):
                out[base + c] = res[c]
            for src, dst, val in lmoves:
                if src != dst:
                    tile_moves.append((base + src, base + dst, val))
            for s in mslots:
                merged_indices.append(base + s)
    elif d == "right":
        for r in range(GRID_SIZE):
            base = r * GRID_SIZE
            line = [board[base + 3], board[base + 2], board[base + 1], board[base]]
            res, pts, lmoves, mslots = _slide_line_tracked(line)
            total_points += pts
            for c in range(GRID_SIZE):
                out[base + 3 - c] = res[c]
            for src, dst, val in lmoves:
                if src != dst:
                    tile_moves.append((base + 3 - src, base + 3 - dst, val))
            for s in mslots:
                merged_indices.append(base + 3 - s)
    elif d == "up":
        for c in range(GRID_SIZE):
            line = [board[c], board[4 + c], board[8 + c], board[12 + c]]
            res, pts, lmoves, mslots = _slide_line_tracked(line)
            total_points += pts
            for r in range(GRID_SIZE):
                out[r * GRID_SIZE + c] = res[r]
            for src, dst, val in lmoves:
                if src != dst:
                    tile_moves.append((src * GRID_SIZE + c, dst * GRID_SIZE + c, val))
            for s in mslots:
                merged_indices.append(s * GRID_SIZE + c)
    else:
        for c in range(GRID_SIZE):
            line = [board[12 + c], board[8 + c], board[4 + c], board[c]]
            res, pts, lmoves, mslots = _slide_line_tracked(line)
            total_points += pts
            for r in range(GRID_SIZE):
                out[(3 - r) * GRID_SIZE + c] = res[r]
            for src, dst, val in lmoves:
                if src != dst:
                    tile_moves.append(((3 - src) * GRID_SIZE + c, (3 - dst) * GRID_SIZE + c, val))
            for s in mslots:
                merged_indices.append((3 - s) * GRID_SIZE + c)

    moved = False
    for i in range(CELL_COUNT):
        if out[i] != board[i]:
            moved = True
            break
    return out, total_points, moved, tile_moves, merged_indices


def slide_board(board, direction):
    """Slide board in direction ('left'/'right'/'up'/'down' or KEY_*).

    Returns (new_board, gained_points, moved). Does not mutate input board.
    """
    out, total_points, moved, _, _ = slide_board_moves(board, direction)
    return out, total_points, moved


def has_won(board, target=WIN_TARGET):
    """Return True if any tile on the board has reached at least target (2048)."""
    for v in board:
        if v >= target:
            return True
    return False


def can_move(board):
    """Return True if at least one empty cell or equal adjacent pair exists."""
    for v in board:
        if v == 0:
            return True
    for r in range(GRID_SIZE):
        base = r * GRID_SIZE
        for c in range(GRID_SIZE):
            val = board[base + c]
            if c + 1 < GRID_SIZE and val == board[base + c + 1]:
                return True
            if r + 1 < GRID_SIZE and val == board[base + GRID_SIZE + c]:
                return True
    return False


def _tile_xy(idx):
    r = idx // GRID_SIZE
    c = idx % GRID_SIZE
    return (
        BOARD_X + TILE_GAP + c * (TILE_SIZE + TILE_GAP),
        BOARD_Y + TILE_GAP + r * (TILE_SIZE + TILE_GAP),
    )


def _draw_tile_at(tx, ty, value):
    """Draw a tile at arbitrary pixel coordinates (tx, ty)."""
    bg, fg, border = tile_style(value)
    fill_rect(tx, ty, TILE_SIZE, TILE_SIZE, bg)
    if border is not None:
        draw_rect(tx, ty, TILE_SIZE, TILE_SIZE, border, 1)
    if value > 0:
        text = str(value)
        n = len(text)
        if n <= 2:
            size = "large"
            y_off = 11
        elif n <= 4:
            size = "medium"
            y_off = 13
        else:
            size = "small"
            y_off = 15
        draw_centered_text(ty + y_off, text, fg, size, tx, TILE_SIZE)


def _draw_tile(idx, value):
    """Draw a single tile at flat index idx (0..15)."""
    tx, ty = _tile_xy(idx)
    _draw_tile_at(tx, ty, value)


def _anim_pause(pc_ms, calc_ms):
    if is_headless():
        return
    ms = calc_ms if is_calculator() else pc_ms
    if ms > 0:
        sleep_ms(ms)


def _restore_bg_rect(rx, ry, rw, rh):
    """Restore board gap background and empty cell interiors inside (rx, ry, rw, rh)."""
    if rw <= 0 or rh <= 0:
        return
    fill_rect(rx, ry, rw, rh, BOARD_BG)
    empty_bg = _TILE_PALETTE[0][0]
    rx2 = rx + rw
    ry2 = ry + rh
    for idx in range(CELL_COUNT):
        cx, cy = _tile_xy(idx)
        ix0 = cx if cx > rx else rx
        iy0 = cy if cy > ry else ry
        ix1 = (cx + TILE_SIZE) if (cx + TILE_SIZE) < rx2 else rx2
        iy1 = (cy + TILE_SIZE) if (cy + TILE_SIZE) < ry2 else ry2
        if ix0 < ix1 and iy0 < iy1:
            fill_rect(ix0, iy0, ix1 - ix0, iy1 - iy0, empty_bg)


def _animate_slide(tile_moves):
    """Animate sliding tiles and return any extra cell indices overlapped mid-slide."""
    extra_dirty = set()
    if not tile_moves:
        return extra_dirty

    # Fast CG100 path: single midpoint 3px gliding frames (~15x fewer pixels, zero double-fill)
    if is_calculator():
        mids = []
        for f_idx, t_idx, val in tile_moves:
            x0, y0 = _tile_xy(f_idx)
            x1, y1 = _tile_xy(t_idx)
            mx = (x0 + x1) // 2
            my = (y0 + y1) // 2
            bg = tile_style(val)[0]
            draw_rect(mx + 2, my + 2, TILE_SIZE - 4, TILE_SIZE - 4, bg, 3)
            mids.append((mx + 2, my + 2, TILE_SIZE - 4, TILE_SIZE - 4))
        show_screen()

        # Restore only touched 4px grid gaps and mark overlapped cells for the final single snap
        for rx, ry, rw, rh in mids:
            rx2 = rx + rw
            ry2 = ry + rh
            for idx in range(CELL_COUNT):
                cx, cy = _tile_xy(idx)
                if cx < rx2 and cx + TILE_SIZE > rx and cy < ry2 and cy + TILE_SIZE > ry:
                    extra_dirty.add(idx)
            # Clear any 4px vertical/horizontal board gaps crossed by this midpoint box
            for g in range(1, GRID_SIZE):
                gx = BOARD_X + g * (TILE_SIZE + TILE_GAP)
                if gx < rx2 and gx + TILE_GAP > rx:
                    fill_rect(gx, ry, TILE_GAP, rh, BOARD_BG)
                gy = BOARD_Y + g * (TILE_SIZE + TILE_GAP)
                if gy < ry2 and gy + TILE_GAP > ry:
                    fill_rect(rx, gy, rw, TILE_GAP, BOARD_BG)
        return extra_dirty

    # Desktop PC path: smooth 2-frame full-tile glide
    tracks = []
    for f_idx, t_idx, val in tile_moves:
        x0, y0 = _tile_xy(f_idx)
        x1, y1 = _tile_xy(t_idx)
        tracks.append([x0, y0, x1, y1, val, x0, y0])

    for num, den in ((2, 5), (4, 5)):
        for tr in tracks:
            x0, y0, x1, y1, val, px, py = tr
            nx = x0 + ((x1 - x0) * num) // den
            ny = y0 + ((y1 - y0) * num) // den
            if nx > px:
                _restore_bg_rect(px, py, nx - px, TILE_SIZE)
            elif nx < px:
                _restore_bg_rect(nx + TILE_SIZE, py, px - nx, TILE_SIZE)
            elif ny > py:
                _restore_bg_rect(px, py, TILE_SIZE, ny - py)
            elif ny < py:
                _restore_bg_rect(px, ny + TILE_SIZE, TILE_SIZE, py - ny)
            tr[5] = nx
            tr[6] = ny

        for tr in tracks:
            _draw_tile_at(tr[5], tr[6], tr[4])
        show_screen()
        _anim_pause(22, 0)

    for tr in tracks:
        _restore_bg_rect(tr[5], tr[6], TILE_SIZE, TILE_SIZE)
    return extra_dirty


def _animate_merges(board, merged_indices):
    """Flash a crisp 1px white outer halo around merged tiles (only 156px per tile)."""
    if not merged_indices:
        return
    for idx in merged_indices:
        tx, ty = _tile_xy(idx)
        draw_rect(tx - 1, ty - 1, TILE_SIZE + 2, TILE_SIZE + 2, WHITE, 1)
    show_screen()
    _anim_pause(35, 10)
    for idx in merged_indices:
        tx, ty = _tile_xy(idx)
        draw_rect(tx - 1, ty - 1, TILE_SIZE + 2, TILE_SIZE + 2, BOARD_BG, 1)
    show_screen()


def _animate_spawn(spawn_idx, value):
    """Pop a newly spawned tile in from center."""
    if spawn_idx < 0 or value <= 0:
        return
    tx, ty = _tile_xy(spawn_idx)
    bg = tile_style(value)[0]
    sizes = (18,) if is_calculator() else (14, 26)
    for sz in sizes:
        off = (TILE_SIZE - sz) // 2
        fill_rect(tx + off, ty + off, sz, sz, bg)
        show_screen()
        _anim_pause(20, 0)
    _draw_tile(spawn_idx, value)
    show_screen()


def _draw_score(score):
    """Redraw only the score value inside the SCORE panel."""
    fill_rect(PANEL_X + 6, SCORE_Y + 18, PANEL_W - 12, 20, UI_PANEL_BG)
    draw_string(PANEL_X + 8, SCORE_Y + 20, str(score), YELLOW, "medium")


def _draw_best(best_score):
    """Redraw only the best score value inside the BEST panel."""
    fill_rect(PANEL_X + 6, BEST_Y + 18, PANEL_W - 12, 20, UI_PANEL_BG)
    draw_string(PANEL_X + 8, BEST_Y + 20, str(best_score), CYAN, "medium")


def _draw_board_and_panel():
    """Draw board frame and static side info panel frames/labels."""
    draw_box(BOARD_X, BOARD_Y, BOARD_W, BOARD_H, BOARD_BG, BOARD_BORDER, 1)

    draw_box(PANEL_X, SCORE_Y, PANEL_W, 42, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(PANEL_X + 8, SCORE_Y + 5, "SCORE", LIGHT_GRAY, "small")

    draw_box(PANEL_X, BEST_Y, PANEL_W, 42, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(PANEL_X + 8, BEST_Y + 5, "BEST", LIGHT_GRAY, "small")

    draw_box(PANEL_X, CTRL_Y, PANEL_W, 76, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(PANEL_X + 8, CTRL_Y + 6, "CONTROLS", LIGHT_GRAY, "small")
    draw_string(PANEL_X + 8, CTRL_Y + 23, "D-Pad: Slide tiles", WHITE, "small")
    draw_string(PANEL_X + 8, CTRL_Y + 39, "OK/EXE: New game", WHITE, "small")
    draw_string(PANEL_X + 8, CTRL_Y + 55, "BACK: Exit", WHITE, "small")


def _draw_full_board(board, score, best_score):
    """Draw all 16 tiles and score/best values."""
    for idx in range(CELL_COUNT):
        _draw_tile(idx, board[idx])
    _draw_score(score)
    _draw_best(best_score)


def _draw_static(board, score, best_score):
    """Draw complete screen once on game start or restart."""
    clear_screen(BG_COLOR)
    draw_header("2048", "Target: 2048")
    draw_status_bar("D-Pad:Slide  OK:Restart  BACK:Exit")
    _draw_board_and_panel()
    _draw_full_board(board, score, best_score)
    show_screen()


def _restore_playfield(board, score, best_score):
    """Restore playfield after dismissing a modal popup without clear_screen()."""
    fill_rect(0, UI_HEADER_H, SCREEN_W, SCREEN_H - UI_HEADER_H - UI_STATUS_H, BG_COLOR)
    _draw_board_and_panel()
    _draw_full_board(board, score, best_score)
    show_screen()


def _start_round(best_score):
    """Initialize a fresh round, draw static UI once, and return round state."""
    board = new_board()
    score = 0
    _draw_static(board, score, best_score)
    return board, score, False, list(board), score, best_score


def main():
    """Run the 2048 game loop."""
    best_score = 0
    board, score, won_shown, prev_board, prev_score, prev_best = _start_round(best_score)

    while True:
        k = wait_key()
        if k == KEY_NONE or is_back_key(k):
            return

        if is_confirm_key(k):
            board, score, won_shown, prev_board, prev_score, prev_best = _start_round(best_score)
            continue

        if k not in (KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT):
            continue

        next_board, gained, moved, tile_moves, merged_indices = slide_board_moves(board, k)
        if not moved:
            continue

        # 1. Animate sliding tiles
        dirty_after_slide = _animate_slide(tile_moves)

        board = next_board
        score += gained
        if score > best_score:
            best_score = score

        # Snap dirty cells after slide (stationary untouched tiles stay intact)
        for f_idx, t_idx, _ in tile_moves:
            dirty_after_slide.add(f_idx)
            dirty_after_slide.add(t_idx)
        for idx in range(CELL_COUNT):
            if idx in dirty_after_slide or board[idx] != prev_board[idx]:
                _draw_tile(idx, board[idx])
        if score != prev_score:
            _draw_score(score)
        if best_score != prev_best:
            _draw_best(best_score)
        show_screen()

        # 2. Merge pop flash
        if merged_indices:
            _animate_merges(board, merged_indices)

        # 3. Spawn new tile with grow-in animation
        pre_spawn = list(board)
        spawned = spawn_tile(board)
        spawn_idx = -1
        if spawned:
            for idx in range(CELL_COUNT):
                if pre_spawn[idx] == 0 and board[idx] != 0:
                    spawn_idx = idx
                    break
        if spawn_idx >= 0:
            _animate_spawn(spawn_idx, board[spawn_idx])

        prev_board = list(board)
        prev_score = score
        prev_best = best_score

        if not won_shown and has_won(board):
            won_shown = True
            draw_popup(
                "2048 REACHED!",
                [
                    "Score: %d" % score,
                    "",
                    "OK: Keep Playing",
                    "BACK: Exit",
                ],
                border_color=YELLOW,
            )
            show_screen()
            while True:
                wk = wait_key()
                if wk == KEY_NONE or is_back_key(wk):
                    return
                if is_confirm_key(wk):
                    _restore_playfield(board, score, best_score)
                    break

        if not can_move(board):
            retry = show_game_over("GAME OVER", "Score: %d  Best: %d" % (score, best_score))
            if not retry:
                return
            board, score, won_shown, prev_board, prev_score, prev_best = _start_round(best_score)


if __name__ == "__main__":
    main()
