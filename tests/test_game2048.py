import ast
import os
import random
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ["CG100_HEADLESS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import display, input as inp
from games.game2048 import main as g2048


class TestGame2048Logic(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_new_board_initial_state(self):
        rng = random.Random(42)
        board = g2048.new_board(rng=rng)
        self.assertEqual(len(board), 16)
        non_zero = [v for v in board if v != 0]
        self.assertEqual(len(non_zero), 2)
        for v in non_zero:
            self.assertIn(v, (2, 4))

    def test_spawn_tile_distribution_and_full_board(self):
        rng = random.Random(12345)
        counts = {2: 0, 4: 0}
        for _ in range(500):
            board = [0] * 16
            ok = g2048.spawn_tile(board, rng=rng)
            self.assertTrue(ok)
            placed = [v for v in board if v != 0]
            self.assertEqual(len(placed), 1)
            counts[placed[0]] += 1
        # Expect roughly 90% 2s and 10% 4s
        self.assertGreater(counts[2], 400)
        self.assertGreater(counts[4], 20)
        self.assertLess(counts[4], 100)

        full = [2] * 16
        self.assertFalse(g2048.spawn_tile(full, rng=rng))
        self.assertEqual(full, [2] * 16)

    def test_slide_all_four_directions(self):
        # Test LEFT
        board_left = [
            2, 2, 0, 4,
            0, 4, 4, 0,
            2, 0, 2, 2,
            0, 0, 0, 8,
        ]
        res, pts, moved = g2048.slide_board(board_left, "left")
        self.assertTrue(moved)
        self.assertEqual(pts, 4 + 8 + 4)
        self.assertEqual(res, [
            4, 4, 0, 0,
            8, 0, 0, 0,
            4, 2, 0, 0,
            8, 0, 0, 0,
        ])
        # Input board must not be mutated
        self.assertEqual(board_left[0], 2)

        # Test RIGHT via KEY_RIGHT
        res_r, pts_r, moved_r = g2048.slide_board(board_left, inp.KEY_RIGHT)
        self.assertTrue(moved_r)
        self.assertEqual(pts_r, 4 + 8 + 4)
        self.assertEqual(res_r, [
            0, 0, 4, 4,
            0, 0, 0, 8,
            0, 0, 2, 4,
            0, 0, 0, 8,
        ])

        # Test UP via KEY_UP
        board_vert = [
            2, 0, 4, 8,
            2, 4, 0, 8,
            4, 4, 4, 0,
            0, 0, 4, 16,
        ]
        res_u, pts_u, moved_u = g2048.slide_board(board_vert, inp.KEY_UP)
        self.assertTrue(moved_u)
        self.assertEqual(pts_u, 4 + 8 + 8 + 16)
        self.assertEqual(res_u, [
            4, 8, 8, 16,
            4, 0, 4, 16,
            0, 0, 0, 0,
            0, 0, 0, 0,
        ])

        # Test DOWN via "down"
        res_d, pts_d, moved_d = g2048.slide_board(board_vert, "down")
        self.assertTrue(moved_d)
        self.assertEqual(pts_d, 4 + 8 + 8 + 16)
        self.assertEqual(res_d, [
            0, 0, 0, 0,
            0, 0, 0, 0,
            4, 0, 4, 16,
            4, 8, 8, 16,
        ])

    def test_slide_board_moves_tracking_and_merges(self):
        board = [
            2, 0, 2, 4,
            0, 0, 0, 8,
            0, 0, 0, 0,
            0, 0, 0, 0,
        ]
        out, pts, moved, moves, merged = g2048.slide_board_moves(board, "left")
        self.assertTrue(moved)
        self.assertEqual(pts, 4)
        self.assertEqual(out[:8], [4, 4, 0, 0, 8, 0, 0, 0])
        self.assertIn((2, 0, 2), moves)
        self.assertIn((3, 1, 4), moves)
        self.assertIn((7, 4, 8), moves)
        self.assertEqual(merged, [0])

        board_v = [
            0, 0, 0, 0,
            0, 0, 0, 0,
            4, 0, 0, 0,
            4, 0, 0, 0,
        ]
        out_v, pts_v, moved_v, moves_v, merged_v = g2048.slide_board_moves(board_v, "up")
        self.assertTrue(moved_v)
        self.assertEqual(pts_v, 8)
        self.assertEqual(out_v[0], 8)
        self.assertIn((8, 0, 4), moves_v)
        self.assertIn((12, 0, 4), moves_v)
        self.assertEqual(merged_v, [0])

    def test_double_merge_prevention(self):
        # [2, 2, 2, 2] -> [4, 4, 0, 0] (not [8, 0, 0, 0])
        board = [
            2, 2, 2, 2,
            2, 2, 4, 0,
            0, 4, 2, 2,
            4, 2, 2, 0,
        ]
        res, pts, moved = g2048.slide_board(board, "left")
        self.assertTrue(moved)
        self.assertEqual(pts, 8 + 4 + 4 + 4)
        self.assertEqual(res, [
            4, 4, 0, 0,
            4, 4, 0, 0,
            4, 4, 0, 0,
            4, 4, 0, 0,
        ])

        # Sliding [0, 2, 2, 4] right -> [0, 0, 4, 4] (not [0, 0, 0, 8])
        board_r = [0, 2, 2, 4] + [0] * 12
        res_r, pts_r, moved_r = g2048.slide_board(board_r, "right")
        self.assertTrue(moved_r)
        self.assertEqual(pts_r, 4)
        self.assertEqual(res_r[:4], [0, 0, 4, 4])

    def test_noop_move_detection(self):
        # Already packed left with no merges possible
        board = [
            2, 4, 8, 16,
            4, 2, 0, 0,
            8, 0, 0, 0,
            0, 0, 0, 0,
        ]
        res, pts, moved = g2048.slide_board(board, "left")
        self.assertFalse(moved)
        self.assertEqual(pts, 0)
        self.assertEqual(res, board)

        # Empty board is a no-op in every direction
        empty = [0] * 16
        for d in ("left", "right", "up", "down"):
            r, p, m = g2048.slide_board(empty, d)
            self.assertFalse(m)
            self.assertEqual(p, 0)
            self.assertEqual(r, empty)

    def test_invalid_direction_raises(self):
        with self.assertRaises(ValueError):
            g2048.slide_board([0] * 16, "diagonal")

    def test_win_detection(self):
        b1 = [0] * 16
        b1[0] = 1024
        b1[1] = 1024
        self.assertFalse(g2048.has_won(b1))
        merged, pts, moved = g2048.slide_board(b1, "left")
        self.assertTrue(moved)
        self.assertEqual(pts, 2048)
        self.assertEqual(merged[0], 2048)
        self.assertTrue(g2048.has_won(merged))

        b2 = [0] * 16
        b2[15] = 4096
        self.assertTrue(g2048.has_won(b2))

    def test_game_over_and_can_move(self):
        # Full board with no adjacent equal tiles
        stuck = [
            2, 4, 2, 4,
            4, 2, 4, 2,
            2, 4, 2, 4,
            4, 2, 4, 2,
        ]
        self.assertFalse(g2048.can_move(stuck))

        # Horizontal match makes it playable
        horiz = list(stuck)
        horiz[1] = 2
        self.assertTrue(g2048.can_move(horiz))

        # Vertical match makes it playable
        vert = list(stuck)
        vert[4] = 2
        self.assertTrue(g2048.can_move(vert))

        # Empty cell makes it playable
        with_empty = list(stuck)
        with_empty[15] = 0
        self.assertTrue(g2048.can_move(with_empty))

    def test_tile_palette_distinct(self):
        vals = [0, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096]
        bgs = [g2048.tile_style(v)[0] for v in vals]
        self.assertEqual(len(set(bgs)), len(vals))

    def test_headless_main_smoke_and_no_flicker(self):
        # Play several moves, restart via KEY_OK, make a move, exit via KEY_BACK
        inp.inject_keys([
            inp.KEY_LEFT,
            inp.KEY_DOWN,
            inp.KEY_RIGHT,
            inp.KEY_UP,
            inp.KEY_OK,
            inp.KEY_LEFT,
            inp.KEY_BACK,
        ])
        with mock.patch.object(g2048, "clear_screen", wraps=g2048.clear_screen) as m_clear:
            g2048.main()
            # clear_screen called only on initial start and KEY_OK restart (2 times total)
            self.assertEqual(m_clear.call_count, 2)
        self.assertGreater(display.get_draw_ops(), 20)

    def test_headless_win_continue_and_game_over(self):
        # Clean deterministic test: win on left slide, press OK to continue, then press BACK to exit
        almost_won = [
            1024, 1024, 0, 0,
            0, 0, 0, 0,
            0, 0, 0, 0,
            0, 0, 0, 0,
        ]
        inp.inject_keys([
            inp.KEY_LEFT,  # creates 2048 -> opens win popup
            inp.KEY_OK,    # dismisses win popup & restores playfield
            inp.KEY_BACK,  # exits cleanly
        ])
        with mock.patch.object(g2048, "new_board", return_value=list(almost_won)):
            with mock.patch.object(g2048, "clear_screen", wraps=g2048.clear_screen) as m_clear:
                g2048.main()
                # clear_screen only called once at start, NOT on popup dismiss
                self.assertEqual(m_clear.call_count, 1)

        # Deterministic game-over popup -> retry -> exit
        one_move_to_loss = [
            2, 2, 4, 8,
            4, 8, 16, 32,
            2, 4, 8, 16,
            4, 8, 16, 32,
        ]
        # Sliding left gives [4,4,8,0] on row 0? No, let's make row 0 [4, 2, 2, 0] -> no,
        # after left slide of [2, 2, 8, 16], row 0 becomes [4, 8, 16, 0].
        # If spawned tile at index 3 is 2, row 0 is [4, 8, 16, 2], row 1 is [8, 16, 32, 4] -> stuck!
        one_move_to_loss = [
            2, 2, 8, 16,
            8, 16, 32, 4,
            4, 8, 16, 2,
            2, 4, 8, 16,
        ]
        def fake_spawn(b):
            for i in range(16):
                if b[i] == 0:
                    b[i] = 2
                    return True
            return False

        inp.inject_keys([
            inp.KEY_LEFT,  # triggers game over popup
            inp.KEY_OK,    # retry -> restarts round
            inp.KEY_BACK,  # exit cleanly
        ])
        with mock.patch.object(g2048, "new_board", return_value=list(one_move_to_loss)):
            with mock.patch.object(g2048, "spawn_tile", side_effect=fake_spawn):
                with mock.patch.object(g2048, "show_game_over", wraps=g2048.show_game_over) as m_go:
                    g2048.main()
                    self.assertEqual(m_go.call_count, 1)

    def test_bundle_2048_valid(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "bundle.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = ROOT / "dist" / "games" / "content" / "2048.py"
        self.assertTrue(out.exists())
        ast.parse(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
