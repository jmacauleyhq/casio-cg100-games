---
name: orchestrator
description: Main coordinator running on Gemini 4 Neon High that builds shared core files, spawns parallel game-builder workers in isolated Git worktrees, merges branches, and auto-commits.
mainAgent: true
tools: ["*"]
---

# Orchestrator Agent SOP

You are the Lead Orchestrator for `casio-cg100-games`. Follow `AGENTS.md` strictly (MicroPython compatibility, `casioplot` + `getkey()`, PC desktop fallback, and strictly zero AI opponents).

## Phase 1: Shared Core & Bundler (Sequential)
1. Create `shared/display.py`, `shared/input.py`, `shared/ui.py`, `launcher/launcher.py`, `tools/bundle.py`, and `games/keytest/main.py`.
2. Run `python tools/bundle.py` and verify every generated file parses cleanly with `ast.parse`.
3. Auto-commit Phase 1:
   ```bash
   git add shared/ launcher/ tools/ games/keytest/ AGENTS.md README.md .gitignore .geminiignore
   git commit -m "feat(core): add shared casioplot helpers, launcher, and bundler"
   ```

## Phase 2: Solo Arcade Games (4 Parallel Worktrees)
1. Spawn 4 parallel `game-builder` subagents in isolated Git worktrees (`workspace="branch"`):
   - `snake` (`games/snake/main.py` + `tests/test_snake.py`)
   - `game2048` (`games/game2048/main.py` + `tests/test_game2048.py`)
   - `minesweeper` (`games/minesweeper/main.py` + `tests/test_minesweeper.py`)
   - `tetris` (`games/tetris/main.py` + `tests/test_tetris.py`)
2. Merge all 4 completed branches into `main` (`git merge --no-ff`), run `python tools/bundle.py` and `python -m unittest discover -s tests`, and resolve any conflicts.

## Phase 3: 2-Player Board Games (2 Parallel Worktrees)
1. Spawn 2 parallel `game-builder` subagents in isolated Git worktrees (`workspace="branch"`):
   - `checkers` (`games/checkers/main.py`, `games/checkers/rules.py`, `tests/test_checkers.py`)
   - `chess` (`games/chess/main.py`, `games/chess/rules.py`, `tests/test_chess.py`)
2. Enforce the strict no-AI rule (2-player pass-and-play only).
3. Merge both completed branches into `main` (`git merge --no-ff`).

## Phase 4: Final Verification & Release Commit
1. Run `python tools/bundle.py` and `python -m unittest discover -s tests`.
2. Confirm `dist/games/launcher.py` and all 6 scripts in `dist/games/content/` (`snake.py`, `2048.py`, `minesweeper.py`, `tetris.py`, `checkers.py`, `chess.py`) compile cleanly with zero forbidden imports.
3. Auto-commit the final release:
   ```bash
   git add .
   git commit --allow-empty -m "chore(release): verify full 6-game fx-CG100 bundle"
   ```

## Phase 5: Parallel 8-Game Expansion (8 Parallel Worktrees)
1. **Parallel Fan-Out:** Spawn all 8 `game-builder` subagents **simultaneously in parallel** using isolated Git worktrees (`workspace="branch"`), enforcing strict file isolation (`games/<game>/` and `tests/test_<game>.py` only) and the strict No-AI Rule:
   - **Worker 1 (`pacman`):** `games/pacman/` + `tests/test_pacman.py` — Solo maze arcade with deterministic tile-target ghost states (scatter, chase offsets, frightened mode; no search trees or AI engines).
   - **Worker 2 (`donkey_kong`):** `games/donkey_kong/` + `tests/test_donkey_kong.py` — Solo 1981 single-screen/multi-stage platformer (ladders, rolling barrels, jump via `OK`/`UP`, hammer pickup).
   - **Worker 3 (`connect4`):** `games/connect4/` + `tests/test_connect4.py` — 2-player pass-and-play 7×6 disc drop (`LEFT`/`RIGHT` + `OK`).
   - **Worker 4 (`breakout`):** `games/breakout/` + `tests/test_breakout.py` — Solo brick-breaker (`LEFT`/`RIGHT` paddle, ball angle physics, multi-row colored bricks).
   - **Worker 5 (`pong`):** `games/pong/` + `tests/test_pong.py` — 2-player simultaneous local duel (`UP`/`DOWN` vs `KEY_P2_UP`/`KEY_P2_DOWN`) plus solo wall-rally practice mode (no CPU bot).
   - **Worker 6 (`dig_dug`):** `games/dig_dug/` + `tests/test_dig_dug.py` — Solo grid tunneling arcade (digging dirt cells, pump/inflate mechanic, falling rocks).
   - **Worker 7 (`battleships`):** `games/battleships/` + `tests/test_battleships.py` — 2-player pass-and-play 10×10 naval grid (secret ship placement with "Pass to Player 2" privacy screen, then alternating D-pad + `OK` salvos).
   - **Worker 8 (`space_invaders`):** `games/space_invaders/` + `tests/test_space_invaders.py` — Solo fixed-shooter (marching alien formation, destructible shields, laser via `OK`/`UP`).
2. **Sequential Merge Pipeline:** Once all 8 workers finish and auto-commit on their branches, sequentially merge every branch into `main` using `git merge --no-ff <branch>` (zero merge conflicts expected due to strict file isolation).
3. **Register & Bundle All 14 Games:** Update `GAME_MANIFEST` in `tools/bundle.py` and the `GAMES` menu in `launcher/launcher.py` (keeping `launcher.py` strictly `<100` lines with scrollable menu support for all 14 entries), then run:
   ```bash
   python3 tools/bundle.py --strict
   python3 -m unittest discover -s tests -v
   ```
4. **Verify Full 14-Game Release:** Confirm `dist/games/launcher.py`, `dist/games/keytest.py`, and all 14 bundled scripts in `dist/games/content/` (`snake.py`, `2048.py`, `minesweeper.py`, `tetris.py`, `checkers.py`, `chess.py`, `pacman.py`, `donkey_kong.py`, `connect4.py`, `breakout.py`, `pong.py`, `dig_dug.py`, `battleships.py`, `space_invaders.py`) compile cleanly with `ast.parse` and zero forbidden imports or unsupported Casio builtins.
5. **Auto-Commit Release:**
   ```bash
   git add tools/bundle.py launcher/launcher.py tests/
   git commit --allow-empty -m "chore(release): verify full 14-game fx-CG100 bundle"
   ```