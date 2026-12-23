#!/usr/bin/env python3
"""由 rules.json + rules-fk.json + template.html 生成单文件快查页 index.html。"""
import datetime
import html
import json
import os
import re

from common import (CLIENT_FIELDS, DIR, EXT, REPO_F, REPO_W, apply_url_fix, install_url,
                    json_for_html, js_config, load_url_fix)

BASE = os.path.dirname(os.path.abspath(__file__))
CST = datetime.timezone(datetime.timedelta(hours=8))
DATE = datetime.datetime.now(CST).date().isoformat()
SH_MODULES = "https://raw.githubusercontent.com/Script-Hub-Org/Script-Hub/main/modules/"

rows = json.load(open(os.path.join(BASE, "rules.json"), encoding="utf-8"))
fk_rows = json.load(open(os.path.join(BASE, "rules-fk.json"), encoding="utf-8"))
qx_rows = json.load(open(os.path.join(BASE, "rules-qx.json"), encoding="utf-8"))
surge_rows = json.load(open(os.path.join(BASE, "rules-surge.json"), encoding="utf-8"))
xing_rows = json.load(open(os.path.join(BASE, "rules-xingjiu.json"), encoding="utf-8"))
URL_FIX = load_url_fix(BASE)
fk_sections = []
for _r in fk_rows:
    if _r["section"] not in fk_sections:
        fk_sections.append(_r["section"])
qx_sections = []
for _r in qx_rows:
    if _r["section"] not in qx_sections:
        qx_sections.append(_r["section"])
surge_sites = []
for _r in surge_rows:
    if _r["site"] not in surge_sites:
        surge_sites.append(_r["site"])
x_cats = []
for _r in xing_rows:
    if _r["category"] not in x_cats:
        x_cats.append(_r["category"])

parts = []
for r in rows:
    p = r.get("part", "")
    if p not in parts:
        parts.append(p)

out = []
for r in rows:
    stem = r["file"].rsplit(".", 1)[0]
    avail = [client for field, client in CLIENT_FIELDS if r[field]["raw"]]
    rec = {
        "id": r["id"],
        "name": r["name"],
        "part": r.get("part", ""),
        "file": stem,
        "avail": avail,
        "src": "w",
        "note": "",
    }
    paths = {}
    fixes = URL_FIX.get(str(r["id"]), {})
    for field, client in CLIENT_FIELDS:
        if not r[field]["raw"]:
            continue
        actual = apply_url_fix((r.get("path") or {}).get(field, ""), fixes, client)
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
        "note": r["desc"],
        "slug": r["slug"],
        "fileName": r["file"],
        "tag": r["tag"],
        "raw": r["raw"],
        "kind": r["kind"],
        "update": r["update"],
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
        "note": r.get("desc", ""),
        "category": r.get("category", ""),
        "badge": r.get("badge", ""),
        "raw": r["raw"],
    }
    for key in ("author", "slug", "version", "updated"):
        if r.get(key):
            rec[key] = r[key]
    out.append(rec)

# 整包 / 合集：fmz200
w = REPO_W
packs = [
    {"name": "去广告合集（Loon）", "note": "约 538 款 APP / 小程序，整包拦截；与单模块二选一，别重复装。",
     "raw": w + "Loon/plugin/blockAds.plugin",
     "install": install_url(w + "Loon/plugin/blockAds.plugin", "loon", "")},
    {"name": "微博去广告（Loon）", "note": "split 目录里没有微博单模块，用这个；可能有遗漏。",
     "raw": w + "Loon/plugin/weibo.plugin",
     "install": install_url(w + "Loon/plugin/weibo.plugin", "loon", "")},
    {"name": "获取 Cookie & Token（Loon）", "note": "含 fmz200 / NobyDa / chavyleung / Sunert 等脚本，配合 Task 使用。",
     "raw": w + "Loon/plugin/cookies.plugin",
     "install": install_url(w + "Loon/plugin/cookies.plugin", "loon", "")},
    {"name": "Task 订阅（Loon）", "note": "先跑 Cookie 合集拿到凭证，再运行任务。原始为脚本订阅，非插件。",
     "raw": w + "Loon/script/tasks.scripts"},
    {"name": "工具合集（Loon）", "note": "节点测试工具，导入后长按节点使用。",
     "raw": w + "Loon/script/tools.scripts"},
    {"name": "去广告分流（Loon / Surge）", "note": "从 QX 分流去广告转换，规则型拦截，不需要 MITM。",
     "raw": w + "Loon/rule/rejectAd.list"},
    {"name": "AI 分流（Loon / Surge）", "note": "常用 AI 模型域名分流，Loon、Surge、Egern 可直接引用。",
     "raw": w + "Loon/rule/AI.list"},
    {"name": "屏蔽苹果系统更新（Loon / Surge）", "note": "规则型，阻断 OTA 描述文件与更新检查。",
     "raw": w + "Loon/rule/apple_update.list"},
    {"name": "去广告合集（QuanX）", "note": "QX 重写合集，含微博以外的大部分；整包与单条二选一。",
     "raw": w + "QuantumultX/rewrite/rewrite.snippet",
     "install": install_url(w + "QuantumultX/rewrite/rewrite.snippet", "qx", "去广告合集")},
    {"name": "微博去广告（QuanX）", "note": "作者自用配置。",
     "raw": w + "QuantumultX/rewrite/weibo.snippet",
     "install": install_url(w + "QuantumultX/rewrite/weibo.snippet", "qx", "微博去广告")},
    {"name": "获取 Cookie 合集（QuanX）", "note": "NobyDa / chavyleung / Sunert 等。",
     "raw": w + "QuantumultX/rewrite/cookies.snippet",
     "install": install_url(w + "QuantumultX/rewrite/cookies.snippet", "qx", "获取Cookie合集")},
    {"name": "App & 小程序净化（QuanX）", "note": "常见小程序净化，有误杀，慎用。",
     "raw": w + "QuantumultX/rewrite/cleanup.snippet",
     "install": install_url(w + "QuantumultX/rewrite/cleanup.snippet", "qx", "净化合集")},
    {"name": "去广告分流（QuanX）", "note": "filter_remote 引用，不需要 MITM。",
     "raw": w + "QuantumultX/filter/filter.list",
     "install": install_url(w + "QuantumultX/filter/filter.list", "qx", "去广告分流", kind="filter_remote")},
    {"name": "屏蔽苹果更新（QuanX）", "note": "filter_remote 引用，作者标注有效。",
     "raw": w + "QuantumultX/filter/blockAppleUpdate.list",
     "install": install_url(w + "QuantumultX/filter/blockAppleUpdate.list", "qx", "屏蔽苹果更新", kind="filter_remote")},
    {"name": "Task 订阅（QuanX）", "note": "需先获取 cookie / token 再运行。",
     "raw": w + "QuantumultX/tasks/fmz200_tasks.json"},
    {"name": "BoxJS 订阅", "note": "脚本配置面板，配合 Cookie / Task 用。",
     "raw": w + "boxjs/fmz200_boxjs.json"},
    {"name": "图标库 icons-all.json", "note": "APP / 机场 / LPL 等大量图标。",
     "raw": w + "icons/icons-all.json"},
]

# 按文件路径推断适用客户端
for _p in packs:
    _r = _p["raw"]
    if "/Loon/rule/" in _r:
        _p["c"] = ["loon", "surge", "egern"]
    elif "/Loon/" in _r:
        _p["c"] = ["loon"]
    elif "/QuantumultX/" in _r:
        _p["c"] = ["qx"]
    else:
        _p["c"] = ["loon", "surge", "egern", "qx"]

fk_packs = [
    {"name": "HTTPDNS 拦截器（前置依赖）",
     "note": "ikeLee 全部去广告插件的依赖；拦截常见 HTTPDNS，让请求走 Loon 的 DNS 框架。",
     "raw": REPO_F + "lpx/Block_HTTPDNS.lpx"},
    {"name": "广告平台拦截器（前置依赖，置顶）",
     "note": "只处理广告平台，需与其他插件搭配；必须排在插件列表顶部。",
     "raw": REPO_F + "lpx/BlockAdvertisers.lpx"},
    {"name": "BoxJs（ikeLee）", "note": "JavaScript 数据管理器，多数脚本插件的配置面板。",
     "raw": REPO_F + "lpx/BoxJs.lpx"},
    {"name": "Sub-Store（ikeLee）", "note": "高级订阅管理，Loon 版。",
     "raw": REPO_F + "lpx/Sub-Store.lpx"},
    {"name": "节点检测工具（ikeLee）", "note": "节点延迟 / 可用性检测。",
     "raw": REPO_F + "lpx/Node_detection_tool.lpx"},
    {"name": "自动加入 TestFlight（ikeLee）", "note": "定时任务类插件，自动加入 TF 测试。",
     "raw": REPO_F + "lpx/Auto_Join_TF.lpx"},
]
for _p in fk_packs:
    _p["install"] = install_url(_p["raw"], "loon", _p["name"])
    _p["c"] = ["loon"]
    _p["src"] = "f"
packs += fk_packs

sh_packs = [
    {"name": "Script-Hub 转换器（Surge）",
     "note": "转换 Loon 插件 / QuanX 重写到 Surge 模块；本库的「⇄」按钮依赖它。",
     "raw": SH_MODULES + "script-hub.surge.sgmodule", "target": "surge"},
    {"name": "Script-Hub 转换器（Egern）",
     "note": "同上，Egern 版；转换目标同为 Surge 模块格式。",
     "raw": SH_MODULES + "script-hub.surge.sgmodule", "target": "egern"},
    {"name": "Script-Hub 转换器（Loon）",
     "note": "把 Surge 模块 / QuanX 重写转成 Loon 插件。",
     "raw": SH_MODULES + "script-hub.loon.plugin", "target": "loon"},
    {"name": "Script-Hub 转换器（Stash）",
     "note": "转成 Stash 覆写（.stoverride）。",
     "raw": SH_MODULES + "script-hub.stash.stoverride", "target": "stash"},
    {"name": "Script-Hub 转换器（Shadowrocket）",
     "note": "转成 Shadowrocket 模块。",
     "raw": SH_MODULES + "script-hub.rocket.module", "target": "rocket"},
]
for _p in sh_packs:
    _p["install"] = install_url(_p["raw"], _p["target"], _p["name"])
    _p.pop("target", None)
    _p["c"] = ["surge", "egern", "loon", "stash", "rocket"]
    _p["src"] = "sh"
packs += sh_packs

help_html = (open(os.path.join(BASE, "help.html"), encoding="utf-8").read()
             .replace("%DATE%", DATE)
             .replace("%NW%", str(len(rows)))
             .replace("%NF%", str(len(fk_rows)))
             .replace("%NQ%", str(sum(1 for r in rows if not r["Surge"]["raw"])))
             .replace("%NQX%", str(len(qx_rows)))
             .replace("%QAD%", str(sum(1 for r in qx_rows if r["cat"] == "ad")))
             .replace("%QVIP%", str(sum(1 for r in qx_rows if r["cat"] == "vip")))
             .replace("%QSIGN%", str(sum(1 for r in qx_rows if r["cat"] == "sign")))
             .replace("%QTOOL%", str(sum(1 for r in qx_rows if r["cat"] == "tool")))
             .replace("%NQRAW%", str(sum(1 for r in qx_rows if r["raw"])))
             .replace("%NS%", str(len(surge_rows)))
             .replace("%NQR%", str(sum(1 for r in surge_rows if r["site"] == "QingRex")))
             .replace("%NSON%", str(sum(1 for r in surge_rows if r["site"] == "Son")))
             .replace("%NYF%", str(sum(1 for r in surge_rows if r["site"] == "yfamily")))
             .replace("%NHEY%", str(sum(1 for r in surge_rows if r["site"] == "Hey-sayiwanna")))
             .replace("%NX%", str(len(xing_rows)))
             .replace("%NXLOON%", str(sum(1 for r in xing_rows if "loon" in r["urls"])))
             .replace("%NXSG%", str(sum(1 for r in xing_rows if "surge" in r["urls"])))
             .replace("%NXQX%", str(sum(1 for r in xing_rows if "qx" in r["urls"])))
             .replace("%NXLOONONLY%", str(sum(1 for r in xing_rows if list(r["urls"]) == ["loon"]))))
toc = []


def _h2(m):
    text = html.escape(re.sub(r"<[^>]+>", "", m.group(1)).strip())
    sid = "sec-%d" % (len(toc) + 1)
    toc.append((sid, text))
    return '<h2 id="%s">%s</h2>' % (sid, m.group(1))


help_html = re.sub(r"<h2>(.*?)</h2>", _h2, help_html, flags=re.S)
help_html = (
    '<div class="article-layout">'
    '<nav class="toc" aria-label="本页目录"><p class="toc-title">目录</p><ol>' +
    "".join('<li><a href="#%s">%s</a></li>' % (sid, text) for sid, text in toc) +
    '</ol></nav>' + help_html + '</div>'
)

data = {
    "meta": {
        "count": len(rows),
        "countFk": len(fk_rows),
        "countQx": len(qx_rows),
        "countSurge": len(surge_rows),
        "countXin": len(xing_rows),
        "total": len(rows) + len(fk_rows) + len(qx_rows) + len(surge_rows) + len(xing_rows),
        "date": DATE,
        "source": "fmz200/wool_scripts + fkingikelee/fkikelee + ZenmoFeiShi/Qx + Surge 模块库 + XinG9（杏九）",
    },
    "parts": parts,
    "fkSections": fk_sections,
    "qxSections": qx_sections,
    "surgeSites": surge_sites,
    "xCats": x_cats,
    "rows": out,
    "help": help_html,
}

tpl = open(os.path.join(BASE, "template.html"), encoding="utf-8").read()
total = len(rows) + len(fk_rows) + len(qx_rows) + len(surge_rows) + len(xing_rows)
page = tpl.replace("__TOTAL__", format(total, ",")).replace("__DATE__", DATE)
page = page.replace("__DATA__", json_for_html(data))
page = page.replace("__PACKS__", json_for_html(packs))
page = page.replace("__CONFIG__", json_for_html(js_config()))
with open(os.path.join(BASE, "index.html"), "w", encoding="utf-8") as f:
    f.write(page)
with open(os.path.join(BASE, "packs.json"), "w", encoding="utf-8") as f:
    json.dump(packs, f, ensure_ascii=False, indent=1)


def _readme_stats():
    """README 顶部的来源统计，条数随同步自动更新。"""
    qx_raw = sum(1 for r in qx_rows if r["raw"])
    qx_task = len(qx_rows) - qx_raw
    qx_note = "QuanX（%d 条 `.snippet` 重写规则 + %d 条纯定时任务）" % (qx_raw, qx_task)
    site_counts = {}
    for r in surge_rows:
        site_counts[r["site"]] = site_counts.get(r["site"], 0) + 1
    readme_total = len(rows) + len(fk_rows) + len(qx_rows) + len(surge_rows) + len(xing_rows)
    x_sg = sum(1 for r in xing_rows if "surge" in r["urls"])
    x_qx = sum(1 for r in xing_rows if "qx" in r["urls"])
    x_note = "Loon / Surge / QuanX（Loon %d、Surge %d、QuanX %d）" % (len(xing_rows), x_sg, x_qx)
    return "\n".join([
        "| 来源 | 条数 | 支持的客户端 |",
        "|---|---:|---|",
        "| [fmz200/wool_scripts](https://github.com/fmz200/wool_scripts) | %d | Loon / QuanX / Surge / Egern |" % len(rows),
        "| [fkingikelee/fkikelee](https://github.com/fkingikelee/fkikelee) | %d | Loon |" % len(fk_rows),
        "| [ZenmoFeiShi/Qx](https://github.com/ZenmoFeiShi/Qx) | %d | %s |" % (len(qx_rows), qx_note),
        "| [QingRex](https://surge.qingr.moe)（`QingRex/LoonKissSurge`） | %d | Surge / Egern（主库 / Beta / 官方） |" % site_counts.get("QingRex", 0),
        "| [Son](https://son.zhiaon.top)（Surge Modules 索引） | %d | Surge / Egern（广告拦截、网络工具、脚本增强等） |" % site_counts.get("Son", 0),
        "| [yfamily](https://yfamilys.com/surge) | %d | Surge / Egern（模块与面板） |" % site_counts.get("yfamily", 0),
        "| [Hey-sayiwanna/Surge-Modules](https://github.com/Hey-sayiwanna/Surge-Modules) | %d | Surge / Egern（去广告） |" % site_counts.get("Hey-sayiwanna", 0),
        "| [XinG9](https://xingjiu29.github.io/XinG9/)（杏九の仓库） | %d | %s |" % (len(xing_rows), x_note),
        "",
        "合计 %d 条，另有 %d 项整包 / 依赖（去广告合集、Cookie、BoxJS、Script-Hub 等）。" % (readme_total, len(packs)),
    ])


readme_path = os.path.join(BASE, "README.md")
with open(readme_path, encoding="utf-8") as f:
    readme = f.read()
new_readme, readme_hits = re.subn(
    r"<!-- AUTO:STATS:START -->.*?<!-- AUTO:STATS:END -->",
    lambda _m: "<!-- AUTO:STATS:START -->\n" + _readme_stats() + "\n<!-- AUTO:STATS:END -->",
    readme, count=1, flags=re.S)
if readme_hits != 1:
    raise SystemExit("README.md 缺少 <!-- AUTO:STATS:START --> / <!-- AUTO:STATS:END --> 标记")
if new_readme != readme:
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(new_readme)

print("wool", len(rows), "fk", len(fk_rows), "qx", len(qx_rows), "surge", len(surge_rows),
      "xin", len(xing_rows), "total", total, "parts", len(parts),
      "fkSections", fk_sections, "qxSections", qx_sections, "surgeSites", surge_sites, "xCats", x_cats, "packs", len(packs),
      "html KB", round(len(page.encode()) / 1024, 1))
