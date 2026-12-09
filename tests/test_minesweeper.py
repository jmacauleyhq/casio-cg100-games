import ast
import os
import random
import subprocess
import sys
import unittest
from pathlib import Path

os.environ["CG100_HEADLESS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import display, input as inp
from games.minesweeper import main as ms


class TestMinesweeperLogic(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_create_game_flat_lists(self):
        g = ms.create_game()
        self.assertEqual(g["cols"], 16)
        self.assertEqual(g["rows"], 8)
        self.assertEqual(g["num_mines"], 20)
        self.assertEqual(len(g["mines"]), 128)
        self.assertEqual(len(g["counts"]), 128)
        self.assertEqual(len(g["states"]), 128)
        self.assertFalse(g["mines_placed"])
        self.assertEqual(g["flags"], 0)
        self.assertEqual(g["revealed_count"], 0)
        self.assertFalse(g["game_over"])
        self.assertFalse(g["won"])

    def test_first_click_safety_normal_and_dense(self):
        # Normal board: first click and all 8 neighbors must be mine-free
        for seed in range(10):
            g = ms.create_game(8, 8, 15)
            rng = random.Random(seed)
            changed = ms.reveal_cell(g, 3, 4, rng=rng)
            self.assertTrue(g["mines_placed"])
            self.assertFalse(g["game_over"])
            self.assertGreaterEqual(len(changed), 1)
            self.assertEqual(sum(g["mines"]), 15)
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    idx = (4 + dr) * 8 + (3 + dc)
                    self.assertEqual(g["mines"][idx], 0)

        # Very dense board (e.g. 4x4 with 12 mines: 16 - 9 = 7 < 12):
        # clicked cell itself must still be guaranteed safe.
        g_dense = ms.create_game(4, 4, 12)
        ms.reveal_cell(g_dense, 1, 1, rng=random.Random(42))
        self.assertEqual(g_dense["mines"][1 * 4 + 1], 0)
        self.assertEqual(sum(g_dense["mines"]), 12)

    def test_adjacent_mine_counting(self):
        # 3x3 board with mines everywhere except center (1, 1) -> count 8
        g = ms.create_game(3, 3, 8)
        for i in range(9):
            g["mines"][i] = 1
        g["mines"][4] = 0
        g["mines_placed"] = True
        ms.compute_counts(g)
        self.assertEqual(g["counts"][4], 8)

        # 4x3 board with known mines at (0,0) and (2,1)
        g2 = ms.create_game(4, 3, 2)
        g2["mines"][0 * 4 + 0] = 1
        g2["mines"][1 * 4 + 2] = 1
        g2["mines_placed"] = True
        ms.compute_counts(g2)
        # (1,0) sees both mines -> 2
        self.assertEqual(g2["counts"][0 * 4 + 1], 2)
        # (1,1) sees both mines -> 2
        self.assertEqual(g2["counts"][1 * 4 + 1], 2)
        # (3,2) sees (2,1) only -> 1
        self.assertEqual(g2["counts"][2 * 4 + 3], 1)
        # (0,2) sees none -> 0
        self.assertEqual(g2["counts"][2 * 4 + 0], 0)

    def test_iterative_flood_fill_and_flagged_barrier(self):
        # 5x5 board with a single mine at (4,4).
        # Flag cell (1,1) before revealing (0,0); flood-fill should reveal
        # all 24 safe cells except the flagged (1,1).
        g = ms.create_game(5, 5, 1)
        g["mines"][4 * 5 + 4] = 1
        g["mines_placed"] = True
        ms.compute_counts(g)

        self.assertTrue(ms.toggle_flag(g, 1, 1))
        changed = ms.reveal_cell(g, 0, 0)
        self.assertEqual(len(changed), 23)
        self.assertEqual(g["revealed_count"], 23)
        self.assertEqual(g["states"][1 * 5 + 1], ms.STATE_FLAGGED)
        self.assertEqual(g["states"][4 * 5 + 4], ms.STATE_HIDDEN)
        self.assertEqual(g["states"][3 * 5 + 3], ms.STATE_REVEALED)
        self.assertEqual(g["counts"][3 * 5 + 3], 1)
        self.assertFalse(g["game_over"])

    def test_flag_prevents_reveal_and_toggles(self):
        g = ms.create_game(4, 4, 1)
        g["mines"][3 * 4 + 3] = 1
        g["mines_placed"] = True
        ms.compute_counts(g)

        # Toggle flag on (3, 3)
        self.assertTrue(ms.toggle_flag(g, 3, 3))
        self.assertEqual(g["flags"], 1)
        self.assertEqual(g["states"][3 * 4 + 3], ms.STATE_FLAGGED)

        # Attempting to reveal flagged mine does nothing
        changed = ms.reveal_cell(g, 3, 3)
        self.assertEqual(changed, [])
        self.assertFalse(g["game_over"])

        # Unflag and reveal safe cell (0,0) -> still cannot flag revealed cell
        self.assertTrue(ms.toggle_flag(g, 3, 3))
        self.assertEqual(g["flags"], 0)
        ms.reveal_cell(g, 0, 0)
        self.assertFalse(ms.toggle_flag(g, 0, 0))

    def test_win_condition(self):
        g = ms.create_game(3, 3, 1)
        self.assertFalse(ms.check_win(g))
        g["mines"][2 * 3 + 2] = 1
        g["mines_placed"] = True
        ms.compute_counts(g)

        # Flood fill from (0,0) reveals all 8 safe cells -> immediate win
        ms.reveal_cell(g, 0, 0)
        self.assertTrue(ms.check_win(g))
        self.assertTrue(g["won"])
        self.assertTrue(g["game_over"])

    def test_mine_hit_loss_reveals_all_mines(self):
        g = ms.create_game(4, 4, 3)
        mine_indices = [0, 5, 15]
        for idx in mine_indices:
            g["mines"][idx] = 1
        g["mines_placed"] = True
        ms.compute_counts(g)

        changed = ms.reveal_cell(g, 1, 1)  # index 5 is a mine
        self.assertTrue(g["game_over"])
        self.assertFalse(g["won"])
        self.assertFalse(ms.check_win(g))
        self.assertEqual(g["hit_idx"], 5)
        self.assertEqual(len(changed), 3)
        for idx in mine_indices:
            self.assertEqual(g["states"][idx], ms.STATE_REVEALED)


class TestMinesweeperHeadlessLoop(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_headless_main_smoke_and_pause_menu(self):
        # Move right, reveal safe cell, move left, flag via EXE, unflag via SHIFT,
        # open pause popup (BACK), toggle flag via popup EXE, open pause popup again, exit (BACK x2).
        inp.inject_keys([
            inp.KEY_RIGHT,
            inp.KEY_OK,
            inp.KEY_LEFT,
            inp.KEY_EXE,
            inp.KEY_SHIFT,
            inp.KEY_BACK,
            inp.KEY_EXE,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ])
        ms.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_bundle_validates_minesweeper(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "bundle.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        bundle_path = ROOT / "dist" / "games" / "content" / "minesweeper.py"
        self.assertTrue(bundle_path.exists())
        ast.parse(bundle_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
