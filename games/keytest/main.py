# games/keytest/main.py — Compact hardware casioplot.getkey() calibration utility

from shared.display import (
    BG_COLOR,
    WHITE,
    YELLOW,
    CYAN,
    GREEN,
    LIGHT_GRAY,
    fill_rect,
    draw_string,
    clear_screen,
    show_screen,
)
from shared.input import (
    KEY_NONE,
    KEY_UP,
    KEY_DOWN,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_OK,
    KEY_EXE,
    KEY_BACK,
    key_name,
    is_back_key,
    wait_key,
)


def _draw_static():
    clear_screen(BG_COLOR)
    fill_rect(0, 0, 384, 20, (28, 36, 54))
    draw_string(6, 3, "Keytest Calibration", WHITE, "medium")
    fill_rect(0, 198, 384, 18, (24, 30, 44))
    draw_string(6, 202, "Press keys. BACK x2 to exit.", LIGHT_GRAY, "small")
    draw_string(12, 92, "UP:%d DN:%d LT:%d RT:%d" % (KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT), WHITE, "small")
    draw_string(12, 110, "OK:%d EX:%d BACK:%d" % (KEY_OK, KEY_EXE, KEY_BACK), WHITE, "small")
    draw_string(210, 28, "Recent:", LIGHT_GRAY, "small")
    show_screen()


def _draw_dynamic(last_key, history):
    fill_rect(12, 28, 190, 56, BG_COLOR)
    if last_key == KEY_NONE:
        draw_string(12, 34, "Waiting...", CYAN, "medium")
    else:
        draw_string(12, 32, "Code: %d" % last_key, YELLOW, "medium")
        draw_string(12, 54, "Map:  %s" % key_name(last_key), GREEN, "small")
    fill_rect(210, 44, 166, 140, BG_COLOR)
    y = 46
    for idx in range(len(history)):
        c = history[idx]
        draw_string(210, y, "%d) %d (%s)" % (idx + 1, c, key_name(c)), WHITE, "small")
        y += 22
    show_screen()


def main():
    _draw_static()
    history = []
    last_key = KEY_NONE
    back_streak = 0
    _draw_dynamic(last_key, history)
    while True:
        k = wait_key()
        if k == KEY_NONE:
            break
        last_key = k
        history.insert(0, k)
        if len(history) > 6:
            history.pop()
        back_streak = back_streak + 1 if is_back_key(k) else 0
        _draw_dynamic(last_key, history)
        if back_streak >= 2:
            break


if __name__ == "__main__":
    main()
