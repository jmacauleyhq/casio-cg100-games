import ast
import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path

os.environ["CG100_HEADLESS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import display, input as inp
from games.checkers import rules, main as checkers_main


def _empty_game(turn=rules.PLAYER_1):
    g = rules.create_game()
    g["board"] = [rules.EMPTY] * rules.NUM_SQUARES
    g["turn"] = turn
    g["must_jump_from"] = -1
    g["game_over"] = False
    g["winner"] = 0
    g["p1_count"] = 0
    g["p2_count"] = 0
    return g


class TestCheckersRules(unittest.TestCase):
    def test_initial_board_setup(self):
        g = rules.create_game()
        board = g["board"]
        self.assertEqual(len(board), 64)
        self.assertEqual(g["turn"], rules.PLAYER_1)
        self.assertEqual(g["must_jump_from"], -1)
        self.assertFalse(g["game_over"])
        self.assertEqual(g["winner"], 0)
        self.assertEqual(g["p1_count"], 12)
        self.assertEqual(g["p2_count"], 12)

        for r in range(8):
            for c in range(8):
                piece = board[rules.rc_to_idx(r, c)]
                if (r + c) % 2 == 0:
                    self.assertEqual(piece, rules.EMPTY)
                elif r < 3:
                    self.assertEqual(piece, rules.P2_MAN)
                elif r > 4:
                    self.assertEqual(piece, rules.P1_MAN)
                else:
                    self.assertEqual(piece, rules.EMPTY)

        # Standard opening has 7 legal moves for Player 1
        self.assertEqual(len(rules.get_legal_moves(board, rules.PLAYER_1)), 7)

    def test_simple_diagonal_moves_and_turn_alternation(self):
        g = rules.create_game()
        # P1 moves (5, 0) -> (4, 1)
        f1 = rules.rc_to_idx(5, 0)
        t1 = rules.rc_to_idx(4, 1)
        res1 = rules.apply_move(g, f1, t1)
        self.assertIsNotNone(res1)
        self.assertEqual(res1["captured"], -1)
        self.assertFalse(res1["crowned"])
        self.assertFalse(res1["chain"])
        self.assertEqual(g["board"][f1], rules.EMPTY)
        self.assertEqual(g["board"][t1], rules.P1_MAN)
        self.assertEqual(g["turn"], rules.PLAYER_2)

        # P1 man cannot move backward (4, 1) -> (5, 0) even if it were P1's turn
        self.assertIsNone(rules.apply_move(g, t1, f1))

        # P2 moves (2, 1) -> (3, 0)
        f2 = rules.rc_to_idx(2, 1)
        t2 = rules.rc_to_idx(3, 0)
        res2 = rules.apply_move(g, f2, t2)
        self.assertIsNotNone(res2)
        self.assertEqual(g["board"][f2], rules.EMPTY)
        self.assertEqual(g["board"][t2], rules.P2_MAN)
        self.assertEqual(g["turn"], rules.PLAYER_1)

        # Backward move for P1 man is illegal on P1's turn too
        self.assertIsNone(rules.apply_move(g, t1, f1))

    def test_forced_capture_enforcement(self):
        g = _empty_game(rules.PLAYER_1)
        jumper = rules.rc_to_idx(4, 3)
        victim = rules.rc_to_idx(3, 4)
        other_p1 = rules.rc_to_idx(5, 0)
        g["board"][jumper] = rules.P1_MAN
        g["board"][victim] = rules.P2_MAN
        g["board"][other_p1] = rules.P1_MAN
        rules.check_winner(g)

        legal = rules.get_legal_moves(g["board"], rules.PLAYER_1)
        landing = rules.rc_to_idx(2, 5)
        self.assertEqual(legal, [(jumper, landing, victim)])

        # Other piece has no legal moves while a forced jump exists
        self.assertEqual(
            rules.get_legal_moves_for_piece(g["board"], rules.PLAYER_1, other_p1),
            [],
        )
        # Non-capture step is rejected
        self.assertIsNone(rules.apply_move(g, other_p1, rules.rc_to_idx(4, 1)))
        # Even the jumping piece cannot make a non-jump step
        self.assertIsNone(rules.apply_move(g, jumper, rules.rc_to_idx(3, 2)))

        # Forced capture succeeds
        res = rules.apply_move(g, jumper, landing)
        self.assertIsNotNone(res)
        self.assertEqual(res["captured"], victim)
        self.assertEqual(g["board"][victim], rules.EMPTY)
        self.assertEqual(g["board"][landing], rules.P1_MAN)
        self.assertEqual(g["p2_count"], 0)
        self.assertTrue(g["game_over"])
        self.assertEqual(g["winner"], rules.PLAYER_1)

    def test_multi_jump_chain_continuation(self):
        g = _empty_game(rules.PLAYER_1)
        start = rules.rc_to_idx(6, 1)
        cap1 = rules.rc_to_idx(5, 2)
        mid = rules.rc_to_idx(4, 3)
        cap2 = rules.rc_to_idx(3, 4)
        end = rules.rc_to_idx(2, 5)
        other_p1 = rules.rc_to_idx(6, 5)
        extra_p2 = rules.rc_to_idx(0, 1)

        g["board"][start] = rules.P1_MAN
        g["board"][other_p1] = rules.P1_MAN
        g["board"][cap1] = rules.P2_MAN
        g["board"][cap2] = rules.P2_MAN
        g["board"][extra_p2] = rules.P2_MAN
        rules.check_winner(g)

        # First jump: (6,1) -> (4,3), capturing (5,2)
        res1 = rules.apply_move(g, start, mid)
        self.assertIsNotNone(res1)
        self.assertTrue(res1["chain"])
        self.assertEqual(res1["captured"], cap1)
        self.assertEqual(g["turn"], rules.PLAYER_1)
        self.assertEqual(g["must_jump_from"], mid)
        self.assertEqual(g["board"][cap1], rules.EMPTY)

        # Other piece cannot move during locked multi-jump
        self.assertEqual(
            rules.get_legal_moves_for_piece(
                g["board"], rules.PLAYER_1, other_p1, g["must_jump_from"]
            ),
            [],
        )
        self.assertIsNone(rules.apply_move(g, other_p1, rules.rc_to_idx(5, 6)))

        # Second jump: (4,3) -> (2,5), capturing (3,4)
        res2 = rules.apply_move(g, mid, end)
        self.assertIsNotNone(res2)
        self.assertFalse(res2["chain"])
        self.assertEqual(res2["captured"], cap2)
        self.assertEqual(g["must_jump_from"], -1)
        self.assertEqual(g["turn"], rules.PLAYER_2)
        self.assertEqual(g["board"][end], rules.P1_MAN)
        self.assertEqual(g["p2_count"], 1)
        self.assertFalse(g["game_over"])

    def test_king_promotion_ends_man_chain_and_allows_backward_moves(self):
        # Man jumps onto back rank -> crowns and ends turn immediately
        g = _empty_game(rules.PLAYER_1)
        start = rules.rc_to_idx(2, 1)
        cap1 = rules.rc_to_idx(1, 2)
        promo = rules.rc_to_idx(0, 3)
        # Put another P2 piece that a king COULD jump backward from (0,3) -> (2,5)
        backward_victim = rules.rc_to_idx(1, 4)
        g["board"][start] = rules.P1_MAN
        g["board"][cap1] = rules.P2_MAN
        g["board"][backward_victim] = rules.P2_MAN
        rules.check_winner(g)

        res = rules.apply_move(g, start, promo)
        self.assertIsNotNone(res)
        self.assertTrue(res["crowned"])
        self.assertFalse(res["chain"])
        self.assertEqual(g["board"][promo], rules.P1_KING)
        self.assertEqual(g["must_jump_from"], -1)
        self.assertEqual(g["turn"], rules.PLAYER_2)

        # Now test P2 promotion on row 7 and backward king movement/capture
        g2 = _empty_game(rules.PLAYER_2)
        p2_start = rules.rc_to_idx(6, 1)
        p2_promo = rules.rc_to_idx(7, 0)
        p1_blocker = rules.rc_to_idx(4, 3)
        g2["board"][p2_start] = rules.P2_MAN
        g2["board"][p1_blocker] = rules.P1_MAN
        rules.check_winner(g2)

        res_p2 = rules.apply_move(g2, p2_start, p2_promo)
        self.assertTrue(res_p2["crowned"])
        self.assertEqual(g2["board"][p2_promo], rules.P2_KING)

        # Let P1 move (4,3) -> (3,2), then P2 king moves backward (7,0) -> (6,1)
        self.assertIsNotNone(rules.apply_move(g2, p1_blocker, rules.rc_to_idx(3, 2)))
        res_back = rules.apply_move(g2, p2_promo, p2_start)
        self.assertIsNotNone(res_back)
        self.assertEqual(g2["board"][p2_start], rules.P2_KING)

        # King backward capture test: P1_KING at (2,3) jumps P2_MAN at (3,4) -> (4,5)
        g3 = _empty_game(rules.PLAYER_1)
        k_pos = rules.rc_to_idx(2, 3)
        v_pos = rules.rc_to_idx(3, 4)
        k_land = rules.rc_to_idx(4, 5)
        g3["board"][k_pos] = rules.P1_KING
        g3["board"][v_pos] = rules.P2_MAN
        g3["board"][rules.rc_to_idx(0, 7)] = rules.P2_MAN
        rules.check_winner(g3)
        res_kcap = rules.apply_move(g3, k_pos, k_land)
        self.assertIsNotNone(res_kcap)
        self.assertEqual(res_kcap["captured"], v_pos)
        self.assertEqual(g3["board"][k_land], rules.P1_KING)

    def test_win_by_no_legal_moves(self):
        # P2 has one piece trapped at (0, 1) blocked by P1 pieces at (1, 0) and (1, 2),
        # with (2, 3) occupied so no jump is possible either.
        g = _empty_game(rules.PLAYER_1)
        g["board"][rules.rc_to_idx(0, 1)] = rules.P2_MAN
        g["board"][rules.rc_to_idx(1, 0)] = rules.P1_MAN
        g["board"][rules.rc_to_idx(2, 3)] = rules.P1_MAN
        g["board"][rules.rc_to_idx(2, 1)] = rules.P1_MAN
        rules.check_winner(g)

        # P1 moves (2,1) -> (1,2), completely trapping P2's man at (0,1)
        res = rules.apply_move(g, rules.rc_to_idx(2, 1), rules.rc_to_idx(1, 2))
        self.assertIsNotNone(res)
        self.assertTrue(g["game_over"])
        self.assertEqual(g["winner"], rules.PLAYER_1)
        self.assertEqual(g["p2_count"], 1)


class TestCheckersHeadlessAndBundle(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_ui_state_cancel_and_incremental_redraw(self):
        ui_state = checkers_main.create_ui_state()
        # Cursor starts at (5, 2), which has a P1 piece
        dirty, panel_dirty, res = checkers_main.handle_confirm(ui_state)
        self.assertIsNone(res)
        self.assertTrue(panel_dirty)
        self.assertEqual(ui_state["selected"], rules.rc_to_idx(5, 2))
        self.assertEqual(
            sorted(ui_state["targets"]),
            sorted([rules.rc_to_idx(4, 1), rules.rc_to_idx(4, 3)]),
        )
        self.assertTrue(dirty)

        # BACK cancels selection without opening pause popup
        dirty2, panel_dirty2, open_pause = checkers_main.handle_back(ui_state)
        self.assertFalse(open_pause)
        self.assertTrue(panel_dirty2)
        self.assertEqual(ui_state["selected"], -1)
        self.assertEqual(ui_state["targets"], [])
        self.assertTrue(dirty2)

        # BACK when nothing selected opens pause popup
        _, _, open_pause2 = checkers_main.handle_back(ui_state)
        self.assertTrue(open_pause2)

    def test_move_locked_selector_and_board_flip(self):
        # 1. Selecting piece at (5,2) immediately locks cursor onto a legal target
        ui_state = checkers_main.create_ui_state()
        piece_idx = rules.rc_to_idx(5, 2)
        t_left = rules.rc_to_idx(4, 1)
        t_right = rules.rc_to_idx(4, 3)
        checkers_main.handle_confirm(ui_state)
        self.assertEqual(ui_state["selected"], piece_idx)
        self.assertEqual(ui_state["cursor"], t_left)

        # RIGHT snaps directly to (4,3); LEFT snaps back to (4,1); never leaves legal targets
        checkers_main.move_cursor(ui_state, 0, 1)
        self.assertEqual(ui_state["cursor"], t_right)
        checkers_main.move_cursor(ui_state, 0, -1)
        self.assertEqual(ui_state["cursor"], t_left)
        checkers_main.move_cursor(ui_state, -1, 0)
        self.assertIn(ui_state["cursor"], (t_left, t_right))

        # BACK cancels selection and returns cursor to the piece
        checkers_main.handle_back(ui_state)
        self.assertEqual(ui_state["selected"], -1)
        self.assertEqual(ui_state["cursor"], piece_idx)

        # 2. King with 4 diagonal targets navigates directionally across all 4
        g = _empty_game(rules.PLAYER_1)
        king_pos = rules.rc_to_idx(3, 4)
        g["board"][king_pos] = rules.P1_KING
        g["board"][rules.rc_to_idx(0, 1)] = rules.P2_MAN
        rules.check_winner(g)
        ui_k = checkers_main.create_ui_state(game=g, auto_flip=False)
        ui_k["cursor"] = king_pos
        checkers_main.handle_confirm(ui_k)
        # Visual order: UL=(2,3), UR=(2,5), DL=(4,3), DR=(4,5)
        self.assertEqual(ui_k["cursor"], rules.rc_to_idx(2, 3))
        checkers_main.move_cursor(ui_k, 0, 1)  # RIGHT -> UR
        self.assertEqual(ui_k["cursor"], rules.rc_to_idx(2, 5))
        checkers_main.move_cursor(ui_k, 1, 0)  # DOWN -> DR
        self.assertEqual(ui_k["cursor"], rules.rc_to_idx(4, 5))
        checkers_main.move_cursor(ui_k, 0, -1)  # LEFT -> DL
        self.assertEqual(ui_k["cursor"], rules.rc_to_idx(4, 3))
        checkers_main.move_cursor(ui_k, -1, 0)  # UP -> UL
        self.assertEqual(ui_k["cursor"], rules.rc_to_idx(2, 3))

        # 3. Screen-oriented D-pad movement when board is flipped
        ui_f = checkers_main.create_ui_state(auto_flip=True)
        ui_f["flipped"] = True
        ui_f["cursor"] = rules.rc_to_idx(3, 4)
        # Pressing UP on screen when flipped moves toward higher logical row (3 -> 4)
        checkers_main.move_cursor(ui_f, -1, 0)
        self.assertEqual(ui_f["cursor"], rules.rc_to_idx(4, 4))
        # Pressing RIGHT on screen when flipped moves toward lower logical col (4 -> 3)
        checkers_main.move_cursor(ui_f, 0, 1)
        self.assertEqual(ui_f["cursor"], rules.rc_to_idx(4, 3))

        # 4. Pause popup toggles Auto-Flip via SHIFT
        inp.clear_key_queue()
        inp.inject_keys([inp.KEY_SHIFT, inp.KEY_OK])
        action, af = checkers_main._run_pause_popup(True)
        self.assertEqual(action, "resume")
        self.assertFalse(af)

    def test_headless_main_smoke_move_pause_restart_exit(self):
        # Sequence:
        # 1. Select P1 piece at (5,2) via OK
        # 2. Move cursor UP, RIGHT to (4,3) and place piece via OK
        # 3. Move cursor UP, UP, LEFT to (2,1), select P2 piece via OK
        # 4. Move cursor DOWN, RIGHT to (3,2) and place piece via OK
        # 5. Open Pause popup via BACK, resume via OK
        # 6. Open Pause popup via BACK, restart via EXE
        # 7. Open Pause popup via BACK, exit via BACK
        keys = [
            inp.KEY_OK,
            inp.KEY_UP,
            inp.KEY_RIGHT,
            inp.KEY_OK,
            inp.KEY_UP,
            inp.KEY_UP,
            inp.KEY_LEFT,
            inp.KEY_OK,
            inp.KEY_DOWN,
            inp.KEY_RIGHT,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_EXE,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ]
        inp.inject_keys(keys)

        clear_calls = []
        orig_clear = checkers_main.clear_screen

        def tracked_clear(color=None):
            clear_calls.append(color)
            orig_clear(color)

        checkers_main.clear_screen = tracked_clear
        try:
            checkers_main.main()
        finally:
            checkers_main.clear_screen = orig_clear

        self.assertGreater(display.get_draw_ops(), 0)
        # clear_screen called only on initial start and EXE restart (2 times total),
        # never on cursor movement, piece moves, or resume.
        self.assertEqual(len(clear_calls), 2)

    def test_bundle_validates_and_runs_checkers(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "bundle.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        bundle_path = ROOT / "dist" / "games" / "content" / "checkers.py"
        self.assertTrue(bundle_path.exists())
        code = bundle_path.read_text(encoding="utf-8")
        ast.parse(code)

        # Load and smoke-run the bundled standalone script in headless mode
        spec = importlib.util.spec_from_file_location("bundled_checkers", bundle_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.set_headless(True)
        mod.clear_key_queue()
        mod.inject_keys([
            mod.KEY_OK,
            mod.KEY_UP,
            mod.KEY_RIGHT,
            mod.KEY_OK,
            mod.KEY_BACK,
            mod.KEY_BACK,
        ])
        mod.main()


if __name__ == "__main__":
    unittest.main()
