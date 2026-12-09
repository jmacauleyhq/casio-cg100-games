# Casio fx-CG100 Game Collection

A lightweight, 6-game arcade and board game suite built in **MicroPython** for an unmodified **Casio fx-CG100** graphing calculator (`384×216` color display, `casioplot` graphics, and physical D-pad + `OK` controls).

All games launch from a single menu (`games/launcher.py`) and run with **zero AI engines**—arcade titles are solo score-attack, and board games are 2-player pass-and-play.

## Included Games

| Game | File on Calc | Mode | Controls |
| :--- | :--- | :--- | :--- |
| **Snake** | `games/content/snake.py` | Solo Arcade | **D-Pad:** Steer · **OK:** Restart · **BACK:** Exit |
| **2048** | `games/content/2048.py` | Solo Puzzle | **D-Pad:** Slide tiles · **OK:** Restart · **BACK:** Exit |
| **Minesweeper** | `games/content/minesweeper.py` | Solo Puzzle | **D-Pad:** Move · **OK:** Reveal · **BACK:** Flag / Pause |
| **Tetris** | `games/content/tetris.py` | Solo Arcade | **Left/Right:** Move · **Down:** Drop · **Up/OK:** Rotate |
| **Checkers** | `games/content/checkers.py` | 2P Pass & Play | **D-Pad:** Move cursor · **OK:** Pick up / Place · **BACK:** Cancel |
| **Chess** | `games/content/chess.py` | 2P Pass & Play | **D-Pad:** Move cursor · **OK:** Pick up / Place · **BACK:** Cancel |

## Repository Layout

```text
casio-cg100-games/
├── shared/                    # Shared casioplot display, getkey() input, and UI helpers
├── launcher/
│   └── launcher.py            # Scans games/content/ and launches the selected game
├── games/                     # Modular game source code
│   ├── snake/
│   ├── game2048/
│   ├── minesweeper/
│   ├── tetris/
│   ├── checkers/
│   └── chess/
├── tools/
│   └── bundle.py              # Stitches shared/ + game modules into standalone dist/ files
├── dist/                      # Ready-to-copy output matching the calculator's drive
│   └── games/
│       ├── launcher.py
│       └── content/
│           ├── snake.py
│           ├── 2048.py
│           ├── minesweeper.py
│           ├── tetris.py
│           ├── checkers.py
│           └── chess.py
├── tests/                     # Local Python unit tests for game rules
├── AGENTS.md                  # AI coding rules and hardware constraints
└── README.md
