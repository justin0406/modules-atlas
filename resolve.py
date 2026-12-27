#!/usr/bin/env python3
"""实测每条规则的真实文件名，修正上游 README 里的大小写/路径错误。

上游偶尔出现同一模块在不同端文件名大小写不一致、或 README 写的路径与实际文件不符。
做法：并发 HEAD 探测，404 时尝试常见大小写变体，命中的写入 rules-urls.json，
构建时优先使用；全部失败则记为失效条目（不阻断，但会打印）。

用法：
  python3 resolve.py [--limit N]                   全量探测并写回 rules-urls.json（人工）
  python3 resolve.py --only-new [--report]         只探测尚无修正记录的 id；--report 只输出报告不写回

输出：rules-urls.json  {"88": {"Q": "csdn"}, ...}  键为客户端首字母
周级活性 workflow 以 `--only-new --report` 运行，只读不提交，不影响每日同步。
"""
import json, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = 20
WORKERS = 6
CLIENTS = ("Loon", "QuanX", "Surge", "Egern")
MAX_BROKEN_RATIO = 0.2
URL_FIX_PATH = os.path.join(BASE, "rules-urls.json")


def variants(stem):
    out = [stem]
    for v in (stem.lower(), stem.upper(), stem[:1].upper() + stem[1:].lower(),
              stem[:1].lower() + stem[1:], stem.replace("-", ""), stem.replace("_", "")):
        if v not in out:
            out.append(v)
    return out


def probe(url, retries=4):
    """返回 200 / 404 等确认状态 / -1（网络异常、限流或重试后仍失败）。

    403/429 多为限流/风控而非资源确认失效，与 5xx、超时一样归入 -1 网络异常，
    避免把 GitHub 限流误判成永久失效。
    """
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "modules-atlas"})
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) or e.code >= 500:
                time.sleep(1.5 * (i + 1))
                continue
            return e.code
        except Exception:  # noqa: BLE001
            time.sleep(1.2 * (i + 1))
    return -1


def swap_stem(url, stem):
    head, _, last = url.rpartition("/")
    name, dot, ext = last.rpartition(".")
    return f"{head}/{stem}.{ext}"


def resolve_one(r):
    """探测单行。全部状态都在局部变量里，线程安全；返回 (id, fixes, broken, unknowns, probes)。"""
    fixes, broken, unknowns = {}, [], []
    probes = 0
    for c in CLIENTS:
        url = r[c]["raw"]
        if not url:
            continue
        probes += 1
        code = probe(url)
        if code == 200:
            continue
        stem = url.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        fixed = None
        for alt in variants(stem)[1:]:
            if probe(swap_stem(url, alt)) == 200:
                fixed = alt
                break
        if fixed:
            fixes[c[0]] = fixed
        elif code != -1:
            broken.append((c, url, code))
        else:
            unknowns.append((c, url))
    return r["id"], fixes, broken, unknowns, probes


def atomic_write(path, obj):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def load_existing():
    if not os.path.exists(URL_FIX_PATH):
        return {}
    with open(URL_FIX_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    report = "--report" in argv
    only_new = "--only-new" in argv
    limit = None
    if "--limit" in argv:
        i = argv.index("--limit")
        try:
            limit = int(argv[i + 1])
            if limit <= 0:
                raise ValueError
        except (IndexError, ValueError):
            print("--limit 需要正整数", file=sys.stderr)
            return 2

    all_rows = json.load(open(os.path.join(BASE, "rules.json"), encoding="utf-8"))
    existing = load_existing()
    rows = all_rows
    skipped = 0
    if only_new:
        rows = [r for r in rows if str(r["id"]) not in existing]
        skipped = len(all_rows) - len(rows)
    if limit:
        rows = rows[:limit]

    fixes, broken, unknown = {}, [], []
    total_probes = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for rid, fx, bk, uk, probes in ex.map(resolve_one, rows):
            total_probes += probes
            if fx:
                fixes[str(rid)] = fx
            for c, u, code in bk:
                broken.append((rid, c, code, u))
            for c, u in uk:
                unknown.append((rid, c, u))

    if report:
        print("上游链接活性抽查报告（--only-new --report：只读，不写回 rules-urls.json）"
              if only_new else "上游链接活性报告（--report：只读，不写回 rules-urls.json）")
    print(f"探测 {len(rows)} 条（{total_probes} 个链接），修正 {len(fixes)} 条，"
          f"确认失效 {len(broken)} 条，网络异常未判定 {len(unknown)} 条")
    if only_new:
        print(f"已按 --only-new 跳过 rules-urls.json 中已有修正记录的 {skipped} 条")
    shown = 100 if report else 15
    for rid, c, code, u in broken[:shown]:
        print(f"  失效 #{rid} {c} {code} {u}")
    if len(broken) > shown:
        print(f"  ……其余 {len(broken) - shown} 条确认失效未逐条列出")
    for rid, fx in list(fixes.items())[:10]:
        print(f"  修正 #{rid} {fx}")
    for rid, c, u in unknown[:10]:
        print(f"  网络异常 #{rid} {c} {u}")
    if len(unknown) > 10:
        print(f"  ……其余 {len(unknown) - 10} 条网络异常未逐条列出")

    # 先按「失效链接数 / 探测链接总数」校验，再决定是否写回；异常时绝不覆盖 rules-urls.json。
    bad_ratio = len(broken) / total_probes if total_probes else 0.0
    if bad_ratio > MAX_BROKEN_RATIO:
        print(f"失效比例过高（{len(broken)}/{total_probes} = {bad_ratio:.1%}），"
              "疑似上游结构变动，未写入 rules-urls.json", file=sys.stderr)
        return 1

    if report:
        if fixes:
            print("发现可自动修正项；确认后请人工运行 python3 resolve.py --only-new 写回 rules-urls.json")
        if broken:
            print("存在确认失效链接；请人工核对后运行 resolve.py 更新 rules-urls.json", file=sys.stderr)
        if fixes or broken:
            return 1
        return 0

    # --only-new 只覆盖新探测到的 id，写回时保留既有修正，避免丢历史记录。
    output = {**existing, **fixes} if only_new else fixes
    atomic_write(URL_FIX_PATH, output)
    print(f"已写入 rules-urls.json（共 {len(output)} 条修正记录）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
