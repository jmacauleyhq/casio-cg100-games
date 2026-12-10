# Casio fx-CG100 Game Collection

A lightweight, 14-game arcade and board game suite built in stock **MicroPython** for an **unmodified Casio fx-CG100** graphing calculator (`384×216` RGB `casioplot` display, ClassWiz D-pad + `OK`/`EXE`/`BACK` controls).

Tested on real **Casio fx-CG100** hardware:
- **Zero calculator mods or third-party firmware** — runs in Casio's built-in Python app.
- **Hardware-calibrated controls** — debounced key input with smooth directional auto-repeat.
- **Flicker-free rendering** — incremental cell redraws instead of clearing the screen every frame.
- **Zero AI engines** — arcade/puzzle games use deterministic rules only (no search trees or bots); board and duel games (Checkers, Chess, Connect 4, Pong, Battleships) are strictly 2-player local/pass-and-play (with solo wall-rally practice in Pong).

---

## Included Games & Utilities

| Game | Bundle File | Mode | Controls |
| :--- | :--- | :--- | :--- |
| **Snake** | `snake.py` | Solo Arcade | **D-Pad:** Steer · **OK/EXE:** Retry · **BACK:** Exit |
| **2048** | `2048.py` | Solo Puzzle | **D-Pad:** Slide tiles · **OK/EXE:** Restart / Continue · **BACK:** Exit |
| **Minesweeper** | `minesweeper.py` | Solo Puzzle | **D-Pad:** Move · **OK:** Reveal · **EXE/SHIFT:** Flag · **BACK:** Pause / Flag / Exit |
| **Tetris** | `tetris.py` | Solo Arcade | **Left/Right:** Move · **Down:** Soft drop · **Up/OK:** Rotate · **EXE:** Hard drop · **BACK:** Exit |
| **Checkers** | `checkers.py` | 2P Pass & Play | **D-Pad:** Move cursor · **OK/EXE:** Select / Move · **BACK:** Cancel / Pause |
| **Chess** | `chess.py` | 2P Pass & Play | **D-Pad:** Move cursor · **OK/EXE:** Select / Move · **BACK:** Cancel / Pause |
| **Pac-Man** | `pacman.py` | Solo Arcade | **D-Pad:** Steer maze · **OK/EXE:** Start / Retry · **BACK:** Pause / Exit |
| **Donkey Kong** | `donkey_kong.py` | Solo Platformer | **Left/Right:** Run · **Up/Down:** Ladders · **OK/Up:** Jump · **BACK:** Pause / Exit |
| **Connect 4** | `connect4.py` | 2P Pass & Play | **Left/Right:** Select column · **OK/EXE:** Drop disc · **BACK:** Pause / Exit |
| **Breakout** | `breakout.py` | Solo Arcade | **Left/Right:** Move paddle · **OK/EXE:** Launch / Retry · **BACK:** Pause / Exit |
| **Pong** | `pong.py` | 2P Local / Solo Wall-Rally | **P1:** `UP`/`DOWN` · **P2:** `KEY_P2_UP`/`KEY_P2_DOWN` (PC: `I`/`K`) · **OK:** Serve · **BACK:** Exit |
| **Dig Dug** | `dig_dug.py` | Solo Arcade | **D-Pad:** Dig / Move · **OK/EXE:** Pump / Inflate · **BACK:** Pause / Exit |
| **Battleships** | `battleships.py` | 2P Pass & Play | **D-Pad:** Aim / Place ships · **OK/EXE:** Rotate / Fire · **BACK:** Pause / Exit |
| **Space Invaders** | `space_invaders.py` | Solo Shooter | **Left/Right:** Move cannon · **OK/Up:** Fire laser · **BACK:** Pause / Exit |
| **Keytest** | `keytest.py` | Hardware Utility | Displays raw `casioplot.getkey()` integers · **BACK ×2:** Exit |

---

## Download & Install on Your fx-CG100

> **Note:** `dist/` is generated locally and is not checked into Git. You only need **Python 3** (standard library only, zero `pip` packages) to build the ready-to-copy calculator files in one command.

### 1. Download the Repository
Clone with Git:
```bash
git clone https://github.com/jmacauleyhq/casio-cg100-games.git
cd casio-cg100-games
```
Or click **Code → Download ZIP** on GitHub and extract the folder.

### 2. Build the Standalone Calculator Bundles
```bash
python tools/bundle.py
```
This stitches `shared/` helpers and game logic into standalone, zero-dependency MicroPython scripts inside `dist/games/` (and strips desktop fallback code, comments, and unused helpers to keep files small):
```text
dist/games/
├── launcher.py          # Menu launcher (<100 lines)
├── keytest.py           # Optional keypad calibration utility (<300 lines)
└── content/
    ├── snake.py
    ├── 2048.py
    ├── minesweeper.py
    ├── tetris.py
    ├── checkers.py
    ├── chess.py
    ├── pacman.py
    ├── donkey_kong.py
    ├── connect4.py
    ├── breakout.py
    ├── pong.py
    ├── dig_dug.py
    ├── battleships.py
    └── space_invaders.py
```

### 3. Copy to Your Casio fx-CG100 over USB
1. Connect the fx-CG100 to your computer with a **USB-C data cable**.
2. On the calculator screen, select **USB Flash** so it mounts as a USB drive.
3. Copy the files onto the calculator's USB drive:
   - **Recommended (flat layout for stock Casio MicroPython):** Create a `games/` folder at the root of the calculator drive and copy `dist/games/launcher.py`, `dist/games/keytest.py`, and all 14 `.py` files from `dist/games/content/` directly into `games/`:
     ```text
     <CG100_DRIVE>/
     └── games/
         ├── launcher.py
         ├── keytest.py
         ├── snake.py
         ├── 2048.py
         ├── minesweeper.py
         ├── tetris.py
         ├── checkers.py
         ├── chess.py
         ├── pacman.py
         ├── donkey_kong.py
         ├── connect4.py
         ├── breakout.py
         ├── pong.py
         ├── dig_dug.py
         ├── battleships.py
         └── space_invaders.py
     ```
   - *(Subfolder layout `games/content/*.py` is also checked automatically by `launcher.py`, but stock fx-CG100 firmware restricts subfolder imports on some setups—keeping the 14 game files beside `launcher.py` works reliably everywhere.)*
   - **Linux example:**
     ```bash
     # Find the mounted calculator drive (usually /run/media/$USER/<LABEL>)
     lsblk -o NAME,LABEL,SIZE,RM,MOUNTPOINT
     mkdir -p "/run/media/$USER/<DRIVE_NAME>/games"
     cp dist/games/launcher.py dist/games/keytest.py dist/games/content/*.py "/run/media/$USER/<DRIVE_NAME>/games/"
     sync
     ```
4. **Safely eject / unmount** the USB drive before unplugging the cable.

### 4. Launch on the Calculator
1. Press **HOME**, open the **Python** app, and press **OK**.
2. Open the **`games`** folder (or press **TOOLS → File → Open**).
3. Highlight **`launcher.py`** and press **OK**, then press **TOOLS → Run** (or **EXE**).
4. Use **UP / DOWN** to choose a game and press **OK** to play!

> **About "Data Size" errors in the editor:** Casio's built-in Python editor has a **300-line limit** when opening a file for editing. `launcher.py` (86 lines) and `keytest.py` (254 lines) stay under this limit so you can open and run them directly. Larger games (like Chess and Tetris) are meant to be launched through **`launcher.py`** (or from the Python **Shell** via `import snake`) rather than opened in the text editor.

---

## Calibrated fx-CG100 Keycodes

Keycodes in `shared/input.py` and `launcher/launcher.py` are calibrated against physical fx-CG100 hardware:

| Button | `casioplot.getkey()` Code |
| :--- | :---: |
| **UP** | `14` |
| **DOWN** | `34` |
| **LEFT** | `23` |
| **RIGHT** | `25` |
| **OK** | `24` |
| **EXE** | `95` |
| **BACK** | `22` |
| **P2 UP (`KEY_P2_UP`)** | `75` *(PC: `I`)* |
| **P2 DOWN (`KEY_P2_DOWN`)** | `85` *(PC: `K`)* |

If a different firmware or calculator region returns different integers, run **`games/keytest.py`** on your calculator to inspect raw codes, update the constants in `shared/input.py` and `launcher/launcher.py`, and re-run `python tools/bundle.py`.

---

## Development & Testing on PC

Every game also supports a local PC desktop fallback (`tkinter` window with Arrow/WASD + Enter/Space + Esc controls) and headless automated tests.

```bash
# Run the full unit test suite
python -m unittest discover -s tests -v

# Build and strictly verify all games + launcher + keytest
python tools/bundle.py --strict

# Run a game directly on PC (requires tkinter for GUI window)
python -m games.snake.main
```

---

## Repository Layout

```text
casio-cg100-games/
├── shared/                    # Shared casioplot display, getkey() input, and UI helpers
│   ├── display.py
│   ├── input.py
│   └── ui.py
├── launcher/
│   └── launcher.py            # Minimal (<100 lines) menu launcher
├── games/                     # Modular game source code
│   ├── keytest/main.py        # Hardware casioplot.getkey() calibration tool
│   ├── snake/main.py
│   ├── game2048/main.py
│   ├── minesweeper/main.py
│   ├── tetris/main.py
│   ├── checkers/{main,rules}.py
│   ├── chess/{main,rules}.py
│   ├── pacman/main.py
│   ├── donkey_kong/main.py
│   ├── connect4/main.py
│   ├── breakout/main.py
│   ├── pong/main.py
│   ├── dig_dug/main.py
│   ├── battleships/main.py
│   └── space_invaders/main.py
├── tools/
│   └── bundle.py              # Builds & validates standalone MicroPython bundles in dist/
├── dist/                      # Generated calculator output (ignored by git)
├── tests/                     # Unit tests for shared core, bundler, and all 14 games
├── AGENTS.md                  # Hardware constraints and coding rules
└── README.md
```
