"""命令行入口。退出码：0 = 数据一致；1 = 存在差异；2 = 运行错误。"""

import argparse
import sys
from pathlib import Path

import pandas as pd

from .compare import compare, load_csv
from .report import render

EXIT_OK = 0
EXIT_DIFF = 1
EXIT_ERROR = 2


def build_parser():
    parser = argparse.ArgumentParser(
        prog="dqcheck",
        description="数据对账与一致性校验：对预期/实际两份数据做结构比对与逐行校验，输出 HTML 差异报告。",
    )
    parser.add_argument("expected", help="预期数据 CSV 文件")
    parser.add_argument("actual", help="实际数据 CSV 文件")
    parser.add_argument("--key", default=None, help="主键列名；缺省按行序号对齐")
    parser.add_argument(
        "--tolerance", type=float, default=0.0, help="数值容差（绝对值），默认 0"
    )
    parser.add_argument(
        "--report", default="dqcheck_report.html", help="HTML 报告输出路径，默认 dqcheck_report.html"
    )
    parser.add_argument(
        "--max-rows", type=int, default=200, help="报告中差异明细最多显示行数，默认 200"
    )
    return parser


def _normalize_report_path(path):
    """规范化报告输出路径：展开 ~ 与相对段（resolve 后不存在 ../ 穿越语义），
    并校验父目录存在、目标不是目录，给出干净的 CLI 错误而非堆栈。"""
    p = Path(path).expanduser().resolve()
    if p.is_dir():
        raise IsADirectoryError(f"报告输出路径是目录：{p}")
    if not p.parent.is_dir():
        raise FileNotFoundError(f"报告输出目录不存在：{p.parent}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)

    try:
        expected = load_csv(args.expected)
        actual = load_csv(args.actual)
    except (OSError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        print(f"[错误] 无法读取输入文件：{exc}")
        return EXIT_ERROR

    try:
        result = compare(expected, actual, key=args.key, tolerance=args.tolerance)
    except KeyError as exc:
        print(f"[错误] {exc.args[0] if exc.args else exc}")
        return EXIT_ERROR

    try:
        report_path = _normalize_report_path(args.report)
        html = render(
            result,
            expected_path=args.expected,
            actual_path=args.actual,
            key=args.key,
            tolerance=args.tolerance,
            max_rows=args.max_rows,
        )
        report_path.write_text(html, encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"[错误] 无法写入报告：{exc}")
        return EXIT_ERROR

    print("== dqcheck 对账结果 ==")
    print(
        f"预期: {args.expected} ({len(expected)} 行)   "
        f"实际: {args.actual} ({len(actual)} 行)"
    )
    print(f"主键: {args.key or '未指定（按行序对齐）'}   数值容差: {args.tolerance:g}")
    print(
        f"结构差异: 缺列 {len(result.schema_missing_in_actual)} / 多列 "
        f"{len(result.schema_extra_in_actual)}   "
        f"主键重复: {result.duplicate_keys_expected} / {result.duplicate_keys_actual}   "
        f"缺行: {len(result.missing_in_actual)} / {len(result.missing_in_expected)}   "
        f"字段差异: {len(result.field_diffs)}"
    )
    print(f"报告已生成: {args.report}")
    if result.passed:
        print("结论: 数据一致（退出码 0）")
    else:
        print(f"结论: 发现 {result.issue_count} 处差异（退出码 1）")
    return EXIT_OK if result.passed else EXIT_DIFF


if __name__ == "__main__":
    sys.exit(main())
