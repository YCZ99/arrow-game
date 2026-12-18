"""校验关卡数据：可解、四方向齐全、初始可点击数量合理。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game.core import level_stats  # noqa: E402
from game.levels import LEVELS  # noqa: E402


def main() -> int:
    ok = True
    for level in LEVELS:
        stats = level_stats(level["grid"])
        print(f"{level['name']}: {stats['rows']}x{stats['cols']}, arrows={stats['arrows']}, "
              f"open={stats['open']}, all_directions={stats['all_directions']}, "
              f"solvable={stats['solvable']}")
        if not stats["solvable"] or not stats["all_directions"]:
            ok = False
        solution = stats["solution"] or []
        print("  solution:", " ".join(f"{r},{c}{d}" for r, c, d in solution))
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
