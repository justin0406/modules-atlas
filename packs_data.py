#!/usr/bin/env python3
"""整包 / 合集 / 依赖静态数据（fmz200 + ikeLee + Script-Hub）。

`build_packs()` 每次返回全新的 packs 列表，供 build.py 的 render() 纯函数使用；
字段顺序与既有 packs.json 保持一致（name, note, raw, [install], c, [src]）。
"""
from common import REPO_F, REPO_W, install_url

SH_MODULES = "https://raw.githubusercontent.com/Script-Hub-Org/Script-Hub/main/modules/"


def build_wool_packs():
    """整包 / 合集：fmz200。"""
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
    for p in packs:
        raw = p["raw"]
        if "/Loon/rule/" in raw:
            p["c"] = ["loon", "surge", "egern"]
        elif "/Loon/" in raw:
            p["c"] = ["loon"]
        elif "/QuantumultX/" in raw:
            p["c"] = ["qx"]
        else:
            p["c"] = ["loon", "surge", "egern", "qx"]
    return packs


def build_fk_packs():
    """整包 / 依赖：ikeLee（全部仅 Loon）。"""
    packs = [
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
    for p in packs:
        p["install"] = install_url(p["raw"], "loon", p["name"])
        p["c"] = ["loon"]
        p["src"] = "f"
    return packs


def build_sh_packs():
    """转换器依赖：Script-Hub（安装链直接指向 Script-Hub 模块）。"""
    packs = [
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
    for p in packs:
        p["install"] = install_url(p["raw"], p["target"], p["name"])
        p.pop("target", None)
        p["c"] = ["surge", "egern", "loon", "stash", "rocket"]
        p["src"] = "sh"
    return packs


def build_packs():
    """返回全部 28 项整包 / 依赖的新列表（28 = 17 fmz200 + 6 ikeLee + 5 Script-Hub）。"""
    return build_wool_packs() + build_fk_packs() + build_sh_packs()
