"""min_query.py 的 scope/version 隔离 + 已存 conflict_state 测试。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import min_query as Q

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


def vt():
    return {
        "kind": "INTERVAL",
        "timezone": "Asia/Shanghai",
        "start": {"kind": "KNOWN", "at": "2026-01-01", "precision": "DAY"},
        "end": {"kind": "OPEN"},
        "end_inclusive": False,
        "recurrence": None,
        "expressions": [],
        "open_ended": True,
    }


def ev(eid, synthetic=False):
    return {
        "id": eid,
        "source_kind": "document",
        "document_origin": "COUNTERFACTUAL_SUPPLEMENT" if synthetic else "PRIMARY_DOCUMENT",
        "synthetic_label": "COUNTERFACTUAL" if synthetic else None,
        "doc_id": "syn:demo-v2-01" if synthetic else "arxiv:demo-v1",
        "quote": "demo",
    }


def fact(fid, attr, value, statement, ref, tags):
    return {
        "id": fid,
        "type": "State",
        "subject_key": "project:demo",
        "attribute": attr,
        "value": value,
        "statement": statement,
        "tags": tags,
        "valid_time": vt(),
        "evidence_refs": [ref],
    }


def l2(sid, fid, attr, value, conflict_state):
    return {
        "id": sid,
        "subject_key": "project:demo",
        "attribute": attr,
        "value": value,
        "fact_ids": [fid],
        "status": "CURRENT",
        "conflict_state": conflict_state,
        "previous_state_id": None,
        "evaluated_at": "2026-12-16T20:00:00+08:00",
    }


def build_store():
    facts = [
        fact("ft_p_rel", "release_strategy", "每月发布一次",
             "原文项目发布策略是每月发布一次。", "ev_p_rel", ["原文"]),
        fact("ft_h_rel", "release_strategy", "每周发布一次",
             "假设版本2项目发布策略是每周发布一次。", "ev_h_rel", ["反事实补充"]),
        fact("ft_p_time1", "release_window", "周一",
             "项目发布时间窗口是周一。", "ev_p_time1", ["时间"]),
        fact("ft_p_time2", "release_window", "周二",
             "项目发布时间窗口是周二。", "ev_p_time2", ["时间"]),
        fact("ft_p_dup1", "plan", "方案甲",
             "原文项目执行方案是方案甲。", "ev_p_dup1", ["方案"]),
        fact("ft_p_dup2", "plan", "方案乙",
             "原文项目执行方案是方案乙。", "ev_p_dup2", ["方案"]),
    ]
    evs = [
        ev("ev_p_rel"), ev("ev_h_rel", True),
        ev("ev_p_time1"), ev("ev_p_time2"),
        ev("ev_p_dup1"), ev("ev_p_dup2"),
    ]
    states = [
        l2("st_p_rel", "ft_p_rel", "release_strategy", "每月发布一次", "CONFIRMED"),
        l2("st_h_rel", "ft_h_rel", "release_strategy", "每周发布一次", "CONFIRMED"),
        l2("st_p_time1", "ft_p_time1", "release_window", "周一", "CONFIRMED"),
        l2("st_p_time2", "ft_p_time2", "release_window", "周二", "CONFIRMED"),
        l2("st_p_dup1", "ft_p_dup1", "plan", "方案甲", "NONE"),
        l2("st_p_dup2", "ft_p_dup2", "plan", "方案乙", "NONE"),
    ]
    return {"L0_evidence": evs, "L1_facts": facts, "L2_states": states}


def main():
    s = build_store()
    now = "2026-12-16T20:00:00+08:00"

    # 1. scope 识别与事实 scope
    check(Q._question_scope("原文项目发布策略是什么")["target"] == "primary", "问 scope=primary")
    check(Q._question_scope("假设版本2项目发布策略是什么")["target"] == "hypothetical", "问 scope=hypothetical")
    check(Q._question_scope("原文与假设版本2是否一致")["cross_scope_conflict_allowed"], "显式对比允许跨 scope 冲突")
    unscoped = Q._question_scope("项目发布策略是什么")
    check(unscoped["target"] == "primary", "无 scope 提问默认只取 primary")
    check(not unscoped["cross_scope_conflict_allowed"], "无 scope 提问不允许跨 scope 冲突")
    both = Q._question_scope("两版矛盾吗？")
    check(both["target"] == "both" and both["cross_scope_conflict_allowed"], "显式“两版矛盾”才允许跨 scope 冲突")
    check(not Q._question_scope("假设版本2的发布策略还一致吗")["cross_scope_conflict_allowed"], "只点名单侧不允许跨 scope 冲突")
    check(not Q._question_scope("假设版本2与原文的发布变化")["cross_scope_conflict_allowed"], "两边都提但无冲突线索不跨 scope 冲突")
    noun_hyp = Q._question_scope("作者把固定写单元定性为刻意设计，还是事件时长恒定的假设？")
    check(not noun_hyp["hypothetical"] and noun_hyp["target"] == "primary", "名词性“假设”不误触发 hypothetical")
    check(Q._evidence_scope(ev("x", True)) == "hypothetical", "合成证据识别为 hypothetical")
    check(Q._evidence_scope(ev("x")) == "primary", "原文证据识别为 primary")
    check(Q._evidence_scope({}) == "primary", "缺字段证据默认 primary")
    f = s["L1_facts"][0]
    check(Q._fact_scope(f, [ev("x")]) == "primary", "_fact_scope primary")
    check(Q._fact_scope(f, [ev("x"), ev("y", True)]) == "mixed", "_fact_scope mixed")
    check(Q._fact_scope(f, []) == "unknown", "_fact_scope empty -> unknown")

    # 2. 已存 conflict_state 读取
    check(Q._stored_conflict_state(s, "ft_p_rel") == "CONFIRMED", "读 CONFIRMED")
    check(Q._stored_conflict_state(s, "ft_p_dup1") == "NONE", "读 NONE")
    check(Q._stored_conflict_state(s, "no_such_fact") == "NONE", "未知事实 -> NONE")
    s_need = build_store()
    s_need["L2_states"][0]["conflict_state"] = "NEEDS_VERIFICATION"
    check(Q._stored_conflict_state(s_need, "ft_p_rel") == "NEEDS_VERIFICATION", "读 NEEDS_VERIFICATION")

    # 3. 无 scope 普通事实题即使 L2 存有跨 scope CONFLICT，也只取 primary → SUPPORT
    r = Q.answer("项目发布策略是什么？", s, now=now)
    check(r["answer_status"] == "SUPPORT", "无 scope 普通事实题跨 scope 已存冲突不触发 CONFLICT")
    check(len(r["citations"]) == 1 and r["citations"][0]["fact_id"] == "ft_p_rel", "无 scope 普通事实题只引用 primary 事实")
    check(not r.get("conflict_pairs"), "无 scope 普通事实题无 conflict_pairs")

    # 4. 显式原文/假设 scope：跨 scope 不冲突，且只引用目标 scope
    r = Q.answer("原文项目发布策略是什么？", s, now=now)
    check(r["answer_status"] == "SUPPORT", "原文 scope 跨 scope 冲突被隔离")
    check(len(r["citations"]) == 1 and r["citations"][0]["fact_id"] == "ft_p_rel", "原文 scope 只引用原文事实")
    check(not r.get("conflict_pairs"), "原文 scope 无 conflict_pairs")
    r = Q.answer("假设版本2项目发布策略是什么？", s, now=now)
    check(r["answer_status"] == "SUPPORT", "假设 scope 跨 scope 冲突被隔离")
    check(len(r["citations"]) == 1 and r["citations"][0]["fact_id"] == "ft_h_rel", "假设 scope 只引用假设事实")

    # 5. 显式问一致性 → 允许跨 scope 冲突
    r = Q.answer("假设和原文的发布策略一致吗？", s, now=now)
    check(r["answer_status"] == "CONFLICT", "问一致性跨 scope CONFLICT")
    check(len(r["citations"]) == 2, "问一致性引用两条")
    r = Q.answer("假设和原文的发布策略矛盾吗？", s, now=now)
    check(r["answer_status"] == "CONFLICT", "显式两版矛盾跨 scope CONFLICT")
    s_lit = build_store()
    for item in s_lit["L1_facts"][:2]:
        item["statement"] = "两版矛盾：" + item["statement"]
    r = Q.answer("两版矛盾吗？", s_lit, now=now)
    check(r["answer_status"] == "CONFLICT" and len(r["citations"]) == 2, "字面“两版矛盾吗” CONFLICT 并引两条")

    # 6. 同 scope 已存冲突照报 CONFLICT
    r = Q.answer("项目发布时间窗口是什么？", s, now=now)
    check(r["answer_status"] == "CONFLICT", "同 scope 已存冲突 CONFLICT")
    check({c["fact_id"] for c in r["citations"]} == {"ft_p_time1", "ft_p_time2"}, "同 scope 冲突引两条")

    # 7. 时间重叠不同值但 L2 无 CONFIRMED → 不重跑 detect，不判冲突
    r = Q.answer("原文项目执行方案是什么？", s, now=now)
    check(r["answer_status"] == "SUPPORT", "L2 无 CONFIRMED 不重判冲突")
    check(not r.get("conflict_pairs"), "L2 无 CONFIRMED conflict_pairs 为空")

    # 8. 指定 scope 内无事实 → INSUFFICIENT 空引用
    s_only_h = {"L0_evidence": [ev("ev_h_rel", True)], "L1_facts": [s["L1_facts"][1]], "L2_states": [l2("st_h_rel", "ft_h_rel", "release_strategy", "每周发布一次", "CONFIRMED")]}
    r = Q.answer("原文项目发布策略是什么？", s_only_h, now=now)
    check(r["answer_status"] == "INSUFFICIENT", "指定 scope 内无事实 INSUFFICIENT")
    check(r.get("citations") == [], "指定 scope 内无事实空引用")

    # 9. NEEDS_VERIFICATION 不触发 CONFLICT
    r = Q.answer("项目发布策略是什么？", s_need, now=now)
    check(r["answer_status"] == "SUPPORT", "NEEDS_VERIFICATION 不触发 CONFLICT")

    # 10. min_query 查询路径不再调用 detect_temporal_conflict
    src = (Path(__file__).resolve().parent / "min_query.py").read_text(encoding="utf-8")
    check("detect_temporal_conflict(" not in src, "min_query 不调用 detect_temporal_conflict")

    print(f"\n{passed} passed, {failed} failed")
    if failures:
        print("FAILED:", "; ".join(failures))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
