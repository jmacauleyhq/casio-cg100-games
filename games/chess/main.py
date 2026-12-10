# games/chess/main.py — 2-Player Pass-and-Play Chess for Casio fx-CG100 MicroPython
# Strictly 2-player pass-and-play (no AI). Incremental redraws on 384x216 RGB.

from shared.display import (
    BLACK,
    WHITE,
    RED,
    GREEN,
    BLUE,
    YELLOW,
    CYAN,
    GRAY,
    DARK_GRAY,
    LIGHT_GRAY,
    BG_COLOR,
    SCREEN_W,
    SCREEN_H,
    fill_rect,
    draw_rect,
    draw_hline,
    draw_circle,
    fill_circle,
    draw_string,
    clear_screen,
    show_screen,
    casioplot,
    HAS_CASIOPLOT,
)
from shared.input import (
    KEY_UP,
    KEY_DOWN,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_OK,
    KEY_EXE,
    KEY_SHIFT,
    KEY_OPTN,
    is_confirm_key,
    is_back_key,
    wait_key,
)
from shared.ui import (
    UI_HEADER_H,
    UI_STATUS_H,
    UI_PANEL_BG,
    UI_SELECT_BG,
    draw_header,
    draw_status_bar,
    draw_box,
    draw_popup,
    draw_centered_text,
    show_game_over,
)

try:
    from games.chess.rules import (
        EMPTY,
        P_PAWN,
        P_KNIGHT,
        P_BISHOP,
        P_ROOK,
        P_QUEEN,
        P_KING,
        SIDE_WHITE,
        STATUS_PLAYING,
        STATUS_CHECK,
        STATUS_CHECKMATE,
        STATUS_STALEMATE,
        STATUS_DRAW_50,
        STATUS_DRAW_MATERIAL,
        PROMO_TYPES,
        PIECE_CHARS,
        idx_to_sq,
        piece_char,
        create_game,
        find_king,
        is_in_check,
        get_legal_destinations,
        is_promotion_move,
        is_game_over,
        make_move,
    )
except ImportError:
    from rules import (
        EMPTY,
        P_PAWN,
        P_KNIGHT,
        P_BISHOP,
        P_ROOK,
        P_QUEEN,
        P_KING,
        SIDE_WHITE,
        STATUS_PLAYING,
        STATUS_CHECK,
        STATUS_CHECKMATE,
        STATUS_STALEMATE,
        STATUS_DRAW_50,
        STATUS_DRAW_MATERIAL,
        PROMO_TYPES,
        PIECE_CHARS,
        idx_to_sq,
        piece_char,
        create_game,
        find_king,
        is_in_check,
        get_legal_destinations,
        is_promotion_move,
        is_game_over,
        make_move,
    )

# Board geometry on 384x216 display (header y=0..20, status y=198..216)
SQ_SIZE = 21
BOARD_X = 14
BOARD_Y = 21
PANEL_X = 188
PANEL_Y = 21
PANEL_W = 192
PANEL_H = 172

# Board & piece palette
SQ_LIGHT = (222, 206, 174)
SQ_DARK = (128, 92, 62)
SQ_LAST_LIGHT = (188, 198, 98)
SQ_LAST_DARK = (148, 146, 62)
SQ_SELECTED = (95, 165, 230)
SQ_CHECK = (210, 60, 60)

W_FILL = (252, 250, 242)
W_EDGE = (24, 24, 32)
W_SHADE = (192, 188, 174)

B_FILL = (26, 30, 40)
B_EDGE = (232, 234, 242)
B_SHADE = (86, 94, 114)

LEGAL_DOT = (35, 165, 70)
LEGAL_RING = (20, 90, 35)
CAPTURE_RING = (225, 55, 55)

# 15x14 8-bit pixel-art chess sprites: '#' outline, 'O' fill, '+' shade/detail
_PIECE_SPRITES = {
    P_PAWN: (
        "...............",
        "......###......",
        ".....#OOO#.....",
        "....#OOOO+#....",
        "....#OOOO+#....",
        ".....#OO+#.....",
        "......###......",
        ".....#OO+#.....",
        ".....#OO+#.....",
        "....#OOOO+#....",
        "...#OOOOOO+#...",
        "...#+++++++#...",
        "..#OOOOOOOOO#..",
        "..###########..",
    ),
    P_ROOK: (
        "..###.###.###..",
        "..#O#.#O#.#O#..",
        "..#O###O###O#..",
        "..#OOOOOOOO+#..",
        "...#+++++++#...",
        "....#OOOO+#....",
        "....#OOOO+#....",
        "....#OOOO+#....",
        "....#OOOO+#....",
        "....#OOOO+#....",
        "...#OOOOOO+#...",
        "...#+++++++#...",
        "..#OOOOOOOOO#..",
        "..###########..",
    ),
    P_KNIGHT: (
        ".....###.......",
        "....#OO##......",
        "...#OOOOO##....",
        "..#OO+OOOO+#...",
        ".#OOOOOOO++#...",
        ".#OO####O++#...",
        "..##...#OO+#...",
        "......#OOO+#...",
        ".....#OOOO+#...",
        "....#OOOOO+#...",
        "...#OOOOOO+#...",
        "...#+++++++#...",
        "..#OOOOOOOOO#..",
        "..###########..",
    ),
    P_BISHOP: (
        "......###......",
        "......#O#......",
        ".....#OOO#.....",
        "....#OO+OO#....",
        "...#OOO+OO+#...",
        "...#OO+++O+#...",
        "...#OOO+OO+#...",
        "....#OOOO+#....",
        ".....#+++#.....",
        "....#OOOO+#....",
        "...#OOOOOO+#...",
        "...#+++++++#...",
        "..#OOOOOOOOO#..",
        "..###########..",
    ),
    P_QUEEN: (
        ".#....###....#.",
        "#O#..#OOO#..#O#",
        ".#O#.#O+O#.#O#.",
        ".#OO##OOO##OO#.",
        "..#OO+OOO+OO#..",
        "..#OOOOOOOO+#..",
        "...#OOOOOO+#...",
        "...#+++++++#...",
        "....#OOOO+#....",
        "....#OOOO+#....",
        "...#OOOOOO+#...",
        "...#+++++++#...",
        "..#OOOOOOOOO#..",
        "..###########..",
    ),
    P_KING: (
        "......###......",
        ".....##O##.....",
        ".....#OOO#.....",
        ".....##O##.....",
        "...###OOO###...",
        "..#OO+OOO+OO#..",
        "..#OOOOOOOO+#..",
        "..#OO+++++O+#..",
        "...#OOOOOO+#...",
        "....#OOOO+#....",
        "...#OOOOOO+#...",
        "...#+++++++#...",
        "..#OOOOOOOOO#..",
        "..###########..",
    ),
}

_CAP_ORDER = (P_QUEEN, P_ROOK, P_BISHOP, P_KNIGHT, P_PAWN)
_PROMO_LABELS = (
    "Q - Queen",
    "R - Rook",
    "B - Bishop",
    "N - Knight",
)


def _compile_sprites():
    compiled = {}
    for pt, rows in _PIECE_SPRITES.items():
        spans = []
        for ry in range(len(rows)):
            row_str = rows[ry]
            x = 0
            n = len(row_str)
            while x < n:
                ch = row_str[x]
                if ch == ".":
                    x += 1
                    continue
                x0 = x
                x += 1
                while x < n and row_str[x] == ch:
                    x += 1
                tone = 0 if ch == "#" else (1 if ch == "O" else 2)
                spans.append((ry, x0, x, tone))
        compiled[pt] = tuple(spans)
    return compiled


_SPRITE_SPANS = _compile_sprites()
_W_PAL = (W_EDGE, W_FILL, W_SHADE)
_B_PAL = (B_EDGE, B_FILL, B_SHADE)


def _format_captured(pieces):
    if not pieces:
        return "-"
    counts = {P_QUEEN: 0, P_ROOK: 0, P_BISHOP: 0, P_KNIGHT: 0, P_PAWN: 0}
    for p in pieces:
        pt = p if p > 0 else -p
        if pt in counts:
            counts[pt] += 1
    out = []
    for pt in _CAP_ORDER:
        c = counts[pt]
        if c > 0:
            out.append(PIECE_CHARS[pt] * c)
    return "".join(out) if out else "-"


def _checked_king_idx(state):
    if state["status"] == STATUS_CHECK or state["status"] == STATUS_CHECKMATE:
        return find_king(state["board"], state["turn"])
    return -1


def _draw_piece_sprite(sx, sy, piece):
    """Draw a 15x14 8-bit pixel-art chess piece centered inside a 21x21 square."""
    pt = piece if piece > 0 else -piece
    spans = _SPRITE_SPANS.get(pt)
    if spans is None:
        return
    pal = _W_PAL if piece > 0 else _B_PAL
    ox = sx + 3
    oy = sy + 4
    if HAS_CASIOPLOT:
        sp = casioplot.set_pixel
        for ry, x0, x1, tone in spans:
            py = oy + ry
            col = pal[tone]
            for px in range(ox + x0, ox + x1):
                sp(px, py, col)
        return
    for ry, x0, x1, tone in spans:
        fill_rect(ox + x0, oy + ry, x1 - x0, 1, pal[tone])


def _square_bg(state, idx, selected_idx, check_king_idx):
    row = idx // 8
    col = idx % 8
    is_light = ((row + col) & 1) == 0
    if idx == selected_idx:
        return SQ_SELECTED
    if idx == check_king_idx:
        return SQ_CHECK
    lm = state["last_move"]
    if lm is not None and (idx == lm[0] or idx == lm[1]):
        return SQ_LAST_LIGHT if is_light else SQ_LAST_DARK
    return SQ_LIGHT if is_light else SQ_DARK


def _square_visual_key(state, idx, cursor_idx, selected_idx, legal_dests, check_king_idx):
    bg = _square_bg(state, idx, selected_idx, check_king_idx)
    piece = state["board"][idx]
    in_legal = idx in legal_dests
    c_col = (CYAN if in_legal else YELLOW) if idx == cursor_idx else None
    return (bg, piece, in_legal, c_col)


def draw_square(state, idx, cursor_idx, selected_idx, legal_dests, check_king_idx, flipped=False, screen_cache=None):
    """Draw a single 21x21 board square with 8-bit sprite, highlights, and cursor."""
    row = idx // 8
    col = idx % 8
    s_row = 7 - row if flipped else row
    s_col = 7 - col if flipped else col
    s_idx = s_row * 8 + s_col
    vkey = _square_visual_key(state, idx, cursor_idx, selected_idx, legal_dests, check_king_idx)
    if screen_cache is not None and screen_cache[s_idx] == vkey:
        return

    bg, piece, in_legal, c_col = vkey
    sx = BOARD_X + s_col * SQ_SIZE
    sy = BOARD_Y + s_row * SQ_SIZE

    fill_rect(sx, sy, SQ_SIZE, SQ_SIZE, bg)

    # Draw 8-bit piece sprite if occupied
    if piece != EMPTY:
        _draw_piece_sprite(sx, sy, piece)

    # Draw legal move indicator
    if in_legal:
        if piece == EMPTY:
            fill_circle(sx + 10, sy + 10, 3, LEGAL_DOT)
            draw_circle(sx + 10, sy + 10, 3, LEGAL_RING)
        else:
            draw_rect(sx + 2, sy + 2, SQ_SIZE - 4, SQ_SIZE - 4, CAPTURE_RING, 1)

    # Draw cursor outline on top
    if c_col is not None:
        draw_rect(sx, sy, SQ_SIZE, SQ_SIZE, c_col, 2)

    if screen_cache is not None:
        screen_cache[s_idx] = vkey


def _draw_cursor_border_only(state, idx, is_cursor, selected_idx, legal_dests, check_king_idx, flipped, screen_cache):
    """Fast 2px border-only cursor update (152px instead of full square + sprite)."""
    row = idx // 8
    col = idx % 8
    s_row = 7 - row if flipped else row
    s_col = 7 - col if flipped else col
    sx = BOARD_X + s_col * SQ_SIZE
    sy = BOARD_Y + s_row * SQ_SIZE
    bg = _square_bg(state, idx, selected_idx, check_king_idx)
    in_legal = idx in legal_dests
    c_col = (CYAN if in_legal else YELLOW) if is_cursor else None
    draw_rect(sx, sy, SQ_SIZE, SQ_SIZE, c_col if c_col is not None else bg, 2)
    if screen_cache is not None:
        screen_cache[s_row * 8 + s_col] = (bg, state["board"][idx], in_legal, c_col)


def draw_board_squares(state, cursor_idx, selected_idx, legal_dests, flipped=False, screen_cache=None):
    """Redraw board squares (skipping unchanged screen slots when screen_cache is provided)."""
    chk_idx = _checked_king_idx(state)
    for i in range(64):
        draw_square(state, i, cursor_idx, selected_idx, legal_dests, chk_idx, flipped, screen_cache)


def draw_board_labels(flipped=False):
    """Draw board border and rank (1-8) / file (a-h) labels matching board orientation."""
    fill_rect(0, BOARD_Y, BOARD_X - 1, 8 * SQ_SIZE, BG_COLOR)
    fill_rect(BOARD_X, BOARD_Y + 8 * SQ_SIZE + 1, 8 * SQ_SIZE, 10, BG_COLOR)
    draw_rect(BOARD_X - 1, BOARD_Y - 1, 8 * SQ_SIZE + 2, 8 * SQ_SIZE + 2, DARK_GRAY, 1)
    for r in range(8):
        rk = str(r + 1) if flipped else str(8 - r)
        draw_string(4, BOARD_Y + r * SQ_SIZE + 6, rk, LIGHT_GRAY, "small")
    for c in range(8):
        fl = chr(104 - c) if flipped else chr(97 + c)
        draw_string(BOARD_X + c * SQ_SIZE + 7, BOARD_Y + 8 * SQ_SIZE + 1, fl, LIGHT_GRAY, "small")


def _draw_side_panel_static():
    """Draw static side-panel box, divider lines, and control legend once."""
    draw_box(PANEL_X, PANEL_Y, PANEL_W, PANEL_H, UI_PANEL_BG, DARK_GRAY, 1)
    draw_hline(PANEL_X + 6, 63, PANEL_W - 12, DARK_GRAY)
    draw_hline(PANEL_X + 6, 96, PANEL_W - 12, DARK_GRAY)
    draw_hline(PANEL_X + 6, 130, PANEL_W - 12, DARK_GRAY)
    draw_string(PANEL_X + 8, 137, "D-Pad: Move  OK:Pick", LIGHT_GRAY, "small")
    draw_string(PANEL_X + 8, 150, "SHIFT: Flip board", LIGHT_GRAY, "small")
    draw_string(PANEL_X + 8, 163, "BACK: Cancel / Menu", LIGHT_GRAY, "small")


def draw_side_panel(state, selected_idx, legal_dests, auto_flip=True, panel_cache=None):
    """Incrementally redraw only changed fields in the right-hand info panel."""
    if panel_cache is None:
        _draw_side_panel_static()
        panel_cache = {}

    is_white = state["turn"] == SIDE_WHITE
    if panel_cache.get("turn") != is_white:
        fill_rect(PANEL_X + 6, 24, PANEL_W - 12, 18, UI_PANEL_BG)
        if is_white:
            fill_rect(PANEL_X + 8, 26, 14, 14, W_FILL)
            draw_rect(PANEL_X + 8, 26, 14, 14, W_EDGE, 1)
            draw_string(PANEL_X + 28, 26, "WHITE TURN", WHITE, "medium")
        else:
            fill_rect(PANEL_X + 8, 26, 14, 14, B_FILL)
            draw_rect(PANEL_X + 8, 26, 14, 14, B_EDGE, 1)
            draw_string(PANEL_X + 28, 26, "BLACK TURN", CYAN, "medium")
        panel_cache["turn"] = is_white

    st = state["status"]
    if st == STATUS_CHECK:
        st_key = ("! CHECK !", RED, "medium", 46)
    elif st == STATUS_CHECKMATE:
        st_key = ("CHECKMATE!", RED, "medium", 46)
    elif st == STATUS_STALEMATE:
        st_key = ("STALEMATE", YELLOW, "medium", 46)
    elif st == STATUS_DRAW_50:
        st_key = ("50-MOVE DRAW", YELLOW, "small", 46)
    elif st == STATUS_DRAW_MATERIAL:
        st_key = ("INSUFF. MAT.", YELLOW, "small", 46)
    elif selected_idx >= 0:
        st_key = ("Sel: " + idx_to_sq(selected_idx) + " (" + str(len(legal_dests)) + ")", CYAN, "small", 47)
    else:
        st_key = ("Select a piece", GRAY, "small", 47)
    if panel_cache.get("st") != st_key:
        fill_rect(PANEL_X + 6, 44, PANEL_W - 12, 16, UI_PANEL_BG)
        draw_string(PANEL_X + 8, st_key[3], st_key[0], st_key[1], st_key[2])
        panel_cache["st"] = st_key

    lm_str = state["last_move_str"] if state["last_move_str"] else "-"
    mv_key = (state["fullmove"], state["halfmove"], lm_str)
    if panel_cache.get("mv") != mv_key:
        fill_rect(PANEL_X + 6, 66, PANEL_W - 12, 28, UI_PANEL_BG)
        draw_string(PANEL_X + 8, 69, "Move: " + str(state["fullmove"]), WHITE, "small")
        draw_string(PANEL_X + 104, 69, "50m: " + str(state["halfmove"]) + "/100", LIGHT_GRAY, "small")
        draw_string(PANEL_X + 8, 82, "Last: " + lm_str, YELLOW, "small")
        panel_cache["mv"] = mv_key

    cap_w = _format_captured(state["captured_b"])
    cap_b = _format_captured(state["captured_w"])
    cap_key = (cap_w, cap_b)
    if panel_cache.get("cap") != cap_key:
        fill_rect(PANEL_X + 6, 99, PANEL_W - 12, 28, UI_PANEL_BG)
        draw_string(PANEL_X + 8, 102, "W Cap: " + cap_w, WHITE, "small")
        draw_string(PANEL_X + 8, 115, "B Cap: " + cap_b, LIGHT_GRAY, "small")
        panel_cache["cap"] = cap_key

    if panel_cache.get("af") != auto_flip:
        fill_rect(PANEL_X + 6, 174, PANEL_W - 12, 14, UI_PANEL_BG)
        flip_lbl = "Auto-Flip: ON" if auto_flip else "Auto-Flip: OFF"
        draw_string(PANEL_X + 8, 176, flip_lbl, CYAN if auto_flip else GRAY, "small")
        panel_cache["af"] = auto_flip


def _status_text(state, selected_idx):
    st = state["status"]
    if st == STATUS_CHECKMATE:
        winner = "White" if state["winner"] == SIDE_WHITE else "Black"
        return "Checkmate! " + winner + " wins!"
    if st == STATUS_STALEMATE:
        return "Stalemate! Draw."
    if st == STATUS_DRAW_50:
        return "Draw by 50-move rule."
    if st == STATUS_DRAW_MATERIAL:
        return "Draw: Insufficient material."
    turn_name = "White" if state["turn"] == SIDE_WHITE else "Black"
    if selected_idx >= 0:
        return turn_name + ": Choose dest (BACK:Cancel)"
    if st == STATUS_CHECK:
        return turn_name + " in CHECK! Pick a move"
    return turn_name + ": Pick piece (BACK:Menu)"


def draw_full_screen(state, cursor_idx, selected_idx, legal_dests, flipped=False, auto_flip=True, screen_cache=None, panel_cache=None):
    """Draw static chrome, board, side panel, and status bar once on game start."""
    if screen_cache is not None:
        for i in range(64):
            screen_cache[i] = None
    if panel_cache is not None:
        panel_cache.clear()
    clear_screen(BG_COLOR)
    draw_header("CHESS", "2P Pass & Play")
    draw_board_labels(flipped)
    _draw_side_panel_static()
    draw_board_squares(state, cursor_idx, selected_idx, legal_dests, flipped, screen_cache)
    draw_side_panel(state, selected_idx, legal_dests, auto_flip, panel_cache)
    draw_status_bar(_status_text(state, selected_idx))
    show_screen()


def redraw_after_popup(state, cursor_idx, selected_idx, legal_dests, flipped=False, auto_flip=True, screen_cache=None, panel_cache=None):
    """Restore board, labels, side panel, and status bar after a popup without clear_screen."""
    if screen_cache is not None:
        for i in range(64):
            screen_cache[i] = None
    if panel_cache is not None:
        panel_cache.clear()
    draw_header("CHESS", "2P Pass & Play")
    draw_board_labels(flipped)
    _draw_side_panel_static()
    draw_board_squares(state, cursor_idx, selected_idx, legal_dests, flipped, screen_cache)
    draw_side_panel(state, selected_idx, legal_dests, auto_flip, panel_cache)
    draw_status_bar(_status_text(state, selected_idx))
    show_screen()


def choose_promotion():
    """Show interactive Q/R/B/N promotion dialog. Returns promo type or 0 if cancelled."""
    box_w = 180
    box_h = 112
    x0 = (SCREEN_W - box_w) // 2
    y0 = (SCREEN_H - box_h) // 2
    sel = 0

    def _draw_row(idx, active):
        ry = y0 + 34 + idx * 17
        bg = UI_SELECT_BG if active else UI_PANEL_BG
        fg = YELLOW if active else WHITE
        prefix = "> " if active else "  "
        fill_rect(x0 + 10, ry, box_w - 20, 15, bg)
        draw_string(x0 + 18, ry + 2, prefix + _PROMO_LABELS[idx], fg, "small")

    draw_box(x0, y0, box_w, box_h, UI_PANEL_BG, CYAN, 2)
    draw_centered_text(y0 + 8, "PROMOTE PAWN", YELLOW, "medium", x0, box_w)
    draw_hline(x0 + 10, y0 + 26, box_w - 20, DARK_GRAY)
    for i in range(4):
        _draw_row(i, i == sel)
    show_screen()

    while True:
        k = wait_key()
        prev = sel
        if k == KEY_UP or k == KEY_LEFT:
            sel = (sel - 1) % 4
        elif k == KEY_DOWN or k == KEY_RIGHT:
            sel = (sel + 1) % 4
        elif is_confirm_key(k):
            return PROMO_TYPES[sel]
        elif is_back_key(k):
            return 0
        if sel != prev:
            _draw_row(prev, False)
            _draw_row(sel, True)
            show_screen()


def show_pause_popup(auto_flip=True):
    """Show Pause/Exit popup with Auto-Flip toggle. Returns (action, auto_flip)."""
    while True:
        af_txt = "SHIFT: Auto-Flip " + ("[ON]" if auto_flip else "[OFF]")
        draw_popup("CHESS PAUSED", ["OK: Resume", af_txt, "EXE: Restart", "BACK: Exit"])
        show_screen()
        k = wait_key()
        if k == KEY_OK:
            return "resume", auto_flip
        if k == KEY_EXE:
            return "restart", auto_flip
        if k == KEY_SHIFT or k == KEY_OPTN:
            auto_flip = not auto_flip
        elif is_back_key(k):
            return "exit", auto_flip


def _game_over_popup_info(state):
    st = state["status"]
    if st == STATUS_CHECKMATE:
        winner = "White Wins!" if state["winner"] == SIDE_WHITE else "Black Wins!"
        return "CHECKMATE!", winner
    if st == STATUS_STALEMATE:
        return "STALEMATE", "Draw - No legal moves"
    if st == STATUS_DRAW_50:
        return "50-MOVE DRAW", "Draw - 50 moves clock"
    return "DRAW", "Insufficient material"


def main():
    """Run the 2-player pass-and-play Chess game loop."""
    auto_flip = True
    while True:
        state = create_game()
        cursor_idx = 52  # e2
        selected_idx = -1
        legal_dests = []
        flipped = False
        screen_cache = [None] * 64
        panel_cache = {}
        last_status = _status_text(state, selected_idx)
        draw_full_screen(state, cursor_idx, selected_idx, legal_dests, flipped, auto_flip, screen_cache, panel_cache)

        restart_requested = False
        while True:
            k = wait_key()
            dirty = set()
            panel_dirty = False
            status_dirty = False
            full_board_dirty = False

            # Cursor navigation (fast 2px border-only redraw, zero sprite re-render!)
            if k in (KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT):
                r = cursor_idx // 8
                c = cursor_idx % 8
                step = -1 if flipped else 1
                if k == KEY_UP:
                    r = (r - step) % 8
                elif k == KEY_DOWN:
                    r = (r + step) % 8
                elif k == KEY_LEFT:
                    c = (c - step) % 8
                else:
                    c = (c + step) % 8
                new_cursor = r * 8 + c
                if new_cursor != cursor_idx:
                    chk_idx = _checked_king_idx(state)
                    _draw_cursor_border_only(state, cursor_idx, False, selected_idx, legal_dests, chk_idx, flipped, screen_cache)
                    cursor_idx = new_cursor
                    _draw_cursor_border_only(state, cursor_idx, True, selected_idx, legal_dests, chk_idx, flipped, screen_cache)
                    show_screen()
                continue

            elif k == KEY_SHIFT or k == KEY_OPTN:
                flipped = not flipped
                full_board_dirty = True

            elif is_confirm_key(k):
                if selected_idx < 0:
                    # Try to pick up piece belonging to active side
                    p = state["board"][cursor_idx]
                    if p != EMPTY and (p * state["turn"]) > 0:
                        dests = get_legal_destinations(state, cursor_idx)
                        if dests:
                            selected_idx = cursor_idx
                            legal_dests = dests
                            dirty.add(selected_idx)
                            for d in legal_dests:
                                dirty.add(d)
                            panel_dirty = True
                            status_dirty = True
                else:
                    if cursor_idx == selected_idx:
                        # Deselect current piece
                        dirty.add(selected_idx)
                        for d in legal_dests:
                            dirty.add(d)
                        selected_idx = -1
                        legal_dests = []
                        panel_dirty = True
                        status_dirty = True
                    elif cursor_idx in legal_dests:
                        promo = 0
                        if is_promotion_move(state, selected_idx, cursor_idx):
                            promo = choose_promotion()
                            if promo == 0:
                                # Cancelled promotion dialog -> restore board and keep selection
                                redraw_after_popup(state, cursor_idx, selected_idx, legal_dests, flipped, auto_flip, screen_cache, panel_cache)
                                last_status = _status_text(state, selected_idx)
                                continue

                        # Record squares that need incremental redraw
                        old_lm = state["last_move"]
                        if old_lm is not None:
                            dirty.add(old_lm[0])
                            dirty.add(old_lm[1])
                        old_chk = _checked_king_idx(state)
                        if old_chk >= 0:
                            dirty.add(old_chk)

                        dirty.add(selected_idx)
                        dirty.add(cursor_idx)
                        for d in legal_dests:
                            dirty.add(d)

                        # Check special squares (en passant victim or castled rook)
                        moving_p = state["board"][selected_idx]
                        pt = moving_p if moving_p > 0 else -moving_p
                        if pt == P_PAWN and cursor_idx == state["ep_idx"] and state["board"][cursor_idx] == EMPTY:
                            dirty.add((selected_idx // 8) * 8 + (cursor_idx % 8))
                        if pt == P_KING and abs(cursor_idx - selected_idx) == 2:
                            if cursor_idx == 62:
                                dirty.add(63)
                                dirty.add(61)
                            elif cursor_idx == 58:
                                dirty.add(56)
                                dirty.add(59)
                            elif cursor_idx == 6:
                                dirty.add(7)
                                dirty.add(5)
                            elif cursor_idx == 2:
                                dirty.add(0)
                                dirty.add(3)

                        make_move(state, selected_idx, cursor_idx, promo)
                        selected_idx = -1
                        legal_dests = []

                        new_chk = _checked_king_idx(state)
                        if new_chk >= 0:
                            dirty.add(new_chk)

                        # Auto-flip board on turn change unless game is over
                        if auto_flip and not is_game_over(state):
                            want_flip = state["turn"] != SIDE_WHITE
                            if want_flip != flipped:
                                flipped = want_flip
                                full_board_dirty = True

                        if promo != 0:
                            # Promotion dialog covered center of screen
                            redraw_after_popup(state, cursor_idx, selected_idx, legal_dests, flipped, auto_flip, screen_cache, panel_cache)
                            last_status = _status_text(state, selected_idx)
                            dirty.clear()
                            full_board_dirty = False
                        else:
                            panel_dirty = True
                            status_dirty = True

                    else:
                        # Switch selection if cursor is on another friendly piece with legal moves
                        p = state["board"][cursor_idx]
                        if p != EMPTY and (p * state["turn"]) > 0:
                            dests = get_legal_destinations(state, cursor_idx)
                            if dests:
                                dirty.add(selected_idx)
                                for d in legal_dests:
                                    dirty.add(d)
                                selected_idx = cursor_idx
                                legal_dests = dests
                                dirty.add(selected_idx)
                                for d in legal_dests:
                                    dirty.add(d)
                                panel_dirty = True
                                status_dirty = True

            elif is_back_key(k):
                if selected_idx >= 0:
                    dirty.add(selected_idx)
                    for d in legal_dests:
                        dirty.add(d)
                    selected_idx = -1
                    legal_dests = []
                    panel_dirty = True
                    status_dirty = True
                else:
                    action, new_af = show_pause_popup(auto_flip)
                    auto_flip = new_af
                    if auto_flip:
                        flipped = state["turn"] != SIDE_WHITE
                    if action == "exit":
                        return
                    if action == "restart":
                        restart_requested = True
                        break
                    redraw_after_popup(state, cursor_idx, selected_idx, legal_dests, flipped, auto_flip, screen_cache, panel_cache)
                    last_status = _status_text(state, selected_idx)
                    continue

            # Incremental screen update
            if full_board_dirty or dirty or panel_dirty or status_dirty:
                if full_board_dirty:
                    draw_board_labels(flipped)
                    draw_board_squares(state, cursor_idx, selected_idx, legal_dests, flipped, screen_cache)
                elif dirty:
                    chk_idx = _checked_king_idx(state)
                    for sq in dirty:
                        draw_square(state, sq, cursor_idx, selected_idx, legal_dests, chk_idx, flipped, screen_cache)
                if panel_dirty:
                    draw_side_panel(state, selected_idx, legal_dests, auto_flip, panel_cache)
                if status_dirty:
                    new_st = _status_text(state, selected_idx)
                    if new_st != last_status:
                        draw_status_bar(new_st)
                        last_status = new_st
                show_screen()

            if is_game_over(state):
                title, msg = _game_over_popup_info(state)
                if show_game_over(title, msg, "OK:New Game  BACK:Exit"):
                    restart_requested = True
                    break
                return

        if not restart_requested:
            return


if __name__ == "__main__":
    main()
