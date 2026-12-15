# 规则快查 · 代理工具模块索引

[![同步上游规则](https://github.com/justin0406/proxy-rule-quickref/actions/workflows/sync-upstream.yml/badge.svg)](https://github.com/justin0406/proxy-rule-quickref/actions/workflows/sync-upstream.yml)

在线使用：**https://justin0406.github.io/proxy-rule-quickref/**

把两个开源规则库整理成可搜索的索引页：按应用名找到对应模块，直接安装，或用 Script-Hub 转成别的客户端格式。

| 来源 | 条数 | 支持的客户端 |
|---|---:|---|
| [fmz200/wool_scripts](https://github.com/fmz200/wool_scripts) | 735 | Loon / QuanX / Surge / Egern |
| [fkingikelee/fkikelee](https://github.com/fkingikelee/fkikelee) | 275 | Loon |

合计 1010 条，另有 28 项整包 / 依赖（去广告合集、Cookie、BoxJS、Script-Hub 等）。

## 功能

- **搜索**：应用名、模块文件名、备注、序号（`133` / `F19`）都能搜
- **筛选**：来源（全部 / fmz200 / ikeLee）、客户端（Surge / Loon / Egern / QuanX）、分类
- **一键安装**：按当前客户端生成对应导入链接
- **⇄ 多端转换**：通过 Script-Hub 转成 Surge / Egern / Loon / Stash / Shadowrocket
- **整包页**：合集、前置依赖、转换器模块

> 转换依赖 Script-Hub：目标 App 需先安装对应模块（页面「整包 / 合集」页有入口）。`script.hub` 是本地拦截的假域名，普通浏览器打不开属于正常现象。QuanX 只能作为转换来源，不能作为目标。加密私有 `.lpx`（没有可读 `#!` 头）无法转换；本库 ikeLee 的 275 条插件已逐条校验，全部为明文。

## 自动同步

每天 **02:17（北京时间）** GitHub Actions 会拉取两份上游清单，重新解析、构建并校验（`verify.py`：wool ≥600、ikeLee ≥250）。只有内容有变化才提交，Pages 自动重建；也可以在 Actions 页手动运行「同步上游规则」。

## 命令行

```sh
./wool 抖音                  # 两个来源一起搜
./wool -s f 开屏             # 只搜 ikeLee（支持备注匹配）
./wool -c surge 知乎        # 只看 Surge 可用条目
./wool -i 133               # 按序号
./wool -i F19 --convert     # 输出 Script-Hub 转换安装链
./wool --pack               # 整包 / 依赖
./wool --list               # 分类统计
```

## 目录

```
index.html        单文件快查页（可直接打开或部署）
rules.json        fmz200 数据
rules-fk.json     ikeLee 数据
packs.json        整包 / 依赖
parse.py          解析 fmz200 README-RULE.md
parse_fk.py       解析 ikeLee README.md
common.py         共享常量与安装 / 转换链接构造
resolve.py        HEAD 实测上游文件名并生成 rules-urls.json
rules-urls.json   实测文件名修正表（构建与 CLI 优先使用）
build.py          生成 index.html / packs.json
verify.py         数据完整性校验
template.html     页面模板
help.html         「使用须知」内容
wool.py / wool    CLI
.github/workflows/sync-upstream.yml   每日同步
```

## 手动更新

```sh
curl -sL https://raw.githubusercontent.com/fmz200/wool_scripts/main/README-RULE.md -o README-RULE.md
curl -sL https://raw.githubusercontent.com/fkingikelee/fkikelee/main/README.md -o README-fkikelee.md
python3 parse.py && python3 parse_fk.py && python3 build.py && python3 verify.py
```

## 说明

- 本仓库只做索引与链接生成，不托管任何规则文件；模块内容与版权归上游作者所有。
- 规则可能失效或误杀；部分应用（抖音、今日头条、豆瓣信息流、银行类等）上游明确无法完全去广告。
- wool_scripts 作者要求不要在中国大陆平台传播其内容，请遵守上游要求。
- 使用后果自负。
