import os
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ["CG100_HEADLESS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import display, input as inp
from games.pong import main as pong


class TestPongLogic(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_new_game_initial_state_both_modes(self):
        rng = random.Random(42)
        duel = pong.new_game(mode=pong.MODE_DUEL, rng=rng)
        self.assertEqual(duel["mode"], pong.MODE_DUEL)
        self.assertEqual(duel["target_score"], pong.WIN_SCORE)
        self.assertTrue(duel["serving"])
        self.assertEqual(duel["p1_score"], 0)
        self.assertEqual(duel["p2_score"], 0)
        self.assertFalse(duel["game_over"])
        self.assertEqual(duel["winner"], 0)
        self.assertIn(duel["serve_dir"], (-1, 1))

        solo = pong.new_game(mode=pong.MODE_SOLO, best_rally=5, rng=rng)
        self.assertEqual(solo["mode"], pong.MODE_SOLO)
        self.assertTrue(solo["serving"])
        self.assertEqual(solo["rally"], 0)
        self.assertEqual(solo["best_rally"], 5)
        self.assertEqual(solo["serve_dir"], 1)
        self.assertFalse(solo["game_over"])

    def test_2p_paddle_movement_and_clamping(self):
        state = pong.new_game(mode=pong.MODE_DUEL)
        start_y1 = state["p1_y"]
        start_y2 = state["p2_y"]

        self.assertTrue(pong.handle_gameplay_key(state, inp.KEY_UP))
        self.assertEqual(state["p1_y"], start_y1 - pong.PADDLE_STEP)
        self.assertTrue(pong.handle_gameplay_key(state, inp.KEY_DOWN))
        self.assertEqual(state["p1_y"], start_y1)

        self.assertTrue(pong.handle_gameplay_key(state, inp.KEY_P2_UP))
        self.assertEqual(state["p2_y"], start_y2 - pong.PADDLE_STEP)
        self.assertTrue(pong.handle_gameplay_key(state, inp.KEY_P2_DOWN))
        self.assertEqual(state["p2_y"], start_y2)

        # Clamp to top and bottom court bounds
        for _ in range(50):
            pong.handle_gameplay_key(state, inp.KEY_UP)
            pong.handle_gameplay_key(state, inp.KEY_P2_UP)
        self.assertEqual(state["p1_y"], pong.COURT_Y)
        self.assertEqual(state["p2_y"], pong.COURT_Y)

        for _ in range(50):
            pong.handle_gameplay_key(state, inp.KEY_DOWN)
            pong.handle_gameplay_key(state, inp.KEY_P2_DOWN)
        max_y = pong.COURT_BOTTOM - pong.PADDLE_H
        self.assertEqual(state["p1_y"], max_y)
        self.assertEqual(state["p2_y"], max_y)

    def test_solo_mode_ignores_p2_keys(self):
        state = pong.new_game(mode=pong.MODE_SOLO)
        y2 = state["p2_y"]
        self.assertFalse(pong.handle_gameplay_key(state, inp.KEY_P2_UP))
        self.assertFalse(pong.handle_gameplay_key(state, inp.KEY_P2_DOWN))
        self.assertEqual(state["p2_y"], y2)

    def test_serve_pause_and_launch(self):
        state = pong.new_game(mode=pong.MODE_DUEL)
        bx0 = state["ball_x"]
        by0 = state["ball_y"]

        # While serving, step_ball keeps ball stationary
        self.assertEqual(pong.step_ball(state), "idle")
        self.assertEqual(state["ball_x"], bx0)
        self.assertEqual(state["ball_y"], by0)

        # Confirm key (OK or EXE) launches the ball
        self.assertTrue(pong.handle_gameplay_key(state, inp.KEY_OK))
        self.assertFalse(state["serving"])
        self.assertNotEqual(state["ball_vx"], 0.0)

        # EXE also works on a fresh serve
        pong.reset_ball(state, serve_dir=-1)
        self.assertTrue(state["serving"])
        self.assertTrue(pong.handle_gameplay_key(state, inp.KEY_EXE))
        self.assertFalse(state["serving"])
        self.assertLess(state["ball_vx"], 0.0)

    def test_top_and_bottom_wall_bounces(self):
        state = pong.new_game(mode=pong.MODE_DUEL)
        state["serving"] = False

        # Top wall bounce
        state["ball_x"] = 180.0
        state["ball_y"] = float(pong.COURT_Y + 1)
        state["ball_vx"] = 2.5
        state["ball_vy"] = -3.0
        ev = pong.step_ball(state)
        self.assertEqual(ev, "wall")
        self.assertGreater(state["ball_vy"], 0.0)
        self.assertGreaterEqual(state["ball_y"], pong.COURT_Y)

        # Bottom wall bounce
        state["ball_y"] = float(pong.COURT_BOTTOM - pong.BALL_SIZE - 1)
        state["ball_vy"] = 3.0
        ev2 = pong.step_ball(state)
        self.assertEqual(ev2, "wall")
        self.assertLess(state["ball_vy"], 0.0)
        self.assertLessEqual(state["ball_y"] + pong.BALL_SIZE, pong.COURT_BOTTOM)

    def test_paddle_deflection_physics_and_speed_cap(self):
        # 1. Center hit produces flat horizontal bounce & increases speed
        state = pong.new_game(mode=pong.MODE_DUEL)
        state["serving"] = False
        state["p1_y"] = 80
        pad_center_y = state["p1_y"] + pong.PADDLE_H * 0.5
        state["ball_x"] = float(pong.P1_X + pong.PADDLE_W + 1)
        state["ball_y"] = pad_center_y - pong.BALL_SIZE * 0.5
        state["ball_vx"] = -3.2
        state["ball_vy"] = 0.0
        state["speed"] = pong.BASE_BALL_SPEED

        ev = pong.step_ball(state)
        self.assertEqual(ev, "hit_p1")
        self.assertGreater(state["ball_vx"], 0.0)
        self.assertAlmostEqual(state["ball_vy"], 0.0, places=5)
        self.assertAlmostEqual(state["speed"], pong.BASE_BALL_SPEED + pong.SPEED_INC, places=5)

        # 2. Upper-edge hit on P1 deflects upward (ball_vy < 0)
        state["ball_x"] = float(pong.P1_X + pong.PADDLE_W + 1)
        state["ball_y"] = float(state["p1_y"] - 2)
        state["ball_vx"] = -3.5
        state["ball_vy"] = 0.0
        ev_up = pong.step_ball(state)
        self.assertEqual(ev_up, "hit_p1")
        self.assertGreater(state["ball_vx"], 0.0)
        self.assertLess(state["ball_vy"], 0.0)

        # 3. Lower-edge hit on P2 deflects downward (ball_vy > 0) and clamps speed at MAX_BALL_SPEED
        state["p2_y"] = 80
        state["ball_x"] = float(pong.P2_X - pong.BALL_SIZE - 1)
        state["ball_y"] = float(state["p2_y"] + pong.PADDLE_H - pong.BALL_SIZE + 2)
        state["ball_vx"] = pong.MAX_BALL_SPEED
        state["ball_vy"] = 0.0
        state["speed"] = pong.MAX_BALL_SPEED
        ev_dn = pong.step_ball(state)
        self.assertEqual(ev_dn, "hit_p2")
        self.assertLess(state["ball_vx"], 0.0)
        self.assertGreater(state["ball_vy"], 0.0)
        self.assertEqual(state["speed"], pong.MAX_BALL_SPEED)

    def test_2p_scoring_and_win_condition(self):
        state = pong.new_game(mode=pong.MODE_DUEL, target_score=2)
        state["serving"] = False

        # P2 scores when ball exits left edge
        state["ball_x"] = float(pong.COURT_X - pong.BALL_SIZE + 1)
        state["ball_y"] = 90.0
        state["ball_vx"] = -4.0
        state["ball_vy"] = 0.0
        ev = pong.step_ball(state)
        self.assertEqual(ev, "score_p2")
        self.assertEqual(state["p2_score"], 1)
        self.assertTrue(state["serving"])
        self.assertFalse(state["game_over"])

        # P1 scores twice to win
        state["serving"] = False
        state["ball_x"] = float(pong.COURT_X + pong.COURT_W - 1)
        state["ball_vx"] = 4.0
        self.assertEqual(pong.step_ball(state), "score_p1")
        self.assertEqual(state["p1_score"], 1)
        self.assertFalse(state["game_over"])

        state["serving"] = False
        state["ball_x"] = float(pong.COURT_X + pong.COURT_W - 1)
        state["ball_vx"] = 4.0
        self.assertEqual(pong.step_ball(state), "win_p1")
        self.assertEqual(state["p1_score"], 2)
        self.assertTrue(state["game_over"])
        self.assertEqual(state["winner"], 1)

    def test_solo_wall_rally_bounce_and_miss_reset(self):
        state = pong.new_game(mode=pong.MODE_SOLO)
        state["serving"] = False

        # Right solid wall bounce
        state["ball_x"] = float(pong.RIGHT_WALL_X - pong.BALL_SIZE - 1)
        state["ball_y"] = 100.0
        state["ball_vx"] = 3.5
        state["ball_vy"] = 0.5
        ev_wall = pong.step_ball(state)
        self.assertEqual(ev_wall, "wall_right")
        self.assertLess(state["ball_vx"], 0.0)
        self.assertLessEqual(state["ball_x"] + pong.BALL_SIZE, pong.RIGHT_WALL_X)

        # Left paddle return increments rally, best_rally, and speed
        state["p1_y"] = 85
        state["ball_x"] = float(pong.P1_X + pong.PADDLE_W + 1)
        state["ball_y"] = 99.0
        state["ball_vx"] = -3.5
        state["ball_vy"] = 0.0
        spd0 = state["speed"]
        ev_hit = pong.step_ball(state)
        self.assertEqual(ev_hit, "hit_p1")
        self.assertEqual(state["rally"], 1)
        self.assertEqual(state["best_rally"], 1)
        self.assertGreater(state["speed"], spd0)

        # Miss past left edge resets current rally to 0, preserves best_rally, resets to serve
        state["ball_x"] = float(pong.COURT_X - pong.BALL_SIZE + 1)
        state["ball_vx"] = -4.0
        ev_miss = pong.step_ball(state)
        self.assertEqual(ev_miss, "miss_solo")
        self.assertEqual(state["rally"], 0)
        self.assertEqual(state["best_rally"], 1)
        self.assertEqual(state["speed"], pong.BASE_BALL_SPEED)
        self.assertTrue(state["serving"])
        self.assertFalse(state["game_over"])

    def test_flicker_free_incremental_draw_and_net_restore(self):
        state = pong.new_game(mode=pong.MODE_DUEL)
        state["serving"] = False
        # Start ball directly on the center net and move it away horizontally
        state["ball_x"] = float(pong.NET_X - 1)
        state["ball_y"] = float(pong.COURT_Y)
        state["ball_vx"] = 5.0
        state["ball_vy"] = 0.0

        with mock.patch.object(pong, "clear_screen", wraps=display.clear_screen) as m_clear:
            rendered = pong.draw_static_court(state)
            self.assertEqual(m_clear.call_count, 1)

            with mock.patch.object(pong, "_restore_net_in_rect", wraps=pong._restore_net_in_rect) as m_net:
                for _ in range(5):
                    pong.handle_gameplay_key(state, inp.KEY_UP)
                    pong.handle_gameplay_key(state, inp.KEY_P2_DOWN)
                    pong.step_ball(state)
                    pong.draw_frame(state, rendered)
                self.assertGreaterEqual(m_net.call_count, 1)

            self.assertEqual(m_clear.call_count, 1)
        self.assertGreater(display.get_draw_ops(), 10)

    def test_headless_main_smoke_menu_duel_and_solo(self):
        # 1. Immediate exit from startup menu via BACK
        inp.inject_keys([inp.KEY_BACK])
        pong.main()
        self.assertGreater(display.get_draw_ops(), 0)

        # 2. 2P Duel mode: select, move both paddles, launch serve, pause & resume, pause & exit to menu, exit
        inp.clear_key_queue()
        display.reset_draw_ops()
        with mock.patch.object(pong, "TICK_MS", 0):
            inp.inject_keys([
                inp.KEY_OK,       # Select 2-Player Local Duel
                inp.KEY_UP,       # P1 move
                inp.KEY_P2_DOWN,  # P2 move
                inp.KEY_OK,       # Launch serve
                inp.KEY_BACK,     # Open pause dialog
                inp.KEY_OK,       # Resume
                inp.KEY_BACK,     # Open pause dialog
                inp.KEY_BACK,     # Exit to mode menu
                inp.KEY_BACK,     # Exit Pong
            ])
            pong.main()
        self.assertGreater(display.get_draw_ops(), 0)

        # 3. 2P Duel win condition smoke test (WIN_SCORE=1)
        inp.clear_key_queue()
        display.reset_draw_ops()
        with (
            mock.patch.object(pong, "TICK_MS", 0),
            mock.patch.object(pong, "WIN_SCORE", 1),
            mock.patch.object(pong.random, "randint", return_value=1),
        ):
            # randint=1 -> serve_dir=1, deg=1, sign=1 -> ball moves right & slightly down,
            # while P2 moves UP out of the way so P1 scores immediately.
            inp.inject_keys(
                [inp.KEY_OK]
                + [inp.KEY_P2_UP] * 10
                + [inp.KEY_OK]
            )

            def _fake_go(title, score_text, prompt=""):
                inp.inject_keys([inp.KEY_BACK])
                return False

            with mock.patch.object(pong, "show_game_over", side_effect=_fake_go) as m_go:
                pong.main()
                self.assertEqual(m_go.call_count, 1)

        # 4. Solo Wall-Rally mode: select via DOWN + OK, move P1, launch with EXE, pause & exit
        inp.clear_key_queue()
        display.reset_draw_ops()
        with mock.patch.object(pong, "TICK_MS", 0):
            inp.inject_keys([
                inp.KEY_DOWN,     # Highlight Solo Wall-Rally
                inp.KEY_OK,       # Select Solo Wall-Rally
                inp.KEY_DOWN,     # Move P1 paddle
                inp.KEY_EXE,      # Launch serve
                inp.KEY_BACK,     # Pause
                inp.KEY_BACK,     # Exit to menu
                inp.KEY_BACK,     # Exit Pong
            ])
            pong.main()
        self.assertGreater(display.get_draw_ops(), 0)


if __name__ == "__main__":
    unittest.main()
