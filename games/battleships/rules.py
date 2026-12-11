# games/battleships/rules.py — Pure Battleships rules & state (2-player pass-and-play, no AI)

GRID_SIZE = 10
NUM_CELLS = GRID_SIZE * GRID_SIZE

PLAYER_1 = 1
PLAYER_2 = 2

SHIPS = (
    ("Carrier", 5),
    ("Battleship", 4),
    ("Cruiser", 3),
    ("Submarine", 3),
    ("Destroyer", 2),
)
SHIP_SHORT = ("CAR", "BAT", "CRU", "SUB", "DES")
NUM_SHIPS = len(SHIPS)

SHOT_NONE = 0
SHOT_MISS = 1
SHOT_HIT = 2

PHASE_PLACE_P1 = "place_p1"
PHASE_PASS_P2_PLACE = "pass_p2_place"
PHASE_PLACE_P2 = "place_p2"
PHASE_PASS_P1_BATTLE = "pass_p1_battle"
PHASE_BATTLE = "battle"
PHASE_PASS_NEXT_TURN = "pass_next_turn"
PHASE_GAME_OVER = "game_over"

COL_LABELS = "ABCDEFGHIJ"


def rc_to_idx(r, c):
    """Convert (row, col) to flat 0..99 index."""
    return r * GRID_SIZE + c


def idx_to_rc(idx):
    """Convert flat 0..99 index to (row, col)."""
    return idx // GRID_SIZE, idx % GRID_SIZE


def coord_label(r, c):
    """Return classic coordinate label like 'A1' or 'J10'."""
    if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE:
        return COL_LABELS[c] + str(r + 1)
    return "--"


def opponent_of(player):
    """Return the opposing player ID (1 <-> 2)."""
    return PLAYER_2 if player == PLAYER_1 else PLAYER_1


def create_player_state():
    """Create fresh fleet & incoming-shot state for one player."""
    return {
        "ships": [0] * NUM_CELLS,
        "shots_received": [SHOT_NONE] * NUM_CELLS,
        "placements": [None] * NUM_SHIPS,
        "hits_taken": [0] * NUM_SHIPS,
        "sunk": [False] * NUM_SHIPS,
        "placed_count": 0,
        "shots_total": 0,
        "hits_total": 0,
    }


def create_game():
    """Create a fresh 2-player pass-and-play Battleships game state."""
    return {
        "phase": PHASE_PLACE_P1,
        "active_player": PLAYER_1,
        "players": {
            PLAYER_1: create_player_state(),
            PLAYER_2: create_player_state(),
        },
        "last_shot": None,
        "game_over": False,
        "winner": 0,
    }


def get_ship_cells(r, c, length, horizontal):
    """Return list of (row, col) cells if fully within bounds, else None."""
    if r < 0 or c < 0 or r >= GRID_SIZE or c >= GRID_SIZE or length <= 0:
        return None
    cells = []
    for i in range(length):
        rr = r if horizontal else r + i
        cc = c + i if horizontal else c
        if rr < 0 or rr >= GRID_SIZE or cc < 0 or cc >= GRID_SIZE:
            return None
        cells.append((rr, cc))
    return cells


def get_ship_preview_cells(r, c, length, horizontal):
    """Return (in_bounds_cells, all_in_bounds) for rendering ship preview."""
    cells = []
    all_ok = True
    for i in range(length):
        rr = r if horizontal else r + i
        cc = c + i if horizontal else c
        if 0 <= rr < GRID_SIZE and 0 <= cc < GRID_SIZE:
            cells.append((rr, cc))
        else:
            all_ok = False
    return cells, all_ok


def validate_placement(player_state, ship_idx, r, c, horizontal):
    """Validate ship placement. Returns (ok, reason, cells)."""
    if ship_idx < 0 or ship_idx >= NUM_SHIPS:
        return False, "Invalid ship", []
    if player_state["placements"][ship_idx] is not None:
        return False, "Already placed", []
    length = SHIPS[ship_idx][1]
    cells = get_ship_cells(r, c, length, horizontal)
    if cells is None:
        return False, "Out of bounds!", []
    ships_grid = player_state["ships"]
    for i in range(len(cells)):
        rr, cc = cells[i]
        if ships_grid[rc_to_idx(rr, cc)] != 0:
            return False, "Ship overlaps!", cells
    return True, "", cells


def place_ship(player_state, ship_idx, r, c, horizontal):
    """Place ship_idx on player_state if valid. Returns True on success."""
    ok, _, cells = validate_placement(player_state, ship_idx, r, c, horizontal)
    if not ok:
        return False
    ship_id = ship_idx + 1
    ships_grid = player_state["ships"]
    for i in range(len(cells)):
        rr, cc = cells[i]
        ships_grid[rc_to_idx(rr, cc)] = ship_id
    player_state["placements"][ship_idx] = (r, c, bool(horizontal), SHIPS[ship_idx][1])
    player_state["placed_count"] += 1
    return True


def undo_last_placement(player_state):
    """Remove the most recently placed ship. Returns True if a ship was removed."""
    count = player_state["placed_count"]
    if count <= 0:
        return False
    ship_idx = count - 1
    placement = player_state["placements"][ship_idx]
    if placement is not None:
        r, c, horizontal, length = placement
        cells = get_ship_cells(r, c, length, horizontal)
        if cells is not None:
            ships_grid = player_state["ships"]
            for i in range(len(cells)):
                rr, cc = cells[i]
                ships_grid[rc_to_idx(rr, cc)] = 0
    player_state["placements"][ship_idx] = None
    player_state["placed_count"] = ship_idx
    return True


def place_ship_for_active_player(game, r, c, horizontal):
    """Place the next ship for the active player and advance phase when fleet complete.

    Returns (ok, reason, fleet_complete).
    """
    phase = game["phase"]
    if phase != PHASE_PLACE_P1 and phase != PHASE_PLACE_P2:
        return False, "Not placing phase", False
    player = game["active_player"]
    p_state = game["players"][player]
    ship_idx = p_state["placed_count"]
    ok, reason, _ = validate_placement(p_state, ship_idx, r, c, horizontal)
    if not ok:
        return False, reason, False
    place_ship(p_state, ship_idx, r, c, horizontal)
    fleet_complete = p_state["placed_count"] >= NUM_SHIPS
    if fleet_complete:
        if phase == PHASE_PLACE_P1:
            game["phase"] = PHASE_PASS_P2_PLACE
            game["active_player"] = PLAYER_2
        else:
            game["phase"] = PHASE_PASS_P1_BATTLE
            game["active_player"] = PLAYER_1
    return True, "", fleet_complete


def confirm_privacy_handoff(game):
    """Advance from a privacy handoff screen to the waiting player's active phase."""
    phase = game["phase"]
    if phase == PHASE_PASS_P2_PLACE:
        game["phase"] = PHASE_PLACE_P2
        game["active_player"] = PLAYER_2
        return True
    if phase == PHASE_PASS_P1_BATTLE:
        game["phase"] = PHASE_BATTLE
        game["active_player"] = PLAYER_1
        return True
    if phase == PHASE_PASS_NEXT_TURN:
        game["phase"] = PHASE_BATTLE
        return True
    return False


def ships_remaining(player_state):
    """Return number of unsunk ships remaining in player_state."""
    rem = 0
    sunk = player_state["sunk"]
    for i in range(NUM_SHIPS):
        if not sunk[i]:
            rem += 1
    return rem


def all_ships_sunk(player_state):
    """Return True if all 5 ships in player_state have been sunk."""
    return ships_remaining(player_state) == 0


def fire_shot(game, r, c):
    """Fire a salvo from the active player at opponent (r, c).

    Returns a dict describing validity, hit/miss/sunk, and victory.
    """
    if game["phase"] != PHASE_BATTLE or game["game_over"]:
        return {"valid": False, "reason": "not_battle", "r": r, "c": c}
    if r < 0 or r >= GRID_SIZE or c < 0 or c >= GRID_SIZE:
        return {"valid": False, "reason": "out_of_bounds", "r": r, "c": c}

    shooter = game["active_player"]
    target = opponent_of(shooter)
    p_state = game["players"][shooter]
    t_state = game["players"][target]

    idx = rc_to_idx(r, c)
    if t_state["shots_received"][idx] != SHOT_NONE:
        return {"valid": False, "reason": "already_shot", "r": r, "c": c}

    p_state["shots_total"] += 1
    ship_id = t_state["ships"][idx]
    if ship_id == 0:
        t_state["shots_received"][idx] = SHOT_MISS
        res = {
            "valid": True,
            "hit": False,
            "sunk": False,
            "ship_name": "",
            "ship_idx": -1,
            "victory": False,
            "r": r,
            "c": c,
            "shooter": shooter,
        }
    else:
        t_state["shots_received"][idx] = SHOT_HIT
        p_state["hits_total"] += 1
        s_idx = ship_id - 1
        t_state["hits_taken"][s_idx] += 1
        sunk_now = t_state["hits_taken"][s_idx] >= SHIPS[s_idx][1]
        if sunk_now:
            t_state["sunk"][s_idx] = True
        victory = all_ships_sunk(t_state)
        if victory:
            game["game_over"] = True
            game["winner"] = shooter
            game["phase"] = PHASE_GAME_OVER
        res = {
            "valid": True,
            "hit": True,
            "sunk": sunk_now,
            "ship_name": SHIPS[s_idx][0],
            "ship_idx": s_idx,
            "victory": victory,
            "r": r,
            "c": c,
            "shooter": shooter,
        }

    game["last_shot"] = res
    return res


def advance_turn_after_shot(game):
    """Switch active player and enter privacy handoff screen after shot feedback."""
    if game["game_over"] or game["phase"] != PHASE_BATTLE:
        return False
    game["active_player"] = opponent_of(game["active_player"])
    game["phase"] = PHASE_PASS_NEXT_TURN
    return True
