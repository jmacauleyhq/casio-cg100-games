# launcher/launcher.py — Minimal Casio fx-CG100 game launcher (<100 lines)
try:
    import casioplot
except ImportError:
    casioplot = None
def _opt(n):
    try: return __import__(n)
    except ImportError: return None
gc, os, sys, time = _opt("gc"), _opt("os"), _opt("sys"), _opt("time")
K_UP, K_DN, K_OK, K_EX, K_BK = 14, 34, 24, 95, 22
LABELS = {"snake": "Snake", "2048": "2048", "minesweeper": "Minesweeper", "tetris": "Tetris", "checkers": "Checkers (2P)", "chess": "Chess (2P)"}
ORDER = ["snake", "2048", "minesweeper", "tetris", "checkers", "chess"]
HINT = "UP/DN:Move  OK:Play  BACK:Exit"
def _rect(x, y, w, h, c):
    if not casioplot: return
    sp = casioplot.set_pixel
    for py in range(max(0, y), min(216, y + h)):
        for px in range(max(0, x), min(384, x + w)):
            sp(px, py, c)
def _text(x, y, s, c=(255, 255, 255), sz="medium"):
    if casioplot: casioplot.draw_string(max(0, min(383, x)), max(0, min(215, y)), str(s), c, sz)
def _find_games():
    if os and hasattr(os, "listdir"):
        for d in ("content", "games/content", "/games/content", "."):
            try:
                names = [f[:-3] for f in os.listdir(d) if f.endswith(".py") and f[:-3] in LABELS]
                if names: return d, [(LABELS[n], n) for n in ORDER if n in names]
            except Exception: pass
    return "content", [(LABELS[n], n) for n in ORDER]
def _draw_row(games, idx, sel):
    y = 30 + idx * 24
    if y + 22 <= 196:
        _rect(24, y, 336, 22, (45, 95, 170) if idx == sel else (18, 22, 30))
        _text(34, y + 4, ("> " if idx == sel else "  ") + games[idx][0], (240, 210, 40) if idx == sel else (255, 255, 255))
def _draw_all(games, sel, msg=HINT):
    if casioplot: casioplot.clear_screen()
    _rect(0, 0, 384, 216, (18, 22, 30))
    _rect(0, 0, 384, 22, (28, 36, 54))
    _text(8, 4, "CG100 Games")
    _rect(0, 198, 384, 18, (24, 30, 44))
    _text(8, 201, msg, (200, 200, 208), "small")
    for i in range(len(games)): _draw_row(games, i, sel)
    if casioplot: casioplot.show_screen()
def _launch(content_dir, mod_name):
    if sys and hasattr(sys, "path") and content_dir not in sys.path: sys.path.insert(0, content_dir)
    loaded, mod = None, None
    for target in (mod_name, "content." + mod_name, "games.content." + mod_name):
        try:
            loaded, mod = target, __import__(target, None, None, ["main"])
            break
        except ImportError: pass
    if mod is None: return "Put " + mod_name + ".py beside launcher"
    try:
        if not getattr(mod, "_cg100_ran", False) and hasattr(mod, "main"): mod.main()
        mod._cg100_ran = False
    finally:
        if sys and hasattr(sys, "modules") and loaded in sys.modules: del sys.modules[loaded]
        if gc and hasattr(gc, "collect"): gc.collect()
    return HINT
def main():
    content_dir, games = _find_games()
    sel, last_k = 0, 0
    _draw_all(games, sel)
    while games:
        k = casioplot.getkey() if (casioplot and hasattr(casioplot, "getkey")) else None
        if not k or k <= 0:
            last_k = 0
            if not casioplot: break
            if time and hasattr(time, "sleep"): time.sleep(0.02)
            continue
        if k == last_k:
            if time and hasattr(time, "sleep"): time.sleep(0.02)
            continue
        last_k = k
        prev = sel
        if k == K_UP: sel = (sel - 1) % len(games)
        elif k == K_DN: sel = (sel + 1) % len(games)
        elif k == K_OK or k == K_EX:
            _draw_all(games, sel, _launch(content_dir, games[sel][1]))
            last_k = K_BK
        elif k == K_BK: break
        if sel != prev:
            _draw_row(games, prev, sel)
            _draw_row(games, sel, sel)
            if casioplot: casioplot.show_screen()
if __name__ == "__main__" or casioplot: main()
