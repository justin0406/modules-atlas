#!/usr/bin/env python3
"""聚合 Surge 模块站点快照 → rules-surge.json。

输入（由 workflow 每日拉取，不入库）：
  qingr.tar.gz   QingRex/LoonKissSurge 仓库归档（站点 surge.qingr.moe 不可达后的替代源）
  son.json       https://son.zhiaon.top/data/modules.json
  yfamily.html   https://yfamilys.com/surge 的模块列表页
  hey.tar.gz     https://github.com/Hey-sayiwanna/Surge-Modules 的 main 分支归档

输出：rules-surge.json，按来源分组并分配 R/S/Y/H 序号。
"""
import html
import json
import os
import re
import sys
import tarfile
import urllib.parse
from collections import Counter

from common import MIN_COUNTS, REPO_HEY, SON_RAW, SURGE_SITES, clean_text
from parse_common import run_parser


QINGR_RAW = "https://raw.githubusercontent.com/QingRex/LoonKissSurge/refs/heads/main/"


def parse_qingr(path):
    """QingRex/LoonKissSurge 仓库归档：按 Surge/ 目录下的 .sgmodule 路径生成条目。

    与原站点 surge.qingr.moe 的 <a class="file"> 列表等价：目录决定分类，
    文件名去 .beta/.official 后缀即名称；raw 编码与站点 href 保持一致。
    """
    recs = []
    errors = []
    with tarfile.open(path, "r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            rel = member.name.split("/", 1)[1] if "/" in member.name else member.name
            if not rel.endswith(".sgmodule") or not rel.startswith("Surge/"):
                continue
            if rel.startswith("Surge/Official/"):
                category = "官方"
            elif rel.startswith("Surge/Beta/"):
                category = "Beta"
            else:
                category = "主库"
            stem = rel.rsplit("/", 1)[-1]
            name = re.sub(r"(\.beta|\.official)?\.sgmodule$", "", stem).strip()
            if not name:
                errors.append(f"QingRex 无法识别文件名：{rel}")
                continue
            recs.append({
                "siteKey": "qingr",
                "name": name,
                "category": category,
                "desc": "",
                "author": "",
                "raw": QINGR_RAW + urllib.parse.quote(rel, safe="/!'()*-._~"),
                "file": name,
            })
    order = {"主库": 0, "Beta": 1, "官方": 2}
    recs.sort(key=lambda r: (order.get(r["category"], 9), r["name"], r["raw"]))
    return recs, errors


def parse_son(path):
    """son.zhiaon.top：/data/modules.json 模块索引。"""
    data = json.load(open(path, encoding="utf-8"))
    recs = []
    errors = []
    if not isinstance(data, list):
        return recs, ["Son 数据不是数组"]
    seen = set()
    for i, it in enumerate(data):
        if not isinstance(it, dict):
            errors.append(f"Son 第 {i + 1} 项不是对象")
            continue
        slug = str(it.get("slug") or "").strip()
        name = clean_text(it.get("name"), unescape=True)
        if not slug or not name:
            errors.append(f"Son 第 {i + 1} 项缺少 slug/name")
            continue
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", slug):
            errors.append(f"Son slug 非法：{slug}")
            continue
        if slug in seen:
            errors.append(f"Son 重复 slug：{slug}")
            continue
        seen.add(slug)
        cat = it.get("category") or {}
        category = clean_text(cat.get("name") if isinstance(cat, dict) else "", unescape=True) or "其他"
        raw = str(it.get("rawUrl") or (SON_RAW + slug + ".sgmodule")).strip()
        recs.append({
            "siteKey": "son",
            "name": name,
            "category": category,
            "desc": clean_text(it.get("description"), unescape=True),
            "author": clean_text(it.get("author"), unescape=True),
            "slug": slug,
            "version": str(it.get("version") or "").strip(),
            "updated": str(it.get("updatedAt") or "")[:10],
            "raw": raw,
            "file": slug,
        })
    recs.sort(key=lambda r: r["slug"])
    return recs, errors


def parse_yfamily(path):
    """yfamilys.com/surge：按钮式模块列表（.module 与 .sgmodule）。"""
    text = open(path, encoding="utf-8").read()
    m = re.search(r'<main id="main">(.*?)</main>', text, re.S)
    body = m.group(1) if m else text
    recs = []
    errors = []
    seen = set()
    for href, label in re.findall(r'<a href="([^"]+)"><button[^>]*>(.*?)</button></a>', body, re.S):
        raw = html.unescape(href).strip()
        name = clean_text(re.sub(r"<[^>]+>", "", label), unescape=True)
        path_part = urllib.parse.urlsplit(raw).path
        ext = path_part.rsplit(".", 1)[-1].lower() if "." in path_part else ""
        if ext not in ("module", "sgmodule"):
            continue
        if not name or not raw.startswith("https://"):
            errors.append(f"yfamily 条目不完整：{name!r} {raw!r}")
            continue
        # 同一 URL 在 yfamily 页面重复出现（甚至配了不同名字，如 agenda.module
        # 同时标 Agenda 与即刻运动）；按 URL 去重，保留首次出现的名称。
        if raw in seen:
            continue
        seen.add(raw)
        stem = urllib.parse.unquote(path_part.rsplit("/", 1)[-1].rsplit(".", 1)[0])
        recs.append({
            "siteKey": "yfamily",
            "name": name,
            "category": "面板" if name.startswith("面板") else "模块",
            "desc": "",
            "author": "",
            "raw": raw,
            "file": stem or name,
        })
    recs.sort(key=lambda r: (r["category"], r["name"], r["raw"]))
    return recs, errors


def parse_hey(path):
    """Hey-sayiwanna/Surge-Modules：仓库归档内 .sgmodule 头部元信息。"""
    recs = []
    errors = []
    with tarfile.open(path, "r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile() or not member.name.endswith(".sgmodule"):
                continue
            rel = member.name.split("/", 1)[1] if "/" in member.name else member.name
            fh = tf.extractfile(member)
            if fh is None:
                continue
            text = fh.read().decode("utf-8", "replace").lstrip("\ufeff")
            head = {}
            for line in text.splitlines()[:60]:
                mm = re.match(r"^#!\s*([A-Za-z0-9_-]+)\s*=\s*(.*?)\s*$", line)
                if mm:
                    head[mm.group(1).lower()] = clean_text(mm.group(2), unescape=True)
            stem = os.path.basename(rel).rsplit(".", 1)[0]
            name = head.get("name") or stem
            recs.append({
                "siteKey": "hey",
                "name": name,
                "category": "去广告",
                "desc": head.get("desc", ""),
                "author": head.get("author", "Hey-sayiwanna"),
                "version": head.get("version", ""),
                "updated": head.get("date", ""),
                "raw": REPO_HEY + urllib.parse.quote(rel, safe="/"),
                "file": stem,
            })
    recs.sort(key=lambda r: r["raw"])
    return recs, errors


JOBS = [
    ("qingr", parse_qingr, "qingr.tar.gz"),
    ("son", parse_son, "son.json"),
    ("yfamily", parse_yfamily, "yfamily.html"),
    ("hey", parse_hey, "hey.tar.gz"),
]
PREFIX = {"qingr": "R", "son": "S", "yfamily": "Y", "hey": "H"}
SURGE_SITES_BY_KEY_LABEL = {s["key"]: s["label"] for s in SURGE_SITES}


def parse_all(base):
    """聚合四个快照 → (all_recs, errors, report_lines)。"""
    all_recs = []
    errors = []
    report = []
    for key, fn, filename in JOBS:
        path = os.path.join(base, filename)
        if not os.path.exists(path):
            errors.append(f"缺少快照文件 {filename}（{SURGE_SITES_BY_KEY_LABEL[key]}）")
            continue
        try:
            recs, errs = fn(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{filename} 解析异常：{type(exc).__name__}: {exc}")
            continue
        errors.extend(errs)
        if len(recs) < MIN_COUNTS[key]:
            errors.append(f"{filename} 条数异常：{len(recs)} < {MIN_COUNTS[key]}")
        site = next(s for s in SURGE_SITES if s["key"] == key)
        for n, rec in enumerate(recs, 1):
            rec["id"] = "%s%d" % (PREFIX[key], n)
            rec["site"] = site["label"]
            rec["badge"] = site["badge"]
        all_recs.extend(recs)
        report.append("%s %s %d %s" % (
            key, site["label"], len(recs), dict(Counter(r["category"] for r in recs).most_common())))
    report.append("total %d" % len(all_recs))
    return all_recs, errors, report


def main():
    return run_parser("surge", "rules-surge.json", parse_all, min_count=MIN_COUNTS["surge"])


if __name__ == "__main__":
    sys.exit(main())
