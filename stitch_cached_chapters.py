#!/usr/bin/env python3
"""将 novel543_export.py 的逐章缓存按 format_txt.py 的规则拼成 TXT。"""

import argparse
import json
import re
import unicodedata
from pathlib import Path

from opencc import OpenCC

HEADING_RE = re.compile(r"^\s*(?:第\s*)?([0-9０-９]+)\s*(?:[章節节回]|[.．、])")


def columns(value):
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in value)


def wrap_paragraph(value, width):
    line = "　　"
    lines = []
    for char in value:
        if columns(line) + columns(char) > width:
            lines.append(line)
            line = ""
        line += char
    if line.strip():
        lines.append(line)
    return "\n".join(lines)


def read_chapter(cache_dir, number):
    path = cache_dir / f"{number}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"缓存格式错误：{path}")
    title = data.get("title")
    paragraphs = data.get("paragraphs")
    if not isinstance(title, str) or not isinstance(paragraphs, list) or not paragraphs:
        raise ValueError(f"标题或正文缺失：{path}")
    match = HEADING_RE.search(title)
    if not match or int(match.group(1)) != number:
        raise ValueError(f"章号与缓存文件名不一致：{path}")
    if any(not isinstance(part, str) or not part.strip() for part in paragraphs):
        raise ValueError(f"正文段落无效：{path}")
    return title, paragraphs


def stitch(cache_dir, start, end, width=76):
    if start < 1 or end < start or width < 12:
        raise ValueError("章号范围或行宽无效")
    convert = OpenCC("t2s").convert
    blocks = []
    for number in range(start, end + 1):
        title, paragraphs = read_chapter(cache_dir, number)
        title = convert(title.strip())
        padding = "　" * max(0, (width - columns(title)) // 4)
        blocks.append(padding + title)
        for paragraph in paragraphs:
            content = convert(paragraph.strip())
            blocks.append(wrap_paragraph(content, width))
    return "\n\n".join(blocks) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=Path(".novel543-cache"))
    parser.add_argument("--start", type=int, default=200)
    parser.add_argument("--end", type=int, default=500)
    parser.add_argument("--width", type=int, default=76)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = stitch(args.cache_dir, args.start, args.end, args.width)
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(result)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(1, f"拼接失败：{exc}\n")
    print(f"完成：{args.output}；{args.end - args.start + 1} 章")


if __name__ == "__main__":
    main()
