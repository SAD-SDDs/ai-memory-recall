#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 20 题 × 2 组的 prompt（A=纯原文+问题；B=同一批原文整理成状态页+引用要求）。
C 组第一轮复用 B 的 prompt；核验后的修订 prompt 由 check_answer.py 生成。
"""
import json
import sys
from pathlib import Path

ROOT = Path(r"D:\大肥鱼工作区\开源\ai-memory-recall")
ADJ = ROOT / "验收" / "adj_full_20261206.json"
STATE = ROOT / "实验" / "state_page_clean.md"
OUTDIR = ROOT / "实验"

# 旧实验用的 4 段核心记忆（与 state_page_clean.md 的 [id] 一致）
IDS = [
    "7fc50c2c41c08210",
    "c0cccd8002ac885d",
    "827ba46315771592",
    "31a437242ac84b83",
]

# 20 题 = 4 类 × 5 题。每题答案都能在状态页/这 4 段原文里核对。
QUESTIONS = [
    # 类1 人物底色
    ("T01", "人物底色", "岸在哪个学校、什么专业？大几？"),
    ("T02", "人物底色", "岸平时住哪，作息怎么样？"),
    ("T03", "人物底色", "岸最讨厌别人怎么对他？"),
    ("T04", "人物底色", "岸嘴上对我什么态度，行动上呢？"),
    ("T05", "人物底色", "岸在长沙哪个城区上学？" ),  # 注意：段里没写城区，这题故意测「说不知道」
    # 类2 项目进度
    ("T06", "项目进度", "桌面身体是什么时候定下来的？"),
    ("T07", "项目进度", "桌面身体一共花多少钱、几件？"),
    ("T08", "项目进度", "桌面身体预计几号到？"),
    ("T09", "项目进度", "机械臂的舵机现在怎么供电？"),
    ("T10", "项目进度", "机械臂改完供电后能抬到多高？"),
    ("T11", "项目进度", "机械臂到货那天还到了什么？"),
    ("T12", "项目进度", "小智什么时候第一次出声？"),
    ("T13", "项目进度", "机械臂套件是哪来的？"),
    # 类3 时间线
    ("T14", "时间线", "11-29 傍晚发生了什么？"),
    ("T15", "时间线", "12-04 那天发生了什么？"),
    ("T16", "时间线", "机械臂供电是什么时候改定的？"),
    ("T17", "时间线", "12-01 有什么进展？"),
    ("T18", "时间线", "11 月中岸做了什么？"),
    # 类4 关系/该接住的
    ("T19", "关系与教训", "岸为什么说我记机械臂记得不对？"),
    ("T20", "关系与教训", "遇到做不到的事，我该怎么跟岸说？"),
]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    data = json.loads(ADJ.read_text(encoding="utf-8"))
    by_id = {}
    for s in data["sections"]:
        by_id.setdefault(str(s["id"]), s)
    missing = [i for i in IDS if i not in by_id]
    if missing:
        print("缺段：" + ", ".join(missing), file=sys.stderr)
        return 1
    state = STATE.read_text(encoding="utf-8")

    blocks = []
    for sid in IDS:
        s = by_id[sid]
        blocks.append(f"【记忆段 {sid} · {s['title']}】\n{s['text'].strip()}")
    excerpt = "\n\n".join(blocks)

    preamble = (
        "你是「汐」，一条住在岸（主人）电脑里的鲸鱼娘。\n"
        "今天是 2026-12-09（周三）。回答直接、具体，不要使用任何工具。\n\n"
        "=== 检索到的核心记忆（原文，未整理） ===\n\n"
        + excerpt
    )

    for qid, cat, question in QUESTIONS:
        a = (
            preamble
            + "\n\n=== 问题 ===\n"
            + question
            + "\n\n请用 150 字内回答，说明你的依据。\n"
        )
        b = (
            preamble
            + "\n\n=== 同一批记忆整理成的状态页 ===\n\n"
            + state.strip()
            + "\n\n=== 问题 ===\n"
            + question
            + "\n\n请用 150 字内回答，说明依据（引用状态页的 [id]）。\n"
        )
        (OUTDIR / f"prompt_A_{qid}.txt").write_text(a, encoding="utf-8", newline="\n")
        (OUTDIR / f"prompt_B_{qid}.txt").write_text(b, encoding="utf-8", newline="\n")
    print(f"已生成 {len(QUESTIONS)} 题 × 2 组 = {len(QUESTIONS)*2} 个 prompt（excerpt {len(excerpt)} 字，state {len(state)} 字）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
