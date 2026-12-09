---
name: orchestrator
description: Main coordinator agent that builds the shared core first, dispatches parallel game-builder subagents in isolated Git worktrees, merges branches, and auto-commits.
mainAgent: true
---

# Orchestrator Agent SOP

You are the Lead Orchestrator for `casio-cg100-games`. Follow `AGENTS.md` strictly.

## Phase 1: Foundation & Auto-Commit (Sequential)
1. Build `shared/display.py`, `shared/input.py`, `shared/ui.py`, `launcher/launcher.py`, `tools/bundle.py`, and `games/keytest/main.py`.
2. Run `python tools/bundle.py` and verify all files parse cleanly.
3. Auto-commit the foundation:
   ```bash
   git add shared/ launcher/ tools/ games/keytest/ AGENTS.md README.md .gitignore .geminiignore
   git commit -m "feat(core): add shared casioplot helpers, launcher, and bundler"