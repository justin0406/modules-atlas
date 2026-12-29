#!/usr/bin/env python3
"""由 rules-*.json + template.html + help.html + packs_data.py 生成单文件快查页 index.html。

render() 是纯函数：读取输入、校验占位符、返回三份产物文本，不写盘；
main() 负责 --check 比对或原子写盘。
"""
import html
import json
import os
import re
import sys
from collections import Counter

from classify import (SOURCE_LABELS, TYPE_ORDER, fk_type, qx_type, surge_type, wool_type,
                      xingjiu_type)
from common import (CLIENT_FIELDS, DIR, EXT, apply_url_fix, json_for_html, json_for_parse,
                    js_config, load_url_fix, wool_rel_path)
from packs_data import build_packs

BASE = os.path.dirname(os.path.abspath(__file__))

# 模板占位符：值 None 表示至少出现 1 次；数字表示必须恰好出现该次数（注入点只允许 1 个）。
TEMPLATE_PLACEHOLDERS = {
    "__TOTAL__": None,
    "__DATE__": None,
    "__DATA__": 1,
    "__PACKS__": 1,
    "__CONFIG__": 1,
}
TEMPLATE_TOKEN_RE = re.compile(r"__[A-Z]+__")
HELP_TOKEN_RE = re.compile(r"%([A-Z]+)%")


def data_date(xing_rows, surge_rows):
    """数据日期：取数据源里最新的 updated 日期，而非运行当天。

    这样同一份数据无论哪天重建，index.html / README.md 字节完全一致；
    上游无内容变化时 CI 不会产生空提交。
    """
    dates = [r.get("updated") for r in xing_rows] + [r.get("updated") for r in surge_rows]
    dates = [d for d in dates if isinstance(d, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)]
    if not dates:
        raise SystemExit("数据源缺少 updated 日期，无法确定 DATE")
    return max(dates)


def load_sources(base=BASE):
    """读取 5 份规则 JSON 与文件名修正表。"""
    def _load(name):
        with open(os.path.join(base, name), encoding="utf-8") as fh:
            return json.load(fh)

    return {
        "wool": _load("rules.json"),
        "fk": _load("rules-fk.json"),
        "qx": _load("rules-qx.json"),
        "surge": _load("rules-surge.json"),
        "xing": _load("rules-xingjiu.json"),
        "url_fix": load_url_fix(base),
    }


def name_key(name):
    """同应用归并键：折叠空白 + 转小写（仅用于同名提示分组，不用于合并/删除）。"""
    return " ".join(str(name or "").split()).lower()


def compute_dups(rows):
    """按规范化名称分组，给组内每行写入 dup: [组内总数, 来源数, 类型数]（唯一名称不写）。

    只做页面提示（同应用多条 / 跨类型），不合并、不删除任何行。
    """
    groups = {}
    for rec in rows:
        groups.setdefault(name_key(rec["name"]), []).append(rec)
    for group in groups.values():
        if len(group) < 2:
            continue
        info = [len(group), len({r["src"] for r in group}), len({r["type"] for r in group})]
        for rec in group:
            rec["dup"] = list(info)
    return rows


def build_rows(wool_rows, fk_rows, qx_rows, surge_rows, xing_rows, url_fix):
    """五源统一投影为页面 rows，并按 TYPE_ORDER 稳定排序；返回 (rows, used_types)。"""
    out = []
    for r in wool_rows:
        stem = r["file"].rsplit(".", 1)[0]
        avail = [client for field, client in CLIENT_FIELDS if r[field]["raw"]]
        rec = {
            "id": r["id"],
            "name": r["name"],
            "part": r.get("part", ""),
            "file": stem,
            "avail": avail,
            "src": "w",
            "source": SOURCE_LABELS["w"],
            "type": wool_type(r),
            "note": "",
        }
        paths = {}
        fixes = url_fix.get(str(r["id"]), {})
        for field, client in CLIENT_FIELDS:
            raw = r[field]["raw"]
            if not raw:
                continue
            actual = apply_url_fix(wool_rel_path(raw), fixes, client)
            expected = DIR[client] + r.get("part", "") + "/" + stem + EXT[client]
            if actual and actual != expected:
                paths[client] = actual
        if paths:
            rec["paths"] = paths
        out.append(rec)
    for r in xing_rows:
        urls = r["urls"]
        rec = {
            "id": r["id"],
            "name": r["name"],
            "part": r["category"],
            "file": r["stem"],
            "avail": [c for c in ("loon", "surge", "qx") if c in urls],
            "src": "x",
            "source": SOURCE_LABELS["x"],
            "type": xingjiu_type(r),
            "note": r.get("desc", ""),
            "slug": r["slug"],
            "author": r.get("author", ""),
            "updated": r.get("updated", ""),
            "category": r.get("category", ""),
            "urls": urls,
        }
        if r.get("list"):
            rec["list"] = r["list"]
        out.append(rec)
    for r in fk_rows:
        out.append({
            "id": r["id"],
            "name": r["name"],
            "part": r["section"],
            "file": r["file"].rsplit(".", 1)[0],
            "avail": ["loon"],
            "src": "f",
            "source": SOURCE_LABELS["f"],
            "type": fk_type(r),
            "note": r["note"],
        })
    for r in qx_rows:
        rec = {
            "id": r["id"],
            "name": r["name"],
            "part": r["section"],
            "file": r["stem"],
            "avail": ["qx"] if r["raw"] else [],
            "src": "q",
            "source": SOURCE_LABELS["q"],
            "type": qx_type(r),
            "note": r["desc"],
            "slug": r["slug"],
            "fileName": r["file"],
            "tag": r["tag"],
            "raw": r["raw"],
        }
        if r.get("schedule") and r["schedule"] not in r.get("desc", ""):
            rec["schedule"] = r["schedule"]
        if r.get("taskLine"):
            rec["task"] = r["taskLine"]
        out.append(rec)
    for r in surge_rows:
        rec = {
            "id": r["id"],
            "name": r["name"],
            "part": r["site"],
            "file": r["file"],
            "avail": ["surge", "egern"],
            "src": "s",
            "source": r["site"],
            "type": surge_type(r),
            "note": r.get("desc", ""),
            "category": r.get("category", ""),
            "raw": r["raw"],
        }
        for key in ("author", "slug", "updated"):
            if r.get(key):
                rec[key] = r[key]
        out.append(rec)

    # 页面只按模块类型区分：rows 按统一类型顺序排列，同类型内保留各来源原有顺序。
    type_rank = {name: i for i, name in enumerate(TYPE_ORDER)}
    out.sort(key=lambda rec: type_rank[rec["type"]])
    compute_dups(out)
    used_types = [name for name in TYPE_ORDER if any(rec["type"] == name for rec in out)]
    return out, used_types


def help_stats(wool_rows, fk_rows, qx_rows, surge_rows, xing_rows, date):
    """help.html 占位符键 → 值（单点映射表）。"""
    # 「仅 QuanX」= 有 QuanX raw 且没有 Loon / Surge / Egern raw；示例名单从同一集合动态取。
    qx_only_names = [r["name"] for r in wool_rows
                     if r["QuanX"]["raw"] and not any(r[f]["raw"] for f in ("Loon", "Surge", "Egern"))]
    return {
        "DATE": date,
        "NW": str(len(wool_rows)),
        "NF": str(len(fk_rows)),
        "NQ": str(len(qx_only_names)),
        "NQEX": "、".join(qx_only_names[:6]),
        "NQX": str(len(qx_rows)),
        "QAD": str(sum(1 for r in qx_rows if r["cat"] == "ad")),
        "QVIP": str(sum(1 for r in qx_rows if r["cat"] == "vip")),
        "QSIGN": str(sum(1 for r in qx_rows if r["cat"] == "sign")),
        "QTOOL": str(sum(1 for r in qx_rows if r["cat"] == "tool")),
        "NQRAW": str(sum(1 for r in qx_rows if r["raw"])),
        "NS": str(len(surge_rows)),
        "NQR": str(sum(1 for r in surge_rows if r["site"] == "QingRex")),
        "NSON": str(sum(1 for r in surge_rows if r["site"] == "Son")),
        "NYF": str(sum(1 for r in surge_rows if r["site"] == "yfamily")),
        "NHEY": str(sum(1 for r in surge_rows if r["site"] == "Hey-sayiwanna")),
        "NX": str(len(xing_rows)),
        "NXLOON": str(sum(1 for r in xing_rows if "loon" in r["urls"])),
        "NXSG": str(sum(1 for r in xing_rows if "surge" in r["urls"])),
        "NXQX": str(sum(1 for r in xing_rows if "qx" in r["urls"])),
        "NXLOONONLY": str(sum(1 for r in xing_rows if list(r["urls"]) == ["loon"])),
    }


def render_help(help_template, stats):
    """校验并一次替换 help.html 中的 %KEY% 占位符，再给 h2 注入 id 并生成目录。"""
    tokens = set(HELP_TOKEN_RE.findall(help_template))
    unknown = sorted(k for k in tokens if k not in stats)
    if unknown:
        raise SystemExit("help.html 存在未定义占位符: " + ", ".join("%%%s%%" % k for k in unknown))
    missing = [k for k in stats if ("%%%s%%" % k) not in help_template]
    if missing:
        raise SystemExit("help.html 占位符 %%%s%% 未命中（期望至少出现 1 次）" % missing[0])
    help_html = HELP_TOKEN_RE.sub(lambda m: stats[m.group(1)], help_template)

    toc = []

    def _h2(m):
        text = html.escape(re.sub(r"<[^>]+>", "", m.group(1)).strip())
        sid = "sec-%d" % (len(toc) + 1)
        toc.append((sid, text))
        return '<h2 id="%s">%s</h2>' % (sid, m.group(1))

    help_html = re.sub(r"<h2>(.*?)</h2>", _h2, help_html, flags=re.S)
    return (
        '<div class="article-layout">'
        '<nav class="toc" aria-label="本页目录"><p class="toc-title">目录</p><ol>' +
        "".join('<li><a href="#%s">%s</a></li>' % (sid, text) for sid, text in toc) +
        '</ol></nav>' + help_html + '</div>'
    )


def render_template(template, values):
    """按占位符映射表单次替换模板；未知占位符或次数不符立即报错（不产生半成品）。"""
    counts = Counter(TEMPLATE_TOKEN_RE.findall(template))
    unknown = sorted(token for token in counts if token not in values)
    if unknown:
        raise SystemExit("template.html 存在未定义占位符: " + ", ".join(unknown))
    for token, want in TEMPLATE_PLACEHOLDERS.items():
        hits = counts.get(token, 0)
        ok = hits >= 1 if want is None else hits == want
        if not ok:
            raise SystemExit("template.html 占位符 %s 出现 %d 次（注入点应为 1 次）" % (token, hits))
    return TEMPLATE_TOKEN_RE.sub(lambda m: values[m.group(0)], template)


def readme_stats(wool_rows, fk_rows, qx_rows, surge_rows, xing_rows, packs):
    """README 顶部的来源统计，条数随同步自动更新。"""
    qx_raw = sum(1 for r in qx_rows if r["raw"])
    qx_task = len(qx_rows) - qx_raw
    qx_note = "QuanX（%d 条 `.snippet` 重写规则 + %d 条纯定时任务）" % (qx_raw, qx_task)
    site_counts = {}
    for r in surge_rows:
        site_counts[r["site"]] = site_counts.get(r["site"], 0) + 1
    readme_total = len(wool_rows) + len(fk_rows) + len(qx_rows) + len(surge_rows) + len(xing_rows)
    x_sg = sum(1 for r in xing_rows if "surge" in r["urls"])
    x_qx = sum(1 for r in xing_rows if "qx" in r["urls"])
    x_note = "Loon / Surge / QuanX（Loon %d、Surge %d、QuanX %d）" % (len(xing_rows), x_sg, x_qx)
    return "\n".join([
        "| 来源 | 条数 | 支持的客户端 |",
        "|---|---:|---|",
        "| [fmz200/wool_scripts](https://github.com/fmz200/wool_scripts) | %d | Loon / QuanX / Surge / Egern |" % len(wool_rows),
        "| [fkingikelee/fkikelee](https://github.com/fkingikelee/fkikelee) | %d | Loon |" % len(fk_rows),
        "| [ZenmoFeiShi/Qx](https://github.com/ZenmoFeiShi/Qx) | %d | %s |" % (len(qx_rows), qx_note),
        "| [QingRex/LoonKissSurge](https://github.com/QingRex/LoonKissSurge) | %d | Surge / Egern（主库 / Beta / 官方） |" % site_counts.get("QingRex", 0),
        "| [Son](https://son.zhiaon.top)（Surge Modules 索引） | %d | Surge / Egern（广告拦截、网络工具、脚本增强等） |" % site_counts.get("Son", 0),
        "| [yfamily](https://yfamilys.com/surge) | %d | Surge / Egern（模块与面板） |" % site_counts.get("yfamily", 0),
        "| [Hey-sayiwanna/Surge-Modules](https://github.com/Hey-sayiwanna/Surge-Modules) | %d | Surge / Egern（去广告） |" % site_counts.get("Hey-sayiwanna", 0),
        "| [XinG9](https://xingjiu29.github.io/XinG9/)（杏九の仓库） | %d | %s |" % (len(xing_rows), x_note),
        "",
        "合计 %d 条，另有 %d 项整包 / 依赖（去广告合集、Cookie、BoxJS、Script-Hub 等）。" % (readme_total, len(packs)),
    ])


def render_readme(readme, stats_block):
    """把统计块写回 README.md 的 AUTO:STATS 标记之间；标记缺失或缺项即报错。"""
    new_readme, hits = re.subn(
        r"<!-- AUTO:STATS:START -->.*?<!-- AUTO:STATS:END -->",
        lambda _m: "<!-- AUTO:STATS:START -->\n" + stats_block + "\n<!-- AUTO:STATS:END -->",
        readme, count=1, flags=re.S)
    if hits != 1:
        raise SystemExit("README.md 缺少 <!-- AUTO:STATS:START --> / <!-- AUTO:STATS:END --> 标记")
    return new_readme


def render(base=BASE):
    """纯函数：读取输入并返回三份产物文本与统计，不写盘。"""
    src = load_sources(base)
    wool_rows, fk_rows, qx_rows = src["wool"], src["fk"], src["qx"]
    surge_rows, xing_rows, url_fix = src["surge"], src["xing"], src["url_fix"]
    date = data_date(xing_rows, surge_rows)
    rows, used_types = build_rows(wool_rows, fk_rows, qx_rows, surge_rows, xing_rows, url_fix)
    packs = build_packs()

    with open(os.path.join(base, "help.html"), encoding="utf-8") as fh:
        help_template = fh.read()
    help_html = render_help(
        help_template, help_stats(wool_rows, fk_rows, qx_rows, surge_rows, xing_rows, date))

    total = len(wool_rows) + len(fk_rows) + len(qx_rows) + len(surge_rows) + len(xing_rows)
    data = {
        "meta": {
            "count": len(wool_rows),
            "countFk": len(fk_rows),
            "countQx": len(qx_rows),
            "countSurge": len(surge_rows),
            "countXin": len(xing_rows),
            "total": total,
            "date": date,
            "source": "fmz200/wool_scripts + fkingikelee/fkikelee + ZenmoFeiShi/Qx + Surge 模块库 + XinG9（杏九）",
        },
        "types": used_types,
        "rows": rows,
        "help": help_html,
    }

    with open(os.path.join(base, "template.html"), encoding="utf-8") as fh:
        template = fh.read()
    page = render_template(template, {
        "__TOTAL__": format(total, ","),
        "__DATE__": date,
        "__DATA__": json_for_parse(data),
        "__PACKS__": json_for_html(packs),
        "__CONFIG__": json_for_html(js_config()),
    })
    packs_text = json.dumps(packs, ensure_ascii=False, indent=1)

    with open(os.path.join(base, "README.md"), encoding="utf-8") as fh:
        readme = fh.read()
    new_readme = render_readme(
        readme, readme_stats(wool_rows, fk_rows, qx_rows, surge_rows, xing_rows, packs))

    return {
        "page": page,
        "packs_text": packs_text,
        "readme": new_readme,
        "rows": rows,
        "packs": packs,
        "types": used_types,
        "total": total,
        "date": date,
        "counts": {
            "wool": len(wool_rows),
            "fk": len(fk_rows),
            "qx": len(qx_rows),
            "surge": len(surge_rows),
            "xin": len(xing_rows),
        },
    }


def atomic_write(path, data):
    tmp = path + ".tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    rendered = render(BASE)
    outputs = (
        ("index.html", rendered["page"].encode("utf-8")),
        ("packs.json", rendered["packs_text"].encode("utf-8")),
        ("README.md", rendered["readme"].encode("utf-8")),
    )
    if "--check" in argv:
        stale = []
        for name, data_bytes in outputs:
            path = os.path.join(BASE, name)
            if not os.path.exists(path) or open(path, "rb").read() != data_bytes:
                stale.append(name)
        if stale:
            print("构建产物未同步（需重跑 python3 build.py）: " + ", ".join(stale), file=sys.stderr)
            return 1
        print("OK: index.html / packs.json / README.md 与当前模板、help.html 和数据一致")
        return 0
    # render() 已在上方完成全部校验（占位符、README 标记），这里才原子写盘，避免半更新。
    for name, data_bytes in outputs:
        path = os.path.join(BASE, name)
        if os.path.exists(path) and open(path, "rb").read() == data_bytes:
            continue
        atomic_write(path, data_bytes)
    counts = rendered["counts"]
    print("wool", counts["wool"], "fk", counts["fk"], "qx", counts["qx"], "surge", counts["surge"],
          "xin", counts["xin"], "total", rendered["total"], "packs", len(rendered["packs"]),
          "types", dict(Counter(rec["type"] for rec in rendered["rows"])),
          "html KB", round(len(rendered["page"].encode()) / 1024, 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
