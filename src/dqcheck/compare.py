"""核心比对引擎：schema 差异、主键对齐、逐字段一致性校验。"""

from collections import Counter
from dataclasses import dataclass, field

import pandas as pd

from .normalize import detect_encoding, infer_column_kinds, normalize_value

# 合并时使用的临时主键列名，刻意取不易撞名的值
_KEY = "__dqcheck_key__"


@dataclass
class FieldDiff:
    """一条字段级差异。expected / actual 为归一化后的取值。"""

    key: str
    column: str
    expected: object
    actual: object
    kind: str  # num / text


@dataclass
class CompareResult:
    """一次对账的完整结果。passed 只看 issue_count 是否为 0。"""

    schema_missing_in_actual: list = field(default_factory=list)
    schema_extra_in_actual: list = field(default_factory=list)
    duplicate_keys_expected: int = 0
    duplicate_keys_actual: int = 0
    missing_in_actual: list = field(default_factory=list)    # [(主键, 所在文件行号)]
    missing_in_expected: list = field(default_factory=list)
    field_diffs: list = field(default_factory=list)
    rows_compared: int = 0
    matched_rows: int = 0

    @property
    def issue_count(self):
        return (
            len(self.schema_missing_in_actual)
            + len(self.schema_extra_in_actual)
            + len(self.missing_in_actual)
            + len(self.missing_in_expected)
            + len(self.field_diffs)
            + self.duplicate_keys_expected
            + self.duplicate_keys_actual
        )

    @property
    def passed(self):
        return self.issue_count == 0


def load_csv(path):
    """读入 CSV：自动探测编码；全部按字符串读，把"文本型数字"的原貌留给归一化层。"""
    enc = detect_encoding(path)
    df = pd.read_csv(path, encoding=enc, dtype=str, keep_default_na=False)
    df.columns = [str(c).strip() for c in df.columns]
    # 行短于表头时 pandas 会给缺的字段填 float NaN（不受 keep_default_na 控制），
    # 统一补成空串，让"缺字段"与"空字段"走同一套口径
    df = df.fillna("")
    return df


def _values_differ(x, y, kind, tolerance):
    """单格比对口径：双侧缺失视为一致；单侧缺失视为差异；数值走容差；其余按归一化后的文本比。

    缺失统一用 pd.isna 判定，对 None 与 NaN 两种表示都免疫
    （pandas 3.0 的字符串 dtype 会把 None 自动转成 NaN）。
    """
    x_missing = pd.isna(x)
    y_missing = pd.isna(y)
    if x_missing and y_missing:
        return False
    if x_missing or y_missing:
        return True
    if kind == "num" and isinstance(x, float) and isinstance(y, float):
        return abs(x - y) > tolerance
    return x != y


def compare(expected, actual, key=None, tolerance=0.0):
    """对两份 DataFrame 做对账。

    key=None 时按行序号对齐（适合无主键的顺序数据）；
    key 给定列名时按该列归一化后的取值对齐。
    """
    cols_e, cols_a = list(expected.columns), list(actual.columns)
    schema_missing = [c for c in cols_e if c not in cols_a]
    schema_extra = [c for c in cols_a if c not in cols_e]
    common = [c for c in cols_e if c in cols_a]

    if key is not None:
        if key not in cols_e:
            raise KeyError(f"主键列 {key!r} 不在预期数据中")
        if key not in cols_a:
            raise KeyError(f"主键列 {key!r} 不在实际数据中")

    e = expected.copy()
    a = actual.copy()
    if key is None:
        e[_KEY] = [f"#第{i + 1}行" for i in range(len(e))]
        a[_KEY] = [f"#第{i + 1}行" for i in range(len(a))]
    else:
        e[_KEY] = e[key].map(lambda v: normalize_value(v, "text")).fillna("(空主键)")
        a[_KEY] = a[key].map(lambda v: normalize_value(v, "text")).fillna("(空主键)")

    dup_e = int((e[_KEY].value_counts() > 1).sum())
    dup_a = int((a[_KEY].value_counts() > 1).sum())

    set_a, set_e = set(a[_KEY]), set(e[_KEY])
    missing_in_actual = [
        (e[_KEY].iloc[i], i + 1) for i in range(len(e)) if e[_KEY].iloc[i] not in set_a
    ]
    missing_in_expected = [
        (a[_KEY].iloc[i], i + 1) for i in range(len(a)) if a[_KEY].iloc[i] not in set_e
    ]

    merged = e.merge(a, on=_KEY, suffixes=("_e", "_a"))
    kinds = infer_column_kinds(expected[common]) if common else {}

    field_diffs = []
    for col in common:
        kind = kinds[col]
        # 先转 object 再 map：pandas 3.0 字符串 dtype 存不住 None，会把归一化
        # 得到的缺失值（None）悄悄变成 NaN，进而制造 NaN != NaN 的假差异
        ev = merged[f"{col}_e"].astype(object).map(lambda v: normalize_value(v, kind))
        av = merged[f"{col}_a"].astype(object).map(lambda v: normalize_value(v, kind))
        for i in range(len(merged)):
            x, y = ev.iloc[i], av.iloc[i]
            if _values_differ(x, y, kind, tolerance):
                field_diffs.append(
                    FieldDiff(
                        key=str(merged[_KEY].iloc[i]),
                        column=col,
                        expected=x,
                        actual=y,
                        kind=kind,
                    )
                )

    diff_by_key = Counter(str(d.key) for d in field_diffs)
    matched = sum(1 for k in merged[_KEY] if diff_by_key.get(str(k), 0) == 0)

    return CompareResult(
        schema_missing_in_actual=schema_missing,
        schema_extra_in_actual=schema_extra,
        duplicate_keys_expected=dup_e,
        duplicate_keys_actual=dup_a,
        missing_in_actual=missing_in_actual,
        missing_in_expected=missing_in_expected,
        field_diffs=field_diffs,
        rows_compared=len(merged),
        matched_rows=matched,
    )
