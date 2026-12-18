"""《一箭又一箭》核心规则（不依赖 Tkinter，可直接单元测试）。

规则：
- 棋盘是 R×C 的网格，每个格子要么为空，要么有一个方向箭头 ^ v < >。
- 点击箭头后，沿它指向的方向逐格检查，直到棋盘边界。
- 路径上没有任何其他箭头：箭头飞出并消失。
- 路径上有其他箭头：箭头不能消失，消耗一次失误机会。
- 所有箭头消失即通关；失误次数耗尽即失败。
- 已移除的箭头不会再阻挡其他箭头，因此“当前可移除的箭头”是一个只增不减的集合：
  只要还有解，任取一个当前可移除的箭头都是安全的。本模块据此提供贪心求解器。
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

Direction = str
Cell = Optional[Direction]
Board = List[List[Cell]]
Move = Tuple[int, int, Direction]

DIRS: Dict[Direction, Tuple[int, int]] = {
    "^": (-1, 0),
    "v": (1, 0),
    "<": (0, -1),
    ">": (0, 1),
}
ARROW_CHARS = tuple(DIRS.keys())


def parse_level(grid: Sequence[str]) -> Board:
    """把字符串关卡转换成二维棋盘；'.' 和未知字符视为空格。"""
    if not grid:
        raise ValueError("关卡不能为空")
    width = len(grid[0])
    if width == 0 or any(len(row) != width for row in grid):
        raise ValueError("关卡必须是矩形")
    return [[ch if ch in DIRS else None for ch in row] for row in grid]


def rows(board: Board) -> int:
    return len(board)


def cols(board: Board) -> int:
    return len(board[0]) if board else 0


def in_bounds(board: Board, r: int, c: int) -> bool:
    return 0 <= r < rows(board) and 0 <= c < cols(board)


def path_is_clear(board: Board, r: int, c: int) -> bool:
    """检查 (r, c) 处箭头的前进路径上是否没有其他箭头。

    调用者应先确认 (r, c) 上有箭头。边界本身不算阻挡，所以循环走到棋盘外即返回 True。
    """
    direction = board[r][c]
    if direction is None:
        return False
    dr, dc = DIRS[direction]
    rr, cc = r + dr, c + dc
    while in_bounds(board, rr, cc):
        if board[rr][cc] is not None:
            return False
        rr += dr
        cc += dc
    return True


def removable_cells(board: Board) -> List[Tuple[int, int]]:
    """返回当前所有可以安全飞出的箭头坐标。"""
    result: List[Tuple[int, int]] = []
    for r in range(rows(board)):
        for c in range(cols(board)):
            if board[r][c] is not None and path_is_clear(board, r, c):
                result.append((r, c))
    return result


def remove_arrow(board: Board, r: int, c: int) -> Direction:
    """移除一个箭头并返回它的方向；空格会抛出 ValueError。"""
    direction = board[r][c]
    if direction is None:
        raise ValueError(f"({r}, {c}) 没有箭头")
    board[r][c] = None
    return direction


def remaining(board: Board) -> int:
    return sum(1 for row in board for cell in row if cell is not None)


def is_solved(board: Board) -> bool:
    return remaining(board) == 0


def all_directions_present(board: Board) -> bool:
    present = {cell for row in board for cell in row if cell is not None}
    return all(d in present for d in ARROW_CHARS)


def greedy_solution(grid: Sequence[str]) -> Optional[List[Move]]:
    """返回一个完整消除顺序；如果当前局面无解则返回 None。

    因为移除箭头只会让路径更通畅，不会让任何箭头变得不可移除，所以每次任取一个
    当前可移除箭头都不会破坏可解性；这个贪心求解器足以判定关卡是否可通关。
    """
    board = parse_level(grid)
    order: List[Move] = []
    while not is_solved(board):
        candidates = removable_cells(board)
        if not candidates:
            return None
        r, c = candidates[0]
        direction = remove_arrow(board, r, c)
        order.append((r, c, direction))
    return order


def grid_from_board(board: Board) -> List[str]:
    """把棋盘转回字符串网格，便于复用求解器。"""
    return ["".join(cell if cell is not None else "." for cell in row) for row in board]


def greedy_solution_from_board(board: Board) -> Optional[List[Move]]:
    """从当前棋盘状态继续求解；返回剩余的完整消除顺序。"""
    return greedy_solution(grid_from_board(board))


def is_solvable(grid: Sequence[str]) -> bool:
    return greedy_solution(grid) is not None


def initial_open_count(grid: Sequence[str]) -> int:
    """初始局面可直接点击的箭头数，用于评估关卡难度。"""
    return len(removable_cells(parse_level(grid)))


def level_stats(grid: Sequence[str]) -> Dict[str, object]:
    board = parse_level(grid)
    return {
        "rows": rows(board),
        "cols": cols(board),
        "arrows": remaining(board),
        "open": len(removable_cells(board)),
        "all_directions": all_directions_present(board),
        "solvable": is_solvable(grid),
        "solution": greedy_solution(grid),
    }
