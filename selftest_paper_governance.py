"""对照 HELM / MemBook 的小步自测：出处校验 + 未确认记忆暂不参与回答。"""

from __future__ import annotations

import copy

import memory_store as M
import min_query as Q

AT = "2026-12-17T23:30:00+08:00"
QUESTION = "测试项目的颜色是什么？"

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


def make_store(confirmation_state=None):
    s = M.new_store(AT)
    ev = M.add_evidence(
        s,
        {
            "source_kind": "message",
            "session_id": "sess-test",
            "message_id": "msg-1",
            "speaker": "user",
            "message_at": AT,
            "quote": "测试项目的颜色是蓝色。",
        },
        at=AT,
    )
    data = {
        "type": "State",
        "tags": ["test"],
        "subject_key": "test:item",
        "attribute": "color",
        "value": "蓝色",
        "statement": "测试项目的颜色是蓝色。",
        "valid_time": {"kind": "UNKNOWN"},
        "time_confidence": "UNKNOWN",
        "evidence_refs": [ev["id"]],
    }
    if confirmation_state is not None:
        data["confirmation_state"] = confirmation_state
    ft = M.add_fact(s, data, at=AT)
    return s, ev, ft


def main():
    s, ev, ft = make_store()
    check(M.validate_store(s) == [], "基础 store validate 通过")
    r = Q.answer(QUESTION, s, now=AT)
    check(r["answer_status"] == "SUPPORT", "正常引用时候答案 SUPPORT")
    check(len(r["citations"]) == 1 and len(r["citations"][0]["evidence"]) == 1,
          "正常引用带 1 条证据")

    bad = copy.deepcopy(s)
    bad["L0_evidence"][0]["quote_hash"] = "sha256:deadbeef"
    r = Q.answer(QUESTION, bad, now=AT)
    check(r["answer_status"] == "INSUFFICIENT", "quote_hash 不匹配 → INSUFFICIENT")
    check(r["citations"] == [], "quote_hash 不匹配 → citations=[]")
    check(any(x.get("reason") == "provenance_invalid" for x in r.get("excluded", [])),
          "quote_hash 不匹配写入 excluded.provenance_invalid")
    check(any("quote_hash_mismatch" in x.get("issues", [])
              for x in r["excluded"][0].get("invalid_evidence", [])),
          "quote_hash 不匹配带明细")

    dangling = copy.deepcopy(s)
    dangling["L1_facts"][0]["evidence_refs"].append("ev_ffffffffffffffff")
    r = Q.answer(QUESTION, dangling, now=AT)
    check(r["answer_status"] == "INSUFFICIENT", "悬空 evidence_ref → INSUFFICIENT")
    check(any(any(inv.get("issues") == ["unresolved_reference"]
                  for inv in x.get("invalid_evidence", []))
              for x in r.get("excluded", [])),
          "悬空 evidence_ref 记 unresolved_reference")

    issues = Q._evidence_provenance_issues({
        "source_kind": "document", "document_origin": "PRIMARY_DOCUMENT",
        "doc_id": "doc:test", "char_start": 10, "char_end": 5,
        "quote": "x", "quote_hash": M.quote_hash("x"),
    })
    check("invalid_char_span" in issues, "反向 char span 被出处校验拒绝")

    pending_s, _, pending_ft = make_store("PENDING")
    check(pending_ft.get("confirmation_state") == "PENDING", "add_fact 接受 PENDING")
    check(M.validate_store(pending_s) == [], "PENDING 状态 validate 通过")
    r = Q.answer(QUESTION, pending_s, now=AT)
    check(r["answer_status"] == "INSUFFICIENT", "PENDING 事实不参与回答（INSUFFICIENT）")
    check(r["citations"] == [], "PENDING 事实不出现在 citations")
    M.confirm_fact(pending_s, pending_ft["id"], at=AT)
    check(pending_ft.get("confirmation_state") == "CONFIRMED", "confirm_fact 提升为 CONFIRMED")
    r = Q.answer(QUESTION, pending_s, now=AT)
    check(r["answer_status"] == "SUPPORT", "确认后事实可回答（SUPPORT）")
    log_len = len(pending_s["change_log"])
    M.confirm_fact(pending_s, pending_ft["id"], at=AT)
    check(len(pending_s["change_log"]) == log_len, "重复确认不重复写变更日志")

    promote_s, _, promote_ft = make_store("PENDING")
    promote_data = {
        "type": "State", "tags": ["test"], "subject_key": "test:item",
        "attribute": "color", "value": "蓝色", "statement": "测试项目的颜色是蓝色。",
        "valid_time": {"kind": "UNKNOWN"}, "time_confidence": "UNKNOWN",
        "evidence_refs": [promote_ft["evidence_refs"][0]],
        "confirmation_state": "CONFIRMED",
    }
    same = M.add_fact(promote_s, promote_data, at=AT)
    check(same["id"] == promote_ft["id"], "重复事实内容 ID 不变")
    check(same.get("confirmation_state") == "CONFIRMED", "重复出现 CONFIRMED 会提升 PENDING")
    check(Q.answer(QUESTION, promote_s, now=AT)["answer_status"] == "SUPPORT",
          "提升后回答 SUPPORT")

    try:
        make_store("MAYBE")
        ok = False
    except ValueError:
        ok = True
    check(ok, "非法 confirmation_state 被 add_fact 拒绝")

    invalid = copy.deepcopy(s)
    invalid["L1_facts"][0]["confirmation_state"] = "MAYBE"
    check(any("confirmation_state" in e for e in M.validate_store(invalid)),
          "validate_store 抓住非法 confirmation_state")

    print(f"\n{passed} passed, {failed} failed")
    if failures:
        print("FAILURES:")
        for f in failures:
            print(" -", f)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
