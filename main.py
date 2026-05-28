#!/usr/bin/env python3
"""zju-courses-group CLI - 通过金数据表单数据生成学在浙大分组名单。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# 确保可同时作为脚本和模块运行
sys.path.insert(0, str(Path(__file__).resolve().parent))

from zju_courses_group.processor import process_groups


def main() -> None:
    parser = argparse.ArgumentParser(
        description="通过金数据分组数据 + 学在浙大学生名单，生成可供学在浙大导入的分组名单 CSV。",
    )
    parser.add_argument(
        "--roster",
        "-r",
        required=True,
        help="学在浙大导出的学生名单 Excel 文件路径",
    )
    parser.add_argument(
        "--group",
        "-g",
        required=True,
        help="金数据导出的分组数据 CSV/Excel 文件路径",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="final_group.csv",
        help="输出 CSV 文件路径（默认: final_group.csv）",
    )
    parser.add_argument(
        "--skip-unmatched",
        action="store_true",
        help="跳过在名单中找不到的成员姓名（默认遇到则报错）",
    )

    args = parser.parse_args()

    roster_path = Path(args.roster)
    group_path = Path(args.group)
    output_path = Path(args.output)

    if not roster_path.exists():
        print(f"Error: roster file not found: {roster_path}", file=sys.stderr)
        sys.exit(1)
    if not group_path.exists():
        print(f"Error: group data file not found: {group_path}", file=sys.stderr)
        sys.exit(1)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        process_groups(
            roster_path,
            group_path,
            output_path,
            skip_unmatched_members=args.skip_unmatched,
        )
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
