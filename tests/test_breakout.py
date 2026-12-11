import ast
import math
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ["CG100_HEADLESS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import display, input as inp
from games.breakout import main as breakout
from tools.bundle import UNSUPPORTED_CASIO_BUILTINS, validate_game_sources


class TestBreakout(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_initial_state_and_brick_scoring_hierarchy(self):
        state = breakout.new_game(high_score=100)
        self.assertEqual(state["level"], 1)
        self.assertEqual(state["score"], 0)
        self.assertEqual(state["high_score"], 100)
        self.assertEqual(state["lives"], breakout.INITIAL_LIVES)
        self.assertTrue(state["ball_attached"])
        self.assertFalse(state["game_over"])
        self.assertEqual(state["bricks_left"], breakout.BRICK_ROWS * breakout.BRICK_COLS)
        self.assertGreaterEqual(breakout.BRICK_ROWS, 5)

        # Upper rows must award strictly higher points than lower rows
        for r in range(breakout.BRICK_ROWS - 1):
            self.assertGreater(breakout.brick_points(r), breakout.brick_points(r + 1))

        # All bricks must lie strictly inside the arena and 384x216 display
        for r in range(breakout.BRICK_ROWS):
            for c in range(breakout.BRICK_COLS):
                bx, by, bw, bh = breakout.brick_rect(r, c)
                self.assertGreaterEqual(bx, breakout.ARENA_X)
                self.assertLessEqual(bx + bw, breakout.ARENA_RIGHT + 1)
                self.assertGreaterEqual(by, breakout.ARENA_Y)
                self.assertLess(by + bh, breakout.PADDLE_Y)

    def test_paddle_movement_and_clamping(self):
        state = breakout.new_game()
        # Move far left -> clamps to ARENA_X and keeps attached ball centered
        breakout.move_paddle(state, -1000)
        self.assertEqual(state["paddle_x"], breakout.ARENA_X)
        self.assertAlmostEqual(
            state["ball_x"], state["paddle_x"] + state["paddle_w"] / 2.0
        )
        # Already at left wall -> moving left again returns False
        self.assertFalse(breakout.move_paddle(state, -breakout.PADDLE_STEP))

        # Move far right -> clamps to ARENA_X + ARENA_W - paddle_w
        max_x = breakout.ARENA_X + breakout.ARENA_W - state["paddle_w"]
        self.assertTrue(breakout.move_paddle(state, 1000))
        self.assertEqual(state["paddle_x"], max_x)
        self.assertAlmostEqual(
            state["ball_x"], state["paddle_x"] + state["paddle_w"] / 2.0
        )
        self.assertFalse(breakout.move_paddle(state, breakout.PADDLE_STEP))

    def test_ball_launch(self):
        state = breakout.new_game()
        self.assertTrue(state["ball_attached"])
        breakout.move_paddle(state, -breakout.PADDLE_STEP)
        self.assertTrue(breakout.launch_ball(state))
        self.assertFalse(state["ball_attached"])
        self.assertLess(state["vy"], 0)
        self.assertLess(state["vx"], 0)  # respects last_move_dir == -1
        self.assertAlmostEqual(math.hypot(state["vx"], state["vy"]), state["speed"], places=5)
        # Launching again while airborne is a no-op
        self.assertFalse(breakout.launch_ball(state))

    def test_wall_and_ceiling_bounces(self):
        # Left wall bounce
        state = breakout.new_game()
        state["bricks"] = breakout.create_bricks(0, 0)
        state["bricks_left"] = 1
        state["ball_attached"] = False
        state["ball_x"] = float(breakout.ARENA_X + breakout.BALL_R + 1)
        state["ball_y"] = 120.0
        state["vx"] = -3.0
        state["vy"] = -1.5
        res = breakout.step_ball(state)
        self.assertTrue(res["bounced_wall"])
        self.assertGreater(state["vx"], 0)
        self.assertGreaterEqual(state["ball_x"], breakout.ARENA_X + breakout.BALL_R)

        # Right wall bounce
        state["ball_x"] = float(breakout.ARENA_RIGHT - breakout.BALL_R - 1)
        state["vx"] = 3.0
        res = breakout.step_ball(state)
        self.assertTrue(res["bounced_wall"])
        self.assertLess(state["vx"], 0)
        self.assertLessEqual(state["ball_x"], breakout.ARENA_RIGHT - breakout.BALL_R)

        # Ceiling bounce
        state["ball_x"] = 180.0
        state["ball_y"] = float(breakout.ARENA_Y + breakout.BALL_R + 1)
        state["vx"] = 1.2
        state["vy"] = -3.0
        res = breakout.step_ball(state)
        self.assertTrue(res["bounced_wall"])
        self.assertGreater(state["vy"], 0)
        self.assertGreaterEqual(state["ball_y"], breakout.ARENA_Y + breakout.BALL_R)

    def test_paddle_hit_angle_physics(self):
        def bounce_at_offset(rel_offset):
            state = breakout.new_game()
            state["bricks"] = [[1]]  # keep alive
            state["bricks_left"] = 1
            state["ball_attached"] = False
            px = state["paddle_x"]
            pw = state["paddle_w"]
            paddle_cx = px + pw / 2.0
            state["ball_x"] = paddle_cx + rel_offset * (pw / 2.0)
            state["ball_y"] = float(breakout.PADDLE_Y - breakout.BALL_R - 0.5)
            state["vx"] = 0.0
            state["vy"] = 3.0
            res = breakout.step_ball(state)
            self.assertTrue(res["bounced_paddle"])
            self.assertLess(state["vy"], 0)
            self.assertAlmostEqual(
                math.hypot(state["vx"], state["vy"]), state["speed"], places=5
            )
            return state["vx"], state["vy"]

        vx_center, vy_center = bounce_at_offset(0.0)
        self.assertAlmostEqual(vx_center, 0.0, places=5)
        self.assertAlmostEqual(vy_center, -breakout.BASE_BALL_SPEED, places=5)

        vx_left_inner, _ = bounce_at_offset(-0.3)
        vx_left_outer, _ = bounce_at_offset(-0.9)
        self.assertLess(vx_left_inner, 0)
        self.assertLess(vx_left_outer, vx_left_inner)

        vx_right_inner, _ = bounce_at_offset(0.3)
        vx_right_outer, _ = bounce_at_offset(0.9)
        self.assertGreater(vx_right_inner, 0)
        self.assertGreater(vx_right_outer, vx_right_inner)

    def test_brick_collision_and_scoring(self):
        state = breakout.new_game()
        # Keep only one top-row brick (row 0, col 3) and one bottom-row brick (row 5, col 3)
        for r in range(breakout.BRICK_ROWS):
            for c in range(breakout.BRICK_COLS):
                state["bricks"][r][c] = 0
        state["bricks"][0][3] = 1
        state["bricks"][5][3] = 1
        state["bricks_left"] = 2

        # Hit bottom-row brick vertically from below
        rx, ry, rw, rh = breakout.brick_rect(5, 3)
        state["ball_attached"] = False
        state["ball_x"] = float(rx + rw / 2.0)
        state["ball_y"] = float(ry + rh + breakout.BALL_R + 1.0)
        state["vx"] = 0.0
        state["vy"] = -3.0
        res = breakout.step_ball(state)
        self.assertEqual(res["broken_bricks"], [(5, 3)])
        self.assertEqual(state["bricks"][5][3], 0)
        self.assertEqual(state["bricks_left"], 1)
        self.assertEqual(state["score"], breakout.brick_points(5))
        self.assertGreater(state["vy"], 0)

        # Hit top-row brick horizontally from the left
        tx, ty, tw, th = breakout.brick_rect(0, 3)
        # Clear only top brick? Keep another brick so level doesn't clear yet
        state["bricks"][4][0] = 1
        state["bricks_left"] = 2
        state["ball_x"] = float(tx - breakout.BALL_R - 1.0)
        state["ball_y"] = float(ty + th / 2.0)
        state["vx"] = 3.0
        state["vy"] = 0.0
        prev_score = state["score"]
        res2 = breakout.step_ball(state)
        self.assertEqual(res2["broken_bricks"], [(0, 3)])
        self.assertEqual(state["score"], prev_score + breakout.brick_points(0))
        self.assertGreater(breakout.brick_points(0), breakout.brick_points(5))
        self.assertLess(state["vx"], 0)

    def test_level_clear_progression(self):
        state = breakout.new_game()
        for r in range(breakout.BRICK_ROWS):
            for c in range(breakout.BRICK_COLS):
                state["bricks"][r][c] = 0
        state["bricks"][2][4] = 1
        state["bricks_left"] = 1

        rx, ry, rw, rh = breakout.brick_rect(2, 4)
        state["ball_attached"] = False
        state["ball_x"] = float(rx + rw / 2.0)
        state["ball_y"] = float(ry + rh + breakout.BALL_R + 1.0)
        state["vx"] = 0.0
        state["vy"] = -3.0
        old_speed = state["speed"]
        old_pw = state["paddle_w"]

        res = breakout.step_ball(state)
        self.assertTrue(res["level_cleared"])
        self.assertEqual(state["level"], 2)
        self.assertEqual(state["bricks_left"], breakout.BRICK_ROWS * breakout.BRICK_COLS)
        self.assertTrue(state["ball_attached"])
        self.assertGreater(state["speed"], old_speed)
        self.assertLessEqual(state["paddle_w"], old_pw)
        self.assertFalse(state["game_over"])

    def test_missed_ball_life_loss_and_game_over(self):
        state = breakout.new_game()
        # Move paddle away from ball drop path
        state["paddle_x"] = breakout.ARENA_X
        state["ball_attached"] = False
        state["ball_x"] = float(breakout.ARENA_RIGHT - 20)
        state["ball_y"] = float(breakout.ARENA_BOTTOM - breakout.BALL_R - 1.0)
        state["vx"] = 0.0
        state["vy"] = 3.0

        res1 = breakout.step_ball(state)
        self.assertTrue(res1["lost_life"])
        self.assertFalse(res1["game_over"])
        self.assertEqual(state["lives"], breakout.INITIAL_LIVES - 1)
        self.assertTrue(state["ball_attached"])

        # Drain remaining lives until game over
        while state["lives"] > 0:
            state["ball_attached"] = False
            state["ball_x"] = float(breakout.ARENA_RIGHT - 20)
            state["ball_y"] = float(breakout.ARENA_BOTTOM - breakout.BALL_R - 1.0)
            state["vx"] = 0.0
            state["vy"] = 3.0
            res_last = breakout.step_ball(state)

        self.assertTrue(res_last["lost_life"])
        self.assertTrue(res_last["game_over"])
        self.assertTrue(state["game_over"])
        self.assertEqual(state["lives"], 0)
        self.assertEqual(state["reason"], "no_lives")

    def test_incremental_draw_never_clears_screen_per_frame(self):
        state = breakout.new_game()
        with mock.patch.object(breakout, "clear_screen", wraps=display.clear_screen) as m_clear:
            breakout._draw_initial_board(state)
            self.assertEqual(m_clear.call_count, 1)

            old_px = state["paddle_x"]
            old_bx = breakout._to_px(state["ball_x"])
            old_by = breakout._to_px(state["ball_y"])
            breakout.move_paddle(state, breakout.PADDLE_STEP)
            breakout.launch_ball(state)
            for _ in range(10):
                res = breakout.step_ball(state)
                breakout._draw_frame(state, old_px, old_bx, old_by, res)
                old_px = state["paddle_x"]
                old_bx = breakout._to_px(state["ball_x"])
                old_by = breakout._to_px(state["ball_y"])

            # Simulate level clear frame
            res["level_cleared"] = True
            breakout._draw_frame(state, old_px, old_bx, old_by, res)
            self.assertEqual(m_clear.call_count, 1)
        self.assertGreater(display.get_draw_ops(), 10)

    def test_headless_main_pause_resume_and_exit(self):
        # Launch ball, move paddle, pause with BACK, resume with OK, pause with BACK, exit with BACK
        inp.inject_keys([
            inp.KEY_LEFT,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ])
        breakout.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_headless_main_gameover_retry_and_exit(self):
        # Launch ball into missed zone by moving paddle far left while ball launches right,
        # drain all lives cleanly, then OK to retry, then BACK+BACK to exit.
        ticks = [0]

        def fake_ticks():
            ticks[0] += breakout.FRAME_MS
            return ticks[0]

        with mock.patch.object(breakout, "ticks_ms", side_effect=fake_ticks):
            with mock.patch.object(breakout, "sleep_ms", return_value=None):
                # Override _play_loop's 3-life wait by running real physics until game over:
                # Move paddle all the way right, launch left, or simply let ball miss 3 times.
                # To ensure it misses reliably, move left twice, launch, then move far left.
                # Actually, wait_key in show_game_over consumes KEY_OK (retry) then BACK+BACK (exit).
                orig_new_game = breakout.new_game
                call_count = [0]

                def fast_new_game(high_score=0):
                    st = orig_new_game(high_score=high_score)
                    call_count[0] += 1
                    if call_count[0] == 1:
                        # Position ball just above bottom miss with 1 life left for deterministic fast game over
                        st["lives"] = 1
                        st["paddle_x"] = breakout.ARENA_X
                        st["ball_attached"] = False
                        st["ball_x"] = float(breakout.ARENA_RIGHT - 20)
                        st["ball_y"] = float(breakout.ARENA_BOTTOM - breakout.BALL_R - 1.0)
                        st["vx"] = 0.0
                        st["vy"] = 3.0
                    return st

                orig_show_game_over = breakout.show_game_over

                def inject_on_game_over(title, score_text):
                    inp.inject_keys([inp.KEY_OK, inp.KEY_BACK, inp.KEY_BACK])
                    return orig_show_game_over(title, score_text)

                with mock.patch.object(breakout, "new_game", side_effect=fast_new_game):
                    with mock.patch.object(
                        breakout, "show_game_over", side_effect=inject_on_game_over
                    ):
                        breakout.main()
                self.assertEqual(call_count[0], 2)

    def test_casio_micropython_source_constraints(self):
        game_dir = ROOT / "games" / "breakout"
        validate_game_sources(game_dir)
        files = [p for p in sorted(game_dir.glob("*.py")) if p.name != "__init__.py"]
        self.assertTrue(files)
        for py_file in files:
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(
                        node.func.id,
                        UNSUPPORTED_CASIO_BUILTINS,
                        f"{py_file}:{node.lineno} uses unsupported builtin {node.func.id}",
                    )


if __name__ == "__main__":
    unittest.main()
