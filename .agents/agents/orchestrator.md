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