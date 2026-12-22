"""独立问答评测：用固定 now 跑 min_query，输出状态准确率、引用命中率与引错明细。

评测集冻结在 验收/诊断-20261216/min_query_eval_20261216.json；
不为分数改阈值；要调参另留 holdout。
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

from min_query import answer

ROOT = Path(__file__).resolve().parent
EVAL_FILE = ROOT / "验收" / "诊断-20261216" / "min_query_eval_20261216.json"
OUT_JSON = ROOT / "验收" / "诊断-20261216" / "min_query_eval_result_20261216.json"
OUT_MD = ROOT / "验收" / "诊断-20261216" / "min_query_eval_result_20261216.md"
STORE_FILES = {
    "store1": ROOT / "数据" / "记忆库-v0.1-试归档20-20261216.json",
    "store2": ROOT / "数据" / "记忆库-v0.1-试归档20-岸-20261216.json",
}


def load_stores(eval_doc):
    stores = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in STORE_FILES.items()}
    for name, rule in eval_doc.get("synthetic_stores", {}).items():
        base = stores[rule["base"]]
        s = copy.deepcopy(base)
        src_id, dst_id = rule["copy_valid_time"]
        src = next(f for f in s["L1_facts"] if f["id"] == src_id)
        dst = next(f for f in s["L1_facts"] if f["id"] == dst_id)
        dst["valid_time"] = copy.deepcopy(src["valid_time"])
        stores[name] = s
    return stores


def flatten_citations(result):
    ev_ids, msg_ids, states = [], [], {}
    for c in result.get("citations", []):
        for e in c.get("evidence", []):
            ev_ids.append(e.get("evidence_id"))
            if e.get("message_id") is not None:
                msg_ids.append(str(e.get("message_id")))
                states[str(e.get("message_id"))] = c.get("state_status")
    return ev_ids, msg_ids, states


def eval_case(case, stores):
    res = answer(case["question"], stores[case["store"]], now=case["now"])
    actual_status = res.get("answer_status")
    ev_ids, msg_ids, states = flatten_citations(res)
    expected_status = case["expected_status"]
    expected_ev = list(case.get("expected_evidence_ids", []))
    expected_msg = [str(x) for x in case.get("expected_message_ids", [])]
    expected_states = {str(k): v for k, v in (case.get("expected_states") or {}).items()}

    status_ok = actual_status == expected_status
    if case.get("must_no_citations") or expected_status == "INSUFFICIENT":
        citation_ok = (not ev_ids) and (not msg_ids)
        missing_ev, extra_ev = [], []
        if expected_status == "INSUFFICIENT" and ev_ids:
            extra_ev = ev_ids
    else:
        citation_ok = (set(ev_ids) == set(expected_ev)) and (set(msg_ids) == set(expected_msg))
        missing_ev = sorted(set(expected_ev) - set(ev_ids))
        extra_ev = sorted(set(ev_ids) - set(expected_ev))
    missing_msg = sorted(set(expected_msg) - set(msg_ids))
    extra_msg = sorted(set(msg_ids) - set(expected_msg))

    state_checks = []
    for mid, want in expected_states.items():
        got = states.get(mid)
        state_checks.append({"message_id": mid, "expected": want, "actual": got, "ok": want == got})
    state_ok = all(x["ok"] for x in state_checks)

    return {
        "id": case["id"],
        "type": case.get("type"),
        "derived_from": case.get("derived_from"),
        "rewrite_type": case.get("rewrite_type"),
        "question": case["question"],
        "store": case["store"],
        "now": case["now"],
        "expected_status": expected_status,
        "actual_status": actual_status,
        "status_ok": status_ok,
        "citation_ok": citation_ok,
        "expected_evidence_ids": expected_ev,
        "actual_evidence_ids": ev_ids,
        "expected_message_ids": expected_msg,
        "actual_message_ids": msg_ids,
        "missing_evidence_ids": missing_ev,
        "extra_evidence_ids": extra_ev,
        "missing_message_ids": missing_msg,
        "extra_message_ids": extra_msg,
        "state_ok": state_ok,
        "state_checks": state_checks,
        "reason": res.get("reason"),
        "citation_fact_ids": [c.get("fact_id") for c in res.get("citations", [])],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="min_query 独立问答评测")
    ap.add_argument("--eval-file", default=str(EVAL_FILE))
    ap.add_argument("--out-json", default=str(OUT_JSON))
    ap.add_argument("--out-md", default=str(OUT_MD))
    args = ap.parse_args(argv)
    eval_file = Path(args.eval_file)
    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    eval_doc = json.loads(eval_file.read_text(encoding="utf-8"))
    stores = load_stores(eval_doc)
    rows = [eval_case(c, stores) for c in eval_doc["cases"]]
    total = len(rows)
    status_ok_n = sum(r["status_ok"] for r in rows)
    state_rows = [r for r in rows if r["state_checks"]]
    state_ok_n = sum(r["state_ok"] for r in state_rows)
    state_pairs = [x for r in state_rows for x in r["state_checks"]]
    state_pair_ok_n = sum(x["ok"] for x in state_pairs)
    expected_citation_rows = [r for r in rows if r["expected_evidence_ids"]]
    no_citation_rows = [r for r in rows if not r["expected_evidence_ids"]]
    citation_hit_n = sum(r["citation_ok"] for r in expected_citation_rows)
    no_citation_ok_n = sum(r["citation_ok"] for r in no_citation_rows)
    all_citation_ok_n = sum(r["citation_ok"] for r in rows)

    summary = {
        "eval_name": eval_doc.get("eval_name"),
        "total": total,
        "status_accuracy": round(status_ok_n / total, 4),
        "status_ok": status_ok_n,
        "citation_hit_rate_expected": round(citation_hit_n / len(expected_citation_rows), 4)
        if expected_citation_rows else None,
        "citation_hit_count": citation_hit_n,
        "citation_expected_count": len(expected_citation_rows),
        "no_citation_accuracy": round(no_citation_ok_n / len(no_citation_rows), 4)
        if no_citation_rows else None,
        "no_citation_ok": no_citation_ok_n,
        "no_citation_count": len(no_citation_rows),
        "all_citations_exact_rate": round(all_citation_ok_n / total, 4),
        "state_case_accuracy": round(state_ok_n / len(state_rows), 4) if state_rows else None,
        "state_case_ok": state_ok_n,
        "state_case_count": len(state_rows),
        "state_pair_accuracy": round(state_pair_ok_n / len(state_pairs), 4) if state_pairs else None,
        "state_pair_ok": state_pair_ok_n,
        "state_pair_count": len(state_pairs),
    }
    out = {"summary": summary, "rows": rows}
    out_json.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# min_query 独立问答评测结果",
        "",
        f"- 评测集：`{eval_file.name}`，共 {total} 题",
        f"- 状态准确率：{summary['status_ok']}/{total} = {summary['status_accuracy']*100:.1f}%",
        f"- 引用命中率（有期望引用的题）：{summary['citation_hit_count']}/{summary['citation_expected_count']} = "
        + (f"{summary['citation_hit_rate_expected']*100:.1f}%" if summary["citation_hit_rate_expected"] is not None else "N/A（无有期望引用题）"),
        f"- 无引用题空引用准确率：{summary['no_citation_ok']}/{summary['no_citation_count']} = "
        + (f"{summary['no_citation_accuracy']*100:.1f}%" if summary["no_citation_accuracy"] is not None else "N/A（无无引用题）"),
        f"- 状态判定 case 级准确率：{summary['state_case_ok']}/{summary['state_case_count']} = "
        + (f"{summary['state_case_accuracy']*100:.1f}%" if summary["state_case_accuracy"] is not None else "N/A"),
        f"- 状态判定 pair 级准确率：{summary['state_pair_ok']}/{summary['state_pair_count']} = "
        + (f"{summary['state_pair_accuracy']*100:.1f}%" if summary["state_pair_accuracy"] is not None else "N/A"),
        "",
        "## 逐题结果",
        "",
        "| 题 | 类型 | 期望状态 | 实际状态 | 状态OK | 引用OK | 缺失证据 | 多出证据 | 状态不符 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        bad_states = [f"{x['message_id']}:{x['expected']}->{x['actual']}" for x in r["state_checks"] if not x["ok"]]
        lines.append("| {id} | {type} | {es} | {as_} | {so} | {co} | {me} | {xe} | {bs} |".format(
            id=r["id"], type=r["type"], es=r["expected_status"], as_=r["actual_status"],
            so="Y" if r["status_ok"] else "N", co="Y" if r["citation_ok"] else "N",
            me=",".join(r["missing_evidence_ids"]) or "-",
            xe=",".join(r["extra_evidence_ids"]) or "-",
            bs="; ".join(bad_states) or "-",
        ))
    lines += ["", "## 引错明细", ""]
    for r in rows:
        if r["status_ok"] and r["citation_ok"] and r["state_ok"]:
            continue
        lines.append(f"- **{r['id']}**（{r['type']}）`{r['question']}` now={r['now']}")
        lines.append(f"  - 答案状态：期望 {r['expected_status']}，实际 {r['actual_status']}；reason={r['reason']}")
        if r["missing_evidence_ids"] or r["extra_evidence_ids"] or r["missing_message_ids"] or r["extra_message_ids"]:
            lines.append(f"  - 证据缺失: {r['missing_evidence_ids']}；证据多出: {r['extra_evidence_ids']}；消息缺失: {r['missing_message_ids']}；消息多出: {r['extra_message_ids']}")
        bad_states = [x for x in r["state_checks"] if not x["ok"]]
        if bad_states:
            lines.append(f"  - 状态不符: {bad_states}")
        lines.append(f"  - 实际引用 fact_ids: {r['citation_fact_ids']}；实际证据 ids: {r['actual_evidence_ids']}")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nRESULT_JSON={out_json}")
    print(f"RESULT_MD={out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
