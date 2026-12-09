# AGENTS.md — Casio fx-CG100 Multi-Game Collection

## 1. Project Identity & Target Platform

- **Hardware Target:** Casio fx-CG100 graphing calculator running stock **MicroPython** (`384×216` RGB color display, ClassWiz physical keypad).
- **Coding Agent:** Antigravity (AGY).
- **Primary Goal:** Maintain a clean, modular local Python repository that bundles into standalone, zero-dependency MicroPython scripts ready to copy onto the calculator's USB drive (`CG100_DRIVE/games/`).

---

## 2. Strict Scope & No-AI Rule
- **Included Games (6 total + optional hardware key tester):**
  1. `snake` — Solo score-attack arcade.
  2. `game2048` (exports as `2048.py`) — Solo 4×4 sliding tile puzzle.
  3. `minesweeper` — Solo grid deduction puzzle.
  4. `tetris` — Solo falling-block arcade.
  5. `checkers` — **2-player pass-and-play** board game.
  6. `chess` — **2-player pass-and-play** board game.
  7. `keytest` (optional utility) — Displays raw `casioplot.getkey()` integers on screen for hardware calibration.
- **STRICT NO-AI RULE:** Do **not** implement computer opponents, bots, minimax, alpha-beta pruning, heuristic evaluation engines, or single-player AI modes for Chess, Checkers, or any other game. All board games are strictly 2-player pass-and-play.

---

## 3. Repository & Calculator Directory Structure

### Local Development Repository
```text
casio-cg100-games/
├── shared/                    # Reusable hardware & UI helpers bundled into games
│   ├── display.py             # casioplot wrapper + PC desktop fallback
│   ├── input.py               # casioplot.getkey() constants + PC keyboard fallback
│   └── ui.py                  # Menus, status bars, 2D grid & cursor helpers
├── launcher/
│   └── launcher.py            # Menu entry point that scans and launches games
├── games/
│   ├── keytest/
│   │   └── main.py            # Hardware keycode calibration utility
│   ├── snake/
│   │   └── main.py
│   ├── game2048/
│   │   └── main.py
│   ├── minesweeper/
│   │   └── main.py
│   ├── tetris/
│   │   └── main.py
│   ├── checkers/
│   │   ├── main.py            # 2-player turn loop & OK cursor state machine
│   │   └── rules.py           # Diagonal moves, forced captures, multi-jumps, kinging
│   └── chess/
│       ├── main.py            # 2-player turn loop & OK cursor state machine
│       └── rules.py           # Legal move gen, check/mate, castling, en passant, promotion
├── tools/
│   └── bundle.py              # Builds standalone files in dist/games/
├── dist/                      # Ready to copy directly onto CG100_DRIVE/
│   └── games/
│       ├── launcher.py
│       └── content/
│           ├── snake.py
│           ├── 2048.py
│           ├── minesweeper.py
│           ├── tetris.py
│           ├── checkers.py
│           └── chess.py
├── tests/                     # Local Python unit tests (unittest / pytest)
├── AGENTS.md
└── README.md
```

## 4. MicroPython & Hardware Constraints

### Allowed & Forbidden Imports
- **Allowed Runtime Imports (`shared/`, `launcher/`, `games/`):**
  - `casioplot` (wrapped in `try/except ImportError` for local PC testing)
  - Core MicroPython built-ins only: `math`, `random`, `time`, `os`, `sys`, `gc`
- **Forbidden Runtime Imports:**
  - Never import `typing`, `dataclasses`, `enum`, `abc`, `pathlib`, `collections.namedtuple`, `pygame`, or any third-party package inside `shared/`, `launcher/`, or `games/`.
  - (`pathlib` and `unittest`/`pytest` are permitted only in `tools/` and `tests/`.)

### Display (`384×216` RGB via `casioplot`)
- **Supported Primitives:** `set_pixel(x, y, (r, g, b))`, `draw_string(x, y, text, (r, g, b), size)`, `clear_screen()`, and `show_screen()`.
- **No Full-Screen Flicker:** Never call `clear_screen()` every frame during gameplay. Draw static boards/UI once, then redraw only modified cells or regions before calling `show_screen()`.
- **Bounds Safety:** Clamp all rectangle and pixel coordinates strictly inside `0 <= x < 384` and `0 <= y < 216`.

### Keypad Input (`casioplot.getkey()`)
- Centralize all integer keycodes in `shared/input.py` (`KEY_UP`, `KEY_DOWN`, `KEY_LEFT`, `KEY_RIGHT`, `KEY_OK`, `KEY_EXE`, `KEY_BACK`) so they can be calibrated once on real hardware.
- Provide a PC desktop fallback (`tkinter` window or non-blocking console input) in `shared/display.py` and `shared/input.py` so every game runs locally on a computer.

### Memory & Storage Limits
- **Tight Heap RAM (~64–128 KB usable):** Prefer flat 1D lists (`[0] * 64`) or compact 2D lists over deep OOP class hierarchies or large object allocations.
- **Launcher Overhead:** Keep `launcher.py` minimal (<100 lines) and call `gc.collect()` immediately after each game exits to reclaim heap memory.
- **Standalone Bundling:** `tools/bundle.py` must inline all required `shared/` and local submodules into single self-contained files under `dist/games/content/` and validate every output with `ast.parse()` and a forbidden-import check.