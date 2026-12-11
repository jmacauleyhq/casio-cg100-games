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
from games.pacman import main as pacman


class TestPacmanMazeAndMovement(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_maze_integrity_symmetry_power_pellets_and_connectivity(self):
        self.assertEqual(len(pacman.MAZE_TEMPLATE), pacman.ROWS)
        for r in range(pacman.ROWS):
            row_str = pacman.MAZE_TEMPLATE[r]
            self.assertEqual(len(row_str), pacman.COLS)
            self.assertEqual(row_str, row_str[::-1], "Row %d should be symmetric" % r)

        grid, pellets, pac_start = pacman.build_grid()
        self.assertEqual(len(grid), pacman.COLS * pacman.ROWS)
        self.assertEqual(pac_start, pacman.PACMAN_START)

        power_count = 0
        walkable = []
        for r in range(pacman.ROWS):
            for c in range(pacman.COLS):
                t = pacman.get_tile(grid, c, r)
                if t == pacman.TILE_POWER:
                    power_count += 1
                if t != pacman.TILE_WALL and t != pacman.TILE_DOOR and not pacman.is_house_interior(c, r):
                    walkable.append((c, r))
        self.assertEqual(power_count, 4)
        self.assertGreater(pellets, 100)

        # Every corridor cell has >= 2 neighbors (no dead-end traps for ghosts)
        for idx in range(len(walkable)):
            cx, cy = walkable[idx]
            neighbors = 0
            for d in pacman.GHOST_DIR_ORDER:
                nx, ny = pacman.wrap_step(cx, cy, d)
                if pacman.is_walkable_for_ghost(grid, nx, ny, allow_house=False):
                    neighbors += 1
            self.assertGreaterEqual(neighbors, 2, "Dead end at (%d, %d)" % (cx, cy))

        # Single connected component from Pac-Man start
        seen = set([pac_start])
        queue = [pac_start]
        while queue:
            cx, cy = queue.pop(0)
            for d in pacman.GHOST_DIR_ORDER:
                nx, ny = pacman.wrap_step(cx, cy, d)
                if pacman.is_walkable_for_pacman(grid, nx, ny) and (nx, ny) not in seen:
                    seen.add((nx, ny))
                    queue.append((nx, ny))
        self.assertEqual(seen, set(walkable))

    def test_pacman_movement_wall_stop_and_queued_turn_buffering(self):
        state = pacman.new_game()
        # Freeze ghosts inside house for deterministic Pac-Man movement check
        for g in state["ghosts"]:
            g["mode"] = "house"
            g["house_timer"] = 999

        # Start at (10, 15) moving LEFT along row 15
        self.assertEqual(state["pac_pos"], (10, 15))
        # Queue UP while at (10, 15) where row 14 col 10 is a wall '#'
        pacman.queue_direction(state, pacman.DIR_UP)
        res = pacman.step_game(state)
        self.assertTrue(res["active"])
        # Still moved LEFT to (9, 15) and kept UP queued
        self.assertEqual(state["pac_pos"], (9, 15))
        self.assertEqual(state["next_dir"], pacman.DIR_UP)

        # Next step: (9, 14) IS walkable, so queued UP turn executes automatically!
        pacman.step_game(state)
        self.assertEqual(state["pac_pos"], (9, 14))
        self.assertEqual(state["pac_dir"], pacman.DIR_UP)
        self.assertIsNone(state["next_dir"])

        # Continue UP to (9, 13), then (9, 12) is a wall -> stops at (9, 13)
        pacman.step_game(state)
        self.assertEqual(state["pac_pos"], (9, 13))
        pacman.step_game(state)
        self.assertEqual(state["pac_pos"], (9, 13))

    def test_tunnel_wraparound(self):
        state = pacman.new_game()
        for g in state["ghosts"]:
            g["mode"] = "house"
            g["house_timer"] = 999

        state["pac_pos"] = (0, pacman.TUNNEL_ROW)
        state["pac_dir"] = pacman.DIR_LEFT
        pacman.step_game(state)
        self.assertEqual(state["pac_pos"], (pacman.COLS - 1, pacman.TUNNEL_ROW))

        state["pac_dir"] = pacman.DIR_RIGHT
        pacman.step_game(state)
        self.assertEqual(state["pac_pos"], (0, pacman.TUNNEL_ROW))


class TestPacmanPelletsGhostsAndState(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_eating_pellets_power_pellets_and_extra_life(self):
        state = pacman.new_game()
        for g in state["ghosts"]:
            g["mode"] = "house"
            g["house_timer"] = 999

        # Blinky placed outside in scatter mode so power pellet frightens Blinky
        state["ghosts"][0]["mode"] = "scatter"
        state["ghosts"][0]["pos"] = (10, 7)

        init_pellets = state["pellets_left"]
        # Move LEFT from (10, 15) -> (9, 15) which has a regular pellet
        res1 = pacman.step_game(state)
        self.assertTrue(res1["ate_pellet"])
        self.assertFalse(res1["ate_power"])
        self.assertEqual(state["score"], pacman.PELLET_POINTS)
        self.assertEqual(state["pellets_left"], init_pellets - 1)
        self.assertEqual(pacman.get_tile(state["grid"], 9, 15), pacman.TILE_EMPTY)

        # Place Pac-Man adjacent to bottom-left power pellet at (1, 15)
        state["pac_pos"] = (2, 15)
        state["pac_dir"] = pacman.DIR_LEFT
        state["next_dir"] = None
        res2 = pacman.step_game(state)
        self.assertTrue(res2["ate_power"])
        self.assertEqual(state["score"], pacman.PELLET_POINTS + pacman.POWER_POINTS)
        self.assertGreater(state["fright_ticks"], 0)
        self.assertEqual(state["ghosts"][0]["mode"], "frightened")

        # Extra life granted once at EXTRA_LIFE_SCORE
        state["score"] = pacman.EXTRA_LIFE_SCORE - pacman.PELLET_POINTS
        state["pac_pos"] = (8, 15)
        state["pac_dir"] = pacman.DIR_LEFT
        lives_before = state["lives"]
        pacman.step_game(state)
        self.assertEqual(state["lives"], lives_before + 1)
        self.assertTrue(state["extra_life_given"])
        # Eating another pellet does not grant a second extra life
        pacman.step_game(state)
        self.assertEqual(state["lives"], lives_before + 1)

    def test_deterministic_ghost_targets_scatter_and_chase(self):
        state = pacman.new_game()
        state["pac_pos"] = (10, 13)
        state["pac_dir"] = pacman.DIR_RIGHT
        state["ghosts"][0]["pos"] = (5, 5)
        state["ghosts"][3]["pos"] = (5, 5)  # far from (10, 13): d2 = 25+64 = 89 > 64

        for idx in range(4):
            state["ghosts"][idx]["mode"] = "scatter"
            self.assertEqual(
                pacman.ghost_target(state, state["ghosts"][idx]),
                pacman.SCATTER_TARGETS[idx],
            )

        for idx in range(4):
            state["ghosts"][idx]["mode"] = "chase"

        # Blinky -> Pac-Man exact tile
        self.assertEqual(pacman.ghost_target(state, state["ghosts"][0]), (10, 13))
        # Pinky -> 4 tiles ahead of Pac-Man
        self.assertEqual(pacman.ghost_target(state, state["ghosts"][1]), (14, 13))
        # Inky -> reflection of Blinky (5,5) across 2 ahead (12,13) => (19, 21)
        self.assertEqual(pacman.ghost_target(state, state["ghosts"][2]), (19, 21))
        # Clyde far -> Pac-Man; close -> scatter corner (1, 16)
        self.assertEqual(pacman.ghost_target(state, state["ghosts"][3]), (10, 13))
        state["ghosts"][3]["pos"] = (10, 11)  # d2 = 4 <= 64
        self.assertEqual(pacman.ghost_target(state, state["ghosts"][3]), pacman.SCATTER_TARGETS[3])

    def test_ghost_never_reverses_and_frightened_eaten_lifecycle(self):
        rng = random.Random(99)
        state = pacman.new_game()
        blinky = state["ghosts"][0]
        blinky["mode"] = "chase"
        blinky["pos"] = (6, 7)
        blinky["dir"] = pacman.DIR_LEFT
        # At (6, 7), valid neighbors are UP (6,6), DOWN (6,8), RIGHT (7,7=reverse).
        # Must NOT pick RIGHT even if target is to the right!
        state["pac_pos"] = (14, 7)
        d = pacman.choose_ghost_dir(state, blinky, rng=rng)
        self.assertNotEqual(d, pacman.DIR_RIGHT)
        self.assertIn(d, (pacman.DIR_UP, pacman.DIR_DOWN))

        # Frightened eating combo & return to house
        state["fright_ticks"] = 10
        state["ghost_combo"] = 0
        for idx in range(4):
            state["ghosts"][idx]["mode"] = "frightened"
            state["ghosts"][idx]["pos"] = (5, 3)
            state["ghosts"][idx]["dir"] = pacman.DIR_LEFT

        # Put Pac-Man adjacent so step lands on (5, 3) (clear pellet first for clean score check)
        pacman.set_tile(state["grid"], 5, 3, pacman.TILE_EMPTY)
        state["tick"] = 0
        state["pac_pos"] = (6, 3)
        state["pac_dir"] = pacman.DIR_LEFT
        score_before = state["score"]
        res = pacman.step_game(state, rng=rng)
        self.assertEqual(len(res["eaten_ghosts"]), 4)
        self.assertEqual(state["score"], score_before + 200 + 400 + 800 + 1600)
        for idx in range(4):
            self.assertEqual(state["ghosts"][idx]["mode"], "eaten")

        # Simulate eaten ghost returning all the way to house
        for _ in range(50):
            if state["ghosts"][0]["mode"] == "house":
                break
            pacman.step_game(state, rng=rng)
        self.assertEqual(state["ghosts"][0]["mode"], "house")

    def test_global_scatter_chase_schedule_and_fright_expiry(self):
        state = pacman.new_game()
        self.assertEqual(state["global_mode"], "scatter")
        phase_len = state["phase_ticks"]
        # Keep Pac-Man stationary on an empty tile away from Blinky
        state["pac_pos"] = (10, 15)
        state["pac_dir"] = pacman.DIR_NONE
        for g in state["ghosts"]:
            g["mode"] = "house"
            g["house_timer"] = 999
        state["ghosts"][0]["mode"] = "scatter"
        state["ghosts"][0]["pos"] = (19, 1)

        for _ in range(phase_len):
            pacman.step_game(state)
        self.assertEqual(state["global_mode"], "chase")
        self.assertEqual(state["ghosts"][0]["mode"], "chase")

        # Frightened expires back to current global_mode
        state["fright_ticks"] = 2
        state["ghosts"][0]["mode"] = "frightened"
        pacman.step_game(state)
        self.assertEqual(state["fright_ticks"], 1)
        pacman.step_game(state)
        self.assertEqual(state["fright_ticks"], 0)
        self.assertEqual(state["ghosts"][0]["mode"], "chase")

    def test_collision_life_loss_and_game_over(self):
        state = pacman.new_game(lives=2)
        # Eat one pellet first and verify it stays eaten after life loss
        state["pac_pos"] = (10, 15)
        state["pac_dir"] = pacman.DIR_LEFT
        for g in state["ghosts"]:
            g["mode"] = "house"
            g["house_timer"] = 999
        pacman.step_game(state)  # eats (9, 15)
        self.assertEqual(pacman.get_tile(state["grid"], 9, 15), pacman.TILE_EMPTY)

        # Head-on collision with active Blinky
        state["pac_pos"] = (5, 3)
        state["pac_dir"] = pacman.DIR_RIGHT
        state["ghosts"][0]["mode"] = "chase"
        state["ghosts"][0]["pos"] = (6, 3)
        state["ghosts"][0]["dir"] = pacman.DIR_LEFT

        res = pacman.step_game(state)
        self.assertTrue(res["lost_life"])
        self.assertEqual(state["lives"], 1)
        self.assertFalse(state["game_over"])
        self.assertEqual(state["pac_pos"], pacman.PACMAN_START)
        self.assertEqual(pacman.get_tile(state["grid"], 9, 15), pacman.TILE_EMPTY)

        # Second collision causes game over (head-on step into same tile)
        state["pac_pos"] = (5, 3)
        state["pac_dir"] = pacman.DIR_RIGHT
        state["ghosts"][0]["mode"] = "chase"
        state["ghosts"][0]["pos"] = (7, 3)
        state["ghosts"][0]["dir"] = pacman.DIR_LEFT
        res2 = pacman.step_game(state)
        self.assertTrue(res2["lost_life"])
        self.assertEqual(state["lives"], 0)
        self.assertTrue(state["game_over"])
        self.assertEqual(state["reason"], "caught")

    def test_win_round_clear_and_level_progression(self):
        state = pacman.new_game(level=1, score=500, high_score=500, lives=3)
        # Clear all pellets except (9, 15)
        for r in range(pacman.ROWS):
            for c in range(pacman.COLS):
                t = pacman.get_tile(state["grid"], c, r)
                if t in (pacman.TILE_PELLET, pacman.TILE_POWER):
                    pacman.set_tile(state["grid"], c, r, pacman.TILE_EMPTY)
        pacman.set_tile(state["grid"], 9, 15, pacman.TILE_PELLET)
        state["pellets_left"] = 1
        state["pac_pos"] = (10, 15)
        state["pac_dir"] = pacman.DIR_LEFT

        res = pacman.step_game(state)
        self.assertTrue(res["round_cleared"])
        self.assertTrue(state["round_cleared"])
        self.assertFalse(state["game_over"])
        self.assertEqual(state["score"], 500 + pacman.PELLET_POINTS)

        t1 = pacman.tick_interval_ms(1)
        f1 = pacman.frightened_duration(1)
        pacman.advance_level(state)
        self.assertEqual(state["level"], 2)
        self.assertFalse(state["round_cleared"])
        self.assertEqual(state["pellets_left"], state["total_pellets"])
        self.assertEqual(state["lives"], 3)
        self.assertEqual(state["score"], 500 + pacman.PELLET_POINTS)
        self.assertLess(pacman.tick_interval_ms(2), t1)
        self.assertLess(pacman.frightened_duration(2), f1)


class TestPacmanRenderingAndMain(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_incremental_draw_no_per_frame_clear_screen(self):
        state = pacman.new_game()
        with mock.patch.object(pacman, "clear_screen", wraps=display.clear_screen) as m_clear:
            pacman._draw_initial_board(state)
            self.assertEqual(m_clear.call_count, 1)
            for _ in range(6):
                res = pacman.step_game(state)
                pacman._draw_step(state, res)
            self.assertEqual(m_clear.call_count, 1)
        self.assertGreater(display.get_draw_ops(), 50)

    def test_headless_main_smoke_ready_pause_restart_exit(self):
        # 1. Exit straight from Ready prompt with BACK
        inp.inject_keys([inp.KEY_BACK])
        pacman.main()
        self.assertGreater(display.get_draw_ops(), 0)

        # 2. Start -> steer -> Pause -> Resume -> Pause -> Restart -> Exit
        inp.clear_key_queue()
        display.reset_draw_ops()
        with mock.patch.object(pacman, "tick_interval_ms", return_value=0):
            inp.inject_keys([
                inp.KEY_OK,    # Start
                inp.KEY_LEFT,  # Steer
                inp.KEY_BACK,  # Pause
                inp.KEY_OK,    # Resume
                inp.KEY_BACK,  # Pause
                inp.KEY_EXE,   # Restart
                inp.KEY_BACK,  # Exit from Ready prompt
            ])
            pacman.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_headless_main_game_over_retry_and_exit(self):
        inp.clear_key_queue()
        display.reset_draw_ops()

        # Make Pac-Man lose 3 lives rapidly by spawning Blinky on top of Pac-Man
        orig_new_game = pacman.new_game
        orig_game_over = pacman.show_game_over

        def rigged_new_game(**kwargs):
            st = orig_new_game(**kwargs)
            st["lives"] = 1
            st["ghosts"][0]["mode"] = "chase"
            st["ghosts"][0]["pos"] = (8, 15)
            st["ghosts"][0]["dir"] = pacman.DIR_RIGHT
            return st

        def feed_retry_then_exit(title, score_text):
            inp.inject_keys([inp.KEY_OK, inp.KEY_BACK])
            return orig_game_over(title, score_text)

        with mock.patch.object(pacman, "tick_interval_ms", return_value=0), \
             mock.patch.object(pacman, "new_game", side_effect=rigged_new_game), \
             mock.patch.object(pacman, "show_game_over", side_effect=feed_retry_then_exit):
            # OK starts -> instant game over -> show_game_over gets OK (retry) -> BACK exits Ready prompt
            inp.inject_keys([inp.KEY_OK])
            pacman.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_ast_micropython_constraints(self):
        src_path = ROOT / "games" / "pacman" / "main.py"
        src = src_path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(src_path))
        forbidden_builtins = {"enumerate", "zip", "reversed", "map", "filter", "frozenset"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, forbidden_builtins)


if __name__ == "__main__":
    unittest.main()
