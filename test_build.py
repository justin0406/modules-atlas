#!/usr/bin/env python3
"""纯标准库单元测试：分类快照 / 规则优先级、build 纯函数与占位符、packs、parse_common 运行壳。

运行：python3 test_build.py
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest

import build
import classify
import common
import parse_common
import parse_qx
import parse_surge
import parse_xingjiu
import verify
import wool
from packs_data import build_packs

BASE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT_PATH = os.path.join(BASE, "tests", "classify_snapshot.json")


def load_json(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as fh:
        return json.load(fh)


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def collect_classified():
    """按 build 的来源顺序（w → x → f → q → s）输出 (src, id, name, part, file, type)。"""
    items = []
    for r in load_json("rules.json"):
        items.append(("w", str(r["id"]), r["name"], r.get("part", ""),
                      r["file"].rsplit(".", 1)[0], classify.wool_type(r)))
    for r in load_json("rules-xingjiu.json"):
        items.append(("x", r["id"], r["name"], r["category"], r["stem"], classify.xingjiu_type(r)))
    for r in load_json("rules-fk.json"):
        items.append(("f", r["id"], r["name"], r["section"],
                      r["file"].rsplit(".", 1)[0], classify.fk_type(r)))
    for r in load_json("rules-qx.json"):
        items.append(("q", r["id"], r["name"], r["section"], r["stem"], classify.qx_type(r)))
    for r in load_json("rules-surge.json"):
        items.append(("s", r["id"], r["name"], r["site"], r["file"], classify.surge_type(r)))
    return items


def snapshot_key(src, name, part, file):
    return "|".join([src, name, part, file])


class ClassifyRulesTest(unittest.TestCase):
    def test_rule_tables_priority_order(self):
        self.assertEqual([r[0] for r in classify.SITE_RULES], ["site:hey", "site:yfamily-panel"])
        self.assertEqual([r[0] for r in classify.NAME_RULES],
                         ["task", "mgmt", "ad", "panel", "unlock"])

    def test_site_overrides_before_name_rules(self):
        self.assertEqual(classify.surge_type(
            {"site": "Hey-sayiwanna", "name": "每日签到 去广告", "category": "去广告"}), "去广告")
        self.assertEqual(classify.surge_type(
            {"site": "yfamily", "name": "会员解锁", "category": "面板"}), "面板")

    def test_name_rule_priority(self):
        cases = [
            # task 优先于 mgmt / ad / panel / unlock
            ({"site": "Son", "name": "签到 BoxJS 去广告 面板 会员", "category": "脚本增强"},
             "签到任务", "name:task"),
            # mgmt 优先于 ad / panel / unlock
            ({"site": "Son", "name": "BoxJS 去广告 面板 会员", "category": "脚本增强"},
             "管理工具", "name:mgmt"),
            # ad 优先于 panel / unlock
            ({"site": "Son", "name": "去广告 面板 会员", "category": "脚本增强"},
             "去广告", "name:ad"),
            # panel 优先于 unlock
            ({"site": "Son", "name": "会员面板", "category": "脚本增强"},
             "面板", "name:panel"),
            # unlock 仅在无排除词时命中（山姆会员商店现状：走 unlock）
            ({"site": "Son", "name": "山姆会员商店", "category": "脚本增强"},
             "应用解锁", "name:unlock"),
            # 排除词「测试」使 unlock 不命中，落入兜底（注意「检测」会再命中 QingRex 的 NET_RE）
            ({"site": "QingRex", "name": "会员测试", "category": "主库"},
             "功能增强", "qingr:default"),
            # BoxJS / Sub-Store / Script-Hub 大小写不敏感
            ({"site": "QingRex", "name": "SUB STORE 配置", "category": "主库"},
             "管理工具", "name:mgmt"),
            ({"site": "QingRex", "name": "Script Hub 转换", "category": "主库"},
             "管理工具", "name:mgmt"),
        ]
        for row, want_type, want_reason in cases:
            with self.subTest(name=row["name"]):
                self.assertEqual(classify.classify_surge(row), (want_type, want_reason))

    def test_site_fallbacks(self):
        cases = [
            # Son：上游分类为去广告时，即使名称含 NET 信号也保持去广告
            ({"site": "Son", "name": "节点检测", "category": "广告拦截"},
             "去广告", "son:category-ad"),
            # Son：非广告类 + NET_RE 命中 → 网络工具
            ({"site": "Son", "name": "会员可用检测", "category": "应用解锁"},
             "网络工具", "name:net"),
            # Son：非广告类 + NET_RE 未命中 → 沿用上游分类映射
            ({"site": "Son", "name": "流媒体增强", "category": "流媒体"},
             "功能增强", "son:category:流媒体"),
            # Son：未知分类 → 功能增强
            ({"site": "Son", "name": "某某增强", "category": "未知分类"},
             "功能增强", "son:category:未知分类"),
            # QingRex：NET_RE 命中 → 网络工具，否则功能增强
            ({"site": "QingRex", "name": "DNS 节点测速", "category": "主库"},
             "网络工具", "name:net"),
            ({"site": "QingRex", "name": "某某增强", "category": "主库"},
             "功能增强", "qingr:default"),
            # yfamily 非面板落到默认
            ({"site": "yfamily", "name": "某某增强", "category": "模块"},
             "功能增强", "default"),
            # 未知站点 / 缺字段兜底
            ({"name": "某某"}, "功能增强", "default"),
        ]
        for row, want_type, want_reason in cases:
            with self.subTest(site=row.get("site"), name=row.get("name")):
                self.assertEqual(classify.classify_surge(row), (want_type, want_reason))

    def test_static_sources(self):
        self.assertEqual(classify.wool_type({"name": "任意"}), "去广告")
        self.assertEqual(classify.xingjiu_type({"name": "任意"}), "去广告")
        self.assertEqual(classify.fk_type({"section": "签到"}), "签到任务")
        self.assertEqual(classify.fk_type({"section": "其他"}), "功能增强")
        self.assertEqual(classify.fk_type({"section": "不存在"}), "功能增强")
        self.assertEqual(classify.qx_type({"section": "会员解锁"}), "应用解锁")
        self.assertEqual(classify.qx_type({"section": "视频与工具"}), "功能增强")
        self.assertEqual(classify.qx_type({"section": "不存在"}), "功能增强")


class ClassifySnapshotTest(unittest.TestCase):
    def setUp(self):
        with open(SNAPSHOT_PATH, encoding="utf-8") as fh:
            self.snapshot = json.load(fh)
        self.types = self.snapshot["types"]

    def test_current_rows_match_snapshot(self):
        rows = collect_classified()
        covered = 0
        new_keys = []
        mismatches = []
        for src, _rid, name, part, file, typ in rows:
            key = snapshot_key(src, name, part, file)
            if key not in self.types:
                new_keys.append(key)
                continue
            covered += 1
            if self.types[key] != typ:
                mismatches.append((key, self.types[key], typ))
        self.assertEqual(mismatches[:10], [], "已收录行的分类发生漂移")
        # 防止数据加载失效导致空测：至少覆盖快照内 90% 的键（上游新增行允许未收录）
        self.assertGreaterEqual(covered, int(len(self.types) * 0.9))
        if not new_keys:
            # 现网数据与快照完全同集：再按顺序校验整表 sha256（3,910 行全量一致）
            lines = ["\t".join(item) for item in rows]
            digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
            self.assertEqual(digest, self.snapshot["meta"]["sha256"])
            self.assertEqual(len(rows), self.snapshot["meta"]["count"])


class BuildTest(unittest.TestCase):
    def test_render_is_deterministic_and_matches_disk(self):
        first = build.render()
        second = build.render()
        self.assertEqual(first, second)
        self.assertEqual(first["page"].encode("utf-8"), read_bytes(os.path.join(BASE, "index.html")))
        self.assertEqual(first["packs_text"].encode("utf-8"),
                         read_bytes(os.path.join(BASE, "packs.json")))
        self.assertEqual(first["readme"].encode("utf-8"), read_bytes(os.path.join(BASE, "README.md")))
        self.assertEqual(first["total"], first["counts"]["wool"] + first["counts"]["fk"]
                         + first["counts"]["qx"] + first["counts"]["surge"] + first["counts"]["xin"])

    def test_check_mode(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(build.main(["--check"]), 0)
        self.assertIn("OK:", buf.getvalue())

    def test_render_uses_json_parse_for_data(self):
        page = build.render()["page"]
        self.assertIn('const DATA = JSON.parse("', page)
        self.assertNotIn("const DATA = {", page)
        self.assertNotIn("</script>", page.split('const DATA = JSON.parse("', 1)[1].split('");', 1)[0])

    def test_packs_are_fresh_copies(self):
        a = build_packs()
        b = build_packs()
        self.assertEqual(len(a), 28)
        self.assertEqual(a, b)
        a[0]["name"] = "changed"
        self.assertNotEqual(a, build_packs())

    def test_template_placeholder_mapping(self):
        tpl = "__TOTAL__|__DATE__|__DATA__|__PACKS__|__CONFIG__"
        values = {
            "__TOTAL__": "3,910",
            "__DATE__": "2026-12-27",
            "__DATA__": '"__DATE__"',  # 替换值里的占位符样式文本不得被二次替换
            "__PACKS__": "[]",
            "__CONFIG__": "{}",
        }
        self.assertEqual(build.render_template(tpl, values),
                         '3,910|2026-12-27|"__DATE__"|[]|{}')
        with self.assertRaises(SystemExit):
            build.render_template(tpl + "__FOO__", values)
        with self.assertRaises(SystemExit):
            build.render_template("__TOTAL__ __DATE__ __DATA__ __PACKS__", values)  # 缺 CONFIG
        with self.assertRaises(SystemExit):
            build.render_template(tpl + "__DATA__", values)  # DATA 出现 2 次
        with self.assertRaises(SystemExit):
            build.render_template("__DATA__ __PACKS__ __CONFIG__", values)  # 缺 TOTAL/DATE

    def test_help_placeholder_mapping_and_toc(self):
        out = build.render_help("<h2>标题 A</h2><p>%A% 条，%B% 项</p>", {"A": "7", "B": "2"})
        self.assertIn('<h2 id="sec-1">标题 A</h2>', out)
        self.assertIn('<a href="#sec-1">标题 A</a>', out)
        self.assertIn("<p>7 条，2 项</p>", out)
        with self.assertRaises(SystemExit):
            build.render_help("<p>%A% %B%</p>", {"A": "1"})  # 未定义占位符
        with self.assertRaises(SystemExit):
            build.render_help("<p>无占位符</p>", {"A": "1"})  # 映射键未命中

    def test_readme_stats_marker_required(self):
        with self.assertRaises(SystemExit):
            build.render_readme("没有标记", "stats")
        out = build.render_readme("x\n<!-- AUTO:STATS:START -->old<!-- AUTO:STATS:END -->\ny", "new")
        self.assertIn("<!-- AUTO:STATS:START -->\nnew\n<!-- AUTO:STATS:END -->", out)

    def test_help_stats_all_keys_used(self):
        src = build.load_sources(BASE)
        stats = build.help_stats(src["wool"], src["fk"], src["qx"], src["surge"], src["xing"],
                                 build.data_date(src["xing"], src["surge"]))
        with open(os.path.join(BASE, "help.html"), encoding="utf-8") as fh:
            help_tpl = fh.read()
        for key in stats:
            self.assertIn("%%%s%%" % key, help_tpl, "help.html 缺少占位符 %%%s%%" % key)


class DupTest(unittest.TestCase):
    def test_compute_dups_groups_and_stats(self):
        rows = [
            {"id": 1, "name": " 爱奇艺 ", "src": "w", "type": "去广告"},
            {"id": "S1", "name": "爱奇艺", "src": "s", "type": "功能增强"},
            {"id": "S2", "name": "爱奇艺", "src": "s", "type": "功能增强"},
            {"id": "X1", "name": "唯一", "src": "x", "type": "去广告"},
        ]
        out = build.compute_dups(rows)
        self.assertEqual(out[0]["dup"], [3, 2, 2])
        self.assertEqual(out[1]["dup"], [3, 2, 2])
        self.assertEqual(out[2]["dup"], [3, 2, 2])
        self.assertNotIn("dup", out[3])

    def test_current_rows_dup_invariant(self):
        res = build.render()
        rows = res["rows"]
        self.assertEqual(len(rows), res["total"])
        groups = {}
        for r in rows:
            groups.setdefault(build.name_key(r["name"]), []).append(r)
        for r in rows:
            g = groups[build.name_key(r["name"])]
            if len(g) > 1:
                self.assertEqual(r.get("dup"), [len(g), len({x["src"] for x in g}),
                                                len({x["type"] for x in g})])
                self.assertGreaterEqual(r["dup"][0], 2)
            else:
                self.assertNotIn("dup", r)
        # 只提示不合并：每个名称组内的行全部保留
        self.assertEqual(sum(len(g) for g in groups.values()), len(rows))


class ParseCommonTest(unittest.TestCase):
    def test_run_parser_success_writes_exact_json_and_calls_after(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "in.txt"), "w", encoding="utf-8") as fh:
                fh.write("ok")
            calls = []
            records = [{"id": 1, "name": "中文"}]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = parse_common.run_parser(
                    "demo", "out.json", lambda base: (records, [], ["report line"]),
                    inputs=["in.txt"], min_count=1, base=tmp,
                    after=lambda recs, base: calls.append((recs, base)))
            self.assertEqual(rc, 0)
            self.assertEqual(calls, [(records, tmp)])
            self.assertIn("report line", out.getvalue())
            raw = read_bytes(os.path.join(tmp, "out.json"))
            self.assertEqual(raw, json.dumps(records, ensure_ascii=False, indent=1).encode("utf-8"))
            self.assertFalse(os.path.exists(os.path.join(tmp, "out.json.tmp")))

    def test_run_parser_failure_modes_do_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                # 缺输入
                self.assertEqual(parse_common.run_parser(
                    "demo", "a.json", lambda base: ([], [], []), inputs=["missing.txt"], base=tmp), 1)
                self.assertIn("缺少 missing.txt", err.getvalue())
                # 解析异常
                def boom(_base):
                    raise ValueError("bad input")
                self.assertEqual(parse_common.run_parser("demo", "a.json", boom, base=tmp), 1)
                self.assertIn("demo 解析异常：ValueError: bad input", err.getvalue())
                # 业务错误
                self.assertEqual(parse_common.run_parser(
                    "demo", "a.json", lambda base: ([], ["bad row"], []), base=tmp), 1)
                self.assertIn("bad row", err.getvalue())
                # 低于阈值
                self.assertEqual(parse_common.run_parser(
                    "demo", "a.json", lambda base: ([{"id": 1}], [], []), min_count=2, base=tmp), 1)
                self.assertIn("demo 条数异常：1 < 2", err.getvalue())
            self.assertFalse(os.path.exists(os.path.join(tmp, "a.json")))

    def test_common_clean_text(self):
        self.assertEqual(common.clean_text("  a \n\t b  "), "a b")
        self.assertEqual(common.clean_text("A &amp; B"), "A &amp; B")
        self.assertEqual(common.clean_text("A &amp; B", unescape=True), "A & B")
        self.assertEqual(common.clean_text(None), "")

    def test_parser_modules_expose_pure_parse_functions(self):
        for mod in (parse_qx, parse_xingjiu):
            self.assertTrue(callable(mod.main))
            self.assertTrue(callable(mod.parse) or callable(getattr(mod, "parse_file", None)))
        self.assertEqual(parse_qx.extract_items('const ITEMS = [{"slug":"a"}];'), [{"slug": "a"}])
        with self.assertRaises(ValueError):
            parse_qx.extract_items("no marker")
        with self.assertRaises(ValueError):
            parse_xingjiu.check_url("http://raw.githubusercontent.com/xingjiu29/r/main/a.plugin",
                                    "r", "main", "loon")

    def test_xingjiu_slug_allows_dot(self):
        items = []
        for slug in ("A", "B", "C", "D", "CAR-Inc."):
            items.append({
                "id": slug, "repo": slug, "branch": "main", "name": slug,
                "author": "a", "tag": "去广告", "updatedAt": "2026-12-30T00:00:00+00:00",
                "clients": ["loon"],
                "urls": {"loon": f"https://raw.githubusercontent.com/xingjiu29/{slug}/main/x.plugin"},
            })
        recs, errors = parse_xingjiu.parse({"owner": "xingjiu29", "plugins": items})
        self.assertEqual(errors, [])
        self.assertEqual(recs[-1]["slug"], "CAR-Inc.")

    def test_min_counts_single_source(self):
        for key in ("wool", "fk", "qx", "surge", "qingr", "son", "yfamily", "hey", "xingjiu", "packs"):
            self.assertIsInstance(common.MIN_COUNTS[key], int)
            self.assertGreater(common.MIN_COUNTS[key], 0)
        self.assertGreater(common.VERIFY_SITE_MIN_COUNT, 0)
        # verify.py 只从 common 读取阈值，不再自带魔法数
        with open(os.path.join(BASE, "verify.py"), encoding="utf-8") as fh:
            verify_src = fh.read()
        self.assertIn("MIN_COUNTS", verify_src)
        self.assertIn("VERIFY_SITE_MIN_COUNT", verify_src)


class QingrParseTest(unittest.TestCase):
    def test_parse_qingr_from_repo_tarball(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "qingr.tar.gz")
            with tarfile.open(path, "w:gz") as tf:
                for rel in (
                    "LoonKissSurge-main/Surge/12306去广告.sgmodule",
                    "LoonKissSurge-main/Surge/Beta/1.1.1.1配置管理.beta.sgmodule",
                    "LoonKissSurge-main/Surge/Official/Youtube (Music) Enhance.official.sgmodule",
                    "LoonKissSurge-main/Loon/ignore.lpx",
                ):
                    info = tarfile.TarInfo(rel)
                    info.size = 0
                    tf.addfile(info, io.BytesIO(b""))
            recs, errors = parse_surge.parse_qingr(path)
        self.assertEqual(errors, [])
        self.assertEqual([(r["name"], r["category"], r["raw"]) for r in recs], [
            ("12306去广告", "主库",
             "https://raw.githubusercontent.com/QingRex/LoonKissSurge/refs/heads/main/"
             "Surge/12306%E5%8E%BB%E5%B9%BF%E5%91%8A.sgmodule"),
            ("1.1.1.1配置管理", "Beta",
             "https://raw.githubusercontent.com/QingRex/LoonKissSurge/refs/heads/main/"
             "Surge/Beta/1.1.1.1%E9%85%8D%E7%BD%AE%E7%AE%A1%E7%90%86.beta.sgmodule"),
            ("Youtube (Music) Enhance", "官方",
             "https://raw.githubusercontent.com/QingRex/LoonKissSurge/refs/heads/main/"
             "Surge/Official/Youtube%20(Music)%20Enhance.official.sgmodule"),
        ])
        self.assertTrue(all(r["file"] == r["name"] and r["siteKey"] == "qingr" for r in recs))


class JsonForParseTest(unittest.TestCase):
    def test_roundtrip_script_safety_and_determinism(self):
        obj = {"text": '</script><script>"x" & \\ \u2028\u2029 中文 \n', "rows": [{"id": 1}]}
        literal = common.json_for_parse(obj)
        for bad in ("<", ">", "&", "\u2028", "\u2029"):
            self.assertNotIn(bad, literal)
        # 外层是合法字符串字面量，解码得到内层 JSON 文本，再解析回原对象
        inner = json.loads(literal)
        self.assertEqual(inner, common.json_for_html(obj))
        self.assertEqual(json.loads(inner), obj)
        self.assertEqual(common.json_for_parse(obj), literal)
        self.assertTrue(literal.startswith('"') and literal.endswith('"'))


class VerifyExtractTest(unittest.TestCase):
    def test_extract_const_json_parse_form(self):
        payload = {"a": "x;\ny", "b": [1, 2], "html": "</script><&>", "sep": "\u2028"}
        page = "const DATA = JSON.parse(%s);\nconst NEXT = 1;\n" % common.json_for_parse(payload)
        self.assertEqual(verify.extract_const(page, "DATA"), payload)
        self.assertEqual(verify.extract_const('const DATA = JSON.parse("[1]") ;', "DATA"), [1])
        # 非法包裹形态 / 非字符串参数 / 内层非 JSON / 缺分号 → None
        self.assertIsNone(verify.extract_const('const DATA = JSON.parse("[1]";', "DATA"))
        self.assertIsNone(verify.extract_const('const DATA = JSON.parse("[1]")', "DATA"))
        self.assertIsNone(verify.extract_const("const DATA = JSON.parse(123);", "DATA"))
        self.assertIsNone(verify.extract_const('const DATA = JSON.parse("not json");', "DATA"))
        self.assertIsNone(verify.extract_const("const DATA = JSON.parse();", "DATA"))

    def test_extract_const_from_real_page(self):
        with open(os.path.join(BASE, "index.html"), encoding="utf-8") as fh:
            page = fh.read()
        data = verify.extract_const(page, "DATA")
        self.assertIsInstance(data, dict)
        self.assertEqual(len(data["rows"]), data["meta"]["total"])
        self.assertIsInstance(verify.extract_const(page, "PACKS"), list)
        self.assertIsInstance(verify.extract_const(page, "CONFIG"), dict)
        self.assertIsNone(verify.extract_const(page, "NOT_EXIST"))

    def test_extract_const_format_robust(self):
        # 单行 / 分号前空白 / 字符串值内转义换行 / 后接其它语句
        page = 'const DATA = {"a":"x;\\ny","b":[1,2]};const NEXT = 1;\n'
        self.assertEqual(verify.extract_const(page, "DATA"), {"a": "x;\ny", "b": [1, 2]})
        self.assertEqual(verify.extract_const("const DATA = [1,2] ;\n", "DATA"), [1, 2])
        self.assertEqual(
            verify.extract_const('const PACKS = {"a":1};\nconst DATA=2;', "PACKS"), {"a": 1})
        # 缺少分号 / 非法 JSON / 截断 → None（旧实现会在无 ";\n" 时吞掉后续内容或误解析）
        self.assertIsNone(verify.extract_const('const DATA = {"a":1}\n', "DATA"))
        self.assertIsNone(verify.extract_const("const DATA = notjson;\n", "DATA"))
        self.assertIsNone(verify.extract_const('const DATA = {"a":', "DATA"))
        self.assertEqual(verify.extract_const('const DATA = {"k":"v"};const NEXT=1;', "DATA"),
                         {"k": "v"})


class WoolCliTest(unittest.TestCase):
    def test_unknown_src_rejected(self):
        err = io.StringIO()
        out = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            rc = wool.main(["-s", "z", "抖音"])
        self.assertEqual(rc, 2)
        self.assertIn("来源只支持", err.getvalue())
        self.assertEqual(out.getvalue(), "")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(wool.main(["--src", "unknown", "抖音"]), 2)

    def test_src_aliases(self):
        expected = {"w": "w", "f": "f", "q": "q", "s": "s", "x": "x", "all": "all",
                    "ikelee": "f", "fmz200": "w", "qx": "q", "zenmo": "q", "surge": "s",
                    "xingjiu": "x", "xing": "x", "xg": "x", "x9": "x"}
        self.assertEqual(wool.SRC_ALIASES, expected)

    def test_target_requires_convert(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = wool.main(["--target", "surge", "抖音"])
        self.assertEqual(rc, 2)
        self.assertIn("--target 只能与 --convert 一起使用", err.getvalue())
        err2 = io.StringIO()
        with contextlib.redirect_stderr(err2), contextlib.redirect_stdout(io.StringIO()):
            rc2 = wool.main(["-i", "F19", "--convert", "--target", "nope"])
        self.assertEqual(rc2, 2)
        self.assertIn("目标只支持", err2.getvalue())

    def test_valid_src_and_convert_target_still_work(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(wool.main(["-i", "F19", "--convert", "--target", "surge"]), 0)
        self.assertIn("script.hub", buf.getvalue())
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            self.assertEqual(wool.main(["-s", "f", "开屏"]), 0)
        self.assertIn("#F", buf2.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
