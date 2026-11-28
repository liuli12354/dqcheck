# dqcheck — 数据对账与一致性校验 CLI 工具

[![CI](https://github.com/liuli12354/dqcheck/actions/workflows/ci.yml/badge.svg)](https://github.com/liuli12354/dqcheck/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.12-blue)](https://github.com/liuli12354/dqcheck)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

对"预期数据 / 实际数据"两份数据做结构比对与逐行一致性校验的命令行工具，输出 HTML 差异报告，可直接嵌入流水线做数据断言。

典型场景：测试中的预期/实际一致性校验、新旧版本报表对账、台账与业务数据核对。

![对账报告示例](docs/screenshot.png)

## 特性

- **主键对齐**：按主键列对齐两份数据（缺省按行序），双向缺行检测、主键重复检测
- **类型归一化**：全角→半角、千分位、货币符号、文本型数字（`"１,３５０"` 与 `1350` 判等）
- **数值容差**：浮点漂移可配置绝对容差（`--tolerance`）
- **统一空值口径**：空串、空白、缺失字段、NaN 一律视为"缺失"，双侧缺失判等
- **编码自动识别**：UTF-8 / GB18030 自动探测，中文乱码文件可直接对账
- **HTML 差异报告**：汇总卡片 + 结构差异 / 缺行 / 字段差异逐条明细，可归档可直接发送
- **CI 友好退出码**：`0` 一致 / `1` 有差异 / `2` 运行错误，可直接当流水线断言用

## 快速开始

```bash
pip install -e .

# 基本用法：按"订单号"主键对账
dqcheck examples/expected.csv examples/actual.csv --key 订单号 --report report.html

# 不指定主键时按行序对齐
dqcheck old.csv new.csv

# 浮点容差对账
dqcheck a.csv b.csv --key id --tolerance 0.001
```

与 `python -m dqcheck ...` 等价。示例数据见 `examples/`，其中 `supplier_gbk.csv`
为 GBK 编码文件，用于演示编码自动识别。

## 退出码

| 退出码 | 含义 | 典型用法 |
|--------|------|----------|
| 0 | 数据一致 | 流水线放行 |
| 1 | 存在差异 | 拦截流水线 / 触发告警 |
| 2 | 运行错误 | 文件缺失、格式非法、主键列不存在 |

## 比对口径（设计决策）

1. **缺失即等值**：空串、纯空白、行短于表头缺的字段、pandas NaN，统一归一为"缺失"。
   双侧缺失视为一致，单侧缺失视为差异。口径见 `compare._values_differ`。
2. **类型按列推断**：某列可转数值的单元格占比 > 80% 记为数值列，该列全部按
   "归一化 → float → 容差比较"处理；推断失败的单格自动回退文本比较。
3. **类型探测先归一化**：探测前先做半角化与千分位清理，避免全角数字导致整列被误判为文本。
4. **主键同样归一化**：主键比对前做半角/空白清理，`A001 ` 与 `A001` 视为同一行。
5. **NaN 不进入比对**：pandas 3.0 字符串 dtype 会把 `None` 隐式转成 `NaN`，
   本工具在 map 前显式转 object dtype 并以 `pd.isna` 判缺失，杜绝 `NaN != NaN` 假差异。

## 开发

```bash
pip install -e . pytest
pytest -v        # 31 个测试，覆盖编码 / 归一化 / 容差 / 缺行 / schema / CLI 退出码
```

代码结构：

```
src/dqcheck/
  normalize.py   编码探测 + 取值归一化 + 列类型推断
  compare.py     比对引擎（schema / 主键 / 字段差异）
  report.py      HTML 报告渲染（取值全部 html 转义）
  cli.py         命令行入口与退出码约定
tests/           pytest 单元测试与回归用例
.github/         GitHub Actions CI（Python 3.10 / 3.12 矩阵）
```

## 路线图

- [ ] 差异比对的向量化重写（当前实现为清晰优先，大文件可优化）
- [ ] 支持 Excel (.xlsx) 输入
- [ ] 自定义列比对规则（正则、枚举校验）
- [ ] JUnit XML 输出，接入测试平台
