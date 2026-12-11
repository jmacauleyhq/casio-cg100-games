import os
import sys
import unittest
from pathlib import Path

os.environ["CG100_HEADLESS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import display, input as inp
from games.battleships import rules, main as battleships_main


def _place_standard_fleet(game, start_row=0):
    """Place all 5 ships horizontally on consecutive rows for the active player."""
    for i in range(rules.NUM_SHIPS):
        ok, reason, _ = rules.place_ship_for_active_player(game, start_row + i, 0, True)
        if not ok:
            raise AssertionError("Failed placing ship %d: %s" % (i, reason))


def _setup_battle_game():
    """Return a game dict with both fleets placed and Phase 2 battle active."""
    g = rules.create_game()
    _place_standard_fleet(g, 0)  # P1 ships at rows 0..4, cols 0..len-1
    assert g["phase"] == rules.PHASE_PASS_P2_PLACE
    rules.confirm_privacy_handoff(g)
    _place_standard_fleet(g, 5)  # P2 ships at rows 5..9, cols 0..len-1
    assert g["phase"] == rules.PHASE_PASS_P1_BATTLE
    rules.confirm_privacy_handoff(g)
    assert g["phase"] == rules.PHASE_BATTLE
    assert g["active_player"] == rules.PLAYER_1
    return g


class TestBattleshipsRules(unittest.TestCase):
    def test_fleet_definition_and_initial_state(self):
        self.assertEqual(
            rules.SHIPS,
            (
                ("Carrier", 5),
                ("Battleship", 4),
                ("Cruiser", 3),
                ("Submarine", 3),
                ("Destroyer", 2),
            ),
        )
        g = rules.create_game()
        self.assertEqual(g["phase"], rules.PHASE_PLACE_P1)
        self.assertEqual(g["active_player"], rules.PLAYER_1)
        self.assertFalse(g["game_over"])
        self.assertEqual(g["winner"], 0)
        self.assertEqual(len(g["players"][rules.PLAYER_1]["ships"]), 100)
        self.assertEqual(len(g["players"][rules.PLAYER_2]["ships"]), 100)

    def test_ship_bounds_and_overlap_validation(self):
        p = rules.create_player_state()

        # Carrier (5) horizontal at col 6 -> cols 6,7,8,9,10 (out of bounds)
        ok, reason, _ = rules.validate_placement(p, 0, 0, 6, True)
        self.assertFalse(ok)
        self.assertIn("bounds", reason.lower())
        self.assertFalse(rules.place_ship(p, 0, 0, 6, True))

        # Carrier (5) vertical at row 6 -> rows 6,7,8,9,10 (out of bounds)
        ok_v, reason_v, _ = rules.validate_placement(p, 0, 6, 0, False)
        self.assertFalse(ok_v)
        self.assertIn("bounds", reason_v.lower())

        # Negative coords rejected
        ok_neg, _, _ = rules.validate_placement(p, 0, -1, 0, True)
        self.assertFalse(ok_neg)

        # Valid horizontal Carrier at (2, 2) -> (2,2)..(2,6)
        self.assertTrue(rules.place_ship(p, 0, 2, 2, True))
        self.assertEqual(p["placed_count"], 1)

        # Battleship (4) vertical crossing (2, 4) -> overlaps Carrier
        ok_ov, reason_ov, _ = rules.validate_placement(p, 1, 0, 4, False)
        self.assertFalse(ok_ov)
        self.assertIn("overlap", reason_ov.lower())
        self.assertFalse(rules.place_ship(p, 1, 0, 4, False))

        # Valid vertical Battleship at (0, 0) -> (0,0)..(3,0)
        self.assertTrue(rules.place_ship(p, 1, 0, 0, False))
        self.assertEqual(p["placed_count"], 2)

        # Undo removes Battleship and clears its cells
        self.assertTrue(rules.undo_last_placement(p))
        self.assertEqual(p["placed_count"], 1)
        self.assertEqual(p["ships"][rules.rc_to_idx(0, 0)], 0)
        self.assertIsNone(p["placements"][1])

    def test_placement_and_privacy_handoff_phases(self):
        g = rules.create_game()
        _place_standard_fleet(g, 0)
        self.assertEqual(g["phase"], rules.PHASE_PASS_P2_PLACE)
        self.assertEqual(g["active_player"], rules.PLAYER_2)

        # Cannot fire while on privacy screen
        bad_shot = rules.fire_shot(g, 0, 0)
        self.assertFalse(bad_shot["valid"])

        self.assertTrue(rules.confirm_privacy_handoff(g))
        self.assertEqual(g["phase"], rules.PHASE_PLACE_P2)
        self.assertEqual(g["active_player"], rules.PLAYER_2)

        _place_standard_fleet(g, 5)
        self.assertEqual(g["phase"], rules.PHASE_PASS_P1_BATTLE)
        self.assertEqual(g["active_player"], rules.PLAYER_1)

        self.assertTrue(rules.confirm_privacy_handoff(g))
        self.assertEqual(g["phase"], rules.PHASE_BATTLE)
        self.assertEqual(g["active_player"], rules.PLAYER_1)

    def test_firing_hit_miss_duplicate_and_sunk_detection(self):
        g = _setup_battle_game()

        # P2 has Destroyer (2) at row 9, cols 0..1, and open water at (0, 0)
        miss = rules.fire_shot(g, 0, 0)
        self.assertTrue(miss["valid"])
        self.assertFalse(miss["hit"])
        self.assertFalse(miss["sunk"])
        self.assertFalse(miss["victory"])

        # Duplicate shot at (0, 0) rejected
        dup_miss = rules.fire_shot(g, 0, 0)
        self.assertFalse(dup_miss["valid"])
        self.assertEqual(dup_miss["reason"], "already_shot")

        # Advance turn to P2 via privacy handoff
        self.assertTrue(rules.advance_turn_after_shot(g))
        self.assertEqual(g["phase"], rules.PHASE_PASS_NEXT_TURN)
        self.assertEqual(g["active_player"], rules.PLAYER_2)
        self.assertTrue(rules.confirm_privacy_handoff(g))
        self.assertEqual(g["phase"], rules.PHASE_BATTLE)

        # P2 fires at P1's Destroyer at (4, 0) -> HIT, not sunk
        hit1 = rules.fire_shot(g, 4, 0)
        self.assertTrue(hit1["valid"])
        self.assertTrue(hit1["hit"])
        self.assertFalse(hit1["sunk"])
        self.assertEqual(hit1["ship_name"], "Destroyer")

        # Duplicate hit at (4, 0) rejected
        dup_hit = rules.fire_shot(g, 4, 0)
        self.assertFalse(dup_hit["valid"])
        self.assertEqual(dup_hit["reason"], "already_shot")

        # Back to P1, then back to P2 to sink P1's Destroyer at (4, 1)
        rules.advance_turn_after_shot(g)
        rules.confirm_privacy_handoff(g)
        rules.fire_shot(g, 9, 0)  # P1 hits P2 Destroyer
        rules.advance_turn_after_shot(g)
        rules.confirm_privacy_handoff(g)

        hit2 = rules.fire_shot(g, 4, 1)
        self.assertTrue(hit2["valid"])
        self.assertTrue(hit2["hit"])
        self.assertTrue(hit2["sunk"])
        self.assertEqual(hit2["ship_name"], "Destroyer")
        self.assertFalse(hit2["victory"])
        self.assertTrue(g["players"][rules.PLAYER_1]["sunk"][4])
        self.assertEqual(rules.ships_remaining(g["players"][rules.PLAYER_1]), 4)

    def test_full_fleet_victory_detection(self):
        g = _setup_battle_game()
        # Sink all 5 ships of P2 (placed at rows 5..9, cols 0..len-1)
        total_ship_cells = sum(s[1] for s in rules.SHIPS)
        shots_fired = 0
        last_res = None
        for s_idx in range(rules.NUM_SHIPS):
            r = 5 + s_idx
            slen = rules.SHIPS[s_idx][1]
            for c in range(slen):
                last_res = rules.fire_shot(g, r, c)
                shots_fired += 1
                self.assertTrue(last_res["valid"])
                self.assertTrue(last_res["hit"])
                if shots_fired < total_ship_cells:
                    self.assertFalse(last_res["victory"])

        self.assertIsNotNone(last_res)
        self.assertTrue(last_res["sunk"])
        self.assertTrue(last_res["victory"])
        self.assertTrue(g["game_over"])
        self.assertEqual(g["winner"], rules.PLAYER_1)
        self.assertEqual(g["phase"], rules.PHASE_GAME_OVER)
        self.assertEqual(rules.ships_remaining(g["players"][rules.PLAYER_2]), 0)
        self.assertEqual(g["players"][rules.PLAYER_1]["shots_total"], total_ship_cells)
        self.assertEqual(g["players"][rules.PLAYER_1]["hits_total"], total_ship_cells)


class TestBattleshipsUIAndHeadless(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_rotation_and_incremental_cursor_redraw_no_clear(self):
        ui = battleships_main.create_ui_state()
        battleships_main.draw_active_phase(ui)

        clear_calls = []
        orig_clear = battleships_main.clear_screen

        def tracked_clear(color=None):
            clear_calls.append(color)
            orig_clear(color)

        battleships_main.clear_screen = tracked_clear
        try:
            # Placement cursor movement & rotation must never call clear_screen
            display.reset_draw_ops()
            self.assertTrue(battleships_main.move_cursor(ui, 1, 0))
            self.assertEqual(ui["cursor_r"], 1)
            self.assertEqual(ui["cursor_c"], 0)
            self.assertGreater(display.get_draw_ops(), 0)
            self.assertEqual(len(clear_calls), 0)

            self.assertTrue(battleships_main.rotate_placement(ui))
            self.assertFalse(ui["horizontal"])
            self.assertEqual(len(clear_calls), 0)

            self.assertTrue(battleships_main.rotate_placement(ui))
            self.assertTrue(ui["horizontal"])
            self.assertEqual(len(clear_calls), 0)

            # Switch to Battle phase and verify incremental cursor redraw
            ui_b = battleships_main.create_ui_state(_setup_battle_game())
            battleships_main.draw_active_phase(ui_b)
            clear_calls.clear()

            display.reset_draw_ops()
            self.assertTrue(battleships_main.move_cursor(ui_b, 0, 1))
            ops_move = display.get_draw_ops()
            self.assertEqual(ui_b["cursor_r"], 0)
            self.assertEqual(ui_b["cursor_c"], 1)
            self.assertEqual(len(clear_calls), 0)
            # Only 2 cells + small AIM readout redrawn (far fewer ops than full 200-cell redraw)
            self.assertGreater(ops_move, 0)
            self.assertLess(ops_move, 25)
        finally:
            battleships_main.clear_screen = orig_clear

    def test_privacy_handoff_ui_flow(self):
        ui = battleships_main.create_ui_state()
        # Place P1's 5 ships at rows 0..4 via handle_confirm
        for r in range(5):
            ui["cursor_r"] = r
            ui["cursor_c"] = 0
            res = battleships_main.handle_confirm(ui)
            if r < 4:
                self.assertEqual(res, "placed")
            else:
                self.assertEqual(res, "fleet_complete")

        self.assertEqual(ui["game"]["phase"], rules.PHASE_PASS_P2_PLACE)
        # Confirm handoff to P2 placement
        self.assertEqual(battleships_main.handle_confirm(ui), "handoff_confirmed")
        self.assertEqual(ui["game"]["phase"], rules.PHASE_PLACE_P2)

        # Place P2's 5 ships at rows 0..4
        for r in range(5):
            ui["cursor_r"] = r
            ui["cursor_c"] = 0
            battleships_main.handle_confirm(ui)

        self.assertEqual(ui["game"]["phase"], rules.PHASE_PASS_P1_BATTLE)
        # Confirm handoff to P1 battle
        self.assertEqual(battleships_main.handle_confirm(ui), "handoff_confirmed")
        self.assertEqual(ui["game"]["phase"], rules.PHASE_BATTLE)

        # P1 fires at (0, 0) -> hits P2 Carrier -> shot_pending_pass=True
        self.assertEqual(battleships_main.handle_confirm(ui), "shot_fired")
        self.assertTrue(ui["shot_pending_pass"])
        # D-pad cursor movement locked while awaiting turn pass
        self.assertFalse(battleships_main.move_cursor(ui, 0, 1))

        # Pressing OK transitions to privacy handoff screen for P2
        self.assertEqual(battleships_main.handle_confirm(ui), "pass_turn")
        self.assertEqual(ui["game"]["phase"], rules.PHASE_PASS_NEXT_TURN)
        self.assertEqual(ui["game"]["active_player"], rules.PLAYER_2)

        # Pressing OK reveals P2's battle screen
        self.assertEqual(battleships_main.handle_confirm(ui), "handoff_confirmed")
        self.assertEqual(ui["game"]["phase"], rules.PHASE_BATTLE)
        self.assertEqual(ui["game"]["active_player"], rules.PLAYER_2)

    def test_headless_main_full_game_victory_and_exit(self):
        # Play an entire game through main() via injected keypresses:
        # Both P1 and P2 place all 5 ships vertically in cols 0..4 starting at row 0:
        # Place at (0,0), move RIGHT, place at (0,1), ..., place at (0,4).
        # Then P1 sinks all 17 ship cells of P2 across alternating turns,
        # while P2 fires harmless misses in col 9!
        keys = []

        # P1 places 5 ships vertically at cols 0..4
        keys.append(inp.KEY_EXE)  # Rotate to vertical
        for i in range(5):
            keys.append(inp.KEY_OK)
            if i < 4:
                keys.append(inp.KEY_RIGHT)

        # Privacy screen -> OK for P2 placement
        keys.append(inp.KEY_OK)

        # P2 places 5 ships vertically at cols 0..4
        keys.append(inp.KEY_SHIFT)  # Rotate to vertical
        for i in range(5):
            keys.append(inp.KEY_OK)
            if i < 4:
                keys.append(inp.KEY_RIGHT)

        # Privacy screen -> OK for P1 Battle
        keys.append(inp.KEY_OK)

        # Build list of all 17 P2 ship cells (col 0: len 5, col 1: len 4, col 2: len 3, col 3: len 3, col 4: len 2)
        p1_targets = []
        for col in range(5):
            slen = rules.SHIPS[col][1]
            for row in range(slen):
                p1_targets.append((row, col))

        # P1 cursor starts at (0, 0); P2 cursor starts at (0, 0) and aims at col 9 misses
        p1_r, p1_c = 0, 0
        p2_r, p2_c = 0, 0
        p2_miss_idx = 0

        for t_idx in range(len(p1_targets)):
            tr, tc = p1_targets[t_idx]
            while p1_r < tr:
                keys.append(inp.KEY_DOWN)
                p1_r += 1
            while p1_r > tr:
                keys.append(inp.KEY_UP)
                p1_r -= 1
            while p1_c < tc:
                keys.append(inp.KEY_RIGHT)
                p1_c += 1
            while p1_c > tc:
                keys.append(inp.KEY_LEFT)
                p1_c -= 1
            keys.append(inp.KEY_OK)  # P1 fires

            if t_idx == len(p1_targets) - 1:
                # Final shot -> immediate Victory screen! Press BACK to exit main()
                keys.append(inp.KEY_BACK)
                break

            # P1 confirms pass turn -> Privacy screen -> P2 confirms reveal
            keys.append(inp.KEY_OK)
            keys.append(inp.KEY_OK)

            # P2 aims at col 9, row (p2_miss_idx % 10) or moves down to unique cells in cols 8-9
            mr = p2_miss_idx % 10
            mc = 9 - (p2_miss_idx // 10)
            p2_miss_idx += 1
            while p2_r < mr:
                keys.append(inp.KEY_DOWN)
                p2_r += 1
            while p2_r > mr:
                keys.append(inp.KEY_UP)
                p2_r -= 1
            while p2_c < mc:
                keys.append(inp.KEY_RIGHT)
                p2_c += 1
            while p2_c > mc:
                keys.append(inp.KEY_LEFT)
                p2_c -= 1
            keys.append(inp.KEY_EXE)  # P2 fires with EXE
            # P2 confirms pass turn -> Privacy screen -> P1 confirms reveal
            keys.append(inp.KEY_OK)
            keys.append(inp.KEY_OK)

        inp.inject_keys(keys)
        battleships_main.main()
        self.assertGreater(display.get_draw_ops(), 0)
        # Ensure all injected keys were consumed cleanly
        self.assertEqual(inp.get_key(), inp.KEY_NONE)

    def test_headless_main_undo_pause_resume_restart_exit(self):
        # Place ship, undo with OPTN, open pause (BACK) -> resume (OK),
        # open pause (BACK) -> restart (EXE), open pause (BACK) -> exit (BACK)
        inp.inject_keys([
            inp.KEY_OK,
            inp.KEY_OPTN,
            inp.KEY_BACK,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_EXE,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ])
        battleships_main.main()
        self.assertGreater(display.get_draw_ops(), 0)
        self.assertEqual(inp.get_key(), inp.KEY_NONE)


if __name__ == "__main__":
    unittest.main()
