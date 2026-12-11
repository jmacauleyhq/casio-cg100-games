import ast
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
from games.space_invaders import main as si


class TestSpaceInvaders(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_initial_state_formation_tiers_and_shields(self):
        state = si.new_game(high_score=250)
        self.assertEqual(state["score"], 0)
        self.assertEqual(state["high_score"], 250)
        self.assertEqual(state["lives"], si.START_LIVES)
        self.assertEqual(state["wave"], 1)
        self.assertFalse(state["game_over"])
        self.assertEqual(len(state["aliens"]), si.ALIEN_ROWS * si.ALIEN_COLS)
        self.assertEqual(si.count_alive_aliens(state), 50)
        self.assertEqual(len(state["shields"]), si.SHIELD_COUNT)

        # Verify tier scoring: row 0 = 30, rows 1-2 = 20, rows 3-4 = 10
        row_points = {}
        row_colors = {}
        for alien in state["aliens"]:
            row_points[alien["row"]] = alien["points"]
            row_colors[alien["row"]] = alien["color"]
        self.assertEqual(row_points[0], 30)
        self.assertEqual(row_points[1], 20)
        self.assertEqual(row_points[2], 20)
        self.assertEqual(row_points[3], 10)
        self.assertEqual(row_points[4], 10)
        self.assertNotEqual(row_colors[0], row_colors[1])
        self.assertNotEqual(row_colors[1], row_colors[3])

        # Verify shields have intact cells and arch cutout at bottom center
        sh0 = state["shields"][0]
        self.assertEqual(sh0["cells"][0][0], 0)
        self.assertEqual(sh0["cells"][0][3], 1)
        self.assertEqual(sh0["cells"][3][0], 1)
        self.assertEqual(sh0["cells"][3][3], 0)

    def test_cannon_clamping_and_firing(self):
        state = si.new_game()
        si.move_player(state, -1000)
        self.assertEqual(state["player_x"], si.PLAYER_MIN_X)

        si.move_player(state, 1000)
        self.assertEqual(state["player_x"], si.PLAYER_MAX_X)

        si.move_player(state, -si.PLAYER_SPEED)
        self.assertEqual(state["player_x"], si.PLAYER_MAX_X - si.PLAYER_SPEED)

        # Fire keys
        self.assertTrue(si.is_fire_key(inp.KEY_OK))
        self.assertTrue(si.is_fire_key(inp.KEY_EXE))
        self.assertTrue(si.is_fire_key(inp.KEY_UP))
        self.assertFalse(si.is_fire_key(inp.KEY_LEFT))

        # Only one active laser allowed at a time
        self.assertTrue(si.fire_player_laser(state))
        self.assertIsNotNone(state["laser"])
        self.assertEqual(state["shot_count"], 1)
        self.assertFalse(si.fire_player_laser(state))
        self.assertEqual(state["shot_count"], 1)

        # Once laser clears top edge, player can fire again
        state["laser"] = [state["player_x"], si.PLAY_TOP]
        si.step_projectiles(state)
        self.assertIsNone(state["laser"])
        self.assertTrue(si.fire_player_laser(state))
        self.assertEqual(state["shot_count"], 2)

    def test_alien_march_edge_drop_and_speed_up(self):
        state = si.new_game()
        # Keep only one alien near right edge to verify edge bounce & drop
        for idx in range(1, len(state["aliens"])):
            state["aliens"][idx]["alive"] = False
        lead = state["aliens"][0]
        lead["x"] = si.PLAY_RIGHT - si.ALIEN_W - 1
        y0 = lead["y"]
        state["march_dir"] = 1

        res = si.step_aliens(state)
        self.assertTrue(res["moved"])
        self.assertTrue(res["dropped"])
        self.assertFalse(res["invaded"])
        self.assertEqual(state["march_dir"], -1)
        self.assertEqual(lead["y"], y0 + si.MARCH_DROP_Y)
        self.assertEqual(lead["x"], si.PLAY_RIGHT - si.ALIEN_W - 1)

        # Next step moves left horizontally without dropping
        res2 = si.step_aliens(state)
        self.assertTrue(res2["moved"])
        self.assertFalse(res2["dropped"])
        self.assertEqual(lead["x"], si.PLAY_RIGHT - si.ALIEN_W - 1 - si.MARCH_STEP_X)

        # Left edge bounce
        lead["x"] = si.PLAY_LEFT + 1
        y1 = lead["y"]
        res3 = si.step_aliens(state)
        self.assertTrue(res3["dropped"])
        self.assertEqual(state["march_dir"], 1)
        self.assertEqual(lead["y"], y1 + si.MARCH_DROP_Y)

        # Speed-up as fewer aliens remain & across waves
        t50 = si.march_interval_ms(50, 50, wave=1)
        t25 = si.march_interval_ms(25, 50, wave=1)
        t5 = si.march_interval_ms(5, 50, wave=1)
        t1 = si.march_interval_ms(1, 50, wave=1)
        self.assertGreater(t50, t25)
        self.assertGreater(t25, t5)
        self.assertGreater(t5, t1)
        self.assertEqual(t1, si.MIN_MARCH_MS)
        self.assertLess(si.march_interval_ms(50, 50, wave=3), t50)

    def test_laser_hits_alien_and_scores_by_tier(self):
        state = si.new_game()
        # Shoot a top-row alien (30 pts) and a bottom-row alien (10 pts)
        top_alien = state["aliens"][0]
        bottom_alien = state["aliens"][4 * si.ALIEN_COLS]
        self.assertEqual(top_alien["points"], 30)
        self.assertEqual(bottom_alien["points"], 10)

        state["laser"] = [top_alien["x"] + 4, top_alien["y"] + si.LASER_SPEED]
        res = si.step_projectiles(state)
        self.assertTrue(res["hit_alien"])
        self.assertFalse(top_alien["alive"])
        self.assertIsNone(state["laser"])
        self.assertEqual(state["score"], 30)
        self.assertEqual(state["high_score"], 30)

        state["laser"] = [bottom_alien["x"] + 4, bottom_alien["y"] + si.LASER_SPEED]
        res2 = si.step_projectiles(state)
        self.assertTrue(res2["hit_alien"])
        self.assertFalse(bottom_alien["alive"])
        self.assertEqual(state["score"], 40)
        self.assertEqual(state["high_score"], 40)

    def test_mystery_ufo_spawn_movement_and_bonus(self):
        state = si.new_game()
        self.assertTrue(si.spawn_ufo(state))
        self.assertIsNotNone(state["ufo"])
        ux0 = state["ufo"]["x"]

        # UFO moves right and awards bonus when hit
        state["shot_count"] = 4
        expected_bonus = si.ufo_bonus_points(4)
        state["laser"] = [ux0 + si.UFO_SPEED + 4, si.UFO_Y + si.LASER_SPEED]
        res = si.step_projectiles(state)
        self.assertTrue(res["hit_ufo"])
        self.assertIsNone(state["ufo"])
        self.assertIsNone(state["laser"])
        self.assertEqual(state["score"], expected_bonus)
        self.assertGreater(state["ufo_bonus_timer"], 0)

        # Second UFO spawns from right edge moving left and exits screen cleanly
        self.assertTrue(si.spawn_ufo(state))
        self.assertEqual(state["ufo"]["dir"], -1)
        for _ in range(200):
            if state["ufo"] is None:
                break
            si.step_projectiles(state)
        self.assertIsNone(state["ufo"])

    def test_shield_erosion_from_player_and_alien_shots(self):
        state = si.new_game()
        sh = state["shields"][0]
        # Target bottom-left intact cell (row 3, col 0) with upward player laser
        target_x = sh["x"] + 1
        target_y = sh["y"] + 3 * si.SHIELD_CELL_H
        self.assertEqual(sh["cells"][3][0], 1)
        state["laser"] = [target_x, target_y + si.LASER_SPEED]
        res = si.step_projectiles(state)
        self.assertTrue(res["hit_shield"])
        self.assertIsNone(state["laser"])
        self.assertEqual(sh["cells"][3][0], 0)

        # Target top-center intact cell (row 0, col 3) with downward alien bomb
        top_x = sh["x"] + 3 * si.SHIELD_CELL_W
        top_y = sh["y"]
        self.assertEqual(sh["cells"][0][3], 1)
        state["bombs"] = [[top_x, top_y - si.BOMB_H]]
        res2 = si.step_projectiles(state)
        self.assertTrue(res2["hit_shield"])
        self.assertEqual(len(state["bombs"]), 0)
        self.assertEqual(sh["cells"][0][3], 0)

    def test_alien_bomb_hits_player_lives_and_game_over(self):
        state = si.new_game()
        self.assertEqual(state["lives"], 3)

        # Deterministic bomb spawn comes from bottom-most alive alien
        self.assertTrue(si.spawn_alien_bomb(state))
        self.assertEqual(len(state["bombs"]), 1)

        # Direct bomb hit reduces lives and grants invulnerability
        state["bombs"] = [[state["player_x"] + 4, si.PLAYER_Y - si.BOMB_SPEED]]
        res = si.step_projectiles(state)
        self.assertTrue(res["hit_player"])
        self.assertEqual(state["lives"], 2)
        self.assertFalse(state["game_over"])
        self.assertGreater(state["invuln_ticks"], 0)

        # Drain remaining lives -> game over
        state["invuln_ticks"] = 0
        state["bombs"] = [[state["player_x"] + 4, si.PLAYER_Y - si.BOMB_SPEED]]
        si.step_projectiles(state)
        self.assertEqual(state["lives"], 1)

        state["invuln_ticks"] = 0
        state["bombs"] = [[state["player_x"] + 4, si.PLAYER_Y - si.BOMB_SPEED]]
        si.step_projectiles(state)
        self.assertEqual(state["lives"], 0)
        self.assertTrue(state["game_over"])
        self.assertEqual(state["reason"], "destroyed")

    def test_invasion_game_over_when_aliens_reach_cannon_line(self):
        state = si.new_game()
        for idx in range(1, len(state["aliens"])):
            state["aliens"][idx]["alive"] = False
        invader = state["aliens"][0]
        invader["x"] = si.PLAY_RIGHT - si.ALIEN_W - 1
        invader["y"] = si.PLAYER_Y - si.ALIEN_H - si.MARCH_DROP_Y + 1
        state["march_dir"] = 1

        res = si.step_aliens(state)
        self.assertTrue(res["dropped"])
        self.assertTrue(res["invaded"])
        self.assertTrue(state["game_over"])
        self.assertEqual(state["reason"], "invaded")

    def test_wave_clear_progression(self):
        state = si.new_game()
        # Destroy all but 1 alien and erode one shield cell
        for idx in range(1, len(state["aliens"])):
            state["aliens"][idx]["alive"] = False
        last = state["aliens"][0]
        state["shields"][0]["cells"][1][1] = 0

        state["laser"] = [last["x"] + 4, last["y"] + si.LASER_SPEED]
        res = si.step_projectiles(state)
        self.assertTrue(res["hit_alien"])
        self.assertTrue(res["wave_cleared"])
        self.assertEqual(state["wave"], 2)
        self.assertEqual(state["score"], last["points"])
        self.assertEqual(state["lives"], si.START_LIVES)
        self.assertEqual(si.count_alive_aliens(state), 50)
        # Shields restored on wave clear
        self.assertEqual(state["shields"][0]["cells"][1][1], 1)

    def test_flicker_free_incremental_draw_no_per_frame_clear(self):
        state = si.new_game()
        with mock.patch.object(si, "clear_screen", wraps=display.clear_screen) as m_clear:
            rendered = si._draw_initial_board(state)
            self.assertEqual(m_clear.call_count, 1)

            si.move_player(state, si.PLAYER_SPEED)
            si.fire_player_laser(state)
            si.spawn_ufo(state)
            si.spawn_alien_bomb(state)
            for _ in range(10):
                si.step_tick(state, si.TICK_MS)
                si._draw_frame(state, rendered)

            # Still only 1 clear_screen call across all active frames
            self.assertEqual(m_clear.call_count, 1)
        self.assertGreater(display.get_draw_ops(), 20)

    def test_headless_main_smoke_pause_restart_and_exit(self):
        # Move left, fire, pause -> resume -> move right -> pause -> restart -> pause -> exit
        inp.inject_keys([
            inp.KEY_LEFT,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_OK,
            inp.KEY_RIGHT,
            inp.KEY_BACK,
            inp.KEY_EXE,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ])
        si.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_source_constraints_no_forbidden_imports_or_builtins(self):
        game_dir = ROOT / "games" / "space_invaders"
        forbidden = {
            "typing", "dataclasses", "enum", "abc", "pathlib", "collections",
            "pygame", "functools", "itertools", "re", "json", "copy",
        }
        unsupported_builtins = {"enumerate", "zip", "reversed", "map", "filter", "frozenset"}
        files = [p for p in sorted(game_dir.glob("*.py")) if p.name != "__init__.py"]
        self.assertTrue(len(files) >= 1)
        for p in files:
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        self.assertNotIn(a.name.split(".")[0], forbidden)
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    mod = (node.module or "").split(".")[0]
                    self.assertNotIn(mod, forbidden)
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, unsupported_builtins)


if __name__ == "__main__":
    unittest.main()
