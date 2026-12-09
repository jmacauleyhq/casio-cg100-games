# games/chess/rules.py — Complete 2-player Chess rules for Casio fx-CG100 MicroPython
# Flat 64-element board representation, zero external imports, strictly no AI.

EMPTY = 0

P_PAWN = 1
P_KNIGHT = 2
P_BISHOP = 3
P_ROOK = 4
P_QUEEN = 5
P_KING = 6

WP = 1
WN = 2
WB = 3
WR = 4
WQ = 5
WK = 6

BP = -1
BN = -2
BB = -3
BR = -4
BQ = -5
BK = -6

SIDE_WHITE = 1
SIDE_BLACK = -1

CASTLE_WK = 1
CASTLE_WQ = 2
CASTLE_BK = 4
CASTLE_BQ = 8
CASTLE_ALL = 15

STATUS_PLAYING = 0
STATUS_CHECK = 1
STATUS_CHECKMATE = 2
STATUS_STALEMATE = 3
STATUS_DRAW_50 = 4
STATUS_DRAW_MATERIAL = 5

PROMO_TYPES = (P_QUEEN, P_ROOK, P_BISHOP, P_KNIGHT)
PIECE_CHARS = {
    P_PAWN: "P",
    P_KNIGHT: "N",
    P_BISHOP: "B",
    P_ROOK: "R",
    P_QUEEN: "Q",
    P_KING: "K",
}

_KNIGHT_DELTAS = (
    (-2, -1), (-2, 1),
    (-1, -2), (-1, 2),
    (1, -2), (1, 2),
    (2, -1), (2, 1),
)
_ORTHO_DELTAS = ((-1, 0), (1, 0), (0, -1), (0, 1))
_DIAG_DELTAS = ((-1, -1), (-1, 1), (1, -1), (1, 1))
_KING_DELTAS = _ORTHO_DELTAS + _DIAG_DELTAS

_INITIAL_BOARD = (
    BR, BN, BB, BQ, BK, BB, BN, BR,
    BP, BP, BP, BP, BP, BP, BP, BP,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    WP, WP, WP, WP, WP, WP, WP, WP,
    WR, WN, WB, WQ, WK, WB, WN, WR,
)


def rc_to_idx(row, col):
    """Convert (row, col) with row 0=rank 8, col 0=file a into 0..63 index."""
    return row * 8 + col


def idx_to_rc(idx):
    """Convert 0..63 index into (row, col)."""
    return idx // 8, idx % 8


def sq_to_idx(sq):
    """Convert algebraic coordinate like 'e2' to 0..63 index."""
    if not isinstance(sq, str) or len(sq) != 2:
        raise ValueError("Invalid square: " + str(sq))
    col = ord(sq[0]) - 97  # 'a' -> 0
    rank = ord(sq[1]) - 48  # '1' -> 1
    if col < 0 or col > 7 or rank < 1 or rank > 8:
        raise ValueError("Invalid square: " + str(sq))
    return (8 - rank) * 8 + col


def idx_to_sq(idx):
    """Convert 0..63 index to algebraic coordinate like 'e2'."""
    if idx < 0 or idx >= 64:
        raise ValueError("Invalid square index: " + str(idx))
    return chr(97 + (idx % 8)) + str(8 - (idx // 8))


def piece_side(piece):
    """Return SIDE_WHITE (1), SIDE_BLACK (-1), or 0 for empty."""
    if piece > 0:
        return SIDE_WHITE
    if piece < 0:
        return SIDE_BLACK
    return 0


def piece_type(piece):
    """Return positive piece type (1..6) or 0 for empty."""
    return piece if piece >= 0 else -piece


def piece_char(piece):
    """Return uppercase piece letter ('P','N','B','R','Q','K') or ''."""
    t = piece if piece >= 0 else -piece
    return PIECE_CHARS.get(t, "")


def create_game():
    """Create and return a fresh standard chess game state."""
    return {
        "board": list(_INITIAL_BOARD),
        "turn": SIDE_WHITE,
        "castling": CASTLE_ALL,
        "ep_idx": -1,
        "halfmove": 0,
        "fullmove": 1,
        "captured_w": [],
        "captured_b": [],
        "last_move": None,
        "last_move_str": "",
        "status": STATUS_PLAYING,
        "winner": 0,
    }


def find_king(board, side):
    """Return index 0..63 of side's king, or -1 if not found."""
    king_val = side * P_KING
    for i in range(64):
        if board[i] == king_val:
            return i
    return -1


def is_square_attacked(board, sq_idx, by_side):
    """Return True if sq_idx is attacked by any piece belonging to by_side."""
    r = sq_idx // 8
    c = sq_idx % 8

    # Pawns: White pawns attack from r+1, Black pawns attack from r-1
    pawn_val = by_side * P_PAWN
    pr = r + 1 if by_side == SIDE_WHITE else r - 1
    if 0 <= pr < 8:
        row_base = pr * 8
        if c > 0 and board[row_base + c - 1] == pawn_val:
            return True
        if c < 7 and board[row_base + c + 1] == pawn_val:
            return True

    # Knights
    knight_val = by_side * P_KNIGHT
    for dr, dc in _KNIGHT_DELTAS:
        nr = r + dr
        nc = c + dc
        if 0 <= nr < 8 and 0 <= nc < 8:
            if board[nr * 8 + nc] == knight_val:
                return True

    # King
    king_val = by_side * P_KING
    for dr, dc in _KING_DELTAS:
        nr = r + dr
        nc = c + dc
        if 0 <= nr < 8 and 0 <= nc < 8:
            if board[nr * 8 + nc] == king_val:
                return True

    # Orthogonal rays: Rook or Queen
    rook_val = by_side * P_ROOK
    queen_val = by_side * P_QUEEN
    for dr, dc in _ORTHO_DELTAS:
        nr = r + dr
        nc = c + dc
        while 0 <= nr < 8 and 0 <= nc < 8:
            p = board[nr * 8 + nc]
            if p != 0:
                if p == rook_val or p == queen_val:
                    return True
                break
            nr += dr
            nc += dc

    # Diagonal rays: Bishop or Queen
    bishop_val = by_side * P_BISHOP
    for dr, dc in _DIAG_DELTAS:
        nr = r + dr
        nc = c + dc
        while 0 <= nr < 8 and 0 <= nc < 8:
            p = board[nr * 8 + nc]
            if p != 0:
                if p == bishop_val or p == queen_val:
                    return True
                break
            nr += dr
            nc += dc

    return False


def is_in_check(state, side=None):
    """Return True if side (defaults to active turn) has its king in check."""
    s = state["turn"] if side is None else side
    board = state["board"]
    k_idx = find_king(board, s)
    if k_idx < 0:
        return False
    return is_square_attacked(board, k_idx, -s)


def _append_pawn_moves(board, f, side, ep_idx, out):
    r = f // 8
    c = f % 8
    dr = -1 if side == SIDE_WHITE else 1
    start_row = 6 if side == SIDE_WHITE else 1
    promo_row = 0 if side == SIDE_WHITE else 7
    nr = r + dr
    if nr < 0 or nr >= 8:
        return

    # Single push
    t = nr * 8 + c
    if board[t] == 0:
        if nr == promo_row:
            for pt in PROMO_TYPES:
                out.append((f, t, pt))
        else:
            out.append((f, t, 0))
            if r == start_row:
                t2 = (r + 2 * dr) * 8 + c
                if board[t2] == 0:
                    out.append((f, t2, 0))

    # Diagonal captures & en passant
    enemy_pawn = -side * P_PAWN
    for dc in (-1, 1):
        nc = c + dc
        if 0 <= nc < 8:
            t = nr * 8 + nc
            target = board[t]
            if target != 0 and (target * side) < 0:
                if nr == promo_row:
                    for pt in PROMO_TYPES:
                        out.append((f, t, pt))
                else:
                    out.append((f, t, 0))
            elif t == ep_idx and target == 0:
                if board[r * 8 + nc] == enemy_pawn:
                    out.append((f, t, 0))


def _append_slider_moves(board, f, side, deltas, out):
    r = f // 8
    c = f % 8
    for dr, dc in deltas:
        nr = r + dr
        nc = c + dc
        while 0 <= nr < 8 and 0 <= nc < 8:
            t = nr * 8 + nc
            target = board[t]
            if target == 0:
                out.append((f, t, 0))
            else:
                if (target * side) < 0:
                    out.append((f, t, 0))
                break
            nr += dr
            nc += dc


def _gen_pseudo_moves_from(board, f, side, castling, ep_idx, out):
    p = board[f]
    if p == 0 or (p * side) <= 0:
        return
    pt = p if p > 0 else -p
    if pt == P_PAWN:
        _append_pawn_moves(board, f, side, ep_idx, out)
    elif pt == P_KNIGHT:
        r = f // 8
        c = f % 8
        for dr, dc in _KNIGHT_DELTAS:
            nr = r + dr
            nc = c + dc
            if 0 <= nr < 8 and 0 <= nc < 8:
                t = nr * 8 + nc
                target = board[t]
                if target == 0 or (target * side) < 0:
                    out.append((f, t, 0))
    elif pt == P_BISHOP:
        _append_slider_moves(board, f, side, _DIAG_DELTAS, out)
    elif pt == P_ROOK:
        _append_slider_moves(board, f, side, _ORTHO_DELTAS, out)
    elif pt == P_QUEEN:
        _append_slider_moves(board, f, side, _KING_DELTAS, out)
    elif pt == P_KING:
        r = f // 8
        c = f % 8
        for dr, dc in _KING_DELTAS:
            nr = r + dr
            nc = c + dc
            if 0 <= nr < 8 and 0 <= nc < 8:
                t = nr * 8 + nc
                target = board[t]
                if target == 0 or (target * side) < 0:
                    out.append((f, t, 0))
        # Castling (must not be in check, pass through check, or land in check)
        enemy = -side
        if side == SIDE_WHITE and f == 60:
            if (castling & CASTLE_WK) and board[61] == 0 and board[62] == 0 and board[63] == WR:
                if (
                    not is_square_attacked(board, 60, enemy)
                    and not is_square_attacked(board, 61, enemy)
                    and not is_square_attacked(board, 62, enemy)
                ):
                    out.append((60, 62, 0))
            if (
                (castling & CASTLE_WQ)
                and board[59] == 0
                and board[58] == 0
                and board[57] == 0
                and board[56] == WR
            ):
                if (
                    not is_square_attacked(board, 60, enemy)
                    and not is_square_attacked(board, 59, enemy)
                    and not is_square_attacked(board, 58, enemy)
                ):
                    out.append((60, 58, 0))
        elif side == SIDE_BLACK and f == 4:
            if (castling & CASTLE_BK) and board[5] == 0 and board[6] == 0 and board[7] == BR:
                if (
                    not is_square_attacked(board, 4, enemy)
                    and not is_square_attacked(board, 5, enemy)
                    and not is_square_attacked(board, 6, enemy)
                ):
                    out.append((4, 6, 0))
            if (
                (castling & CASTLE_BQ)
                and board[3] == 0
                and board[2] == 0
                and board[1] == 0
                and board[0] == BR
            ):
                if (
                    not is_square_attacked(board, 4, enemy)
                    and not is_square_attacked(board, 3, enemy)
                    and not is_square_attacked(board, 2, enemy)
                ):
                    out.append((4, 2, 0))


def _is_legal_after_move(board, side, f, t, promo, ep_idx):
    moving = board[f]
    captured = board[t]
    pt = moving if moving > 0 else -moving

    ep_cap_idx = -1
    ep_cap_val = 0
    if pt == P_PAWN and t == ep_idx and captured == 0 and (f % 8) != (t % 8):
        ep_cap_idx = (f // 8) * 8 + (t % 8)
        ep_cap_val = board[ep_cap_idx]
        board[ep_cap_idx] = 0

    board[t] = (side * promo) if promo else moving
    board[f] = 0

    k_idx = find_king(board, side)
    legal = True
    if k_idx >= 0:
        legal = not is_square_attacked(board, k_idx, -side)

    board[f] = moving
    board[t] = captured
    if ep_cap_idx >= 0:
        board[ep_cap_idx] = ep_cap_val
    return legal


def get_legal_moves_for_square(state, from_idx):
    """Return list of legal (from_idx, to_idx, promo) tuples starting from from_idx."""
    if from_idx < 0 or from_idx >= 64:
        return []
    board = state["board"]
    side = state["turn"]
    p = board[from_idx]
    if p == 0 or (p * side) <= 0:
        return []
    pseudo = []
    _gen_pseudo_moves_from(board, from_idx, side, state["castling"], state["ep_idx"], pseudo)
    ep_idx = state["ep_idx"]
    legal = []
    for f, t, promo in pseudo:
        if _is_legal_after_move(board, side, f, t, promo, ep_idx):
            legal.append((f, t, promo))
    return legal


def get_legal_destinations(state, from_idx):
    """Return list of unique destination square indices reachable from from_idx."""
    moves = get_legal_moves_for_square(state, from_idx)
    dests = []
    for _, t, _ in moves:
        if t not in dests:
            dests.append(t)
    return dests


def get_legal_moves(state):
    """Return list of all legal (from_idx, to_idx, promo) tuples for the active side."""
    board = state["board"]
    side = state["turn"]
    castling = state["castling"]
    ep_idx = state["ep_idx"]
    pseudo = []
    for i in range(64):
        p = board[i]
        if p != 0 and (p * side) > 0:
            _gen_pseudo_moves_from(board, i, side, castling, ep_idx, pseudo)
    legal = []
    for f, t, promo in pseudo:
        if _is_legal_after_move(board, side, f, t, promo, ep_idx):
            legal.append((f, t, promo))
    return legal


def has_any_legal_move(state):
    """Return True if the active side has at least one legal move."""
    board = state["board"]
    side = state["turn"]
    castling = state["castling"]
    ep_idx = state["ep_idx"]
    pseudo = []
    for i in range(64):
        p = board[i]
        if p != 0 and (p * side) > 0:
            del pseudo[:]
            _gen_pseudo_moves_from(board, i, side, castling, ep_idx, pseudo)
            for f, t, promo in pseudo:
                if _is_legal_after_move(board, side, f, t, promo, ep_idx):
                    return True
    return False


def is_checkmate(state):
    """Return True if the active side is in check and has no legal moves."""
    return is_in_check(state) and not has_any_legal_move(state)


def is_stalemate(state):
    """Return True if the active side is not in check and has no legal moves."""
    return (not is_in_check(state)) and not has_any_legal_move(state)


def is_insufficient_material(state):
    """Return True for K vs K, K+B vs K, K+N vs K, and same-color K+B vs K+B."""
    board = state["board"]
    w_minors = []
    b_minors = []
    for i in range(64):
        p = board[i]
        if p == 0:
            continue
        pt = p if p > 0 else -p
        if pt == P_KING:
            continue
        if pt == P_PAWN or pt == P_ROOK or pt == P_QUEEN:
            return False
        if p > 0:
            w_minors.append((pt, i))
        else:
            b_minors.append((pt, i))
    total = len(w_minors) + len(b_minors)
    if total <= 1:
        return True
    if len(w_minors) == 1 and len(b_minors) == 1:
        if w_minors[0][0] == P_BISHOP and b_minors[0][0] == P_BISHOP:
            w_sq = w_minors[0][1]
            b_sq = b_minors[0][1]
            w_col = ((w_sq // 8) + (w_sq % 8)) & 1
            b_col = ((b_sq // 8) + (b_sq % 8)) & 1
            return w_col == b_col
    return False


def is_fifty_move_draw(state):
    """Return True if 50 full moves (100 halfmoves) have elapsed without pawn push or capture."""
    return state["halfmove"] >= 100


def is_game_over(state):
    """Return True if the game has ended by checkmate, stalemate, or draw."""
    return state["status"] >= STATUS_CHECKMATE


def refresh_status(state):
    """Recompute state['status'] and state['winner'] from current board and clocks."""
    in_chk = is_in_check(state)
    any_move = has_any_legal_move(state)
    if not any_move:
        if in_chk:
            state["status"] = STATUS_CHECKMATE
            state["winner"] = -state["turn"]
        else:
            state["status"] = STATUS_STALEMATE
            state["winner"] = 0
    elif is_insufficient_material(state):
        state["status"] = STATUS_DRAW_MATERIAL
        state["winner"] = 0
    elif is_fifty_move_draw(state):
        state["status"] = STATUS_DRAW_50
        state["winner"] = 0
    elif in_chk:
        state["status"] = STATUS_CHECK
        state["winner"] = 0
    else:
        state["status"] = STATUS_PLAYING
        state["winner"] = 0
    return state["status"]


def is_promotion_move(state, from_idx, to_idx):
    """Return True if moving piece at from_idx to to_idx is a legal pawn promotion."""
    board = state["board"]
    if from_idx < 0 or from_idx >= 64 or to_idx < 0 or to_idx >= 64:
        return False
    p = board[from_idx]
    if (p if p > 0 else -p) != P_PAWN:
        return False
    to_row = to_idx // 8
    side = state["turn"]
    if (side == SIDE_WHITE and to_row != 0) or (side == SIDE_BLACK and to_row != 7):
        return False
    for f, t, promo in get_legal_moves_for_square(state, from_idx):
        if t == to_idx and promo != 0:
            return True
    return False


def make_move(state, from_sq, to_sq, promo=0):
    """Validate and execute a move. Supports 0..63 indices or algebraic strings like 'e2'.
    Defaults pawn promotion to Queen when promo == 0. Returns True on success, False if illegal.
    """
    from_idx = sq_to_idx(from_sq) if isinstance(from_sq, str) else from_sq
    to_idx = sq_to_idx(to_sq) if isinstance(to_sq, str) else to_sq
    if from_idx < 0 or from_idx >= 64 or to_idx < 0 or to_idx >= 64:
        return False

    board = state["board"]
    side = state["turn"]
    moving = board[from_idx]
    if moving == 0 or (moving * side) <= 0:
        return False

    pt = moving if moving > 0 else -moving
    to_row = to_idx // 8
    if pt == P_PAWN and ((side == SIDE_WHITE and to_row == 0) or (side == SIDE_BLACK and to_row == 7)):
        if promo == 0:
            promo = P_QUEEN
    else:
        promo = 0

    legal_moves = get_legal_moves_for_square(state, from_idx)
    if (from_idx, to_idx, promo) not in legal_moves:
        return False

    captured = board[to_idx]
    ep_capture = (pt == P_PAWN and to_idx == state["ep_idx"] and captured == 0 and (from_idx % 8) != (to_idx % 8))
    if ep_capture:
        ep_cap_idx = (from_idx // 8) * 8 + (to_idx % 8)
        captured = board[ep_cap_idx]
        board[ep_cap_idx] = 0

    if captured != 0:
        if captured > 0:
            state["captured_w"].append(captured)
        else:
            state["captured_b"].append(captured)

    # Execute piece move (and promotion if applicable)
    board[to_idx] = (side * promo) if promo else moving
    board[from_idx] = 0

    # Castling rook displacement
    castle_notation = ""
    if pt == P_KING and abs(to_idx - from_idx) == 2:
        if to_idx == 62:
            board[61] = board[63]
            board[63] = 0
            castle_notation = "O-O"
        elif to_idx == 58:
            board[59] = board[56]
            board[56] = 0
            castle_notation = "O-O-O"
        elif to_idx == 6:
            board[5] = board[7]
            board[7] = 0
            castle_notation = "O-O"
        elif to_idx == 2:
            board[3] = board[0]
            board[0] = 0
            castle_notation = "O-O-O"

    # Update castling rights when king moves or corner rook square is vacated/captured
    castling = state["castling"]
    if moving == WK:
        castling &= ~(CASTLE_WK | CASTLE_WQ)
    elif moving == BK:
        castling &= ~(CASTLE_BK | CASTLE_BQ)
    if from_idx == 63 or to_idx == 63:
        castling &= ~CASTLE_WK
    if from_idx == 56 or to_idx == 56:
        castling &= ~CASTLE_WQ
    if from_idx == 7 or to_idx == 7:
        castling &= ~CASTLE_BK
    if from_idx == 0 or to_idx == 0:
        castling &= ~CASTLE_BQ
    state["castling"] = castling

    # Update en passant target square (cleared after the very next ply)
    from_row = from_idx // 8
    if pt == P_PAWN and abs(to_row - from_row) == 2:
        state["ep_idx"] = (from_idx + to_idx) // 2
    else:
        state["ep_idx"] = -1

    # Update halfmove & fullmove clocks
    if pt == P_PAWN or captured != 0:
        state["halfmove"] = 0
    else:
        state["halfmove"] += 1

    if side == SIDE_BLACK:
        state["fullmove"] += 1

    state["turn"] = -side
    state["last_move"] = (from_idx, to_idx, promo)

    status = refresh_status(state)
    if castle_notation:
        move_str = castle_notation
    else:
        move_str = idx_to_sq(from_idx) + "-" + idx_to_sq(to_idx)
        if promo:
            move_str += "=" + PIECE_CHARS[promo]
    if status == STATUS_CHECKMATE:
        move_str += "#"
    elif status == STATUS_CHECK:
        move_str += "+"
    state["last_move_str"] = move_str
    return True
