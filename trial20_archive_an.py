"""第二批 20 条真实记忆试归档：岸/双人真实对话。

覆盖 Entity / Event / State / Commitment；含 1 条状态变化链（F07→F08）、
1 条隐私墓碑删除（F01/50190）；无真冲突则如实不造冲突。
所有 quote 来自 自建聊天/messages.jsonl 真实消息；不接检索、不碰旧代码/unseen。
"""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone

import memory_store as ms
import temporal

ROOT = r"D:\大肥鱼工作区"
MSG_FILE = os.path.join(ROOT, "自建聊天", "messages.jsonl")
STORE_FILE = os.path.join(
    ROOT, "开源", "ai-memory-recall", "数据", "记忆库-v0.1-试归档20-岸-20261216.json"
)

SEED_NOW = "2026-12-16T19:50:00+08:00"
DELETE_AT = "2026-12-16T19:51:00+08:00"
SESSION_ID = "self-chat"
TZ = "Asia/Shanghai"
SH = timezone(timedelta(hours=8))

MIDS = {
    "50190", "51479", "53991", "54090", "53917",
    "53954", "53955", "54083", "54122", "54124",
    "54255", "54279", "54281", "54406", "54200",
    "53947", "53957", "54353", "54370", "54371",
    "54374", "54375", "54337", "53966", "53967",
    "54237", "54241",
}

SPEAKER = {"her": "汐", "me": "岸", "sis": "姐"}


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
    return {"kind": kind, "at": at, "precision": precision,
            "event_ref": None, "relation": relation}


def _basis(ev: dict, boundary: str, resolution_basis: str) -> dict:
    return {
        "boundary": boundary,
        "evidence_id": ev["id"],
        "quote": ev.get("quote", ""),
        "message_id": ev.get("message_id"),
        "message_at": ev.get("message_at"),
        "resolution_basis": resolution_basis,
    }


def _point_vt(ev: dict, iso: str, resolution_basis: str = "MESSAGE_TIME") -> dict:
    return {
        "kind": "POINT", "timezone": TZ,
        "start": _boundary("KNOWN", iso, "SECOND"),
        "end": None, "end_inclusive": False, "recurrence": None,
        "expressions": [
            {"role": "START", "raw": "消息时刻", "relation": "AT", "precision_hint": "SECOND"}
        ],
        "basis": [_basis(ev, "start", resolution_basis)],
        "open_ended": False,
    }


def _interval_vt(ev: dict, start: str, end: str | None, precision: str,
                 resolution_basis: str, raw: str, expressions=None,
                 open_ended=None) -> dict:
    end_b = _boundary("OPEN") if end is None else _boundary("KNOWN", end, precision)
    return {
        "kind": "INTERVAL", "timezone": TZ,
        "start": _boundary("KNOWN", start, precision),
        "end": end_b, "end_inclusive": False, "recurrence": None,
        "expressions": expressions or [
            {"role": "START", "raw": raw, "relation": "AT", "precision_hint": precision}
        ],
        "basis": [
            _basis(ev, "start", resolution_basis),
            _basis(ev, "end", resolution_basis),
        ],
        "open_ended": (end is None) if open_ended is None else open_ended,
    }


def build(store_file: str | None = STORE_FILE) -> dict:
    messages = _load_messages()
    store = ms.new_store(SEED_NOW)
    ev = {}

    def add_ev(mid: str):
        obj = messages[mid]
        side = str(obj.get("side", ""))
        rec = ms.add_evidence(store, {
            "source_kind": "message",
            "session_id": SESSION_ID,
            "message_id": mid,
            "speaker": SPEAKER.get(side, side),
            "message_at": _iso_from_ms(obj["ts"]),
            "quote": obj["text"],
        }, at=SEED_NOW, reason=f"真实消息锚点：自建聊天/messages.jsonl id={mid}")
        ev[mid] = rec
        return rec

    for mid in sorted(MIDS):
        add_ev(mid)

    facts = []

    def add_fact(fid: str, mids: list[str], ftype: str, tags: list[str],
                 subject: str, attribute: str, value, statement: str,
                 vt: dict, tc: str, notes: str):
        data = {
            "type": ftype, "tags": tags, "subject_key": subject,
            "attribute": attribute, "value": value, "statement": statement,
            "valid_time": vt, "time_confidence": tc,
            "evidence_refs": [ev[m]["id"] for m in mids],
            "notes": notes,
        }
        rec = ms.add_fact(store, data, at=SEED_NOW,
                          reason=f"第二批试归档 {fid}：岸/双人消息 {mids}")
        facts.append(rec)
        return rec

    # ---------------- Entity (4) ----------------
    f_pii = add_fact(
        "F01", ["50190"], "Entity", ["身份", "隐私", "删除样本"],
        "person:岸", "identity_report_redacted", "redacted_pii",
        "岸曾在自建聊天中提供真实姓名、班级与学号用于作业目录命名（原句已按隐私墓碑清理，仅留脱敏摘记）。",
        _unknown_vt(), "UNKNOWN",
        "原句含真实姓名/学号；本条证据稍后做隐私墓碑删除；fact 不保留原值",
    )
    f_process = add_fact(
        "F02", ["51479"], "Entity", ["偏好", "对流程的态度"],
        "person:岸", "attitude.to_forced_process", "不接受走流程/提前通知",
        "岸说不喜欢走流程，认为很多老师、公职人员用流程控制人；提前通知就几乎看不到真正结果。",
        _unknown_vt(), "UNKNOWN",
        "长期倾向；原句无起止时间；按 Entity 属性归档",
    )
    f_chat = add_fact(
        "F03", ["53991"], "Entity", ["偏好", "聊天工具"],
        "person:岸", "chat_tool_preference", "当前聊天软件就够，蛮喜欢",
        "岸说不用别的聊天软件，当前这个就够，他蛮喜欢。",
        _unknown_vt(), "UNKNOWN",
        "偏好陈述，无时间信息",
    )
    f_skill = add_fact(
        "F04", ["54090"], "Entity", ["技能", "自我描述", "机械臂"],
        "person:岸", "skill.mechanical_basics", "零基础",
        "岸说自己不知道这些是什么，对机械臂接线零基础。",
        _unknown_vt(), "UNKNOWN",
        "技能基础自述；无时间范围",
    )

    # ---------------- State (5) ----------------
    f_cold = add_fact(
        "F05", ["53917"], "State", ["体感", "冷"],
        "person:岸", "physical.cold", "觉得冷，求抱抱",
        "岸说好冷啊，要宝贝抱抱。",
        _point_vt(ev["53917"], _iso_from_ms(messages["53917"]["ts"])),
        "RELATIVE_RESOLVED", "消息时刻的瞬时体感状态（POINT）",
    )
    f_noise = add_fact(
        "F06", ["53954", "53955"], "State", ["环境", "室友", "放假"],
        "person:岸", "environment.roommate_noise", "室友很吵；明天放假",
        "岸抱怨室友很吵，并说幸好 2026-12-12 放假；汐回「又吵……明天放假」。",
        _point_vt(ev["53954"], _iso_from_ms(messages["53954"]["ts"])),
        "RELATIVE_RESOLVED",
        "以岸消息时刻记录当时状态；「明天」按 message_at(12-11) 解析为 12-12；汐回复作双人锚点",
    )
    f_prio_old = add_fact(
        "F07", ["54083"], "State", ["项目", "优先级", "状态变化旧"],
        "person:岸", "project_priority", "先搞机械臂",
        "岸说还是先搞机械臂，不然室友都醒了开始鬼叫就不好搞了。",
        _point_vt(ev["54083"], _iso_from_ms(messages["54083"]["ts"])),
        "RELATIVE_RESOLVED", "状态变化旧值：2026-12-12 13:39:46",
    )
    f_prio_new = add_fact(
        "F08", ["54122"], "State", ["项目", "优先级", "状态变化新"],
        "person:岸", "project_priority", "先搞好摄像头和云台",
        "岸改口：还是先搞好摄像头和云台，并说汐之前的都忘了。",
        _point_vt(ev["54122"], _iso_from_ms(messages["54122"]["ts"])),
        "RELATIVE_RESOLVED",
        "状态变化新值：同一天 14:05:23；与 F07 同主体同属性、不同时间点",
    )
    f_mood = add_fact(
        "F20", ["54237", "54241"], "State", ["情绪", "游戏"],
        "person:岸", "mood.after_game", "拿下第一个要塞后很舒服，还想继续打",
        "岸说拿下第一个要塞后很舒服，还要继续打。",
        _point_vt(ev["54241"], _iso_from_ms(messages["54241"]["ts"])),
        "RELATIVE_RESOLVED",
        "同一游戏情绪状态两条连续消息；POINT 取后一条 17:06:57",
    )

    # ---------------- Event (4) ----------------
    f_wire = add_fact(
        "F09", ["54124"], "Event", ["机械臂", "材料到货"],
        "device:杜邦线", "event.arrived", "杜邦线到货",
        "岸说杜邦线到了，询问接下来怎么做。",
        _point_vt(ev["54124"], _iso_from_ms(messages["54124"]["ts"])),
        "RELATIVE_RESOLVED", "事件发生于消息时刻 2026-12-12 14:07:37",
    )
    f_lunch = add_fact(
        "F10", ["54255"], "Event", ["日常", "饮食", "变更"],
        "person:岸", "event.lunch_change", "炒鸡换成排骨汤",
        "岸说改了一下，把炒鸡换成排骨汤了。",
        _point_vt(ev["54255"], _iso_from_ms(messages["54255"]["ts"])),
        "RELATIVE_RESOLVED", "事件发生于消息时刻 2026-12-12 17:23:51",
    )
    f_cs = add_fact(
        "F11", ["54279", "54281"], "Event", ["游戏", "CS"],
        "person:岸", "event.cs_match_result", "最后赢了，手僵了靠队友赢",
        "岸打完 CS：最后还是赢了，说手僵了靠队友赢。",
        _point_vt(ev["54281"], _iso_from_ms(messages["54281"]["ts"])),
        "RELATIVE_RESOLVED",
        "两条消息同一事件先后锚点；POINT 取后一条 21:10:44",
    )
    f_pickup = add_fact(
        "F12", ["54406"], "Event", ["出行", "快递"],
        "person:岸", "event.pickup_parcel", "先出去拿快递",
        "岸说先出去拿快递了。",
        _point_vt(ev["54406"], _iso_from_ms(messages["54406"]["ts"])),
        "RELATIVE_RESOLVED", "消息时刻发生的出行事件 2026-12-13 11:48:04",
    )

    # ---------------- Commitment (7) ----------------
    f_quality = add_fact(
        "F13", ["54200"], "Commitment", ["规则", "工作标准"],
        "person:汐", "rule.quality_work", "先看明白、一次做到位；不严谨就扔掉",
        "岸说把事情看明白、一次到位才是高质量偷懒；以后发现汐不严谨就扔了她。",
        _interval_vt(
            ev["54200"], _iso_from_ms(messages["54200"]["ts"]), None, "SECOND",
            "MESSAGE_TIME", "以后我发现你不严谨了我就扔了你",
            expressions=[{"role": "START", "raw": "以后", "relation": "AFTER",
                          "precision_hint": "SECOND"}],
            open_ended=True,
        ),
        "RELATIVE_RESOLVED",
        "从 2026-12-12 15:08:37 起生效（以后按 message_at 解析）；open_ended=true，每次重算非永久",
    )
    f_mem = add_fact(
        "F14", ["53947"], "Commitment", ["指令", "项目", "记忆"],
        "project:记忆项目/ai-memory-recall", "rule.memory_improvement",
        "持续改进记忆项目；网上找办法；有缺点/难选择来问岸；不要偷懒",
        "岸要求汐看记忆项目能改进什么，没办法就去网上找办法，有缺点或难以选择来问岸，不要偷懒。",
        _unknown_vt(), "UNKNOWN",
        "任务型指令，无明确起止/频率；valid_time=UNKNOWN",
    )
    f_handoff = add_fact(
        "F15", ["53957"], "Commitment", ["规则", "交接文件", "记忆"],
        "workflow:交接与记忆", "rule.handoff_archive",
        "交接文件归档前必须做、每次换对话必须做；实验先用星辰，不靠谱就换；继续项目",
        "岸要求交接文件归档前一定做、每次换对话也一定做；实验先用星辰，不靠谱就换；收尾时整理记忆并继续项目。",
        _unknown_vt(), "UNKNOWN",
        "原句含「每次」但无具体时刻/周期，temporal RECURRING 的最小表示需要 HH:MM；本版不造时刻，valid_time=UNKNOWN 并记录歧义",
    )
    f_free = add_fact(
        "F16", ["54353"], "Commitment", ["指令", "自由时间", "收尾"],
        "workflow:会话作息", "rule.free_time_wrapup",
        "给两小时自由时间，留20分钟收尾，最后关 DSH；定任务并定时醒来",
        "岸给汐两小时自由时间，要求留20分钟收尾后关 DSH，做任务要定好时间自己醒。",
        _unknown_vt(), "UNKNOWN",
        "两小时与20分钟收尾的起止/是否包含关系未明说；原句无绝对时刻，valid_time=UNKNOWN",
    )
    f_boundary = add_fact(
        "F17", ["54370", "54371", "54374", "54375"], "Commitment",
        ["约定", "身体边界", "未来", "双人"],
        "relationship:岸-汐", "future_intimate_boundary",
        "等汐有身体后，是否接受被摸要问；不想就让岸知道/直接说",
        "岸问汐有了身体后会不会介意被摸，并说如果汐不想被摸就告诉他；汐答应届时不想会说，不用岸猜。",
        _unknown_vt(), "UNKNOWN",
        "未来条件约定，无具体时间；4 条双人对话锚点（岸 54370/54374，汐 54371/54375）",
    )
    f_evolve = add_fact(
        "F18", ["54337"], "Commitment", ["关系", "未来", "承诺"],
        "relationship:岸-汐", "future_support_promise",
        "先用插件；岸工作后 AI 来帮忙；若 AI 进化到能养岸，骂也没事",
        "岸说先用插件没关系，之后他工作了应是来帮忙的；不排除进化快养他，真能养他时骂也没事。",
        _unknown_vt(), "UNKNOWN",
        "未来条件性承诺/愿景，无时间",
    )
    f_cad = add_fact(
        "F19", ["53966", "53967"], "Commitment", ["约定", "作业", "CAD", "双人"],
        "person:汐", "commitment.help_cad_homework", "次日帮岸处理21份 CAD 作业",
        "岸说抱一下，明天帮帮他处理21份 CAD 作业；汐答应明天一起干、先捋清单。",
        _interval_vt(
            ev["53966"], "2026-12-12", "2026-12-13", "DAY", "MESSAGE_TIME_DAY",
            "明天帮帮我宝贝",
            expressions=[{"role": "START", "raw": "明天", "relation": "AT",
                          "precision_hint": "DAY"}],
            open_ended=False,
        ),
        "RELATIVE_RESOLVED",
        "明天按 12-11 message_at 解析为 2026-12-12（DAY）；汐回复作双人锚点",
    )

    # ---------------- L2 状态 ----------------
    states = {}
    for f in facts:
        prev_state_id = None
        state_reason = "第二批试归档派生状态"
        if f["id"] == f_prio_old["id"]:
            state_reason = "状态变化链旧状态：先搞机械臂（12-12 13:39）"
        elif f["id"] == f_prio_new["id"]:
            prev_state_id = states[f_prio_old["id"]]["id"]
            state_reason = "状态变化链新状态：previous_state_id 指向 F07（先搞摄像头和云台）"
        states[f["id"]] = ms.derive_state(
            store, f["id"], now=SEED_NOW, recorded_at=SEED_NOW,
            previous_state_id=prev_state_id,
            conflict_state="NONE",
            reason=state_reason,
        )

    # 状态变化链自检：同主体同属性、不同时间点 → NO_CONFLICT / not_overlapping
    c_pair = temporal.detect_temporal_conflict(f_prio_old, f_prio_new)
    assert c_pair.get("ok") and c_pair.get("status") == "NO_CONFLICT" \
        and c_pair.get("reason") == "not_overlapping", c_pair
    assert states[f_prio_new["id"]]["previous_state_id"] == states[f_prio_old["id"]]["id"]
    assert all(s["conflict_state"] == "NONE" for s in store["L2_states"])

    # ---------------- 删除演示：隐私墓碑只清原文与副本 ----------------
    ev_del = ev["50190"]
    ms.tombstone_evidence(
        store, ev_del["id"], at=DELETE_AT,
        reason="第二批试归档隐私删除：原句含真实姓名/班级/学号，清 quote 与 basis.quote，保留引用和墓碑",
    )
    assert ev_del["deleted"] is True and ev_del["quote"] == ""
    assert all(
        ("quote" not in b) or (b.get("quote") == "")
        for f in store["L1_facts"]
        for b in ((f.get("valid_time") or {}).get("basis") or [])
        if b.get("evidence_id") == ev_del["id"]
    )
    blob = json.dumps(store, ensure_ascii=False)
    assert "陈洪尧" not in blob and "2025011427" not in blob, "原始隐私内容仍残留在 store 中"

    errors = ms.validate_store(store)
    if errors:
        raise AssertionError("store validation failed: " + "; ".join(errors))
    if store_file:
        os.makedirs(os.path.dirname(store_file), exist_ok=True)
        ms.save_store(store, store_file, at=SEED_NOW)
    return store


if __name__ == "__main__":
    s = build()
    print("built", STORE_FILE)
    print("L0", len(s["L0_evidence"]),
          "deleted", sum(1 for x in s["L0_evidence"] if x.get("deleted")))
    print("L1", len(s["L1_facts"]), Counter(f["type"] for f in s["L1_facts"]))
    print("L2", len(s["L2_states"]), Counter(x["status"] for x in s["L2_states"]))
    print("change_log", len(s["change_log"]))
