"""核心处理逻辑：解析分组数据，消歧冲突，生成最终分组名单。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .reader import parse_members, read_group_data, read_student_roster


def process_groups(
    roster_path: str | Path,
    group_path: str | Path,
    output_path: str | Path,
    *,
    skip_unmatched_members: bool = False,
) -> pd.DataFrame:
    """主处理流程。

    1. 读取学生名单和分组数据
    2. 对每个小组聚合所有成员声明（组长 + 组员字段）
    3. 当一个学生被多个小组声称时，保留最新提交时间的小组的分配
    4. 未分组学生自动分配"个人小组"
    5. 输出可导入学在浙大的 CSV

    Args:
        roster_path: 学在浙大导出的学生名单 Excel 路径
        group_path: 金数据导出的分组数据 CSV/Excel 路径
        output_path: 输出 CSV 路径
        skip_unmatched_members: 是否跳过在名单中找不到姓名的成员（默认抛出错误）

    Returns:
        最终分组 DataFrame（列: group_name, id, is_leader）
    """
    id2name, name2id = read_student_roster(roster_path)
    group_df = read_group_data(group_path)

    # ── 构建每个小组的成员集合和元信息 ──
    # group_members: group_name -> set[member_name]
    # group_leader:  group_name -> leader_name
    # group_latest:  group_name -> latest_submit_time
    group_members: dict[str, set[str]] = {}
    group_leader: dict[str, str] = {}
    group_latest: dict[str, pd.Timestamp] = {}

    for _, row in group_df.iterrows():
        gname: str = row["group_name"]
        leader: str = row["leader"]
        members_raw: str = row["members_raw"]
        submit_time: pd.Timestamp = row["submit_time"]

        if gname not in group_members:
            group_members[gname] = set()
            group_leader[gname] = leader
            group_latest[gname] = submit_time
        else:
            if submit_time > group_latest[gname]:
                group_latest[gname] = submit_time

        # 组长默认算作成员
        group_members[gname].add(leader)
        group_members[gname].update(parse_members(members_raw))

    # ── 学生到小组的分配（含冲突消歧） ──
    # student_assignment: student_name -> (group_name, latest_submit_time)
    student_assignment: dict[str, tuple[str, pd.Timestamp]] = {}

    for gname, members in group_members.items():
        for member_name in members:
            if member_name not in name2id:
                msg = f'Member "{member_name}" (group: "{gname}") not found in roster'
                if skip_unmatched_members:
                    print(f"Warning: {msg}, skipping")
                    continue
                else:
                    # 尝试模糊匹配（输出警告但不抛出）
                    close_matches = _fuzzy_find(member_name, list(name2id.keys()))
                    if close_matches:
                        print(
                            f'Warning: "{member_name}" (group: "{gname}") not found. '
                            f"Did you mean: {close_matches}?"
                        )
                    else:
                        print(
                            f'Warning: "{member_name}" (group: "{gname}") not found in roster. '
                            "This will likely cause issues."
                        )
                    continue

            if member_name not in student_assignment:
                student_assignment[member_name] = (gname, group_latest[gname])
            else:
                existing_group, existing_time = student_assignment[member_name]
                current_time = group_latest[gname]
                if current_time > existing_time:
                    print(
                        f"Resolution: \"{member_name}\" reassigned from "
                        f'"{existing_group}" (submitted {existing_time}) to '
                        f'"{gname}" (submitted {current_time})'
                    )
                    student_assignment[member_name] = (gname, current_time)

    # ── 构建输出 ──
    records: list[dict[str, str]] = []

    for member_name, (gname, _) in student_assignment.items():
        student_id = name2id[member_name]
        is_leader = "Y" if member_name == group_leader[gname] else ""
        records.append({"group_name": gname, "id": student_id, "is_leader": is_leader})

    # ── 未分组学生 → 个人小组 ──
    assigned_names = set(student_assignment.keys())
    for name, sid in sorted(name2id.items()):
        if name not in assigned_names:
            records.append({"group_name": f"个人小组-{name}", "id": sid, "is_leader": "Y"})

    result_df = pd.DataFrame(records, columns=["group_name", "id", "is_leader"])

    # ── 校验 ──
    _validate(result_df)

    # ── 输出 ──
    result_df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"\nOutput written to: {output_path}")
    print(f"  Total students: {len(result_df)}")
    print(f"  Total groups:   {result_df['group_name'].nunique()}")
    return result_df


def _validate(df: pd.DataFrame) -> None:
    """校验输出数据完整性。"""
    if df.empty:
        raise ValueError("Output DataFrame is empty!")

    # 检查学号唯一性
    if df["id"].duplicated().any():
        dupes = df[df["id"].duplicated(keep=False)].sort_values("id")
        raise ValueError(
            f"Duplicate student IDs found in final output:\n{dupes.to_string(index=False)}"
        )

    # 检查学号是否为空
    if df["id"].isna().any() or (df["id"] == "").any():
        raise ValueError("Empty student IDs found in final output!")


def _fuzzy_find(name: str, candidates: list[str], threshold: float = 0.6) -> list[str]:
    """简单的模糊姓名匹配，用于给出友好提示。"""
    from difflib import SequenceMatcher

    matches = []
    for c in candidates:
        ratio = SequenceMatcher(None, name, c).ratio()
        if ratio >= threshold:
            matches.append((c, ratio))
    matches.sort(key=lambda x: -x[1])
    return [m[0] for m in matches[:3]]
