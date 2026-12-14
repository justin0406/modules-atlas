#!/usr/bin/env python3
"""校验解析与构建结果，防止上游格式变动导致空数据上线。"""
import json, sys, os

BASE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as f:
        return json.load(f)


def main():
    wool = load("rules.json")
    fk = load("rules-fk.json")
    packs = load("packs.json")
    urls_fix = {}
    if os.path.exists(os.path.join(BASE, "rules-urls.json")):
        urls_fix = load("rules-urls.json")

    errors = []
    if len(wool) < 600:
        errors.append(f"wool 条数异常: {len(wool)}")
    if len(fk) < 250:
        errors.append(f"ikeLee 条数异常: {len(fk)}")
    if len(packs) < 20:
        errors.append(f"合集条数异常: {len(packs)}")

    # 关键字段完整性
    for r in wool:
        if not r.get("file") or not r.get("part") or not any(
                r[c]["raw"] for c in ("Loon", "QuanX", "Surge", "Egern")):
            errors.append(f"wool 记录不完整: {r.get('name')}")
            break
    for r in fk:
        if not r.get("file") or not r.get("section") or not r.get("raw"):
            errors.append(f"ikeLee 记录不完整: {r.get('name')}")
            break

    with open(os.path.join(BASE, "index.html"), encoding="utf-8") as f:
        html = f.read()
    if "const DATA = " not in html or "const PACKS = " not in html:
        errors.append("index.html 未注入数据")
    if "__DATA__" in html or "__PACKS__" in html:
        errors.append("index.html 仍有未替换的占位符")

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"OK: wool {len(wool)} / ikeLee {len(fk)} / packs {len(packs)} / 链接修正 {len(urls_fix)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
