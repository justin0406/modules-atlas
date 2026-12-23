#!/usr/bin/env python3
"""解析 XinG9（杏九の仓库）的 data/plugins.json → rules-xingjiu.json。

输入（由 workflow 每日拉取，不入库）：
  xingjiu.json    https://xingjiu29.github.io/XinG9/data/plugins.json

输出：rules-xingjiu.json，保留上游顺序并分配 X1..Xn 序号；urls 只保留非空的
Loon / Surge / QuanX 原始文件链接，另有 QX 分流 .list 时放在 list 字段。
"""
import json
import os
import re
import sys
import urllib.parse
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "xingjiu.json")
CLIENT_EXT = {"loon": "plugin", "surge": "sgmodule", "qx": "snippet"}
CLIENT_ORDER = ("loon", "surge", "qx")
LIST_EXT = "list"
MIN_COUNT = 5


def clean_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def check_url(url, repo, branch, clients_key):
    """返回解码后的文件 stem；校验域名、仓库路径与扩展名。"""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.netloc != "raw.githubusercontent.com" or parts.query or parts.fragment:
        raise ValueError(f"URL 形态异常: {url}")
    prefix = f"/xingjiu29/{repo}/{branch}/"
    if not parts.path.startswith(prefix):
        raise ValueError(f"URL 不在 xingjiu29/{repo}@{branch} 下: {url}")
    raw_name = parts.path[len(prefix):]
    if not raw_name or "/" in raw_name:
        raise ValueError(f"URL 文件名层级异常: {url}")
    name = urllib.parse.unquote(raw_name)
    if "/" in name or "\\" in name:
        raise ValueError(f"URL 文件名含路径分隔符: {url}")
    ext = CLIENT_EXT.get(clients_key, LIST_EXT)
    suffix = "." + ext
    if not name.endswith(suffix) or len(name) <= len(suffix):
        raise ValueError(f"URL 扩展名应为 {suffix}: {url}")
    return name[:-len(suffix)]


def parse(data):
    """返回 (records, errors)。"""
    recs = []
    errors = []
    if not isinstance(data, dict):
        return recs, ["xingjiu.json 顶层不是对象"]
    plugins = data.get("plugins")
    if not isinstance(plugins, list):
        return recs, ["xingjiu.json 缺少 plugins 数组"]
    owner = data.get("owner")
    if owner and owner != "xingjiu29":
        errors.append(f"owner 异常：{owner!r}")
    seen = set()
    for i, it in enumerate(plugins, 1):
        if not isinstance(it, dict):
            errors.append(f"第 {i} 项不是对象")
            continue
        slug = str(it.get("id") or "").strip()
        repo = str(it.get("repo") or "").strip()
        branch = str(it.get("branch") or "").strip()
        name = clean_text(it.get("name"))
        author = clean_text(it.get("author"))
        category = clean_text(it.get("tag")) or "其他"
        desc = clean_text(it.get("desc"))
        updated_at = str(it.get("updatedAt") or "").strip()
        updated = updated_at[:10]
        if not slug or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", slug):
            errors.append(f"第 {i} 项 id 非法：{slug!r}")
            continue
        if slug in seen:
            errors.append(f"重复 id：{slug}")
            continue
        if not repo or not branch:
            errors.append(f"{slug} 缺少 repo/branch")
            continue
        if not name:
            errors.append(f"{slug} 缺少 name")
            continue
        if not author:
            errors.append(f"{slug} 缺少 author")
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", updated):
            errors.append(f"{slug} updatedAt 非法：{updated_at!r}")
            continue
        urls_in = it.get("urls")
        if not isinstance(urls_in, dict):
            errors.append(f"{slug} 缺少 urls 对象")
            continue
        clients = it.get("clients")
        if not isinstance(clients, list):
            errors.append(f"{slug} 缺少 clients 数组")
            continue
        unknown = [c for c in clients if c not in CLIENT_ORDER]
        if unknown:
            errors.append(f"{slug} clients 含未知客户端：{unknown}")
            continue
        try:
            urls = {}
            stems = set()
            for c in CLIENT_ORDER:
                url = str(urls_in.get(c) or "").strip()
                if not url:
                    continue
                stem = check_url(url, repo, branch, c)
                stems.add(stem)
                urls[c] = url
            list_url = str(urls_in.get("list") or "").strip()
            if list_url:
                check_url(list_url, repo, branch, "list")
        except ValueError as exc:
            errors.append(f"{slug} {exc}")
            continue
        if set(clients) != set(urls):
            errors.append(f"{slug} clients 与 urls 非空项不一致：clients={clients} urls={sorted(urls)}")
            continue
        if len(stems) != 1:
            errors.append(f"{slug} 各端文件名 stem 不一致：{sorted(stems)}")
            continue
        stem = stems.pop()
        seen.add(slug)
        rec = {
            "id": "X%d" % (len(recs) + 1),
            "slug": slug,
            "name": name,
            "stem": stem,
            "category": category,
            "desc": desc,
            "author": author,
            "updated": updated,
            "urls": urls,
        }
        if list_url:
            rec["list"] = list_url
        recs.append(rec)
    if len(recs) < MIN_COUNT:
        errors.append(f"条数异常：{len(recs)} < {MIN_COUNT}")
    return recs, errors


def main():
    if not os.path.exists(SRC):
        print("缺少 xingjiu.json，请先下载上游 data/plugins.json", file=sys.stderr)
        return 1
    try:
        with open(SRC, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"xingjiu.json 读取失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    recs, errors = parse(data)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    with open(os.path.join(BASE, "rules-xingjiu.json"), "w", encoding="utf-8") as fh:
        json.dump(recs, fh, ensure_ascii=False, indent=1)
    print("xingjiu", len(recs), "from", len(data.get("plugins", [])), "items")
    print("categories", dict(Counter(r["category"] for r in recs)))
    print("clients",
          "loon", sum(1 for r in recs if "loon" in r["urls"]),
          "surge", sum(1 for r in recs if "surge" in r["urls"]),
          "qx", sum(1 for r in recs if "qx" in r["urls"]),
          "list", sum(1 for r in recs if r.get("list")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
