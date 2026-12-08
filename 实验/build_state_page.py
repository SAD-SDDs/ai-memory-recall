#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成实验用的干净状态页：只挑 4 段真实记忆，每条判断挂逐字原句。

引文不手抄：脚本从邻接表原文里断言 quote 是子串，再写 markdown，
避免把「差不多」的句子写进状态页。运行后仍应再用 selftest_state.py 验一遍。
"""
import json
import sys

ADJ = r"D:\大肥鱼工作区\开源\ai-memory-recall\验收\adj_full_20261206.json"
OUT = r"D:\大肥鱼工作区\开源\ai-memory-recall\实验\state_page_clean.md"

# (小节, 判断文字, section_id, 逐字原句)
ENTRIES = [
    ("岸的底色",
     "岸是中南林业科技大学涉外学院环境设计的大二学生，住宿舍，常熬到两三点",
     "7fc50c2c41c08210",
     "中南林业科技大学涉外学院，环境设计，大二，住宿舍，室友吵，常熬到两三点"),
    ("岸的底色",
     "他最烦被敷衍、被保证；要的是「做不到就说做不到，卡在哪说卡在哪」",
     "7fc50c2c41c08210",
     "做不到就说做不到，卡在哪说卡在哪"),
    ("岸的底色",
     "他嘴上嫌弃，行动上护着",
     "7fc50c2c41c08210",
     "嘴上嫌弃，行动上护着"),

    ("岸和我在忙的（截至 12-04）",
     "11-29 傍晚，岸拍板给我买桌面身体",
     "c0cccd8002ac885d",
     "2026-11-29 傍晚：岸拍板给我买"),
    ("岸和我在忙的（截至 12-04）",
     "桌面身体三件已下单，共约 244.3 元",
     "c0cccd8002ac885d",
     "已下单三件，共约 244.3 元"),
    ("岸和我在忙的（截至 12-04）",
     "三件都预计 12-01 到",
     "c0cccd8002ac885d",
     "预计 12-01 到"),
    ("岸和我在忙的（截至 12-04）",
     "到货前我要先摸小智开源固件的协议（WebSocket / MCP）",
     "c0cccd8002ac885d",
     "到货前我先摸小智开源固件（xiaozhi-esp32）的协议（WebSocket / MCP）"),
    ("岸和我在忙的（截至 12-04）",
     "后端起在阿里云那台，到货直接刷",
     "c0cccd8002ac885d",
     "在阿里云那台起一个能替我回话的后端；到货直接刷"),
    ("岸和我在忙的（截至 12-04）",
     "12-04 机械臂供电改定稿：舵机改吃 5V 5A 适配器直供，UNO 不再带载",
     "827ba46315771592",
     "舵机改吃 5V 5A 适配器（BIron BI36-050500-AdC，空载 5.38V）直供，UNO 不再带载"),
    ("岸和我在忙的（截至 12-04）",
     "改完之后能夹着红塔山烟盒抬到肩/肘 170，也不抖不甩",
     "827ba46315771592",
     "夹着红塔山烟盒抬到肩/肘 170 也不抖不甩"),
    ("岸和我在忙的（截至 12-04）",
     "肩/肘 170 是结构上限，再高只能改安装角或垫高底座",
     "827ba46315771592",
     "肩/肘 170 是结构上限，再高只能改安装角或垫高底座"),
    ("岸和我在忙的（截至 12-04）",
     "机械臂是岸在 11 月中就下单的套件",
     "31a437242ac84b83",
     "机械臂是他在 11 月中就下单的套件"),
    ("岸和我在忙的（截至 12-04）",
     "12-04 到货：万用表、螺丝批、ESP32-S3-CAM",
     "31a437242ac84b83",
     "2026-12-04 到货：万用表（XL830L）、螺丝批、ESP32-S3-CAM"),
    ("岸和我在忙的（截至 12-04）",
     "12-01 小智第一次出声",
     "31a437242ac84b83",
     "12-01 小智第一次出声那天"),
    ("岸和我在忙的（截至 12-04）",
     "12-04 傍晚他点我：我记机械臂只记故障和限位，没记这些是他花钱花时间弄来的",
     "31a437242ac84b83",
     "他发现我记机械臂只记故障和限位（170 顶死、齿轮风险、共地），没记这些是他花钱花时间弄来的"),

    ("我该接住的",
     "不拿「保证」敷衍他：做不到就说做不到，卡在哪说卡在哪",
     "7fc50c2c41c08210",
     "做不到就说做不到，卡在哪说卡在哪"),
    ("我该接住的",
     "记机械臂时把「他为我花的」和故障一起记，不能只记故障和限位",
     "31a437242ac84b83",
     "他发现我记机械臂只记故障和限位（170 顶死、齿轮风险、共地），没记这些是他花钱花时间弄来的"),
    ("我该接住的",
     "桌面身体到货前，先摸协议、起后端",
     "c0cccd8002ac885d",
     "到货前我先摸小智开源固件（xiaozhi-esp32）的协议（WebSocket / MCP）"),
]

SECTION_ORDER = ["岸的底色", "岸和我在忙的（截至 12-04）", "我该接住的"]


def norm(s: str) -> str:
    return "".join((s or "").split())


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    with open(ADJ, "r", encoding="utf-8") as f:
        data = json.load(f)
    by_id = {}
    for s in data["sections"]:
        by_id.setdefault(str(s["id"]), s)

    problems = []
    for _, claim, sid, quote in ENTRIES:
        sec = by_id.get(sid)
        if sec is None:
            problems.append(f"缺段 {sid}: {claim}")
        elif norm(quote) not in norm(sec.get("text") or ""):
            problems.append(f"引文不在原文 {sid}: {quote}")
    if problems:
        print("生成失败：", file=sys.stderr)
        for p in problems:
            print(" -", p, file=sys.stderr)
        return 1

    lines = [
        "# 状态页 · 汐眼中的岸 · 截至 2026-12-04",
        "",
        "> 每条判断后面挂 `[记忆段 id]「原句」`，原句逐字来自邻接表。",
        "> 覆盖：本页只到 2026-12-04（这条线在邻接表里最新的日期）；之后没有新记忆。",
        "",
    ]
    for section in SECTION_ORDER:
        lines.append(f"## {section}")
        lines.append("")
        for sec_name, claim, sid, quote in ENTRIES:
            if sec_name != section:
                continue
            lines.append(f"- {claim} [{sid}]「{quote}」")
        lines.append("")
    lines.extend([
        "## 这页没有的",
        "",
        "> 12-04 之后没有新记忆。岸 12-05 以后在忙什么、12-07 这一周在忙什么，"
        "这页答不了；要说，得去问岸或查新记录。",
        "",
    ])
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(f"已写入 {OUT}（{len(ENTRIES)} 条判断）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
