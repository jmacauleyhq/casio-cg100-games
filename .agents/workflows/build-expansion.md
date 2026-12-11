---
description: Execute Phase 5 to build 8 new fx-CG100 games in parallel worktrees, merge into main, bundle all 14 games, test, and auto-commit.
---
// turbo-all

1. Read `AGENTS.md`, `.agents/agents/orchestrator.md`, and `.agents/agents/game-builder.md`.
2. Execute **Phase 5 (Parallel Fan-Out)** by spawning all 8 `game-builder` subagents **simultaneously in parallel** using isolated Git worktrees (`workspace="branch"`), enforcing strict file isolation (`games/<game>/` and `tests/test_<game>.py` only) and the No-AI Rule:
   - Worker 1: `pacman`
   - Worker 2: `donkey_kong`
   - Worker 3: `connect4`
   - Worker 4: `breakout`
   - Worker 5: `pong`
   - Worker 6: `dig_dug`
   - Worker 7: `battleships`
   - Worker 8: `space_invaders`
3. Wait for all 8 workers to verify their unit tests + `ast.parse`/forbidden-import checks and auto-commit on their branches.
4. Sequentially merge all 8 worker branches into `main` using `git merge --no-ff <branch>`.
5. Update `tools/bundle.py` (`GAME_MANIFEST`) and `launcher/launcher.py` (`GAMES`, keeping `<100` lines with scrolling menu support) to include all 14 games.
6. Run `python3 tools/bundle.py --strict` and `python3 -m unittest discover -s tests -v`, confirming all 14 scripts in `dist/games/content/` compile cleanly with zero forbidden imports.
7. Stage the integration updates and auto-commit the 14-game release:
   ```bash
   git add tools/bundle.py launcher/launcher.py tests/
   git commit --allow-empty -m "chore(release): verify full 14-game fx-CG100 bundle"
   ```
