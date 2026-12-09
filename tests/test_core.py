import ast
import os
import subprocess
import sys
import unittest
from pathlib import Path

os.environ["CG100_HEADLESS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import display, input as inp, ui
from games.keytest import main as keytest_main


class TestSharedCore(unittest.TestCase):
    def setUp(self):
        display.set_headless(True)
        display.reset_draw_ops()
        inp.clear_key_queue()

    def test_display_bounds_clamping(self):
        # Out-of-bounds pixels are safely ignored
        display.set_pixel(-10, -5, display.RED)
        display.set_pixel(384, 216, display.RED)
        self.assertEqual(display.get_draw_ops(), 0)

        # In-bounds pixel draws
        display.set_pixel(0, 0, display.WHITE)
        display.set_pixel(383, 215, display.WHITE)
        self.assertEqual(display.get_draw_ops(), 2)

        # Clamped rectangle does not raise
        display.fill_rect(-20, -20, 50, 50, display.BLUE)
        display.draw_rect(350, 200, 60, 60, display.YELLOW, 2)
        display.fill_circle(192, 108, 12, display.GREEN)
        display.draw_circle(192, 108, 14, display.WHITE)
        display.draw_string(10, 10, "CG100", display.WHITE, "medium")
        display.show_screen()
        self.assertGreater(display.get_draw_ops(), 5)

    def test_input_queue_and_helpers(self):
        self.assertEqual(inp.get_key(), inp.KEY_NONE)
        inp.inject_keys([inp.KEY_UP, inp.KEY_OK, inp.KEY_BACK])
        self.assertEqual(inp.get_key(), inp.KEY_UP)
        k2 = inp.wait_key(timeout_ms=50)
        self.assertTrue(inp.is_confirm_key(k2))
        k3 = inp.wait_key(timeout_ms=50)
        self.assertTrue(inp.is_back_key(k3))
        self.assertEqual(inp.wait_key(poll_ms=5, timeout_ms=10), inp.KEY_NONE)

    def test_ui_menu_and_game_over(self):
        inp.inject_keys([inp.KEY_DOWN, inp.KEY_OK])
        idx = ui.run_menu("Test", ["One", "Two", "Three"])
        self.assertEqual(idx, 1)

        inp.inject_key(inp.KEY_BACK)
        self.assertEqual(ui.run_menu("Test", ["One", "Two"]), -1)

        inp.inject_key(inp.KEY_OK)
        self.assertTrue(ui.show_game_over("Done", "Score: 10"))

        inp.inject_key(inp.KEY_BACK)
        self.assertFalse(ui.show_game_over("Done", "Score: 10"))

    def test_keytest_runs_and_exits_on_double_back(self):
        inp.inject_keys([inp.KEY_UP, inp.KEY_BACK, inp.KEY_BACK])
        keytest_main.main()
        self.assertGreater(display.get_draw_ops(), 0)

    def test_bundler_and_launcher_constraints(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "bundle.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        launcher_bundle = ROOT / "dist" / "games" / "launcher.py"
        self.assertTrue(launcher_bundle.exists())
        src = launcher_bundle.read_text(encoding="utf-8")
        self.assertLess(len(src.splitlines()), 100)
        ast.parse(src)
        keytest_bundle = ROOT / "dist" / "games" / "keytest.py"
        self.assertTrue(keytest_bundle.exists())
        ast.parse(keytest_bundle.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
