#!/usr/bin/env python3
"""把 wool_scripts 的 README-RULE.md 解析成结构化快查库。

用法：python3 parse.py [--csv]   # 默认只写 rules.json；--csv 额外写出 rules.csv（仅本地查看）
"""
import csv
import json
import os
import re
import sys
from collections import Counter

from common import CLIENT_FIELDS, install_url

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "README-RULE.md")

row_re = re.compile(r"^\|\s*(\d+)\s*\|(.*)\|\s*$")
link_re = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")

rows = []
errors = []
matched = 0

with open(SRC, encoding="utf-8") as fh:
    for lineno, raw_line in enumerate(fh, 1):
        line = raw_line.strip()
        m = row_re.match(line)
        if not m:
            continue
        matched += 1
        idx = int(m.group(1))
        cells = m.group(2).split("|")
        if len(cells) < len(CLIENT_FIELDS) + 1:
            errors.append(f"第 {lineno} 行：表格列数不足（{len(cells)} < {len(CLIENT_FIELDS) + 1}）")
            continue
        name = cells[0].strip()
        rec = {"id": idx, "name": name}
        for i, (field, client) in enumerate(CLIENT_FIELDS):
            cell = cells[1 + i]
            raw = ""
            for label, url in link_re.findall(cell):
                if "Raw" in label:
                    raw = url
                    break
            rec[field] = {"raw": raw}
            if raw:
                mm = re.search(r"/raw/main/(.+)$", raw)
                if not mm:
                    errors.append(f"第 {lineno} 行 {field}：无法从 raw 链接反推路径：{raw}")
                    continue
                path = mm.group(1)
                parts = path.split("/")
                rec["file"] = parts[-1]
                rec["part"] = parts[-2] if len(parts) >= 2 else ""
        if not rec.get("file") or not rec.get("part"):
            errors.append(f"第 {lineno} 行 {name}：缺少分区或文件名")
            continue
        if not any(rec[field]["raw"] for field, _ in CLIENT_FIELDS):
            errors.append(f"第 {lineno} 行 {name}：四个客户端都没有 raw 链接")
        rows.append(rec)

rows.sort(key=lambda r: r["id"])

ids = [r["id"] for r in rows]
dupe_ids = [k for k, v in Counter(ids).items() if v > 1]
if dupe_ids:
    errors.append(f"重复 id：{dupe_ids[:10]}")
if len(rows) != matched:
    errors.append(f"解析行数 {len(rows)} 与匹配到的表格行 {matched} 不一致")

print("total rows:", len(rows), "matched:", matched)
print("id gaps:", [i for i in range(1, max(ids) + 1) if i not in set(ids)][:20] if ids else [])
print("dupe ids:", dupe_ids[:10])
print("dupe names:", [k for k, v in Counter(r["name"] for r in rows).items() if v > 1][:20])
print("parts:", Counter(r.get("part", "?") for r in rows).most_common())
for field, _ in CLIENT_FIELDS:
    print(field, "missing raw:", sum(1 for r in rows if not r[field]["raw"]))
lverm = [r for r in rows if r.get("file") and r["Loon"]["raw"] and r["Surge"]["raw"]
         and r["Loon"]["raw"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
         != r["Surge"]["raw"].rsplit("/", 1)[-1].rsplit(".", 1)[0]]
print("Loon/Surge 文件名不一致:", len(lverm))

if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)

with open(os.path.join(BASE, "rules.json"), "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)

if "--csv" in sys.argv[1:]:
    # rules.csv 仅本地排查用，默认不生成（避免每次解析白写 ~940KB）；install 列按需现算。
    with open(os.path.join(BASE, "rules.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["序号", "名称", "分区", "文件名(不带扩展名)",
                    "Loon_Raw", "Loon_导入", "QuanX_Raw", "QuanX_导入",
                    "Surge_Raw", "Surge_导入", "Egern_Raw", "Egern_导入"])
        for r in rows:
            cells = []
            for field, client in CLIENT_FIELDS:
                raw = r[field]["raw"]
                cells.extend([raw, install_url(raw, client, r["name"]) if raw else ""])
            w.writerow([r["id"], r["name"], r.get("part", ""), r.get("file", "").rsplit(".", 1)[0]] + cells)
