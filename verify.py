#!/usr/bin/env python3
"""校验解析与构建结果，防止上游格式变动导致空数据或坏链接上线。"""
import json
import os
import sys
import urllib.parse
from collections import Counter

from common import (CLIENT_FIELDS, DIR, EXT, LABEL, REPO_W, TARGETS, apply_url_fix,
                    fk_raw_url, install_url, load_url_fix)

BASE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as fh:
        return json.load(fh)


def valid_url(value, schemes=("http", "https")):
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        return False
    return parts.scheme in schemes and (bool(parts.netloc) if parts.scheme in ("http", "https") else True)


def extract_const(page, name):
    marker = "const %s = " % name
    start = page.find(marker)
    if start < 0:
        return None
    start += len(marker)
    end = page.find(";\n", start)
    if end < 0:
        end = len(page)
    return json.loads(page[start:end])


def main():
    wool = load("rules.json")
    fk = load("rules-fk.json")
    packs = load("packs.json")
    errors = []
    url_fix = load_url_fix(BASE)
    for rid, fixes in url_fix.items():
        if not any(str(r.get("id")) == str(rid) for r in wool):
            errors.append(f"rules-urls.json 含有未知 id: {rid}")
            break
        bad = [k for k in fixes if k not in ("L", "Q", "S", "E")]
        if bad:
            errors.append(f"rules-urls.json 含有未知客户端标记: {rid} {bad}")
            break

    if len(wool) < 600:
        errors.append(f"wool 条数异常: {len(wool)}")
    if len(fk) < 250:
        errors.append(f"ikeLee 条数异常: {len(fk)}")
    if len(packs) < 20:
        errors.append(f"合集条数异常: {len(packs)}")

    wool_ids = [r.get("id") for r in wool]
    fk_ids = [r.get("id") for r in fk]
    for label, ids in (("wool", wool_ids), ("ikeLee", fk_ids)):
        dupes = [k for k, v in Counter(ids).items() if v > 1]
        if dupes:
            errors.append(f"{label} 重复 id: {dupes[:10]}")

    # 关键字段与链接完整性
    for r in wool:
        if not r.get("file") or not r.get("part") or not r.get("name"):
            errors.append(f"wool 记录不完整: {r.get('name') or r.get('id')}")
            break
        if not any(r[field]["raw"] for field, _ in CLIENT_FIELDS):
            errors.append(f"wool 记录没有可用 raw: {r.get('name')}")
            break
        for field, client in CLIENT_FIELDS:
            item = r.get(field) or {}
            raw, imp = item.get("raw", ""), item.get("install", "")
            if not raw:
                if imp:
                    errors.append(f"wool 有 install 但无 raw: {r.get('name')} {field}")
                    break
                continue
            if not valid_url(raw):
                errors.append(f"wool raw 非法: {r.get('name')} {field} {raw[:80]}")
                break
            path = (r.get("path") or {}).get(field, "")
            if not path or raw != REPO_W + path:
                errors.append(f"wool raw 路径异常: {r.get('name')} {field} {raw[:80]}")
                break
            expected = install_url(raw, client, r["name"])
            if imp != expected:
                errors.append(f"wool install 与规范不一致: {r.get('name')} {field}")
                break

    for r in fk:
        if not r.get("file") or not r.get("section") or not r.get("name") or not r.get("raw"):
            errors.append(f"ikeLee 记录不完整: {r.get('name') or r.get('id')}")
            break
        stem = r["file"].rsplit(".", 1)[0]
        if r["raw"] != fk_raw_url(stem):
            errors.append(f"ikeLee raw 路径异常: {r.get('name')} {r['raw'][:80]}")
            break
        if not valid_url(r["raw"]):
            errors.append(f"ikeLee raw 非法: {r.get('name')}")
            break
        if r.get("install") != install_url(r["raw"], "loon", r["name"]):
            errors.append(f"ikeLee install 与规范不一致: {r.get('name')}")
            break

    for p in packs:
        if not p.get("name") or not p.get("raw"):
            errors.append(f"合集记录不完整: {p.get('name')}")
            break
        if not valid_url(p["raw"]):
            errors.append(f"合集 raw 非法: {p.get('name')}")
            break
        if p.get("install") and not valid_url(p["install"], ("http", "https", "stash")):
            errors.append(f"合集 install 非法: {p.get('name')}")
            break
        bad_clients = [c for c in p.get("c", []) if c not in LABEL]
        if not p.get("c") or bad_clients:
            errors.append(f"合集客户端字段异常: {p.get('name')} {bad_clients}")
            break

    with open(os.path.join(BASE, "index.html"), encoding="utf-8") as fh:
        page = fh.read()
    for placeholder in ("__DATA__", "__PACKS__", "__CONFIG__", "__TOTAL__", "__DATE__",
                        "%NW%", "%NF%", "%NQ%", "%DATE%"):
        if placeholder in page:
            errors.append(f"index.html 仍有未替换的占位符: {placeholder}")
    if "const DATA = " not in page or "const PACKS = " not in page or "const CONFIG = " not in page:
        errors.append("index.html 未注入数据")
    else:
        data = extract_const(page, "DATA")
        embedded_packs = extract_const(page, "PACKS")
        embed_config = extract_const(page, "CONFIG")
        if data is None or embedded_packs is None or embed_config is None:
            errors.append("index.html 内嵌数据无法解析")
        else:
            if data.get("meta", {}).get("count") != len(wool) or data.get("meta", {}).get("countFk") != len(fk):
                errors.append("index.html meta 计数与 JSON 不一致")
            if len(data.get("rows", [])) != len(wool) + len(fk):
                errors.append("index.html 行数与 JSON 不一致")
            if embedded_packs != packs:
                errors.append("index.html packs 与 packs.json 不一致")
            if embed_config.get("targets") != TARGETS:
                errors.append("index.html CONFIG.targets 异常")
            # 页面内嵌行必须保留每个客户端的真实路径（个别行 Loon/QuanX 文件名不一致）
            by_id = {r["id"]: r for r in wool}
            for row in data.get("rows", []):
                if row.get("src") != "w":
                    continue
                src_row = by_id.get(row.get("id"))
                if not src_row:
                    continue
                fixes = url_fix.get(str(src_row.get("id")), {})
                for field, client in CLIENT_FIELDS:
                    rel = (row.get("paths") or {}).get(client) or (
                        DIR[client] + row.get("part", "") + "/" + row.get("file", "") + EXT[client])
                    actual = apply_url_fix((src_row.get("path") or {}).get(field), fixes, client)
                    if actual and rel != actual:
                        errors.append(f"index.html 行路径缺失: {row.get('name')} {field}")
                        break
    total = len(wool) + len(fk)
    if 'content="%s 条代理规则模块' % format(total, ",") not in page:
        errors.append("页面 og 描述条数未同步")

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"OK: wool {len(wool)} / ikeLee {len(fk)} / packs {len(packs)} / 链接修正 {len(url_fix)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
