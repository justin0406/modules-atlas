#!/usr/bin/env python3
"""解析 ZenmoFeiShi/Qx 站点页（qx.html，docs/index.html）内嵌的 ITEMS → rules-qx.json。"""
import json
import os
import sys
from collections import Counter
from urllib.parse import urlsplit

from common import MIN_COUNTS, QX_CAT_ORDER, QX_CATS, REPO_QX, qx_install_url
from parse_common import run_parser


def extract_items(text):
    marker = "const ITEMS = "
    idx = text.find(marker)
    if idx < 0:
        raise ValueError("未找到 const ITEMS = 数据块")
    start = idx + len(marker)
    try:
        items, _end = json.JSONDecoder().raw_decode(text, start)
    except json.JSONDecodeError as exc:
        raise ValueError(f"ITEMS 不是合法 JSON: {exc}") from exc
    if not isinstance(items, list):
        raise ValueError("ITEMS 不是数组")
    return items


def parse(base):
    """解析 qx.html 内嵌 ITEMS → (recs, errors, report_lines)。"""
    with open(os.path.join(base, "qx.html"), encoding="utf-8") as fh:
        text = fh.read()
    try:
        items = extract_items(text)
    except ValueError as exc:
        return [], [str(exc)], []

    errors = []
    recs = []
    seen = set()
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            errors.append(f"第 {i + 1} 项不是对象")
            continue
        slug = str(it.get("slug") or "").strip()
        name = str(it.get("name") or "").strip()
        cat = str(it.get("cat") or "").strip()
        kind = str(it.get("kind") or "").strip()
        desc = str(it.get("desc") or "").strip()
        tag = str(it.get("tag") or "").strip()
        file_name = str(it.get("file") or "").strip()
        raw = str(it.get("snippetRaw") or "").strip()
        task = str(it.get("taskLine") or "").strip()
        schedule = str(it.get("schedule") or "").strip()
        update = str(it.get("update") or "").strip()

        if not slug or not name or cat not in QX_CATS or kind not in ("snippet", "script") or not file_name:
            errors.append(f"第 {i + 1} 项缺少必要字段：slug={slug!r} name={name!r} cat={cat!r} kind={kind!r} file={file_name!r}")
            continue
        if slug in seen:
            errors.append(f"重复 slug：{slug}")
            continue
        seen.add(slug)
        if not tag:
            errors.append(f"{slug} 缺少 tag")
            continue
        if raw:
            if not raw.startswith(REPO_QX):
                errors.append(f"{slug} 的 snippetRaw 不在 {REPO_QX} 下：{raw[:100]}")
                continue
            # 上游会给 snippetRaw 加 ?v=x.y.z 这类版本查询串做缓存刷新，
            # 只按 URL 路径判断扩展名与文件名，查询串原样保留用于导入链。
            raw_path = urlsplit(raw).path
            if not raw_path.endswith(".snippet"):
                errors.append(f"{slug} 的 snippetRaw 不是 .snippet：{raw}")
                continue
            stem = raw_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            install = qx_install_url(raw, tag)
        else:
            if not task:
                errors.append(f"{slug} 既无 snippetRaw 也无 taskLine")
                continue
            stem = file_name.rsplit(".", 1)[0]
            install = ""
        if task and "https://" not in task:
            errors.append(f"{slug} 的 taskLine 缺少脚本链接")
        recs.append({
            "_order": i,
            "id": "",
            "slug": slug,
            "name": name,
            "cat": cat,
            "section": QX_CATS[cat],
            "kind": kind,
            "desc": desc,
            "tag": tag,
            "file": file_name,
            "stem": stem,
            "raw": raw,
            "install": install,
            "taskLine": task,
            "schedule": schedule,
            "update": update,
        })

    order = {c: n for n, c in enumerate(QX_CAT_ORDER)}
    recs.sort(key=lambda r: (order.get(r["cat"], 99), r["_order"]))
    for n, rec in enumerate(recs, 1):
        rec["id"] = "Q%d" % n
        rec.pop("_order", None)

    report = [
        "items %d from %d" % (len(recs), len(items)),
        "sections %s" % Counter(r["section"] for r in recs),
        "kinds %s" % Counter(r["kind"] for r in recs),
        "with raw %d with task %d task only %s" % (
            sum(1 for r in recs if r["raw"]), sum(1 for r in recs if r["taskLine"]),
            [r["slug"] for r in recs if not r["raw"]]),
    ]
    return recs, errors, report


def main():
    return run_parser("qx", "rules-qx.json", parse, inputs=["qx.html"],
                      missing_hint="缺少 qx.html，请先下载上游站点页",
                      min_count=MIN_COUNTS["qx"])


if __name__ == "__main__":
    sys.exit(main())
