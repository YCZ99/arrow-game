"""《一箭又一箭》自动化测试。

运行：
    python test_game.py

核心规则测试只依赖 game.core；界面流程测试会用 Tkinter 打开一个真实窗口
（在无图形界面的环境中可用 python -m unittest test_game.CoreTests 只跑核心测试）。
"""

from __future__ import annotations

import time
import tkinter as tk
import types
import unittest

from game.core import (
    all_directions_present,
    greedy_solution,
    greedy_solution_from_board,
    initial_open_count,
    is_solvable,
    parse_level,
    path_is_clear,
    remaining,
    removable_cells,
)
from game.levels import LEVELS
from game.ui import GameApp


class CoreTests(unittest.TestCase):
    """路径判断、边界、关卡可解性等纯逻辑测试。"""

    def test_core_path_clear_without_blocker(self):
        grid = [
            "..>",
            "...",
            "...",
        ]
        board = parse_level(grid)
        self.assertTrue(path_is_clear(board, 0, 2))

    def test_core_path_blocked_by_any_arrow(self):
        grid = [
            ">.<",
            "...",
            "...",
        ]
        board = parse_level(grid)
        # 左上角的 > 被同一行的 < 挡住；< 的朝向不影响阻挡。
        self.assertFalse(path_is_clear(board, 0, 0))
        self.assertFalse(path_is_clear(board, 0, 2))

    def test_core_boundary_arrow_pointing_out(self):
        grid = [
            "..>",
            "...",
            "...",
        ]
        board = parse_level(grid)
        # 右边界上的 > 指向棋盘外，循环走到边界外即结束，不应越界。
        self.assertTrue(path_is_clear(board, 0, 2))

    def test_core_blocker_in_same_column(self):
        grid = [
            ".^.",
            "...",
            ".^.",
        ]
        board = parse_level(grid)
        # 下面 (2,1) 的 ^ 被同一列上方的 ^ 挡住；上面 (0,1) 朝上，前方为空。
        self.assertFalse(path_is_clear(board, 2, 1))
        self.assertTrue(path_is_clear(board, 0, 1))

    def test_core_remove_and_remaining(self):
        grid = [
            ">..",
            "...",
            "...",
        ]
        board = parse_level(grid)
        self.assertEqual(remaining(board), 1)
        board[0][0] = None
        self.assertEqual(remaining(board), 0)

    def test_core_all_levels_solvable(self):
        for level in LEVELS:
            with self.subTest(level=level["name"]):
                self.assertTrue(is_solvable(level["grid"]))
                solution = greedy_solution(level["grid"])
                self.assertIsNotNone(solution)
                self.assertEqual(len(solution), sum(
                    1 for row in level["grid"] for ch in row if ch in "><^v"
                ))

    def test_core_all_levels_have_four_directions(self):
        for level in LEVELS:
            with self.subTest(level=level["name"]):
                board = parse_level(level["grid"])
                self.assertTrue(all_directions_present(board))

    def test_core_initial_open_count_is_reasonable(self):
        for level in LEVELS:
            with self.subTest(level=level["name"]):
                self.assertGreaterEqual(initial_open_count(level["grid"]), 1)
                self.assertLessEqual(initial_open_count(level["grid"]), 3)

    def test_core_solution_from_partial_board(self):
        board = parse_level(LEVELS[0]["grid"])
        order = greedy_solution_from_board(board)
        self.assertIsNotNone(order)
        r, c, _ = order[0]
        board[r][c] = None
        rest = greedy_solution_from_board(board)
        self.assertIsNotNone(rest)
        self.assertEqual(len(rest), len(order) - 1)

    def test_core_parse_rejects_ragged_grid(self):
        with self.assertRaises(ValueError):
            parse_level(["..", "..."])

    def test_core_no_removable_arrow_returns_none(self):
        # 2×2 的四个箭头互相指向对方，没有任何一个能飞出。
        grid = [
            ">v",
            "^<",
        ]
        self.assertIsNone(greedy_solution(grid))
        self.assertEqual(removable_cells(parse_level(grid)), [])


class UITests(unittest.TestCase):
    """真实 Tkinter 窗口上的流程测试（T01–T06 + 撤销/提示/自动通关）。"""

    def setUp(self):
        self.root = tk.Tk()
        self.app = GameApp(self.root)
        self.root.withdraw()
        self.root.update()

    def tearDown(self):
        try:
            self.app._on_close()
        except tk.TclError:
            pass

    # ---------------------------------------------------------------- 工具方法
    def pump(self, seconds: float = 0.05) -> None:
        end = time.time() + seconds
        while time.time() < end:
            self.root.update()
            time.sleep(0.01)

    def wait_until(self, predicate, timeout: float = 6.0) -> bool:
        end = time.time() + timeout
        while time.time() < end:
            self.root.update()
            if predicate():
                return True
            time.sleep(0.02)
        return False

    def click_cell(self, r: int, c: int) -> None:
        assert self.app.board is not None
        x = self.app.offset_x + c * self.app.cell + self.app.cell / 2
        y = self.app.offset_y + r * self.app.cell + self.app.cell / 2
        self.app._on_canvas_click(types.SimpleNamespace(x=x, y=y))

    def find_button(self, widget, text: str):
        if isinstance(widget, tk.Button) and widget.cget("text") == text:
            return widget
        for child in widget.winfo_children():
            found = self.find_button(child, text)
            if found is not None:
                return found
        return None

    def find_label_contains(self, widget, text: str):
        if isinstance(widget, tk.Label) and text in widget.cget("text"):
            return widget
        for child in widget.winfo_children():
            found = self.find_label_contains(child, text)
            if found is not None:
                return found
        return None

    def wait_idle(self) -> None:
        self.assertTrue(self.wait_until(lambda: not self.app.busy, timeout=8.0))

    # ---------------------------------------------------------------- T01–T06
    def test_T01_click_unobstructed_arrow(self):
        self.app.start_game(0)
        self.root.update()
        before = remaining(self.app.board)
        self.click_cell(1, 1)  # 第一关中 (1,1) 是 >，右侧无阻挡
        self.wait_idle()
        self.assertIsNone(self.app.board[1][1])
        self.assertEqual(remaining(self.app.board), before - 1)

    def test_T02_click_blocked_arrow(self):
        self.app.start_game(0)
        self.root.update()
        self.assertEqual(self.app.mistakes_left, 3)
        self.click_cell(2, 1)  # (2,1) 是 ^，上方 (1,1) 有箭头
        self.wait_idle()
        self.assertEqual(self.app.board[2][1], "^")
        self.assertEqual(self.app.mistakes_left, 2)

    def test_T03_edge_arrow_pointing_out(self):
        self.app.start_game(1)
        self.root.update()
        before = remaining(self.app.board)
        # 第二关右下角 (4,4) 是 >，位于右边界且指向棋盘外
        self.assertEqual(self.app.board[4][4], ">")
        self.click_cell(4, 4)
        self.wait_idle()
        self.assertIsNone(self.app.board[4][4])
        self.assertEqual(remaining(self.app.board), before - 1)

    def test_T04_clear_all_arrows_shows_win_and_next_level(self):
        self.app.start_game(0)
        self.root.update()
        solution = greedy_solution_from_board(self.app.board)
        self.assertIsNotNone(solution)
        for index, (r, c, _direction) in enumerate(solution):
            self.assertFalse(self.app.busy)
            self.click_cell(r, c)
            if index < len(solution) - 1:
                self.assertTrue(self.wait_until(lambda: not self.app.busy, timeout=8.0))
        self.assertTrue(self.wait_until(lambda: self.app.status == "won", timeout=8.0))
        self.assertIsNotNone(self.app.overlay)
        next_button = self.find_button(self.app.overlay, "下一关")
        self.assertIsNotNone(next_button)
        next_button.invoke()
        self.root.update()
        self.assertEqual(self.app.level_index, 1)
        self.assertEqual(self.app.status, "playing")

    def test_T05_mistakes_exhausted_shows_fail_and_restart(self):
        self.app.start_game(0)
        self.root.update()
        for _ in range(3):
            self.assertFalse(self.app.busy)
            self.click_cell(2, 1)
            self.assertTrue(self.wait_until(
                lambda: self.app.status == "lost" or not self.app.busy, timeout=8.0
            ))
        self.assertTrue(self.wait_until(lambda: self.app.status == "lost", timeout=8.0))
        self.assertIsNotNone(self.app.overlay)
        restart_button = self.find_button(self.app.overlay, "重新开始")
        self.assertIsNotNone(restart_button)
        restart_button.invoke()
        self.root.update()
        self.assertEqual(self.app.status, "playing")
        self.assertEqual(self.app.mistakes_left, 3)
        self.assertEqual(self.app.board, parse_level(LEVELS[0]["grid"]))

    def test_T06_restart_midgame_restores_layout_and_mistakes(self):
        self.app.start_game(0)
        self.root.update()
        initial = parse_level(LEVELS[0]["grid"])
        self.click_cell(1, 1)
        self.wait_idle()
        self.click_cell(3, 3)
        self.wait_idle()
        self.assertNotEqual(self.app.mistakes_left, 3)
        self.app.restart_level()
        self.root.update()
        self.assertEqual(self.app.board, initial)
        self.assertEqual(self.app.mistakes_left, 3)
        self.assertEqual(self.app.status, "playing")

    def test_undo_restores_removed_arrow_and_mistake(self):
        self.app.start_game(0)
        self.root.update()
        self.click_cell(1, 1)
        self.wait_idle()
        self.assertIsNone(self.app.board[1][1])
        self.app.undo()
        self.root.update()
        self.assertEqual(self.app.board[1][1], ">")
        self.click_cell(2, 1)
        self.wait_idle()
        self.assertEqual(self.app.mistakes_left, 2)
        self.app.undo()
        self.root.update()
        self.assertEqual(self.app.mistakes_left, 3)

    def test_hint_returns_a_removable_arrow(self):
        self.app.start_game(0)
        self.root.update()
        self.app.hint()
        self.root.update()
        self.assertIsNotNone(self.app.hint_cell)
        self.assertIn(self.app.hint_cell, removable_cells(self.app.board))

    def test_auto_solve_finishes_level(self):
        self.app.start_game(0)
        self.root.update()
        self.app.auto_solve()
        self.assertTrue(self.wait_until(lambda: self.app.status == "won", timeout=15.0))
        self.assertIsNotNone(self.app.overlay)
        self.assertIsNotNone(self.find_label_contains(self.app.overlay, "自动通关演示"))

    def test_level_data_has_three_or_more_levels(self):
        self.assertGreaterEqual(len(LEVELS), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
