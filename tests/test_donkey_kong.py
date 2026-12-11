import ast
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
from games.donkey_kong import main as dk


class TestDonkeyKongLogic(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_stage_layouts_are_distinct_and_valid(self):
        s1 = dk.build_stage(1)
        s2 = dk.build_stage(2)
        self.assertNotEqual(s1["name"], s2["name"])
        self.assertNotEqual(s1["kong"]["x"], s2["kong"]["x"])
        self.assertNotEqual(s1["pauline"]["x"], s2["pauline"]["x"])
        self.assertGreaterEqual(len(s1["girders"]), 6)
        self.assertGreaterEqual(len(s2["girders"]), 6)
        self.assertGreaterEqual(len(s1["hammers"]), 1)
        self.assertGreaterEqual(len(s2["hammers"]), 1)
        for st in (s1, s2):
            for lad in st["ladders"]:
                self.assertLess(lad["y_top"], lad["y_bot"])

    def test_girder_gravity_falling_and_landing(self):
        state = dk.new_game(stage_num=2)
        p = state["player"]
        # Place player on Stage 2 L2 Left (idx 2: x=16..176) near the center gap
        g2 = state["stage"]["girders"][2]
        p["x"] = 175.0
        p["y"] = float(dk.girder_y(g2, 175))
        p["grounded"] = True
        p["girder_idx"] = 2

        # Run right off the ledge into the center gap (176..206)
        for _ in range(4):
            dk.step_game(state, inp.KEY_RIGHT)
        self.assertFalse(p["grounded"])

        # Step frames until gravity lands player on L1 (idx 1) below
        for _ in range(30):
            dk.step_game(state)
            if p["grounded"]:
                break
        self.assertTrue(p["grounded"])
        self.assertEqual(p["girder_idx"], 1)
        expected_y = dk.girder_y(state["stage"]["girders"][1], p["x"])
        self.assertEqual(p["y"], float(expected_y))

    def test_slope_tracking_while_running(self):
        state = dk.new_game(stage_num=1)
        state["kong_timer"] = 999
        p = state["player"]
        start_x = p["x"]
        start_y = p["y"]
        for _ in range(45):
            dk.step_game(state, inp.KEY_RIGHT)
        self.assertGreater(p["x"], start_x)
        self.assertTrue(p["grounded"])
        # Stage 1 bottom girder slopes upward toward the right (smaller y)
        self.assertLess(p["y"], start_y)

    def test_jumping_with_ok_and_up_and_barrel_jump_scoring(self):
        state = dk.new_game(stage_num=1)
        state["kong_timer"] = 999
        p = state["player"]
        start_y = p["y"]

        # UP when away from any ladder triggers a jump
        dk.step_game(state, inp.KEY_UP)
        self.assertFalse(p["grounded"])
        self.assertLess(p["y"], start_y)

        # Wait to land back on bottom girder
        for _ in range(25):
            dk.step_game(state)
            if p["grounded"]:
                break
        self.assertTrue(p["grounded"])

        # Place an oncoming barrel on bottom girder right beside player and jump with OK
        g0 = state["stage"]["girders"][0]
        bx = p["x"] + 8.0
        state["barrels"].append({
            "id": 99,
            "x": bx,
            "y": float(dk.girder_y(g0, bx)),
            "vx": 0.0,
            "vy": 0.0,
            "dir": -1,
            "mode": "roll",
            "girder_idx": 0,
            "ladder_idx": -1,
            "jumped": False,
            "roll_frame": 0,
        })

        dk.step_game(state, inp.KEY_OK)
        for _ in range(20):
            dk.step_game(state)
            if p["grounded"]:
                break

        self.assertEqual(state["jumps_scored"], 1)
        self.assertGreaterEqual(state["score"], dk.JUMP_SCORE)

    def test_ladder_climbing_up_and_down(self):
        state = dk.new_game(stage_num=1)
        state["kong_timer"] = 999
        p = state["player"]
        lad0 = state["stage"]["ladders"][0]  # L0 -> L1 at x=140

        # Position near bottom of ladder and climb up
        p["x"] = float(lad0["x"] + 2)
        p["y"] = float(lad0["y_bot"])
        p["grounded"] = True
        p["girder_idx"] = lad0["g_bot"]

        for _ in range(3):
            dk.step_game(state, inp.KEY_UP)
        self.assertTrue(p["on_ladder"])
        self.assertEqual(p["x"], float(lad0["x"]))

        # Mid-ladder horizontal input should not walk off into mid-air
        dk.step_game(state, inp.KEY_LEFT)
        self.assertTrue(p["on_ladder"])

        for _ in range(25):
            dk.step_game(state, inp.KEY_UP)
            if p["grounded"]:
                break
        self.assertFalse(p["on_ladder"])
        self.assertTrue(p["grounded"])
        self.assertEqual(p["girder_idx"], lad0["g_top"])
        self.assertEqual(p["y"], float(lad0["y_top"]))

        # Climb back down with KEY_DOWN
        dk.step_game(state, inp.KEY_DOWN)
        self.assertTrue(p["on_ladder"])
        for _ in range(25):
            dk.step_game(state, inp.KEY_DOWN)
            if p["grounded"]:
                break
        self.assertFalse(p["on_ladder"])
        self.assertTrue(p["grounded"])
        self.assertEqual(p["girder_idx"], lad0["g_bot"])
        self.assertEqual(p["y"], float(lad0["y_bot"]))

    def test_barrel_spawning_rolling_dropping_and_oil_drum_despawn(self):
        rng = random.Random(1)
        state = dk.new_game(stage_num=1, rng=rng)
        state["kong_timer"] = 1
        dk.step_game(state)
        self.assertEqual(len(state["barrels"]), 1)
        self.assertGreater(state["kong_throw_anim"], 0)

        # Verify barrel rolls down L5 and eventually drops off edge onto L4
        b = state["barrels"][0]
        saw_fall = False
        saw_l4 = False
        for _ in range(250):
            # Keep RNG deterministic so barrel rolls off L5 edge if needed
            state["kong_timer"] = 999
            dk.step_game(state)
            if not state["barrels"]:
                break
            if b["mode"] == "fall":
                saw_fall = True
            if b["girder_idx"] == 4:
                saw_l4 = True
                break
        self.assertTrue(saw_fall or saw_l4)
        self.assertTrue(saw_l4)
        self.assertEqual(b["dir"], -1)  # L4 slopes down-left

        # Test oil drum despawn on L0
        g0 = state["stage"]["girders"][0]
        drum_x = state["stage"]["drums"][0]["x"]
        state["barrels"] = [{
            "id": 77,
            "x": float(drum_x + 12),
            "y": float(dk.girder_y(g0, drum_x + 12)),
            "vx": 0.0,
            "vy": 0.0,
            "dir": -1,
            "mode": "roll",
            "girder_idx": 0,
            "ladder_idx": -1,
            "jumped": False,
            "roll_frame": 0,
        }]
        for _ in range(15):
            dk.step_game(state)
        self.assertEqual(len(state["barrels"]), 0)

        # Cap at MAX_BARRELS
        state["barrels"] = []
        for _ in range(dk.MAX_BARRELS + 3):
            dk.spawn_barrel(state)
        self.assertEqual(len(state["barrels"]), dk.MAX_BARRELS)

    def test_hammer_pickup_smashes_barrels_and_blocks_climbing(self):
        state = dk.new_game(stage_num=1)
        state["kong_timer"] = 999
        p = state["player"]
        ham = state["stage"]["hammers"][0]
        g1 = state["stage"]["girders"][1]

        # Move player onto hammer pickup on L1
        p["x"] = float(ham["x"])
        p["y"] = float(dk.girder_y(g1, ham["x"]))
        p["girder_idx"] = 1
        p["grounded"] = True

        # Place barrel directly in front of player
        state["barrels"].append({
            "id": 55,
            "x": float(ham["x"] + 6),
            "y": float(dk.girder_y(g1, ham["x"] + 6)),
            "vx": 0.0,
            "vy": 0.0,
            "dir": -1,
            "mode": "roll",
            "girder_idx": 1,
            "ladder_idx": -1,
            "jumped": False,
            "roll_frame": 0,
        })

        ev = dk.step_game(state)
        self.assertFalse(ham["active"])
        self.assertGreater(p["hammer_timer"], 0)
        self.assertEqual(state["barrels_smashed"], 1)
        self.assertEqual(len(state["barrels"]), 0)
        self.assertGreaterEqual(state["score"], dk.SMASH_SCORE)
        self.assertFalse(ev["lost_life"])

        # While holding hammer, player cannot grab a ladder
        lad = state["stage"]["ladders"][2]  # L1 -> L2
        p["x"] = float(lad["x"])
        p["y"] = float(lad["y_bot"])
        dk.step_game(state, inp.KEY_UP)
        self.assertFalse(p["on_ladder"])

    def test_barrel_collision_loses_lives_until_game_over(self):
        state = dk.new_game(stage_num=1)
        state["kong_timer"] = 999
        for expected_lives in (2, 1, 0):
            p = state["player"]
            g0 = state["stage"]["girders"][0]
            state["barrels"] = [{
                "id": 10 + expected_lives,
                "x": p["x"],
                "y": float(dk.girder_y(g0, p["x"])),
                "vx": 0.0,
                "vy": 0.0,
                "dir": -1,
                "mode": "roll",
                "girder_idx": 0,
                "ladder_idx": -1,
                "jumped": False,
                "roll_frame": 0,
            }]
            p["invuln_timer"] = 0
            ev = dk.step_game(state)
            self.assertTrue(ev["lost_life"])
            self.assertEqual(state["lives"], expected_lives)

        self.assertTrue(state["game_over"])
        self.assertFalse(ev["alive"])

    def test_goal_reached_and_stage_progression(self):
        state = dk.new_game(stage_num=1)
        state["kong_timer"] = 999
        p = state["player"]
        pauline = state["stage"]["pauline"]

        # Place player at Pauline's goal platform
        p["x"] = float(pauline["x"] + 6)
        p["y"] = float(pauline["y"])
        p["grounded"] = True
        p["girder_idx"] = state["stage"]["goal_girder"]
        bonus_before = state["bonus_points"]

        ev = dk.step_game(state)
        self.assertTrue(ev["stage_cleared"])
        self.assertTrue(state["stage_cleared"])
        self.assertEqual(state["score"], dk.STAGE_CLEAR_BONUS + bonus_before - 0)

        saved_score = state["score"]
        saved_lives = state["lives"]
        dk.advance_stage(state)
        self.assertEqual(state["stage_num"], 2)
        self.assertFalse(state["stage_cleared"])
        self.assertEqual(state["score"], saved_score)
        self.assertEqual(state["lives"], saved_lives)
        self.assertEqual(state["stage"]["name"], "FACTORY RIVETS")

    def test_incremental_render_never_clears_screen_per_frame(self):
        state = dk.new_game(stage_num=1)
        with mock.patch.object(dk, "clear_screen", wraps=display.clear_screen) as m_clear:
            prev = dk.draw_full_scene(state)
            self.assertEqual(m_clear.call_count, 1)
            for _ in range(10):
                dk.step_game(state, inp.KEY_RIGHT)
                prev = dk.render_frame(state, prev)
            self.assertEqual(m_clear.call_count, 1)
        self.assertGreater(display.get_draw_ops(), 20)

    def test_headless_main_pause_resume_and_exit_smoke(self):
        # Move right, jump, pause (BACK), resume (OK), pause (BACK), exit (BACK)
        inp.inject_keys([
            inp.KEY_RIGHT,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_OK,
            inp.KEY_LEFT,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ])
        dk.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_kong_collision_and_stage2_barrel_flow(self):
        state = dk.new_game(stage_num=2)
        state["kong_timer"] = 1
        dk.step_game(state)
        self.assertEqual(len(state["barrels"]), 1)
        b = state["barrels"][0]
        self.assertEqual(b["dir"], -1)  # Stage 2 Kong throws left

        # Touching Kong costs a life when invuln_timer == 0
        p = state["player"]
        kong = state["stage"]["kong"]
        p["x"] = float(kong["x"])
        p["y"] = float(kong["y"])
        p["grounded"] = True
        p["girder_idx"] = kong["girder_idx"]
        p["invuln_timer"] = 0
        ev = dk.step_game(state)
        self.assertTrue(ev["lost_life"])
        self.assertEqual(state["lives"], dk.INITIAL_LIVES - 1)

    def test_headless_main_game_over_retry_and_exit(self):
        orig_new_game = dk.new_game
        calls = {"n": 0}

        def custom_new_game(*args, **kwargs):
            calls["n"] += 1
            st = orig_new_game(*args, **kwargs)
            if calls["n"] == 1:
                st["lives"] = 1
                g0 = st["stage"]["girders"][0]
                st["barrels"] = [{
                    "id": 1,
                    "x": st["player"]["x"],
                    "y": float(dk.girder_y(g0, st["player"]["x"])),
                    "vx": 0.0,
                    "vy": 0.0,
                    "dir": -1,
                    "mode": "roll",
                    "girder_idx": 0,
                    "ladder_idx": -1,
                    "jumped": False,
                    "roll_frame": 0,
                }]
            return st

        # Frame 1 (KEY_DOWN away from ladder) loses last life -> show_game_over gets KEY_OK (retry) ->
        # second game gets KEY_BACK (pause) + KEY_BACK (exit).
        inp.inject_keys([inp.KEY_DOWN, inp.KEY_OK, inp.KEY_BACK, inp.KEY_BACK])
        with mock.patch.object(dk, "FRAME_MS", 0):
            with mock.patch.object(dk, "new_game", side_effect=custom_new_game):
                dk.main()
        self.assertEqual(calls["n"], 2)

    def test_casio_micropython_ast_and_builtin_compliance(self):
        game_dir = ROOT / "games" / "donkey_kong"
        forbidden = {
            "typing", "dataclasses", "enum", "abc", "pathlib", "collections",
            "pygame", "functools", "itertools", "re", "json", "copy",
        }
        unsupported_builtins = {"enumerate", "zip", "reversed", "map", "filter", "frozenset"}

        py_files = [p for p in sorted(game_dir.glob("*.py")) if p.name != "__init__.py"]
        self.assertTrue(py_files)
        for py_file in py_files:
            code = py_file.read_text(encoding="utf-8")
            tree = ast.parse(code, filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        self.assertNotIn(a.name.split(".")[0], forbidden)
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    self.assertNotIn((node.module or "").split(".")[0], forbidden)
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, unsupported_builtins)


if __name__ == "__main__":
    unittest.main()
