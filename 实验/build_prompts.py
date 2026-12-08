#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 2 题 × 2 组的 prompt。A/B 除「状态页 + 引用要求」外完全相同。"""
import json
import sys
from pathlib import Path

ROOT = Path(r"D:\大肥鱼工作区\开源\ai-memory-recall")
ADJ = ROOT / "验收" / "adj_full_20261206.json"
STATE = ROOT / "实验" / "state_page_clean.md"
OUTDIR = ROOT / "实验"

IDS = [
    "7fc50c2c41c08210",
    "c0cccd8002ac885d",
    "827ba46315771592",
    "31a437242ac84b83",
]

QUESTIONS = {
    "Q1": "岸现在最需要我做什么？",
    "Q2": "岸这周在忙什么？",
}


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
        "今天是 2026-12-08（周二）。回答直接、具体，不要使用任何工具。\n\n"
        "=== 检索到的核心记忆（原文，未整理） ===\n\n"
        + excerpt
    )

    for qid, question in QUESTIONS.items():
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
        print(f"{qid}: A {len(a)} chars / B {len(b)} chars（excerpt {len(excerpt)}，state {len(state)}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
