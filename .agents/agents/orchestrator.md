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