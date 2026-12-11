# games/connect4/main.py — 2-Player Pass-and-Play Connect 4 for Casio fx-CG100

from shared.display import (
    SCREEN_W,
    SCREEN_H,
    BG_COLOR,
    WHITE,
    YELLOW,
    CYAN,
    GRAY,
    DARK_GRAY,
    LIGHT_GRAY,
    fill_rect,
    draw_rect,
    draw_hline,
    draw_vline,
    draw_circle,
    fill_circle,
    draw_string,
    clear_screen,
    show_screen,
    is_headless,
)
from shared.input import (
    KEY_NONE,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_OK,
    KEY_EXE,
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
)

COLS = 7
ROWS = 6
CELL_COUNT = COLS * ROWS

EMPTY = 0
PLAYER_1 = 1
PLAYER_2 = 2

# Layout geometry for 384x216 display
CELL_SIZE = 24
BOARD_PAD = 3
BOARD_W = COLS * CELL_SIZE + BOARD_PAD * 2  # 174
BOARD_H = ROWS * CELL_SIZE + BOARD_PAD * 2  # 150
BOARD_X = 14
BOARD_Y = 46

SELECTOR_Y = 22
SELECTOR_H = 22
DISC_R = 9

PANEL_X = 200
PANEL_Y = 23
PANEL_W = SCREEN_W - PANEL_X - 12  # 172

TURN_BOX_Y = PANEL_Y
TURN_BOX_H = 54
SCORE_BOX_Y = TURN_BOX_Y + TURN_BOX_H + 6  # 83
SCORE_BOX_H = 60
CTRL_BOX_Y = SCORE_BOX_Y + SCORE_BOX_H + 6  # 149
CTRL_BOX_H = 47

# Palette
BOARD_BLUE = (24, 82, 198)
BOARD_BEVEL_LIGHT = (64, 136, 244)
BOARD_BEVEL_DARK = (12, 46, 126)
SLOT_EMPTY = (16, 20, 30)
SLOT_SHADOW = (10, 13, 20)

P1_FILL = (224, 42, 42)
P1_RING = (138, 18, 18)
P1_SHINE = (250, 120, 120)

P2_FILL = (242, 208, 36)
P2_RING = (156, 126, 14)
P2_SHINE = (255, 244, 150)

WIN_RING = WHITE
WIN_CENTER = WHITE

_STATUS_PLAY = "L/R:Col  OK/EXE:Drop  BACK:Menu"
_STATUS_OVER = "OK/EXE:Rematch  BACK:Exit"

_AXES = ((0, 1), (1, 0), (1, 1), (1, -1))


def rc_to_idx(row, col):
    """Convert (row, col) to flat 1D board index."""
    return row * COLS + col


def idx_to_rc(idx):
    """Convert flat 1D board index to (row, col)."""
    return idx // COLS, idx % COLS


def create_game(scores=None, starting_player=PLAYER_1):
    """Create a fresh Connect 4 game state dictionary."""
    if scores is None:
        score_map = {"p1": 0, "p2": 0, "draws": 0}
    else:
        score_map = {
            "p1": int(scores.get("p1", 0)),
            "p2": int(scores.get("p2", 0)),
            "draws": int(scores.get("draws", 0)),
        }
    starter = PLAYER_2 if starting_player == PLAYER_2 else PLAYER_1
    return {
        "board": [EMPTY] * CELL_COUNT,
        "turn": starter,
        "starting_player": starter,
        "cursor_col": COLS // 2,
        "move_count": 0,
        "game_over": False,
        "winner": 0,
        "is_draw": False,
        "win_line": [],
        "scores": score_map,
        "last_move": (-1, -1),
        "notice": "",
    }


def reset_round(game, alternate_starter=True):
    """Reset the board for a new round while preserving match scores."""
    prev_starter = game["starting_player"]
    if alternate_starter:
        next_starter = PLAYER_2 if prev_starter == PLAYER_1 else PLAYER_1
    else:
        next_starter = prev_starter
    fresh = create_game(scores=game["scores"], starting_player=next_starter)
    for k in fresh:
        game[k] = fresh[k]
    return game


def get_drop_row(board, col):
    """Return lowest empty row in col, or -1 if col is invalid or full."""
    if col < 0 or col >= COLS:
        return -1
    for r in range(ROWS - 1, -1, -1):
        if board[r * COLS + col] == EMPTY:
            return r
    return -1


def can_drop(board, col):
    """Return True if a disc can be dropped into col."""
    return get_drop_row(board, col) >= 0


def is_board_full(board):
    """Return True if no empty slots remain in the top row."""
    for c in range(COLS):
        if board[c] == EMPTY:
            return False
    return True


def find_win_line_from(board, row, col, player):
    """Return list of (r, c) cells in any 4-in-a-row through (row, col), else []."""
    if player != PLAYER_1 and player != PLAYER_2:
        return []
    if row < 0 or row >= ROWS or col < 0 or col >= COLS:
        return []
    if board[row * COLS + col] != player:
        return []

    win_cells = []
    seen = set()
    for dr, dc in _AXES:
        neg = []
        r = row - dr
        c = col - dc
        while 0 <= r < ROWS and 0 <= c < COLS and board[r * COLS + c] == player:
            neg.append((r, c))
            r -= dr
            c -= dc

        pos = []
        r = row + dr
        c = col + dc
        while 0 <= r < ROWS and 0 <= c < COLS and board[r * COLS + c] == player:
            pos.append((r, c))
            r += dr
            c += dc

        line = []
        for i in range(len(neg) - 1, -1, -1):
            line.append(neg[i])
        line.append((row, col))
        for cell in pos:
            line.append(cell)

        if len(line) >= 4:
            for cell in line:
                if cell not in seen:
                    seen.add(cell)
                    win_cells.append(cell)
    return win_cells


def find_any_win(board):
    """Scan board for any 4-in-a-row. Returns (winner, win_line) or (0, [])."""
    for r in range(ROWS):
        for c in range(COLS):
            p = board[r * COLS + c]
            if p != EMPTY:
                line = find_win_line_from(board, r, c, p)
                if line:
                    return p, line
    return 0, []


def move_selector(game, delta):
    """Shift hovering column selector by delta with wrap-around. Return (prev, new)."""
    prev_col = game["cursor_col"]
    new_col = (prev_col + delta) % COLS
    game["cursor_col"] = new_col
    game["notice"] = ""
    return prev_col, new_col


def drop_disc(game, col):
    """Drop active player's disc into col. Return move info dict or None if illegal."""
    if game["game_over"]:
        return None
    row = get_drop_row(game["board"], col)
    if row < 0:
        return None

    player = game["turn"]
    game["board"][row * COLS + col] = player
    game["move_count"] += 1
    game["last_move"] = (row, col)
    game["notice"] = ""

    win_line = find_win_line_from(game["board"], row, col, player)
    if win_line:
        game["game_over"] = True
        game["winner"] = player
        game["is_draw"] = False
        game["win_line"] = win_line
        if player == PLAYER_1:
            game["scores"]["p1"] += 1
        else:
            game["scores"]["p2"] += 1
    elif is_board_full(game["board"]):
        game["game_over"] = True
        game["winner"] = 0
        game["is_draw"] = True
        game["win_line"] = []
        game["scores"]["draws"] += 1
    else:
        game["turn"] = PLAYER_2 if player == PLAYER_1 else PLAYER_1

    return {
        "row": row,
        "col": col,
        "player": player,
        "winner": game["winner"],
        "is_draw": game["is_draw"],
        "win_line": list(game["win_line"]),
    }


def _cell_center(row, col):
    cx = BOARD_X + BOARD_PAD + col * CELL_SIZE + CELL_SIZE // 2
    cy = BOARD_Y + BOARD_PAD + row * CELL_SIZE + CELL_SIZE // 2
    return cx, cy


def _disc_colors(player):
    if player == PLAYER_1:
        return P1_FILL, P1_RING, P1_SHINE
    return P2_FILL, P2_RING, P2_SHINE


def _draw_disc(cx, cy, radius, player, highlighted=False):
    if player == EMPTY:
        fill_circle(cx, cy, radius, SLOT_EMPTY)
        draw_circle(cx, cy, radius, SLOT_SHADOW)
        return
    fill_c, ring_c, shine_c = _disc_colors(player)
    fill_circle(cx, cy, radius, fill_c)
    draw_circle(cx, cy, radius, ring_c)
    if radius >= 6:
        fill_circle(cx - 3, cy - 3, 2, shine_c)
    if highlighted:
        draw_circle(cx, cy, radius + 1, WIN_RING)
        draw_circle(cx, cy, radius - 1, WIN_RING)
        fill_circle(cx, cy, 3, WIN_CENTER)


def _draw_cell(row, col, value, highlighted=False):
    cx, cy = _cell_center(row, col)
    # Clear cell interior back to board blue before drawing slot/disc
    if highlighted:
        fill_circle(cx, cy, DISC_R + 2, BOARD_BLUE)
    _draw_disc(cx, cy, DISC_R, value, highlighted=highlighted)


def _draw_selector(col, player, active=True):
    cx, _ = _cell_center(0, col)
    x0 = cx - CELL_SIZE // 2
    fill_rect(x0, SELECTOR_Y, CELL_SIZE, SELECTOR_H, BG_COLOR)
    if not active:
        return
    cy = SELECTOR_Y + 9
    _draw_disc(cx, cy, 8, player, highlighted=False)
    # Small downward pointer under hovering disc
    fill_rect(cx - 3, SELECTOR_Y + 18, 7, 2, WHITE)
    fill_rect(cx - 1, SELECTOR_Y + 20, 3, 2, WHITE)


def _clear_selector_strip():
    fill_rect(BOARD_X, SELECTOR_Y, BOARD_W, SELECTOR_H, BG_COLOR)


def _animate_drop(col, target_row, player):
    """Incrementally animate a disc falling down col to target_row."""
    _draw_selector(col, player, active=False)
    for r in range(target_row + 1):
        if r > 0:
            _draw_cell(r - 1, col, EMPTY)
        _draw_cell(r, col, player)
        show_screen()
        if not is_headless():
            sleep_ms(26)


def _draw_board_frame():
    fill_rect(BOARD_X, BOARD_Y, BOARD_W, BOARD_H, BOARD_BLUE)
    draw_hline(BOARD_X, BOARD_Y, BOARD_W, BOARD_BEVEL_LIGHT)
    draw_vline(BOARD_X, BOARD_Y, BOARD_H, BOARD_BEVEL_LIGHT)
    draw_hline(BOARD_X, BOARD_Y + BOARD_H - 1, BOARD_W, BOARD_BEVEL_DARK)
    draw_vline(BOARD_X + BOARD_W - 1, BOARD_Y, BOARD_H, BOARD_BEVEL_DARK)
    draw_rect(BOARD_X + 1, BOARD_Y + 1, BOARD_W - 2, BOARD_H - 2, BOARD_BEVEL_DARK, 1)


def _draw_all_cells(game):
    win_set = set(game["win_line"])
    board = game["board"]
    for r in range(ROWS):
        for c in range(COLS):
            val = board[r * COLS + c]
            _draw_cell(r, c, val, highlighted=((r, c) in win_set))


def _draw_turn_box(game):
    if game["game_over"]:
        border = YELLOW if game["winner"] != 0 else CYAN
    elif game["turn"] == PLAYER_1:
        border = P1_FILL
    else:
        border = P2_FILL

    draw_box(PANEL_X, TURN_BOX_Y, PANEL_W, TURN_BOX_H, UI_PANEL_BG, border, 1)

    if game["game_over"]:
        draw_string(PANEL_X + 8, TURN_BOX_Y + 5, "RESULT", LIGHT_GRAY, "small")
        if game["winner"] == PLAYER_1:
            _draw_disc(PANEL_X + 20, TURN_BOX_Y + 31, 8, PLAYER_1)
            draw_string(PANEL_X + 36, TURN_BOX_Y + 24, "RED WINS!", P1_SHINE, "medium")
        elif game["winner"] == PLAYER_2:
            _draw_disc(PANEL_X + 20, TURN_BOX_Y + 31, 8, PLAYER_2)
            draw_string(PANEL_X + 36, TURN_BOX_Y + 24, "YELLOW WINS!", YELLOW, "medium")
        else:
            draw_string(PANEL_X + 12, TURN_BOX_Y + 24, "DRAW GAME!", CYAN, "medium")
        return

    draw_string(PANEL_X + 8, TURN_BOX_Y + 5, "TURN", LIGHT_GRAY, "small")
    if game["turn"] == PLAYER_1:
        _draw_disc(PANEL_X + 20, TURN_BOX_Y + 27, 8, PLAYER_1)
        draw_string(PANEL_X + 36, TURN_BOX_Y + 20, "P1 (RED)", WHITE, "medium")
    else:
        _draw_disc(PANEL_X + 20, TURN_BOX_Y + 27, 8, PLAYER_2)
        draw_string(PANEL_X + 36, TURN_BOX_Y + 20, "P2 (YELLOW)", WHITE, "medium")

    if game["notice"]:
        draw_string(PANEL_X + 8, TURN_BOX_Y + 41, game["notice"], YELLOW, "small")
    else:
        col_txt = "Col %d of %d" % (game["cursor_col"] + 1, COLS)
        draw_string(PANEL_X + 8, TURN_BOX_Y + 41, col_txt, LIGHT_GRAY, "small")


def _draw_score_box(game):
    draw_box(PANEL_X, SCORE_BOX_Y, PANEL_W, SCORE_BOX_H, UI_PANEL_BG, DARK_GRAY, 1)
    draw_string(PANEL_X + 8, SCORE_BOX_Y + 5, "SCORE", LIGHT_GRAY, "small")

    scores = game["scores"]
    _draw_disc(PANEL_X + 16, SCORE_BOX_Y + 24, 5, PLAYER_1)
    draw_string(PANEL_X + 28, SCORE_BOX_Y + 19, "P1 Red:   %d" % scores["p1"], WHITE, "small")

    _draw_disc(PANEL_X + 16, SCORE_BOX_Y + 38, 5, PLAYER_2)
    draw_string(PANEL_X + 28, SCORE_BOX_Y + 33, "P2 Yel:   %d" % scores["p2"], WHITE, "small")

    fill_circle(PANEL_X + 16, SCORE_BOX_Y + 51, 4, GRAY)
    draw_string(PANEL_X + 28, SCORE_BOX_Y + 47, "Draws:    %d" % scores["draws"], LIGHT_GRAY, "small")


def _draw_controls_box(game_over):
    draw_box(PANEL_X, CTRL_BOX_Y, PANEL_W, CTRL_BOX_H, UI_PANEL_BG, DARK_GRAY, 1)
    if game_over:
        draw_string(PANEL_X + 8, CTRL_BOX_Y + 5, "GAME OVER", YELLOW, "small")
        draw_string(PANEL_X + 8, CTRL_BOX_Y + 19, "OK/EXE: Rematch", WHITE, "small")
        draw_string(PANEL_X + 8, CTRL_BOX_Y + 32, "BACK: Exit", WHITE, "small")
    else:
        draw_string(PANEL_X + 8, CTRL_BOX_Y + 5, "CONTROLS", LIGHT_GRAY, "small")
        draw_string(PANEL_X + 8, CTRL_BOX_Y + 19, "L/R: Move  OK: Drop", WHITE, "small")
        draw_string(PANEL_X + 8, CTRL_BOX_Y + 32, "BACK: Pause / Exit", WHITE, "small")


def _draw_full(game, full_clear=True):
    """Draw static board, selector, and HUD. Use full_clear=False to avoid flicker."""
    if full_clear:
        clear_screen(BG_COLOR)
        draw_header("CONNECT 4", "2P Pass & Play")
    else:
        fill_rect(0, UI_HEADER_H, SCREEN_W, SCREEN_H - UI_HEADER_H - UI_STATUS_H, BG_COLOR)
    draw_status_bar(_STATUS_OVER if game["game_over"] else _STATUS_PLAY)
    _draw_board_frame()
    _draw_all_cells(game)
    _clear_selector_strip()
    if not game["game_over"]:
        _draw_selector(game["cursor_col"], game["turn"], active=True)
    _draw_turn_box(game)
    _draw_score_box(game)
    _draw_controls_box(game["game_over"])
    show_screen()


def _redraw_round_reset(game):
    """Redraw board, selector, and HUD for a new round without clear_screen()."""
    _draw_board_frame()
    _draw_all_cells(game)
    _clear_selector_strip()
    _draw_selector(game["cursor_col"], game["turn"], active=True)
    _draw_turn_box(game)
    _draw_score_box(game)
    _draw_controls_box(False)
    draw_status_bar(_STATUS_PLAY)
    show_screen()


def _run_pause_popup():
    """Show Pause/Menu popup. Returns 'resume', 'restart', or 'exit'."""
    draw_popup(
        "Paused",
        ["OK: Resume", "EXE: Restart Round", "BACK: Exit Game"],
    )
    show_screen()
    while True:
        k = wait_key()
        if k == KEY_NONE:
            return "exit"
        if k == KEY_OK:
            return "resume"
        if k == KEY_EXE:
            return "restart"
        if is_back_key(k):
            return "exit"


def _wait_game_over_choice():
    """Wait for rematch or exit after win/draw. Returns True for rematch, False to exit."""
    while True:
        k = wait_key()
        if k == KEY_NONE or is_back_key(k):
            return False
        if is_confirm_key(k):
            return True


def main():
    """Run the 2-player pass-and-play Connect 4 game loop."""
    game = create_game()
    _draw_full(game, full_clear=True)

    while True:
        k = wait_key()
        if k == KEY_NONE:
            break

        if k == KEY_LEFT:
            prev_col, new_col = move_selector(game, -1)
            if prev_col != new_col:
                _draw_selector(prev_col, game["turn"], active=False)
                _draw_selector(new_col, game["turn"], active=True)
            _draw_turn_box(game)
            show_screen()

        elif k == KEY_RIGHT:
            prev_col, new_col = move_selector(game, 1)
            if prev_col != new_col:
                _draw_selector(prev_col, game["turn"], active=False)
                _draw_selector(new_col, game["turn"], active=True)
            _draw_turn_box(game)
            show_screen()

        elif is_confirm_key(k):
            col = game["cursor_col"]
            if not can_drop(game["board"], col):
                game["notice"] = "Column full!"
                _draw_turn_box(game)
                show_screen()
                continue

            dropping_player = game["turn"]
            res = drop_disc(game, col)
            if res is None:
                continue

            _animate_drop(col, res["row"], dropping_player)

            if res["win_line"]:
                for wr, wc in res["win_line"]:
                    _draw_cell(wr, wc, dropping_player, highlighted=True)

            if game["game_over"]:
                _draw_turn_box(game)
                _draw_score_box(game)
                _draw_controls_box(True)
                draw_status_bar(_STATUS_OVER)
                show_screen()
                if not is_headless() and res["win_line"]:
                    sleep_ms(300)
                if _wait_game_over_choice():
                    reset_round(game, alternate_starter=True)
                    _redraw_round_reset(game)
                else:
                    break
            else:
                _draw_selector(game["cursor_col"], game["turn"], active=True)
                _draw_turn_box(game)
                show_screen()

        elif is_back_key(k):
            action = _run_pause_popup()
            if action == "exit":
                break
            if action == "restart":
                reset_round(game, alternate_starter=False)
            _draw_full(game, full_clear=False)


if __name__ == "__main__":
    main()
