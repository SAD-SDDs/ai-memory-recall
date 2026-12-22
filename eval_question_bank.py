#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_question_bank.py —— 用岸真实问句评测集跑 decide.judge（默认开 rerank 三件）。"""

import argparse
import json
import sys

import decide as D

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def run(adj, bank_path, rerank=None, verbose=True):
    with open(adj, encoding="utf-8") as f:
        sections = json.load(f).get("sections", [])
    with open(bank_path, encoding="utf-8") as f:
        bank = json.load(f)
    questions = bank["questions"]

    rows = []
    n = {"support": 0, "support_ok": 0, "support_gold": 0,
         "insufficient": 0, "insufficient_ok": 0,
         "crosstalk": 0, "crosstalk_ok": 0}
    for item in questions:
        q = item["question"]
        cat = item["category"]
        res = D.judge(q, sections, rerank=rerank)
        verdict = res.get("verdict", "")
        sids = {s.get("id") for s in res.get("support", [])}
        gold_ids = set(item.get("gold_ids") or [])
        n[cat] = n.get(cat, 0) + 1
        if cat == "support":
            ok = verdict == "SUPPORT"
            gold_hit = bool(sids & gold_ids)
            n["support_ok"] += ok
            n["support_gold"] += gold_hit
        elif cat == "insufficient":
            ok = verdict == "INSUFFICIENT"
            gold_hit = None
            n["insufficient_ok"] += ok
        else:  # crosstalk：只要不判 SUPPORT 就算挡住
            ok = verdict != "SUPPORT"
            gold_hit = None
            n["crosstalk_ok"] += ok
        quote = ""
        if res.get("support"):
            quote = (res["support"][0].get("quote") or "").replace("\n", " ")[:90]
        rows.append({"id": item["id"], "category": cat, "question": q,
                     "verdict": verdict, "ok": ok, "gold_hit": gold_hit,
                     "sids": sorted(sids), "quote": quote})

    total_ok = n["support_ok"] + n["insufficient_ok"] + n["crosstalk_ok"]
    total = len(questions)
    summary = (f"共 {total} 题：SUPPORT 判对 {n['support_ok']}/{n['support']}"
               f"（引到金标段 {n['support_gold']}/{n['support']}） | "
               f"INSUFFICIENT 判对 {n['insufficient_ok']}/{n['insufficient']} | "
               f"串改挡住 {n['crosstalk_ok']}/{n['crosstalk']} | "
               f"总判对 {total_ok}/{total}")
    if verbose:
        print(f"语料 {len(sections)} 段，问句集 {len(questions)} 条"
              f"（{bank.get('name', '')}），rerank={rerank or '默认(全开)'}")
        print("=" * 88)
        for r in rows:
            mark = "OK" if r["ok"] else "FAIL"
            extra = ""
            if r["category"] == "support":
                extra = " gold=" + ("Y" if r["gold_hit"] else "N")
            print(f"{str(r['id']):>2} {mark} {r['category']:<12} {r['question']}  -> {r['verdict']}{extra}")
            if not r["ok"] or (r["category"] == "support" and not r["gold_hit"]):
                print(f"     引: {r['quote']}")
        print("=" * 88)
        print(summary)
    return rows, n, summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("adj", nargs="?", default="验收/adj_full_20261206.json")
    ap.add_argument("--bank", default="验收/questions_bank_lead_20261216.json")
    ap.add_argument("--no-alias", action="store_true")
    ap.add_argument("--no-metadata", action="store_true")
    ap.add_argument("--no-recency", action="store_true")
    args = ap.parse_args()
    cfg = None
    if args.no_alias or args.no_metadata or args.no_recency:
        cfg = {"alias": not args.no_alias, "metadata": not args.no_metadata,
               "recency": not args.no_recency}
    run(args.adj, args.bank, rerank=cfg)
