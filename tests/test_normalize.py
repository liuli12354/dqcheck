"""归一化层测试：编码探测、全角/千分位/货币符号、空值口径、列类型推断。"""

import pandas as pd

from dqcheck.normalize import (
    detect_encoding,
    infer_column_kinds,
    normalize_number,
    normalize_text,
    normalize_value,
)

from helpers import make_csv


def test_detect_encoding_utf8(tmp_path):
    f = make_csv(tmp_path, "a.csv", "名,值\n张三,1\n", encoding="utf-8")
    assert detect_encoding(f) == "utf-8-sig"


def test_detect_encoding_gbk(tmp_path):
    f = make_csv(tmp_path, "b.csv", "名,值\n物料,无缝钢管\n", encoding="gbk")
    assert detect_encoding(f) == "gb18030"


def test_fullwidth_digits_to_number():
    assert normalize_number("１００") == 100.0


def test_thousands_separator():
    assert normalize_number("1,000.5") == 1000.5


def test_currency_and_spaces():
    assert normalize_number(" ¥ 1,200 ") == 1200.0


def test_nan_string_stays_text():
    assert normalize_number("nan") == "nan"


def test_failed_number_kept_as_text():
    assert normalize_number("12abc") == "12abc"


def test_empty_is_missing():
    assert normalize_text("   ") is None
    assert normalize_number("") is None
    assert normalize_text(None) is None


def test_nan_input_is_missing():
    # float NaN / pandas NA 一律视为缺失，不能漏出字符串 'nan'
    assert normalize_text(float("nan")) is None
    assert normalize_number(float("nan")) is None


def test_infer_kinds_recognizes_fullwidth_numbers():
    df = pd.DataFrame({"金额": ["10,380", "１,３５０", "16800", "4800", "9,480"]})
    assert infer_column_kinds(df) == {"金额": "num"}


def test_normalize_value_dispatch():
    assert normalize_value(" 1,000 ", "num") == 1000.0
    assert normalize_value("　ABC　", "text") == "ABC"  # 全角空格包裹


def test_infer_column_kinds():
    df = pd.DataFrame({"金额": ["100", "1,000", "", "200.5"], "客户": ["甲", "乙", "丙", "丁"]})
    assert infer_column_kinds(df) == {"金额": "num", "客户": "text"}


def test_infer_column_kinds_all_empty_is_text():
    df = pd.DataFrame({"备注": ["", "", ""]})
    assert infer_column_kinds(df) == {"备注": "text"}
