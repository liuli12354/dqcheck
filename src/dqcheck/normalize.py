"""编码探测与取值归一化：全角/半角、千分位、货币符号、空值口径统一。"""

import pandas as pd

# 全角字符（0xFF01-0xFF5E）对应 ASCII（0x21-0x7E），偏移 0xFEE0；全角空格单独映射
_FULL2HALF = {c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)}
_FULL2HALF[0x3000] = 0x20


def detect_encoding(path):
    """按 utf-8-sig → gb18030 顺序探测编码；两者都失败时兜底 utf-8。"""
    with open(path, "rb") as f:
        raw = f.read(65536)
    for enc in ("utf-8-sig", "gb18030"):
        try:
            raw.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return "utf-8"


def normalize_text(value):
    """文本归一化：全角转半角、去首尾空白；空串与 NaN 一律视为缺失（返回 None）。"""
    if pd.isna(value):
        return None
    s = str(value).translate(_FULL2HALF).strip()
    return s if s else None


def normalize_number(value):
    """数值归一化：处理千分位、货币符号、全角数字；归一化失败时按文本返回原样。"""
    s = normalize_text(value)
    if s is None:
        return None
    s = s.replace(",", "").replace("¥", "").replace("$", "")
    try:
        num = float(s)
    except ValueError:
        return s
    return s if num != num else num  # num != num 即 NaN，退回文本避免污染数值比对


def normalize_value(value, kind):
    """按列类型归一化单格取值：num 走数值归一化，text 走文本归一化。"""
    return normalize_number(value) if kind == "num" else normalize_text(value)


def infer_column_kinds(df):
    """按列推断类型：可转数值的占比 > 80% 记为 num，否则 text。

    只看非空单元格；整列为空的列记为 text（空值统一由归一化层处理）。
    """
    kinds = {}
    for col in df.columns:
        raw = df[col]
        s = raw.astype(str).mask(raw.isna(), "")
        # 探测前先做与归一化相同的预处理，避免全角数字/千分位导致数值列被误判为文本
        s = s.str.translate(_FULL2HALF).str.replace(",", "", regex=False)
        converted = pd.to_numeric(s, errors="coerce")
        nonempty = s != ""
        total = int(nonempty.sum())
        hit = int((converted.notna() & nonempty).sum())
        kinds[col] = "num" if total and hit / total > 0.8 else "text"
    return kinds
