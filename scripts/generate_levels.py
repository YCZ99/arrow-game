"""随机生成并筛选可解的关卡候选。

用法：
    python scripts/generate_levels.py

筛选标准：
- 指定棋盘大小与箭头数量；
- 四种方向都出现；
- 贪心求解器能找到完整消除顺序；
- 初始可直接点击的箭头数在 [min_open, max_open] 之间（避免一上来就全都能点）。
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game.core import ARROW_CHARS, initial_open_count, is_solvable, level_stats  # noqa: E402


def random_grid(rows: int, cols: int, arrows: int, rng: random.Random) -> list[str]:
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    chosen = rng.sample(cells, arrows)
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for r, c in chosen:
        grid[r][c] = rng.choice(ARROW_CHARS)
    return ["".join(row) for row in grid]


def find_candidates(rows: int, cols: int, arrows: int, count: int = 8,
                    min_open: int = 1, max_open: int = 4,
                    tries: int = 30000, seed: int = 20261216) -> list[list[str]]:
    rng = random.Random(seed + rows * 100 + cols * 10 + arrows)
    found: list[list[str]] = []
    for _ in range(tries):
        grid = random_grid(rows, cols, arrows, rng)
        if not is_solvable(grid):
            continue
        if not level_stats(grid)["all_directions"]:
            continue
        if not (min_open <= initial_open_count(grid) <= max_open):
            continue
        found.append(grid)
        if len(found) >= count:
            break
    return found


def main() -> None:
    specs = [
        (4, 4, 5, 1, 3),
        (4, 4, 6, 1, 2),
        (5, 5, 8, 1, 3),
        (5, 5, 10, 1, 3),
        (5, 5, 12, 1, 3),
        (6, 6, 14, 1, 3),
        (6, 6, 18, 1, 3),
    ]
    for rows, cols, arrows, min_open, max_open in specs:
        print("=" * 60)
        print(f"{rows}x{cols}, {arrows} arrows, open in [{min_open},{max_open}]")
        candidates = find_candidates(rows, cols, arrows, count=5,
                                     min_open=min_open, max_open=max_open)
        for i, grid in enumerate(candidates, 1):
            stats = level_stats(grid)
            print(f"--- candidate {i}: open={stats['open']} ---")
            for row in grid:
                print(row)


if __name__ == "__main__":
    main()
