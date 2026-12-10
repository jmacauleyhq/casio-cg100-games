# games/checkers/main.py — 2-Player Pass-and-Play Checkers for Casio fx-CG100

from shared.display import (
    SCREEN_W,
    SCREEN_H,
    WHITE,
    YELLOW,
    CYAN,
    GREEN,
    ORANGE,
    LIGHT_GRAY,
    BG_COLOR,
    fill_rect,
    draw_rect,
    draw_hline,
    draw_circle,
    fill_circle,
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
    KEY_OPTN,
    is_confirm_key,
    is_back_key,
    wait_key,
)
from shared.ui import (
    UI_HEADER_H,
    UI_STATUS_H,
    UI_PANEL_BG,
    draw_header,
    draw_status_bar,
    draw_box,
    draw_popup,
    show_game_over,
)
from games.checkers.rules import (
    BOARD_SIZE,
    NUM_SQUARES,
    EMPTY,
    P1_MAN,
    P1_KING,
    P2_MAN,
    P2_KING,
    PLAYER_1,
    rc_to_idx,
    idx_to_rc,
    piece_owner,
    is_king,
    has_any_jump,
    get_legal_moves_for_piece,
    create_game,
    apply_move,
)

# Board & side-panel layout on 384x216 display
CELL = 21
BOARD_PX = BOARD_SIZE * CELL  # 168
BOARD_X = 12
BOARD_Y = UI_HEADER_H + ((SCREEN_H - UI_HEADER_H - UI_STATUS_H) - BOARD_PX) // 2  # 25

PANEL_X = 192
PANEL_Y = 23
PANEL_W = 182
PANEL_H = 172

# Palette
LIGHT_SQ = (214, 196, 164)
DARK_SQ = (72, 52, 40)
SEL_SQ = (52, 88, 126)
BOARD_BORDER = (120, 98, 80)

P1_FILL = (215, 46, 46)
P1_RING = (128, 18, 18)
P1_SHINE = (245, 112, 112)

P2_FILL = (238, 238, 242)
P2_RING = (118, 124, 138)
P2_SHINE = (255, 255, 255)

CROWN_BADGE = (78, 52, 14)
CROWN_GOLD = (245, 205, 42)


def create_ui_state(game=None, auto_flip=True):
    """Create UI interaction state wrapping a Checkers game dict."""
    if game is None:
        game = create_game()
    return {
        "game": game,
        "cursor": rc_to_idx(5, 2),
        "selected": -1,
        "targets": [],
        "notice": "",
        "auto_flip": bool(auto_flip),
        "flipped": (game["turn"] != PLAYER_1) if auto_flip else False,
        "screen_cache": [None] * NUM_SQUARES,
        "panel_cache": {},
    }


def _board_to_screen(r, c, flipped):
    if flipped:
        return BOARD_SIZE - 1 - r, BOARD_SIZE - 1 - c
    return r, c


def _sort_targets_visual(targets, flipped):
    """Order legal target squares top-to-bottom, left-to-right in screen coordinates."""
    out = list(targets)
    n = len(out)
    for i in range(1, n):
        cur = out[i]
        r, c = idx_to_rc(cur)
        k_cur = _board_to_screen(r, c, flipped)
        j = i - 1
        while j >= 0:
            rj, cj = idx_to_rc(out[j])
            if _board_to_screen(rj, cj, flipped) <= k_cur:
                break
            out[j + 1] = out[j]
            j -= 1
        out[j + 1] = cur
    return out


def _draw_piece(cx, cy, piece):
    """Draw a circular checkers piece (with crown badge if king) centered at (cx, cy)."""
    rad = 7
    if piece == P1_MAN or piece == P1_KING:
        fill_circle(cx, cy, rad, P1_FILL)
        draw_circle(cx, cy, rad, P1_RING)
        draw_circle(cx, cy, rad - 2, P1_SHINE)
    else:
        fill_circle(cx, cy, rad, P2_FILL)
        draw_circle(cx, cy, rad, P2_RING)
        draw_circle(cx, cy, rad - 2, P2_SHINE)

    if is_king(piece):
        fill_circle(cx, cy, 4, CROWN_BADGE)
        draw_circle(cx, cy, 4, CROWN_GOLD)
        # Compact 7x4 gold crown inside badge
        fill_rect(cx - 3, cy + 1, 7, 1, CROWN_GOLD)
        fill_rect(cx - 2, cy, 5, 1, CROWN_GOLD)
        fill_rect(cx - 3, cy - 1, 1, 2, CROWN_GOLD)
        fill_rect(cx, cy - 2, 1, 2, CROWN_GOLD)
        fill_rect(cx + 3, cy - 1, 1, 2, CROWN_GOLD)


def _square_visual_key(ui_state, idx):
    r, c = idx_to_rc(idx)
    is_sel = idx == ui_state["selected"]
    is_target = idx in ui_state["targets"]
    is_cursor = idx == ui_state["cursor"]
    if (r + c) % 2 == 0:
        bg = LIGHT_SQ
    elif is_sel:
        bg = SEL_SQ
    else:
        bg = DARK_SQ
    piece = ui_state["game"]["board"][idx]
    c_col = (CYAN if is_target else YELLOW) if is_cursor else None
    return (bg, is_sel, is_target, piece, c_col)


def _draw_square(ui_state, idx):
    """Redraw a single square with highlights, piece, and cursor border (skipping cached matches)."""
    r, c = idx_to_rc(idx)
    sr, sc = _board_to_screen(r, c, ui_state["flipped"])
    s_idx = sr * BOARD_SIZE + sc
    vkey = _square_visual_key(ui_state, idx)
    scache = ui_state["screen_cache"]
    if scache[s_idx] == vkey:
        return

    bg, is_sel, is_target, piece, c_col = vkey
    px = BOARD_X + sc * CELL
    py = BOARD_Y + sr * CELL

    fill_rect(px, py, CELL, CELL, bg)

    if is_sel:
        draw_rect(px + 2, py + 2, CELL - 4, CELL - 4, CYAN, 1)
    elif is_target:
        draw_rect(px + 2, py + 2, CELL - 4, CELL - 4, GREEN, 1)
        cx = px + CELL // 2
        cy = py + CELL // 2
        fill_circle(cx, cy, 3, GREEN)
        draw_circle(cx, cy, 4, WHITE)

    if piece != EMPTY:
        _draw_piece(px + CELL // 2, py + CELL // 2, piece)

    if c_col is not None:
        draw_rect(px, py, CELL, CELL, c_col, 2)

    scache[s_idx] = vkey


def _draw_cursor_border_only(ui_state, idx):
    """Fast 2px border-only redraw when moving cursor without altering pieces."""
    r, c = idx_to_rc(idx)
    sr, sc = _board_to_screen(r, c, ui_state["flipped"])
    s_idx = sr * BOARD_SIZE + sc
    vkey = _square_visual_key(ui_state, idx)
    bg, _, _, _, c_col = vkey
    px = BOARD_X + sc * CELL
    py = BOARD_Y + sr * CELL
    draw_rect(px, py, CELL, CELL, c_col if c_col is not None else bg, 2)
    ui_state["screen_cache"][s_idx] = vkey


def _draw_panel_static():
    """Draw the static side-panel frame, headers, and control legend."""
    draw_box(PANEL_X, PANEL_Y, PANEL_W, PANEL_H, UI_PANEL_BG, BOARD_BORDER, 2)
    draw_string(PANEL_X + 10, PANEL_Y + 7, "TURN", LIGHT_GRAY, "small")
    draw_hline(PANEL_X + 8, PANEL_Y + 46, PANEL_W - 16, BOARD_BORDER)
    draw_string(PANEL_X + 10, PANEL_Y + 52, "PIECES", LIGHT_GRAY, "small")
    draw_hline(PANEL_X + 8, PANEL_Y + 94, PANEL_W - 16, BOARD_BORDER)
    draw_hline(PANEL_X + 8, PANEL_Y + 126, PANEL_W - 16, BOARD_BORDER)
    draw_string(PANEL_X + 10, PANEL_Y + 131, "OK:Pick/Move", LIGHT_GRAY, "small")
    draw_string(PANEL_X + 10, PANEL_Y + 143, "SHIFT:Flip board", LIGHT_GRAY, "small")
    draw_string(PANEL_X + 10, PANEL_Y + 155, "BACK:Cancel/Menu", LIGHT_GRAY, "small")


def _draw_panel_dynamic(ui_state):
    """Redraw only the changed turn, count, and status strips in the side panel."""
    game = ui_state["game"]
    turn = game["turn"]
    pcache = ui_state["panel_cache"]

    if pcache.get("turn") != turn:
        fill_rect(PANEL_X + 6, PANEL_Y + 20, PANEL_W - 12, 22, UI_PANEL_BG)
        swatch_x = PANEL_X + 18
        swatch_y = PANEL_Y + 31
        if turn == PLAYER_1:
            fill_circle(swatch_x, swatch_y, 6, P1_FILL)
            draw_circle(swatch_x, swatch_y, 6, P1_RING)
            draw_string(PANEL_X + 32, PANEL_Y + 24, "P1: RED", WHITE, "medium")
        else:
            fill_circle(swatch_x, swatch_y, 6, P2_FILL)
            draw_circle(swatch_x, swatch_y, 6, P2_RING)
            draw_string(PANEL_X + 32, PANEL_Y + 24, "P2: WHITE", WHITE, "medium")
        pcache["turn"] = turn

    cnt_key = (game["p1_count"], game["p2_count"])
    if pcache.get("cnt") != cnt_key:
        fill_rect(PANEL_X + 6, PANEL_Y + 64, PANEL_W - 12, 26, UI_PANEL_BG)
        fill_circle(PANEL_X + 16, PANEL_Y + 71, 4, P1_FILL)
        draw_string(PANEL_X + 26, PANEL_Y + 66, "Red:   " + str(game["p1_count"]), WHITE, "small")
        fill_circle(PANEL_X + 16, PANEL_Y + 84, 4, P2_FILL)
        draw_string(PANEL_X + 26, PANEL_Y + 79, "White: " + str(game["p2_count"]), WHITE, "small")
        pcache["cnt"] = cnt_key

    if game["must_jump_from"] >= 0:
        msg = "MULTI-JUMP!"
        col = ORANGE
    elif has_any_jump(game["board"], turn):
        msg = "FORCED JUMP!"
        col = YELLOW
    elif ui_state["notice"]:
        msg = ui_state["notice"]
        col = ORANGE
    elif ui_state["selected"] >= 0:
        msg = "Pick move (" + str(len(ui_state["targets"])) + ")"
        col = GREEN
    else:
        msg = "Flip:ON" if ui_state["auto_flip"] else "Flip:OFF"
        col = CYAN if ui_state["auto_flip"] else LIGHT_GRAY
    msg_key = (msg, col)
    if pcache.get("msg") != msg_key:
        fill_rect(PANEL_X + 6, PANEL_Y + 98, PANEL_W - 12, 24, UI_PANEL_BG)
        draw_string(PANEL_X + 10, PANEL_Y + 104, msg, col, "small")
        pcache["msg"] = msg_key


def _draw_full(ui_state, full_clear=True):
    """Draw static chrome, board frame, all 64 squares, and side panel."""
    scache = ui_state["screen_cache"]
    for i in range(NUM_SQUARES):
        scache[i] = None
    ui_state["panel_cache"].clear()

    if full_clear:
        clear_screen(BG_COLOR)
        draw_header("Checkers", "2P Pass & Play")
        draw_status_bar("D-Pad:Move  OK:Select  BACK:Menu")
    else:
        fill_rect(0, UI_HEADER_H, SCREEN_W, SCREEN_H - UI_HEADER_H - UI_STATUS_H, BG_COLOR)

    draw_rect(BOARD_X - 2, BOARD_Y - 2, BOARD_PX + 4, BOARD_PX + 4, BOARD_BORDER, 2)
    for idx in range(NUM_SQUARES):
        _draw_square(ui_state, idx)
    _draw_panel_static()
    _draw_panel_dynamic(ui_state)
    show_screen()


def _redraw_cursor_dirty(ui_state, dirty):
    """Fast border-only redraw for cursor movement."""
    if not dirty:
        return
    for idx in dirty:
        _draw_cursor_border_only(ui_state, idx)
    show_screen()


def _redraw_dirty(ui_state, dirty, update_panel=False):
    """Incrementally redraw only modified squares and dynamic panel fields."""
    for idx in dirty:
        _draw_square(ui_state, idx)
    if update_panel:
        _draw_panel_dynamic(ui_state)
    if dirty or update_panel:
        show_screen()


def _redraw_board_all(ui_state, update_panel=True):
    """Redraw all 64 squares (e.g., on board flip) without calling clear_screen()."""
    for idx in range(NUM_SQUARES):
        _draw_square(ui_state, idx)
    if update_panel:
        _draw_panel_dynamic(ui_state)
    show_screen()


def move_cursor(ui_state, dr, dc):
    """Move cursor in screen directions (dr, dc).

    When a piece is selected, the selector locks onto its legal destination squares
    and D-pad moves directly between those legal moves.
    """
    old_idx = ui_state["cursor"]
    flipped = ui_state["flipped"]

    # Move-locked target selection when a piece is selected
    if ui_state["selected"] >= 0 and ui_state["targets"]:
        targets = ui_state["targets"]
        if len(targets) == 1:
            if old_idx != targets[0]:
                ui_state["cursor"] = targets[0]
                return {old_idx, targets[0]}
            return set()

        cur = old_idx if old_idx in targets else targets[0]
        cr, cc = idx_to_rc(cur)
        csr, csc = _board_to_screen(cr, cc, flipped)

        # Pick best target strictly in the pressed screen direction
        best_idx = -1
        best_score = None
        for t in targets:
            if t == cur:
                continue
            tr, tc = idx_to_rc(t)
            tsr, tsc = _board_to_screen(tr, tc, flipped)
            dsr = tsr - csr
            dsc = tsc - csc
            dot = dsr * dr + dsc * dc
            if dot > 0:
                perp = abs(dsr * dc - dsc * dr)
                score = (perp, dot)
                if best_score is None or score < best_score:
                    best_score = score
                    best_idx = t

        if best_idx < 0:
            # Wrap/cycle through legal targets so every move is reachable with any D-pad press
            pos = targets.index(cur)
            step = -1 if (dc < 0 or dr < 0) else 1
            best_idx = targets[(pos + step) % len(targets)]

        if best_idx == old_idx:
            return set()
        ui_state["cursor"] = best_idx
        return {old_idx, best_idx}

    # Free navigation across 8x8 board (oriented to current screen view)
    r, c = idx_to_rc(old_idx)
    step = -1 if flipped else 1
    nr = r + dr * step
    nc = c + dc * step
    if nr < 0:
        nr = 0
    elif nr >= BOARD_SIZE:
        nr = BOARD_SIZE - 1
    if nc < 0:
        nc = 0
    elif nc >= BOARD_SIZE:
        nc = BOARD_SIZE - 1
    new_idx = rc_to_idx(nr, nc)
    if new_idx == old_idx:
        return set()
    ui_state["cursor"] = new_idx
    return {old_idx, new_idx}


def _select_piece(ui_state, idx):
    """Attempt to select piece at idx and lock selector to its legal targets."""
    game = ui_state["game"]
    moves = get_legal_moves_for_piece(
        game["board"], game["turn"], idx, game["must_jump_from"]
    )
    if not moves:
        return set(), False

    dirty = set()
    if ui_state["cursor"] >= 0:
        dirty.add(ui_state["cursor"])
    if ui_state["selected"] >= 0:
        dirty.add(ui_state["selected"])
    for t in ui_state["targets"]:
        dirty.add(t)

    targets = _sort_targets_visual([mv[1] for mv in moves], ui_state["flipped"])
    ui_state["selected"] = idx
    ui_state["targets"] = targets
    ui_state["cursor"] = targets[0]
    ui_state["notice"] = ""
    dirty.add(idx)
    for t in targets:
        dirty.add(t)
    return dirty, True


def handle_confirm(ui_state):
    """Handle OK/EXE press. Return (dirty_set, panel_dirty, move_result)."""
    game = ui_state["game"]
    idx = ui_state["cursor"]
    sel = ui_state["selected"]
    board = game["board"]
    turn = game["turn"]

    # Nothing selected yet -> try picking up piece under cursor
    if sel < 0:
        if piece_owner(board[idx]) != turn:
            return set(), False, None
        dirty, ok = _select_piece(ui_state, idx)
        if not ok:
            if has_any_jump(board, turn):
                ui_state["notice"] = "Must jump!"
            else:
                ui_state["notice"] = "No legal moves"
            return set(), True, None
        return dirty, True, None

    # Clicking a highlighted legal target -> execute move
    if idx in ui_state["targets"]:
        dirty = {sel, idx}
        for t in ui_state["targets"]:
            dirty.add(t)
        res = apply_move(game, sel, idx)
        if res is None:
            return set(), False, None
        if res["captured"] >= 0:
            dirty.add(res["captured"])
        ui_state["notice"] = ""

        if res["chain"]:
            next_moves = get_legal_moves_for_piece(
                board, turn, idx, game["must_jump_from"]
            )
            next_targets = _sort_targets_visual(
                [mv[1] for mv in next_moves], ui_state["flipped"]
            )
            ui_state["selected"] = idx
            ui_state["targets"] = next_targets
            ui_state["cursor"] = next_targets[0]
            dirty.add(idx)
            for t in next_targets:
                dirty.add(t)
        else:
            ui_state["selected"] = -1
            ui_state["targets"] = []

        return dirty, True, res

    # If locked in a multi-jump chain, cannot deselect or switch pieces
    if game["must_jump_from"] >= 0:
        ui_state["notice"] = "Finish jump!"
        return set(), True, None

    # Pressing OK on currently selected square deselects it
    if idx == sel:
        dirty = {sel}
        for t in ui_state["targets"]:
            dirty.add(t)
        ui_state["selected"] = -1
        ui_state["targets"] = []
        ui_state["notice"] = ""
        return dirty, True, None

    # Pressing OK on another own piece switches selection if it has legal moves
    if piece_owner(board[idx]) == turn:
        dirty, ok = _select_piece(ui_state, idx)
        if ok:
            return dirty, True, None
        if has_any_jump(board, turn):
            ui_state["notice"] = "Must jump!"
            return set(), True, None

    return set(), False, None


def handle_back(ui_state):
    """Handle BACK key. Return (dirty_set, panel_dirty, open_pause_popup)."""
    game = ui_state["game"]
    if ui_state["selected"] >= 0 and game["must_jump_from"] < 0:
        sel = ui_state["selected"]
        dirty = {sel, ui_state["cursor"]}
        for t in ui_state["targets"]:
            dirty.add(t)
        ui_state["cursor"] = sel
        ui_state["selected"] = -1
        ui_state["targets"] = []
        ui_state["notice"] = ""
        return dirty, True, False
    return set(), False, True


def _run_pause_popup(auto_flip=True):
    """Show Pause/Exit popup with Auto-Flip toggle. Returns (action, auto_flip)."""
    while True:
        af_txt = "SHIFT: Auto-Flip " + ("[ON]" if auto_flip else "[OFF]")
        draw_popup("Paused", ["OK: Resume", af_txt, "EXE: Restart", "BACK: Exit"])
        show_screen()
        k = wait_key()
        if k == KEY_NONE:
            return "exit", auto_flip
        if k == KEY_OK:
            return "resume", auto_flip
        if k == KEY_EXE:
            return "restart", auto_flip
        if k == KEY_SHIFT or k == KEY_OPTN:
            auto_flip = not auto_flip
        elif is_back_key(k):
            return "exit", auto_flip


def _handle_game_over(game):
    """Show winner popup. Return True to play again, False to exit."""
    if game["winner"] == PLAYER_1:
        title = "RED WINS!"
    else:
        title = "WHITE WINS!"
    summary = "Red:%d  White:%d" % (game["p1_count"], game["p2_count"])
    return show_game_over(title, summary, "OK:Rematch  BACK:Exit")


def main():
    """Main 2-player pass-and-play Checkers loop."""
    ui_state = create_ui_state()
    _draw_full(ui_state, full_clear=True)

    while True:
        k = wait_key()
        if k == KEY_NONE:
            break

        if k == KEY_UP:
            dirty = move_cursor(ui_state, -1, 0)
            _redraw_cursor_dirty(ui_state, dirty)
        elif k == KEY_DOWN:
            dirty = move_cursor(ui_state, 1, 0)
            _redraw_cursor_dirty(ui_state, dirty)
        elif k == KEY_LEFT:
            dirty = move_cursor(ui_state, 0, -1)
            _redraw_cursor_dirty(ui_state, dirty)
        elif k == KEY_RIGHT:
            dirty = move_cursor(ui_state, 0, 1)
            _redraw_cursor_dirty(ui_state, dirty)
        elif k == KEY_SHIFT or k == KEY_OPTN:
            ui_state["flipped"] = not ui_state["flipped"]
            if ui_state["targets"]:
                ui_state["targets"] = _sort_targets_visual(
                    ui_state["targets"], ui_state["flipped"]
                )
            _redraw_board_all(ui_state, update_panel=False)
        elif is_confirm_key(k):
            dirty, panel_dirty, res = handle_confirm(ui_state)
            board_flipped = False
            if res is not None and not res["chain"] and not ui_state["game"]["game_over"]:
                if ui_state["auto_flip"]:
                    want_flip = ui_state["game"]["turn"] != PLAYER_1
                    if want_flip != ui_state["flipped"]:
                        ui_state["flipped"] = want_flip
                        board_flipped = True
            if board_flipped:
                _redraw_board_all(ui_state, update_panel=True)
            else:
                _redraw_dirty(ui_state, dirty, update_panel=panel_dirty)
            if ui_state["game"]["game_over"]:
                if _handle_game_over(ui_state["game"]):
                    ui_state = create_ui_state(auto_flip=ui_state["auto_flip"])
                    _draw_full(ui_state, full_clear=True)
                else:
                    break
        elif is_back_key(k):
            dirty, panel_dirty, open_pause = handle_back(ui_state)
            if open_pause:
                action, new_af = _run_pause_popup(ui_state["auto_flip"])
                ui_state["auto_flip"] = new_af
                if new_af:
                    ui_state["flipped"] = ui_state["game"]["turn"] != PLAYER_1
                if action == "exit":
                    break
                if action == "restart":
                    ui_state = create_ui_state(auto_flip=new_af)
                    _draw_full(ui_state, full_clear=True)
                else:
                    _draw_full(ui_state, full_clear=False)
            else:
                _redraw_dirty(ui_state, dirty, update_panel=panel_dirty)


if __name__ == "__main__":
    main()
