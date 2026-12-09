---
description: Scaffold shared core, build all 6 fx-CG100 games in parallel worktrees, test, and auto-commit.
---
// turbo-all

1. Read `AGENTS.md` and `.agents/agents/orchestrator.md`.
2. Execute **Phase 1** (`shared/`, `launcher/launcher.py`, `tools/bundle.py`, `games/keytest/main.py`), verify `python tools/bundle.py`, and auto-commit to `main`.
3. Execute **Phase 2** by spawning 4 parallel `game-builder` subagents in isolated Git worktrees (`snake`, `game2048`, `minesweeper`, `tetris`), then merge all 4 branches into `main` and auto-commit.
4. Execute **Phase 3** by spawning 2 parallel `game-builder` subagents in isolated Git worktrees (`checkers`, `chess`), then merge both branches into `main`.
5. Execute **Phase 4** by running `python tools/bundle.py` and `python -m unittest discover -s tests`, then auto-commit the final release.