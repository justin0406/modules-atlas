#!/usr/bin/env python3
"""把 wool_scripts 的 README-RULE.md 解析成结构化快查库。

用法：python3 parse.py [--csv]   # 默认只写 rules.json；--csv 额外写出 rules.csv（仅本地查看）
"""
import csv
import os
import re
import sys
from collections import Counter

from common import CLIENT_FIELDS, MIN_COUNTS, install_url
from parse_common import run_parser

row_re = re.compile(r"^\|\s*(\d+)\s*\|(.*)\|\s*$")
link_re = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")


def parse(base):
    """解析 README-RULE.md 表格 → (rows, errors, report_lines)。"""
    rows = []
    errors = []
    matched = 0
    with open(os.path.join(base, "README-RULE.md"), encoding="utf-8") as fh:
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

    id_set = set(ids)
    report = [
        "total rows: %d matched: %d" % (len(rows), matched),
        "id gaps: %s" % ([i for i in range(1, max(ids) + 1) if i not in id_set][:20] if ids else []),
        "dupe ids: %s" % dupe_ids[:10],
        "dupe names: %s" % [k for k, v in Counter(r["name"] for r in rows).items() if v > 1][:20],
        "parts: %s" % Counter(r.get("part", "?") for r in rows).most_common(),
    ]
    for field, _ in CLIENT_FIELDS:
        report.append("%s missing raw: %d" % (field, sum(1 for r in rows if not r[field]["raw"])))
    lverm = [r for r in rows if r.get("file") and r["Loon"]["raw"] and r["Surge"]["raw"]
             and r["Loon"]["raw"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
             != r["Surge"]["raw"].rsplit("/", 1)[-1].rsplit(".", 1)[0]]
    report.append("Loon/Surge 文件名不一致: %d" % len(lverm))
    return rows, errors, report


def write_csv(records, base):
    # rules.csv 仅本地排查用，默认不生成（避免每次解析白写 ~940KB）；install 列按需现算。
    with open(os.path.join(base, "rules.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["序号", "名称", "分区", "文件名(不带扩展名)",
                    "Loon_Raw", "Loon_导入", "QuanX_Raw", "QuanX_导入",
                    "Surge_Raw", "Surge_导入", "Egern_Raw", "Egern_导入"])
        for r in records:
            cells = []
            for field, client in CLIENT_FIELDS:
                raw = r[field]["raw"]
                cells.extend([raw, install_url(raw, client, r["name"]) if raw else ""])
            w.writerow([r["id"], r["name"], r.get("part", ""), r.get("file", "").rsplit(".", 1)[0]] + cells)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    after = (lambda records, base: write_csv(records, base)) if "--csv" in argv else None
    return run_parser("wool", "rules.json", parse, inputs=["README-RULE.md"],
                      min_count=MIN_COUNTS["wool"], after=after)


if __name__ == "__main__":
    sys.exit(main())
