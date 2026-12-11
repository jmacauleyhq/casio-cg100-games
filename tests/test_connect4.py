import ast
import os
import sys
import unittest
from pathlib import Path

os.environ["CG100_HEADLESS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import display, input as inp
from games.connect4 import main as c4


def _fill_pattern_draw_board():
    """Return a valid 7x6 full Connect 4 board with no 4-in-a-row."""
    # Pattern per column of 6 rows (top->bottom):
    # Cols 0,1,4,5 use A/B alternating pairs; Cols 2,3,6 invert to prevent 4-in-a-row.
    p1 = c4.PLAYER_1
    p2 = c4.PLAYER_2
    rows = [
        [p1, p1, p2, p2, p1, p1, p2],
        [p2, p2, p1, p1, p2, p2, p1],
        [p1, p1, p2, p2, p1, p1, p2],
        [p2, p2, p1, p1, p2, p2, p1],
        [p1, p1, p2, p2, p1, p1, p2],
        [p2, p2, p1, p1, p2, p2, p1],
    ]
    # Note: col 2/3 have p2,p1,p2,p1,p2,p1 vertically (max 1) and pairs horizontally (max 2).
    # Wait: check diagonals! Let's verify explicitly using find_any_win in test too.
    flat = []
    for r in range(c4.ROWS):
        for col in range(c4.COLS):
            flat.append(rows[r][col])
    return flat


class TestConnect4Logic(unittest.TestCase):
    def test_initial_state(self):
        g = c4.create_game()
        self.assertEqual(len(g["board"]), 42)
        self.assertTrue(all(cell == c4.EMPTY for cell in g["board"]))
        self.assertEqual(g["turn"], c4.PLAYER_1)
        self.assertEqual(g["cursor_col"], 3)
        self.assertEqual(g["move_count"], 0)
        self.assertFalse(g["game_over"])
        self.assertEqual(g["winner"], 0)
        self.assertFalse(g["is_draw"])
        self.assertEqual(g["win_line"], [])
        self.assertEqual(g["scores"], {"p1": 0, "p2": 0, "draws": 0})

    def test_gravity_stacking_and_turn_alternation(self):
        g = c4.create_game()
        expected_rows = [5, 4, 3, 2, 1, 0]
        expected_players = [
            c4.PLAYER_1,
            c4.PLAYER_2,
            c4.PLAYER_1,
            c4.PLAYER_2,
            c4.PLAYER_1,
            c4.PLAYER_2,
        ]
        for idx in range(6):
            self.assertTrue(c4.can_drop(g["board"], 2))
            self.assertEqual(c4.get_drop_row(g["board"], 2), expected_rows[idx])
            res = c4.drop_disc(g, 2)
            self.assertIsNotNone(res)
            self.assertEqual(res["row"], expected_rows[idx])
            self.assertEqual(res["col"], 2)
            self.assertEqual(res["player"], expected_players[idx])
            self.assertEqual(
                g["board"][c4.rc_to_idx(expected_rows[idx], 2)],
                expected_players[idx],
            )
            if idx < 5:
                next_p = c4.PLAYER_2 if expected_players[idx] == c4.PLAYER_1 else c4.PLAYER_1
                self.assertEqual(g["turn"], next_p)

        # Column 2 is now full
        self.assertFalse(c4.can_drop(g["board"], 2))
        self.assertEqual(c4.get_drop_row(g["board"], 2), -1)

    def test_full_column_and_invalid_column_rejection(self):
        g = c4.create_game()
        for _ in range(c4.ROWS):
            self.assertIsNotNone(c4.drop_disc(g, 0))
        turn_before = g["turn"]
        moves_before = g["move_count"]

        self.assertIsNone(c4.drop_disc(g, 0))
        self.assertIsNone(c4.drop_disc(g, -1))
        self.assertIsNone(c4.drop_disc(g, c4.COLS))
        self.assertEqual(g["turn"], turn_before)
        self.assertEqual(g["move_count"], moves_before)

    def test_horizontal_win_detection(self):
        g = c4.create_game()
        # P1 plays cols 0,1,2,3 on bottom row; P2 plays cols 0,1,2 on row 4
        for col in range(3):
            res1 = c4.drop_disc(g, col)
            self.assertEqual(res1["winner"], 0)
            res2 = c4.drop_disc(g, col)
            self.assertEqual(res2["winner"], 0)

        win_res = c4.drop_disc(g, 3)
        self.assertIsNotNone(win_res)
        self.assertTrue(g["game_over"])
        self.assertEqual(g["winner"], c4.PLAYER_1)
        self.assertFalse(g["is_draw"])
        self.assertEqual(
            set(g["win_line"]),
            {(5, 0), (5, 1), (5, 2), (5, 3)},
        )
        self.assertEqual(g["scores"]["p1"], 1)
        self.assertEqual(g["scores"]["p2"], 0)
        # Cannot drop after game_over
        self.assertIsNone(c4.drop_disc(g, 4))

    def test_vertical_win_detection(self):
        g = c4.create_game()
        # P1 stacks col 4; P2 stacks col 5 -> P1 wins vertically on 4th disc
        for i in range(3):
            c4.drop_disc(g, 4)
            c4.drop_disc(g, 5)
        res = c4.drop_disc(g, 4)
        self.assertTrue(g["game_over"])
        self.assertEqual(g["winner"], c4.PLAYER_1)
        self.assertEqual(set(res["win_line"]), {(5, 4), (4, 4), (3, 4), (2, 4)})

    def test_diagonal_down_right_win_p2(self):
        # Construct P2 diagonal at (2,1), (3,2), (4,3), (5,4)
        g = c4.create_game()
        # Col 4: P2 at (5,4)
        c4.drop_disc(g, 5)  # P1 (5,5)
        c4.drop_disc(g, 4)  # P2 (5,4)
        # Col 3: P1 at (5,3), P2 at (4,3)
        c4.drop_disc(g, 3)  # P1 (5,3)
        c4.drop_disc(g, 3)  # P2 (4,3)
        # Col 2: P1, P1, P2 at (3,2)
        c4.drop_disc(g, 2)  # P1 (5,2)
        c4.drop_disc(g, 6)  # P2 (5,6)
        c4.drop_disc(g, 2)  # P1 (4,2)
        c4.drop_disc(g, 2)  # P2 (3,2)
        # Col 1: P1, P1, P1, P2 at (2,1)
        c4.drop_disc(g, 1)  # P1 (5,1)
        c4.drop_disc(g, 6)  # P2 (4,6)
        c4.drop_disc(g, 1)  # P1 (4,1)
        c4.drop_disc(g, 6)  # P2 (3,6)
        c4.drop_disc(g, 1)  # P1 (3,1)
        res = c4.drop_disc(g, 1)  # P2 (2,1) -> wins!

        self.assertIsNotNone(res)
        self.assertTrue(g["game_over"])
        self.assertEqual(g["winner"], c4.PLAYER_2)
        self.assertEqual(
            set(g["win_line"]),
            {(2, 1), (3, 2), (4, 3), (5, 4)},
        )
        self.assertEqual(g["scores"]["p2"], 1)

    def test_diagonal_down_left_win_p1(self):
        # Construct P1 diagonal at (5,1), (4,2), (3,3), (2,4)
        g = c4.create_game()
        c4.drop_disc(g, 1)  # P1 (5,1)
        c4.drop_disc(g, 2)  # P2 (5,2)
        c4.drop_disc(g, 2)  # P1 (4,2)
        c4.drop_disc(g, 3)  # P2 (5,3)
        c4.drop_disc(g, 0)  # P1 (5,0)
        c4.drop_disc(g, 3)  # P2 (4,3)
        c4.drop_disc(g, 3)  # P1 (3,3)
        c4.drop_disc(g, 4)  # P2 (5,4)
        c4.drop_disc(g, 4)  # P1 (4,4)
        c4.drop_disc(g, 4)  # P2 (3,4)
        res = c4.drop_disc(g, 4)  # P1 (2,4) -> wins!

        self.assertIsNotNone(res)
        self.assertTrue(g["game_over"])
        self.assertEqual(g["winner"], c4.PLAYER_1)
        self.assertEqual(
            set(g["win_line"]),
            {(5, 1), (4, 2), (3, 3), (2, 4)},
        )

    def test_draw_detection_and_score_tracking(self):
        board = _fill_pattern_draw_board()
        winner, line = c4.find_any_win(board)
        self.assertEqual(winner, 0)
        self.assertEqual(line, [])

        # Leave top-right slot (0, 6) empty, set turn to matching P2 to verify draw trigger
        board[c4.rc_to_idx(0, 6)] = c4.EMPTY
        g = c4.create_game()
        g["board"] = list(board)
        g["turn"] = c4.PLAYER_2
        g["move_count"] = c4.CELL_COUNT - 1

        res = c4.drop_disc(g, 6)
        self.assertIsNotNone(res)
        self.assertEqual(res["row"], 0)
        self.assertTrue(g["game_over"])
        self.assertTrue(g["is_draw"])
        self.assertEqual(g["winner"], 0)
        self.assertEqual(g["win_line"], [])
        self.assertEqual(g["scores"], {"p1": 0, "p2": 0, "draws": 1})

        # Rematch alternates starter and preserves scores
        c4.reset_round(g, alternate_starter=True)
        self.assertFalse(g["game_over"])
        self.assertFalse(g["is_draw"])
        self.assertEqual(g["turn"], c4.PLAYER_2)
        self.assertEqual(g["scores"], {"p1": 0, "p2": 0, "draws": 1})
        self.assertTrue(all(cell == c4.EMPTY for cell in g["board"]))

    def test_selector_wrap_around(self):
        g = c4.create_game()
        self.assertEqual(g["cursor_col"], 3)
        for expected in (2, 1, 0, 6, 5):
            _, new_c = c4.move_selector(g, -1)
            self.assertEqual(new_c, expected)
        _, new_c = c4.move_selector(g, 1)
        self.assertEqual(new_c, 6)
        _, new_c = c4.move_selector(g, 1)
        self.assertEqual(new_c, 0)


class TestConnect4HeadlessUI(unittest.TestCase):
    def test_headless_smoke_win_rematch_pause_restart_exit_and_no_flicker(self):
        # Play sequence:
        # 1. P1 drops col 3 (center), P2 moves RIGHT to col 4 and drops (3 pairs)
        # 2. P1 moves LEFT to col 3 and drops 4th disc -> P1 vertical win!
        # 3. Press OK for rematch (P2 starts round 2)
        # 4. P2 moves LEFT to col 2 and drops a disc
        # 5. Press BACK -> Pause popup -> OK (resume)
        # 6. Press BACK -> Pause popup -> EXE (restart round)
        # 7. Press BACK -> Pause popup -> BACK (exit)
        keys = [
            inp.KEY_OK,     # P1 (5,3)
            inp.KEY_RIGHT,
            inp.KEY_OK,     # P2 (5,4)
            inp.KEY_LEFT,
            inp.KEY_OK,     # P1 (4,3)
            inp.KEY_RIGHT,
            inp.KEY_OK,     # P2 (4,4)
            inp.KEY_LEFT,
            inp.KEY_OK,     # P1 (3,3)
            inp.KEY_RIGHT,
            inp.KEY_OK,     # P2 (3,4)
            inp.KEY_LEFT,
            inp.KEY_OK,     # P1 (2,3) -> WIN!
            inp.KEY_OK,     # Rematch!
            inp.KEY_LEFT,
            inp.KEY_OK,     # P2 drops in col 2
            inp.KEY_BACK,   # Pause
            inp.KEY_OK,     # Resume
            inp.KEY_BACK,   # Pause
            inp.KEY_EXE,    # Restart round
            inp.KEY_BACK,   # Pause
            inp.KEY_BACK,   # Exit
        ]
        inp.clear_key_queue()
        inp.inject_keys(keys)
        display.reset_draw_ops()

        clear_calls = []
        orig_clear = c4.clear_screen

        def tracked_clear(color=None):
            clear_calls.append(color)
            orig_clear(color)

        c4.clear_screen = tracked_clear
        try:
            c4.main()
        finally:
            c4.clear_screen = orig_clear

        self.assertGreater(display.get_draw_ops(), 0)
        # clear_screen called ONLY once at startup; never per-frame, on rematch, or on resume/restart.
        self.assertEqual(len(clear_calls), 1)

    def test_headless_full_column_and_exe_drop_does_not_crash(self):
        # Fill col 3 (6 drops alternating P1/P2 -> no win!), then press EXE on full col 3, then BACK->BACK exit
        keys = [
            inp.KEY_OK,
            inp.KEY_OK,
            inp.KEY_OK,
            inp.KEY_OK,
            inp.KEY_OK,
            inp.KEY_OK,
            inp.KEY_EXE,   # col 3 is full -> triggers "Column full!" notice
            inp.KEY_RIGHT, # move off full col
            inp.KEY_EXE,   # drop in col 4 via EXE
            inp.KEY_BACK,
            inp.KEY_BACK,
        ]
        inp.clear_key_queue()
        inp.inject_keys(keys)
        display.reset_draw_ops()
        c4.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_source_constraints_ast_and_micropython_safety(self):
        from tools.bundle import validate_game_sources, UNSUPPORTED_CASIO_BUILTINS

        game_dir = ROOT / "games" / "connect4"
        validate_game_sources(game_dir)
        py_files = [p for p in sorted(game_dir.glob("*.py")) if p.name != "__init__.py"]
        self.assertTrue(py_files)
        for py_file in py_files:
            src = py_file.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(
                        node.func.id,
                        UNSUPPORTED_CASIO_BUILTINS,
                        f"{py_file}:{node.lineno}: unsupported builtin {node.func.id}",
                    )


if __name__ == "__main__":
    unittest.main()
