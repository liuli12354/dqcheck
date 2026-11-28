"""HTML 差异报告生成：所有取值经 html 转义，报告可直接归档或发送。"""

import html
from datetime import datetime

import pandas as pd

MAX_SECTION_ROWS = 200


def _fmt(value):
    """报告单元格格式化：缺失显示（空），数值去尾零，文本一律 html 转义。"""
    if pd.isna(value):
        return "（空）"
    if isinstance(value, float):
        return f"{value:g}"
    return html.escape(str(value))


def _table(header, rows):
    head = "".join(f"<th>{h}</th>" for h in header)
    body = "".join(f"<tr>{''.join(f'<td>{c}</td>' for c in row)}</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render(result, *, expected_path, actual_path, key, tolerance, max_rows=MAX_SECTION_ROWS):
    """渲染完整 HTML 报告。差异明细超过 max_rows 时截断并注明总数。"""
    banner = (
        '<div class="banner pass">数据一致，未发现差异</div>'
        if result.passed
        else f'<div class="banner fail">发现 {result.issue_count} 处差异</div>'
    )

    meta_rows = [
        ("预期文件", html.escape(str(expected_path))),
        ("实际文件", html.escape(str(actual_path))),
        ("主键", html.escape(key) if key else "未指定（按行序对齐）"),
        ("数值容差", f"{tolerance:g}"),
        ("生成时间", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    ]

    cards = [
        ("对齐行数", result.rows_compared),
        ("完全一致行", result.matched_rows),
        ("字段差异", len(result.field_diffs)),
        ("缺行", len(result.missing_in_actual) + len(result.missing_in_expected)),
        (
            "结构问题",
            len(result.schema_missing_in_actual) + len(result.schema_extra_in_actual),
        ),
        ("主键重复", result.duplicate_keys_expected + result.duplicate_keys_actual),
    ]
    cards_html = "".join(
        f'<div class="card"><div class="num">{v}</div><div class="label">{k}</div></div>'
        for k, v in cards
    )

    # 结构差异
    schema_rows = []
    for col in result.schema_missing_in_actual:
        schema_rows.append(("预期有、实际缺的列", html.escape(str(col))))
    for col in result.schema_extra_in_actual:
        schema_rows.append(("预期没有、实际多出的列", html.escape(str(col))))
    schema_html = (
        f'<h2>结构差异</h2>{_table(["类别", "列名"], schema_rows)}'
        if schema_rows
        else "<h2>结构差异</h2><p class='none'>无</p>"
    )

    # 主键重复
    dup_rows = []
    if result.duplicate_keys_expected:
        dup_rows.append(("预期数据", result.duplicate_keys_expected))
    if result.duplicate_keys_actual:
        dup_rows.append(("实际数据", result.duplicate_keys_actual))
    dup_html = (
        f'<h2>主键重复</h2>{_table(["数据侧", "重复主键个数"], dup_rows)}'
        if dup_rows
        else "<h2>主键重复</h2><p class='none'>无</p>"
    )

    # 缺行明细
    miss_rows = [
        (html.escape(str(k)), ln, "实际数据中缺失")
        for k, ln in result.missing_in_actual
    ]
    miss_rows += [
        (html.escape(str(k)), ln, "预期数据中缺失")
        for k, ln in result.missing_in_expected
    ]
    if miss_rows:
        miss_note = (
            f'<p class="note">共 {len(miss_rows)} 条，仅显示前 {max_rows} 条</p>'
            if len(miss_rows) > max_rows
            else ""
        )
        miss_html = (
            f'<h2>缺行明细</h2>'
            f'{_table(["主键", "所在文件行号", "说明"], miss_rows[:max_rows])}{miss_note}'
        )
    else:
        miss_html = "<h2>缺行明细</h2><p class='none'>无</p>"

    # 字段差异
    diff_rows = [
        (
            html.escape(d.key),
            html.escape(d.column),
            _fmt(d.expected),
            _fmt(d.actual),
            d.kind,
        )
        for d in result.field_diffs
    ]
    if diff_rows:
        diff_note = (
            f'<p class="note">共 {len(diff_rows)} 条，仅显示前 {max_rows} 条</p>'
            if len(diff_rows) > max_rows
            else ""
        )
        diff_html = (
            '<h2>字段差异</h2>'
            f'{_table(["主键", "字段", "预期值", "实际值", "类型"], diff_rows[:max_rows])}{diff_note}'
        )
    else:
        diff_html = "<h2>字段差异</h2><p class='none'>无</p>"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>dqcheck 对账报告</title>
<style>
  body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; margin: 0;
         background: #f5f6f8; color: #1f2937; }}
  .wrap {{ max-width: 960px; margin: 0 auto; padding: 24px 16px 48px; }}
  h1 {{ font-size: 22px; margin: 8px 0 16px; }}
  .banner {{ padding: 14px 18px; border-radius: 8px; font-size: 16px; font-weight: 600; }}
  .banner.pass {{ background: #dcfce7; color: #166534; }}
  .banner.fail {{ background: #fee2e2; color: #991b1b; }}
  .cards {{ display: flex; gap: 12px; flex-wrap: wrap; margin: 16px 0; }}
  .card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 8px;
          padding: 12px 20px; min-width: 110px; }}
  .card .num {{ font-size: 22px; font-weight: 700; }}
  .card .label {{ font-size: 12px; color: #6b7280; margin-top: 4px; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff;
          border: 1px solid #e5e7eb; margin: 8px 0; font-size: 14px; }}
  th, td {{ border-bottom: 1px solid #e5e7eb; padding: 8px 10px; text-align: left; }}
  th {{ background: #f9fafb; font-weight: 600; }}
  tbody tr:nth-child(even) {{ background: #fafafa; }}
  h2 {{ font-size: 16px; margin: 24px 0 8px; }}
  .none {{ color: #9ca3af; }}
  .note {{ color: #92400e; font-size: 13px; }}
</style>
</head>
<body>
<div class="wrap">
<h1>dqcheck 数据对账报告</h1>
{banner}
<div class="cards">{cards_html}</div>
{_table(["项目", "内容"], meta_rows)}
{schema_html}
{dup_html}
{miss_html}
{diff_html}
</div>
</body>
</html>
"""
