"""《一箭又一箭》Tkinter 图形界面。

本文件只负责界面与交互；可测试的规则在 game/core.py，关卡数据在 game/levels.py。
"""

from __future__ import annotations

import math
import tkinter as tk
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from .core import (
    ARROW_CHARS,
    DIRS,
    Board,
    Move,
    greedy_solution_from_board,
    is_solved,
    parse_level,
    path_is_clear,
    remaining,
    removable_cells,
)
from .levels import LEVELS

# 配色：深色背景 + 高对比箭头颜色
BG = "#0b1220"
PANEL = "#111c2e"
PANEL_2 = "#16243a"
BORDER = "#26364f"
CELL_BG = "#0f1a2b"
CELL_BORDER = "#223149"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
ACCENT = "#38bdf8"
SUCCESS = "#4ade80"
DANGER = "#f87171"
WARNING = "#fbbf24"
ARROW_COLORS = {"^": "#f472b6", "v": "#34d399", "<": "#fbbf24", ">": "#60a5fa"}

FONT_FAMILY = "Microsoft YaHei"
FONT_TITLE = (FONT_FAMILY, 40, "bold")
FONT_SUBTITLE = (FONT_FAMILY, 14)
FONT_H1 = (FONT_FAMILY, 24, "bold")
FONT_H2 = (FONT_FAMILY, 16, "bold")
FONT_BODY = (FONT_FAMILY, 11)
FONT_BUTTON = (FONT_FAMILY, 12, "bold")
FONT_HUD = (FONT_FAMILY, 11, "bold")
FONT_STAT = (FONT_FAMILY, 20, "bold")
FONT_SMALL = (FONT_FAMILY, 9)
FONT_STARS = (FONT_FAMILY, 26, "bold")

BOARD_CANVAS = 620
BOARD_PX = 580


def make_button(parent: tk.Misc, text: str, command: Callable[[], None],
                bg: str = ACCENT, fg: str = "#07111f", width: int = 14,
                font: Tuple = FONT_BUTTON, padx: int = 12, pady: int = 8) -> tk.Button:
    button = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=bg,
        activeforeground=fg,
        disabledforeground="#64748b",
        relief="flat",
        bd=0,
        highlightthickness=0,
        cursor="hand2",
        font=font,
        width=width,
        padx=padx,
        pady=pady,
    )
    return button


def draw_token_arrow(canvas: tk.Canvas, cx: float, cy: float, direction: str,
                     cell: float, color: str, tags: Sequence[str],
                     token_fill: str = PANEL_2, token_outline: str = "#2b3d5c") -> List[int]:
    """在画布上画一个带圆形底托的方向箭头，返回 item id 列表。

    tags 会同时加在圆托和箭头上；另外为线条加上 line- 前缀、为圆托加上 token- 前缀，
    便于碰撞动画只改箭头颜色而不改圆托颜色。
    """
    ids: List[int] = []
    radius = cell * 0.31
    token = canvas.create_oval(
        cx - radius, cy - radius, cx + radius, cy + radius,
        fill=token_fill, outline=token_outline, width=2,
        tags=tuple(tags) + ((f"token-{tags[0]}",) if tags else ("token",)),
    )
    ids.append(token)
    stem = cell * 0.27
    if direction == ">":
        x1, y1, x2, y2 = cx - stem, cy, cx + stem, cy
    elif direction == "<":
        x1, y1, x2, y2 = cx + stem, cy, cx - stem, cy
    elif direction == "^":
        x1, y1, x2, y2 = cx, cy + stem, cx, cy - stem
    else:
        x1, y1, x2, y2 = cx, cy - stem, cx, cy + stem
    width = max(4, int(cell * 0.075))
    line = canvas.create_line(
        x1, y1, x2, y2,
        fill=color, width=width, arrow=tk.LAST,
        arrowshape=(int(max(10, cell * 0.13)), int(max(12, cell * 0.17)), int(max(5, cell * 0.065))),
        capstyle=tk.ROUND, joinstyle=tk.ROUND,
        tags=tuple(tags) + ((f"line-{tags[0]}",) if tags else ("line",)),
    )
    ids.append(line)
    return ids


class GameApp:
    """游戏窗口控制器。画面切换用重建 Frame 的方式，状态保存在实例属性里。"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("一箭又一箭 · Arrow Out")
        self.root.configure(bg=BG)
        self.root.geometry("1040x900")
        self.root.minsize(900, 800)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.screen: Optional[str] = None
        self.screen_frame: Optional[tk.Frame] = None
        self.board_wrap: Optional[tk.Frame] = None
        self.board_canvas: Optional[tk.Canvas] = None
        self.overlay: Optional[tk.Frame] = None
        self.toast_label: Optional[tk.Label] = None
        self.toast_job: Optional[str] = None
        self.hint_job: Optional[str] = None
        self.timer_job: Optional[str] = None

        self.level_index = 0
        self.level: Optional[Dict[str, object]] = None
        self.board: Optional[Board] = None
        self.initial_board: Optional[Board] = None
        self.initial_mistakes = 3
        self.mistakes_left = 3
        self.history: List[Dict[str, object]] = []
        self.seconds = 0
        self.status = "playing"
        self.busy = False
        self.auto_solving = False
        self.hint_cell: Optional[Tuple[int, int]] = None
        self.completed: Dict[int, int] = {}

        self.cell = 100.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.arrow_items: Dict[Tuple[int, int], Dict[str, int]] = {}

        self.level_label: Optional[tk.Label] = None
        self.remaining_label: Optional[tk.Label] = None
        self.mistakes_label: Optional[tk.Label] = None
        self.timer_label: Optional[tk.Label] = None
        self.undo_button: Optional[tk.Button] = None
        self.hint_button: Optional[tk.Button] = None
        self.auto_button: Optional[tk.Button] = None
        self.restart_button: Optional[tk.Button] = None

        self.show_start()

    # ------------------------------------------------------------------ 画面切换
    def _cancel_jobs(self) -> None:
        for attr in ("toast_job", "hint_job", "timer_job"):
            job = getattr(self, attr)
            if job:
                try:
                    self.root.after_cancel(job)
                except tk.TclError:
                    pass
                setattr(self, attr, None)

    def _clear_screen(self) -> None:
        self._stop_timer()
        if self.hint_job:
            try:
                self.root.after_cancel(self.hint_job)
            except tk.TclError:
                pass
            self.hint_job = None
        if self.toast_job:
            try:
                self.root.after_cancel(self.toast_job)
            except tk.TclError:
                pass
            self.toast_job = None
        if self.overlay is not None:
            try:
                self.overlay.destroy()
            except tk.TclError:
                pass
            self.overlay = None
        if self.screen_frame is not None:
            try:
                self.screen_frame.destroy()
            except tk.TclError:
                pass
        self.screen_frame = None
        self.board_canvas = None
        self.board_wrap = None
        self.toast_label = None
        self.level_label = None
        self.remaining_label = None
        self.mistakes_label = None
        self.timer_label = None
        self.undo_button = None
        self.hint_button = None
        self.auto_button = None
        self.restart_button = None

    def _new_screen(self, name: str) -> tk.Frame:
        self._clear_screen()
        self.screen = name
        frame = tk.Frame(self.root, bg=BG)
        frame.pack(fill="both", expand=True)
        self.screen_frame = frame
        return frame

    # ------------------------------------------------------------------ 开始页
    def show_start(self) -> None:
        frame = self._new_screen("start")
        header = tk.Frame(frame, bg=BG)
        header.pack(pady=(52, 6))
        tk.Label(header, text="一箭又一箭", font=FONT_TITLE, fg=TEXT, bg=BG).pack()
        tk.Label(header, text="Arrow Out · 把每一支箭都送出棋盘", font=FONT_SUBTITLE,
                 fg=MUTED, bg=BG).pack(pady=(6, 0))

        art = tk.Canvas(frame, width=760, height=230, bg=BG, highlightthickness=0)
        art.pack(pady=8)
        self._draw_start_art(art)

        buttons = tk.Frame(frame, bg=BG)
        buttons.pack(pady=(14, 0))
        make_button(buttons, "开始游戏", lambda: self.start_game(0),
                    bg=ACCENT, width=18, font=(FONT_FAMILY, 14, "bold")).pack(pady=6)
        make_button(buttons, "选择关卡", self.show_levels, bg=PANEL_2, fg=TEXT,
                    width=18, font=(FONT_FAMILY, 13, "bold")).pack(pady=6)
        make_button(buttons, "玩法说明", self.show_help, bg=PANEL_2, fg=TEXT,
                    width=18, font=(FONT_FAMILY, 13, "bold")).pack(pady=6)

        tk.Label(frame, text="2026 秋 · 软件工程补做 · 越长智 102402143", font=FONT_SMALL,
                 fg="#64748b", bg=BG).pack(side="bottom", pady=18)

    def _draw_start_art(self, canvas: tk.Canvas) -> None:
        # 一块很淡的 7×3 网格，上面放几支彩色箭头，作为主视觉。
        cell = 70
        ox, oy = (760 - 7 * cell) / 2, 30
        for r in range(3):
            for c in range(7):
                canvas.create_rectangle(
                    ox + c * cell + 4, oy + r * cell + 4,
                    ox + (c + 1) * cell - 4, oy + (r + 1) * cell - 4,
                    fill="#0d1728", outline="#1a2a40", width=1,
                )
        samples = [
            (0, 1, ">"), (0, 4, "^"), (1, 0, "v"), (1, 3, "<"),
            (1, 6, ">"), (2, 2, "^"), (2, 5, "v"),
        ]
        for r, c, d in samples:
            cx = ox + c * cell + cell / 2
            cy = oy + r * cell + cell / 2
            draw_token_arrow(canvas, cx, cy, d, cell * 0.82, ARROW_COLORS[d],
                             tags=("art",), token_fill="#13233a", token_outline="#2b3d5c")
        # 顶部装饰线
        canvas.create_line(ox, 18, 760 - ox, 18, fill="#1f3350", width=2)

    # ------------------------------------------------------------------ 关卡选择
    def show_levels(self) -> None:
        frame = self._new_screen("levels")
        tk.Label(frame, text="选择关卡", font=FONT_H1, fg=TEXT, bg=BG).pack(pady=(42, 6))
        tk.Label(frame, text="五个关卡均已用求解器验证可通关", font=FONT_BODY,
                 fg=MUTED, bg=BG).pack(pady=(0, 22))

        grid = tk.Frame(frame, bg=BG)
        grid.pack()
        for i, level in enumerate(LEVELS):
            card = tk.Frame(grid, bg=PANEL, highlightbackground=BORDER, highlightthickness=1,
                            width=285, height=190)
            card.grid(row=i // 3, column=i % 3, padx=12, pady=12)
            card.grid_propagate(False)
            stars = self.completed.get(i)
            star_text = ("★" * stars + "☆" * (3 - stars)) if stars else "尚未通关"
            star_color = WARNING if stars else "#64748b"
            tk.Label(card, text=f"第 {i + 1} 关", font=(FONT_FAMILY, 18, "bold"),
                     fg=TEXT, bg=PANEL).pack(anchor="w", padx=18, pady=(16, 2))
            tk.Label(card, text=str(level["name"]).split("·")[-1].strip(), font=FONT_H2,
                     fg=ACCENT, bg=PANEL).pack(anchor="w", padx=18)
            tk.Label(card, text=str(level["subtitle"]), font=FONT_SMALL, fg=MUTED,
                     bg=PANEL, wraplength=250, justify="left").pack(anchor="w", padx=18, pady=(6, 0))
            count = len(level["grid"]) * len(level["grid"][0])
            arrows = sum(str(row).count(ch) for row in level["grid"] for ch in ARROW_CHARS)
            tk.Label(card, text=f"{len(level['grid'])}×{len(level['grid'][0])} · {arrows} 支箭头 · 失误 {level['mistakes']} 次",
                     font=FONT_SMALL, fg="#7dd3fc", bg=PANEL).pack(anchor="w", padx=18, pady=(4, 0))
            tk.Label(card, text=star_text, font=(FONT_FAMILY, 12, "bold"),
                     fg=star_color, bg=PANEL).pack(anchor="w", padx=18, pady=(2, 0))
            make_button(card, "开始这一关", lambda idx=i: self.start_game(idx),
                        bg=ACCENT, width=12, padx=8, pady=4).pack(anchor="e", padx=16, pady=(4, 10))

        make_button(frame, "返回主页", self.show_start, bg=PANEL_2, fg=TEXT,
                    width=14).pack(side="bottom", pady=22)

    # ------------------------------------------------------------------ 玩法说明
    def show_help(self) -> None:
        frame = self._new_screen("help")
        tk.Label(frame, text="玩法说明", font=FONT_H1, fg=TEXT, bg=BG).pack(pady=(42, 16))
        text = (
            "棋盘上有若干带方向的箭头（↑ ↓ ← →）。\n\n"
            "点击某个箭头后，程序沿箭头方向逐格检查到棋盘边界：\n"
            "• 前方没有其他箭头 → 箭头飞出棋盘并消失；\n"
            "• 前方有其他箭头 → 箭头不能消失，会晃动、变红并提示“碰撞”，同时消耗 1 次失误；\n"
            "• 失误次数耗尽 → 本关失败，可以重新开始；\n"
            "• 清空本关全部箭头 → 通关，可以进入下一关。\n\n"
            "界面顶部显示当前关卡、剩余箭头、剩余失误和用时；\n"
            "底部提供“撤销 / 提示 / 自动通关 / 重新开始”四个按钮。\n\n"
            "小技巧：任何当前能飞出的箭头都是安全的，先找它们。\n"
            "被挡住时不要急着连点，先看清是哪一支箭挡在前面。"
        )
        box = tk.Frame(frame, bg=PANEL, highlightbackground=BORDER, highlightthickness=1,
                       padx=34, pady=26)
        box.pack(padx=80, pady=4)
        tk.Label(box, text=text, font=(FONT_FAMILY, 12), fg=TEXT, bg=PANEL,
                 justify="left", anchor="w").pack()
        make_button(frame, "返回主页", self.show_start, bg=PANEL_2, fg=TEXT,
                    width=14).pack(side="bottom", pady=22)

    # ------------------------------------------------------------------ 游戏页
    def start_game(self, level_index: int) -> None:
        self.level_index = level_index
        self.level = LEVELS[level_index]
        self.initial_board = parse_level(self.level["grid"])
        self.board = [row[:] for row in self.initial_board]
        self.initial_mistakes = int(self.level["mistakes"])
        self.mistakes_left = self.initial_mistakes
        self.history = []
        self.seconds = 0
        self.status = "playing"
        self.busy = False
        self.auto_solving = False
        self.hint_cell = None
        self.arrow_items = {}
        self._new_screen("game")
        self._build_game_screen()
        self._redraw_board()
        self._update_hud()
        self._start_timer()

    def _build_game_screen(self) -> None:
        assert self.screen_frame is not None
        frame = self.screen_frame

        top = tk.Frame(frame, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        top.pack(fill="x", padx=18, pady=(18, 8))

        left = tk.Frame(top, bg=PANEL)
        left.pack(side="left", padx=18, pady=12)
        self.level_label = tk.Label(left, text="", font=FONT_H2, fg=TEXT, bg=PANEL)
        self.level_label.pack(anchor="w")
        tk.Label(left, text="沿箭头方向检查到棋盘边界", font=FONT_SMALL, fg=MUTED,
                 bg=PANEL).pack(anchor="w", pady=(2, 0))

        stats = tk.Frame(top, bg=PANEL)
        stats.pack(side="left", expand=True)

        def stat_block(title: str) -> Tuple[tk.Label, tk.Label]:
            block = tk.Frame(stats, bg=PANEL)
            block.pack(side="left", padx=26)
            value = tk.Label(block, text="", font=FONT_STAT, fg=TEXT, bg=PANEL)
            value.pack()
            tk.Label(block, text=title, font=FONT_SMALL, fg=MUTED, bg=PANEL).pack()
            return value, value

        self.remaining_label, _ = stat_block("剩余箭头")
        self.mistakes_label, _ = stat_block("剩余失误")
        self.timer_label, _ = stat_block("用时")

        make_button(top, "返回主页", self.show_start, bg=PANEL_2, fg=TEXT,
                    width=8, font=FONT_SMALL, padx=8, pady=4).pack(side="right", padx=16, pady=18)

        self.board_wrap = tk.Frame(frame, bg=BG)
        self.board_wrap.pack(expand=True)
        self.board_canvas = tk.Canvas(self.board_wrap, width=BOARD_CANVAS, height=BOARD_CANVAS,
                                      bg=BG, highlightthickness=0)
        self.board_canvas.pack()
        self.board_canvas.bind("<Button-1>", self._on_canvas_click)

        bottom = tk.Frame(frame, bg=BG)
        bottom.pack(fill="x", padx=18, pady=(6, 16))
        self.toast_label = tk.Label(bottom, text="", font=FONT_BODY, fg=WARNING, bg=BG)
        self.toast_label.pack(pady=(0, 4))
        controls = tk.Frame(bottom, bg=BG)
        controls.pack()
        self.undo_button = make_button(controls, "撤销", self.undo, bg=PANEL_2, fg=TEXT, width=10, padx=10, pady=6)
        self.undo_button.pack(side="left", padx=6)
        self.hint_button = make_button(controls, "提示", self.hint, bg=PANEL_2, fg=TEXT, width=10, padx=10, pady=6)
        self.hint_button.pack(side="left", padx=6)
        self.auto_button = make_button(controls, "自动通关", self.auto_solve, bg=PANEL_2, fg=TEXT, width=10, padx=10, pady=6)
        self.auto_button.pack(side="left", padx=6)
        self.restart_button = make_button(controls, "重新开始", self.restart_level, bg=PANEL_2, fg=TEXT, width=10, padx=10, pady=6)
        self.restart_button.pack(side="left", padx=6)

    def _board_metrics(self) -> None:
        if self.board is None or self.board_canvas is None:
            return
        rows, cols = len(self.board), len(self.board[0])
        self.cell = BOARD_PX / max(rows, cols)
        board_w, board_h = self.cell * cols, self.cell * rows
        self.offset_x = (BOARD_CANVAS - board_w) / 2
        self.offset_y = (BOARD_CANVAS - board_h) / 2

    def _redraw_board(self) -> None:
        canvas = self.board_canvas
        if canvas is None or self.board is None:
            return
        canvas.delete("all")
        self.arrow_items = {}
        self._board_metrics()
        rows, cols = len(self.board), len(self.board[0])
        board_w, board_h = self.cell * cols, self.cell * rows
        canvas.create_rectangle(
            self.offset_x - 14, self.offset_y - 14,
            self.offset_x + board_w + 14, self.offset_y + board_h + 14,
            fill=PANEL, outline=BORDER, width=2,
        )
        for r in range(rows):
            for c in range(cols):
                x0 = self.offset_x + c * self.cell
                y0 = self.offset_y + r * self.cell
                x1 = x0 + self.cell
                y1 = y0 + self.cell
                is_hint = self.hint_cell == (r, c)
                canvas.create_rectangle(
                    x0 + 3, y0 + 3, x1 - 3, y1 - 3,
                    fill=CELL_BG, outline=(WARNING if is_hint else CELL_BORDER),
                    width=(3 if is_hint else 1),
                )
                direction = self.board[r][c]
                if direction is not None:
                    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                    tag = f"arrow-{r}-{c}"
                    draw_token_arrow(canvas, cx, cy, direction, self.cell,
                                     ARROW_COLORS[direction], tags=(tag,))
                    self.arrow_items[(r, c)] = {"tag": tag}
        if self.hint_cell is not None:
            canvas.create_rectangle(
                self.offset_x + self.hint_cell[1] * self.cell + 2,
                self.offset_y + self.hint_cell[0] * self.cell + 2,
                self.offset_x + (self.hint_cell[1] + 1) * self.cell - 2,
                self.offset_y + (self.hint_cell[0] + 1) * self.cell - 2,
                outline=WARNING, width=4, tags="hint-ring",
            )

    def _update_hud(self) -> None:
        if self.level_label is None or self.board is None:
            return
        self.level_label.config(text=str(self.level["name"]))
        self.remaining_label.config(text=str(remaining(self.board)))
        used = self.initial_mistakes - self.mistakes_left
        hearts = "♥" * self.mistakes_left + "♡" * used
        self.mistakes_label.config(text=hearts, fg=(DANGER if self.mistakes_left <= 1 else TEXT))
        self.timer_label.config(text=f"{self.seconds // 60:02d}:{self.seconds % 60:02d}")

    def _set_buttons_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for button in (self.undo_button, self.hint_button, self.auto_button, self.restart_button):
            if button is not None:
                button.config(state=state)

    def _toast(self, message: str, color: str = WARNING, ms: int = 1600) -> None:
        if self.toast_label is None:
            return
        if self.toast_job:
            try:
                self.root.after_cancel(self.toast_job)
            except tk.TclError:
                pass
            self.toast_job = None
        self.toast_label.config(text=message, fg=color)
        self.toast_job = self.root.after(ms, self._clear_toast)

    def _clear_toast(self) -> None:
        if self.toast_label is not None:
            self.toast_label.config(text="")
        self.toast_job = None

    # ------------------------------------------------------------------ 计时
    def _start_timer(self) -> None:
        self._stop_timer()
        self.seconds = 0
        self._update_hud()
        self.timer_job = self.root.after(1000, self._tick)

    def _tick(self) -> None:
        if self.screen != "game" or self.status != "playing":
            return
        self.seconds += 1
        self._update_hud()
        self.timer_job = self.root.after(1000, self._tick)

    def _stop_timer(self) -> None:
        if self.timer_job:
            try:
                self.root.after_cancel(self.timer_job)
            except tk.TclError:
                pass
            self.timer_job = None

    # ------------------------------------------------------------------ 点击处理
    def _cell_from_point(self, x: float, y: float) -> Optional[Tuple[int, int]]:
        if self.board is None:
            return None
        c = int((x - self.offset_x) // self.cell)
        r = int((y - self.offset_y) // self.cell)
        if 0 <= r < len(self.board) and 0 <= c < len(self.board[0]):
            return r, c
        return None

    def _on_canvas_click(self, event: tk.Event) -> None:
        if self.screen != "game" or self.status != "playing" or self.busy:
            return
        cell = self._cell_from_point(event.x, event.y)
        if cell is None or self.board is None:
            return
        r, c = cell
        direction = self.board[r][c]
        if direction is None:
            return
        if path_is_clear(self.board, r, c):
            self._clear_hint()
            self._remove_and_animate(r, c, self._after_manual_remove)
        else:
            self._mistake_click(r, c, direction)

    def _after_manual_remove(self) -> None:
        if self.board is not None and is_solved(self.board):
            self._finish_win(auto=False)
        else:
            self.busy = False
            self._set_buttons_enabled(True)

    def _remove_and_animate(self, r: int, c: int, callback: Callable[[], None]) -> None:
        if self.board is None or self.board_canvas is None:
            return
        direction = self.board[r][c]
        if direction is None:
            return
        self.board[r][c] = None
        self.history.append({"kind": "remove", "r": r, "c": c, "direction": direction})
        self.busy = True
        self._set_buttons_enabled(False)
        self._board_metrics()
        cx = self.offset_x + c * self.cell + self.cell / 2
        cy = self.offset_y + r * self.cell + self.cell / 2
        rows, cols = len(self.board), len(self.board[0])
        distance = (max(rows, cols) + 1.5) * self.cell
        dx = {"<": -distance, ">": distance}.get(direction, 0.0)
        dy = {"^": -distance, "v": distance}.get(direction, 0.0)
        self._redraw_board()
        self._update_hud()
        # 飞出的箭头画在空出来的格子中心，再沿方向移出画布。
        draw_token_arrow(self.board_canvas, cx, cy, direction, self.cell,
                         ARROW_COLORS[direction], tags=("flying",),
                         token_fill="#13233a", token_outline="#2b3d5c")
        self._animate_flying(dx, dy, 10, lambda: self._finish_fly(callback))

    def _animate_flying(self, dx: float, dy: float, steps: int, done: Callable[[], None]) -> None:
        canvas = self.board_canvas
        if canvas is None:
            done()
            return
        sx, sy = dx / steps, dy / steps

        def step(i: int) -> None:
            if canvas is None:
                done()
                return
            canvas.move("flying", sx, sy)
            if i + 1 >= steps:
                canvas.delete("flying")
                done()
            else:
                self.root.after(28, lambda: step(i + 1))

        step(0)

    def _finish_fly(self, callback: Callable[[], None]) -> None:
        callback()

    def _mistake_click(self, r: int, c: int, direction: str) -> None:
        self.busy = True
        self._set_buttons_enabled(False)
        self._clear_hint()
        self.mistakes_left -= 1
        self.history.append({"kind": "mistake", "r": r, "c": c})
        self._update_hud()
        self._toast("碰撞！前方被阻挡，失误 -1", DANGER, 1800)
        self._shake_arrow(r, c, direction, self._after_mistake)

    def _after_mistake(self) -> None:
        if self.mistakes_left <= 0:
            self._finish_fail()
        else:
            self.busy = False
            self._set_buttons_enabled(True)

    def _shake_arrow(self, r: int, c: int, direction: str, callback: Callable[[], None]) -> None:
        canvas = self.board_canvas
        if canvas is None:
            callback()
            return
        tag = f"arrow-{r}-{c}"
        line_tag = f"line-{tag}"
        token_tag = f"token-{tag}"
        try:
            canvas.itemconfigure(line_tag, fill=DANGER)
            canvas.itemconfigure(token_tag, outline=DANGER)
        except tk.TclError:
            pass
        x0 = self.offset_x + c * self.cell + 2
        y0 = self.offset_y + r * self.cell + 2
        x1 = x0 + self.cell - 4
        y1 = y0 + self.cell - 4
        ring = canvas.create_rectangle(x0, y0, x1, y1, outline=DANGER, width=4, tags="collision-ring")
        if direction in ("<", ">"):
            offsets = [(0, 7), (0, -7), (0, 5), (0, -5), (0, 3), (0, -3), (0, 0)]
        else:
            offsets = [(7, 0), (-7, 0), (5, 0), (-5, 0), (3, 0), (-3, 0), (0, 0)]

        def step(i: int, prev: Tuple[float, float]) -> None:
            if canvas is None:
                callback()
                return
            dx = offsets[i][0] - prev[0]
            dy = offsets[i][1] - prev[1]
            canvas.move(tag, dx, dy)
            prev = offsets[i]
            if i + 1 >= len(offsets):
                try:
                    canvas.itemconfigure(line_tag, fill=ARROW_COLORS[direction])
                    canvas.itemconfigure(token_tag, outline="#2b3d5c")
                    canvas.delete("collision-ring")
                except tk.TclError:
                    pass
                callback()
            else:
                self.root.after(42, lambda: step(i + 1, prev))

        step(0, (0, 0))

    # ------------------------------------------------------------------ 按钮功能
    def undo(self) -> None:
        if self.screen != "game" or self.status != "playing" or self.busy or not self.history:
            if self.screen == "game" and not self.busy and not self.history:
                self._toast("没有可撤销的操作", MUTED)
            return
        action = self.history.pop()
        if action["kind"] == "remove":
            r, c = int(action["r"]), int(action["c"])
            direction = str(action["direction"])
            assert self.board is not None
            self.board[r][c] = direction
        else:
            self.mistakes_left = min(self.initial_mistakes, self.mistakes_left + 1)
        self._clear_hint()
        self._redraw_board()
        self._update_hud()
        self._toast("已撤销上一步", ACCENT)

    def hint(self) -> None:
        if self.screen != "game" or self.status != "playing" or self.busy or self.board is None:
            return
        cells = removable_cells(self.board)
        if not cells:
            self._toast("当前没有可飞出的箭头", DANGER)
            return
        self.hint_cell = cells[0]
        self._redraw_board()
        self._toast(f"提示：高亮的箭头可以飞出", WARNING, 2600)
        if self.hint_job:
            try:
                self.root.after_cancel(self.hint_job)
            except tk.TclError:
                pass
        self.hint_job = self.root.after(3000, self._clear_hint)

    def _clear_hint(self) -> None:
        if self.hint_job:
            try:
                self.root.after_cancel(self.hint_job)
            except tk.TclError:
                pass
            self.hint_job = None
        if self.hint_cell is not None:
            self.hint_cell = None
            if self.screen == "game":
                self._redraw_board()

    def auto_solve(self) -> None:
        if self.screen != "game" or self.status != "playing" or self.busy or self.board is None:
            return
        solution = greedy_solution_from_board(self.board)
        if not solution:
            self._toast("当前局面没有可执行的解", DANGER)
            return
        self.auto_solving = True
        self.hint_cell = None
        self._set_buttons_enabled(False)
        self._toast("自动通关演示中...", ACCENT, 3000)
        self._run_auto(solution, 0)

    def _run_auto(self, solution: List[Move], index: int) -> None:
        if self.board is None or self.screen != "game":
            return
        if index >= len(solution):
            self._finish_win(auto=True)
            return
        r, c, _direction = solution[index]
        if self.board[r][c] is None:
            self._run_auto(solution, index + 1)
            return
        self._remove_and_animate(r, c, lambda: self.root.after(90, lambda: self._run_auto(solution, index + 1)))

    # ------------------------------------------------------------------ 结果
    def _finish_win(self, auto: bool) -> None:
        self.status = "won"
        self.busy = True
        self.auto_solving = False
        self._stop_timer()
        self._set_buttons_enabled(False)
        if auto:
            stars = 1
        else:
            used = self.initial_mistakes - self.mistakes_left
            stars = 3 if used == 0 else (2 if used == 1 else 1)
        self.completed[self.level_index] = max(self.completed.get(self.level_index, 0), stars)
        self._update_hud()
        self._show_result(win=True, stars=stars, auto=auto)

    def _finish_fail(self) -> None:
        self.status = "lost"
        self.busy = True
        self.auto_solving = False
        self._stop_timer()
        self._set_buttons_enabled(False)
        self._show_result(win=False, stars=0, auto=False)

    def _show_result(self, win: bool, stars: int, auto: bool) -> None:
        if self.overlay is not None:
            self.overlay.destroy()
        if self.board_wrap is None:
            return
        overlay = tk.Frame(self.board_wrap, bg=PANEL, highlightbackground=(SUCCESS if win else DANGER),
                           highlightthickness=2, padx=30, pady=24)
        overlay.place(relx=0.5, rely=0.5, anchor="center")
        overlay.lift()
        self.overlay = overlay
        title = "通关！" if win else "挑战失败"
        color = SUCCESS if win else DANGER
        tk.Label(overlay, text=title, font=(FONT_FAMILY, 26, "bold"), fg=color, bg=PANEL).pack()
        if win:
            tk.Label(overlay, text="★" * stars + "☆" * (3 - stars), font=FONT_STARS,
                     fg=WARNING, bg=PANEL).pack(pady=(6, 2))
            extra = "自动通关演示" if auto else ("全部箭头已飞出棋盘" if stars == 3 else "完成本关")
            tk.Label(overlay, text=extra, font=FONT_BODY, fg=MUTED, bg=PANEL).pack()
        else:
            tk.Label(overlay, text="失误次数用尽，再试一次吧", font=FONT_BODY,
                     fg=MUTED, bg=PANEL).pack(pady=(6, 0))
        tk.Label(overlay, text=f"{self.level['name']} · 用时 {self.seconds // 60:02d}:{self.seconds % 60:02d}",
                 font=FONT_SMALL, fg="#7dd3fc", bg=PANEL).pack(pady=(8, 12))
        row = tk.Frame(overlay, bg=PANEL)
        row.pack()
        if win:
            if self.level_index + 1 < len(LEVELS):
                make_button(row, "下一关", lambda: self.start_game(self.level_index + 1),
                            bg=SUCCESS, fg="#07111f", width=10, padx=10, pady=6).pack(side="left", padx=5)
            else:
                make_button(row, "选择关卡", self.show_levels, bg=SUCCESS, fg="#07111f",
                            width=10, padx=10, pady=6).pack(side="left", padx=5)
            make_button(row, "再玩一次", self.restart_level, bg=PANEL_2, fg=TEXT,
                        width=10, padx=10, pady=6).pack(side="left", padx=5)
        else:
            make_button(row, "重新开始", self.restart_level, bg=DANGER, fg="#07111f",
                        width=10, padx=10, pady=6).pack(side="left", padx=5)
            make_button(row, "选择关卡", self.show_levels, bg=PANEL_2, fg=TEXT,
                        width=10, padx=10, pady=6).pack(side="left", padx=5)
        make_button(overlay, "返回主页", self.show_start, bg=PANEL, fg=MUTED,
                    width=10, font=FONT_SMALL, padx=6, pady=3).pack(pady=(10, 0))

    def restart_level(self) -> None:
        if self.level is not None:
            self.start_game(self.level_index)

    def _on_close(self) -> None:
        self._cancel_jobs()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    GameApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
