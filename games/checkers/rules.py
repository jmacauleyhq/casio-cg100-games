# games/checkers/rules.py — Standard 8x8 Checkers rules (2-player pass-and-play)

BOARD_SIZE = 8
NUM_SQUARES = 64

EMPTY = 0
P1_MAN = 1
P1_KING = 2
P2_MAN = 3
P2_KING = 4

PLAYER_1 = 1
PLAYER_2 = 2


def rc_to_idx(r, c):
    """Convert (row, col) in 0..7 to flat board index 0..63."""
    return r * BOARD_SIZE + c


def idx_to_rc(idx):
    """Convert flat board index 0..63 to (row, col)."""
    return idx // BOARD_SIZE, idx % BOARD_SIZE


def is_dark_square(r, c):
    """Return True if (r, c) is a playable dark square."""
    return (r + c) % 2 == 1


def piece_owner(piece):
    """Return PLAYER_1, PLAYER_2, or 0 for an empty square."""
    if piece == P1_MAN or piece == P1_KING:
        return PLAYER_1
    if piece == P2_MAN or piece == P2_KING:
        return PLAYER_2
    return 0


def is_king(piece):
    """Return True if the piece value represents a king."""
    return piece == P1_KING or piece == P2_KING


def opponent_of(player):
    """Return the opposing player ID."""
    return PLAYER_2 if player == PLAYER_1 else PLAYER_1


def create_board():
    """Return a fresh 64-element flat board with standard 12 vs 12 setup."""
    board = [EMPTY] * NUM_SQUARES
    for r in range(3):
        for c in range(BOARD_SIZE):
            if (r + c) % 2 == 1:
                board[r * BOARD_SIZE + c] = P2_MAN
    for r in range(5, BOARD_SIZE):
        for c in range(BOARD_SIZE):
            if (r + c) % 2 == 1:
                board[r * BOARD_SIZE + c] = P1_MAN
    return board


def count_pieces(board):
    """Return (p1_count, p2_count) across the board."""
    p1 = 0
    p2 = 0
    for p in board:
        if p == P1_MAN or p == P1_KING:
            p1 += 1
        elif p == P2_MAN or p == P2_KING:
            p2 += 1
    return p1, p2


def create_game():
    """Create a fresh 2-player Checkers game state."""
    return {
        "board": create_board(),
        "turn": PLAYER_1,
        "must_jump_from": -1,
        "game_over": False,
        "winner": 0,
        "p1_count": 12,
        "p2_count": 12,
        "move_count": 0,
    }


def _row_dirs(piece):
    """Return legal row step directions for a piece."""
    if piece == P1_MAN:
        return (-1,)
    if piece == P2_MAN:
        return (1,)
    if piece == P1_KING or piece == P2_KING:
        return (-1, 1)
    return ()


def get_piece_jumps(board, idx):
    """Return list of jump moves (from_idx, to_idx, cap_idx) for piece at idx."""
    piece = board[idx]
    owner = piece_owner(piece)
    if owner == 0:
        return []
    opp = opponent_of(owner)
    r = idx // BOARD_SIZE
    c = idx % BOARD_SIZE
    jumps = []
    for dr in _row_dirs(piece):
        mr = r + dr
        tr = r + dr * 2
        if tr < 0 or tr >= BOARD_SIZE:
            continue
        for dc in (-1, 1):
            mc = c + dc
            tc = c + dc * 2
            if tc < 0 or tc >= BOARD_SIZE:
                continue
            cap_idx = mr * BOARD_SIZE + mc
            to_idx = tr * BOARD_SIZE + tc
            if piece_owner(board[cap_idx]) == opp and board[to_idx] == EMPTY:
                jumps.append((idx, to_idx, cap_idx))
    return jumps


def get_piece_steps(board, idx):
    """Return list of non-capture diagonal steps (from_idx, to_idx, -1)."""
    piece = board[idx]
    if piece == EMPTY:
        return []
    r = idx // BOARD_SIZE
    c = idx % BOARD_SIZE
    steps = []
    for dr in _row_dirs(piece):
        tr = r + dr
        if tr < 0 or tr >= BOARD_SIZE:
            continue
        for dc in (-1, 1):
            tc = c + dc
            if tc < 0 or tc >= BOARD_SIZE:
                continue
            to_idx = tr * BOARD_SIZE + tc
            if board[to_idx] == EMPTY:
                steps.append((idx, to_idx, -1))
    return steps


def has_any_jump(board, player):
    """Return True if any piece belonging to player has a jump capture."""
    for idx in range(NUM_SQUARES):
        if piece_owner(board[idx]) == player and get_piece_jumps(board, idx):
            return True
    return False


def get_legal_moves(board, player, must_jump_from=-1):
    """Return all legal moves (from_idx, to_idx, cap_idx) enforcing forced jumps."""
    if must_jump_from >= 0:
        if piece_owner(board[must_jump_from]) != player:
            return []
        return get_piece_jumps(board, must_jump_from)

    jumps = []
    for idx in range(NUM_SQUARES):
        if piece_owner(board[idx]) == player:
            jumps.extend(get_piece_jumps(board, idx))
    if jumps:
        return jumps

    steps = []
    for idx in range(NUM_SQUARES):
        if piece_owner(board[idx]) == player:
            steps.extend(get_piece_steps(board, idx))
    return steps


def get_legal_moves_for_piece(board, player, idx, must_jump_from=-1):
    """Return legal moves for a specific square under forced-jump & chain rules."""
    if idx < 0 or idx >= NUM_SQUARES or piece_owner(board[idx]) != player:
        return []
    if must_jump_from >= 0:
        if idx != must_jump_from:
            return []
        return get_piece_jumps(board, idx)
    if has_any_jump(board, player):
        return get_piece_jumps(board, idx)
    return get_piece_steps(board, idx)


def check_winner(game):
    """Update and return winner (PLAYER_1/PLAYER_2) if current turn player has lost."""
    board = game["board"]
    p1_count, p2_count = count_pieces(board)
    game["p1_count"] = p1_count
    game["p2_count"] = p2_count

    turn = game["turn"]
    turn_count = p1_count if turn == PLAYER_1 else p2_count
    if turn_count == 0 or not get_legal_moves(board, turn, game["must_jump_from"]):
        winner = opponent_of(turn)
        game["game_over"] = True
        game["winner"] = winner
        return winner

    game["game_over"] = False
    game["winner"] = 0
    return 0


def apply_move(game, from_idx, to_idx):
    """Execute move (from_idx -> to_idx) if legal; return move summary or None."""
    if game["game_over"]:
        return None

    board = game["board"]
    turn = game["turn"]
    legal = get_legal_moves(board, turn, game["must_jump_from"])
    chosen = None
    for mv in legal:
        if mv[0] == from_idx and mv[1] == to_idx:
            chosen = mv
            break
    if chosen is None:
        return None

    cap_idx = chosen[2]
    piece = board[from_idx]
    board[from_idx] = EMPTY
    board[to_idx] = piece
    if cap_idx >= 0:
        board[cap_idx] = EMPTY

    to_row = to_idx // BOARD_SIZE
    crowned = False
    if piece == P1_MAN and to_row == 0:
        board[to_idx] = P1_KING
        crowned = True
    elif piece == P2_MAN and to_row == BOARD_SIZE - 1:
        board[to_idx] = P2_KING
        crowned = True

    p1_count, p2_count = count_pieces(board)
    game["p1_count"] = p1_count
    game["p2_count"] = p2_count

    # Multi-jump chain continues only if a jump landed without crowning and has another jump.
    if cap_idx >= 0 and not crowned and get_piece_jumps(board, to_idx):
        game["must_jump_from"] = to_idx
        chain = True
    else:
        game["must_jump_from"] = -1
        chain = False
        game["move_count"] += 1
        game["turn"] = opponent_of(turn)
        check_winner(game)

    return {
        "from": from_idx,
        "to": to_idx,
        "captured": cap_idx,
        "crowned": crowned,
        "chain": chain,
        "game_over": game["game_over"],
        "winner": game["winner"],
    }
