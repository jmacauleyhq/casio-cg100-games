# games/battleships/main.py — 2-Player Pass-and-Play Battleships for Casio fx-CG100

from shared.display import (
    SCREEN_W,
    SCREEN_H,
    WHITE,
    RED,
    GREEN,
    YELLOW,
    CYAN,
    ORANGE,
    LIGHT_GRAY,
    GRAY,
    DARK_GRAY,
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
    KEY_UP,
    KEY_DOWN,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_EXE,
    KEY_SHIFT,
    KEY_OPTN,
    KEY_AC,
    is_confirm_key,
    is_back_key,
    wait_key,
)
from shared.ui import (
    UI_HEADER_H,
    UI_STATUS_H,
    UI_PANEL_BG,
    draw_centered_text,
    draw_header,
    draw_status_bar,
    draw_box,
    draw_popup,
    draw_grid_lines,
)
from games.battleships.rules import (
    GRID_SIZE,
    PLAYER_1,
    PLAYER_2,
    SHIPS,
    SHIP_SHORT,
    NUM_SHIPS,
    SHOT_NONE,
    SHOT_MISS,
    SHOT_HIT,
    PHASE_PLACE_P1,
    PHASE_PASS_P2_PLACE,
    PHASE_PLACE_P2,
    PHASE_PASS_P1_BATTLE,
    PHASE_BATTLE,
    PHASE_PASS_NEXT_TURN,
    PHASE_GAME_OVER,
    COL_LABELS,
    rc_to_idx,
    coord_label,
    opponent_of,
    create_game,
    get_ship_preview_cells,
    validate_placement,
    undo_last_placement,
    place_ship_for_active_player,
    confirm_privacy_handoff,
    ships_remaining,
    fire_shot,
    advance_turn_after_shot,
)

# Placement phase layout (384x216)
PLACE_CELL = 15
PLACE_X = 28
PLACE_Y = 36
PLACE_PANEL_X = 190
PLACE_PANEL_Y = 26
PLACE_PANEL_W = 186
PLACE_PANEL_H = 164

# Battle phase layout (dual side-by-side 10x10 grids on 384x216)
BATTLE_CELL = 13
TARGET_X = 20
TARGET_Y = 42
OWN_X = 176
OWN_Y = 42
INFO_X = 312
INFO_Y = 24
INFO_W = 68
INFO_H = 148
FEEDBACK_X = 6
FEEDBACK_Y = 176
FEEDBACK_W = 372
FEEDBACK_H = 19

# Palette
WATER_COLOR = (18, 46, 86)
WATER_DOT = (30, 68, 118)
MISS_BG = (22, 58, 102)
HIT_BG = (58, 34, 42)
SUNK_BG = (115, 22, 26)
SHIP_COLOR = (110, 126, 146)
SHIP_INNER = (142, 158, 178)
GRID_LINE = (52, 82, 120)


def create_ui_state(game=None):
    """Create UI state wrapping a Battleships game dictionary."""
    if game is None:
        game = create_game()
    return {
        "game": game,
        "cursor_r": 0,
        "cursor_c": 0,
        "horizontal": True,
        "notice": "",
        "notice_color": LIGHT_GRAY,
        "shot_pending_pass": False,
        "p_cursors": {PLAYER_1: (0, 0), PLAYER_2: (0, 0)},
    }


def _is_placing_phase(phase):
    return phase == PHASE_PLACE_P1 or phase == PHASE_PLACE_P2


def _is_privacy_phase(phase):
    return (
        phase == PHASE_PASS_P2_PLACE
        or phase == PHASE_PASS_P1_BATTLE
        or phase == PHASE_PASS_NEXT_TURN
    )


def _draw_axis_labels(grid_x, grid_y, cell_sz):
    """Draw A..J column headers and 1..10 row labels around a 10x10 grid."""
    col_off = (cell_sz - 6) // 2
    for c in range(GRID_SIZE):
        draw_string(grid_x + c * cell_sz + col_off, grid_y - 9, COL_LABELS[c], LIGHT_GRAY, "small")
    row_off = (cell_sz - 8) // 2
    for r in range(GRID_SIZE):
        lbl = str(r + 1)
        lx = grid_x - (14 if r == 9 else 8)
        draw_string(lx, grid_y + r * cell_sz + row_off, lbl, LIGHT_GRAY, "small")


def _placement_preview_info(ui):
    """Return (preview_cells_set_list, is_valid, reason) for current ship."""
    game = ui["game"]
    p_state = game["players"][game["active_player"]]
    ship_idx = p_state["placed_count"]
    if ship_idx >= NUM_SHIPS:
        return [], False, ""
    length = SHIPS[ship_idx][1]
    cells, _ = get_ship_preview_cells(
        ui["cursor_r"], ui["cursor_c"], length, ui["horizontal"]
    )
    ok, reason, _ = validate_placement(
        p_state, ship_idx, ui["cursor_r"], ui["cursor_c"], ui["horizontal"]
    )
    return cells, ok, reason


def _draw_place_cell(ui, r, c, preview_cells=None, preview_ok=False):
    """Redraw a single cell (r, c) on the placement grid."""
    game = ui["game"]
    p_state = game["players"][game["active_player"]]
    px = PLACE_X + c * PLACE_CELL + 1
    py = PLACE_Y + r * PLACE_CELL + 1
    sz = PLACE_CELL - 1

    has_ship = p_state["ships"][rc_to_idx(r, c)] != 0
    if has_ship:
        fill_rect(px, py, sz, sz, SHIP_COLOR)
        fill_rect(px + 2, py + 2, sz - 4, sz - 4, SHIP_INNER)
    else:
        fill_rect(px, py, sz, sz, WATER_COLOR)
        fill_rect(px + 6, py + 6, 2, 2, WATER_DOT)

    if preview_cells is None:
        preview_cells, preview_ok, _ = _placement_preview_info(ui)

    in_preview = False
    for i in range(len(preview_cells)):
        if preview_cells[i][0] == r and preview_cells[i][1] == c:
            in_preview = True
            break

    if in_preview:
        outline = GREEN if preview_ok else RED
        draw_rect(px, py, sz, sz, outline, 2)
    if r == ui["cursor_r"] and c == ui["cursor_c"]:
        fill_rect(px + 5, py + 5, 4, 4, YELLOW)


def _draw_place_dynamic_panel(ui):
    """Redraw only the dynamic orientation/cursor/notice area of placement panel."""
    game = ui["game"]
    p_state = game["players"][game["active_player"]]
    ship_idx = p_state["placed_count"]

    x_in = PLACE_PANEL_X + 8
    w_in = PLACE_PANEL_W - 16

    # Current ship & orientation header
    fill_rect(x_in, PLACE_PANEL_Y + 24, w_in, 26, UI_PANEL_BG)
    if ship_idx < NUM_SHIPS:
        sname, slen = SHIPS[ship_idx]
        draw_string(x_in, PLACE_PANEL_Y + 24, "> " + sname + " (" + str(slen) + ")", YELLOW, "small")
    dir_txt = "HORIZ" if ui["horizontal"] else "VERT"
    aim_txt = coord_label(ui["cursor_r"], ui["cursor_c"])
    draw_string(x_in, PLACE_PANEL_Y + 37, "Dir:" + dir_txt + "  Pos:" + aim_txt, CYAN, "small")

    # Notice line at bottom of placement panel
    fill_rect(x_in, PLACE_PANEL_Y + 146, w_in, 12, UI_PANEL_BG)
    if ui["notice"]:
        draw_string(x_in, PLACE_PANEL_Y + 146, ui["notice"][:28], ui["notice_color"], "small")


def _draw_place_checklist(ui):
    """Draw the 5-ship placement checklist inside the placement panel."""
    game = ui["game"]
    p_state = game["players"][game["active_player"]]
    placed = p_state["placed_count"]
    x_in = PLACE_PANEL_X + 8
    y0 = PLACE_PANEL_Y + 56
    fill_rect(x_in, y0, PLACE_PANEL_W - 16, 60, UI_PANEL_BG)
    for i in range(NUM_SHIPS):
        sname, slen = SHIPS[i]
        ry = y0 + i * 11
        if i < placed:
            col = GREEN
            tag = "[OK] "
        elif i == placed:
            col = YELLOW
            tag = "[>>] "
        else:
            col = GRAY
            tag = "[  ] "
        draw_string(x_in, ry, tag + sname + " (" + str(slen) + ")", col, "small")


def draw_placement_screen(ui):
    """Draw the full ship-placement screen once for the active player."""
    game = ui["game"]
    player = game["active_player"]

    clear_screen(BG_COLOR)
    draw_header("BATTLESHIPS", "P" + str(player) + " PLACE")
    draw_status_bar("Move:D-Pad  EXE/SHF:Rot  OK:Place  OPTN:Undo")

    _draw_axis_labels(PLACE_X, PLACE_Y, PLACE_CELL)
    draw_grid_lines(PLACE_X, PLACE_Y, GRID_SIZE, GRID_SIZE, PLACE_CELL, PLACE_CELL, GRID_LINE)

    preview_cells, preview_ok, _ = _placement_preview_info(ui)
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            _draw_place_cell(ui, r, c, preview_cells, preview_ok)

    draw_box(PLACE_PANEL_X, PLACE_PANEL_Y, PLACE_PANEL_W, PLACE_PANEL_H, UI_PANEL_BG, GRAY, 1)
    draw_string(
        PLACE_PANEL_X + 8,
        PLACE_PANEL_Y + 6,
        "PLAYER " + str(player) + " SETUP",
        WHITE,
        "medium",
    )
    draw_hline(PLACE_PANEL_X + 6, PLACE_PANEL_Y + 21, PLACE_PANEL_W - 12, DARK_GRAY)
    _draw_place_dynamic_panel(ui)
    _draw_place_checklist(ui)

    cy = PLACE_PANEL_Y + 118
    draw_hline(PLACE_PANEL_X + 6, cy - 3, PLACE_PANEL_W - 12, DARK_GRAY)
    draw_string(PLACE_PANEL_X + 8, cy, "EXE/SHIFT: Rotate", LIGHT_GRAY, "small")
    draw_string(PLACE_PANEL_X + 8, cy + 12, "OK:Place  OPTN:Undo", LIGHT_GRAY, "small")
    show_screen()


def _draw_target_cell(ui, r, c, is_cursor):
    """Redraw a single cell (r, c) on the Target Radar grid."""
    game = ui["game"]
    opp = game["players"][opponent_of(game["active_player"])]
    idx = rc_to_idx(r, c)
    shot = opp["shots_received"][idx]

    px = TARGET_X + c * BATTLE_CELL + 1
    py = TARGET_Y + r * BATTLE_CELL + 1
    sz = BATTLE_CELL - 1
    cx = px + 5
    cy = py + 5

    if shot == SHOT_NONE:
        fill_rect(px, py, sz, sz, WATER_COLOR)
        fill_rect(cx, cy, 2, 2, WATER_DOT)
    elif shot == SHOT_MISS:
        fill_rect(px, py, sz, sz, MISS_BG)
        fill_circle(cx, cy, 3, LIGHT_GRAY)
    else:
        sid = opp["ships"][idx]
        if sid > 0 and opp["sunk"][sid - 1]:
            fill_rect(px, py, sz, sz, SUNK_BG)
            fill_circle(cx, cy, 4, RED)
            draw_circle(cx, cy, 4, YELLOW)
        else:
            fill_rect(px, py, sz, sz, HIT_BG)
            fill_circle(cx, cy, 4, ORANGE)
            fill_circle(cx, cy, 2, RED)

    if is_cursor:
        draw_rect(px, py, sz, sz, YELLOW, 2)


def _draw_own_cell(ui, r, c):
    """Redraw a single cell (r, c) on the Own Fleet grid."""
    game = ui["game"]
    p_state = game["players"][game["active_player"]]
    idx = rc_to_idx(r, c)
    sid = p_state["ships"][idx]
    shot = p_state["shots_received"][idx]

    px = OWN_X + c * BATTLE_CELL + 1
    py = OWN_Y + r * BATTLE_CELL + 1
    sz = BATTLE_CELL - 1
    cx = px + 5
    cy = py + 5

    if sid > 0:
        if p_state["sunk"][sid - 1]:
            fill_rect(px, py, sz, sz, SUNK_BG)
            fill_circle(cx, cy, 3, RED)
        else:
            fill_rect(px, py, sz, sz, SHIP_COLOR)
            fill_rect(px + 2, py + 2, sz - 4, sz - 4, SHIP_INNER)
            if shot == SHOT_HIT:
                fill_circle(cx, cy, 4, ORANGE)
                fill_circle(cx, cy, 2, RED)
    else:
        fill_rect(px, py, sz, sz, WATER_COLOR)
        if shot == SHOT_MISS:
            fill_circle(cx, cy, 2, LIGHT_GRAY)
        else:
            fill_rect(cx, cy, 2, 2, WATER_DOT)


def _draw_battle_aim_text(ui):
    """Redraw only the small AIM coordinate readout inside the right info panel."""
    x_in = INFO_X + 5
    y_aim = INFO_Y + 114
    fill_rect(x_in, y_aim, INFO_W - 10, 12, UI_PANEL_BG)
    draw_string(x_in, y_aim, "AIM:" + coord_label(ui["cursor_r"], ui["cursor_c"]), YELLOW, "small")


def _draw_battle_panel(ui):
    """Draw the right-hand fleet status panel for the battle screen."""
    game = ui["game"]
    me = game["players"][game["active_player"]]
    opp = game["players"][opponent_of(game["active_player"])]

    draw_box(INFO_X, INFO_Y, INFO_W, INFO_H, UI_PANEL_BG, GRAY, 1)
    x_in = INFO_X + 5
    draw_string(x_in, INFO_Y + 5, "ENEMY", CYAN, "small")
    draw_hline(INFO_X + 4, INFO_Y + 15, INFO_W - 8, DARK_GRAY)

    for i in range(NUM_SHIPS):
        ry = INFO_Y + 19 + i * 14
        is_sunk = opp["sunk"][i]
        col = RED if is_sunk else WHITE
        tag = "X" if is_sunk else str(SHIPS[i][1])
        draw_string(x_in, ry, SHIP_SHORT[i] + " [" + tag + "]", col, "small")

    draw_hline(INFO_X + 4, INFO_Y + 92, INFO_W - 8, DARK_GRAY)
    draw_string(
        x_in,
        INFO_Y + 97,
        "YOU:" + str(ships_remaining(me)) + "/" + str(NUM_SHIPS),
        GREEN,
        "small",
    )
    _draw_battle_aim_text(ui)
    draw_string(x_in, INFO_Y + 129, "SHOT:" + str(me["shots_total"]), LIGHT_GRAY, "small")


def _draw_feedback_bar(ui):
    """Draw the bottom battle feedback strip."""
    draw_box(FEEDBACK_X, FEEDBACK_Y, FEEDBACK_W, FEEDBACK_H, UI_PANEL_BG, DARK_GRAY, 1)
    msg = ui["notice"]
    col = ui["notice_color"]
    if not msg:
        last = ui["game"]["last_shot"]
        if last is not None and last["shooter"] != ui["game"]["active_player"]:
            pos = coord_label(last["r"], last["c"])
            opp_id = last["shooter"]
            if last["sunk"]:
                msg = "P" + str(opp_id) + " fired " + pos + ": SUNK your " + last["ship_name"] + "!"
                col = RED
            elif last["hit"]:
                msg = "P" + str(opp_id) + " fired " + pos + ": HIT!"
                col = ORANGE
            else:
                msg = "P" + str(opp_id) + " fired " + pos + ": MISS."
                col = LIGHT_GRAY
        else:
            msg = "Aim Target Radar & press OK/EXE to fire"
            col = LIGHT_GRAY
    draw_string(FEEDBACK_X + 6, FEEDBACK_Y + 6, msg[:59], col, "small")


def draw_battle_screen(ui):
    """Draw the full dual-grid battle screen once for the active player."""
    game = ui["game"]
    player = game["active_player"]

    clear_screen(BG_COLOR)
    draw_header("BATTLESHIPS", "P" + str(player) + " TURN")
    if ui["shot_pending_pass"]:
        draw_status_bar("OK/EXE:Pass Turn  BACK:Pause")
    else:
        draw_status_bar("D-Pad:Aim  OK/EXE:Fire  BACK:Pause")

    draw_string(TARGET_X, 21, "TARGET RADAR", YELLOW, "small")
    draw_string(OWN_X, 21, "OWN FLEET", CYAN, "small")

    _draw_axis_labels(TARGET_X, TARGET_Y, BATTLE_CELL)
    _draw_axis_labels(OWN_X, OWN_Y, BATTLE_CELL)
    draw_grid_lines(TARGET_X, TARGET_Y, GRID_SIZE, GRID_SIZE, BATTLE_CELL, BATTLE_CELL, GRID_LINE)
    draw_grid_lines(OWN_X, OWN_Y, GRID_SIZE, GRID_SIZE, BATTLE_CELL, BATTLE_CELL, GRID_LINE)

    show_cursor = not ui["shot_pending_pass"] and not game["game_over"]
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            _draw_target_cell(ui, r, c, show_cursor and r == ui["cursor_r"] and c == ui["cursor_c"])
            _draw_own_cell(ui, r, c)

    _draw_battle_panel(ui)
    _draw_feedback_bar(ui)
    show_screen()


def draw_privacy_screen(ui):
    """Draw an opaque full-screen privacy handoff screen hiding both players' fleets."""
    game = ui["game"]
    phase = game["phase"]
    player = game["active_player"]

    clear_screen(BG_COLOR)
    draw_header("BATTLESHIPS", "HANDOFF")
    draw_status_bar("OK:Reveal Screen  BACK:Pause")

    draw_box(34, 44, 316, 126, UI_PANEL_BG, CYAN, 2)
    draw_centered_text(58, "PASS TO PLAYER " + str(player), YELLOW, "large", 34, 316)
    draw_hline(48, 84, 288, DARK_GRAY)

    if phase == PHASE_PASS_P2_PLACE:
        subtitle = "Player 2: Place Your Fleet"
        detail = "Player 1 ships are hidden."
    elif phase == PHASE_PASS_P1_BATTLE:
        subtitle = "Fleets Ready! Begin Battle"
        detail = "Player 1 fires the opening salvo."
    else:
        subtitle = "Player " + str(player) + ": Your Turn to Fire"
        last = game["last_shot"]
        if last is not None:
            pos = coord_label(last["r"], last["c"])
            res_word = "SUNK!" if last["sunk"] else ("HIT!" if last["hit"] else "MISS")
            detail = "Last shot: P" + str(last["shooter"]) + " -> " + pos + " (" + res_word + ")"
        else:
            detail = "Keep opponent screen hidden!"

    draw_centered_text(96, subtitle, WHITE, "medium", 34, 316)
    draw_centered_text(118, detail, LIGHT_GRAY, "small", 34, 316)
    draw_centered_text(144, "Press OK when Player " + str(player) + " is ready", GREEN, "small", 34, 316)
    show_screen()


def draw_game_over_screen(ui):
    """Draw the battle screen and victory popup."""
    game = ui["game"]
    winner = game["winner"]
    w_state = game["players"][winner]
    shots = w_state["shots_total"]
    hits = w_state["hits_total"]
    acc = (hits * 100) // shots if shots > 0 else 0

    draw_battle_screen(ui)
    draw_popup(
        "PLAYER " + str(winner) + " WINS!",
        [
            "Enemy fleet annihilated!",
            "Shots: " + str(shots) + "  Hits: " + str(hits) + " (" + str(acc) + "%)",
            "",
            "OK: Play Again   BACK: Exit",
        ],
        border_color=YELLOW,
    )
    show_screen()


def draw_active_phase(ui):
    """Draw whichever phase screen is currently active."""
    phase = ui["game"]["phase"]
    if _is_placing_phase(phase):
        draw_placement_screen(ui)
    elif _is_privacy_phase(phase):
        draw_privacy_screen(ui)
    elif phase == PHASE_BATTLE:
        draw_battle_screen(ui)
    elif phase == PHASE_GAME_OVER:
        draw_game_over_screen(ui)


def move_cursor(ui, dr, dc):
    """Move cursor in placement or battle phase using incremental cell redraws."""
    phase = ui["game"]["phase"]
    if _is_privacy_phase(phase) or phase == PHASE_GAME_OVER:
        return False
    if phase == PHASE_BATTLE and ui["shot_pending_pass"]:
        return False

    old_r = ui["cursor_r"]
    old_c = ui["cursor_c"]
    new_r = old_r + dr
    new_c = old_c + dc
    if new_r < 0:
        new_r = 0
    elif new_r >= GRID_SIZE:
        new_r = GRID_SIZE - 1
    if new_c < 0:
        new_c = 0
    elif new_c >= GRID_SIZE:
        new_c = GRID_SIZE - 1

    if new_r == old_r and new_c == old_c:
        return False

    if _is_placing_phase(phase):
        old_cells, _, _ = _placement_preview_info(ui)
        ui["cursor_r"] = new_r
        ui["cursor_c"] = new_c
        ui["notice"] = ""
        new_cells, new_ok, _ = _placement_preview_info(ui)

        # Redraw only cells in old or new ship footprint
        seen = []
        for cell in old_cells:
            if cell not in seen:
                seen.append(cell)
        for cell in new_cells:
            if cell not in seen:
                seen.append(cell)
        for i in range(len(seen)):
            _draw_place_cell(ui, seen[i][0], seen[i][1], new_cells, new_ok)
        _draw_place_dynamic_panel(ui)
        show_screen()
        return True

    if phase == PHASE_BATTLE:
        ui["cursor_r"] = new_r
        ui["cursor_c"] = new_c
        ui["p_cursors"][ui["game"]["active_player"]] = (new_r, new_c)
        ui["notice"] = ""
        _draw_target_cell(ui, old_r, old_c, False)
        _draw_target_cell(ui, new_r, new_c, True)
        _draw_battle_aim_text(ui)
        show_screen()
        return True

    return False


def rotate_placement(ui):
    """Toggle horizontal/vertical ship orientation during placement (no clear_screen)."""
    if not _is_placing_phase(ui["game"]["phase"]):
        return False
    old_cells, _, _ = _placement_preview_info(ui)
    ui["horizontal"] = not ui["horizontal"]
    ui["notice"] = ""
    new_cells, new_ok, _ = _placement_preview_info(ui)

    seen = []
    for cell in old_cells:
        if cell not in seen:
            seen.append(cell)
    for cell in new_cells:
        if cell not in seen:
            seen.append(cell)
    for i in range(len(seen)):
        _draw_place_cell(ui, seen[i][0], seen[i][1], new_cells, new_ok)
    _draw_place_dynamic_panel(ui)
    show_screen()
    return True


def handle_undo(ui):
    """Undo the last placed ship during placement phase."""
    game = ui["game"]
    if not _is_placing_phase(game["phase"]):
        return False
    p_state = game["players"][game["active_player"]]
    if not undo_last_placement(p_state):
        ui["notice"] = "No ships to undo"
        ui["notice_color"] = LIGHT_GRAY
        _draw_place_dynamic_panel(ui)
        show_screen()
        return False

    ui["notice"] = "Removed last ship"
    ui["notice_color"] = CYAN
    preview_cells, preview_ok, _ = _placement_preview_info(ui)
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            _draw_place_cell(ui, r, c, preview_cells, preview_ok)
    _draw_place_checklist(ui)
    _draw_place_dynamic_panel(ui)
    show_screen()
    return True


def handle_confirm(ui):
    """Handle OK/EXE in the current phase. Returns action string."""
    game = ui["game"]
    phase = game["phase"]

    if _is_placing_phase(phase):
        ok, reason, fleet_complete = place_ship_for_active_player(
            game, ui["cursor_r"], ui["cursor_c"], ui["horizontal"]
        )
        if not ok:
            ui["notice"] = reason
            ui["notice_color"] = RED
            _draw_place_dynamic_panel(ui)
            show_screen()
            return "invalid_place"

        if fleet_complete:
            ui["cursor_r"] = 0
            ui["cursor_c"] = 0
            ui["horizontal"] = True
            ui["notice"] = ""
            draw_privacy_screen(ui)
            return "fleet_complete"

        ui["notice"] = "Placed! Next ship ready"
        ui["notice_color"] = GREEN
        preview_cells, preview_ok, _ = _placement_preview_info(ui)
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                _draw_place_cell(ui, r, c, preview_cells, preview_ok)
        _draw_place_checklist(ui)
        _draw_place_dynamic_panel(ui)
        show_screen()
        return "placed"

    if _is_privacy_phase(phase):
        confirm_privacy_handoff(game)
        new_phase = game["phase"]
        ui["notice"] = ""
        ui["shot_pending_pass"] = False
        if new_phase == PHASE_BATTLE:
            cr, cc = ui["p_cursors"][game["active_player"]]
            ui["cursor_r"] = cr
            ui["cursor_c"] = cc
            draw_battle_screen(ui)
        else:
            ui["cursor_r"] = 0
            ui["cursor_c"] = 0
            ui["horizontal"] = True
            draw_placement_screen(ui)
        return "handoff_confirmed"

    if phase == PHASE_BATTLE:
        if ui["shot_pending_pass"]:
            ui["shot_pending_pass"] = False
            ui["notice"] = ""
            advance_turn_after_shot(game)
            draw_privacy_screen(ui)
            return "pass_turn"

        r = ui["cursor_r"]
        c = ui["cursor_c"]
        res = fire_shot(game, r, c)
        if not res["valid"]:
            ui["notice"] = "Already shot " + coord_label(r, c) + "!"
            ui["notice_color"] = RED
            _draw_feedback_bar(ui)
            show_screen()
            return "already_shot"

        if res["victory"]:
            ui["notice"] = "SUNK " + res["ship_name"] + "! FLEET DESTROYED!"
            ui["notice_color"] = YELLOW
            draw_game_over_screen(ui)
            return "victory"

        opp = game["players"][opponent_of(game["active_player"])]
        if res["sunk"]:
            s_idx = res["ship_idx"]
            placement = opp["placements"][s_idx]
            if placement is not None:
                sr, sc, sh, slen = placement
                for i in range(slen):
                    rr = sr if sh else sr + i
                    cc = sc + i if sh else sc
                    _draw_target_cell(ui, rr, cc, False)
            else:
                _draw_target_cell(ui, r, c, False)
            _draw_battle_panel(ui)
            ui["notice"] = "SUNK " + res["ship_name"] + " at " + coord_label(r, c) + "! OK:Pass"
            ui["notice_color"] = RED
        elif res["hit"]:
            _draw_target_cell(ui, r, c, False)
            _draw_battle_panel(ui)
            ui["notice"] = "HIT at " + coord_label(r, c) + "! OK:Pass Turn"
            ui["notice_color"] = ORANGE
        else:
            _draw_target_cell(ui, r, c, False)
            _draw_battle_panel(ui)
            ui["notice"] = "MISS at " + coord_label(r, c) + ". OK:Pass Turn"
            ui["notice_color"] = CYAN

        ui["shot_pending_pass"] = True
        draw_status_bar("OK/EXE:Pass Turn  BACK:Pause")
        _draw_feedback_bar(ui)
        show_screen()
        return "shot_fired"

    if phase == PHASE_GAME_OVER:
        return "restart"

    return "noop"


def _run_pause_popup():
    """Show pause dialog. Returns 'resume', 'restart', or 'exit'."""
    draw_popup(
        "PAUSED",
        [
            "OK: Resume",
            "EXE: New Game",
            "BACK: Exit Game",
        ],
        border_color=CYAN,
    )
    show_screen()
    while True:
        k = wait_key()
        if k == KEY_EXE:
            return "restart"
        if is_confirm_key(k):
            return "resume"
        if is_back_key(k):
            return "exit"


def main():
    """Main entry point for 2-player pass-and-play Battleships."""
    ui = create_ui_state()
    draw_active_phase(ui)

    while True:
        k = wait_key()
        phase = ui["game"]["phase"]

        if phase == PHASE_GAME_OVER:
            if is_confirm_key(k):
                ui = create_ui_state()
                draw_active_phase(ui)
                continue
            if is_back_key(k):
                return

        if k == KEY_UP:
            move_cursor(ui, -1, 0)
        elif k == KEY_DOWN:
            move_cursor(ui, 1, 0)
        elif k == KEY_LEFT:
            move_cursor(ui, 0, -1)
        elif k == KEY_RIGHT:
            move_cursor(ui, 0, 1)
        elif k == KEY_SHIFT or (k == KEY_EXE and _is_placing_phase(phase)):
            rotate_placement(ui)
        elif k == KEY_OPTN or k == KEY_AC:
            handle_undo(ui)
        elif is_confirm_key(k):
            handle_confirm(ui)
        elif is_back_key(k):
            choice = _run_pause_popup()
            if choice == "exit":
                return
            if choice == "restart":
                ui = create_ui_state()
                draw_active_phase(ui)
            else:
                draw_active_phase(ui)


if __name__ == "__main__":
    main()
