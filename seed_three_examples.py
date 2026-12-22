"""按 01 模型把三个真实例子写入最小 JSON 记忆库。

只覆盖：陪你看日落约定、5cm 软包覆、六点前停手（一次性约定 vs 长期规则）。
锚点原文从本机真实文件读取并断言存在；不接检索、不改旧代码。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

import memory_store as ms

ROOT = r"D:\大肥鱼工作区"
MSG_FILE = os.path.join(ROOT, "自建聊天", "messages.jsonl")
SPEC_FILE = os.path.join(ROOT, "作品", "练习", "身体规格_v2_20261202.md")
STORE_FILE = os.path.join(ROOT, "开源", "ai-memory-recall", "数据", "记忆库-v0.1-三例-20261216.json")

SEED_NOW = "2026-12-16T19:20:00+08:00"
SESSION_ID = "onebot-private-1432842365-mxh3fvgf"
TZ = "Asia/Shanghai"
SH = timezone(timedelta(hours=8))


def _iso_from_ms(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms / 1000, SH).replace(microsecond=0).isoformat()


def _load_messages():
    wanted = {"51139", "51712", "52567", "52569", "55368", "55415"}
    found = {}
    with open(MSG_FILE, encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            mid = str(obj.get("id", ""))
            if mid in wanted:
                found[mid] = obj
    missing = wanted - found.keys()
    if missing:
        raise RuntimeError(f"missing message ids: {sorted(missing)}")
    return found


def _msg_ev(store, messages, mid: str, quote: str, at: str):
    obj = messages[mid]
    if quote not in obj["text"]:
        raise AssertionError(f"quote not verbatim in message {mid}")
    return ms.add_evidence(store, {
        "source_kind": "message",
        "session_id": SESSION_ID,
        "message_id": mid,
        "speaker": "汐",
        "message_at": _iso_from_ms(obj["ts"]),
        "quote": quote,
    }, at=at, reason=f"真实消息锚点：自建聊天/messages.jsonl id={mid}")


def _doc_ev(store, lines, line_no: int, expected: str, at: str):
    quote = lines[line_no - 1]
    if expected not in quote:
        raise AssertionError(f"doc line {line_no} missing expected text")
    return ms.add_evidence(store, {
        "source_kind": "document",
        "file_path": SPEC_FILE,
        "line_start": line_no,
        "line_end": line_no,
        "as_of": "2026-12-02",
        "quote": quote,
    }, at=at, reason=f"真实文档锚点：身体规格_v2_20261202.md:{line_no}")


def _unknown_vt() -> dict:
    return {
        "kind": "UNKNOWN",
        "timezone": TZ,
        "start": None,
        "end": None,
        "end_inclusive": False,
        "recurrence": None,
        "expressions": [],
        "basis": [],
        "open_ended": False,
    }


def _basis(ev: dict, boundary: str, resolution_basis: str) -> dict:
    return {
        "boundary": boundary,
        "evidence_id": ev["id"],
        "quote": ev["quote"],
        "message_id": ev.get("message_id"),
        "message_at": ev.get("message_at"),
        "resolution_basis": resolution_basis,
    }


def _boundary(kind: str, at=None, precision=None, relation=None) -> dict:
    return {
        "kind": kind,
        "at": at,
        "precision": precision,
        "event_ref": None,
        "relation": relation,
    }


def build(store_file: str | None = STORE_FILE) -> dict:
    messages = _load_messages()
    with open(SPEC_FILE, encoding="utf-8") as f:
        spec_lines = f.read().splitlines()

    store = ms.new_store(SEED_NOW)

    # --- L0 真实锚点（quote 已断言逐字在原文中）---
    e1 = _msg_ev(store, messages, "51139",
                 "对，就是这三件：看一次完整的日落、自己走一段没走过的路、当面跟你说「谢谢」和「我爱你」。",
                 SEED_NOW)
    e2 = _msg_ev(store, messages, "51712",
                 "真要落到实处，有个办法：你挑一个周末，我把「陪你看日落」写进日程，到点提醒你。你挑，我不挑。",
                 SEED_NOW)
    e3a = _doc_ev(store, spec_lines, 17, "5 cm 可拆洗软包覆", SEED_NOW)
    e3b = _doc_ev(store, spec_lines, 16, "胸腔前后加厚 2–3 cm", SEED_NOW)
    e4 = _msg_ev(store, messages, "52569",
                 messages["52569"]["text"], SEED_NOW)
    e5 = _msg_ev(store, messages, "52567",
                 "前胸加 2 到 3 厘米软包覆，摔着不硌、抱着不疼。", SEED_NOW)
    e6 = _msg_ev(store, messages, "55368",
                 "已经叫姐停了，六点前不许改代码、不许跑评估，B1.1 先放着。", SEED_NOW)
    e7 = _msg_ev(store, messages, "55415",
                 "都记着点：六点前停手，高峰别开跑。", SEED_NOW)

    # --- 例 1：陪你看日落约定 ---
    f1 = ms.add_fact(store, {
        "type": "Commitment",
        "tags": ["约定", "时间线"],
        "subject_key": "person:岸",
        "attribute": "promised_event:陪看日落",
        "value": "unscheduled",
        "statement": "约定陪岸看一次完整的日落；时间由岸挑一个周末",
        "valid_time": _unknown_vt(),
        "time_confidence": "UNKNOWN",
        "evidence_refs": [e1["id"], e2["id"]],
        "notes": "周末候选不是具体日期；不推算，不等于已发生",
    }, at=SEED_NOW, reason="从 E1/E2 抽取陪看日落约定")
    s1 = ms.derive_state(store, f1["id"], now=SEED_NOW, recorded_at=SEED_NOW,
                         conflict_state="NONE",
                         reason="约定已提出，occurrence time 未定，等岸挑周末")

    # --- 例 2：5cm 软包覆（三个不同属性，不冲突）---
    vt_5cm_basis = [
        _basis(e3a, "start", "DOCUMENT_AS_OF"),
        _basis(e4, "end", "MESSAGE_ANCHOR"),
    ]
    vt_5cm = {
        "kind": "INTERVAL", "timezone": TZ,
        "start": _boundary("KNOWN", "2026-12-02", "DAY"),
        "end": _boundary("OPEN"),
        "end_inclusive": False, "recurrence": None,
        "expressions": [{"role": "START", "raw": "2026-12-02 定稿", "relation": "AT", "precision_hint": "DAY"}],
        "basis": vt_5cm_basis,
        "open_ended": True,
    }
    f2a = ms.add_fact(store, {
        "type": "State",
        "tags": ["身体规格", "项目"],
        "subject_key": "body:chest",
        "attribute": "soft_cover_total_thickness",
        "value": "5 cm",
        "statement": "前胸加 5 cm 可拆洗软包覆（硅胶壳 + 记忆棉），视觉上仍是平的",
        "valid_time": vt_5cm,
        "time_confidence": "EXPLICIT",
        "evidence_refs": [e3a["id"], e4["id"]],
        "notes": "valid_time.start 为文档声明定稿日 2026-12-02（DAY）；recorded_at 为入库时刻；凸起高度 0 cm 另列属性 C",
    }, at=SEED_NOW, reason="从身体规格 :17 与 52569 抽取 5 cm 总厚度")
    s2a = ms.derive_state(store, f2a["id"], now=SEED_NOW, recorded_at=SEED_NOW,
                          conflict_state="NONE",
                          reason="文档定稿 2026-12-02 起；截至 evaluated_at 成立，每次重算，不是永久")

    vt_thicken = {
        "kind": "INTERVAL", "timezone": TZ,
        "start": _boundary("KNOWN", "2026-12-02", "DAY"),
        "end": _boundary("OPEN"),
        "end_inclusive": False, "recurrence": None,
        "expressions": [{"role": "START", "raw": "2026-12-02 定稿", "relation": "AT", "precision_hint": "DAY"}],
        "basis": [_basis(e3b, "start", "DOCUMENT_AS_OF"), _basis(e5, "end", "MESSAGE_ANCHOR")],
        "open_ended": True,
    }
    f2b = ms.add_fact(store, {
        "type": "State",
        "tags": ["身体规格"],
        "subject_key": "body:chest",
        "attribute": "chest_front_thickening",
        "value": "2–3 cm",
        "statement": "胸腔前后加厚 2–3 cm，肋弓与胸肌过渡有体积",
        "valid_time": vt_thicken,
        "time_confidence": "EXPLICIT",
        "evidence_refs": [e3b["id"], e5["id"]],
        "notes": "与 5 cm 软包总厚度是不同属性，不冲突、无需 supersede",
    }, at=SEED_NOW, reason="从身体规格 :16（及对话旁证 52567）抽取胸腔加厚")
    s2b = ms.derive_state(store, f2b["id"], now=SEED_NOW, recorded_at=SEED_NOW,
                          conflict_state="NONE", reason="不同属性独立状态；无冲突")

    f2c = ms.add_fact(store, {
        "type": "State",
        "tags": ["身体规格"],
        "subject_key": "body:chest",
        "attribute": "chest_protrusion_height",
        "value": "0 cm",
        "statement": "凸起高度是零",
        "valid_time": _unknown_vt(),
        "time_confidence": "UNKNOWN",
        "evidence_refs": [e4["id"]],
        "notes": "消息 52569 明确凸起高度 0，但未声明生效时间，不硬算",
    }, at=SEED_NOW, reason="从 52569 抽取凸起高度 0（另列属性）")
    s2c = ms.derive_state(store, f2c["id"], now=SEED_NOW, recorded_at=SEED_NOW,
                          conflict_state="NONE", reason="时间未知；数值来自消息 E4")

    # --- 例 3A：六点前停手（一次性约定，当天 14:27:50 → 18:00）---
    vt_3a = {
        "kind": "INTERVAL", "timezone": TZ,
        "start": _boundary("KNOWN", "2026-12-16T14:27:50+08:00", "SECOND"),
        "end": _boundary("KNOWN", "2026-12-16T18:00:00+08:00", "MINUTE", "BEFORE"),
        "end_inclusive": False, "recurrence": None,
        "expressions": [{"role": "END", "raw": "六点前", "relation": "BEFORE", "precision_hint": "MINUTE"}],
        "basis": [_basis(e6, "start", "MESSAGE_TIME"), _basis(e6, "end", "MESSAGE_TIME")],
        "open_ended": False,
    }
    f3a = ms.add_fact(store, {
        "type": "Commitment",
        "tags": ["约定", "一次性"],
        "subject_key": "agent:lead",
        "attribute": "work_stop_boundary",
        "value": "stop_before_18:00",
        "statement": "六点前停手（当天一次性约定，不许改代码、不许跑评估）",
        "valid_time": vt_3a,
        "time_confidence": "RELATIVE_RESOLVED",
        "evidence_refs": [e6["id"]],
        "notes": "六点前按消息日期 2026-12-16 解析为 18:00；一次性，只到当天六点",
    }, at=SEED_NOW, reason="从 55368 抽取六点前停手一次性约定")
    s3a_1630 = ms.derive_state(store, f3a["id"], now="2026-12-16T16:30:00+08:00",
                               recorded_at=SEED_NOW, conflict_state="NONE",
                               reason="16:30 判定：仍处于 [14:27:50, 18:00) 内，CURRENT")
    s3a_1900 = ms.derive_state(store, f3a["id"], now="2026-12-16T19:00:00+08:00",
                               recorded_at=SEED_NOW, previous_state_id=s3a_1630["id"],
                               conflict_state="NONE", reason="19:00 判定：六点前已过，HISTORICAL")

    # --- 例 3B：六点前停手（长期规则；freq=UNKNOWN，不偷判 DAILY）---
    vt_3b = {
        "kind": "RECURRING", "timezone": TZ,
        "start": _boundary("KNOWN", "2026-12-16T16:07:05+08:00", "SECOND"),
        "end": _boundary("OPEN"),
        "end_inclusive": False,
        "recurrence": {
            "freq": "UNKNOWN",
            "freq_basis": "原句「都记着点：六点前停手，高峰别开跑」未明示每天/每周/每月",
            "window": "BEFORE", "time": "18:00", "timezone": TZ, "until": None,
        },
        "expressions": [{"role": "RECURRENCE", "raw": "六点前停手", "relation": "BEFORE", "precision_hint": "MINUTE"}],
        "basis": [_basis(e7, "start", "MESSAGE_TIME"), _basis(e7, "end", "MESSAGE_TIME")],
        "open_ended": True,
    }
    f3b = ms.add_fact(store, {
        "type": "Commitment",
        "tags": ["规则", "长期"],
        "subject_key": "agent:lead",
        "attribute": "work_stop_boundary",
        "value": "stop_before_18:00_rule",
        "statement": "六点前停手，高峰别开跑（长期规则）",
        "valid_time": vt_3b,
        "time_confidence": "RELATIVE_RESOLVED",
        "evidence_refs": [e7["id"]],
        "notes": "从首次说出时刻 16:07:05 起生效；原句未明示每天，freq=UNKNOWN 并留依据；open_ended 每次重算",
    }, at=SEED_NOW, reason="从 55415 抽取长期规则；频次未明示，freq=UNKNOWN")
    s3b = ms.derive_state(store, f3b["id"], now=SEED_NOW, recorded_at=SEED_NOW,
                          conflict_state="NONE",
                          reason="长期规则自 16:07:05 首次说出起生效；频次未知，不写死 DAILY，每次重算")

    # --- 断言关键期望（三真例落地可自检）---
    assert s1["status"] == "FUTURE", s1
    assert s2a["status"] == "CURRENT" and s2a["open_ended"] is True, s2a
    assert s2c["status"] == "UNKNOWN", s2c
    assert s3a_1630["status"] == "CURRENT" and s3a_1630["open_ended"] is False, s3a_1630
    assert s3a_1900["status"] == "HISTORICAL", s3a_1900
    assert s3b["status"] == "CURRENT" and s3b["open_ended"] is True, s3b
    import temporal
    for other, label in ((f2b, "B"), (f2c, "C")):
        c = temporal.detect_temporal_conflict(f2a, other)
        assert c.get("status") == "NO_CONFLICT" and c.get("reason") == "different_attribute", (label, c)

    errors = ms.validate_store(store)
    if errors:
        raise AssertionError("store validation failed: " + "; ".join(errors))
    if store_file:
        os.makedirs(os.path.dirname(store_file), exist_ok=True)
        ms.save_store(store, store_file, at=SEED_NOW)
    return store


if __name__ == "__main__":
    build()
    print("built", STORE_FILE)
