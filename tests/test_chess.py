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
from games.chess import rules, main as chess_main


def _empty_state(turn=rules.SIDE_WHITE):
    st = rules.create_game()
    st["board"] = [rules.EMPTY] * 64
    st["turn"] = turn
    st["castling"] = 0
    st["ep_idx"] = -1
    st["halfmove"] = 0
    st["fullmove"] = 1
    return st


def _place(st, sq, piece):
    st["board"][rules.sq_to_idx(sq)] = piece


class TestChessRules(unittest.TestCase):
    def test_coordinates_and_initial_position(self):
        self.assertEqual(rules.sq_to_idx("a8"), 0)
        self.assertEqual(rules.sq_to_idx("h8"), 7)
        self.assertEqual(rules.sq_to_idx("e2"), 52)
        self.assertEqual(rules.sq_to_idx("e4"), 36)
        self.assertEqual(rules.sq_to_idx("h1"), 63)
        self.assertEqual(rules.idx_to_sq(0), "a8")
        self.assertEqual(rules.idx_to_sq(52), "e2")
        self.assertEqual(rules.idx_to_sq(63), "h1")
        with self.assertRaises(ValueError):
            rules.sq_to_idx("z9")

        st = rules.create_game()
        self.assertEqual(len(st["board"]), 64)
        self.assertEqual(st["turn"], rules.SIDE_WHITE)
        self.assertEqual(st["castling"], rules.CASTLE_ALL)
        self.assertEqual(len(rules.get_legal_moves(st)), 20)

        self.assertTrue(rules.make_move(st, "e2", "e4"))
        self.assertEqual(st["turn"], rules.SIDE_BLACK)
        self.assertEqual(st["last_move_str"], "e2-e4")
        self.assertEqual(len(rules.get_legal_moves(st)), 20)

    def test_piece_movements_all_types(self):
        # Pawn 1 & 2 square push, blocked push, diagonal capture
        st = _empty_state(rules.SIDE_WHITE)
        _place(st, "e1", rules.WK)
        _place(st, "e8", rules.BK)
        _place(st, "d2", rules.WP)
        _place(st, "e3", rules.BP)
        _place(st, "c3", rules.BP)
        dests = sorted(rules.idx_to_sq(i) for i in rules.get_legal_destinations(st, rules.sq_to_idx("d2")))
        self.assertEqual(dests, ["c3", "d3", "d4", "e3"])

        # Knight jump over pieces
        st = rules.create_game()
        dests_n = sorted(rules.idx_to_sq(i) for i in rules.get_legal_destinations(st, rules.sq_to_idx("g1")))
        self.assertEqual(dests_n, ["f3", "h3"])

        # Bishop, Rook, Queen sliding & blocking
        st = _empty_state(rules.SIDE_WHITE)
        _place(st, "a1", rules.WK)
        _place(st, "h8", rules.BK)
        _place(st, "d4", rules.WB)
        _place(st, "f6", rules.BP)
        _place(st, "b2", rules.WP)
        b_dests = sorted(rules.idx_to_sq(i) for i in rules.get_legal_destinations(st, rules.sq_to_idx("d4")))
        self.assertEqual(b_dests, ["a7", "b6", "c3", "c5", "e3", "e5", "f2", "f6", "g1"])

        st = _empty_state(rules.SIDE_WHITE)
        _place(st, "a1", rules.WK)
        _place(st, "h8", rules.BK)
        _place(st, "d4", rules.WR)
        _place(st, "d6", rules.BP)
        _place(st, "f4", rules.WP)
        r_dests = sorted(rules.idx_to_sq(i) for i in rules.get_legal_destinations(st, rules.sq_to_idx("d4")))
        self.assertEqual(r_dests, ["a4", "b4", "c4", "d1", "d2", "d3", "d5", "d6", "e4"])

        st = _empty_state(rules.SIDE_WHITE)
        _place(st, "a2", rules.WK)
        _place(st, "h7", rules.BK)
        _place(st, "d4", rules.WQ)
        q_dests = rules.get_legal_destinations(st, rules.sq_to_idx("d4"))
        # 7 (rank 4) + 7 (file d) + 7 (a1-h8 diag) + 6 (g1-a7 diag) = 27
        self.assertEqual(len(q_dests), 27)

    def test_pins_and_self_check_prevention(self):
        # White rook on e2 is pinned to White king on e1 by Black rook on e8
        st = _empty_state(rules.SIDE_WHITE)
        _place(st, "e1", rules.WK)
        _place(st, "e2", rules.WR)
        _place(st, "e8", rules.BR)
        _place(st, "a8", rules.BK)
        r_dests = sorted(rules.idx_to_sq(i) for i in rules.get_legal_destinations(st, rules.sq_to_idx("e2")))
        # Can only move along e-file (e3..e8), cannot move horizontally
        self.assertEqual(r_dests, ["e3", "e4", "e5", "e6", "e7", "e8"])
        self.assertFalse(rules.make_move(st, "e2", "d2"))

        # King cannot capture a protected piece or walk into check
        st2 = _empty_state(rules.SIDE_WHITE)
        _place(st2, "e1", rules.WK)
        _place(st2, "e2", rules.BP)
        _place(st2, "d3", rules.BP)  # protects e2
        _place(st2, "a8", rules.BK)
        k_dests = sorted(rules.idx_to_sq(i) for i in rules.get_legal_destinations(st2, rules.sq_to_idx("e1")))
        self.assertEqual(k_dests, ["d2", "f2"])
        self.assertNotIn("e2", k_dests)
        self.assertNotIn("d1", k_dests)
        self.assertNotIn("f1", k_dests)

    def test_castling_valid_and_restrictions(self):
        # White kingside & queenside castling available
        st = _empty_state(rules.SIDE_WHITE)
        _place(st, "e1", rules.WK)
        _place(st, "h1", rules.WR)
        _place(st, "a1", rules.WR)
        _place(st, "e8", rules.BK)
        st["castling"] = rules.CASTLE_WK | rules.CASTLE_WQ
        k_dests = rules.get_legal_destinations(st, rules.sq_to_idx("e1"))
        self.assertIn(rules.sq_to_idx("g1"), k_dests)
        self.assertIn(rules.sq_to_idx("c1"), k_dests)

        # Even if b1 is attacked by Black rook on b8, White can still castle queenside!
        _place(st, "b8", rules.BR)
        k_dests = rules.get_legal_destinations(st, rules.sq_to_idx("e1"))
        self.assertIn(rules.sq_to_idx("c1"), k_dests)
        _place(st, "b8", rules.EMPTY)

        # Execute kingside castling
        st_oo = _empty_state(rules.SIDE_WHITE)
        _place(st_oo, "e1", rules.WK)
        _place(st_oo, "h1", rules.WR)
        _place(st_oo, "e8", rules.BK)
        st_oo["castling"] = rules.CASTLE_WK
        self.assertTrue(rules.make_move(st_oo, "e1", "g1"))
        self.assertEqual(st_oo["board"][rules.sq_to_idx("g1")], rules.WK)
        self.assertEqual(st_oo["board"][rules.sq_to_idx("f1")], rules.WR)
        self.assertEqual(st_oo["board"][rules.sq_to_idx("h1")], rules.EMPTY)
        self.assertEqual(st_oo["castling"], 0)
        self.assertEqual(st_oo["last_move_str"], "O-O")

        # Execute Black queenside castling
        st_ooo = _empty_state(rules.SIDE_BLACK)
        _place(st_ooo, "e8", rules.BK)
        _place(st_ooo, "a8", rules.BR)
        _place(st_ooo, "e1", rules.WK)
        st_ooo["castling"] = rules.CASTLE_BQ
        self.assertTrue(rules.make_move(st_ooo, "e8", "c8"))
        self.assertEqual(st_ooo["board"][rules.sq_to_idx("c8")], rules.BK)
        self.assertEqual(st_ooo["board"][rules.sq_to_idx("d8")], rules.BR)
        self.assertEqual(st_ooo["board"][rules.sq_to_idx("a8")], rules.EMPTY)
        self.assertEqual(st_ooo["last_move_str"], "O-O-O")

        # Blocked by piece in between
        st_blk = _empty_state(rules.SIDE_WHITE)
        _place(st_blk, "e1", rules.WK)
        _place(st_blk, "h1", rules.WR)
        _place(st_blk, "f1", rules.WB)
        _place(st_blk, "e8", rules.BK)
        st_blk["castling"] = rules.CASTLE_WK
        self.assertFalse(rules.make_move(st_blk, "e1", "g1"))

        # Blocked when king is in check
        st_chk = _empty_state(rules.SIDE_WHITE)
        _place(st_chk, "e1", rules.WK)
        _place(st_chk, "h1", rules.WR)
        _place(st_chk, "e7", rules.BR)
        _place(st_chk, "a8", rules.BK)
        st_chk["castling"] = rules.CASTLE_WK
        self.assertFalse(rules.make_move(st_chk, "e1", "g1"))

        # Blocked when passing through attacked square (f1)
        st_thru = _empty_state(rules.SIDE_WHITE)
        _place(st_thru, "e1", rules.WK)
        _place(st_thru, "h1", rules.WR)
        _place(st_thru, "f7", rules.BR)
        _place(st_thru, "a8", rules.BK)
        st_thru["castling"] = rules.CASTLE_WK
        self.assertFalse(rules.make_move(st_thru, "e1", "g1"))

        # Blocked when landing square (g1) is attacked
        st_land = _empty_state(rules.SIDE_WHITE)
        _place(st_land, "e1", rules.WK)
        _place(st_land, "h1", rules.WR)
        _place(st_land, "g7", rules.BR)
        _place(st_land, "a8", rules.BK)
        st_land["castling"] = rules.CASTLE_WK
        self.assertFalse(rules.make_move(st_land, "e1", "g1"))

        # Rights lost when rook moves or rook is captured on corner square
        st_rights = _empty_state(rules.SIDE_WHITE)
        _place(st_rights, "e1", rules.WK)
        _place(st_rights, "h1", rules.WR)
        _place(st_rights, "a1", rules.WR)
        _place(st_rights, "e8", rules.BK)
        _place(st_rights, "b2", rules.BB)
        st_rights["castling"] = rules.CASTLE_WK | rules.CASTLE_WQ
        self.assertTrue(rules.make_move(st_rights, "h1", "h2"))
        self.assertEqual(st_rights["castling"] & rules.CASTLE_WK, 0)
        self.assertEqual(st_rights["castling"] & rules.CASTLE_WQ, rules.CASTLE_WQ)
        # Black captures a1 rook -> loses CASTLE_WQ
        self.assertTrue(rules.make_move(st_rights, "b2", "a1"))
        self.assertEqual(st_rights["castling"] & rules.CASTLE_WQ, 0)

    def test_en_passant_capture_expiration_and_horizontal_pin(self):
        # Standard White en passant
        st = _empty_state(rules.SIDE_WHITE)
        _place(st, "e1", rules.WK)
        _place(st, "e8", rules.BK)
        _place(st, "e5", rules.WP)
        _place(st, "d7", rules.BP)
        st["turn"] = rules.SIDE_BLACK
        self.assertTrue(rules.make_move(st, "d7", "d5"))
        self.assertEqual(st["ep_idx"], rules.sq_to_idx("d6"))
        self.assertTrue(rules.make_move(st, "e5", "d6"))
        self.assertEqual(st["board"][rules.sq_to_idx("d6")], rules.WP)
        self.assertEqual(st["board"][rules.sq_to_idx("d5")], rules.EMPTY)
        self.assertEqual(st["captured_b"], [rules.BP])
        self.assertEqual(st["ep_idx"], -1)

        # Expiration if not taken immediately
        st_exp = _empty_state(rules.SIDE_BLACK)
        _place(st_exp, "e1", rules.WK)
        _place(st_exp, "a8", rules.BK)
        _place(st_exp, "e5", rules.WP)
        _place(st_exp, "d7", rules.BP)
        self.assertTrue(rules.make_move(st_exp, "d7", "d5"))
        self.assertEqual(st_exp["ep_idx"], rules.sq_to_idx("d6"))
        self.assertTrue(rules.make_move(st_exp, "e1", "d1"))  # White passes up ep
        self.assertEqual(st_exp["ep_idx"], -1)
        self.assertTrue(rules.make_move(st_exp, "a8", "b8"))
        self.assertFalse(rules.make_move(st_exp, "e5", "d6"))

        # Horizontal pin edge case: WK on a5, WP on d5, BP pushes c7-c5, BR on h5
        st_pin = _empty_state(rules.SIDE_BLACK)
        _place(st_pin, "a5", rules.WK)
        _place(st_pin, "d5", rules.WP)
        _place(st_pin, "c7", rules.BP)
        _place(st_pin, "h5", rules.BR)
        _place(st_pin, "e8", rules.BK)
        self.assertTrue(rules.make_move(st_pin, "c7", "c5"))
        self.assertFalse(rules.make_move(st_pin, "d5", "c6"))

    def test_pawn_promotion_all_pieces(self):
        for promo, expected in (
            (0, rules.WQ),  # default Queen
            (rules.P_QUEEN, rules.WQ),
            (rules.P_ROOK, rules.WR),
            (rules.P_BISHOP, rules.WB),
            (rules.P_KNIGHT, rules.WN),
        ):
            st = _empty_state(rules.SIDE_WHITE)
            _place(st, "e1", rules.WK)
            _place(st, "a8", rules.BK)
            _place(st, "e7", rules.WP)
            self.assertTrue(rules.is_promotion_move(st, rules.sq_to_idx("e7"), rules.sq_to_idx("e8")))
            self.assertTrue(rules.make_move(st, "e7", "e8", promo))
            self.assertEqual(st["board"][rules.sq_to_idx("e8")], expected)

        # Black promotion to Knight with capture
        st_b = _empty_state(rules.SIDE_BLACK)
        _place(st_b, "h1", rules.WK)
        _place(st_b, "e8", rules.BK)
        _place(st_b, "b2", rules.BP)
        _place(st_b, "a1", rules.WR)
        self.assertTrue(rules.make_move(st_b, "b2", "a1", rules.P_KNIGHT))
        self.assertEqual(st_b["board"][rules.sq_to_idx("a1")], rules.BN)

    def test_fools_mate_and_scholars_mate(self):
        # Fool's Mate: 1. f3 e5 2. g4 Qh4#
        st = rules.create_game()
        for f, t in (("f2", "f3"), ("e7", "e5"), ("g2", "g4"), ("d8", "h4")):
            self.assertTrue(rules.make_move(st, f, t))
        self.assertTrue(rules.is_in_check(st, rules.SIDE_WHITE))
        self.assertTrue(rules.is_checkmate(st))
        self.assertEqual(st["status"], rules.STATUS_CHECKMATE)
        self.assertEqual(st["winner"], rules.SIDE_BLACK)
        self.assertTrue(rules.is_game_over(st))

        # Scholar's Mate: 1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7#
        st2 = rules.create_game()
        for f, t in (
            ("e2", "e4"), ("e7", "e5"),
            ("f1", "c4"), ("b8", "c6"),
            ("d1", "h5"), ("g8", "f6"),
            ("h5", "f7"),
        ):
            self.assertTrue(rules.make_move(st2, f, t))
        self.assertTrue(rules.is_checkmate(st2))
        self.assertEqual(st2["status"], rules.STATUS_CHECKMATE)
        self.assertEqual(st2["winner"], rules.SIDE_WHITE)

    def test_stalemate_insufficient_material_and_fifty_move_draw(self):
        # Stalemate: Black king a8, White queen b6, White king c6 -> Black to move
        st_stale = _empty_state(rules.SIDE_BLACK)
        _place(st_stale, "a8", rules.BK)
        _place(st_stale, "b6", rules.WQ)
        _place(st_stale, "c6", rules.WK)
        rules.refresh_status(st_stale)
        self.assertFalse(rules.is_in_check(st_stale))
        self.assertTrue(rules.is_stalemate(st_stale))
        self.assertEqual(st_stale["status"], rules.STATUS_STALEMATE)
        self.assertEqual(st_stale["winner"], 0)

        # Insufficient material: K vs K, K+B vs K, K+N vs K
        st_kk = _empty_state()
        _place(st_kk, "e1", rules.WK)
        _place(st_kk, "e8", rules.BK)
        self.assertTrue(rules.is_insufficient_material(st_kk))

        st_kbk = _empty_state()
        _place(st_kbk, "e1", rules.WK)
        _place(st_kbk, "c1", rules.WB)
        _place(st_kbk, "e8", rules.BK)
        self.assertTrue(rules.is_insufficient_material(st_kbk))

        st_knk = _empty_state()
        _place(st_knk, "e1", rules.WK)
        _place(st_knk, "b8", rules.BN)
        _place(st_knk, "e8", rules.BK)
        self.assertTrue(rules.is_insufficient_material(st_knk))

        # K+R vs K is NOT insufficient material
        st_krk = _empty_state()
        _place(st_krk, "e1", rules.WK)
        _place(st_krk, "a1", rules.WR)
        _place(st_krk, "e8", rules.BK)
        self.assertFalse(rules.is_insufficient_material(st_krk))

        # 50-move draw (halfmove >= 100)
        st_50 = _empty_state(rules.SIDE_WHITE)
        _place(st_50, "e1", rules.WK)
        _place(st_50, "a1", rules.WR)
        _place(st_50, "e8", rules.BK)
        st_50["halfmove"] = 99
        self.assertTrue(rules.make_move(st_50, "a1", "a2"))
        self.assertEqual(st_50["halfmove"], 100)
        self.assertTrue(rules.is_fifty_move_draw(st_50))
        self.assertEqual(st_50["status"], rules.STATUS_DRAW_50)


class TestChessHeadlessAndBundle(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_headless_main_move_and_pause_exit(self):
        # Initial cursor is on e2.
        # OK selects e2 -> UP x2 moves to e4 -> OK plays e2-e4 ->
        # BACK opens pause menu -> OK resumes -> BACK opens pause menu -> BACK exits.
        inp.inject_keys([
            inp.KEY_OK,
            inp.KEY_UP,
            inp.KEY_UP,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_OK,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ])
        chess_main.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_headless_no_full_screen_clear_during_play(self):
        clear_calls = []
        orig_clear = chess_main.clear_screen

        def tracked_clear(color=None):
            clear_calls.append(color)
            orig_clear(color)

        chess_main.clear_screen = tracked_clear
        try:
            inp.inject_keys([
                inp.KEY_OK,
                inp.KEY_UP,
                inp.KEY_OK,
                inp.KEY_RIGHT,
                inp.KEY_BACK,
                inp.KEY_BACK,
            ])
            chess_main.main()
        finally:
            chess_main.clear_screen = orig_clear

        # clear_screen should be called exactly once (on initial game draw)
        self.assertEqual(len(clear_calls), 1)

    def test_headless_promotion_dialog_and_restart(self):
        # Play Fool's Mate via UI? Even simpler: test pause restart + exit
        # Initial cursor e2: BACK (pause) -> EXE (restart) -> BACK (pause) -> BACK (exit)
        inp.inject_keys([
            inp.KEY_BACK,
            inp.KEY_EXE,
            inp.KEY_BACK,
            inp.KEY_BACK,
        ])
        chess_main.main()

        # Test interactive promotion dialog: DOWN -> OK selects Rook
        inp.clear_key_queue()
        inp.inject_keys([inp.KEY_DOWN, inp.KEY_OK])
        self.assertEqual(chess_main.choose_promotion(), rules.P_ROOK)

        # Test cancelling promotion dialog with BACK returns 0
        inp.clear_key_queue()
        inp.inject_keys([inp.KEY_BACK])
        self.assertEqual(chess_main.choose_promotion(), 0)

    def test_eight_bit_piece_sprites_valid_and_draw(self):
        expected_types = (
            rules.P_PAWN,
            rules.P_ROOK,
            rules.P_KNIGHT,
            rules.P_BISHOP,
            rules.P_QUEEN,
            rules.P_KING,
        )
        for pt in expected_types:
            self.assertIn(pt, chess_main._PIECE_SPRITES)
            grid = chess_main._PIECE_SPRITES[pt]
            self.assertEqual(len(grid), 14)
            for row in grid:
                self.assertEqual(len(row), 15)
                self.assertTrue(set(row).issubset({".", "#", "O", "+"}))
            display.reset_draw_ops()
            chess_main._draw_piece_sprite(14, 21, pt)
            chess_main._draw_piece_sprite(35, 21, -pt)
            self.assertGreater(display.get_draw_ops(), 20)

    def test_board_flip_manual_and_pause_toggle(self):
        # Play e2-e4 (auto-flips to Black), flip manually via SHIFT, open Pause,
        # toggle Auto-Flip OFF via SHIFT, resume via OK, then exit cleanly.
        inp.inject_keys([
            inp.KEY_OK,
            inp.KEY_UP,
            inp.KEY_UP,
            inp.KEY_OK,       # e2-e4 -> Black's turn (auto-flipped)
            inp.KEY_SHIFT,    # manual flip back
            inp.KEY_DOWN,     # move cursor
            inp.KEY_BACK,     # pause menu
            inp.KEY_SHIFT,    # toggle Auto-Flip OFF
            inp.KEY_OK,       # resume
            inp.KEY_BACK,     # pause menu
            inp.KEY_BACK,     # exit
        ])
        clear_calls = []
        orig_clear = chess_main.clear_screen
        chess_main.clear_screen = lambda c=None: (clear_calls.append(c), orig_clear(c))
        try:
            chess_main.main()
        finally:
            chess_main.clear_screen = orig_clear
        self.assertEqual(len(clear_calls), 1)

        # Direct test of pause popup Auto-Flip toggle
        inp.clear_key_queue()
        inp.inject_keys([inp.KEY_SHIFT, inp.KEY_OK])
        action, af = chess_main.show_pause_popup(True)
        self.assertEqual(action, "resume")
        self.assertFalse(af)

    def test_bundle_validates_chess(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "bundle.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        bundle_path = ROOT / "dist" / "games" / "content" / "chess.py"
        self.assertTrue(bundle_path.exists())
        src = bundle_path.read_text(encoding="utf-8")
        ast.parse(src)

        # Load bundled standalone module and verify Fool's Mate works with zero name collisions
        spec = importlib.util.spec_from_file_location("bundled_chess", str(bundle_path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        st = mod.create_game()
        for f, t in (("f2", "f3"), ("e7", "e5"), ("g2", "g4"), ("d8", "h4")):
            self.assertTrue(mod.make_move(st, f, t))
        self.assertTrue(mod.is_checkmate(st))


if __name__ == "__main__":
    unittest.main()
