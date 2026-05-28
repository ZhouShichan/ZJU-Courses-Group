"""读取学生名单（学在浙大导出）和分组数据（金数据导出）。"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

EXCEL_ENGINE = "calamine"
GROUP_MEMBER_SEPARATOR = r"[,  ;、，；]+"


def read_student_roster(
    filepath: str | Path,
) -> tuple[dict[str, str], dict[str, str]]:
    """读取学在浙大导出的学生名单 Excel。

    前 9 行是课程信息表头，最后 2 行是汇总签名行。
    有效数据在第 9 行之后、倒数第 2 行之前，包含 学号(id) 和 姓名(name) 两列。

    Returns:
        (id→name 映射, name→id 映射)
    """
    df = pd.read_excel(filepath, engine=EXCEL_ENGINE)
    df = df.iloc[9:-2, :2]
    df.columns = ["id", "name"]
    df["id"] = df["id"].astype(str).str.strip()
    df["name"] = df["name"].astype(str).str.strip()

    id2name = dict(zip(df["id"], df["name"]))
    name2id = dict(zip(df["name"], df["id"]))

    # 检查是否有重名学生
    if len(name2id) != len(df):
        dupes = df[df.duplicated(subset="name", keep=False)].groupby("name")["id"].agg(list)
        print(f"Warning: duplicate names found in roster: {dupes.to_dict()}")

    return id2name, name2id


def parse_members(members_raw: str | float) -> list[str]:
    """解析组员字符串，支持多种分隔符（中文逗号、顿号、空格、分号、英文逗号等）。"""
    if pd.isna(members_raw) or not str(members_raw).strip():
        return []
    return [name.strip() for name in re.split(GROUP_MEMBER_SEPARATOR, str(members_raw)) if name.strip()]


def read_group_data(filepath: str | Path) -> pd.DataFrame:
    """读取金数据导出的分组 CSV/Excel。

    Returns:
        DataFrame 包含列: group_name, submitter_id, leader_name, members_raw, submit_time
    """
    path = Path(filepath)
    if path.suffix == ".csv":
        df = pd.read_csv(path, encoding="utf-8")
    elif path.suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path, engine=EXCEL_ENGINE)
    else:
        raise ValueError(f"Unsupported file format: {path.suffix}")

    df = df.rename(
        columns={
            "分组名称": "group_name",
            "修课学生账号": "submitter_id",
            "组长": "leader",
            "组员": "members_raw",
            "提交时间": "submit_time",
        }
    )
    df["submitter_id"] = df["submitter_id"].astype(str).str.strip()
    df["submit_time"] = pd.to_datetime(df["submit_time"])

    # 按照提交时间排序，确保后续处理以时间顺序进行
    df = df.sort_values("submit_time").reset_index(drop=True)
    return df
