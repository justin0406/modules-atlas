# 规则快查 · 代理工具模块索引

[![同步上游规则](https://github.com/justin0406/modules-atlas/actions/workflows/sync-upstream.yml/badge.svg)](https://github.com/justin0406/modules-atlas/actions/workflows/sync-upstream.yml)

在线使用：**https://justin0406.github.io/modules-atlas/**

把代理规则库、Surge 模块库与 XinG9 插件库整理成可搜索的索引页：全部模块按统一的「模块类型」分组和筛选，来源只在模块介绍中简注；按应用名找到对应模块，直接安装，或用 Script-Hub 转成别的客户端格式。

<!-- AUTO:STATS:START -->
| 来源 | 条数 | 支持的客户端 |
|---|---:|---|
| [fmz200/wool_scripts](https://github.com/fmz200/wool_scripts) | 735 | Loon / QuanX / Surge / Egern |
| [fkingikelee/fkikelee](https://github.com/fkingikelee/fkikelee) | 275 | Loon |
| [ZenmoFeiShi/Qx](https://github.com/ZenmoFeiShi/Qx) | 61 | QuanX（60 条 `.snippet` 重写规则 + 1 条纯定时任务） |
| [QingRex/LoonKissSurge](https://github.com/QingRex/LoonKissSurge) | 506 | Surge / Egern（主库 / Beta / 官方） |
| [Son](https://son.zhiaon.top)（Surge Modules 索引） | 1869 | Surge / Egern（广告拦截、网络工具、脚本增强等） |
| [yfamily](https://yfamilys.com/surge) | 422 | Surge / Egern（模块与面板） |
| [Hey-sayiwanna/Surge-Modules](https://github.com/Hey-sayiwanna/Surge-Modules) | 13 | Surge / Egern（去广告） |
| [XinG9](https://xingjiu29.github.io/XinG9/)（杏九の仓库） | 35 | Loon / Surge / QuanX（Loon 35、Surge 21、QuanX 16） |

合计 3916 条，另有 28 项整包 / 依赖（去广告合集、Cookie、BoxJS、Script-Hub 等）。
<!-- AUTO:STATS:END -->

## 功能

- **搜索**：应用名、模块类型、文件名、作者、备注、序号（`133` / `F19` / `Q1` / `S1` / `X1`）都能搜；搜索结果的介绍行同时带类型与来源
- **按类型区分**：类型（去广告 / 功能增强 / 网络工具 / 签到任务 / 应用解锁 / 面板 / 管理工具）+ 客户端（Surge / Loon / Egern / QuanX）；默认按类型分组，来源不再单独筛选或显示徽标，只在每条模块介绍行首简注「来源 xxx」
- **同应用提示**：构建期按应用名（折叠空白、忽略大小写）分组，同应用多条时行内标注「同应用 N 条（跨类型）」，弹层列出其它同应用条目的编号 / 名称 / 来源 / 类型并可点击切换；只做提示，不自动合并或删除任何来源
- **一键安装**：按当前客户端生成对应导入链接；Zenmefeishi 选 QuanX 时走 `add-resource` 原生导入，带定时任务的脚本可在 ⇄ 弹层复制定时任务行；Surge 模块可选 Surge / Egern 直接安装；XinG9 按插件实际提供的端安装（Loon 走 nsloon 官方链接、Surge 走 `install-module`、QuanX 走 `add-resource`），未提供的端显示「仅 …」
- **⇄ 多端转换**：通过 Script-Hub 转成 Surge / Egern / Loon / Stash / Shadowrocket，QX 规则以 `qx-rewrite` 作为转换来源，Surge 模块以 `surge-module` 转 Loon / Stash / Shadowrocket；XinG9 按可用端自动选定 `loon-plugin` / `surge-module` / `qx-rewrite`，另带 `.list` 分流链接的条目可在弹层复制
- **整包页**：合集、前置依赖、转换器模块；平铺展示，来源标注在介绍行

> 转换依赖 Script-Hub：目标 App 需先安装对应模块（页面「整包 / 合集」页有入口）。`script.hub` 是本地拦截的假域名，普通浏览器打不开属于正常现象。QuanX 只能作为转换来源，不能作为目标。加密私有 `.lpx`（没有可读 `#!` 头）无法转换；本库 ikeLee 的全部插件已逐条校验，全部为明文。

## 自动同步

每天 **02:17（北京时间）** GitHub Actions 会拉取各上游清单/站点快照（含 ZenmoFeiShi/Qx、QingRex/LoonKissSurge（git 归档）、son.zhiaon.top、yfamilys.com/surge、Hey-sayiwanna/Surge-Modules、xingjiu29.github.io/XinG9/data/plugins.json），重新解析、构建并校验，提交前还会跑 `test_links.py` 做 Python / 前端 JS / CLI 三实现链接对拍。README 上方的来源与条数统计由 `build.py` 自动重写，随之一起提交；只有内容有变化才提交，Pages 自动重建。也可以在 Actions 页手动运行「同步上游规则」。

每周一 **11:23（北京时间）** 另有一个独立的只读 workflow「上游链接活性抽查」：运行 `resolve.py --only-new --report` 探测尚无修正记录的链接，把确认失效/可修正清单写到运行摘要（不写回 `rules-urls.json`、不提交，也不影响每日同步）。确认需要写回时人工运行 `python3 resolve.py --only-new`。`rules.csv` 默认不再生成，需要本地查看时运行 `python3 parse.py --csv`。

## 命令行

```sh
./wool 抖音                  # 全部来源一起搜
./wool -s f 开屏             # 只搜 ikeLee（支持备注匹配）
./wool -s q 滴滴             # 只搜 ZenmoFeiShi/Qx
./wool -s s 抖音             # 只搜 Surge 模块库
./wool -s x 星巴克           # 只搜 XinG9（杏九；-s xingjiu 亦可）
./wool -i S1 --convert      # Surge 模块转 Loon / Stash / Shadowrocket
./wool -i X1 --convert      # XinG9 插件按可用端转其他客户端
./wool -c surge 知乎        # 只看 Surge 可用条目
./wool -i 133               # 按序号
./wool -i F19 --convert     # 输出 Script-Hub 转换安装链
./wool -i Q1 --convert      # QX 规则转其他端（Surge / Egern / Loon / Stash / Shadowrocket）
./wool --pack               # 整包 / 依赖
./wool --list               # 分类统计
```

## 目录

```
index.html        单文件快查页（可直接打开或部署）
rules.json        fmz200 数据
rules-fk.json     ikeLee 数据
rules-qx.json     ZenmoFeiShi/Qx 数据
rules-surge.json  Surge 模块库数据（QingRex / Son / yfamily / Hey-sayiwanna）
rules-xingjiu.json XinG9 数据（杏九の仓库）
packs.json        整包 / 依赖
parse.py          解析 fmz200 README-RULE.md
parse_fk.py       解析 ikeLee README.md
parse_qx.py       解析 ZenmoFeiShi/Qx 站点页内嵌 ITEMS（qx.html）
parse_surge.py    解析 qingr.tar.gz / son.json / yfamily.html / hey.tar.gz
parse_xingjiu.py  解析 XinG9 的 data/plugins.json（xingjiu.json）
parse_common.py   五个 parse_*.py 共用的运行壳（输入检查、条数阈值、原子写盘）
common.py         共享常量、阈值与安装 / 转换链接构造
classify.py       统一模块类型分类规则（去广告 / 功能增强 / 网络工具 / 签到任务 / 应用解锁 / 面板 / 管理工具）
resolve.py        HEAD 实测上游文件名并生成 rules-urls.json（人工；周级 workflow 以 --only-new --report 只读抽查）
rules-urls.json   实测文件名修正表（构建与 CLI 优先使用）
packs_data.py     整包 / 合集 / 依赖静态数据（28 项）
build.py          render() 纯函数生成 index.html / packs.json / README.md 统计；--check 校验产物一致性
verify.py         数据完整性校验
test_links.py     链接 / 安装 / 转换三实现（Python / 前端 JS / CLI）黄金对拍（需 Node）
test_build.py     分类规则 / 全量快照、构建纯函数与占位符、解析壳单测（纯标准库）
tests/classify_snapshot.json  现网全量分类快照（3,910 行，防分类规则漂移）
template.html     页面模板
help.html         「使用须知」内容
wool.py / wool    CLI
.github/workflows/sync-upstream.yml   每日同步
.github/workflows/liveness.yml        每周链接活性只读抽查
.github/workflows/ci.yml              只读 CI（verify + 链接对拍）
```

## 手动更新

```sh
curl -sL https://raw.githubusercontent.com/fmz200/wool_scripts/main/README-RULE.md -o README-RULE.md
curl -sL https://raw.githubusercontent.com/fkingikelee/fkikelee/main/README.md -o README-fkikelee.md
curl -sL https://raw.githubusercontent.com/ZenmoFeiShi/Qx/main/docs/index.html -o qx.html
curl -sL https://codeload.github.com/QingRex/LoonKissSurge/tar.gz/refs/heads/main -o qingr.tar.gz
curl -sL -H 'User-Agent: Mozilla/5.0' -H 'Accept: application/json' https://son.zhiaon.top/data/modules.json -o son.json
curl -sL https://yfamilys.com/surge -o yfamily.html
curl -sL https://codeload.github.com/Hey-sayiwanna/Surge-Modules/tar.gz/refs/heads/main -o hey.tar.gz
curl -sL https://xingjiu29.github.io/XinG9/data/plugins.json -o xingjiu.json
python3 parse.py && python3 parse_fk.py && python3 parse_qx.py && python3 parse_surge.py && python3 parse_xingjiu.py && python3 build.py && python3 verify.py
```

## 说明

- 本仓库只做索引与链接生成，不托管任何规则文件；模块内容与版权归上游作者所有。
- ZenmoFeiShi/Qx 规则由上游站点发布（<https://zenmofeishi.github.io/Qx/>），本库只解析其 JSON 索引并复用同款导入参数；QX 源转其他客户端通过 Script-Hub 完成。
- Surge 模块库来自 <https://github.com/QingRex/LoonKissSurge>、<https://son.zhiaon.top>、<https://yfamilys.com/surge>、<https://github.com/Hey-sayiwanna/Surge-Modules>；本库只做索引与链接生成，不托管模块内容。
- XinG9（杏九の仓库，<https://xingjiu29.github.io/XinG9/>）的插件索引取自其 `data/plugins.json`；Loon 复用作者同款官方导入链，Surge / QuanX 使用页面生成的通用导入链接，插件与脚本版权归原作者所有。
- `https://magicrule.pages.dev` 目前仅提供 AdGuard 规则（无 Surge 模块），未纳入本索引。
- 规则可能失效或误杀；部分应用（抖音、今日头条、豆瓣信息流、银行类等）上游明确无法完全去广告。
- wool_scripts 作者要求不要在中国大陆平台传播其内容，请遵守上游要求。
- 使用后果自负。
