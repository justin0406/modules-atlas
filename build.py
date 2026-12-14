#!/usr/bin/env python3
"""由 rules.json + template.html 生成单文件快查页 index.html。"""
import json, os, html, urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = "https://github.com/fmz200/wool_scripts/raw/main/"
FK = "https://raw.githubusercontent.com/fkingikelee/fkikelee/main/"
import datetime
DATE = datetime.date.today().isoformat()

rows = json.load(open(os.path.join(BASE, "rules.json"), encoding="utf-8"))
fk_rows = json.load(open(os.path.join(BASE, "rules-fk.json"), encoding="utf-8"))
fk_sections = []
for _r in fk_rows:
    if _r["section"] not in fk_sections:
        fk_sections.append(_r["section"])

parts = []
for r in rows:
    p = r.get("part", "")
    if p not in parts:
        parts.append(p)

FLAG = {"Loon": "L", "QuanX": "Q", "Surge": "S", "Egern": "E"}


URL_FIX = {}
_p = os.path.join(BASE, "rules-urls.json")
if os.path.exists(_p):
    URL_FIX = json.load(open(_p, encoding="utf-8"))


def stems(r):
    """各端真实文件名（stem）；上游存在大小写不一致，用实测结果覆盖。"""
    got = {}
    fix = URL_FIX.get(str(r["id"]), {})
    for c in ("Loon", "QuanX", "Surge", "Egern"):
        u = r[c]["raw"]
        if u:
            got[c] = fix.get(c[0]) or u.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return got


out = []
for r in rows:
    st = stems(r)
    primary = st.get("Loon") or st.get("Surge") or (list(st.values())[0] if st else r["file"].rsplit(".", 1)[0])
    av = "".join(FLAG[c] for c in ["Loon", "QuanX", "Surge", "Egern"] if r[c]["raw"])
    # 第七位放各端文件名映射，仅在不同端不一致时写入
    uniq = set(st.values())
    per = "" if len(uniq) <= 1 else "|".join(f"{k[:1]}={v}" for k, v in st.items())
    out.append([r["id"], r["name"], r.get("part", ""), primary, av, "w", "", per])
for r in fk_rows:
    out.append([r["id"], r["name"], r["section"], r["file"].rsplit(".", 1)[0], "L", "f", r["note"]])

def enc(u):
    return urllib.parse.quote(u, safe="")

def boxjs(kind, raw, tag):
    item = f"{raw}, tag={tag}@奶思, update-interval=172800, opt-parser=false, inserted-resource=false, enabled=true"
    return f"https://quantumult.app/x/open-app/add-resource?remote-resource={urllib.parse.quote(json.dumps({kind: [item]}, ensure_ascii=False, separators=(",", ":")), safe='')}"

def loon(path):
    return "https://www.nsloon.com/openloon/import?plugin=" + enc(REPO + path)

def surge(path):
    return "https://api.boxjs.app/surge/install-module?url=" + enc(REPO + path)

packs = [
    {"name": "去广告合集（Loon）", "note": "约 538 款 APP / 小程序，整包拦截；与单模块二选一，别重复装。", "raw": REPO + "Loon/plugin/blockAds.plugin", "install": loon("Loon/plugin/blockAds.plugin")},
    {"name": "微博去广告（Loon）", "note": "split 目录里没有微博单模块，用这个；可能有遗漏。", "raw": REPO + "Loon/plugin/weibo.plugin", "install": loon("Loon/plugin/weibo.plugin")},
    {"name": "获取 Cookie & Token（Loon）", "note": "含 fmz200 / NobyDa / chavyleung / Sunert 等脚本，配合 Task 使用。", "raw": REPO + "Loon/plugin/cookies.plugin", "install": loon("Loon/plugin/cookies.plugin")},
    {"name": "Task 订阅（Loon）", "note": "先跑 Cookie 合集拿到凭证，再运行任务。原始为脚本订阅，非插件。", "raw": REPO + "Loon/script/tasks.scripts"},
    {"name": "工具合集（Loon）", "note": "节点测试工具，导入后长按节点使用。", "raw": REPO + "Loon/script/tools.scripts"},
    {"name": "去广告分流（Loon / Surge）", "note": "从 QX 分流去广告转换，规则型拦截，不需要 MITM。", "raw": REPO + "Loon/rule/rejectAd.list"},
    {"name": "AI 分流（Loon / Surge）", "note": "常用 AI 模型域名分流，Loon、Surge、Egern 可直接引用。", "raw": REPO + "Loon/rule/AI.list"},
    {"name": "屏蔽苹果系统更新（Loon / Surge）", "note": "规则型，阻断 OTA 描述文件与更新检查。", "raw": REPO + "Loon/rule/apple_update.list"},
    {"name": "去广告合集（QuanX）", "note": "QX 重写合集，含微博以外的大部分；整包与单条二选一。", "raw": REPO + "QuantumultX/rewrite/rewrite.snippet", "install": boxjs("rewrite_remote", REPO + "QuantumultX/rewrite/rewrite.snippet", "去广告合集")},
    {"name": "微博去广告（QuanX）", "note": "作者自用配置。", "raw": REPO + "QuantumultX/rewrite/weibo.snippet", "install": boxjs("rewrite_remote", REPO + "QuantumultX/rewrite/weibo.snippet", "微博去广告")},
    {"name": "获取 Cookie 合集（QuanX）", "note": "NobyDa / chavyleung / Sunert 等。", "raw": REPO + "QuantumultX/rewrite/cookies.snippet", "install": boxjs("rewrite_remote", REPO + "QuantumultX/rewrite/cookies.snippet", "获取Cookie合集")},
    {"name": "App & 小程序净化（QuanX）", "note": "常见小程序净化，有误杀，慎用。", "raw": REPO + "QuantumultX/rewrite/cleanup.snippet", "install": boxjs("rewrite_remote", REPO + "QuantumultX/rewrite/cleanup.snippet", "净化合集")},
    {"name": "去广告分流（QuanX）", "note": "filter_remote 引用，不需要 MITM。", "raw": REPO + "QuantumultX/filter/filter.list", "install": boxjs("filter_remote", REPO + "QuantumultX/filter/filter.list", "去广告分流")},
    {"name": "屏蔽苹果更新（QuanX）", "note": "filter_remote 引用，作者标注有效。", "raw": REPO + "QuantumultX/filter/blockAppleUpdate.list", "install": boxjs("filter_remote", REPO + "QuantumultX/filter/blockAppleUpdate.list", "屏蔽苹果更新")},
    {"name": "Task 订阅（QuanX）", "note": "需先获取 cookie / token 再运行。", "raw": REPO + "QuantumultX/tasks/fmz200_tasks.json"},
    {"name": "BoxJS 订阅", "note": "脚本配置面板，配合 Cookie / Task 用。", "raw": REPO + "boxjs/fmz200_boxjs.json"},
    {"name": "图标库 icons-all.json", "note": "APP / 机场 / LPL 等大量图标。", "raw": REPO + "icons/icons-all.json"},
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

FK_PACKS = [
    {"name": "HTTPDNS 拦截器（前置依赖）", "note": "ikeLee 全部去广告插件的依赖；拦截常见 HTTPDNS，让请求走 Loon 的 DNS 框架。", "raw": FK + "lpx/Block_HTTPDNS.lpx", "install": "https://www.nsloon.com/openloon/import?plugin=" + enc(FK + "lpx/Block_HTTPDNS.lpx")},
    {"name": "广告平台拦截器（前置依赖，置顶）", "note": "只处理广告平台，需与其他插件搭配；必须排在插件列表顶部。", "raw": FK + "lpx/BlockAdvertisers.lpx", "install": "https://www.nsloon.com/openloon/import?plugin=" + enc(FK + "lpx/BlockAdvertisers.lpx")},
    {"name": "BoxJs（ikeLee）", "note": "JavaScript 数据管理器，多数脚本插件的配置面板。", "raw": FK + "lpx/BoxJs.lpx", "install": "https://www.nsloon.com/openloon/import?plugin=" + enc(FK + "lpx/BoxJs.lpx")},
    {"name": "Sub-Store（ikeLee）", "note": "高级订阅管理，Loon 版。", "raw": FK + "lpx/Sub-Store.lpx", "install": "https://www.nsloon.com/openloon/import?plugin=" + enc(FK + "lpx/Sub-Store.lpx")},
    {"name": "节点检测工具（ikeLee）", "note": "节点延迟 / 可用性检测。", "raw": FK + "lpx/Node_detection_tool.lpx", "install": "https://www.nsloon.com/openloon/import?plugin=" + enc(FK + "lpx/Node_detection_tool.lpx")},
    {"name": "自动加入 TestFlight（ikeLee）", "note": "定时任务类插件，自动加入 TF 测试。", "raw": FK + "lpx/Auto_Join_TF.lpx", "install": "https://www.nsloon.com/openloon/import?plugin=" + enc(FK + "lpx/Auto_Join_TF.lpx")},
]
for _p in FK_PACKS:
    _p["c"] = ["loon"]
    _p["src"] = "f"
packs += FK_PACKS

SH_BASE = "https://raw.githubusercontent.com/Script-Hub-Org/Script-Hub/main/modules/"
SH_PACKS = [
    {"name": "Script-Hub 转换器（Surge）", "note": "转换 Loon 插件 / QuanX 重写到 Surge 模块；本库的「⇄」按钮依赖它。", "raw": SH_BASE + "script-hub.surge.sgmodule", "install": "https://api.boxjs.app/surge/install-module?url=" + enc(SH_BASE + "script-hub.surge.sgmodule")},
    {"name": "Script-Hub 转换器（Egern）", "note": "同上，Egern 版；转换目标同为 Surge 模块格式。", "raw": SH_BASE + "script-hub.surge.sgmodule", "install": "https://api.boxjs.app/egern/install-module?url=" + enc(SH_BASE + "script-hub.surge.sgmodule")},
    {"name": "Script-Hub 转换器（Loon）", "note": "把 Surge 模块 / QuanX 重写转成 Loon 插件。", "raw": SH_BASE + "script-hub.loon.plugin", "install": "https://www.nsloon.com/openloon/import?plugin=" + enc(SH_BASE + "script-hub.loon.plugin")},
    {"name": "Script-Hub 转换器（Stash）", "note": "转成 Stash 覆写（.stoverride）。", "raw": SH_BASE + "script-hub.stash.stoverride", "install": "stash://install-override?url=" + enc(SH_BASE + "script-hub.stash.stoverride")},
    {"name": "Script-Hub 转换器（Shadowrocket）", "note": "转成 Shadowrocket 模块。", "raw": SH_BASE + "script-hub.rocket.module", "install": "https://api.boxjs.app/shadowrocket/install?module=" + enc(SH_BASE + "script-hub.rocket.module")},
]
for _p in SH_PACKS:
    _p["c"] = ["surge", "egern", "loon", "stash", "rocket"]
    _p["src"] = "sh"
packs += SH_PACKS

HELP = (open(os.path.join(BASE, "help.html"), encoding="utf-8").read()
        .replace("%DATE%", DATE)
        .replace("%NW%", str(len(rows)))
        .replace("%NF%", str(len(fk_rows)))
        .replace("%NQ%", str(sum(1 for r in rows if not r["Surge"]["raw"]))))

data = {
    "meta": {"count": len(rows), "countFk": len(fk_rows), "date": DATE,
             "source": "fmz200/wool_scripts + fkingikelee/fkikelee"},
    "parts": parts,
    "fkSections": fk_sections,
    "rows": out,
    "help": HELP,
}

tpl = open(os.path.join(BASE, "template.html"), encoding="utf-8").read()
page = tpl.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
page = page.replace("__PACKS__", json.dumps(packs, ensure_ascii=False, separators=(",", ":")))
with open(os.path.join(BASE, "index.html"), "w", encoding="utf-8") as f:
    f.write(page)
with open(os.path.join(BASE, "packs.json"), "w", encoding="utf-8") as f:
    json.dump(packs, f, ensure_ascii=False, indent=1)

print("wool", len(rows), "fk", len(fk_rows), "total", len(out), "parts", len(parts),
      "fkSections", fk_sections, "packs", len(packs), "html KB", round(len(page.encode()) / 1024, 1))
