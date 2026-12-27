#!/usr/bin/env python3
"""共享常量与链接构造：parse.py / build.py / wool.py 共用。"""
import html
import json
import os
import re
import urllib.parse

REPO_W = "https://github.com/fmz200/wool_scripts/raw/main/"
REPO_F = "https://raw.githubusercontent.com/fkingikelee/fkikelee/main/"
REPO_QX = "https://raw.githubusercontent.com/ZenmoFeiShi/Qx/main/"
REPO_HEY = "https://raw.githubusercontent.com/Hey-sayiwanna/Surge-Modules/main/"
SON_RAW = "https://son.zhiaon.top/m/"

# Surge 模块聚合来源（顺序与页面分组一致）
SURGE_SITES = [
    {"key": "qingr", "label": "QingRex", "badge": "QR"},
    {"key": "son", "label": "Son", "badge": "SON"},
    {"key": "yfamily", "label": "yfamily", "badge": "YF"},
    {"key": "hey", "label": "Hey-sayiwanna", "badge": "HEY"},
]
SURGE_SITE_BY_KEY = {s["key"]: s for s in SURGE_SITES}

# ZenmoFeiShi/Qx 的分类（顺序与上游站点筛选条一致）
QX_CATS = {
    "ad": "去广告净化",
    "vip": "会员解锁",
    "sign": "签到任务",
    "tool": "视频与工具",
}
QX_CAT_ORDER = ["ad", "vip", "sign", "tool"]

DIR = {
    "loon": "Loon/plugin/split/",
    "qx": "QuantumultX/rewrite/split/",
    "surge": "Surge/module/split/",
    "egern": "Surge/module/split/",
}
EXT = {"loon": ".lpx", "qx": ".snippet", "surge": ".sgmodule", "egern": ".sgmodule"}

# rules.json 里的客户端字段名与内部 key 的映射（顺序与页面徽标一致）
CLIENT_FIELDS = [("Loon", "loon"), ("QuanX", "qx"), ("Surge", "surge"), ("Egern", "egern")]
CLIENT_KEYS = [k for _, k in CLIENT_FIELDS]
CLIENT_FLAGS = {"loon": "L", "qx": "Q", "surge": "S", "egern": "E"}

LABEL = {
    "loon": "Loon",
    "qx": "QuanX",
    "surge": "Surge",
    "egern": "Egern",
    "stash": "Stash",
    "rocket": "Shadowrocket",
}
ORDER = ["surge", "loon", "egern", "qx"]

TARGETS = [
    {"id": "surge", "label": "Surge", "t": "surge-module", "ext": ".sgmodule"},
    {"id": "egern", "label": "Egern", "t": "surge-module", "ext": ".sgmodule"},
    {"id": "loon", "label": "Loon", "t": "loon-plugin", "ext": ".plugin"},
    {"id": "stash", "label": "Stash", "t": "stash-stoverride", "ext": ".stoverride"},
    {"id": "rocket", "label": "Shadowrocket", "t": "shadowrocket-module", "ext": ".sgmodule"},
]
TGT = {t["id"]: (t["t"], t["ext"]) for t in TARGETS}

SH_BASE = "https://script.hub/file/_start_/"
INSTALL_BASE = {
    "loon": "https://www.nsloon.com/openloon/import?plugin=",
    "surge": "https://api.boxjs.app/surge/install-module?url=",
    "egern": "https://api.boxjs.app/egern/install-module?url=",
    "qx": "https://quantumult.app/x/open-app/add-resource?remote-resource=",
    "stash": "stash://install-override?url=",
    "rocket": "https://api.boxjs.app/shadowrocket/install?module=",
}
TAG_SUFFIX = "@奶思"
QX_OPTS = ", update-interval=172800, opt-parser=false, inserted-resource=false, enabled=true"

# 最低条数门槛单点定义：解析器用严格门槛拦住上游结构变动，verify.py 用同一组下限（来源分组另有保守下限）。
MIN_COUNTS = {
    "wool": 600,
    "fk": 250,
    "qx": 20,
    "surge": 1000,
    "qingr": 200,
    "son": 800,
    "yfamily": 100,
    "hey": 5,
    "xingjiu": 5,
    "packs": 20,
}
VERIFY_SITE_MIN_COUNT = 8


def clean_text(value, unescape=False):
    """折叠空白并去首尾空白；unescape=True 时先做 HTML 实体解码（HTML / 模块头来源用）。"""
    text = str(value or "")
    if unescape:
        text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


# 与浏览器 encodeURIComponent 的保留字符集合一致；Python quote 默认会多编码 !'()*。
_JS_SAFE = "!'()*-._~"


def enc(value):
    return urllib.parse.quote(value, safe=_JS_SAFE)


def wool_raw_url(part, stem, client):
    return REPO_W + DIR[client] + part + "/" + stem + EXT[client]


def wool_rel_path(raw):
    """rules.json 只存 raw：按 REPO_W 前缀反推仓库内相对路径（不再存 path 字段）。"""
    return raw[len(REPO_W):] if raw and raw.startswith(REPO_W) else ""


def fk_raw_url(stem):
    return REPO_F + "lpx/" + stem + ".lpx"


def load_url_fix(base):
    """读取 resolve.py 实测得到的文件名修正表（rules-urls.json）。"""
    path = os.path.join(base, "rules-urls.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def apply_url_fix(path, fixes, client):
    """按实测结果替换相对路径里的文件名 stem，保留目录与扩展名。"""
    stem = (fixes or {}).get(CLIENT_FLAGS.get(client, ""))
    if not path or not stem:
        return path
    head, sep, last = path.rpartition("/")
    name, dot, ext = last.rpartition(".")
    if not dot:
        return path
    return (head + sep if head else "") + stem + "." + ext


def install_url(raw, client, name, kind=None):
    """生成安装链；qx 需要 JSON，kind 默认 rewrite_remote。"""
    if client == "qx":
        item = raw + ", tag=" + name + TAG_SUFFIX + QX_OPTS
        body = json.dumps({kind or "rewrite_remote": [item]}, ensure_ascii=False, separators=(",", ":"))
        return INSTALL_BASE["qx"] + enc(body)
    return INSTALL_BASE[client] + enc(raw)


def qx_install_url(raw, tag):
    """ZenmoFeiShi/Qx 的 QuanX 导入链：按其站点同款 payload（仅 tag，无额外参数）。"""
    item = raw + ", tag=" + tag
    body = json.dumps({"rewrite_remote": [item]}, ensure_ascii=False, separators=(",", ":"))
    return INSTALL_BASE["qx"] + enc(body)


def sh_url(raw, stem, src_type, target):
    t, ext = TGT[target]
    # Script-Hub 的 _start_/<源 URL>/_end_/ 约定里源 URL 不能带查询串
    # （上游 ZenmoFeiShi/Qx 会给 snippetRaw 加 ?v=x.y.z 版本参数），转换时去掉。
    clean = raw.split("#", 1)[0].split("?", 1)[0]
    return SH_BASE + clean + "/_end_/" + enc(stem + ext) + "?type=" + src_type + "&target=" + t


def sh_install(target, link):
    return INSTALL_BASE[target] + enc(link)


def src_type(client):
    return "qx-rewrite" if client == "qx" else "loon-plugin" if client == "loon" else "surge-module"


def json_for_html(obj):
    """把 JSON 安全地嵌进 <script>：转义 HTML 敏感字符与行分隔符。"""
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return (text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def json_for_parse(obj):
    """把 JSON 包成 `JSON.parse("...")` 用的 JS 字符串字面量（供大数据走引擎快路径）。

    内层仍是 json_for_html 的 JSON 文本；外层按 JSON/JS 字符串规则转义引号、反斜杠与
    控制字符，并兜底转义 < > & 与 U+2028/2029，保证不会闭合 <script> 且字节确定。
    """
    inner = json_for_html(obj)
    text = json.dumps(inner, ensure_ascii=False)
    return (text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def js_config():
    return {
        "repo": REPO_W,
        "fk": REPO_F,
        "dir": DIR,
        "ext": EXT,
        "labels": LABEL,
        "order": ORDER,
        "targets": TARGETS,
        "install": INSTALL_BASE,
        "sh": SH_BASE,
        "tag": TAG_SUFFIX,
        "qxOpts": QX_OPTS,
    }
