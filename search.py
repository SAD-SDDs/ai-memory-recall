#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""search.py —— 薄封装：只查询、只返回候选，不改排序、不改阈值、不碰判定。

它是 decide.py 用到的同一套排序（余弦 + 标题加权），单独拎出来给「按需检索」用。
保证这里返回的候选顺序和 decide.py 内部第一轮排序一致，否则判定层的证据对不上号。

返回每段：id / source / title / text / score / rank

用法：
    python search.py 邻接表.json "我 2026-03 有没有搬家" --top 5
    python search.py 邻接表.json "..." --json
"""

import argparse
import json
import sys

import calibrate as C
import decide as D
import rerank as R


def rank(question, sections, top_k=5, rerank=None):
    """与 decide._judge_single 的检索排序一致（余弦 + 标题 + 主题/标签 + 最近提及）。"""
    cfg = R.resolve(rerank)
    q_norm = R.alias_text(question, cfg)
    qv, _ = D.unit_vec(D.tokens(q_norm))
    q_plain = q_norm
    for f in D.QUESTION_NEG:
        q_plain = q_plain.replace(f, "")
    q_chars = D.content_chars(q_plain)
    anchor = R.corpus_anchor(sections) if cfg.get("recency", True) else None

    scored = []
    for s in sections:
        body = s.get("text", "")
        if not body:
            continue
        full = (s.get("title", "") + "。\n" + body).strip()
        full_norm = R.alias_text(full, cfg)
        sv, _ = D.unit_vec(D.tokens(full_norm))
        base = C.cosine(qv, sv)
        title_chars = D.content_chars(R.alias_text(s.get("title", ""), cfg))
        bonus = min(0.25, 0.05 * len(q_chars & title_chars))
        meta_bonus = R.metadata_bonus(q_chars, s, D.content_chars, cfg)
        rec_bonus = R.recency_bonus(s, anchor, cfg)
        scored.append((base + bonus + meta_bonus + rec_bonus, s))
    scored.sort(key=lambda x: -x[0])
    return scored[:top_k]


def search(question, sections, top_k=5, rerank=None):
    out = []
    for i, (score, s) in enumerate(rank(question, sections, top_k, rerank=rerank), 1):
        out.append({
            "rank": i,
            "id": s.get("id", ""),
            "source": s.get("source", ""),
            "title": s.get("title", ""),
            "text": s.get("text", ""),
            "score": round(score, 4),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adj")
    ap.add_argument("query")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-alias", action="store_true")
    ap.add_argument("--no-metadata", action="store_true")
    ap.add_argument("--no-recency", action="store_true")
    a = ap.parse_args()

    sections = json.load(open(a.adj, encoding="utf-8")).get("sections", [])
    cfg = {"alias": not a.no_alias, "metadata": not a.no_metadata, "recency": not a.no_recency}
    res = search(a.query, sections, a.top, rerank=cfg)

    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0

    print("查询：%s" % a.query)
    print("-" * 60)
    for r in res:
        print("#%d  %.3f  %s" % (r["rank"], r["score"], r["id"]))
        print("     %s | %s" % (r["source"], r["title"]))
        print("     %s" % r["text"][:120].replace("\n", " "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
