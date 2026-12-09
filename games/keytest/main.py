# games/keytest/main.py — Hardware casioplot.getkey() calibration utility

from shared.display import (
    SCREEN_W,
    SCREEN_H,
    BG_COLOR,
    WHITE,
    YELLOW,
    CYAN,
    GREEN,
    LIGHT_GRAY,
    DARK_GRAY,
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
from shared.ui import (
    UI_HEADER_H,
    UI_STATUS_H,
    draw_header,
    draw_status_bar,
    draw_box,
)

MAX_HISTORY = 6


def _draw_static():
    clear_screen(BG_COLOR)
    draw_header("Keytest Calibration", "CG100")
    draw_status_bar("Press any key. BACK x2 to exit.")
    draw_box(12, UI_HEADER_H + 8, 174, 158, (22, 28, 42), DARK_GRAY, 1)
    draw_box(196, UI_HEADER_H + 8, 176, 158, (22, 28, 42), DARK_GRAY, 1)
    draw_string(20, UI_HEADER_H + 14, "Last Keycode:", LIGHT_GRAY, "small")
    draw_string(20, UI_HEADER_H + 74, "Current Map:", LIGHT_GRAY, "small")
    draw_string(20, UI_HEADER_H + 90, "UP:%d DN:%d" % (KEY_UP, KEY_DOWN), WHITE, "small")
    draw_string(20, UI_HEADER_H + 106, "LT:%d RT:%d" % (KEY_LEFT, KEY_RIGHT), WHITE, "small")
    draw_string(20, UI_HEADER_H + 122, "OK:%d EX:%d" % (KEY_OK, KEY_EXE), WHITE, "small")
    draw_string(20, UI_HEADER_H + 138, "BACK:%d" % KEY_BACK, WHITE, "small")
    draw_string(204, UI_HEADER_H + 14, "Recent Presses:", LIGHT_GRAY, "small")
    show_screen()


def _draw_dynamic(last_key, history):
    fill_rect(18, UI_HEADER_H + 30, 162, 40, (22, 28, 42))
    if last_key == KEY_NONE:
        draw_string(24, UI_HEADER_H + 38, "Waiting...", CYAN, "medium")
    else:
        draw_string(24, UI_HEADER_H + 32, "Code: %d" % last_key, YELLOW, "medium")
        draw_string(24, UI_HEADER_H + 52, "Map:  %s" % key_name(last_key), GREEN, "small")

    fill_rect(202, UI_HEADER_H + 30, 164, 128, (22, 28, 42))
    y = UI_HEADER_H + 34
    for idx in range(len(history)):
        code = history[idx]
        draw_string(206, y, "%d) %d (%s)" % (idx + 1, code, key_name(code)), WHITE, "small")
        y += 20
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
        if len(history) > MAX_HISTORY:
            history.pop()
        if is_back_key(k):
            back_streak += 1
        else:
            back_streak = 0
        _draw_dynamic(last_key, history)
        if back_streak >= 2:
            break


if __name__ == "__main__":
    main()
