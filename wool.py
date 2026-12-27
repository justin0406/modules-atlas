#!/usr/bin/env python3
"""wool —— 规则快查 CLI（fmz200/wool_scripts + fkingikelee/fkikelee + ZenmoFeiShi/Qx + Surge 模块库 + XinG9）。

用法:
  wool 抖音                    关键词查全部来源
  wool -s f 开屏               只看 ikeLee；-s w 只看 fmz200；-s q 只看 QX 规则库；-s s 只看 Surge 模块库；-s x 只看 XinG9
  wool -c surge 抖音           限定客户端 (surge|loon|egern|qx)
  wool -i 133 / -i F12 / -i Q1 / -i S1 / -i X1 按序号精确查
  wool -c surge --install 抖音 只输出导入链
  wool --raw 抖音              只输出原始文件链
  wool --pack                  整包 / 合集 / 依赖
  wool -i F19 --convert        Script-Hub 转换链接（多端适配；qx 源转其他端同样走 --convert）
  wool -i F19 --convert --target surge   只输出指定目标
  wool --list                  分类统计
"""
import json, os, re, sys, signal

from common import (LABEL, ORDER, REPO_W, SURGE_SITES, TGT,
                    apply_url_fix, fk_raw_url, load_url_fix, wool_raw_url,
                    wool_rel_path,
                    install_url as _install_url,
                    qx_install_url,
                    sh_url as _sh_url, sh_install as _sh_install,
                    src_type as _src_type)

try:
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
except (AttributeError, ValueError):
    pass

BASE = os.path.dirname(os.path.abspath(__file__))
URL_FIX = load_url_fix(BASE)

# -s / --src 取值别名；未知值直接报错（不再静默回退 all）。
SRC_ALIASES = {
    "w": "w", "f": "f", "q": "q", "s": "s", "x": "x", "all": "all",
    "ikelee": "f", "fmz200": "w", "qx": "q", "zenmo": "q", "surge": "s",
    "xingjiu": "x", "xing": "x", "xg": "x", "x9": "x",
}


def _load_json(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as fh:
        return json.load(fh)


def load():
    wool = _load_json("rules.json")
    fk = _load_json("rules-fk.json")
    qx = _load_json("rules-qx.json")
    surge = _load_json("rules-surge.json")
    xing = _load_json("rules-xingjiu.json")
    rows = []
    for r in wool:
        rows.append({"id": str(r["id"]), "name": r["name"], "group": r.get("part", ""),
                     "file": r["file"], "stem": r["file"].rsplit(".", 1)[0],
                     "src": "w", "note": "", "w": r})
    for r in fk:
        rows.append({"id": r["id"], "name": r["name"], "group": r["section"],
                     "file": r["file"], "stem": r["file"].rsplit(".", 1)[0],
                     "src": "f", "note": r["note"], "f": r})
    for r in qx:
        rows.append({"id": r["id"], "name": r["name"], "group": r["section"],
                     "file": r["file"], "stem": r["stem"],
                     "src": "q", "note": r["desc"], "q": r})
    for r in surge:
        rows.append({"id": r["id"], "name": r["name"], "group": r["site"],
                     "file": r["file"], "stem": r["file"],
                     "src": "s", "note": r.get("desc", ""), "s": r})
    for r in xing:
        rows.append({"id": r["id"], "name": r["name"], "group": r["category"],
                     "file": r["stem"], "stem": r["stem"],
                     "src": "x", "note": r.get("desc", ""), "x": r})
    return rows


def raw_url(r, c):
    if r["src"] == "x":
        return (r["x"].get("urls") or {}).get(c, "")
    if r["src"] == "q":
        return r["q"]["raw"]
    if r["src"] == "s":
        return r["s"]["raw"]
    if r["src"] == "f":
        return fk_raw_url(r["stem"])
    field = {"loon": "Loon", "qx": "QuanX", "surge": "Surge", "egern": "Egern"}[c]
    path = wool_rel_path(r["w"][field]["raw"])
    if path:
        path = apply_url_fix(path, URL_FIX.get(str(r["w"]["id"])), c)
        return REPO_W + path
    return wool_raw_url(r["group"], r["stem"], c)


def install_url(r, c):
    if r["src"] == "x":
        raw = raw_url(r, c)
        if not raw:
            return ""
        if c == "qx":
            return qx_install_url(raw, r["name"])
        return _install_url(raw, c, r["name"])
    if r["src"] == "q":
        return r["q"]["install"]
    if r["src"] == "s":
        return _install_url(raw_url(r, c), c, r["name"])
    return _install_url(raw_url(r, c), c, r["name"])


def pick_src(r):
    if r["src"] == "f":
        return "loon"
    if r["src"] == "q":
        return "qx"
    if r["src"] == "s":
        return "surge"
    for c in ORDER:
        if avail(r, c):
            return c
    return "surge"


def src_type(r, c):
    if r["src"] == "f":
        c = "loon"
    elif r["src"] == "q":
        c = "qx"
    elif r["src"] == "s":
        c = "surge"
    return _src_type(c)


def sh_url(r, c, target):
    return _sh_url(raw_url(r, c), r["stem"], src_type(r, c), target)


def sh_install(target, link):
    return _sh_install(target, link)


def avail(r, c):
    if r["src"] == "x":
        return c in ("loon", "surge", "qx") and bool((r["x"].get("urls") or {}).get(c))
    if r["src"] == "f":
        return c == "loon"
    if r["src"] == "q":
        return c == "qx" and bool(r["q"]["raw"])
    if r["src"] == "s":
        return c in ("surge", "egern")
    field = {"loon": "Loon", "qx": "QuanX", "surge": "Surge", "egern": "Egern"}[c]
    return bool(r["w"][field]["raw"])


def main(argv):
    client = None
    src = "all"
    exact = None
    target = None
    mode = "show"
    words = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        elif a in ("-c", "--client") and i + 1 < len(argv):
            client = argv[i + 1].lower()
            client = {"quantumultx": "qx", "quanx": "qx"}.get(client, client)
            if client not in ("surge", "loon", "egern", "qx"):
                print("客户端只支持 surge|loon|egern|qx", file=sys.stderr)
                return 2
            i += 1
        elif a in ("-s", "--src") and i + 1 < len(argv):
            src_key = argv[i + 1].lower()
            if src_key not in SRC_ALIASES:
                print("来源只支持 w|f|q|s|x|all（或别名 ikelee/fmz200/qx/zenmo/surge/xingjiu/xing/xg/x9）",
                      file=sys.stderr)
                return 2
            src = SRC_ALIASES[src_key]
            i += 1
        elif a in ("-i", "--id") and i + 1 < len(argv):
            exact = (argv[i + 1].upper() if re.fullmatch(r"[A-Za-z]\d+", argv[i + 1])
                     else argv[i + 1])
            i += 1
        elif a in ("--install", "--raw"):
            mode = a[2:]
        elif a == "--convert":
            mode = "convert"
        elif a == "--target" and i + 1 < len(argv):
            target = argv[i + 1].lower()
            i += 1
        elif a == "--pack":
            mode = "pack"
        elif a == "--list":
            mode = "list"
        else:
            words.append(a)
        i += 1

    if target is not None:
        if target not in TGT:
            print("目标只支持 " + "|".join(TGT), file=sys.stderr)
            return 2
        if mode != "convert":
            print("--target 只能与 --convert 一起使用", file=sys.stderr)
            return 2

    rows = load()

    if mode == "list":
        from collections import Counter
        wc = Counter(r["group"] for r in rows if r["src"] == "w")
        fc = Counter(r["group"] for r in rows if r["src"] == "f")
        qc = Counter(r["group"] for r in rows if r["src"] == "q")
        parts = []
        for r in rows:
            if r["src"] == "w" and r["group"] not in parts:
                parts.append(r["group"])
        print("fmz200（%d）" % sum(wc.values()))
        for p in parts:
            print("  %-8s %3d" % (p, wc[p]))
        print("ikeLee（%d，Loon）" % sum(fc.values()))
        for s, n in fc.most_common():
            print("  %-8s %3d" % (s, n))
        print("ZenmoFeiShi/Qx（%d，QuanX）" % sum(qc.values()))
        for s, n in qc.most_common():
            print("  %-8s %3d" % (s, n))
        sc = Counter(r["group"] for r in rows if r["src"] == "s")
        print("Surge 模块库（%d，Surge/Egern）" % sum(sc.values()))
        for site in SURGE_SITES:
            print("  %-14s %4d" % (site["label"], sc.get(site["label"], 0)))
        xc = Counter(r["group"] for r in rows if r["src"] == "x")
        print("XinG9（%d，Loon/Surge/QuanX）" % sum(xc.values()))
        for c, n in xc.most_common():
            print("  %-8s %3d" % (c, n))
        print("TOTAL %d" % len(rows))
        return 0

    if mode == "pack":
        packs = json.load(open(os.path.join(BASE, "packs.json"), encoding="utf-8"))
        for p in packs:
            print(p["name"])
            print("  " + p["raw"])
            if p.get("install"):
                print("  导入 " + p["install"])
        return 0

    if exact:
        hits = [r for r in rows if r["id"].upper() == exact]
    else:
        kws = [w.lower() for w in words]
        hits = [r for r in rows
                if all(k in r["name"].lower() or k in r["file"].lower()
                       or k in r["note"].lower() or k == r["id"].lower()
                       or (r["src"] == "q" and (k in r["group"].lower() or k in r["stem"].lower()))
                       or (r["src"] == "s" and (
                           k in r["group"].lower() or k in r["s"].get("category", "").lower()
                           or k in r["s"].get("author", "").lower()
                           or k in r["s"].get("slug", "").lower()))
                       or (r["src"] == "x" and (
                           k in r["group"].lower() or k in r["x"].get("author", "").lower()
                           or k in r["x"].get("slug", "").lower()
                           or k in r["x"].get("updated", "").lower()))
                       for k in kws)]
    if src in ("w", "f", "q", "s", "x"):
        hits = [r for r in hits if r["src"] == src]
    if client:
        hits = [r for r in hits if avail(r, client)]

    if not hits:
        print("无匹配", file=sys.stderr)
        return 1

    if mode == "convert":
        for r in hits:
            if r["src"] == "q" and not r["q"]["raw"]:
                print("#%s  %s  [%s]" % (r["id"], r["name"], r["group"]))
                print("  仅定时任务，无重写规则可转换")
                if r["q"].get("taskLine"):
                    print("  任务行 %s" % r["q"]["taskLine"])
                print()
                continue
            c = client or pick_src(r)
            srcp = "loon" if r["src"] == "f" else ("qx" if r["src"] == "q" else c)
            skip = {"loon"} if srcp == "loon" else ({"surge", "egern"} if srcp in ("surge", "egern") else set())
            tgts = [target] if target else [t for t in TGT if t not in skip]
            label = "ikeLee" if r["src"] == "f" else ("XinG9/" + r["group"] if r["src"] == "x" else r["group"])
            print("#%s  %s  [%s]" % (r["id"], r["name"], label))
            print("  源 %s → Script-Hub" % ("Loon" if r["src"] == "f" else ("QuanX" if r["src"] == "q" else LABEL[c])))
            for t in tgts:
                if t not in TGT:
                    continue
                link = sh_url(r, c, t)
                print("  %-11s %s" % (t, sh_install(t, link)))
            if r["src"] == "q" and r["q"].get("taskLine"):
                print("  任务行 %s" % r["q"]["taskLine"])
            print()
        return 0

    clients = [client] if client else ORDER
    for r in hits:
        if r["src"] == "f":
            tag = "ikeLee/" + r["group"]
        elif r["src"] == "s":
            tag = r["group"] + "/" + r["s"].get("category", "?")
        elif r["src"] == "x":
            tag = "XinG9/" + r["group"]
        else:
            tag = r["group"]
        print("#%s  %s  [%s]  %s" % (r["id"], r["name"], tag, r["file"]))
        if r["note"]:
            print("  说明  " + r["note"])
        if r["src"] == "s" and r["s"].get("author"):
            print("  作者  " + r["s"]["author"])
        if r["src"] == "x":
            if r["x"].get("author"):
                print("  作者  " + r["x"]["author"])
            if r["x"].get("updated"):
                print("  更新  " + r["x"]["updated"])
        for c in clients:
            if not avail(r, c):
                if client:
                    print("  %-5s —   (无此端文件)" % LABEL[c])
                continue
            link = raw_url(r, c) if mode in ("show", "raw") else install_url(r, c)
            print("  %-5s %s" % (LABEL[c], link))
        if r["src"] == "q":
            if r["q"].get("schedule"):
                print("  定时  " + r["q"]["schedule"])
            if r["q"].get("taskLine"):
                print("  任务行 " + r["q"]["taskLine"])
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
