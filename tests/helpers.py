"""测试共用工具。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def make_csv(tmp_path, name, text, encoding="utf-8"):
    """在 tmp_path 下写一个 CSV，返回路径字符串。"""
    p = tmp_path / name
    p.write_text(text, encoding=encoding)
    return str(p)
