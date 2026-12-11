# shared/input.py — Casio fx-CG100 casioplot.getkey() constants + PC fallback

try:
    import casioplot
    _INP_HAS_CASIOPLOT = True
except ImportError:
    casioplot = None
    _INP_HAS_CASIOPLOT = False

try:
    import time
except ImportError:
    time = None

from shared.display import pump_events, set_key_callback

# Centralized Casio fx-CG100 integer keycodes (calibrated on hardware via keytest.py).
KEY_NONE = -1
KEY_UP = 14
KEY_DOWN = 34
KEY_LEFT = 23
KEY_RIGHT = 25
KEY_OK = 24
KEY_EXE = 95
KEY_BACK = 22
KEY_EXIT = 22
KEY_SHIFT = 78
KEY_ALPHA = 77
KEY_OPTN = 68
KEY_AC = 44
# Secondary 2P vertical controls (right-side keys above EXE; recalibrate via keytest.py if needed).
KEY_P2_UP = 75
KEY_P2_DOWN = 85

KEY_0 = 71
KEY_1 = 72
KEY_2 = 62
KEY_3 = 52
KEY_4 = 73
KEY_5 = 63
KEY_6 = 53
KEY_7 = 74
KEY_8 = 64
KEY_9 = 54

_KEY_NAMES = {
    KEY_UP: "UP", KEY_DOWN: "DOWN", KEY_LEFT: "LEFT", KEY_RIGHT: "RIGHT",
    KEY_OK: "OK", KEY_EXE: "EXE", KEY_BACK: "BACK", KEY_SHIFT: "SHIFT",
    KEY_ALPHA: "ALPHA", KEY_OPTN: "OPTN", KEY_AC: "AC",
    KEY_P2_UP: "P2_UP", KEY_P2_DOWN: "P2_DOWN",
    KEY_0: "0", KEY_1: "1", KEY_2: "2", KEY_3: "3", KEY_4: "4",
    KEY_5: "5", KEY_6: "6", KEY_7: "7", KEY_8: "8", KEY_9: "9",
}

# PC_TK_START
_PC_TK_KEYMAP = {
    "Up": KEY_UP, "w": KEY_UP, "W": KEY_UP, "Down": KEY_DOWN, "s": KEY_DOWN, "S": KEY_DOWN,
    "Left": KEY_LEFT, "a": KEY_LEFT, "A": KEY_LEFT, "Right": KEY_RIGHT, "d": KEY_RIGHT, "D": KEY_RIGHT,
    "Return": KEY_OK, "space": KEY_OK, "KP_Enter": KEY_EXE, "e": KEY_EXE, "E": KEY_EXE,
    "Escape": KEY_BACK, "BackSpace": KEY_BACK, "q": KEY_BACK, "Q": KEY_BACK,
    "Shift_L": KEY_SHIFT, "Shift_R": KEY_SHIFT, "f": KEY_SHIFT, "F": KEY_SHIFT,
    "o": KEY_OPTN, "O": KEY_OPTN, "i": KEY_P2_UP, "I": KEY_P2_UP,
    "k": KEY_P2_DOWN, "K": KEY_P2_DOWN, "0": KEY_0, "1": KEY_1, "2": KEY_2, "3": KEY_3,
    "4": KEY_4, "5": KEY_5, "6": KEY_6, "7": KEY_7, "8": KEY_8, "9": KEY_9,
}
# PC_TK_END

_inp_queue = []
_inp_soft_ticks = 0
_inp_hw_held = KEY_NONE
_inp_hw_next_ms = 0
_HW_REPEAT_KEYS = (KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_P2_UP, KEY_P2_DOWN)
_HW_REPEAT_DELAY_MS = 200
_HW_REPEAT_RATE_MS = 95


def inject_key(keycode):
    if keycode is not None and keycode != KEY_NONE:
        _inp_queue.append(int(keycode))


def inject_keys(keycodes):
    for k in keycodes:
        inject_key(k)


def clear_key_queue():
    del _inp_queue[:]


def key_name(keycode):
    if keycode in _KEY_NAMES:
        return _KEY_NAMES[keycode]
    return "KEY_" + str(keycode)


def is_confirm_key(keycode):
    return keycode == KEY_OK or keycode == KEY_EXE


def is_back_key(keycode):
    return keycode == KEY_BACK or keycode == KEY_EXIT


def sleep_ms(ms):
    global _inp_soft_ticks
    if ms <= 0:
        return
    _inp_soft_ticks += int(ms)
    if time is not None and hasattr(time, "sleep_ms"):
        time.sleep_ms(int(ms))
    elif time is not None and hasattr(time, "sleep"):
        time.sleep(ms / 1000.0)
    else:
        n = int(ms) * 250
        while n > 0:
            n -= 1


def ticks_ms():
    if time is not None and hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    if time is not None and hasattr(time, "monotonic"):
        return int(time.monotonic() * 1000)
    if time is not None and hasattr(time, "time"):
        return int(time.time() * 1000)
    return _inp_soft_ticks


def ticks_diff(t1, t0):
    if time is not None and hasattr(time, "ticks_diff"):
        return time.ticks_diff(t1, t0)
    return t1 - t0


def get_held_key():
    """Return the currently held hardware keycode without debounce/repeat delay (or KEY_NONE)."""
    if _INP_HAS_CASIOPLOT and hasattr(casioplot, "getkey"):
        raw = casioplot.getkey()
        if raw is not None and raw > 0:
            return int(raw)
    return KEY_NONE


def get_key():
    global _inp_hw_held, _inp_hw_next_ms
    if _inp_queue:
        return _inp_queue.pop(0)
    if _INP_HAS_CASIOPLOT:
        if hasattr(casioplot, "getkey"):
            raw = casioplot.getkey()
            if raw is None or raw <= 0:
                _inp_hw_held = KEY_NONE
                return KEY_NONE
            k = int(raw)
            now = ticks_ms()
            if k != _inp_hw_held:
                _inp_hw_held = k
                _inp_hw_next_ms = now + _HW_REPEAT_DELAY_MS
                return k
            if k in _HW_REPEAT_KEYS and ticks_diff(now, _inp_hw_next_ms) >= 0:
                _inp_hw_next_ms = now + _HW_REPEAT_RATE_MS
                return k
            return KEY_NONE
        return KEY_NONE
    pump_events()
    if _inp_queue:
        return _inp_queue.pop(0)
    return KEY_NONE


def wait_key(poll_ms=10, timeout_ms=None):
    start = ticks_ms() if timeout_ms is not None else 0
    while True:
        k = get_key()
        if k != KEY_NONE:
            return k
        if timeout_ms is not None and ticks_diff(ticks_ms(), start) >= timeout_ms:
            return KEY_NONE
        sleep_ms(poll_ms)


# PC_TK_START
set_key_callback(inject_key, _PC_TK_KEYMAP)
# PC_TK_END
