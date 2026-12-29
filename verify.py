#!/usr/bin/env python3
"""校验解析与构建结果，防止上游格式变动导致空数据或坏链接上线。"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
from collections import Counter

from classify import (SOURCE_LABELS, TYPE_ORDER, fk_type, qx_type, surge_type, wool_type,
                      xingjiu_type)
from common import (CLIENT_FIELDS, DIR, EXT, LABEL, MIN_COUNTS, QX_CATS, REPO_HEY, REPO_QX,
                    REPO_W, SON_RAW, SURGE_SITES, TARGETS, VERIFY_SITE_MIN_COUNT,
                    apply_url_fix, fk_raw_url, load_url_fix, qx_install_url, wool_rel_path)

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
    """用 JSONDecoder 从页面提取 const NAME = <json>; 或 const NAME = JSON.parse("<json>");。

    不依赖换行/压缩格式；两种注入形态都支持（DATA 走 JSON.parse，小对象可直接字面量）。
    """
    marker = "const %s = " % name
    start = page.find(marker)
    if start < 0:
        return None
    start += len(marker)
    decoder = json.JSONDecoder()
    wrapped = page.startswith("JSON.parse(", start)
    if wrapped:
        start += len("JSON.parse(")
    try:
        obj, end = decoder.raw_decode(page, start)
    except json.JSONDecodeError:
        return None
    pos = end
    while pos < len(page) and page[pos] in " \t\r\n":
        pos += 1
    if wrapped:
        if not isinstance(obj, str) or pos >= len(page) or page[pos] != ")":
            return None
        pos += 1
        while pos < len(page) and page[pos] in " \t\r\n":
            pos += 1
        try:
            obj = json.loads(obj)
        except json.JSONDecodeError:
            return None
    if pos >= len(page) or page[pos] != ";":
        return None
    return obj


def main():
    wool = load("rules.json")
    fk = load("rules-fk.json")
    packs = load("packs.json")
    qx = load("rules-qx.json")
    surge = load("rules-surge.json")
    xing = load("rules-xingjiu.json")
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

    for label, actual, key in (("wool", len(wool), "wool"), ("ikeLee", len(fk), "fk"),
                               ("QX 规则库", len(qx), "qx"), ("XinG9", len(xing), "xingjiu"),
                               ("合集", len(packs), "packs")):
        if actual < MIN_COUNTS[key]:
            errors.append(f"{label} 条数异常: {actual} < {MIN_COUNTS[key]}")
    surge_counts = Counter(r.get("site") for r in surge)
    for site in SURGE_SITES:
        if surge_counts.get(site["label"], 0) < VERIFY_SITE_MIN_COUNT:
            errors.append(f"Surge 来源 {site['label']} 条数异常: {surge_counts.get(site['label'], 0)}")
    if len(surge) < MIN_COUNTS["surge"]:
        errors.append(f"Surge 模块库条数异常: {len(surge)} < {MIN_COUNTS['surge']}")

    wool_ids = [r.get("id") for r in wool]
    fk_ids = [r.get("id") for r in fk]
    qx_ids = [r.get("id") for r in qx]
    surge_ids = [r.get("id") for r in surge]
    xing_ids = [r.get("id") for r in xing]
    for label, ids in (("wool", wool_ids), ("ikeLee", fk_ids), ("QX", qx_ids), ("Surge", surge_ids), ("XinG9", xing_ids)):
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
        if "path" in r:
            errors.append(f"wool 仍含冗余 path 字段（应由 raw 推导）: {r.get('name')}")
            break
        for field, client in CLIENT_FIELDS:
            item = r.get(field) or {}
            raw = item.get("raw", "")
            if "install" in item:
                errors.append(f"wool {field} 仍含冗余 install 字段（应由安装链规范推导）: {r.get('name')}")
                break
            if not raw:
                continue
            if not valid_url(raw):
                errors.append(f"wool raw 非法: {r.get('name')} {field} {raw[:80]}")
                break
            if not raw.startswith(REPO_W) or not wool_rel_path(raw):
                errors.append(f"wool raw 路径异常: {r.get('name')} {field} {raw[:80]}")
                break
            path = wool_rel_path(raw)
            if len(path.split("/")) < 2:
                errors.append(f"wool raw 缺少分区/文件名: {r.get('name')} {field} {raw[:80]}")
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
        if "install" in r:
            errors.append(f"ikeLee 仍含冗余 install 字段（应由安装链规范推导）: {r.get('name')}")
            break

    for r in qx:
        if not r.get("id") or not r.get("slug") or not r.get("name") or not r.get("file") or not r.get("stem"):
            errors.append(f"QX 记录不完整: {r.get('name') or r.get('id')}")
            break
        if r.get("cat") not in QX_CATS or r.get("section") != QX_CATS.get(r.get("cat")):
            errors.append(f"QX 分类异常: {r.get('name')} {r.get('cat')}")
            break
        if r.get("kind") not in ("snippet", "script"):
            errors.append(f"QX kind 异常: {r.get('name')} {r.get('kind')}")
            break
        if any(k in r for k in ("version", "ruleCount", "hostCount")):
            errors.append(f"QX 仍含未消费字段（version/ruleCount/hostCount）: {r.get('name')}")
            break
        if not r.get("tag"):
            errors.append(f"QX 记录缺少 tag: {r.get('name')}")
            break
        raw = r.get("raw", "")
        if raw:
            raw_path = urllib.parse.urlsplit(raw).path
            if not valid_url(raw) or not raw.startswith(REPO_QX) or not raw_path.endswith(".snippet"):
                errors.append(f"QX raw 非法: {r.get('name')} {raw[:100]}")
                break
            stem = raw_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            if r.get("stem") != stem:
                errors.append(f"QX stem 与 raw 不一致: {r.get('name')} {r.get('stem')} != {stem}")
                break
            if r.get("install") != qx_install_url(raw, r["tag"]):
                errors.append(f"QX install 与规范不一致: {r.get('name')}")
                break
        else:
            if r.get("install"):
                errors.append(f"QX 无 raw 却有 install: {r.get('name')}")
                break
            if "https://" not in (r.get("taskLine") or ""):
                errors.append(f"QX 既无 raw 也无 taskLine: {r.get('name')}")
                break
        if r.get("taskLine") and "https://" not in r["taskLine"]:
            errors.append(f"QX taskLine 缺少脚本链接: {r.get('name')}")
            break

    for r in surge:
        if not r.get("id") or not r.get("name") or not r.get("file") or not r.get("raw"):
            errors.append(f"Surge 记录不完整: {r.get('name') or r.get('id')}")
            break
        site = r.get("site")
        if site not in {s["label"] for s in SURGE_SITES}:
            errors.append(f"Surge site 非法: {r.get('name')} {site}")
            break
        raw = r["raw"]
        if not valid_url(raw):
            errors.append(f"Surge raw 非法: {r.get('name')} {raw[:100]}")
            break
        if site == "Son":
            if not raw.startswith(SON_RAW) or not raw.endswith(".sgmodule"):
                errors.append(f"Son raw 异常: {r.get('name')} {raw[:100]}")
                break
        elif site == "QingRex":
            if not raw.startswith("https://raw.githubusercontent.com/QingRex/LoonKissSurge/") or not urllib.parse.urlsplit(raw).path.endswith(".sgmodule"):
                errors.append(f"QingRex raw 异常: {r.get('name')} {raw[:100]}")
                break
        elif site == "yfamily":
            ext = urllib.parse.urlsplit(raw).path.rsplit(".", 1)[-1]
            if not raw.startswith("https://yfamilys.com/") or ext not in ("module", "sgmodule"):
                errors.append(f"yfamily raw 异常: {r.get('name')} {raw[:100]}")
                break
        elif site == "Hey-sayiwanna":
            if not raw.startswith(REPO_HEY) or not raw.endswith(".sgmodule"):
                errors.append(f"Hey raw 异常: {r.get('name')} {raw[:100]}")
                break

    x_ext = {"loon": "plugin", "surge": "sgmodule", "qx": "snippet"}
    for r in xing:
        if not (r.get("id") and r.get("slug") and r.get("name") and r.get("stem")
                and r.get("category") and r.get("author") and r.get("updated")):
            errors.append(f"XinG9 记录不完整: {r.get('name') or r.get('id')}")
            break
        if not re.fullmatch(r"X\d+", str(r["id"])):
            errors.append(f"XinG9 id 非法: {r.get('id')}")
            break
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["updated"]):
            errors.append(f"XinG9 updated 非法: {r.get('name')} {r['updated']!r}")
            break
        urls = r.get("urls")
        if not isinstance(urls, dict) or not urls or any(c not in x_ext for c in urls):
            errors.append(f"XinG9 urls 非法: {r.get('name')} {urls!r}")
            break
        bad = False
        for c, raw in urls.items():
            if not valid_url(raw) or not raw.startswith("https://raw.githubusercontent.com/xingjiu29/"):
                errors.append(f"XinG9 raw 异常: {r.get('name')} {c} {str(raw)[:100]}")
                bad = True
                break
            name = urllib.parse.unquote(urllib.parse.urlsplit(raw).path.rsplit("/", 1)[-1])
            if name != f"{r['stem']}.{x_ext[c]}":
                errors.append(f"XinG9 文件名与 stem 不一致: {r.get('name')} {c} {name}")
                bad = True
                break
        if bad:
            break
        if r.get("list"):
            raw = r["list"]
            name = urllib.parse.unquote(urllib.parse.urlsplit(raw).path.rsplit("/", 1)[-1])
            if (not valid_url(raw) or not raw.startswith("https://raw.githubusercontent.com/xingjiu29/")
                    or not name.endswith(".list")):
                errors.append(f"XinG9 list 异常: {r.get('name')} {str(raw)[:100]}")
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
                        "%NW%", "%NF%", "%NQ%", "%NQEX%", "%DATE%", "%NQX%", "%QAD%", "%QVIP%",
                        "%QSIGN%", "%QTOOL%", "%NQRAW%", "%NS%", "%NQR%", "%NSON%", "%NYF%", "%NHEY%",
                        "%NX%", "%NXLOON%", "%NXSG%", "%NXQX%", "%NXLOONONLY%"):
        if placeholder in page:
            errors.append(f"index.html 仍有未替换的占位符: {placeholder}")
    dup_summary = None
    if "const DATA = " not in page or "const PACKS = " not in page or "const CONFIG = " not in page:
        errors.append("index.html 未注入数据")
    else:
        data = extract_const(page, "DATA")
        embedded_packs = extract_const(page, "PACKS")
        embed_config = extract_const(page, "CONFIG")
        if data is None or embedded_packs is None or embed_config is None:
            errors.append("index.html 内嵌数据无法解析")
        else:
            meta = data.get("meta", {})
            if (meta.get("count") != len(wool) or meta.get("countFk") != len(fk)
                    or meta.get("countQx") != len(qx) or meta.get("countSurge") != len(surge)
                    or meta.get("countXin") != len(xing)):
                errors.append("index.html meta 计数与 JSON 不一致")
            if meta.get("total") != len(wool) + len(fk) + len(qx) + len(surge) + len(xing):
                errors.append("index.html meta.total 与 JSON 不一致")
            if len(data.get("rows", [])) != len(wool) + len(fk) + len(qx) + len(surge) + len(xing):
                errors.append("index.html 行数与 JSON 不一致")
            if embedded_packs != packs:
                errors.append("index.html packs 与 packs.json 不一致")
            if embed_config.get("targets") != TARGETS:
                errors.append("index.html CONFIG.targets 异常")
            page_rows = data.get("rows", [])
            # 统一类型：所有行都有合法 type / source；rows 按 TYPE_ORDER 排列
            type_rank = {name: i for i, name in enumerate(TYPE_ORDER)}
            bad_types = [row.get("id") for row in page_rows if row.get("type") not in type_rank]
            if bad_types:
                errors.append(f"index.html 存在未知模块类型: {bad_types[:5]}")
            bad_sources = [row.get("id") for row in page_rows if not row.get("source")]
            if bad_sources:
                errors.append(f"index.html 存在缺少来源标注的行: {bad_sources[:5]}")
            ranks = [type_rank.get(row.get("type"), 999) for row in page_rows]
            if ranks != sorted(ranks):
                errors.append("index.html rows 未按统一类型顺序排列")
            want_types = [name for name in TYPE_ORDER
                          if any(row.get("type") == name for row in page_rows)]
            if data.get("types") != want_types:
                errors.append("index.html types 与 rows 类型不一致或顺序异常")
            # 页面内嵌行必须保留每个客户端的真实路径（个别行 Loon/QuanX 文件名不一致）
            dead = [row.get("id") for row in page_rows
                    if any(k in row for k in ("badge", "version", "kind", "update"))]
            if dead:
                errors.append(f"index.html rows 仍含模板未引用的死字段: {dead[:5]}")
            # 同应用提示分组独立重算：dup = [组内总数, 来源数, 类型数]；唯一名称不得带 dup
            groups = {}
            for row in page_rows:
                key = " ".join(str(row.get("name") or "").split()).lower()
                groups.setdefault(key, []).append(row)
            dup_bad = 0
            for row in page_rows:
                key = " ".join(str(row.get("name") or "").split()).lower()
                group = groups[key]
                want_dup = ([len(group), len({r.get("src") for r in group}),
                             len({r.get("type") for r in group})] if len(group) > 1 else None)
                if want_dup is None:
                    if "dup" in row:
                        errors.append(f"index.html 唯一名称行不应带 dup: {row.get('name')}")
                        dup_bad += 1
                elif row.get("dup") != want_dup:
                    errors.append(f"index.html 同应用分组 dup 字段不一致: {row.get('name')}")
                    dup_bad += 1
                if dup_bad >= 5:
                    break
            multi = [g for g in groups.values() if len(g) > 1]
            cross = [g for g in multi if len({r.get("src") for r in g}) > 1]
            conflict = [g for g in multi if len({r.get("type") for r in g}) > 1]
            dup_summary = (len(multi), len(cross), len(conflict))
            by_id = {r["id"]: r for r in wool}
            for row in data.get("rows", []):
                if row.get("src") != "w":
                    continue
                src_row = by_id.get(row.get("id"))
                if not src_row:
                    continue
                if row.get("type") != wool_type(src_row) or row.get("source") != SOURCE_LABELS["w"]:
                    errors.append(f"index.html wool 类型/来源标注异常: {row.get('name')}")
                    break
                fixes = url_fix.get(str(src_row.get("id")), {})
                for field, client in CLIENT_FIELDS:
                    rel = (row.get("paths") or {}).get(client) or (
                        DIR[client] + row.get("part", "") + "/" + row.get("file", "") + EXT[client])
                    actual = apply_url_fix(wool_rel_path(src_row[field]["raw"]), fixes, client)
                    if actual and actual != rel:
                        errors.append(f"index.html 行路径缺失: {row.get('name')} {field}")
                        break
            fk_by_id = {r["id"]: r for r in fk}
            page_fk = {row.get("id"): row for row in page_rows if row.get("src") == "f"}
            if len(page_fk) != len(fk):
                errors.append("index.html ikeLee 行数与 rules-fk.json 不一致")
            else:
                for fid, src_row in fk_by_id.items():
                    row = page_fk.get(fid)
                    if not row:
                        errors.append(f"index.html 缺少 ikeLee 行: {fid}")
                        break
                    if (row.get("name") != src_row["name"] or row.get("note", "") != src_row.get("note", "")
                            or row.get("type") != fk_type(src_row)
                            or row.get("source") != SOURCE_LABELS["f"]):
                        errors.append(f"index.html ikeLee 行内容不一致: {fid}")
                        break
            qx_by_id = {r["id"]: r for r in qx}
            page_qx = {row.get("id"): row for row in page_rows if row.get("src") == "q"}
            if len(page_qx) != len(qx):
                errors.append("index.html QX 行数与 rules-qx.json 不一致")
            else:
                for rid, src_row in qx_by_id.items():
                    row = page_qx.get(rid)
                    if not row:
                        errors.append(f"index.html 缺少 QX 行: {rid}")
                        break
                    expect_avail = ["qx"] if src_row["raw"] else []
                    if (row.get("name") != src_row["name"] or row.get("part") != src_row["section"]
                            or row.get("file") != src_row["stem"] or row.get("raw", "") != src_row["raw"]
                            or row.get("avail") != expect_avail or row.get("tag") != src_row["tag"]
                            or row.get("task", "") != src_row.get("taskLine", "")
                            or row.get("type") != qx_type(src_row)
                            or row.get("source") != SOURCE_LABELS["q"]):
                        errors.append(f"index.html QX 行内容不一致: {rid}")
                        break
            surge_by_id = {r["id"]: r for r in surge}
            page_surge = {row.get("id"): row for row in page_rows if row.get("src") == "s"}
            if len(page_surge) != len(surge):
                errors.append("index.html Surge 行数与 rules-surge.json 不一致")
            else:
                for sid, src_row in surge_by_id.items():
                    row = page_surge.get(sid)
                    if not row:
                        errors.append(f"index.html 缺少 Surge 行: {sid}")
                        break
                    expect = {
                        "id": src_row["id"], "name": src_row["name"], "part": src_row["site"],
                        "file": src_row["file"], "avail": ["surge", "egern"], "src": "s",
                        "note": src_row.get("desc", ""), "category": src_row.get("category", ""),
                        "raw": src_row["raw"], "type": surge_type(src_row), "source": src_row["site"],
                    }
                    for key in ("author", "slug", "updated"):
                        if src_row.get(key):
                            expect[key] = src_row[key]
                    if any(row.get(k) != v for k, v in expect.items()):
                        errors.append(f"index.html Surge 行内容不一致: {sid}")
                        break
            xing_by_id = {r["id"]: r for r in xing}
            page_x = {row.get("id"): row for row in page_rows if row.get("src") == "x"}
            if len(page_x) != len(xing):
                errors.append("index.html XinG9 行数与 rules-xingjiu.json 不一致")
            else:
                for xid, src_row in xing_by_id.items():
                    row = page_x.get(xid)
                    if not row:
                        errors.append(f"index.html 缺少 XinG9 行: {xid}")
                        break
                    expect = {
                        "id": src_row["id"], "name": src_row["name"], "part": src_row["category"],
                        "file": src_row["stem"],
                        "avail": [c for c in ("loon", "surge", "qx") if c in src_row["urls"]],
                        "src": "x", "note": src_row.get("desc", ""), "slug": src_row["slug"],
                        "author": src_row.get("author", ""), "updated": src_row.get("updated", ""),
                        "category": src_row.get("category", ""), "urls": src_row["urls"],
                        "type": xingjiu_type(src_row), "source": SOURCE_LABELS["x"],
                    }
                    if src_row.get("list"):
                        expect["list"] = src_row["list"]
                    if any(row.get(k) != v for k, v in expect.items()):
                        errors.append(f"index.html XinG9 行内容不一致: {xid}")
                        break
    total = len(wool) + len(fk) + len(qx) + len(surge) + len(xing)
    if 'content="%s 条代理规则模块' % format(total, ",") not in page:
        errors.append("页面 og 描述条数未同步")

    readme_path = os.path.join(BASE, "README.md")
    if not os.path.exists(readme_path):
        errors.append("缺少 README.md")
    else:
        readme = open(readme_path, encoding="utf-8").read()
        m = re.search(r"<!-- AUTO:STATS:START -->(.*?)<!-- AUTO:STATS:END -->", readme, re.S)
        if not m:
            errors.append("README.md 缺少 AUTO:STATS 标记")
        else:
            block = m.group(1)
            if f"合计 {total} 条" not in block:
                errors.append(f"README 合计条数未同步为 {total}")
            if f"另有 {len(packs)} 项整包" not in block:
                errors.append(f"README 整包条数未同步为 {len(packs)}")
            expected_rows = [
                ("fmz200/wool_scripts", len(wool)),
                ("fkingikelee/fkikelee", len(fk)),
                ("ZenmoFeiShi/Qx", len(qx)),
                ("github.com/QingRex/LoonKissSurge", surge_counts.get("QingRex", 0)),
                ("son.zhiaon.top", surge_counts.get("Son", 0)),
                ("yfamilys.com/surge", surge_counts.get("yfamily", 0)),
                ("Hey-sayiwanna/Surge-Modules", surge_counts.get("Hey-sayiwanna", 0)),
                ("XinG9", len(xing)),
            ]
            for key, count in expected_rows:
                if not re.search(r"\[[^\]]*\]\([^)]*%s[^)]*\)[^\n]*\| %d \|" % (re.escape(key), count), block):
                    errors.append(f"README 来源条数未同步: {key} != {count}")

    # 与当前 template.html / help.html / 数据源重建结果逐字节对比，捕获模板或 help 改了但未重建的陈旧产物。
    proc = subprocess.run([sys.executable, os.path.join(BASE, "build.py"), "--check"],
                          capture_output=True, text=True, cwd=BASE)
    if proc.returncode != 0:
        detail = " / ".join((proc.stderr or proc.stdout).strip().splitlines()[:3])
        errors.append("index.html / packs.json / README.md 与当前模板、help.html 或数据不一致: " + detail)

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    if dup_summary is not None:
        print("同应用分组（仅提示，不合并）: 多行 %d 组 / 跨来源 %d 组 / 跨类型 %d 组" % dup_summary)
    print(f"OK: wool {len(wool)} / ikeLee {len(fk)} / QX {len(qx)} / Surge {len(surge)} / XinG9 {len(xing)} / packs {len(packs)} / 链接修正 {len(url_fix)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
