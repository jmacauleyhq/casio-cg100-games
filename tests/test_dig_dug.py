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
from games.dig_dug import main as dig_dug


class TestDigDugLogic(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_new_game_initial_state(self):
        state = dig_dug.new_game()
        self.assertEqual(state["cols"], dig_dug.COLS)
        self.assertEqual(state["rows"], dig_dug.ROWS)
        self.assertEqual(state["lives"], 3)
        self.assertEqual(state["score"], 0)
        self.assertEqual(state["stage"], 1)
        self.assertFalse(state["game_over"])
        self.assertFalse(state["stage_cleared"])
        self.assertGreaterEqual(len(state["enemies"]), 4)
        self.assertGreaterEqual(len(state["rocks"]), 3)

        # Row 0 is sky, player starts in pre-dug center pocket
        for c in range(state["cols"]):
            self.assertEqual(dig_dug.get_tile(state, c, 0), dig_dug.TILE_SKY)
        self.assertEqual(
            dig_dug.get_tile(state, state["px"], state["py"]), dig_dug.TILE_EMPTY
        )

        # Every initial rock has solid dirt underneath
        for r in state["rocks"]:
            self.assertEqual(r["state"], dig_dug.ROCK_IDLE)
            self.assertEqual(
                dig_dug.get_tile(state, r["x"], r["y"] + 1), dig_dug.TILE_DIRT
            )

    def test_soil_layers_digging_and_depth_scoring(self):
        state = dig_dug.new_game()
        state["enemies"] = []
        state["rocks"] = []

        # Dig into each layer and verify score increment + TILE_EMPTY
        expected = [
            (2, 10),   # Layer 0 (rows 1..3)
            (5, 20),   # Layer 1 (rows 4..6)
            (8, 30),   # Layer 2 (rows 7..9)
            (11, 40),  # Layer 3 (rows 10..11)
        ]
        total = 0
        for row, pts in expected:
            state["px"] = 10
            state["py"] = row
            dig_dug.set_tile(state, 10, row, dig_dug.TILE_EMPTY)
            dig_dug.set_tile(state, 11, row, dig_dug.TILE_DIRT)
            moved = dig_dug.move_player(state, dig_dug.DIR_RIGHT)
            self.assertTrue(moved)
            self.assertEqual(state["px"], 11)
            self.assertEqual(dig_dug.get_tile(state, 11, row), dig_dug.TILE_EMPTY)
            total += pts
            self.assertEqual(state["score"], total)

        # Moving through already empty cell or sky awards 0 extra points
        dig_dug.move_player(state, dig_dug.DIR_LEFT)
        self.assertEqual(state["score"], total)
        state["px"] = 10
        state["py"] = 0
        dig_dug.move_player(state, dig_dug.DIR_RIGHT)
        self.assertEqual(state["score"], total)

    def test_pump_inflate_stages_to_pop_and_deflation(self):
        state = dig_dug.new_game()
        state["rocks"] = []
        # Place single Pooka 2 cells to the right of player in an open tunnel
        state["px"] = 10
        state["py"] = 5
        state["pdir"] = dig_dug.DIR_RIGHT
        for c in (10, 11, 12):
            dig_dug.set_tile(state, c, 5, dig_dug.TILE_EMPTY)
        pooka = dig_dug._make_enemy("pooka", 12, 5, dig_dug.DIR_LEFT)
        fygar = dig_dug._make_enemy("fygar", 20, 8, dig_dug.DIR_LEFT)
        state["enemies"] = [pooka, fygar]

        # Pump stages 1 -> 2 -> 3
        for stage_num in (1, 2, 3):
            res = dig_dug.shoot_or_pump(state)
            self.assertTrue(res["hit"])
            self.assertFalse(res["popped"])
            self.assertEqual(pooka["inflate"], stage_num)
            self.assertIsNotNone(state["pump"])

        # Left alone, enemy is stunned and slowly deflates
        pos_before = (pooka["x"], pooka["y"])
        for _ in range(dig_dug.DEFLATE_TICKS):
            dig_dug.step_world(state)
        self.assertEqual(pooka["inflate"], 2)
        self.assertEqual((pooka["x"], pooka["y"]), pos_before)

        # Pump back up to stage 4 -> POP!
        dig_dug.shoot_or_pump(state)  # -> 3
        res_pop = dig_dug.shoot_or_pump(state)  # -> 4
        self.assertTrue(res_pop["hit"])
        self.assertTrue(res_pop["popped"])
        self.assertFalse(pooka["alive"])
        self.assertIsNone(state["pump"])
        self.assertEqual(state["score"], dig_dug.enemy_pop_points("pooka", 5))
        self.assertFalse(state["stage_cleared"])  # Fygar still alive

        # Deflate completely to 0 clears pump and resumes enemy patrol
        state["px"] = 18
        state["py"] = 8
        state["pdir"] = dig_dug.DIR_RIGHT
        for c in (18, 19, 20):
            dig_dug.set_tile(state, c, 8, dig_dug.TILE_EMPTY)
        fygar["x"] = 20
        fygar["y"] = 8
        dig_dug.shoot_or_pump(state)
        self.assertEqual(fygar["inflate"], 1)
        for _ in range(dig_dug.DEFLATE_TICKS):
            dig_dug.step_world(state)
        self.assertEqual(fygar["inflate"], 0)
        self.assertIsNone(state["pump"])

    def test_pump_blocked_by_dirt_beyond_range_one(self):
        state = dig_dug.new_game()
        state["rocks"] = []
        state["px"] = 10
        state["py"] = 5
        state["pdir"] = dig_dug.DIR_RIGHT
        dig_dug.set_tile(state, 10, 5, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 11, 5, dig_dug.TILE_DIRT)
        dig_dug.set_tile(state, 12, 5, dig_dug.TILE_EMPTY)
        pooka = dig_dug._make_enemy("pooka", 12, 5, dig_dug.DIR_LEFT)
        state["enemies"] = [pooka]

        res = dig_dug.shoot_or_pump(state)
        self.assertFalse(res["hit"])
        self.assertEqual(pooka["inflate"], 0)

    def test_rock_wobble_fall_and_crush_enemies_and_player(self):
        state = dig_dug.new_game()
        state["enemies"] = []
        state["rocks"] = []

        # Place rock at (10, 3) with dirt at (10, 4), open shaft at (10, 5..7), dirt at (10, 8)
        dig_dug.set_tile(state, 10, 3, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 10, 4, dig_dug.TILE_DIRT)
        dig_dug.set_tile(state, 10, 5, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 10, 6, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 10, 7, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 10, 8, dig_dug.TILE_DIRT)

        rock = dig_dug._make_rock(10, 3)
        state["rocks"] = [rock]

        # Resting rock blocks player from walking onto it
        state["px"] = 9
        state["py"] = 3
        dig_dug.set_tile(state, 9, 3, dig_dug.TILE_EMPTY)
        dig_dug.move_player(state, dig_dug.DIR_RIGHT)
        self.assertEqual((state["px"], state["py"]), (9, 3))

        # Place two enemies in the vertical path below the rock (and one off-path)
        e1 = dig_dug._make_enemy("pooka", 10, 5, dig_dug.DIR_LEFT)
        e2 = dig_dug._make_enemy("fygar", 10, 6, dig_dug.DIR_RIGHT)
        e_safe = dig_dug._make_enemy("pooka", 2, 2, dig_dug.DIR_RIGHT)
        # Keep enemies immobilized from patrolling out of shaft by inflating? No, use tick 1..5
        # Instead give them dirt around (10,5) and (10,6) so patrol keeps them in column 10
        state["enemies"] = [e1, e2, e_safe]

        # Player digs under the rock at (10, 4), then steps aside to (9, 4)
        state["px"] = 9
        state["py"] = 4
        dig_dug.set_tile(state, 9, 4, dig_dug.TILE_EMPTY)
        dig_dug.move_player(state, dig_dug.DIR_RIGHT)  # digs (10, 4)
        dig_dug.move_player(state, dig_dug.DIR_LEFT)   # escapes to (9, 4)

        # Tick 1: IDLE -> WOBBLE
        dig_dug.step_world(state)
        self.assertEqual(rock["state"], dig_dug.ROCK_WOBBLE)
        # Wobble ticks down
        for _ in range(dig_dug.ROCK_WOBBLE_TICKS):
            dig_dug.step_world(state)
        self.assertEqual(rock["state"], dig_dug.ROCK_FALLING)

        # Falls through (10, 4), (10, 5) crushing e1, (10, 6) crushing e2, (10, 7), then shatters
        for _ in range(5):
            dig_dug.step_world(state)
        self.assertFalse(e1["alive"])
        self.assertFalse(e2["alive"])
        self.assertTrue(e_safe["alive"])
        self.assertEqual(rock["crushed"], 2)
        # Score = 20 (dig row 4) + 1000 (1st crush) + 2000 (2nd crush) = 3020
        self.assertEqual(state["score"], 3020)

        # Shatter expires
        for _ in range(dig_dug.ROCK_SHATTER_TICKS + 1):
            dig_dug.step_world(state)
        self.assertFalse(rock["alive"])

        # Verify rock crushes player if player stands underneath
        rock2 = dig_dug._make_rock(15, 2)
        dig_dug.set_tile(state, 15, 2, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 15, 3, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 15, 4, dig_dug.TILE_DIRT)
        state["rocks"] = [rock2]
        state["px"] = 15
        state["py"] = 3
        lives_before = state["lives"]
        for _ in range(dig_dug.ROCK_WOBBLE_TICKS + 3):
            dig_dug.step_world(state)
        self.assertEqual(state["lives"], lives_before - 1)

    def test_enemy_patrol_and_deterministic_ghost_phasing(self):
        state = dig_dug.new_game()
        state["rocks"] = []
        # Create isolated tunnel at (3..5, 2) with dirt wall at (6, 2)
        for c in (3, 4, 5):
            dig_dug.set_tile(state, c, 2, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 6, 2, dig_dug.TILE_DIRT)
        pooka = dig_dug._make_enemy("pooka", 4, 2, dig_dug.DIR_RIGHT)
        pooka["mode_timer"] = 3
        state["enemies"] = [pooka]
        state["px"] = 10
        state["py"] = 6

        # Patrol steps stay in open tunnel and reverse at dirt wall
        dig_dug.step_enemy(state, pooka)
        self.assertEqual(pooka["mode"], "patrol")
        self.assertEqual((pooka["x"], pooka["y"]), (5, 2))
        dig_dug.step_enemy(state, pooka)
        self.assertEqual((pooka["x"], pooka["y"]), (4, 2))

        # Mode timer expires -> switches to ghost mode and drifts toward player without erasing dirt
        dig_dug.step_enemy(state, pooka)
        self.assertEqual(pooka["mode"], "ghost")
        dirt_before = dig_dug.get_tile(state, pooka["x"], pooka["y"])
        prev_dist = abs(state["px"] - pooka["x"]) + abs(state["py"] - pooka["y"])
        dig_dug.step_enemy(state, pooka)
        new_dist = abs(state["px"] - pooka["x"]) + abs(state["py"] - pooka["y"])
        self.assertLess(new_dist, prev_dist)
        if dirt_before == dig_dug.TILE_DIRT:
            self.assertEqual(dig_dug.get_tile(state, pooka["x"], pooka["y"]), dig_dug.TILE_DIRT)

    def test_fygar_fire_breath_and_collision(self):
        state = dig_dug.new_game()
        state["rocks"] = []
        state["px"] = 10
        state["py"] = 6
        for c in (8, 9, 10):
            dig_dug.set_tile(state, c, 6, dig_dug.TILE_EMPTY)
        fygar = dig_dug._make_enemy("fygar", 8, 6, dig_dug.DIR_RIGHT)
        fygar["mode_timer"] = 50
        state["enemies"] = [fygar]
        lives0 = state["lives"]

        # Tick 1: starts charging fire
        dig_dug.step_world(state)
        self.assertEqual(fygar["fire_state"], 1)

        # Advance charge ticks -> fires flame covering (9, 6) and (10, 6), hitting player
        for _ in range(dig_dug.FYGAR_CHARGE_TICKS):
            dig_dug.step_world(state)
        self.assertEqual(state["lives"], lives0 - 1)

    def test_enemy_collision_lives_and_game_over(self):
        state = dig_dug.new_game()
        state["rocks"] = []
        state["px"] = 10
        state["py"] = 6
        dig_dug.set_tile(state, 10, 6, dig_dug.TILE_EMPTY)
        dig_dug.set_tile(state, 11, 6, dig_dug.TILE_EMPTY)

        # Inflated enemy is safe to touch
        inf_enemy = dig_dug._make_enemy("pooka", 11, 6, dig_dug.DIR_LEFT)
        inf_enemy["inflate"] = 2
        state["enemies"] = [inf_enemy]
        dig_dug.move_player(state, dig_dug.DIR_RIGHT)
        self.assertEqual(state["lives"], 3)

        # Un-inflated enemy hurts player down to game over
        inf_enemy["inflate"] = 0
        state["lives"] = 1
        state["px"] = 10
        state["py"] = 6
        dig_dug.move_player(state, dig_dug.DIR_RIGHT)
        self.assertEqual(state["lives"], 0)
        self.assertTrue(state["game_over"])
        self.assertEqual(state["reason"], "dead")

    def test_stage_clear_and_advance(self):
        state = dig_dug.new_game(stage=1)
        state["rocks"] = []
        pooka = dig_dug._make_enemy("pooka", 14, 6, dig_dug.DIR_LEFT)
        pooka["inflate"] = 3
        state["enemies"] = [pooka]
        state["px"] = 13
        state["py"] = 6
        state["pdir"] = dig_dug.DIR_RIGHT

        res = dig_dug.shoot_or_pump(state)
        self.assertTrue(res["popped"])
        self.assertTrue(state["stage_cleared"])
        # Pop points + stage clear bonus (500 * 1)
        expected_score = dig_dug.enemy_pop_points("pooka", 6) + 500
        self.assertEqual(state["score"], expected_score)

        dig_dug.advance_stage(state)
        self.assertEqual(state["stage"], 2)
        self.assertFalse(state["stage_cleared"])
        self.assertEqual(state["score"], expected_score)
        self.assertGreaterEqual(len(state["enemies"]), 5)

    def test_incremental_draw_no_per_frame_clear_screen(self):
        state = dig_dug.new_game()
        rendered = {}
        with mock.patch.object(dig_dug, "clear_screen", wraps=display.clear_screen) as m_clear:
            dig_dug._draw_initial_board(state, rendered)
            self.assertEqual(m_clear.call_count, 1)
            dig_dug.move_player(state, dig_dug.DIR_LEFT)
            dig_dug._render_dirty(state, rendered)
            dig_dug.shoot_or_pump(state)
            dig_dug._render_dirty(state, rendered)
            for _ in range(4):
                dig_dug.step_world(state)
                dig_dug._render_dirty(state, rendered)
            self.assertEqual(m_clear.call_count, 1)
        self.assertGreater(display.get_draw_ops(), 20)

    def test_headless_main_smoke_pause_resume_and_exit(self):
        # 1. Move, shoot, pause (BACK), resume (OK), move, pause (BACK), exit (BACK)
        inp.inject_keys([
            inp.KEY_RIGHT,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_OK,
            inp.KEY_DOWN,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ])
        dig_dug.main()
        self.assertGreater(display.get_draw_ops(), 0)

        # 2. Simulate game over -> OK to retry -> BACK x2 to exit
        inp.clear_key_queue()
        display.reset_draw_ops()
        orig_new_game = dig_dug.new_game
        calls = [0]

        def fake_new_game(cols=dig_dug.COLS, rows=dig_dug.ROWS, high_score=0, stage=1):
            st = orig_new_game(cols=cols, rows=rows, high_score=high_score, stage=stage)
            calls[0] += 1
            if calls[0] == 1:
                st["lives"] = 1
                st["enemies"] = [dig_dug._make_enemy("pooka", st["px"] + 1, st["py"], dig_dug.DIR_LEFT)]
            return st

        with mock.patch.object(dig_dug, "new_game", side_effect=fake_new_game):
            # Walk right into enemy for instant game over, OK to retry, BACK+BACK to exit
            inp.inject_keys([inp.KEY_RIGHT, inp.KEY_OK, inp.KEY_BACK, inp.KEY_BACK])
            dig_dug.main()
        self.assertEqual(calls[0], 2)
        self.assertGreater(display.get_draw_ops(), 0)

    def test_source_complies_with_casio_micropython_rules(self):
        src_dir = ROOT / "games" / "dig_dug"
        files = [p for p in sorted(src_dir.glob("*.py")) if p.name != "__init__.py"]
        self.assertTrue(files)
        banned_builtins = {"enumerate", "zip", "reversed", "map", "filter", "frozenset"}
        for p in files:
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, banned_builtins)


if __name__ == "__main__":
    unittest.main()
