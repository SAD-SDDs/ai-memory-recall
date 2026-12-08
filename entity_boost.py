#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""entity_boost.py —— 实体 boost：只重排，不扩充候选。

实验边界（2026-12-08 与岸/GPT 定的）：
  · 候选集合固定：boost 只加在已参与打分的段落上，不新增、不删除段落；
  · 只改排序，不碰判定层（decide.py 的 verdict 不受影响）；
  · query 无实体时不加分——这类样本应保持与基线完全一致的顺序；
  · 每条 query 单独记录前后名次，分别统计提升 / 压低 / 无变化。

实体词典是手写的、可审计的。来源：240 段语料的标题主题（机械臂、漫画、暗黑地牢…），
只收语料里真实出现的名字。词典外的一律不算实体——宁缺勿滥，不猜。

借 Mem0 读路径的 entity boost 思路：实体命中只作为排序信号，不改变召回集合，
也不作为「事实成立」的证据。
"""

import sys

import calibrate as C
import decide as D

# 规范名 → 别名列表。长词优先匹配（「理解漫画」先于「漫画」）。
ENTITY_DICT = {
    "机械臂": ["机械臂"],
    "漫画": ["漫画"],
    "理解漫画": ["理解漫画"],
    "暗黑地牢": ["暗黑地牢", "Darkest Dungeon"],
}

_PER_HIT = 0.04   # 每命中一个实体加多少
_CAP = 0.12       # 封顶（三个实体）


def extract_entities(text):
    """按词典抽出文本里的实体集合。长词优先，已被长词占用的字符不再匹配短词。"""
    if not text:
        return set()
    pairs = [(alias, canon) for canon, aliases in ENTITY_DICT.items() for alias in aliases]
    pairs.sort(key=lambda x: -len(x[0]))
    taken = [False] * len(text)
    found = set()
    for alias, canon in pairs:
        start = 0
        while True:
            i = text.find(alias, start)
            if i < 0:
                break
            if not any(taken[i:i + len(alias)]):
                found.add(canon)
                for j in range(i, i + len(alias)):
                    taken[j] = True
            start = i + 1
    return found


def entity_bonus(q_entities, s_entities, per=_PER_HIT, cap=_CAP):
    """query 与段落共有几个实体，就给多少个 per；无实体或零交集中性。"""
    if not q_entities:
        return 0.0
    return min(cap, per * len(q_entities & s_entities))


def rank(question, sections, boost=True, per=_PER_HIT, cap=_CAP, return_scores=False):
    """全量打分排序（与 search.py 同一套余弦 + 标题加权），可选叠加实体 boost。

    返回 (scored, q_entities)：scored 是 [(score, section)] 的完整列表（已降序），
    q_entities 是问句里抽到的实体集合（无实体时为空集）。
    """
    qv, _ = D.unit_vec(D.tokens(question))
    q_plain = question
    for f in D.QUESTION_NEG:
        q_plain = q_plain.replace(f, "")
    q_chars = D.content_chars(q_plain)
    q_ents = extract_entities(question)

    scored = []
    for s in sections:
        body = s.get("text", "")
        if not body:
            continue
        full = (s.get("title", "") + "。\n" + body).strip()
        sv, _ = D.unit_vec(D.tokens(full))
        base = C.cosine(qv, sv)
        title_chars = D.content_chars(s.get("title", ""))
        bonus = min(0.25, 0.05 * len(q_chars & title_chars))
        eb = entity_bonus(q_ents, extract_entities(full), per, cap) if boost else 0.0
        scored.append((base + bonus + eb, s))
    scored.sort(key=lambda x: -x[0])
    return scored, q_ents


if __name__ == "__main__":
    # 快速冒烟：python entity_boost.py 邻接表.json "机械臂能抓东西了吗"
    import json
    adj = json.load(open(sys.argv[1], encoding="utf-8"))
    secs = adj.get("sections", [])
    q = sys.argv[2]
    out, ents = rank(q, secs)
    print("query 实体：", ents or "（无）")
    for i, (score, s) in enumerate(out[:5], 1):
        print("#%d %.3f %s | %s" % (i, score, s.get("id", "")[:8], s.get("title", "")[:30]))
