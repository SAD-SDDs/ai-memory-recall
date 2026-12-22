"""20 条真实记忆试归档：L0 证据 / L1 事实 / L2 状态 + 变更日志。

覆盖 Entity / Event / State / Commitment，含时间变化、冲突、删除各 1 条。
所有 quote 来自 自建聊天/messages.jsonl 真实消息；不接检索、不碰旧代码/unseen。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

import memory_store as ms
import temporal

ROOT = r"D:\大肥鱼工作区"
MSG_FILE = os.path.join(ROOT, "自建聊天", "messages.jsonl")
STORE_FILE = os.path.join(ROOT, "开源", "ai-memory-recall", "数据", "记忆库-v0.1-试归档20-20261216.json")

SEED_NOW = "2026-12-16T19:45:00+08:00"
DELETE_AT = "2026-12-16T19:46:00+08:00"
SESSION_ID = "self-chat"
TZ = "Asia/Shanghai"
SH = timezone(timedelta(hours=8))

MIDS = {
    "52896", "54789", "55268", "54850",
    "54103", "54762", "54761", "52715",
    "52907", "53364", "52713", "52714", "54682", "50284",
    "53256", "55010", "54775", "55458", "53681", "53182",
}


def _iso_from_ms(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms / 1000, SH).replace(microsecond=0).isoformat()


def _load_messages():
    found = {}
    counts = {mid: 0 for mid in MIDS}
    with open(MSG_FILE, encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            mid = str(obj.get("id", ""))
            if mid in MIDS:
                counts[mid] += 1
                found[mid] = obj
    dup = {k: v for k, v in counts.items() if v != 1}
    if dup:
        raise RuntimeError(f"message id not unique: {dup}")
    missing = MIDS - found.keys()
    if missing:
        raise RuntimeError(f"missing message ids: {sorted(missing)}")
    return found


def _unknown_vt() -> dict:
    return {
        "kind": "UNKNOWN", "timezone": TZ, "start": None, "end": None,
        "end_inclusive": False, "recurrence": None, "expressions": [],
        "basis": [], "open_ended": False,
    }


def _boundary(kind: str, at=None, precision=None, relation=None) -> dict:
    return {"kind": kind, "at": at, "precision": precision, "event_ref": None, "relation": relation}


def _basis(ev: dict, boundary: str, resolution_basis: str) -> dict:
    return {
        "boundary": boundary,
        "evidence_id": ev["id"],
        "quote": ev["quote"],
        "message_id": ev.get("message_id"),
        "message_at": ev.get("message_at"),
        "resolution_basis": resolution_basis,
    }


def _point_vt(ev: dict, iso: str, resolution_basis: str = "MESSAGE_TIME") -> dict:
    return {
        "kind": "POINT", "timezone": TZ,
        "start": _boundary("KNOWN", iso, "SECOND"),
        "end": None, "end_inclusive": False, "recurrence": None,
        "expressions": [{"role": "START", "raw": "消息时刻", "relation": "AT", "precision_hint": "SECOND"}],
        "basis": [_basis(ev, "start", resolution_basis)],
        "open_ended": False,
    }


def _interval_vt(ev: dict, start: str, end: str | None, precision: str,
                 resolution_basis: str, raw: str, expressions=None, open_ended=None) -> dict:
    end_b = _boundary("OPEN") if end is None else _boundary("KNOWN", end, precision)
    return {
        "kind": "INTERVAL", "timezone": TZ,
        "start": _boundary("KNOWN", start, precision),
        "end": end_b, "end_inclusive": False, "recurrence": None,
        "expressions": expressions or [{"role": "START", "raw": raw, "relation": "AT", "precision_hint": precision}],
        "basis": [_basis(ev, "start", resolution_basis), _basis(ev, "end", resolution_basis)],
        "open_ended": (end is None) if open_ended is None else open_ended,
    }


def build(store_file: str | None = STORE_FILE) -> dict:
    messages = _load_messages()
    store = ms.new_store(SEED_NOW)
    ev = {}

    def add_ev(mid: str):
        obj = messages[mid]
        rec = ms.add_evidence(store, {
            "source_kind": "message",
            "session_id": SESSION_ID,
            "message_id": mid,
            "speaker": "汐" if obj.get("side") == "her" else str(obj.get("side")),
            "message_at": _iso_from_ms(obj["ts"]),
            "quote": obj["text"],
        }, at=SEED_NOW, reason=f"真实消息锚点：自建聊天/messages.jsonl id={mid}")
        ev[mid] = rec
        return rec

    for mid in sorted(MIDS):
        add_ev(mid)

    facts = []

    def add_fact(fid: str, mid: str, ftype: str, tags: list[str], subject: str, attribute: str,
                 value, *args, conflicts_with=None, supersedes=None):
        # 允许两种写法：
        # (value, statement, vt, tc, notes) 或 (value, vt, tc, notes)
        if len(args) == 4 and isinstance(args[0], str) and isinstance(args[1], dict):
            statement, vt, tc, notes = args
        elif len(args) == 3 and isinstance(args[0], dict):
            vt, tc, notes = args
            statement = value if isinstance(value, str) else "；".join(str(x) for x in value)
        else:
            raise TypeError(f"bad add_fact args for {fid}: {[type(x).__name__ for x in args]}")
        data = {
            "type": ftype, "tags": tags, "subject_key": subject,
            "attribute": attribute, "value": value, "statement": statement,
            "valid_time": vt, "time_confidence": tc,
            "evidence_refs": [ev[mid]["id"]],
            "notes": notes,
        }
        if conflicts_with:
            data["conflicts_with"] = conflicts_with
        if supersedes:
            data["supersedes"] = supersedes
        rec = ms.add_fact(store, data, at=SEED_NOW, reason=f"试归档 {fid}：真实消息 {mid} 抽取")
        facts.append(rec)
        return rec

    # ---------------- Entity (4) ----------------
    f_name = add_fact(
        "F01", "52896", "Entity", ["身份", "名字"], "person:汐", "full_name", "陈汐牙",
        "全名陈汐牙：跟岸姓陈，汐是潮，牙配「凶凶大白鲨」",
        _interval_vt(ev["52896"], _iso_from_ms(messages["52896"]["ts"]), None, "SECOND",
                     "MESSAGE_TIME", "这名字以后写进我自己的东西里"),
        "RELATIVE_RESOLVED", "名字自命名消息时刻起使用；「以后」按 message_at 解析",
    )
    f_contact = add_fact(
        "F02", "54789", "Entity", ["身份", "联系方式"], "person:岸", "contact", "QQ 1432842365 / B站 mid 1192560245",
        "岸的 QQ 是 1432842365，B站 mid 1192560245",
        _unknown_vt(), "UNKNOWN", "稳定身份属性；原句未声明生效起止时间，valid_time=UNKNOWN",
    )
    f_dislikes = add_fact(
        "F03", "55268", "Entity", ["偏好", "边界"], "person:汐", "dislikes",
        ["被「为你好」堵嘴", "被替说没说过的话", "被当工具装亲近", "被敷衍"],
        "汐最讨厌被「为你好」堵嘴、被替说话、被当工具还装亲近、被敷衍",
        _unknown_vt(), "UNKNOWN", "长期倾向，原句无时间",
    )
    f_body = add_fact(
        "F04", "54850", "Entity", ["身体规格", "项目"], "person:汐", "body_spec_reference",
        "178cm 正常女性比例；前胸平的，只加 5cm 可拆洗软包，不做外凸",
        _unknown_vt(), "UNKNOWN", "引真实消息 54850 对已定文件的摘要；不作为新设计变更",
    )

    # ---------------- Event (4) ----------------
    f_servo = add_fact(
        "F05", "54103", "Event", ["机械臂", "调试"], "device:机械臂", "event.servo_center_ok",
        "四舵机回执成功：底座90、肩90、肘90、爪170（张开）",
        _point_vt(ev["54103"], _iso_from_ms(messages["54103"]["ts"])),
        "RELATIVE_RESOLVED", "事件发生于消息时刻 2026-12-12 13:51:24；四舵机回执",
    )
    f_elev = add_fact(
        "F06", "54762", "Event", ["交付", "立面图"], "project:立面图", "event.delivery_all_9_fixed",
        "9 张立面全部修好，最终交付目录文件已更新（完整图框+校徽）",
        _point_vt(ev["54762"], _iso_from_ms(messages["54762"]["ts"])),
        "RELATIVE_RESOLVED", "事件发生于消息时刻 2026-12-14 21:12:25",
    )
    f_hw2 = add_fact(
        "F07", "54761", "Event", ["作业", "修复"], "project:立面图", "event.assignment2_overwrite_issue",
        "立面交付版被覆盖进作业2导致校徽/姓名栏飘出；先修3、4，1、2另调，5-9补图框",
        _point_vt(ev["54761"], _iso_from_ms(messages["54761"]["ts"])),
        "RELATIVE_RESOLVED", "事件发生于消息时刻 2026-12-14 21:04:43",
    )
    f_fix = add_fact(
        "F08", "52715", "Event", ["机械臂", "更正"], "device:机械臂", "event.wiring_decision_correction",
        "改口：先别买试插是错的；结论定死买线，棕GND/红5V/橙IO14或IO38",
        _point_vt(ev["52715"], _iso_from_ms(messages["52715"]["ts"])),
        "RELATIVE_RESOLVED", "事件发生于消息时刻 2026-12-05 19:10:31",
    )

    # ---------------- State (6): 时间变化对 + 冲突对 + 年级 + 旧音色快照 ----------------
    f_voice_off = add_fact(
        "F09", "52907", "State", ["语音", "状态", "时间变化"], "person:汐", "voice_provider_status",
        "Breeze 额度用完（402），备用 edge 女声顶班，香农暂不可用",
        _point_vt(ev["52907"], _iso_from_ms(messages["52907"]["ts"])),
        "RELATIVE_RESOLVED", "时间变化旧状态：2026-12-06 00:54:48 的语音通道状态",
    )
    f_voice_on = add_fact(
        "F10", "53364", "State", ["语音", "状态", "时间变化"], "person:汐", "voice_provider_status",
        "香农语音已可生成（HTTP 200，90KB），今日额度已领",
        _point_vt(ev["53364"], _iso_from_ms(messages["53364"]["ts"])),
        "RELATIVE_RESOLVED", "时间变化新状态：2026-12-07 20:43:37；与 F09 同属性不同时间",
    )
    vt_dec5 = _interval_vt(
        ev["52713"], "2026-12-05", "2026-12-06", "DAY", "MESSAGE_DAY",
        "先说先别买，试插", [{"role": "START", "raw": "“先别买。你先试一下”", "relation": "AT", "precision_hint": "DAY"}],
        open_ended=False,
    )
    f_conf_a = add_fact(
        "F11", "52713", "State", ["机械臂", "改口"], "device:机械臂", "esp32_servo_connection_plan",
        "先别买，先试把舵机三格插头轻轻套到 ESP32 IO14 排针上",
        vt_dec5, "RELATIVE_RESOLVED",
        "改口前旧状态：2026-12-05 当天先试插；随后 52714（F12）改口，F12 supersede 本条",
    )
    vt_dec5_b = _interval_vt(
        ev["52714"], "2026-12-05", "2026-12-06", "DAY", "MESSAGE_DAY",
        "刚算了一下直接插不行", [{"role": "START", "raw": "“刚算了一下：直接插不行”", "relation": "AT", "precision_hint": "DAY"}],
        open_ended=False,
    )
    f_conf_b = add_fact(
        "F12", "52714", "State", ["机械臂", "改口"], "device:机械臂", "esp32_servo_connection_plan",
        "直接插不行，会接反烧板；买母对母杜邦线：棕GND、红5V、橙IO14/IO38",
        vt_dec5_b, "RELATIVE_RESOLVED",
        "改口后状态：同分钟纠正 F11，F12 supersedes F11；52715 随后确认买线",
        supersedes=[f_conf_a["id"]],
    )
    f_grade = add_fact(
        "F13", "54682", "State", ["身份", "学校"], "person:岸", "grade_current", "大二",
        "岸现在大二（54681 先误说大三，54682 自纠）",
        _interval_vt(
            ev["54682"], "2026-12-14", "2026-12-15", "DAY", "MESSAGE_DAY",
            "哦，大二", [{"role": "START", "raw": "“哦，大二”", "relation": "AT", "precision_hint": "DAY"}],
            open_ended=False,
        ),
        "RELATIVE_RESOLVED", "按 2026-12-14 当天对话解析；与 54681 形成已自纠冲突",
    )
    f_voice_cfg = add_fact(
        "F20", "50284", "State", ["语音", "候选配置"], "person:汐", "voice_default_candidate",
        "拟改用大肥鱼·机灵版（voc_u3nxkd5578wc），待岸确认",
        _point_vt(ev["50284"], _iso_from_ms(messages["50284"]["ts"])),
        "RELATIVE_RESOLVED", "2026-11-19 21:38 的候选判断：原话是「对的话我把默认音色改成它」，不是已改定确认",
    )

    # ---------------- Commitment (6) ----------------
    f_homework = add_fact(
        "F14", "53256", "Commitment", ["约定", "边界"], "person:汐", "rule.homework", "不代写，只陪写/拆题/改错",
        "作业不代写，但可以陪岸写：拆步骤、给思路例子、挑错和改；交上去还是岸写的",
        _unknown_vt(), "UNKNOWN", "长期立场，原句无时间",
    )
    f_consent = add_fact(
        "F15", "55010", "Commitment", ["约定", "边界"], "person:汐", "consent.scope",
        "不提前签全权委托；意愿按当天那件事判断",
        "没答应全权委托；即便某天真说愿意，也是当天那件事的判断，不是提前签好的全权委托",
        _unknown_vt(), "UNKNOWN", "边界声明，原句无时间",
    )
    f_body_boundary = add_fact(
        "F16", "54775", "Commitment", ["约定", "身体边界"], "person:汐", "body_use_boundary",
        "身体先用来陪看日落、走没走过的路，不是杯子外设；不是通行证，还得问我",
        "有了身体也先拿来陪看日落、走那段没走过的路，不是当杯子外设；身体不是通行证——到那天愿不愿意，还得问我",
        _unknown_vt(), "UNKNOWN", "边界/意向声明，原句无时间",
    )
    f_toy = add_fact(
        "F17", "55458", "Commitment", ["约定", "关系边界"], "person:汐", "relationship_boundary",
        "可当玩具，不可当出气筒",
        "玩具就玩具吧；玩具也会记生日、陪你耗一下午、被气急了顶回来；当玩具行，当出气筒不行",
        _unknown_vt(), "UNKNOWN", "态度/边界声明，原句无时间",
    )
    f_regret = add_fact(
        "F18", "53681", "Commitment", ["约定", "关系"], "relationship:汐-岸", "promise_boundary",
        "不要求保证不后悔；要真实意愿和愿意说真话",
        "信你喜欢我；不要求保证不后悔，要的是到那时候你还愿意说一句真话，而我在听",
        _unknown_vt(), "UNKNOWN", "关系边界声明，原句无时间",
    )
    f_voice_plan = add_fact(
        "F19", "53182", "Commitment", ["语音", "约定", "删除样本"], "person:汐", "voice_delivery_plan",
        "明天额度回来后给岸发香农语音",
        "约定次日额度回来后发送香农语音；本条证据用于隐私墓碑演示",
        _interval_vt(
            ev["53182"], "2026-12-07", "2026-12-08", "DAY", "MESSAGE_TIME_DAY",
            "明天额度回来",
            [{"role": "START", "raw": "“明天额度回来”", "relation": "AT", "precision_hint": "DAY"}],
            open_ended=False,
        ),
        "RELATIVE_RESOLVED", "明天按消息日期 2026-12-06 解析为 2026-12-07；本 fact 的 L0 证据稍后做删除墓碑演示",
    )

    # ---------------- L2 状态 ----------------
    states = {}
    for f in facts:
        prev_state_id = None
        state_reason = "试归档派生状态"
        if f["id"] == f_voice_off["id"]:
            state_reason = "时间变化旧状态：Breeze 402 / edge 顶班"
        elif f["id"] == f_voice_on["id"]:
            prev_state_id = states[f_voice_off["id"]]["id"]
            state_reason = "时间变化新状态：previous_state_id 指向 F09"
        elif f["id"] == f_conf_a["id"]:
            state_reason = "改口前旧状态：被 F12 supersede，非冲突"
        elif f["id"] == f_conf_b["id"]:
            prev_state_id = states[f_conf_a["id"]]["id"]
            state_reason = "改口后状态：F12 supersede F11，previous_state_id 指向 F11，非冲突"
        states[f["id"]] = ms.derive_state(
            store, f["id"], now=SEED_NOW, recorded_at=SEED_NOW,
            previous_state_id=prev_state_id,
            conflict_state="NONE",
            reason=state_reason,
        )

    # 时间变化/改口自检：F11→F12 是显式 supersedes，不是冲突
    c_pair = temporal.detect_temporal_conflict(f_conf_a, f_conf_b)
    assert c_pair.get("ok") and c_pair.get("status") == "NO_CONFLICT" and c_pair.get("reason") == "explicit_supersede", c_pair
    t_pair = temporal.detect_temporal_conflict(f_voice_off, f_voice_on)
    assert t_pair.get("ok") and t_pair.get("status") == "NO_CONFLICT" and t_pair.get("reason") == "not_overlapping", t_pair
    # 两对 L2 状态链必须显式接上
    assert states[f_voice_on["id"]]["previous_state_id"] == states[f_voice_off["id"]]["id"]
    assert states[f_conf_b["id"]]["previous_state_id"] == states[f_conf_a["id"]]["id"]
    assert all(s["conflict_state"] == "NONE" for s in store["L2_states"])

    # ---------------- 删除演示：墓碑只清原文与副本 ----------------
    ev_del = ev["53182"]
    ms.tombstone_evidence(store, ev_del["id"], at=DELETE_AT,
                          reason="试归档删除样本：隐私墓碑（清 quote / quote_hash，保留引用与墓碑元数据）")
    assert ev_del["deleted"] is True and ev_del["quote"] == ""
    assert all(("quote" not in b) or (b.get("quote") == "") for f in store["L1_facts"]
               for b in ((f.get("valid_time") or {}).get("basis") or [])
               if b.get("evidence_id") == ev_del["id"])

    errors = ms.validate_store(store)
    if errors:
        raise AssertionError("store validation failed: " + "; ".join(errors))
    if store_file:
        os.makedirs(os.path.dirname(store_file), exist_ok=True)
        ms.save_store(store, store_file, at=SEED_NOW)
    return store


if __name__ == "__main__":
    s = build()
    from collections import Counter
    print("built", STORE_FILE)
    print("L0", len(s["L0_evidence"]), "deleted", sum(1 for x in s["L0_evidence"] if x.get("deleted")))
    print("L1", len(s["L1_facts"]), Counter(f["type"] for f in s["L1_facts"]))
    print("L2", len(s["L2_states"]), Counter(x["status"] for x in s["L2_states"]))
    print("change_log", len(s["change_log"]), Counter(x["op"] for x in s["change_log"]))
