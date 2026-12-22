# -*- coding: utf-8 -*-
"""64题诊断：Top20 排名+分解、SUPPORT 归因事实、Crosstalk Oracle 对照。"""
import json, math, os, sys
from collections import Counter
import calibrate as C
import decide as D
import rerank as R

ADJ = "验收/adj_full_20261206.json"
BANK = "验收/questions_bank_lead_20261216.json"
OUT = "验收/诊断-20261216"
os.makedirs(OUT, exist_ok=True)

raw = json.load(open(ADJ, encoding="utf-8"))["sections"]
seen = set()
sections = []
for s in raw:
    sid = s.get("id") or (str(s.get("title", "")) + "\0" + str(s.get("text", ""))[:80])
    if sid in seen:
        continue
    seen.add(sid)
    sections.append(s)
bank = json.load(open(BANK, encoding="utf-8"))["questions"]
cfg = R.resolve(None)


def full_text(s):
    return (s.get("title", "") + "。\n" + s.get("text", "")).strip()


# ---- BM25（原始词面，无别名/无元数据/无时间） ----
def build_bm25(sections):
    docs = []
    df = Counter()
    total_len = 0
    for s in sections:
        toks = D.tokens(full_text(s))
        tc = Counter(toks)
        docs.append((s, tc, len(toks)))
        total_len += len(toks)
        for t in tc:
            df[t] += 1
    N = len(docs) or 1
    avgdl = total_len / N or 1.0
    return docs, df, N, avgdl


DOCS_BM, DF_BM, N_BM, AVGDL_BM = build_bm25(sections)


def bm25_rank(question, top_k=20):
    qts = D.tokens(question)
    k1, b = 1.5, 0.75
    scored = []
    for s, tc, dl in DOCS_BM:
        sc = 0.0
        for t in qts:
            f = tc.get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (N_BM - DF_BM[t] + 0.5) / (DF_BM[t] + 0.5))
            sc += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / AVGDL_BM))
        scored.append((sc, s))
    scored.sort(key=lambda x: -x[0])
    return [{"rank": i, "score": sc, "id": s["id"], "source": s.get("source", ""),
             "title": s.get("title", "")} for i, (sc, s) in enumerate(scored[:top_k], 1)]


# ---- 当前加分排序（与 decide._judge_single 的检索排序一致） ----
def boosted_rank(question, top_k=20, cfg_override=None):
    cfg = R.resolve(cfg_override)
    qv, _ = D.unit_vec(D.tokens(question))
    q_plain = R.alias_text(question, cfg)
    for f in D.QUESTION_NEG:
        q_plain = q_plain.replace(f, "")
    q_chars = D.content_chars(q_plain)
    anchor = R.corpus_anchor(sections) if cfg.get("recency", True) else None
    rows = []
    for s in sections:
        body = s.get("text", "")
        if not body:
            continue
        full = full_text(s)
        sv, _ = D.unit_vec(D.tokens(full))
        cos = C.cosine(qv, sv)
        ab = R.alias_bonus(question, full, cfg)
        th = len(q_chars & D.content_chars(R.alias_text(s.get("title", ""), cfg)))
        tb = min(0.25, 0.05 * th)
        mb = R.metadata_bonus(q_chars, s, D.content_chars, cfg)
        rb = R.recency_bonus(s, anchor, cfg)
        rows.append({"id": s["id"], "source": s.get("source", ""), "title": s.get("title", ""),
                     "total": cos + ab + tb + mb + rb, "cosine": cos, "alias_bonus": ab,
                     "title_hits": th, "title_bonus": tb, "meta_bonus": mb,
                     "recency_bonus": rb})
    rows.sort(key=lambda x: -x["total"])
    for i, r in enumerate(rows[:top_k], 1):
        r["rank"] = i
        r["score"] = r["total"]
    return rows[:top_k]


def rank_of(items, gold):
    for it in items:
        if it["id"] in gold:
            return it["rank"]
    return None


# ---- 逐题导出 ----
lines = []
rankings_json = []
support_facts = []
crosstalk_facts = []

for item in bank:
    qid, cat, q = item["id"], item["category"], item["question"]
    gold = set(item.get("gold_ids") or [])
    bm = bm25_rank(q, 20)
    bo = boosted_rank(q, 20)
    jr = D.judge(q, sections, rerank=cfg)
    bm_gold_rank = rank_of(bm, gold) if gold else None
    bo_gold_rank = rank_of(bo, gold) if gold else None
    gold_top = [it for it in bo if it["id"] in gold]
    support_ids = [x.get("id") for x in jr.get("support", [])]
    gold_ok = bool(set(support_ids) & gold) if gold else None
    rec = {"id": qid, "category": cat, "question": q, "gold_ids": sorted(gold),
           "bm25_gold_rank": bm_gold_rank, "boosted_gold_rank": bo_gold_rank,
           "verdict": jr.get("verdict"), "support_ids": support_ids,
           "support_quotes": [x.get("quote", "") for x in jr.get("support", [])],
           "gold_in_support": gold_ok, "bm25_top20": bm, "boosted_top20": bo}
    rankings_json.append(rec)

    lines.append("=" * 100)
    lines.append("Q%02d [%s] %s" % (qid, cat, q))
    if gold:
        lines.append("  gold_ids=%s | gold_rank: BM25=%s boosted=%s | verdict=%s gold_in_support=%s" %
                     (sorted(gold), bm_gold_rank, bo_gold_rank, jr.get("verdict"), gold_ok))
        for g in gold:
            s = next((x for x in sections if x["id"] == g), None)
            if s:
                lines.append("  GOLD %s %s | %s" % (s["id"], s.get("source", ""), s.get("title", "")))
    else:
        lines.append("  verdict=%s" % jr.get("verdict"))
    lines.append("  -- BM25 Top20 --")
    for r in bm:
        mark = "*" if r["id"] in gold else " "
        lines.append("  %s%s %s id=%s | %s | %s" % (mark, r["rank"], round(r["score"], 4), r["id"], r["source"], r["title"]))
    lines.append("  -- Boosted Top20 (cos+alias+title+meta+rec) --")
    for r in bo:
        mark = "*" if r["id"] in gold else " "
        lines.append("  %s%s tot=%s cos=%s ali=%s title_hits=%s title_bonus=%s meta=%s rec=%s id=%s | %s | %s" % (
            mark, r["rank"], round(r["total"], 4), round(r["cosine"], 4), round(r["alias_bonus"], 4),
            r["title_hits"], round(r["title_bonus"], 4), round(r["meta_bonus"], 4), round(r["recency_bonus"], 4),
            r["id"], r["source"], r["title"]))
    lines.append("  -- judge support --")
    for x in jr.get("support", []):
        lines.append("  support id=%s sim=%s quote=%s" % (x.get("id"), x.get("sim"), x.get("quote", "")))
    for x in jr.get("conflict", []):
        lines.append("  conflict id=%s sim=%s quote=%s why=%s" % (x.get("id"), x.get("sim"), x.get("quote", ""), x.get("why", "")))
    for x in jr.get("notes", []):
        lines.append("  note id=%s quote=%s why=%s" % (x.get("id"), x.get("quote", ""), x.get("why", "")))
    lines.append("")

    if cat == "support" and (jr.get("verdict") != "SUPPORT" or not gold_ok):
        support_facts.append({
            "id": qid, "question": q, "gold_ids": sorted(gold),
            "bm25_gold_rank": bm_gold_rank, "boosted_gold_rank": bo_gold_rank,
            "gold_top": gold_top,
            "verdict": jr.get("verdict"), "support_ids": support_ids,
            "support_quotes": [x.get("quote", "") for x in jr.get("support", [])],
            "conflict_quotes": [(x.get("id"), x.get("quote", ""), x.get("why")) for x in jr.get("conflict", [])],
            "notes": [(x.get("id"), x.get("quote", ""), x.get("why")) for x in jr.get("notes", [])],
            "considered": jr.get("considered", []),
        })
    if cat == "crosstalk":
        gold_sections = [s for s in sections if s["id"] in gold]
        oracle = D.judge(q, gold_sections, rerank=cfg) if gold_sections else None
        crosstalk_facts.append({
            "id": qid, "question": q, "gold_ids": sorted(gold),
            "bm25_gold_rank": bm_gold_rank, "boosted_gold_rank": bo_gold_rank,
            "actual_top5": bo[:5],
            "verdict": jr.get("verdict"),
            "support_ids": support_ids,
            "support_quotes": [x.get("quote", "") for x in jr.get("support", [])],
            "oracle_verdict": oracle.get("verdict") if oracle else None,
            "oracle_support_quotes": [x.get("quote", "") for x in oracle.get("support", [])] if oracle else [],
            "oracle_conflict_quotes": [(x.get("id"), x.get("quote", ""), x.get("why")) for x in oracle.get("conflict", [])] if oracle else [],
        })

with open(os.path.join(OUT, "top20_rankings.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
with open(os.path.join(OUT, "all_rankings.json"), "w", encoding="utf-8") as f:
    json.dump(rankings_json, f, ensure_ascii=False, indent=1)
with open(os.path.join(OUT, "support_attribution_facts.json"), "w", encoding="utf-8") as f:
    json.dump(support_facts, f, ensure_ascii=False, indent=1)
with open(os.path.join(OUT, "crosstalk_oracle_facts.json"), "w", encoding="utf-8") as f:
    json.dump(crosstalk_facts, f, ensure_ascii=False, indent=1)

print("sections=%d questions=%d" % (len(sections), len(bank)))
print("support errors:", [(x["id"], x["bm25_gold_rank"], x["boosted_gold_rank"], x["verdict"]) for x in support_facts])
print("crosstalk:")
for x in crosstalk_facts:
    print("  Q%02d bm_rank=%s bo_rank=%s verdict=%s oracle=%s gold=%s" % (
        x["id"], x["bm25_gold_rank"], x["boosted_gold_rank"], x["verdict"], x["oracle_verdict"], x["gold_ids"]))
