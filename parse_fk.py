#!/usr/bin/env python3
"""解析 fkingikelee/fkikelee 的 README.md（Loon 插件清单）→ rules-fk.json。"""
import json
import os
import re
import sys
from collections import Counter

from common import fk_raw_url, install_url

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "README-fkikelee.md")

sec_re = re.compile(r"^##\s*(.+?)（(\d+)）\s*$")
link_re = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")

section = ""
items = []
errors = []
expect = 0
for lineno, raw_line in enumerate(open(SRC, encoding="utf-8"), 1):
    line = raw_line.rstrip("\n")
    m = sec_re.match(line)
    if m:
        section = m.group(1).strip()
        expect += int(m.group(2))
        continue
    if not line.startswith("|"):
        continue
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) < 2 or cells[1].startswith("---") or cells[0] in ("名称",):
        continue
    lm = link_re.search(cells[0])
    fm = re.search(r"`([^`]+)`", cells[1])
    if not (lm and fm):
        errors.append(f"第 {lineno} 行：无法解析名称/文件名：{line[:100]}")
        continue
    name, raw = lm.group(1), lm.group(2)
    stem = fm.group(1).rsplit(".", 1)[0]
    if not raw.endswith(stem + ".lpx"):
        errors.append(f"第 {lineno} 行：文件名与链接不一致：{name} {raw} {stem}")
    if raw != fk_raw_url(stem):
        errors.append(f"第 {lineno} 行：raw 路径不是标准 lpx 路径：{name} {raw}")
    if not section:
        errors.append(f"第 {lineno} 行：缺少所属分区：{name}")
    items.append({
        "id": "F%d" % (len(items) + 1),
        "name": name,
        "section": section,
        "file": stem + ".lpx",
        "raw": raw,
        "install": install_url(raw, "loon", name),
        "note": "",
    })
    # note 放在后面处理，避免上面的必填校验干扰
    if len(cells) > 3:
        note = cells[3]
        note = link_re.sub(lambda x: x.group(1), note)
        note = re.sub(r"\*\*|__", "", note).strip()
        items[-1]["note"] = note

print("items", len(items), "expect", expect)
print(Counter(i["section"] for i in items))
print("no install:", sum(1 for i in items if not i["install"]))
print("no note:", sum(1 for i in items if not i["note"]))
print("name dupes:", [k for k, v in Counter(i["name"] for i in items).items() if v > 1][:10])
if len(items) != expect:
    errors.append(f"解析条数 {len(items)} 与 README 声明 {expect} 不一致")

if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)

with open(os.path.join(BASE, "rules-fk.json"), "w", encoding="utf-8") as fh:
    json.dump(items, fh, ensure_ascii=False, indent=1)
