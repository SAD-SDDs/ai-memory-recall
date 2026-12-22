"""citation/evidence selection 上限与顺序自测（最小改动）。"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import min_query as Q
from memory_store import quote_hash

ROOT = Path(__file__).resolve().parent
STORE1 = ROOT / "数据" / "记忆库-v0.1-试归档20-20261216.json"

passed = 0
failed = 0
failures = []


def check(ok, label):
    global passed, failed
    if ok:
        passed += 1
        print(f"PASS {label}")
    else:
        failed += 1
        failures.append(label)
        print(f"FAIL {label}")


def fact_by_id(store, fid):
    for f in store["L1_facts"]:
        if f.get("id") == fid:
            return f
    return None


def citation_by_fact(result, fid):
    for c in result.get("citations", []):
        if c.get("fact_id") == fid:
            return c
    return None


def main():
    base_store = json.loads(STORE1.read_text(encoding="utf-8"))
    now = "2026-12-16T20:30:00+08:00"

    # 1. 同一相关度候选超过 5 条：只保留 5 条，并显式报告省略数
    store = copy.deepcopy(base_store)
    base = fact_by_id(store, "ft_1ca945c38b2f0cad")
    check(base is not None, "fixture 基础 fact 存在")
    if base is not None:
        base_ev = base.get("evidence_refs", [])[0]
        base_ev_obj = next(
            (e for e in store["L0_evidence"] if e.get("id") == base_ev), None
        )
        check(base_ev_obj is not None, "fixture 基础 evidence 存在")
        if base_ev_obj is not None:
            # 给第一个副本 3 条证据，验证单条引用证据上限=2 + omitted 记录
            extra_ids = []
            for i in (1, 2):
                ev = copy.deepcopy(base_ev_obj)
                ev["id"] = f"ev_sel_extra_{i}"
                ev["quote"] = f"{ev.get('quote', '')}（副本{i}）"
                ev["quote_hash"] = quote_hash(ev["quote"])
                store["L0_evidence"].append(ev)
                extra_ids.append(ev["id"])
            for i in range(7):
                f = copy.deepcopy(base)
                f["id"] = f"ft_sel_{i:02d}"
                f["evidence_refs"] = [ev for ev in base.get("evidence_refs", [])]
                if i == 0:
                    f["evidence_refs"] = [base_ev] + extra_ids
                store["L1_facts"].append(f)

            r = Q.answer("汐的全名是什么？", store, now=now)
            check(r["answer_status"] == "SUPPORT", "多候选题仍 SUPPORT")
            check(len(r["citations"]) == 5, "citations 上限 5 条")
            check(r.get("citations_omitted") == 3, "citations_omitted=3（8 条候选中省略 3）")
            check(
                all(len(c.get("evidence", [])) <= 2 for c in r["citations"]),
                "每条 citation 的 evidence 上限 2 条",
            )
            c0 = citation_by_fact(r, "ft_sel_00")
            check(c0 is not None, "ft_sel_00 在保留的前 5 条中")
            if c0 is not None:
                check(len(c0["evidence"]) == 2, "ft_sel_00 只输出 2 条证据")
                check(c0.get("evidence_omitted") == 1, "ft_sel_00 报告 evidence_omitted=1")
            rels = [c.get("relevance", 0) for c in r["citations"]]
            check(rels == sorted(rels, reverse=True), "保留的引用按 relevance 降序")

    # 2. CONFLICT 分支不截断冲突双方，且报告无省略
    s3 = copy.deepcopy(base_store)
    f_old = fact_by_id(s3, "ft_2aaf063d8cd20431")
    f_new = fact_by_id(s3, "ft_49b6776318654f99")
    check(f_old is not None and f_new is not None, "冲突 fixture 两条状态存在")
    if f_old is not None and f_new is not None:
        f_new["valid_time"] = copy.deepcopy(f_old["valid_time"])
        for st in s3.get("L2_states", []):
            if (
                "ft_2aaf063d8cd20431" in (st.get("fact_ids") or [])
                or "ft_49b6776318654f99" in (st.get("fact_ids") or [])
            ):
                st["conflict_state"] = "CONFIRMED"
        r = Q.answer("汐的语音通道状态是什么？", s3, now="2026-12-06T00:54:48+08:00")
        check(r["answer_status"] == "CONFLICT", "冲突题 CONFLICT")
        check(len(r["citations"]) == 2, "冲突引用保留双方 2 条")
        check(r.get("citations_omitted") == 0, "冲突题无 citations_omitted")

    # 3. 无候选时不受上限影响
    r = Q.answer("汐最喜欢什么甜点？", base_store, now=now)
    check(r["answer_status"] == "INSUFFICIENT", "无候选题 INSUFFICIENT")
    check(r.get("citations") == [], "无候选题空引用")

    # 4. 引用的 evidence 仍与 L0 逐字一致
    r = Q.answer("汐的全名是什么？", base_store, now=now)
    if r.get("citations"):
        ev_id = r["citations"][0]["evidence"][0]["evidence_id"]
        l0 = next((e for e in base_store["L0_evidence"] if e.get("id") == ev_id), None)
        check(
            l0 is not None
            and r["citations"][0]["evidence"][0]["quote"] == l0.get("quote"),
            "引用 quote 与 L0 逐字一致",
        )

    print(f"\n{passed} passed, {failed} failed")
    if failures:
        print("FAILED:", "; ".join(failures))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
