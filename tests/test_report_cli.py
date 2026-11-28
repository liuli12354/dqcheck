"""报告与 CLI 测试：HTML 转义、退出码约定。"""

from dqcheck.cli import main
from dqcheck.compare import compare, load_csv
from dqcheck.report import render

from helpers import make_csv


def load_pair(tmp_path, e_text, a_text):
    e = load_csv(make_csv(tmp_path, "e.csv", e_text))
    a = load_csv(make_csv(tmp_path, "a.csv", a_text))
    return e, a


def test_report_escapes_html(tmp_path):
    e, a = load_pair(
        tmp_path,
        "订单号,备注\nA001,<b>注入</b>\n",
        "订单号,备注\nA001,正常\n",
    )
    r = compare(e, a, key="订单号")
    page = render(r, expected_path="e.csv", actual_path="a.csv", key="订单号", tolerance=0.0)
    assert "<b>注入</b>" not in page
    assert "&lt;b&gt;注入&lt;/b&gt;" in page


def test_report_banner_reflects_result(tmp_path):
    clean = "订单号,金额\nA001,10\n"
    e, a = load_pair(tmp_path, clean, clean)
    r = compare(e, a, key="订单号")
    page = render(r, expected_path="e.csv", actual_path="a.csv", key="订单号", tolerance=0.0)
    assert "数据一致" in page

    a2 = load_csv(make_csv(tmp_path, "a2.csv", "订单号,金额\nA001,99\n"))
    r2 = compare(e, a2, key="订单号")
    page2 = render(r2, expected_path="e.csv", actual_path="a.csv", key="订单号", tolerance=0.0)
    assert "发现 1 处差异" in page2


def test_cli_exit_codes(tmp_path):
    clean = "订单号,金额\nA001,10\n"
    ep = make_csv(tmp_path, "e.csv", clean)
    ap = make_csv(tmp_path, "a.csv", clean)
    rep = tmp_path / "r.html"

    assert main([ep, ap, "--key", "订单号", "--report", str(rep)]) == 0
    assert rep.exists() and "dqcheck" in rep.read_text(encoding="utf-8")

    bad = make_csv(tmp_path, "a2.csv", "订单号,金额\nA001,99\n")
    assert main([ep, bad, "--key", "订单号", "--report", str(tmp_path / "r2.html")]) == 1

    missing = make_csv(tmp_path, "e2.csv", "订单号,金额\nA001,10\nA002,20\n")
    assert main([missing, ap, "--key", "订单号", "--report", str(tmp_path / "r3.html")]) == 1


def test_cli_error_exit_code(tmp_path):
    ap = make_csv(tmp_path, "a.csv", "订单号,金额\nA001,10\n")
    assert main([str(tmp_path / "nope.csv"), ap, "--report", str(tmp_path / "r.html")]) == 2


def test_cli_bad_key_is_error(tmp_path):
    ep = make_csv(tmp_path, "e.csv", "订单号,金额\nA001,10\n")
    ap = make_csv(tmp_path, "a.csv", "订单号,金额\nA001,10\n")
    assert main([ep, ap, "--key", "不存在", "--report", str(tmp_path / "r.html")]) == 2


def test_cli_report_path_is_directory(tmp_path):
    ep = make_csv(tmp_path, "e.csv", "订单号,金额\nA001,10\n")
    ap = make_csv(tmp_path, "a.csv", "订单号,金额\nA001,10\n")
    assert main([ep, ap, "--report", str(tmp_path)]) == 2


def test_cli_report_parent_missing(tmp_path):
    ep = make_csv(tmp_path, "e.csv", "订单号,金额\nA001,10\n")
    ap = make_csv(tmp_path, "a.csv", "订单号,金额\nA001,10\n")
    bad = tmp_path / "no_such_dir" / "r.html"
    assert main([ep, ap, "--report", str(bad)]) == 2


def test_cli_input_directory_is_error(tmp_path):
    ap = make_csv(tmp_path, "a.csv", "订单号,金额\nA001,10\n")
    assert main([str(tmp_path), ap, "--report", str(tmp_path / "r.html")]) == 2
