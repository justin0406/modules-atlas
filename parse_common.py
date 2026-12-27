#!/usr/bin/env python3
"""五个 parse_*.py 共用的运行壳：输入检查、异常包装、条数阈值、原子写盘与退出码。

各解析脚本只保留自身格式解析与摘要输出；阈值统一取自 common.MIN_COUNTS。
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))


def write_json(path, records):
    """与历史 json.dump(..., ensure_ascii=False, indent=1) 字节一致；先写临时文件再原子替换。"""
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(records, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def run_parser(name, out, parse_fn, *, inputs=None, min_count=0, missing_hint=None,
               base=BASE, after=None):
    """执行解析器并按需写盘，返回退出码。

    parse_fn(base) -> (records, errors, report_lines)
      records: 写入 out 的数据；errors 非空时不写盘并返回 1；report_lines 打印到 stdout。
    inputs: 需预先检查存在性的输入文件名；为 None 时由 parse_fn 自行处理缺失。
    after: 写盘成功后的回调 after(records, base)，例如 parse.py --csv。
    """
    if inputs:
        for filename in inputs:
            if not os.path.exists(os.path.join(base, filename)):
                hint = missing_hint or "缺少 %s，请先下载上游快照" % filename
                print(hint, file=sys.stderr)
                return 1
    try:
        records, errors, report = parse_fn(base)
    except Exception as exc:  # noqa: BLE001 - 上游格式异常统一转换为可读报错与退出码 1
        print("%s 解析异常：%s: %s" % (name, type(exc).__name__, exc), file=sys.stderr)
        return 1
    errors = list(errors)
    if min_count and len(records) < min_count:
        errors.append("%s 条数异常：%d < %d" % (name, len(records), min_count))
    for line in report:
        print(line)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    write_json(os.path.join(base, out), records)
    if after is not None:
        after(records, base)
    return 0
