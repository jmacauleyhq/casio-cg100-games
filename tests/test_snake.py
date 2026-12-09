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
from games.snake import main as snake


class TestSnakeLogic(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_new_game_initial_state(self):
        rng = random.Random(42)
        state = snake.new_game(rng=rng)
        self.assertEqual(state["cols"], snake.COLS)
        self.assertEqual(state["rows"], snake.ROWS)
        self.assertEqual(len(state["snake"]), 3)
        self.assertEqual(state["dir"], snake.DIR_RIGHT)
        self.assertEqual(state["score"], 0)
        self.assertFalse(state["game_over"])
        self.assertIsNotNone(state["food"])
        self.assertNotIn(state["food"], state["snake"])

    def test_basic_movement_all_directions(self):
        state = snake.new_game(cols=10, rows=10)
        state["food"] = (0, 0)
        head0 = state["snake"][0]

        res = snake.step_snake(state)
        self.assertTrue(res["alive"])
        self.assertEqual(state["snake"][0], (head0[0] + 1, head0[1]))
        self.assertEqual(len(state["snake"]), 3)

        res = snake.step_snake(state, snake.DIR_UP)
        self.assertTrue(res["alive"])
        self.assertEqual(state["snake"][0], (head0[0] + 1, head0[1] - 1))

        res = snake.step_snake(state, snake.DIR_LEFT)
        self.assertTrue(res["alive"])
        self.assertEqual(state["snake"][0], (head0[0], head0[1] - 1))

        res = snake.step_snake(state, snake.DIR_DOWN)
        self.assertTrue(res["alive"])
        self.assertEqual(state["snake"][0], head0)

    def test_prevent_180_degree_reversal(self):
        state = snake.new_game(cols=10, rows=10)
        state["food"] = (0, 0)
        head0 = state["snake"][0]

        # Moving RIGHT; pressing LEFT must be ignored
        self.assertFalse(snake.queue_direction(state, snake.DIR_LEFT))
        res = snake.step_snake(state, snake.DIR_LEFT)
        self.assertTrue(res["alive"])
        self.assertEqual(state["dir"], snake.DIR_RIGHT)
        self.assertEqual(state["snake"][0], (head0[0] + 1, head0[1]))

        # Rapid double-turn UP then LEFT while moving RIGHT is valid across two ticks
        self.assertTrue(snake.queue_direction(state, snake.DIR_UP))
        self.assertTrue(snake.queue_direction(state, snake.DIR_LEFT))
        # A 3rd queued turn beyond buffer capacity of 2 is ignored
        self.assertFalse(snake.queue_direction(state, snake.DIR_DOWN))

        snake.step_snake(state)
        self.assertEqual(state["dir"], snake.DIR_UP)
        snake.step_snake(state)
        self.assertEqual(state["dir"], snake.DIR_LEFT)

    def test_eating_growth_score_and_speed_scaling(self):
        rng = random.Random(7)
        state = snake.new_game(cols=10, rows=10, rng=rng)
        hx, hy = state["snake"][0]
        state["food"] = (hx + 1, hy)

        t0 = snake.tick_interval_ms(state["score"])
        res = snake.step_snake(state, rng=rng)
        self.assertTrue(res["alive"])
        self.assertTrue(res["ate"])
        self.assertIsNone(res["popped_tail"])
        self.assertEqual(len(state["snake"]), 4)
        self.assertEqual(state["score"], 1)
        self.assertEqual(state["high_score"], 1)
        self.assertIsNotNone(state["food"])
        self.assertNotIn(state["food"], state["snake"])
        self.assertLess(snake.tick_interval_ms(state["score"]), t0)
        self.assertEqual(snake.tick_interval_ms(999), snake.MIN_TICK_MS)

    def test_food_spawn_never_overlaps_snake_and_handles_full_board(self):
        rng = random.Random(123)
        # 3x3 board with 8 cells occupied -> only (2, 2) free
        snake_cells = [
            (0, 0), (1, 0), (2, 0),
            (0, 1), (1, 1), (2, 1),
            (0, 2), (1, 2),
        ]
        for _ in range(20):
            food = snake.spawn_food(snake_cells, cols=3, rows=3, rng=rng)
            self.assertEqual(food, (2, 2))
            self.assertNotIn(food, snake_cells)

        # Full board returns None and eating the final cell wins the game
        state = snake.new_game(cols=3, rows=3, rng=rng)
        state["snake"] = [(1, 2), (0, 2), (0, 1), (0, 0), (1, 0), (2, 0), (2, 1), (1, 1)]
        state["dir"] = snake.DIR_RIGHT
        state["turns"] = []
        state["food"] = (2, 2)
        res = snake.step_snake(state, rng=rng)
        self.assertTrue(res["ate"])
        self.assertTrue(res["won"])
        self.assertTrue(state["game_over"])
        self.assertEqual(state["reason"], "win")
        self.assertIsNone(state["food"])

    def test_wall_collisions_all_sides(self):
        cases = [
            ((0, 2), snake.DIR_LEFT),
            ((4, 2), snake.DIR_RIGHT),
            ((2, 0), snake.DIR_UP),
            ((2, 4), snake.DIR_DOWN),
        ]
        for head, direction in cases:
            state = snake.new_game(cols=5, rows=5)
            state["snake"] = [head, (2, 2), (2, 3)]
            state["dir"] = direction
            state["turns"] = []
            state["food"] = (1, 1)
            res = snake.step_snake(state)
            self.assertFalse(res["alive"])
            self.assertTrue(state["game_over"])
            self.assertEqual(state["reason"], "wall")

    def test_self_collision_and_vacating_tail_rule(self):
        # 2x2 loop: head at (0, 0), body (1, 0), (1, 1), tail (0, 1)
        # Moving DOWN into (0, 1) when NOT eating is valid because tail vacates.
        state = snake.new_game(cols=6, rows=6)
        state["snake"] = [(0, 0), (1, 0), (1, 1), (0, 1)]
        state["dir"] = snake.DIR_LEFT
        state["turns"] = []
        state["food"] = (5, 5)
        res = snake.step_snake(state, snake.DIR_DOWN)
        self.assertTrue(res["alive"])
        self.assertFalse(state["game_over"])
        self.assertEqual(state["snake"][0], (0, 1))
        self.assertEqual(res["popped_tail"], (0, 1))

        # Moving into a non-tail body segment causes self-collision.
        state2 = snake.new_game(cols=6, rows=6)
        state2["snake"] = [(2, 2), (3, 2), (3, 3), (2, 3), (1, 3), (1, 2)]
        state2["dir"] = snake.DIR_LEFT
        state2["turns"] = []
        state2["food"] = (5, 5)
        res2 = snake.step_snake(state2, snake.DIR_DOWN)
        self.assertFalse(res2["alive"])
        self.assertTrue(state2["game_over"])
        self.assertEqual(state2["reason"], "self")

    def test_incremental_draw_does_not_clear_screen_per_frame(self):
        state = snake.new_game()
        with mock.patch.object(snake, "clear_screen", wraps=display.clear_screen) as m_clear:
            snake._draw_initial_board(state)
            self.assertEqual(m_clear.call_count, 1)
            for _ in range(5):
                res = snake.step_snake(state)
                if res["alive"]:
                    snake._draw_step(state, res)
            self.assertEqual(m_clear.call_count, 1)
        self.assertGreater(display.get_draw_ops(), 10)

    def test_headless_main_smoke_and_restart_exit(self):
        # 1. Immediate exit via BACK
        inp.inject_keys([inp.KEY_UP, inp.KEY_BACK])
        snake.main()
        self.assertGreater(display.get_draw_ops(), 0)

        # 2. Play until wall crash -> OK to restart -> BACK to exit
        inp.clear_key_queue()
        display.reset_draw_ops()
        # Speed up ticks to 0ms so wall crash runs instantaneously
        with mock.patch.object(snake, "tick_interval_ms", return_value=0):
            # Keep turning up into top wall, then OK to restart, then BACK to exit
            inp.inject_keys([inp.KEY_UP, inp.KEY_OK, inp.KEY_BACK])
            snake.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_bundle_builds_valid_snake_script(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "bundle.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        bundle_path = ROOT / "dist" / "games" / "content" / "snake.py"
        self.assertTrue(bundle_path.exists())
        src = bundle_path.read_text(encoding="utf-8")
        ast.parse(src)


if __name__ == "__main__":
    unittest.main()
