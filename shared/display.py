# shared/display.py — Casio fx-CG100 384x216 RGB display wrapper + PC fallback

try:
    import casioplot
    HAS_CASIOPLOT = True
except ImportError:
    casioplot = None
    HAS_CASIOPLOT = False

SCREEN_W = 384
SCREEN_H = 216

# Standard RGB palette
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (220, 40, 40)
GREEN = (40, 190, 60)
BLUE = (40, 110, 230)
YELLOW = (240, 210, 40)
CYAN = (40, 210, 220)
MAGENTA = (200, 60, 200)
ORANGE = (240, 140, 30)
GRAY = (128, 128, 128)
DARK_GRAY = (48, 48, 56)
LIGHT_GRAY = (200, 200, 208)
BG_COLOR = (18, 22, 30)

# PC fallback state (unused on calculator)
_disp_headless = False
_disp_draw_ops = 0
# PC_TK_START
_disp_tk_tried = False
_disp_tk_root = None
_disp_tk_canvas = None
_disp_tk_scale = 2
_disp_key_callback = None
_disp_tk_keymap = {}
# PC_TK_END


def is_calculator():
    return HAS_CASIOPLOT


def set_headless(flag=True):
    global _disp_headless
    _disp_headless = bool(flag)


def is_headless():
    return _disp_headless


def set_key_callback(fn, keymap=None):
    # PC_TK_START
    global _disp_key_callback, _disp_tk_keymap
    _disp_key_callback = fn
    if keymap is not None:
        _disp_tk_keymap = keymap
    # PC_TK_END
    return None


# PC_TK_START
def _disp_rgb_hex(color):
    r = color[0]
    g = color[1]
    b = color[2]
    if r < 0:
        r = 0
    elif r > 255:
        r = 255
    if g < 0:
        g = 0
    elif g > 255:
        g = 255
    if b < 0:
        b = 0
    elif b > 255:
        b = 255
    return "#%02x%02x%02x" % (r, g, b)


def _disp_on_tk_key(event):
    if _disp_key_callback is None:
        return
    sym = getattr(event, "keysym", "")
    if sym in _disp_tk_keymap:
        _disp_key_callback(_disp_tk_keymap[sym])


def _disp_ensure_tk():
    global _disp_tk_tried, _disp_tk_root, _disp_tk_canvas, _disp_headless
    if HAS_CASIOPLOT or _disp_headless or _disp_tk_tried:
        return _disp_tk_canvas is not None
    _disp_tk_tried = True
    try:
        import os
        if os.environ.get("CG100_HEADLESS") == "1":
            _disp_headless = True
            return False
    except Exception:
        pass
    try:
        import tkinter as tk
        root = tk.Tk()
        root.title("Casio fx-CG100 Simulator (384x216)")
        root.resizable(False, False)
        canvas = tk.Canvas(
            root,
            width=SCREEN_W * _disp_tk_scale,
            height=SCREEN_H * _disp_tk_scale,
            bg="#ffffff",
            highlightthickness=0,
        )
        canvas.pack()
        root.bind("<KeyPress>", _disp_on_tk_key)
        _disp_tk_root = root
        _disp_tk_canvas = canvas
        return True
    except Exception:
        _disp_headless = True
        return False
# PC_TK_END


def pump_events():
    # PC_TK_START
    if HAS_CASIOPLOT or _disp_tk_root is None:
        return
    try:
        _disp_tk_root.update_idletasks()
        _disp_tk_root.update()
    except Exception:
        pass
    # PC_TK_END
    return None


def set_pixel(x, y, color):
    global _disp_draw_ops
    ix = int(x)
    iy = int(y)
    if ix < 0 or ix >= SCREEN_W or iy < 0 or iy >= SCREEN_H:
        return
    if HAS_CASIOPLOT:
        casioplot.set_pixel(ix, iy, color)
        return
    _disp_draw_ops += 1
    # PC_TK_START
    if _disp_ensure_tk():
        s = _disp_tk_scale
        _disp_tk_canvas.create_rectangle(
            ix * s, iy * s, (ix + 1) * s, (iy + 1) * s,
            outline="", fill=_disp_rgb_hex(color)
        )
    # PC_TK_END


def fill_rect(x, y, w, h, color):
    global _disp_draw_ops
    x0 = int(x)
    y0 = int(y)
    x1 = int(x + w)
    y1 = int(y + h)
    if x0 < 0:
        x0 = 0
    if y0 < 0:
        y0 = 0
    if x1 > SCREEN_W:
        x1 = SCREEN_W
    if y1 > SCREEN_H:
        y1 = SCREEN_H
    if x0 >= x1 or y0 >= y1:
        return
    if HAS_CASIOPLOT:
        sp = casioplot.set_pixel
        rx = range(x0, x1)
        for py in range(y0, y1):
            for px in rx:
                sp(px, py, color)
        return
    _disp_draw_ops += 1
    # PC_TK_START
    if _disp_ensure_tk():
        s = _disp_tk_scale
        _disp_tk_canvas.create_rectangle(
            x0 * s, y0 * s, x1 * s, y1 * s,
            outline="", fill=_disp_rgb_hex(color)
        )
    # PC_TK_END


def draw_hline(x, y, length, color):
    fill_rect(x, y, length, 1, color)


def draw_vline(x, y, length, color):
    fill_rect(x, y, 1, length, color)


def draw_rect(x, y, w, h, color, thickness=1):
    if w <= 0 or h <= 0 or thickness <= 0:
        return
    t = int(thickness)
    if t * 2 >= w or t * 2 >= h:
        fill_rect(x, y, w, h, color)
        return
    fill_rect(x, y, w, t, color)
    fill_rect(x, y + h - t, w, t, color)
    fill_rect(x, y + t, t, h - 2 * t, color)
    fill_rect(x + w - t, y + t, t, h - 2 * t, color)


def draw_circle(cx, cy, r, color):
    cx = int(cx)
    cy = int(cy)
    r = int(r)
    if r <= 0:
        set_pixel(cx, cy, color)
        return
    x = r
    y = 0
    err = 1 - r
    while x >= y:
        set_pixel(cx + x, cy + y, color)
        set_pixel(cx + y, cy + x, color)
        set_pixel(cx - y, cy + x, color)
        set_pixel(cx - x, cy + y, color)
        set_pixel(cx - x, cy - y, color)
        set_pixel(cx - y, cy - x, color)
        set_pixel(cx + y, cy - x, color)
        set_pixel(cx + x, cy - y, color)
        y += 1
        if err < 0:
            err += 2 * y + 1
        else:
            x -= 1
            err += 2 * (y - x) + 1


def fill_circle(cx, cy, r, color):
    cx = int(cx)
    cy = int(cy)
    r = int(r)
    if r <= 0:
        set_pixel(cx, cy, color)
        return
    r2 = r * r
    dx = r
    for dy in range(0, r + 1):
        while dx > 0 and dx * dx + dy * dy > r2:
            dx -= 1
        span = dx * 2 + 1
        fill_rect(cx - dx, cy + dy, span, 1, color)
        if dy != 0:
            fill_rect(cx - dx, cy - dy, span, 1, color)


def draw_string(x, y, text, color=WHITE, size="medium"):
    global _disp_draw_ops
    ix = int(x)
    iy = int(y)
    if ix < 0:
        ix = 0
    elif ix >= SCREEN_W:
        return
    if iy < 0:
        iy = 0
    elif iy >= SCREEN_H:
        return
    s_text = str(text)
    if HAS_CASIOPLOT:
        casioplot.draw_string(ix, iy, s_text, color, size)
        return
    _disp_draw_ops += 1
    # PC_TK_START
    if _disp_ensure_tk():
        sc = _disp_tk_scale
        fsize = 10
        if size == "small":
            fsize = 8
        elif size == "large":
            fsize = 14
        _disp_tk_canvas.create_text(
            ix * sc, iy * sc,
            text=s_text,
            anchor="nw",
            fill=_disp_rgb_hex(color),
            font=("Courier", fsize * sc, "bold"),
        )
    # PC_TK_END


def clear_screen(color=None):
    global _disp_draw_ops
    if HAS_CASIOPLOT:
        casioplot.clear_screen()
        if color is not None and color != WHITE:
            fill_rect(0, 0, SCREEN_W, SCREEN_H, color)
        return
    _disp_draw_ops += 1
    # PC_TK_START
    if _disp_ensure_tk():
        _disp_tk_canvas.delete("all")
        bg = _disp_rgb_hex(color if color is not None else WHITE)
        _disp_tk_canvas.configure(bg=bg)
    # PC_TK_END


def show_screen():
    if HAS_CASIOPLOT:
        casioplot.show_screen()
        return
    pump_events()


def get_draw_ops():
    return _disp_draw_ops


def reset_draw_ops():
    global _disp_draw_ops
    _disp_draw_ops = 0
