"""memory_store / 三真例最小落库自检。

从落盘的 JSON store 出发，回读真实消息/文档核对 L0 锚点，再核对 L1/L2、冲突、
墓碑隐私、重复合并与格式损坏。不接检索，不改旧代码。
"""

from __future__ import annotations

import copy
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import memory_store as ms
import seed_three_examples as seed
import temporal

ROOT = r"D:\大肥鱼工作区"
STORE_FILE = os.path.join(ROOT, "开源", "ai-memory-recall", "数据", "记忆库-v0.1-三例-20261216.json")
MSG_FILE = os.path.join(ROOT, "自建聊天", "messages.jsonl")
SPEC_FILE = os.path.join(ROOT, "作品", "练习", "身体规格_v2_20261202.md")
SEED_NOW = "2026-12-16T19:20:00+08:00"
TZ = "Asia/Shanghai"
SH = timezone(timedelta(hours=8))

results = []


def check(name: str, fn):
    try:
        ok = fn()
        if ok is False:
            raise AssertionError("returned False")
        results.append((name, True, ""))
        print(f"PASS {name}")
    except Exception as exc:
        results.append((name, False, str(exc)))
        print(f"FAIL {name}: {exc}")


def expect_raises(fn, *needles):
    try:
        fn()
    except Exception as exc:
        msg = str(exc)
        for n in needles:
            if n not in msg:
                raise AssertionError(f"error {msg!r} missing {n!r}")
        return True
    raise AssertionError("did not raise")


def iso_from_ms(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms / 1000, SH).replace(microsecond=0).isoformat()


def load_messages():
    out = {}
    with open(MSG_FILE, encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            out[str(obj.get("id"))] = obj
    return out


def by_attr(facts, attr):
    hits = [f for f in facts if f.get("attribute") == attr]
    if len(hits) != 1:
        raise AssertionError(f"expected 1 fact for {attr}, got {len(hits)}")
    return hits[0]


def states_for(store, fact):
    return [s for s in store["L2_states"] if fact["id"] in (s.get("fact_ids") or [])]


def state_at(store, fact, evaluated_at):
    for s in states_for(store, fact):
        if s.get("evaluated_at") == evaluated_at:
            return s
    raise AssertionError(f"no state at {evaluated_at} for {fact['id']}")


def main() -> int:
    store = ms.load_store(STORE_FILE)
    messages = load_messages()
    with open(SPEC_FILE, encoding="utf-8") as f:
        spec_lines = f.read().splitlines()

    check("store_validates_clean", lambda: ms.validate_store(store) == [])
    check("expected_counts", lambda: (
        len(store["L0_evidence"]) == 8
        and len(store["L1_facts"]) == 6
        and len(store["L2_states"]) == 7
        and len(store["change_log"]) == 21
    ))
    check("no_delete_or_update_in_seed", lambda: (
        [c["op"] for c in store["change_log"]].count("CREATE") == 21
        and not any(c["op"] in ("UPDATE", "DELETE") for c in store["change_log"])
    ))
    check("created_updated_seed", lambda: (
        store["created_at"] == SEED_NOW and store["updated_at"] == SEED_NOW
        and store["schema_version"] == "0.1"
    ))

    # --- L0 真实锚点逐字核对 ---
    ev_by_msg = {e["message_id"]: e for e in store["L0_evidence"] if e["source_kind"] == "message"}
    for mid in ("51139", "51712", "52567", "52569", "55368", "55415"):
        check(f"msg_anchor_{mid}", lambda mid=mid: (
            mid in ev_by_msg
            and ev_by_msg[mid]["quote"] in messages[mid]["text"]
            and ev_by_msg[mid]["session_id"] == seed.SESSION_ID
            and ev_by_msg[mid]["speaker"] == "汐"
            and ev_by_msg[mid]["message_at"] == iso_from_ms(messages[mid]["ts"])
            and ev_by_msg[mid]["quote_hash"] == ms.quote_hash(ev_by_msg[mid]["quote"])
        ))

    doc_evs = [e for e in store["L0_evidence"] if e["source_kind"] == "document"]
    check("doc_anchors_verbatim", lambda: (
        len(doc_evs) == 2
        and all(e["file_path"] == SPEC_FILE and e["as_of"] == "2026-12-02"
                and e["quote"] == spec_lines[e["line_start"] - 1]
                and e["line_start"] == e["line_end"] for e in doc_evs)
        and any(e["line_start"] == 16 and "2–3 cm" in e["quote"] for e in doc_evs)
        and any(e["line_start"] == 17 and "5 cm" in e["quote"] for e in doc_evs)
    ))

    # --- 例 1：陪你看日落约定 ---
    f1 = by_attr(store["L1_facts"], "promised_event:陪看日落")
    s1 = states_for(store, f1)
    check("ex1_fact", lambda: (
        f1["type"] == "Commitment"
        and f1["valid_time"]["kind"] == "UNKNOWN"
        and f1["time_confidence"] == "UNKNOWN"
        and set(f1["evidence_refs"]) == {ev_by_msg["51139"]["id"], ev_by_msg["51712"]["id"]}
        and "status" not in f1
    ))
    check("ex1_state_future", lambda: (
        len(s1) == 1 and s1[0]["status"] == "FUTURE"
        and s1[0]["evaluated_at"] == SEED_NOW and s1[0]["open_ended"] is False
        and s1[0]["recorded_at"] == SEED_NOW
    ))

    # --- 例 2：5cm 软包覆（三个不同属性）---
    f2a = by_attr(store["L1_facts"], "soft_cover_total_thickness")
    f2b = by_attr(store["L1_facts"], "chest_front_thickening")
    f2c = by_attr(store["L1_facts"], "chest_protrusion_height")
    check("ex2_values_and_attrs_distinct", lambda: (
        f2a["value"] == "5 cm" and f2b["value"] == "2–3 cm" and f2c["value"] == "0 cm"
        and len({f2a["attribute"], f2b["attribute"], f2c["attribute"]}) == 3
        and f2a["subject_key"] == f2b["subject_key"] == f2c["subject_key"] == "body:chest"
    ))
    check("ex2_5cm_valid_time", lambda: (
        f2a["valid_time"]["start"]["at"] == "2026-12-02"
        and f2a["valid_time"]["start"]["precision"] == "DAY"
        and f2a["valid_time"]["end"]["kind"] == "OPEN"
        and f2a["valid_time"]["open_ended"] is True
        and f2a["time_confidence"] == "EXPLICIT"
        and f2a["recorded_at"] == SEED_NOW
    ))
    check("ex2_c_time_unknown", lambda: (
        f2c["valid_time"]["kind"] == "UNKNOWN"
        and f2c["time_confidence"] == "UNKNOWN"
    ))
    check("ex2_states", lambda: (
        state_at(store, f2a, SEED_NOW)["status"] == "CURRENT"
        and state_at(store, f2a, SEED_NOW)["open_ended"] is True
        and state_at(store, f2b, SEED_NOW)["status"] == "CURRENT"
        and state_at(store, f2c, SEED_NOW)["status"] == "UNKNOWN"
    ))
    check("ex2_no_conflict_different_attr", lambda: (
        temporal.detect_temporal_conflict(f2a, f2b).get("status") == "NO_CONFLICT"
        and temporal.detect_temporal_conflict(f2a, f2b).get("reason") == "different_attribute"
        and temporal.detect_temporal_conflict(f2a, f2c).get("status") == "NO_CONFLICT"
        and temporal.detect_temporal_conflict(f2a, f2c).get("reason") == "different_attribute"
    ))

    # --- 例 3A：一次性约定 ---
    # F3A 与 F3B 同 attribute，两条，需要按 value 区分
    f3a = [f for f in store["L1_facts"] if f["attribute"] == "work_stop_boundary" and f["value"] == "stop_before_18:00"][0]
    f3b = [f for f in store["L1_facts"] if f["attribute"] == "work_stop_boundary" and f["value"] == "stop_before_18:00_rule"][0]
    s3a_now = state_at(store, f3a, "2026-12-16T16:30:00+08:00")
    s3a_late = state_at(store, f3a, "2026-12-16T19:00:00+08:00")
    check("ex3a_fact_interval", lambda: (
        f3a["valid_time"]["kind"] == "INTERVAL"
        and f3a["valid_time"]["start"]["at"] == "2026-12-16T14:27:50+08:00"
        and f3a["valid_time"]["end"]["at"] == "2026-12-16T18:00:00+08:00"
        and f3a["valid_time"]["end"]["relation"] == "BEFORE"
        and f3a["valid_time"]["end_inclusive"] is False
        and f3a["valid_time"]["recurrence"] is None
        and f3a["time_confidence"] == "RELATIVE_RESOLVED"
        and f3a["evidence_refs"] == [ev_by_msg["55368"]["id"]]
    ))
    check("ex3a_states_recompute", lambda: (
        s3a_now["status"] == "CURRENT" and s3a_now["open_ended"] is False
        and s3a_late["status"] == "HISTORICAL" and s3a_late["open_ended"] is False
        and s3a_late["previous_state_id"] == s3a_now["id"]
        and s3a_now["recorded_at"] == SEED_NOW and s3a_late["recorded_at"] == SEED_NOW
        and s3a_now["evaluated_at"] == "2026-12-16T16:30:00+08:00"
        and s3a_late["evaluated_at"] == "2026-12-16T19:00:00+08:00"
    ))

    # --- 例 3B：长期规则，freq=UNKNOWN ---
    s3b = states_for(store, f3b)
    check("ex3b_fact_recurring", lambda: (
        f3b["valid_time"]["kind"] == "RECURRING"
        and f3b["valid_time"]["start"]["at"] == "2026-12-16T16:07:05+08:00"
        and f3b["valid_time"]["start"]["precision"] == "SECOND"
        and f3b["valid_time"]["end"]["kind"] == "OPEN"
        and f3b["valid_time"]["open_ended"] is True
        and f3b["valid_time"]["recurrence"]["freq"] == "UNKNOWN"
        and "未明示" in f3b["valid_time"]["recurrence"].get("freq_basis", "")
        and f3b["valid_time"]["recurrence"]["window"] == "BEFORE"
        and f3b["valid_time"]["recurrence"]["time"] == "18:00"
        and f3b["time_confidence"] == "RELATIVE_RESOLVED"
    ))
    check("ex3b_state", lambda: (
        len(s3b) == 1 and s3b[0]["status"] == "CURRENT"
        and s3b[0]["open_ended"] is True
    ))

    # --- 负例 / 失败路径 ---
    def _copy():
        return copy.deepcopy(store)

    check("reject_evidence_missing_quote", lambda: expect_raises(
        lambda: ms.add_evidence(_copy(), {"source_kind": "message", "session_id": "s", "message_id": "1",
                                          "speaker": "汐", "message_at": SEED_NOW}, at=SEED_NOW),
        "quote required",
    ))
    check("reject_evidence_message_missing_id", lambda: expect_raises(
        lambda: ms.add_evidence(_copy(), {"source_kind": "message", "session_id": "s",
                                          "speaker": "汐", "message_at": SEED_NOW, "quote": "x"}, at=SEED_NOW),
        "message_id",
    ))
    check("reject_fact_status_in_L1", lambda: expect_raises(
        lambda: ms.add_fact(_copy(), {
            "type": "State", "tags": [], "subject_key": "x", "attribute": "x", "value": 1,
            "statement": "x", "status": "CURRENT",
            "valid_time": {"kind": "UNKNOWN", "timezone": TZ, "start": None, "end": None,
                           "end_inclusive": False, "recurrence": None, "expressions": [], "basis": [], "open_ended": False},
            "time_confidence": "UNKNOWN", "evidence_refs": [store["L0_evidence"][0]["id"]],
        }, at=SEED_NOW),
        "status must stay in L2",
    ))
    check("reject_fact_missing_evidence", lambda: expect_raises(
        lambda: ms.add_fact(_copy(), {
            "type": "State", "tags": [], "subject_key": "x", "attribute": "x", "value": 1,
            "statement": "x",
            "valid_time": {"kind": "UNKNOWN", "timezone": TZ, "start": None, "end": None,
                           "end_inclusive": False, "recurrence": None, "expressions": [], "basis": [], "open_ended": False},
            "time_confidence": "UNKNOWN", "evidence_refs": [],
        }, at=SEED_NOW),
        "evidence_refs required",
    ))
    check("reject_fact_unknown_evidence", lambda: expect_raises(
        lambda: ms.add_fact(_copy(), {
            "type": "State", "tags": [], "subject_key": "x", "attribute": "x", "value": 1,
            "statement": "x",
            "valid_time": {"kind": "UNKNOWN", "timezone": TZ, "start": None, "end": None,
                           "end_inclusive": False, "recurrence": None, "expressions": [], "basis": [], "open_ended": False},
            "time_confidence": "UNKNOWN", "evidence_refs": ["ev_not_exist"],
        }, at=SEED_NOW),
        "unknown evidence_ref",
    ))
    check("reject_known_vt_without_message_basis", lambda: expect_raises(
        lambda: ms.add_fact(_copy(), {
            "type": "State", "tags": [], "subject_key": "test", "attribute": "test_doc_only",
            "value": 1, "statement": "test",
            "valid_time": {"kind": "INTERVAL", "timezone": TZ,
                           "start": {"kind": "KNOWN", "at": "2026-12-02", "precision": "DAY", "event_ref": None, "relation": None},
                           "end": {"kind": "OPEN", "at": None, "precision": None, "event_ref": None, "relation": None},
                           "end_inclusive": False, "recurrence": None, "expressions": [],
                           "basis": [{"boundary": "start", "evidence_id": doc_evs[0]["id"],
                                      "quote": doc_evs[0]["quote"], "message_id": None, "message_at": None,
                                      "resolution_basis": "DOCUMENT_AS_OF"}],
                           "open_ended": True},
            "time_confidence": "EXPLICIT", "evidence_refs": [doc_evs[0]["id"]],
        }, at=SEED_NOW),
        "must carry a message anchor basis",
    ))
    check("reject_unknown_vt_with_explicit_confidence", lambda: expect_raises(
        lambda: ms.add_fact(_copy(), {
            "type": "State", "tags": [], "subject_key": "x", "attribute": "x", "value": 1,
            "statement": "x",
            "valid_time": {"kind": "UNKNOWN", "timezone": TZ, "start": None, "end": None,
                           "end_inclusive": False, "recurrence": None, "expressions": [], "basis": [], "open_ended": False},
            "time_confidence": "EXPLICIT", "evidence_refs": [store["L0_evidence"][0]["id"]],
        }, at=SEED_NOW),
        "UNKNOWN valid_time requires time_confidence=UNKNOWN",
    ))
    check("reject_known_vt_with_unknown_confidence", lambda: expect_raises(
        lambda: ms.add_fact(_copy(), {
            "type": "State", "tags": [], "subject_key": "x", "attribute": "x", "value": 1,
            "statement": "x",
            "valid_time": copy.deepcopy(f2a["valid_time"]),
            "time_confidence": "UNKNOWN", "evidence_refs": [f2a["evidence_refs"][0], f2a["evidence_refs"][1]],
        }, at=SEED_NOW),
        "known valid_time cannot have time_confidence=UNKNOWN",
    ))
    check("duplicate_fact_merges_refs_and_logs_update", lambda: _dup_fact_merge(store))
    check("tombstone_unknown_raises", lambda: expect_raises(
        lambda: ms.tombstone_evidence(_copy(), "ev_not_exist", at=SEED_NOW, reason="x"),
        "unknown evidence_id",
    ))
    check("tombstone_bad_at_raises", lambda: expect_raises(
        lambda: ms.tombstone_evidence(_copy(), store["L0_evidence"][0]["id"], at="2026-12-16 19:00", reason="x"),
        "timezone",
    ))
    check("tombstone_privacy_only_hash_no_quote_copy", lambda: _tombstone_test(store))
    check("validate_corrupted_status_in_L1", lambda: _corrupt_status(store))
    check("validate_corrupted_missing_create_log", lambda: _corrupt_missing_create(store))
    check("validate_corrupted_deleted_not_cleared", lambda: _corrupt_deleted_not_cleared(store))

    passed = sum(1 for _, ok, _ in results if ok)
    failed = len(results) - passed
    print(f"\nselftest_memory_store: {passed}/{len(results)} passed, {failed} failed")
    return 0 if failed == 0 else 1


def _dup_fact_merge(store):
    s = copy.deepcopy(store)
    f2a = by_attr(s["L1_facts"], "soft_cover_total_thickness")
    # 用 E5（52567）作为新引用：同内容（同 type/attr/value/vt 语义哈希）合并 evidence_refs
    e5 = next(e for e in s["L0_evidence"] if e.get("message_id") == "52567")
    refs = list(dict.fromkeys(f2a["evidence_refs"] + [e5["id"]]))
    rec = ms.add_fact(s, {
        "type": f2a["type"], "tags": f2a["tags"], "subject_key": f2a["subject_key"],
        "attribute": f2a["attribute"], "value": f2a["value"], "statement": f2a["statement"],
        "valid_time": copy.deepcopy(f2a["valid_time"]), "time_confidence": f2a["time_confidence"],
        "evidence_refs": refs,
    }, at="2026-12-16T19:30:00+08:00")
    if rec["id"] != f2a["id"]:
        raise AssertionError("duplicate fact got new id")
    if set(rec["evidence_refs"]) != set(refs):
        raise AssertionError("evidence refs not merged")
    updates = [c for c in s["change_log"] if c["op"] == "UPDATE" and c["target_id"] == rec["id"]]
    if len(updates) != 1:
        raise AssertionError(f"expected 1 UPDATE log, got {len(updates)}")
    if ms.validate_store(s):
        raise AssertionError("store invalid after merge: " + str(ms.validate_store(s)))
    return True


def _tombstone_test(store):
    s = copy.deepcopy(store)
    # 选 E5：它的 quote 同时被 F2B valid_time.basis 引用，验证副本也被清
    ev = next(e for e in s["L0_evidence"] if e["source_kind"] == "message" and e["message_id"] == "52567")
    quote = ev["quote"]
    assert quote, "empty quote"
    f2b = by_attr(s["L1_facts"], "chest_front_thickening")
    if not any(b.get("evidence_id") == ev["id"] for b in f2b["valid_time"].get("basis") or []):
        raise AssertionError("fixture E5 not in F2B basis")
    ms.tombstone_evidence(s, ev["id"], at="2026-12-16T19:30:00+08:00", reason="privacy test")
    if ev["deleted"] is not True or ev["quote"] != "" or ev["quote_hash"] != ms.quote_hash(""):
        raise AssertionError("evidence tombstone fields wrong")
    if quote in json.dumps(s, ensure_ascii=False):
        raise AssertionError("original quote still present somewhere in store")
    if ms.validate_store(s):
        raise AssertionError("store invalid after tombstone: " + str(ms.validate_store(s)))
    last = s["change_log"][-1]
    if last["op"] != "DELETE" or last["target_id"] != ev["id"] or not last.get("before_hash") or not last.get("after_hash"):
        raise AssertionError("DELETE log wrong")
    if quote in json.dumps(last, ensure_ascii=False):
        raise AssertionError("DELETE log leaks quote")
    # 原 store 未被改
    if by_attr(store["L1_facts"], "chest_front_thickening")["valid_time"]["basis"][0]["quote"] == "":
        raise AssertionError("original store mutated")
    return True


def _corrupt_status(store):
    s = copy.deepcopy(store)
    s["L1_facts"][0]["status"] = "CURRENT"
    errs = ms.validate_store(s)
    if not any("status must not be in L1" in e for e in errs):
        raise AssertionError(f"expected L1 status error, got {errs}")
    return True


def _corrupt_missing_create(store):
    s = copy.deepcopy(store)
    s["change_log"] = [c for c in s["change_log"] if not (c["op"] == "CREATE" and c["target_id"] == s["L0_evidence"][0]["id"])]
    errs = ms.validate_store(s)
    if not any("missing CREATE change log" in e for e in errs):
        raise AssertionError(f"expected missing CREATE error, got {errs}")
    return True


def _corrupt_deleted_not_cleared(store):
    s = copy.deepcopy(store)
    s["L0_evidence"][0]["deleted"] = True  # 故意不清 quote/quote_hash
    errs = ms.validate_store(s)
    if not any("deleted evidence must clear quote" in e for e in errs):
        raise AssertionError(f"expected deleted-not-cleared error, got {errs}")
    return True


if __name__ == "__main__":
    sys.exit(main())
