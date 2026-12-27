#!/usr/bin/env python3
"""链接 / 安装 / 转换黄金对拍（Python 规范 ↔ template.html 内联 JS ↔ wool.py CLI）。

只读仓库产物与数据，零网络；需要 Node（CI ubuntu-latest 预装）。
覆盖：
  - raw 链接：全部 3,910 行 × 4 客户端
  - 安装链：全部可用 (行, 客户端) 8,929 条
  - Script-Hub 转换链与目标集合：全部可用源端 × 目标
  - CLI `wool.py -i <id> --convert` 抽样端到端输出
  - 内联 JS `node --check` 语法校验
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from common import (DIR, EXT, ORDER, REPO_F, REPO_W, TARGETS, install_url,
                    js_config, qx_install_url, sh_install, sh_url, src_type)
import wool

BASE = os.path.dirname(os.path.abspath(__file__))
CLIENTS = ORDER  # ["surge", "loon", "egern", "qx"]，与 CONFIG.order 一致
JS_FUNCTIONS = ("isFk", "isQx", "isS", "isX", "has", "rawURL", "installURL",
                "firstAvail", "srcClient", "srcType", "shURL", "convInstall", "targetsFor")


def extract_const(page, name):
    marker = "const %s = " % name
    start = page.find(marker)
    if start < 0:
        raise SystemExit(f"index.html 缺少 {marker!r}")
    start += len(marker)
    wrapped = page.startswith("JSON.parse(", start)
    if wrapped:
        start += len("JSON.parse(")
    try:
        obj, end = json.JSONDecoder().raw_decode(page, start)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"index.html 的 {name} 不是合法 JSON: {exc}")
    if wrapped:
        if not isinstance(obj, str) or page[end:end + 1] != ")":
            raise SystemExit(f"index.html 的 {name} JSON.parse 参数不是字符串")
        end += 1
        try:
            obj = json.loads(obj)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"index.html 的 {name} 不是合法 JSON: {exc}")
    if page[end:end + 1] != ";":
        raise SystemExit(f"index.html 的 {name} 后缺少分号")
    return obj


def extract_function(script, name):
    m = re.search(r"function\s+%s\s*\([^)]*\)\s*\{" % re.escape(name), script)
    if not m:
        raise SystemExit(f"template.html 未找到函数 {name}()")
    depth = 0
    quote = None
    escaped = False
    i = m.end() - 1
    while i < len(script):
        ch = script[i]
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
        elif ch in "'\"`":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return script[m.start():i + 1]
        i += 1
    raise SystemExit(f"template.html 函数 {name}() 花括号不平衡")


def ref_raw_url(r, c):
    if r["src"] == "x":
        return (r.get("urls") or {}).get(c, "")
    if r["src"] == "q":
        return r.get("raw", "")
    if r["src"] == "s":
        return r.get("raw", "")
    if r["src"] == "f":
        return REPO_F + "lpx/" + r["file"] + ".lpx"
    rel = (r.get("paths") or {}).get(c) or (
        DIR[c] + r["part"] + "/" + r["file"] + EXT[c])
    return REPO_W + rel


def ref_install_url(r, c):
    raw = ref_raw_url(r, c)
    if r["src"] == "x":
        if not raw:
            return ""
        return qx_install_url(raw, r["name"]) if c == "qx" else install_url(raw, c, r["name"])
    if r["src"] == "q":
        return qx_install_url(raw, r.get("tag") or r["name"])
    if r["src"] == "f" or c == "loon":
        return install_url(raw, "loon", r["name"])
    if c == "surge":
        return install_url(raw, "surge", r["name"])
    if c == "egern":
        return install_url(raw, "egern", r["name"])
    return install_url(raw, "qx", r["name"])


def ref_targets(src_c):
    out = []
    for t in TARGETS:
        tid = t["id"]
        if src_c == "loon" and tid == "loon":
            continue
        if src_c in ("surge", "egern") and tid in ("surge", "egern"):
            continue
        out.append(tid)
    return out


def check_inline_js(node, page):
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    if len(scripts) != 1:
        raise SystemExit(f"index.html 内联 <script> 数量异常: {len(scripts)}")
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(scripts[0])
        proc = subprocess.run([node, "--check", path], capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit("index.html 内联 JS 语法错误:\n" + proc.stderr.strip())
    finally:
        os.remove(path)


def cli_convert_check(page_rows, cli_by_id):
    sample_ids = []
    seen = set()

    def pick(pred):
        for row in page_rows:
            key = str(row["id"])
            if key not in seen and pred(row):
                seen.add(key)
                sample_ids.append(key)
                return

    pick(lambda r: r["src"] == "w" and len(r["avail"]) == 4)
    pick(lambda r: r["src"] == "w" and bool(r.get("paths")))
    pick(lambda r: r["src"] == "f")
    pick(lambda r: r["src"] == "q" and bool(r.get("raw")))
    pick(lambda r: r["src"] == "q" and not r.get("raw"))
    pick(lambda r: r["src"] == "s")
    pick(lambda r: r["src"] == "x")
    checked = 0
    for key in sample_ids:
        row = next(r for r in page_rows if str(r["id"]) == key)
        proc = subprocess.run(
            [sys.executable, os.path.join(BASE, "wool.py"), "-i", key, "--convert"],
            capture_output=True, text=True)
        if proc.returncode != 0:
            return [f"CLI -i {key} --convert 退出码 {proc.returncode}: {proc.stderr.strip()[:200]}"]
        out = proc.stdout
        if row["src"] == "q" and not row.get("raw"):
            if "仅定时任务" not in out or "script.hub" in out:
                return [f"CLI -i {key} 纯定时任务输出异常"]
            checked += 1
            continue
        cli_row = cli_by_id[key]
        sc = wool.pick_src(cli_row) if row["src"] in ("w", "x", "s", "f", "q") else "surge"
        targets = ref_targets(sc)
        for tid in targets:
            t = next(x for x in TARGETS if x["id"] == tid)
            link = sh_url(ref_raw_url(row, sc), row["file"], src_type(sc), tid)
            line = "  %-11s %s" % (tid, sh_install(tid, link))
            if line not in out:
                return [f"CLI -i {key} --convert 缺少目标 {tid} 的安装链: {line[:120]}"]
        # 只应输出允许的目标行
        emitted = re.findall(r"^  ([a-z]+) +[a-z]+://", out, re.M)
        if emitted != targets:
            return [f"CLI -i {key} --convert 目标列表不一致: {emitted} != {targets}"]
        checked += 1
    return [] if checked else ["CLI 抽样为空"]


def main():
    node = shutil.which("node")
    if not node:
        print("需要 Node 运行模板 JS 抽函数对拍", file=sys.stderr)
        return 2
    page = open(os.path.join(BASE, "index.html"), encoding="utf-8").read()
    template = open(os.path.join(BASE, "template.html"), encoding="utf-8").read()
    check_inline_js(node, page)
    page_rows = extract_const(page, "DATA")["rows"]
    page_config = extract_const(page, "CONFIG")
    errors = []
    if page_config != js_config():
        errors.append("index.html CONFIG 与 common.js_config() 不一致")

    m = re.search(r"<script>(.*?)</script>", template, re.S)
    if not m:
        raise SystemExit("template.html 缺少 <script>")
    funcs_src = "\n".join(extract_function(m.group(1), name) for name in JS_FUNCTIONS)
    harness = """
'use strict';
const fs = require('fs');
const rows = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const CONFIG = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const state = { client: 'surge' };
%s
function say(x) { process.stdout.write(JSON.stringify(x) + '\\n'); }
for (const r of rows) {
  for (const c of CONFIG.order) say(['raw', r.id, c, rawURL(r, c)]);
  for (const c of (r.avail || [])) say(['install', r.id, c, installURL(r, c)]);
  if (r.src === 'q' && !r.raw) continue;
  const srcClients = (r.avail && r.avail.length) ? r.avail : ['qx'];
  for (const sc of srcClients) {
    state.client = sc;
    const targets = targetsFor(r);
    say(['targets', r.id, sc, targets.map(t => t.id)]);
    for (const t of targets) {
      const link = shURL(r, t);
      say(['sh', r.id, sc, t.id, link]);
      say(['conv', r.id, sc, t.id, convInstall(t, link)]);
    }
  }
}
""" % funcs_src

    rows_by_id = {str(r["id"]): r for r in page_rows}
    cli_rows = wool.load()
    cli_by_id = {str(r["id"]): r for r in cli_rows}
    if len(rows_by_id) != len(page_rows) or len(cli_by_id) != len(cli_rows):
        errors.append("行 id 不唯一")
    counts = {"raw": 0, "install": 0, "targets": 0, "sh": 0, "conv": 0}
    with tempfile.TemporaryDirectory() as tmp:
        rows_path = os.path.join(tmp, "rows.json")
        cfg_path = os.path.join(tmp, "config.json")
        harness_path = os.path.join(tmp, "harness.js")
        with open(rows_path, "w", encoding="utf-8") as fh:
            json.dump(page_rows, fh, ensure_ascii=False, separators=(",", ":"))
        with open(cfg_path, "w", encoding="utf-8") as fh:
            json.dump(page_config, fh, ensure_ascii=False, separators=(",", ":"))
        with open(harness_path, "w", encoding="utf-8") as fh:
            fh.write(harness)
        proc = subprocess.run([node, harness_path, rows_path, cfg_path],
                              capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit("Node 对拍脚本执行失败:\n" + proc.stderr.strip()[:2000])
    for line in proc.stdout.splitlines():
        item = json.loads(line)
        kind, rid = item[0], str(item[1])
        row = rows_by_id[rid]
        cli_row = cli_by_id[rid]
        counts[kind] += 1
        if kind == "raw":
            c, js_val = item[2], item[3]
            want = ref_raw_url(row, c)
            cli_val = wool.raw_url(cli_row, c)
            if js_val != want or cli_val != want:
                errors.append(f"raw 不一致 #{rid} {c}: js={js_val!r} cli={cli_val!r} py={want!r}")
        elif kind == "install":
            c, js_val = item[2], item[3]
            want = ref_install_url(row, c)
            cli_val = wool.install_url(cli_row, c)
            if js_val != want or cli_val != want:
                errors.append(f"install 不一致 #{rid} {c}: js={js_val!r} cli={cli_val!r} py={want!r}")
        elif kind == "targets":
            sc, js_val = item[2], item[3]
            want = ref_targets(sc)
            if js_val != want:
                errors.append(f"targets 不一致 #{rid} {sc}: js={js_val} py={want}")
        elif kind == "sh":
            sc, tid, js_val = item[2], item[3], item[4]
            want = sh_url(ref_raw_url(row, sc), row["file"], src_type(sc), tid)
            cli_val = wool.sh_url(cli_row, sc, tid)
            if js_val != want or cli_val != want:
                errors.append(f"sh 不一致 #{rid} {sc}->{tid}: js={js_val!r} cli={cli_val!r} py={want!r}")
        elif kind == "conv":
            sc, tid, js_val = item[2], item[3], item[4]
            link = sh_url(ref_raw_url(row, sc), row["file"], src_type(sc), tid)
            want = sh_install(tid, link)
            cli_val = wool.sh_install(tid, link)
            if js_val != want or cli_val != want:
                errors.append(f"conv 不一致 #{rid} {sc}->{tid}: js={js_val!r} cli={cli_val!r} py={want!r}")
        if len(errors) >= 20:
            break

    expect_install = sum(len(r.get("avail") or []) for r in page_rows)
    if counts["raw"] != len(page_rows) * len(CLIENTS):
        errors.append(f"raw 对拍条数异常: {counts['raw']} != {len(page_rows) * len(CLIENTS)}")
    if counts["install"] != expect_install:
        errors.append(f"install 对拍条数异常: {counts['install']} != {expect_install}")
    if counts["sh"] != counts["conv"] or not counts["sh"]:
        errors.append(f"转换链对拍条数异常: sh={counts['sh']} conv={counts['conv']}")
    errors.extend(cli_convert_check(page_rows, cli_by_id))
    if errors:
        print("\n".join(errors[:30]), file=sys.stderr)
        return 1
    print(f"OK: 三实现链接对拍一致 raw {counts['raw']} / install {counts['install']} / "
          f"targets {counts['targets']} / sh {counts['sh']} / conv {counts['conv']} / 内联 JS 语法通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
