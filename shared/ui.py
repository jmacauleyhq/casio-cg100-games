# shared/ui.py — Menus, status bars, 2D grid & cursor helpers for Casio fx-CG100

from shared.display import (
    SCREEN_W,
    SCREEN_H,
    BLACK,
    WHITE,
    CYAN,
    YELLOW,
    GRAY,
    DARK_GRAY,
    LIGHT_GRAY,
    BG_COLOR,
    fill_rect,
    draw_rect,
    draw_hline,
    draw_vline,
    draw_string,
    clear_screen,
    show_screen,
)
from shared.input import (
    KEY_UP,
    KEY_DOWN,
    KEY_OK,
    KEY_EXE,
    KEY_BACK,
    is_confirm_key,
    is_back_key,
    wait_key,
)

UI_HEADER_H = 20
UI_STATUS_H = 18
UI_HEADER_BG = (28, 36, 54)
UI_STATUS_BG = (24, 30, 44)
UI_PANEL_BG = (22, 28, 42)
UI_SELECT_BG = (45, 95, 170)

_UI_CHAR_W = {
    "small": 6,
    "medium": 8,
    "large": 12,
}


def text_pixel_width(text, size="medium"):
    cw = _UI_CHAR_W.get(size, 8)
    return len(str(text)) * cw


def draw_centered_text(y, text, color=WHITE, size="medium", x_start=0, width=SCREEN_W):
    s = str(text)
    tw = text_pixel_width(s, size)
    x = x_start + (width - tw) // 2
    if x < x_start:
        x = x_start
    draw_string(x, y, s, color, size)


def draw_header(title, right_text="", bg=UI_HEADER_BG, fg=WHITE):
    fill_rect(0, 0, SCREEN_W, UI_HEADER_H, bg)
    draw_hline(0, UI_HEADER_H - 1, SCREEN_W, DARK_GRAY)
    draw_string(6, 3, str(title), fg, "medium")
    if right_text:
        rt = str(right_text)
        rx = SCREEN_W - text_pixel_width(rt, "small") - 6
        if rx < 6:
            rx = 6
        draw_string(rx, 5, rt, LIGHT_GRAY, "small")


def draw_status_bar(text, bg=UI_STATUS_BG, fg=LIGHT_GRAY):
    y0 = SCREEN_H - UI_STATUS_H
    fill_rect(0, y0, SCREEN_W, UI_STATUS_H, bg)
    draw_hline(0, y0, SCREEN_W, DARK_GRAY)
    draw_string(6, y0 + 4, str(text), fg, "small")


def draw_box(x, y, w, h, fill_color=UI_PANEL_BG, border_color=WHITE, border_width=1):
    fill_rect(x, y, w, h, fill_color)
    if border_width > 0:
        draw_rect(x, y, w, h, border_color, border_width)


def draw_popup(title, lines, border_color=CYAN, bg=UI_PANEL_BG):
    line_h = 16
    box_w = 260
    box_h = 44 + len(lines) * line_h
    if box_h > SCREEN_H - 24:
        box_h = SCREEN_H - 24
    x0 = (SCREEN_W - box_w) // 2
    y0 = (SCREEN_H - box_h) // 2
    draw_box(x0, y0, box_w, box_h, bg, border_color, 2)
    draw_centered_text(y0 + 10, title, YELLOW, "medium", x0, box_w)
    draw_hline(x0 + 10, y0 + 28, box_w - 20, DARK_GRAY)
    cy = y0 + 34
    for line in lines:
        draw_centered_text(cy, line, WHITE, "small", x0, box_w)
        cy += line_h


def draw_grid_lines(x0, y0, cols, rows, cell_w, cell_h, color=GRAY):
    total_w = cols * cell_w
    total_h = rows * cell_h
    for r in range(rows + 1):
        draw_hline(x0, y0 + r * cell_h, total_w + 1, color)
    for c in range(cols + 1):
        draw_vline(x0 + c * cell_w, y0, total_h + 1, color)


def draw_grid_cell(x0, y0, col, row, cell_w, cell_h, fill_color, pad=1):
    px = x0 + col * cell_w + pad
    py = y0 + row * cell_h + pad
    pw = cell_w - pad * 2
    ph = cell_h - pad * 2
    if pw > 0 and ph > 0:
        fill_rect(px, py, pw, ph, fill_color)


def draw_cursor(x0, y0, col, row, cell_w, cell_h, color=YELLOW, thickness=2):
    px = x0 + col * cell_w
    py = y0 + row * cell_h
    draw_rect(px, py, cell_w, cell_h, color, thickness)


def draw_menu(title, items, selected_idx, subtitle="OK:Select  BACK:Exit"):
    clear_screen(BG_COLOR)
    draw_header(title)
    draw_status_bar(subtitle)
    row_h = 22
    start_y = UI_HEADER_H + 10
    for idx in range(len(items)):
        y = start_y + idx * row_h
        if y + row_h > SCREEN_H - UI_STATUS_H:
            break
        if idx == selected_idx:
            fill_rect(24, y, SCREEN_W - 48, row_h - 2, UI_SELECT_BG)
            draw_string(34, y + 4, "> " + str(items[idx]), YELLOW, "medium")
        else:
            draw_string(34, y + 4, "  " + str(items[idx]), WHITE, "medium")
    show_screen()


def run_menu(title, items, subtitle="OK:Select  BACK:Exit"):
    if not items:
        return -1
    sel = 0
    row_h = 22
    start_y = UI_HEADER_H + 10
    draw_menu(title, items, sel, subtitle)
    while True:
        k = wait_key()
        prev = sel
        if k == KEY_UP:
            sel = (sel - 1) % len(items)
        elif k == KEY_DOWN:
            sel = (sel + 1) % len(items)
        elif is_confirm_key(k):
            return sel
        elif is_back_key(k):
            return -1
        if sel != prev:
            # Incremental redraw of only the two changed rows
            for idx in (prev, sel):
                y = start_y + idx * row_h
                if y + row_h <= SCREEN_H - UI_STATUS_H:
                    if idx == sel:
                        fill_rect(24, y, SCREEN_W - 48, row_h - 2, UI_SELECT_BG)
                        draw_string(34, y + 4, "> " + str(items[idx]), YELLOW, "medium")
                    else:
                        fill_rect(24, y, SCREEN_W - 48, row_h - 2, BG_COLOR)
                        draw_string(34, y + 4, "  " + str(items[idx]), WHITE, "medium")
            show_screen()


def show_game_over(title, score_text, prompt="OK:Retry  BACK:Exit"):
    draw_popup(title, [score_text, "", prompt])
    show_screen()
    while True:
        k = wait_key()
        if is_confirm_key(k):
            return True
        if is_back_key(k):
            return False
