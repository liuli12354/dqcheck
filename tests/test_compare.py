"""比对引擎测试：一致性、缺行、字段差异、容差、schema、重复主键、行序对齐。"""

import pytest

from dqcheck.compare import compare, load_csv

from helpers import make_csv


def load_pair(tmp_path, e_text, a_text, encoding="utf-8"):
    e = load_csv(make_csv(tmp_path, "e.csv", e_text, encoding))
    a = load_csv(make_csv(tmp_path, "a.csv", a_text, encoding))
    return e, a


def test_identical_data_passes(tmp_path):
    text = "订单号,金额,客户\nA001,100,甲\nA002,200,乙\n"
    e, a = load_pair(tmp_path, text, text)
    r = compare(e, a, key="订单号")
    assert r.passed and r.issue_count == 0


def test_load_csv_keeps_text_numbers(tmp_path):
    e = load_csv(make_csv(tmp_path, "e.csv", '编号,金额\n1,"1,000"\n'))
    assert e.loc[0, "金额"] == "1,000"


def test_text_number_equivalence(tmp_path):
    e, a = load_pair(
        tmp_path,
        "订单号,金额\nA001,\"1,000\"\n",
        "订单号,金额\nA001,1000\n",
    )
    r = compare(e, a, key="订单号")
    assert not r.field_diffs and r.passed


def test_missing_rows_both_directions(tmp_path):
    e, a = load_pair(
        tmp_path,
        "订单号,金额\nA001,1\nA002,2\nA003,3\n",
        "订单号,金额\nA002,2\nA004,4\n",
    )
    r = compare(e, a, key="订单号")
    assert [k for k, _ in r.missing_in_actual] == ["A001", "A003"]
    assert [k for k, _ in r.missing_in_expected] == ["A004"]
    assert r.rows_compared == 1


def test_field_diff_and_matched_rows(tmp_path):
    e, a = load_pair(
        tmp_path,
        "订单号,客户\nA001,甲公司\nA002,乙公司\n",
        "订单号,客户\nA001,甲公司\nA002,乙公司Ltd\n",
    )
    r = compare(e, a, key="订单号")
    assert len(r.field_diffs) == 1
    assert (r.field_diffs[0].key, r.field_diffs[0].column) == ("A002", "客户")
    assert r.matched_rows == 1 and r.rows_compared == 2


def test_numeric_tolerance(tmp_path):
    e, a = load_pair(
        tmp_path,
        "订单号,重量\nA001,10.0\n",
        "订单号,重量\nA001,10.0000001\n",
    )
    assert compare(e, a, key="订单号", tolerance=0.001).passed
    r = compare(e, a, key="订单号", tolerance=0.0)
    assert len(r.field_diffs) == 1 and r.field_diffs[0].kind == "num"


def test_empty_value_equals_missing(tmp_path):
    e, a = load_pair(
        tmp_path,
        "订单号,备注\nA001,\n",
        "订单号,备注\nA001,   \n",
    )
    assert compare(e, a, key="订单号").passed


def test_schema_diff(tmp_path):
    e, a = load_pair(
        tmp_path,
        "订单号,金额,备注\nA001,1,x\n",
        "订单号,金额,税费\nA001,1,0\n",
    )
    r = compare(e, a, key="订单号")
    assert r.schema_missing_in_actual == ["备注"]
    assert r.schema_extra_in_actual == ["税费"]
    assert not r.passed


def test_duplicate_keys_flagged(tmp_path):
    e, a = load_pair(
        tmp_path,
        "订单号,金额\nA001,1\nA001,2\n",
        "订单号,金额\nA001,1\n",
    )
    r = compare(e, a, key="订单号")
    assert r.duplicate_keys_expected == 1


def test_positional_mode_without_key(tmp_path):
    e, a = load_pair(
        tmp_path,
        "品名,数量\n甲,1\n乙,2\n丙,3\n",
        "品名,数量\n甲,1\n乙,9\n",
    )
    r = compare(e, a, key=None)
    assert [k for k, _ in r.missing_in_actual] == ["#第3行"]
    assert len(r.field_diffs) == 1


def test_missing_key_column_raises(tmp_path):
    e, a = load_pair(tmp_path, "a,b\n1,2\n", "a,b\n1,3\n")
    with pytest.raises(KeyError):
        compare(e, a, key="不存在")


def test_short_row_field_equals_empty(tmp_path):
    # 行尾缺字段（pandas 会填 NaN）与对端空字段应视为一致，不得报 nan 幽灵差异
    e, a = load_pair(
        tmp_path,
        "订单号,备注\nA001,有备注\nA002\n",       # A002 行短，备注缺字段
        "订单号,备注\nA001,有备注\nA002,\n",       # A002 备注为空
    )
    r = compare(e, a, key="订单号")
    assert r.passed


def test_fullwidth_thousands_amount_equal(tmp_path):
    # 全角数字 + 千分位与纯数字的金额应走数值比对判等
    e, a = load_pair(
        tmp_path,
        '订单号,金额\nA001,"１,３５０"\n',
        "订单号,金额\nA001,1350\n",
    )
    r = compare(e, a, key="订单号")
    assert not r.field_diffs and r.passed
