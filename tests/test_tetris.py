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
from games.tetris import main as tetris_main


class TestTetrisLogic(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_all_seven_pieces_and_distinct_colors(self):
        self.assertEqual(len(tetris_main.PIECES), 7)
        self.assertEqual(set(tetris_main.PIECES), {"I", "O", "T", "S", "Z", "J", "L"})
        colors = [tetris_main.PIECE_COLORS[tetris_main.PIECE_IDS[p]] for p in tetris_main.PIECES]
        self.assertEqual(len(set(colors)), 7)

        for kind in tetris_main.PIECES:
            for rot in range(4):
                cells = tetris_main.get_cells(kind, rot, 0, 0)
                self.assertEqual(len(cells), 4)
                self.assertEqual(len(set(cells)), 4)

    def test_seven_bag_randomizer(self):
        state = tetris_main.new_state(seed=42)
        seen = [state["piece"], state["next_piece"]]
        for _ in range(12):
            seen.append(tetris_main.next_from_bag(state))
        self.assertEqual(set(seen[:7]), set(tetris_main.PIECES))
        self.assertEqual(set(seen[7:14]), set(tetris_main.PIECES))

    def test_wall_floor_and_stack_collisions(self):
        state = tetris_main.new_state(seed=1)
        state["piece"] = "O"
        state["rot"] = 0
        state["x"] = 0
        state["y"] = 0
        # Left wall collision
        self.assertFalse(tetris_main.move_piece(state, -1, 0))
        self.assertEqual(state["x"], 0)

        # Right wall collision
        state["x"] = tetris_main.BOARD_W - 2
        self.assertFalse(tetris_main.move_piece(state, 1, 0))
        self.assertEqual(state["x"], tetris_main.BOARD_W - 2)

        # Floor collision
        state["y"] = tetris_main.BOARD_H - 2
        self.assertFalse(tetris_main.move_piece(state, 0, 1))
        self.assertEqual(state["y"], tetris_main.BOARD_H - 2)

        # Stack collision
        state["x"] = 4
        state["y"] = 5
        state["board"][7][4] = 1
        self.assertFalse(tetris_main.move_piece(state, 0, 1))
        self.assertFalse(tetris_main.can_place(state["board"], "O", 0, 4, 6))

    def test_rotation_and_wall_kicks(self):
        # I-piece vertical at left wall (col 0) rotates to horizontal with positive wall kick
        state = tetris_main.new_state(seed=2)
        state["piece"] = "I"
        state["rot"] = 3  # cells at dx=1 -> col 0 when x=-1
        state["x"] = -1
        state["y"] = 5
        self.assertTrue(tetris_main.can_place(state["board"], "I", 3, -1, 5))
        self.assertTrue(tetris_main.rotate_piece(state, 1))
        self.assertEqual(state["rot"], 0)
        self.assertGreaterEqual(state["x"], 0)
        self.assertTrue(tetris_main.can_place(state["board"], "I", state["rot"], state["x"], state["y"]))

        # T-piece at right wall kicks left on rotation
        state["piece"] = "T"
        state["rot"] = 3  # cells at x+0, x+1 -> cols 8,9 when x=8
        state["x"] = 8
        state["y"] = 5
        self.assertTrue(tetris_main.can_place(state["board"], "T", 3, 8, 5))
        self.assertTrue(tetris_main.rotate_piece(state, 1))
        self.assertEqual(state["rot"], 0)
        self.assertEqual(state["x"], 7)

        # Blocked rotation returns False and leaves state unchanged
        state["board"][5][6] = 2
        state["board"][6][6] = 2
        state["board"][7][6] = 2
        state["board"][5][9] = 2
        state["board"][6][9] = 2
        state["board"][7][9] = 2
        state["piece"] = "I"
        state["rot"] = 1
        state["x"] = 6  # col 8
        state["y"] = 5
        self.assertFalse(tetris_main.rotate_piece(state, 1))
        self.assertEqual(state["rot"], 1)
        self.assertEqual(state["x"], 6)

    def test_soft_and_hard_drop_scoring(self):
        state = tetris_main.new_state(seed=3)
        state["piece"] = "O"
        state["rot"] = 0
        state["x"] = 4
        state["y"] = 0
        self.assertTrue(tetris_main.soft_drop(state))
        self.assertEqual(state["y"], 1)
        self.assertEqual(state["score"], 1)

        dropped = tetris_main.hard_drop(state)
        self.assertEqual(dropped, 17)
        self.assertEqual(state["y"], 18)
        self.assertEqual(state["score"], 1 + 34)

    def test_single_and_multi_line_clears_and_leveling(self):
        # Single line clear at level 1 -> +100
        state = tetris_main.new_state(seed=4)
        for c in range(6):
            state["board"][19][c] = 1
        state["board"][18][0] = 5  # should shift down to row 19
        state["piece"] = "I"
        state["rot"] = 0
        state["x"] = 6
        state["y"] = 19
        cleared = tetris_main.lock_and_clear(state)
        self.assertEqual(cleared, 1)
        self.assertEqual(state["score"], 100)
        self.assertEqual(state["lines"], 1)
        self.assertEqual(state["level"], 1)
        self.assertEqual(state["board"][19][0], 5)
        self.assertEqual(state["board"][18][0], 0)

        # 4-line Tetris clear at level 2 -> +800 * 2 = 1600
        state = tetris_main.new_state(seed=5)
        state["lines"] = 9
        state["level"] = 1
        for r in range(16, 20):
            for c in range(tetris_main.BOARD_W):
                if c != 9:
                    state["board"][r][c] = 2
        state["piece"] = "I"
        state["rot"] = 1  # col x+2 -> col 9 when x=7
        state["x"] = 7
        state["y"] = 16
        cleared = tetris_main.lock_and_clear(state)
        self.assertEqual(cleared, 4)
        self.assertEqual(state["lines"], 13)
        self.assertEqual(state["level"], 2)
        # 9 -> 13 lines crosses level 1->2; score uses pre-clear level (1 * 800)
        self.assertEqual(state["score"], 800)
        for r in range(16, 20):
            self.assertEqual(state["board"][r], [0] * tetris_main.BOARD_W)

        # Level 2 line clear uses level 2 multiplier (300 * 2 = 600)
        for r in (18, 19):
            for c in range(8):
                state["board"][r][c] = 3
        state["piece"] = "O"
        state["rot"] = 0
        state["x"] = 8
        state["y"] = 18
        cleared2 = tetris_main.lock_and_clear(state)
        self.assertEqual(cleared2, 2)
        self.assertEqual(state["score"], 800 + 600)

    def test_gravity_scaling(self):
        g1 = tetris_main.gravity_interval_ms(1)
        g2 = tetris_main.gravity_interval_ms(2)
        g10 = tetris_main.gravity_interval_ms(10)
        g20 = tetris_main.gravity_interval_ms(20)
        self.assertGreater(g1, g2)
        self.assertGreater(g2, g10)
        self.assertEqual(g20, 100)

    def test_game_over_detection(self):
        state = tetris_main.new_state(seed=6)
        # Fill top rows so next spawned piece collides immediately
        for c in range(tetris_main.BOARD_W):
            state["board"][0][c] = 1
            state["board"][1][c] = 1
        state["board"][0][0] = 0
        state["board"][1][0] = 0
        state["piece"] = "O"
        state["rot"] = 0
        state["x"] = 4
        state["y"] = 10
        tetris_main.lock_and_clear(state)
        self.assertTrue(state["game_over"])

    def test_headless_main_smoke_and_no_per_frame_clear(self):
        clear_calls = []
        orig_clear = tetris_main.clear_screen

        def spy_clear(color=None):
            clear_calls.append(color)
            return orig_clear(color)

        tetris_main.clear_screen = spy_clear
        try:
            inp.inject_keys([
                inp.KEY_LEFT,
                inp.KEY_RIGHT,
                inp.KEY_UP,
                inp.KEY_OK,
                inp.KEY_DOWN,
                inp.KEY_EXE,
                inp.KEY_BACK,
            ])
            tetris_main.main()
        finally:
            tetris_main.clear_screen = orig_clear

        self.assertEqual(len(clear_calls), 1)
        self.assertGreater(display.get_draw_ops(), 50)

    def test_headless_main_game_over_retry_and_exit(self):
        # Spam hard drops until game over, then OK to retry, then BACK to exit
        keys = [inp.KEY_EXE] * 45 + [inp.KEY_OK, inp.KEY_BACK]
        inp.inject_keys(keys)
        tetris_main.main()
        self.assertGreater(display.get_draw_ops(), 100)

    def test_bundled_tetris_valid_python(self):
        bundle_path = ROOT / "dist" / "games" / "content" / "tetris.py"
        if bundle_path.exists():
            src = bundle_path.read_text(encoding="utf-8")
            ast.parse(src, filename=str(bundle_path))


if __name__ == "__main__":
    unittest.main()
