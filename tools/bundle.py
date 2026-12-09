#!/usr/bin/env python3
"""tools/bundle.py — Build standalone Casio fx-CG100 MicroPython bundles in dist/games/."""

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED_DIR = ROOT / "shared"
LAUNCHER_SRC = ROOT / "launcher" / "launcher.py"
GAMES_DIR = ROOT / "games"
DIST_DIR = ROOT / "dist" / "games"
DIST_CONTENT_DIR = DIST_DIR / "content"

# Map game directory name -> output filename inside dist/games/content/
GAME_MANIFEST = [
    ("snake", "snake.py"),
    ("game2048", "2048.py"),
    ("minesweeper", "minesweeper.py"),
    ("tetris", "tetris.py"),
    ("checkers", "checkers.py"),
    ("chess", "chess.py"),
]

# Allowed MicroPython runtime root imports
CORE_ALLOWED_IMPORTS = {"casioplot", "math", "random", "time", "os", "sys", "gc"}
PC_FALLBACK_IMPORTS = {"tkinter"}

# Explicitly forbidden runtime imports
FORBIDDEN_IMPORTS = {
    "typing",
    "dataclasses",
    "enum",
    "abc",
    "pathlib",
    "collections",
    "pygame",
    "numpy",
    "scipy",
    "PIL",
    "cv2",
    "unittest",
    "pytest",
    "functools",
    "itertools",
    "re",
    "json",
    "copy",
    "threading",
    "multiprocessing",
    "subprocess",
    "socket",
    "struct",
    "io",
    "logging",
    "argparse",
    "shutil",
    "tempfile",
    "glob",
    "inspect",
    "types",
    "weakref",
    "heapq",
    "bisect",
    "array",
    "queue",
    "asyncio",
}

SHARED_ORDER = ["display", "input", "ui"]


def _is_main_guard(node):
    if not isinstance(node, ast.If):
        return False
    test = node.test
    if not isinstance(test, ast.Compare) or len(test.ops) != 1 or len(test.comparators) != 1:
        return False
    if not isinstance(test.ops[0], ast.Eq):
        return False
    left, right = test.left, test.comparators[0]
    if isinstance(left, ast.Name) and left.id == "__name__":
        return isinstance(right, ast.Constant) and right.value == "__main__"
    if isinstance(right, ast.Name) and right.id == "__name__":
        return isinstance(left, ast.Constant) and left.value == "__main__"
    return False


def _root_module(name):
    return name.split(".")[0] if name else ""


def _classify_internal_import(node, game_name, local_mods):
    """Return list of internal module keys ('shared.display', 'local.rules', ...) and alias mappings."""
    refs = []
    aliases = {}  # alias_name -> internal_key (when importing a module object itself)

    if isinstance(node, ast.Import):
        for a in node.names:
            mod = a.name
            asname = a.asname or mod.split(".")[-1]
            if mod.startswith("shared."):
                sub = mod.split(".", 1)[1]
                key = "shared." + sub
                refs.append(key)
                aliases[asname] = key
            elif mod == "shared":
                refs.append("shared.*")
            elif mod.startswith("games." + game_name + "."):
                sub = mod.split(".", 2)[2]
                key = "local." + sub
                refs.append(key)
                aliases[asname] = key
            elif mod in local_mods:
                key = "local." + mod
                refs.append(key)
                aliases[asname] = key
    elif isinstance(node, ast.ImportFrom):
        mod = node.module or ""
        if node.level > 0:
            # Relative import like `from .rules import ...` or `from . import rules`
            if mod:
                if mod in local_mods:
                    refs.append("local." + mod)
                elif mod.startswith("shared."):
                    refs.append(mod)
            else:
                for a in node.names:
                    if a.name in local_mods:
                        key = "local." + a.name
                        refs.append(key)
                        aliases[a.asname or a.name] = key
        elif mod == "shared":
            for a in node.names:
                key = "shared." + a.name
                refs.append(key)
                aliases[a.asname or a.name] = key
        elif mod.startswith("shared."):
            refs.append(mod)
        elif mod == "games." + game_name:
            for a in node.names:
                if a.name in local_mods:
                    key = "local." + a.name
                    refs.append(key)
                    aliases[a.asname or a.name] = key
        elif mod.startswith("games." + game_name + "."):
            sub = mod.split(".", 2)[2]
            refs.append("local." + sub)
        elif mod in local_mods:
            refs.append("local." + mod)

    return refs, aliases


def _collect_public_names(source):
    """Collect top-level public names defined in a module for optional namespace shims."""
    tree = ast.parse(source)
    names = []
    seen = set()

    def add(n):
        if n and not n.startswith("_") and n not in seen:
            seen.add(n)
            names.append(n)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            add(node.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    add(t.id)
                elif isinstance(t, (ast.Tuple, ast.List)):
                    for elt in t.elts:
                        if isinstance(elt, ast.Name):
                            add(elt.id)
    return names


def _strip_source(source, game_name, local_mods, strip_main_guard=False):
    """Strip internal imports (and optionally __main__ guard) while keeping valid Python."""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    remove_ranges = []  # (start_line_1idx, end_line_1idx, replacement_str)
    all_refs = set()
    all_aliases = {}

    def walk_body(stmts, in_block):
        for stmt in stmts:
            if strip_main_guard and _is_main_guard(stmt):
                remove_ranges.append((stmt.lineno, stmt.end_lineno, ""))
                continue
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                refs, aliases = _classify_internal_import(stmt, game_name, local_mods)
                if refs:
                    all_refs.update(refs)
                    all_aliases.update(aliases)
                    indent = ""
                    if in_block:
                        raw_line = lines[stmt.lineno - 1]
                        indent = raw_line[: len(raw_line) - len(raw_line.lstrip(" \t"))]
                        remove_ranges.append((stmt.lineno, stmt.end_lineno, indent + "pass\n"))
                    else:
                        remove_ranges.append((stmt.lineno, stmt.end_lineno, ""))
                continue
            for attr in ("body", "orelse", "finalbody"):
                sub = getattr(stmt, attr, None)
                if isinstance(sub, list) and sub:
                    walk_body(sub, True)
            if isinstance(stmt, ast.Try):
                for h in stmt.handlers:
                    walk_body(h.body, True)

    walk_body(tree.body, False)

    # Apply line replacements from bottom to top
    for start, end, repl in sorted(remove_ranges, key=lambda r: r[0], reverse=True):
        lines[start - 1 : end] = [repl] if repl else []

    cleaned = "".join(lines).strip()
    return cleaned, all_refs, all_aliases


def validate_python_code(code, label, allow_pc_fallback=True):
    """Parse with ast.parse and enforce MicroPython allowed/forbidden imports."""
    try:
        tree = ast.parse(code, filename=label)
    except SyntaxError as exc:
        raise ValueError(f"SyntaxError in {label}: {exc}") from exc

    errors = []

    def check_nodes(stmts, in_try):
        for stmt in stmts:
            if isinstance(stmt, ast.Import):
                for a in stmt.names:
                    root = _root_module(a.name)
                    _check_root(root, stmt.lineno, in_try)
            elif isinstance(stmt, ast.ImportFrom):
                if stmt.level > 0:
                    errors.append(f"{label}:{stmt.lineno}: relative import left in bundle")
                else:
                    root = _root_module(stmt.module or "")
                    _check_root(root, stmt.lineno, in_try)

            if isinstance(stmt, ast.Try):
                check_nodes(stmt.body, True)
                for h in stmt.handlers:
                    check_nodes(h.body, in_try)
                check_nodes(stmt.orelse, in_try)
                check_nodes(stmt.finalbody, in_try)
            else:
                for attr in ("body", "orelse", "finalbody"):
                    sub = getattr(stmt, attr, None)
                    if isinstance(sub, list) and sub:
                        check_nodes(sub, in_try)

    def _check_root(root, lineno, in_try):
        if root in FORBIDDEN_IMPORTS:
            errors.append(f"{label}:{lineno}: forbidden import '{root}'")
        elif root in CORE_ALLOWED_IMPORTS:
            if root == "casioplot" and not in_try:
                errors.append(f"{label}:{lineno}: 'casioplot' must be wrapped in try/except ImportError")
        elif allow_pc_fallback and root in PC_FALLBACK_IMPORTS:
            if not in_try:
                errors.append(f"{label}:{lineno}: PC fallback import '{root}' must be inside try/except")
        else:
            errors.append(f"{label}:{lineno}: disallowed import '{root}'")

    check_nodes(tree.body, False)
    if errors:
        raise ValueError("Validation failed:\n  " + "\n  ".join(errors))


def validate_game_sources(game_dir):
    """Ensure game source files themselves never import forbidden or PC-only modules."""
    for py_file in sorted(game_dir.glob("*.py")):
        if py_file.name == "__init__.py":
            continue
        code = py_file.read_text(encoding="utf-8")
        tree = ast.parse(code, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    root = _root_module(a.name)
                    if root in FORBIDDEN_IMPORTS or root in PC_FALLBACK_IMPORTS:
                        raise ValueError(f"{py_file}:{node.lineno}: forbidden import '{root}'")
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                root = _root_module(node.module or "")
                if root in FORBIDDEN_IMPORTS or root in PC_FALLBACK_IMPORTS:
                    raise ValueError(f"{py_file}:{node.lineno}: forbidden import '{root}'")


def bundle_game(game_name, out_path):
    game_dir = GAMES_DIR / game_name
    main_path = game_dir / "main.py"
    if not main_path.exists():
        return False

    validate_game_sources(game_dir)

    local_files = sorted(
        p for p in game_dir.glob("*.py") if p.name not in ("main.py", "__init__.py")
    )
    local_mods = {p.stem: p for p in local_files}

    main_src = main_path.read_text(encoding="utf-8")
    main_clean, refs, aliases = _strip_source(
        main_src, game_name, set(local_mods.keys()), strip_main_guard=False
    )

    # Also inspect local modules (e.g. rules.py) for any shared imports
    local_cleaned = {}
    local_exports = {}
    for mod_name, mod_path in local_mods.items():
        raw = mod_path.read_text(encoding="utf-8")
        cleaned, l_refs, l_aliases = _strip_source(
            raw, game_name, set(local_mods.keys()), strip_main_guard=True
        )
        local_cleaned[mod_name] = cleaned
        local_exports[mod_name] = _collect_public_names(raw)
        refs.update(l_refs)
        aliases.update(l_aliases)

    # Resolve transitive shared dependencies:
    # ui -> input, display; input -> display
    needed_shared = set()
    for r in refs:
        if r == "shared.*":
            needed_shared.update(SHARED_ORDER)
        elif r.startswith("shared."):
            needed_shared.add(r.split(".", 1)[1])
    if "ui" in needed_shared:
        needed_shared.add("input")
        needed_shared.add("display")
    if "input" in needed_shared:
        needed_shared.add("display")

    parts = [
        f"# Standalone Casio fx-CG100 bundle: {out_path.name}",
        "# Generated by tools/bundle.py — zero external dependencies.",
        "",
    ]

    shared_exports = {}
    for sname in SHARED_ORDER:
        if sname not in needed_shared:
            continue
        spath = SHARED_DIR / f"{sname}.py"
        raw = spath.read_text(encoding="utf-8")
        cleaned, _, _ = _strip_source(raw, game_name, set(), strip_main_guard=True)
        shared_exports["shared." + sname] = _collect_public_names(raw)
        parts.append(f"# --- shared/{sname}.py ---")
        parts.append(cleaned)
        parts.append("")

    # Emit lightweight namespace shims only if any module was imported as a module object
    if aliases:
        parts.append("# --- module namespace shims ---")
        parts.append("class _CG100NS:\n    pass")
        for alias_name, key in sorted(aliases.items()):
            exports = shared_exports.get(key)
            if exports is None and key.startswith("local."):
                exports = local_exports.get(key.split(".", 1)[1], [])
            if exports is not None and not key.startswith("local."):
                parts.append(f"{alias_name} = _CG100NS()")
                for sym in exports:
                    parts.append(f"{alias_name}.{sym} = {sym}")
        parts.append("")

    for mod_name in sorted(local_cleaned.keys()):
        parts.append(f"# --- games/{game_name}/{mod_name}.py ---")
        parts.append(local_cleaned[mod_name])
        parts.append("")

    # Emit namespace shims for local modules after their definitions
    local_alias_lines = []
    for alias_name, key in sorted(aliases.items()):
        if key.startswith("local."):
            mname = key.split(".", 1)[1]
            exports = local_exports.get(mname, [])
            if "_CG100NS" not in "\n".join(parts):
                local_alias_lines.append("class _CG100NS:\n    pass")
            local_alias_lines.append(f"{alias_name} = _CG100NS()")
            for sym in exports:
                local_alias_lines.append(f"{alias_name}.{sym} = {sym}")
    if local_alias_lines:
        parts.append("# --- local module shims ---")
        parts.extend(local_alias_lines)
        parts.append("")

    parts.append(f"# --- games/{game_name}/main.py ---")
    parts.append(main_clean)
    parts.append("")

    bundled = "\n".join(parts)
    validate_python_code(bundled, str(out_path), allow_pc_fallback=True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(bundled, encoding="utf-8")
    return True


def bundle_launcher():
    src = LAUNCHER_SRC.read_text(encoding="utf-8")
    line_count = len(src.splitlines())
    if line_count >= 100:
        raise ValueError(f"launcher.py must be <100 lines (currently {line_count})")
    validate_python_code(src, "dist/games/launcher.py", allow_pc_fallback=False)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out = DIST_DIR / "launcher.py"
    out.write_text(src, encoding="utf-8")
    return out, line_count


def main():
    strict = "--strict" in sys.argv[1:]
    DIST_CONTENT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Validate shared modules directly
    for sname in SHARED_ORDER:
        spath = SHARED_DIR / f"{sname}.py"
        if spath.exists():
            raw = spath.read_text(encoding="utf-8")
            ast.parse(raw, filename=str(spath))

    # 2. Bundle launcher
    launcher_out, l_lines = bundle_launcher()
    print(f"[OK] {launcher_out.relative_to(ROOT)} ({l_lines} lines)")

    # 3. Bundle optional keytest utility if present
    keytest_out = DIST_DIR / "keytest.py"
    if bundle_game("keytest", keytest_out):
        print(f"[OK] {keytest_out.relative_to(ROOT)}")

    # 4. Bundle all games in manifest
    missing = []
    built = 0
    for game_name, out_name in GAME_MANIFEST:
        out_path = DIST_CONTENT_DIR / out_name
        if bundle_game(game_name, out_path):
            size_kb = out_path.stat().st_size / 1024.0
            print(f"[OK] {out_path.relative_to(ROOT)} ({size_kb:.1f} KB)")
            built += 1
        else:
            missing.append(game_name)
            print(f"[SKIP] games/{game_name}/main.py not yet implemented")

    if strict and missing:
        print(f"[FAIL] Missing games in strict mode: {', '.join(missing)}", file=sys.stderr)
        return 1

    print(f"Bundle complete: launcher + {built}/{len(GAME_MANIFEST)} games validated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
