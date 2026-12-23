#!/usr/bin/env python3
"""把各来源模块归一为统一的「模块类型」，供页面分组 / 筛选使用。

页面不再按来源区分，来源只在每条模块介绍行首简注（由 build.py 写入 row["source"]）。
能直接对应的沿用上游原有分类；元数据不足的动态模块（QingRex / Son / yfamily）
按名称关键词补判，判不出的归入「功能增强」。

类型顺序固定，构建时按此顺序输出 rows。
"""
import re

TYPE_ORDER = ["去广告", "功能增强", "网络工具", "签到任务", "应用解锁", "面板", "管理工具"]

SOURCE_LABELS = {"w": "fmz200", "f": "ikeLee", "q": "Zenmefeishi", "x": "XinG9"}

# ikeLee（Loon）原有分组 → 统一类型
FK_TYPES = {
    "去广告": "去广告",
    "功能增强": "功能增强",
    "其他": "功能增强",
    "签到": "签到任务",
    "定时任务": "签到任务",
    "节点检测": "网络工具",
    "DNS": "网络工具",
    "订阅管理": "管理工具",
    "资源转换": "管理工具",
    "数据管理": "管理工具",
    "配置管理": "管理工具",
}

# ZenmoFeiShi/Qx 原有分类 → 统一类型
QX_TYPES = {
    "去广告净化": "去广告",
    "会员解锁": "应用解锁",
    "签到任务": "签到任务",
    "视频与工具": "功能增强",
}

# Son 的站点分类 → 统一类型（名称里更明确的信号会在 surge_type 里先行覆盖）
SON_TYPES = {
    "广告拦截": "去广告",
    "应用净化": "去广告",
    "应用解锁": "应用解锁",
    "网络工具": "网络工具",
    "规则分流": "网络工具",
    "脚本增强": "功能增强",
    "流媒体": "功能增强",
    "Apple 服务": "功能增强",
    "字幕翻译": "功能增强",
}

# 名称信号（按优先级排列）
TASK_RE = re.compile(r"签到|簽到|打卡|抢券|搶購|抢购|每日任务|通知任务|自动加入|自动签|自動簽|每日精选")
MGMT_RE = re.compile(r"box\s*js|sub[-\s]?store|script[-\s]?hub|配置管理", re.I)
AD_RE = re.compile(
    r"去广告|去廣告|净化|淨化|精简|精簡|no[-\s]?ad|adblock|remove\s*ads|removeads|startupads|ad\s*bye"
    r"|广告拦截|广告过滤|广告平台|广告联盟|广告过滤器|拦截httpdns|httpdns拦截",
    re.I,
)
PANEL_RE = re.compile(r"面板|看板|仪表盘")
UNLOCK_RE = re.compile(r"解锁|解鎖|unlock|会员|會員|svip|vip|premium|破解|crack", re.I)
UNLOCK_EXCLUDE_RE = re.compile(r"检测|檢測|测试|測試|测速|純淨度|纯净度|可用性", re.I)
NET_RE = re.compile(
    r"dns|节点|節點|测速|測速|连通|网络(?:信息|速度|测速|连通|工具|防火墙|面板|优化)"
    r"|流量|余量|分流|重定向|redirect|代理|proxy|网关|gateway|抓包|可用检测|纯净度|延迟|端口|路由|ip\s*检测|检测",
    re.I,
)


def wool_type(_row):
    """wool_scripts 是 App 去广告规则集，统一归入去广告。"""
    return "去广告"


def xingjiu_type(_row):
    """XinG9 目前全部为去广告插件（上游 tag=去广告）。"""
    return "去广告"


def fk_type(row):
    return FK_TYPES.get(row.get("section"), "功能增强")


def qx_type(row):
    return QX_TYPES.get(row.get("section"), "功能增强")


def surge_type(row):
    """Surge 模块库（QingRex / Son / yfamily / Hey-sayiwanna）的统一类型。"""
    site = row.get("site")
    category = row.get("category") or ""
    name = row.get("name") or ""

    if site == "Hey-sayiwanna":
        return "去广告"
    if site == "yfamily" and category == "面板":
        return "面板"

    # 名称里的明确信号优先于站点原有分类（Son 的脚本增强里混有大量签到脚本等）
    if TASK_RE.search(name):
        return "签到任务"
    if MGMT_RE.search(name):
        return "管理工具"
    if AD_RE.search(name):
        return "去广告"
    if PANEL_RE.search(name):
        return "面板"
    if UNLOCK_RE.search(name) and not UNLOCK_EXCLUDE_RE.search(name):
        return "应用解锁"

    if site == "Son":
        base = SON_TYPES.get(category, "功能增强")
        if base == "去广告":
            return "去广告"
        if NET_RE.search(name):
            return "网络工具"
        return base
    if site == "QingRex":
        return "网络工具" if NET_RE.search(name) else "功能增强"
    if site == "yfamily":
        return "功能增强"
    return "功能增强"
