"""temporal.py — 时间语义标准化/区间/状态/冲突/历史（第一单实现）。

只做时间：不读写 BM25/检索索引/关系网，不读冻结 unseen 语料。
接口契约见 设计/02-temporal.py接口规范-v0.1-20261216.md。
"""

from __future__ import annotations

import copy
import hashlib
import re
from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_TZ = "Asia/Shanghai"
TYPES = {"Entity", "Event", "State", "Commitment"}
TIME_KINDS = {"POINT", "INTERVAL", "RECURRING", "UNKNOWN"}
BOUNDARY_KINDS = {"KNOWN", "UNKNOWN", "OPEN", "RELATIVE"}
PRECISIONS = {"YEAR", "MONTH", "DAY", "HOUR", "MINUTE", "SECOND", "UNKNOWN"}
OPS = {"CREATE", "UPDATE", "SUPERSEDE", "INVALIDATE", "DELETE"}
LAYERS = {"L0", "L1", "L2", "L3"}
DELETE_ALLOWED_KEYS = {
    "op", "target_layer", "target_id", "before_hash", "after_hash",
    "at", "reason", "evidence_refs",
}
RECURRENCE_FREQS = {"DAILY", "WEEKLY", "MONTHLY", "UNKNOWN"}
RECURRENCE_WINDOWS = {"BEFORE", "BETWEEN", "AT"}


class _InvalidTime(ValueError):
    pass


def _tz(name: str):
    try:
        return ZoneInfo(name)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"INVALID_TIMEZONE: {name}") from exc


def _parse_aware(value: Any, tz_name: str = DEFAULT_TZ) -> datetime:
    if not isinstance(value, str):
        raise _InvalidTime("not a string")
    try:
        dt = datetime.fromisoformat(value)
    except Exception as exc:  # noqa: BLE001
        raise _InvalidTime("bad RFC3339") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise _InvalidTime("timezone required")
    return dt.astimezone(_tz(tz_name))


def _infer_precision(value: str) -> str:
    if re.fullmatch(r"\d{4}", value):
        return "YEAR"
    if re.fullmatch(r"\d{4}-\d{2}", value):
        return "MONTH"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return "DAY"
    if "T" in value:
        if re.search(r"\d{2}:\d{2}:\d{2}", value):
            return "SECOND"
        return "MINUTE"
    raise _InvalidTime("unrecognized time string")


def _add_unit(dt: datetime, precision: str) -> datetime:
    if precision == "YEAR":
        return dt.replace(year=dt.year + 1)
    if precision == "MONTH":
        return (dt.replace(day=28) + timedelta(days=4)).replace(day=1)
    if precision == "DAY":
        return dt + timedelta(days=1)
    if precision == "HOUR":
        return dt + timedelta(hours=1)
    if precision == "MINUTE":
        return dt + timedelta(minutes=1)
    if precision == "SECOND":
        return dt + timedelta(seconds=1)
    raise _InvalidTime("unknown precision")


def _unit_bounds(at: Any, precision: Any, tz_name: str) -> tuple[datetime, datetime, str]:
    """把已知时间边界展开成该精度单位的 [start, end)。"""
    if not isinstance(at, str) or not at:
        raise _InvalidTime("missing at")
    tz = _tz(tz_name)
    if precision in (None, "UNKNOWN"):
        precision = _infer_precision(at)
    if precision not in PRECISIONS or precision == "UNKNOWN":
        raise _InvalidTime("invalid precision")
    if precision == "YEAR":
        if not re.fullmatch(r"\d{4}", at):
            raise _InvalidTime("bad YEAR")
        y = int(at)
        start = datetime(y, 1, 1, tzinfo=tz)
    elif precision == "MONTH":
        if not re.fullmatch(r"\d{4}-\d{2}", at):
            raise _InvalidTime("bad MONTH")
        y, m = map(int, at.split("-"))
        if not 1 <= m <= 12:
            raise _InvalidTime("bad month")
        start = datetime(y, m, 1, tzinfo=tz)
    elif precision == "DAY":
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", at):
            try:
                start = datetime.fromisoformat(at).replace(tzinfo=tz)
            except Exception as exc:  # noqa: BLE001
                raise _InvalidTime("bad DAY") from exc
        elif "T" in at:
            start = _parse_aware(at, tz_name).replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            raise _InvalidTime("bad DAY")
    else:
        dt = _parse_aware(at, tz_name)
        if precision == "HOUR":
            start = dt.replace(minute=0, second=0, microsecond=0)
        elif precision == "MINUTE":
            start = dt.replace(second=0, microsecond=0)
        else:  # SECOND
            start = dt.replace(microsecond=0)
    return start, _add_unit(start, precision), precision


def _validate_boundary(b: Any, tz_name: str) -> dict:
    if not isinstance(b, dict):
        raise _InvalidTime("boundary not object")
    kind = b.get("kind")
    if kind not in BOUNDARY_KINDS:
        raise _InvalidTime("bad boundary kind")
    out = {
        "kind": kind,
        "at": b.get("at"),
        "precision": b.get("precision"),
        "event_ref": b.get("event_ref"),
        "relation": b.get("relation"),
    }
    if kind == "KNOWN":
        unit_start, unit_end, precision = _unit_bounds(out["at"], out["precision"], tz_name)
        out["precision"] = precision
        out["_unit_start"] = unit_start
        out["_unit_end"] = unit_end
    else:
        out["at"] = b.get("at") if kind != "OPEN" else None
        out["precision"] = out.get("precision") if out.get("precision") in PRECISIONS else None
    return out


def _strip_internal(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_internal(v) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, list):
        return [_strip_internal(x) for x in obj]
    return obj


def _validate_valid_time(vt: Any, tz_name: str) -> dict:
    if not isinstance(vt, dict):
        raise _InvalidTime("valid_time not object")
    kind = vt.get("kind")
    if kind not in TIME_KINDS:
        raise _InvalidTime("bad valid_time kind")
    tz = vt.get("timezone") or tz_name
    _tz(tz)
    if kind == "UNKNOWN":
        return {"kind": "UNKNOWN", "timezone": tz, "start": {"kind": "UNKNOWN", "at": None, "precision": None}, "end": None, "open_ended": False, "_unknown": True}
    start_raw = vt.get("start")
    if kind == "POINT" and start_raw is None:
        raise _InvalidTime("POINT needs start")
    if start_raw is None:
        start_raw = {"kind": "OPEN", "at": None}
    start = _validate_boundary(start_raw, tz)
    end_raw = vt.get("end")
    if kind == "POINT":
        end = None
    elif end_raw is None:
        end = {"kind": "OPEN", "at": None, "precision": None, "event_ref": None, "relation": None}
    else:
        end = _validate_boundary(end_raw, tz)
    unknown = (kind == "UNKNOWN" or start.get("kind") in ("UNKNOWN", "RELATIVE")
               or (isinstance(end, dict) and end.get("kind") in ("UNKNOWN", "RELATIVE")))
    end_open = isinstance(end, dict) and end.get("kind") == "OPEN"
    open_ended = bool(end_open or (end is None and kind == "RECURRING"))
    if isinstance(vt.get("open_ended"), bool) and end_open:
        open_ended = True
    return {
        "kind": kind,
        "timezone": tz,
        "start": start,
        "end": end,
        "end_inclusive": bool(vt.get("end_inclusive", False)),
        "recurrence": vt.get("recurrence"),
        "open_ended": open_ended,
        "_unknown": unknown,
        "_raw": vt,
    }


def _normalize_valid_time(vt: dict) -> dict:
    return {
        "kind": vt.get("kind"),
        "timezone": vt.get("timezone"),
        "start": _strip_internal(vt.get("start")),
        "end": _strip_internal(vt.get("end")),
        "end_inclusive": bool(vt.get("end_inclusive", False)),
        "open_ended": bool(vt.get("open_ended", False)),
        "recurrence": copy.deepcopy(vt.get("recurrence")),
        "unknown": bool(vt.get("_unknown", False)),
    }


def _basis_entry(anchor: dict, boundary: str) -> dict:
    return {
        "boundary": boundary,
        "evidence_id": anchor.get("evidence_id"),
        "quote": anchor.get("quote"),
        "message_id": anchor.get("message_id"),
        "message_at": anchor.get("message_at"),
        "resolution_basis": "MESSAGE_TIME",
    }


def _norm_fail(status: str, error: str) -> dict:
    return {"ok": False, "status": status, "time_confidence": "UNKNOWN", "valid_time": None, "error": error}


def _norm_ok(valid_time: dict, confidence: str) -> dict:
    return {"ok": True, "status": "OK", "time_confidence": confidence, "valid_time": valid_time, "error": None}


def _point_vt(at: str, precision: str, tz: str, anchor: dict, relation: str = "AT") -> dict:
    return {
        "kind": "POINT",
        "timezone": tz,
        "start": {"kind": "KNOWN", "at": at, "precision": precision, "event_ref": None, "relation": None},
        "end": None,
        "end_inclusive": False,
        "recurrence": None,
        "expressions": [{"role": "AT", "raw": anchor.get("_expr"), "relation": relation, "precision_hint": precision}],
        "basis": [_basis_entry(anchor, "start")],
        "open_ended": False,
    }


def normalize_time(expression, anchor, *, timezone: str = DEFAULT_TZ) -> dict:
    """把一个原话时间表达标准化；只做词法/锚点解析，不判断状态、不查冲突。"""
    tz = _tz(timezone)
    if not isinstance(anchor, dict):
        return _norm_fail("REJECTED", "MISSING_ANCHOR")
    for k in ("session_id", "message_id", "message_at", "quote"):
        if not anchor.get(k):
            return _norm_fail("REJECTED", "MISSING_ANCHOR")
    try:
        msg_at = _parse_aware(anchor["message_at"], timezone)
    except _InvalidTime:
        return _norm_fail("REJECTED", "MISSING_ANCHOR")
    if not isinstance(expression, str) or not expression:
        return _norm_fail("REJECTED", "EXPRESSION_NOT_IN_QUOTE")
    quote = anchor.get("quote")
    if not isinstance(quote, str) or expression not in quote:
        return _norm_fail("REJECTED", "EXPRESSION_NOT_IN_QUOTE")

    a = dict(anchor)
    a["_expr"] = expression
    conf = "UNKNOWN"

    # 绝对日期（年/月/日）
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", expression):
        vt = _point_vt(expression, "DAY", timezone, a)
        return _norm_ok(vt, "EXPLICIT")
    if re.fullmatch(r"\d{4}-\d{2}", expression):
        vt = _point_vt(expression, "MONTH", timezone, a)
        return _norm_ok(vt, "EXPLICIT")
    if re.fullmatch(r"\d{4}", expression):
        vt = _point_vt(expression, "YEAR", timezone, a)
        return _norm_ok(vt, "EXPLICIT")

    # 今晚/明晚六点
    m = re.fullmatch(r"(今晚|明晚)六点", expression)
    if m:
        day = msg_at.date() + timedelta(days=1 if m.group(1) == "明晚" else 0)
        dt = datetime(day.year, day.month, day.day, 18, 0, 0, tzinfo=tz)
        at = dt.isoformat(timespec="seconds")
        vt = _point_vt(at, "MINUTE", timezone, a)
        vt["expressions"] = [{"role": "AT", "raw": expression, "relation": "AT", "precision_hint": "MINUTE"}]
        return _norm_ok(vt, "RELATIVE_RESOLVED")

    # 今天/昨天/明天
    m = re.fullmatch(r"(今天|昨天|明天)", expression)
    if m:
        delta = {"今天": 0, "昨天": -1, "明天": 1}[m.group(1)]
        day = msg_at.date() + timedelta(days=delta)
        vt = _point_vt(day.isoformat(), "DAY", timezone, a)
        return _norm_ok(vt, "RELATIVE_RESOLVED")

    # 去年
    if expression == "去年":
        y = msg_at.year - 1
        vt = {
            "kind": "INTERVAL",
            "timezone": timezone,
            "start": {"kind": "KNOWN", "at": str(y), "precision": "YEAR", "event_ref": None, "relation": None},
            "end": {"kind": "KNOWN", "at": str(y + 1), "precision": "YEAR", "event_ref": None, "relation": None},
            "end_inclusive": False,
            "recurrence": None,
            "expressions": [{"role": "START", "raw": expression, "relation": "AT", "precision_hint": "YEAR"}],
            "basis": [_basis_entry(a, "start"), _basis_entry(a, "end")],
            "open_ended": False,
        }
        return _norm_ok(vt, "RELATIVE_RESOLVED")

    # 六点前
    if expression == "六点前":
        if (msg_at.hour, msg_at.minute, msg_at.second) >= (18, 0, 0):
            return _norm_fail("UNKNOWN", "AMBIGUOUS_ANCHOR")
        end_dt = datetime(msg_at.year, msg_at.month, msg_at.day, 18, 0, 0, tzinfo=tz)
        vt = {
            "kind": "INTERVAL",
            "timezone": timezone,
            "start": {"kind": "OPEN", "at": None, "precision": None, "event_ref": None, "relation": None},
            "end": {"kind": "KNOWN", "at": end_dt.isoformat(timespec="seconds"), "precision": "MINUTE",
                    "event_ref": None, "relation": "BEFORE"},
            "end_inclusive": False,
            "recurrence": None,
            "expressions": [{"role": "END", "raw": expression, "relation": "BEFORE", "precision_hint": "MINUTE"}],
            "basis": [_basis_entry(a, "start"), _basis_entry(a, "end")],
            "open_ended": False,
        }
        return _norm_ok(vt, "RELATIVE_RESOLVED")

    if expression in ("后来", "之后"):
        return _norm_fail("UNKNOWN", "UNRESOLVED_RELATIVE")
    if expression == "最近":
        return _norm_fail("UNKNOWN", "AMBIGUOUS_REFERENCE")
    return _norm_fail("UNKNOWN", "UNSUPPORTED_EXPRESSION")


def _validate_recurrence(rec: Any, tz_name: str) -> dict:
    if not isinstance(rec, dict):
        raise ValueError("INVALID_RECURRENCE")
    freq = rec.get("freq")
    if freq not in RECURRENCE_FREQS:
        raise ValueError("INVALID_RECURRENCE")
    if freq == "UNKNOWN" and not (isinstance(rec.get("freq_basis"), str) and rec.get("freq_basis").strip()):
        raise ValueError("INVALID_RECURRENCE")
    if rec.get("window") not in RECURRENCE_WINDOWS:
        raise ValueError("INVALID_RECURRENCE")
    tm = rec.get("time")
    if not isinstance(tm, str) or not re.fullmatch(r"\d{2}:\d{2}", tm):
        raise ValueError("INVALID_RECURRENCE")
    hh, mm = map(int, tm.split(":"))
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError("INVALID_RECURRENCE")
    rtz = rec.get("timezone")
    if not isinstance(rtz, str):
        raise ValueError("INVALID_RECURRENCE")
    _tz(rtz)
    until, frm = rec.get("until"), rec.get("from")
    if until is not None:
        try:
            u = _parse_aware(until, rtz)
        except Exception as exc:  # noqa: BLE001
            raise ValueError("INVALID_RECURRENCE") from exc
        if frm is not None:
            try:
                f = _parse_aware(frm, rtz)
            except Exception as exc:  # noqa: BLE001
                raise ValueError("INVALID_RECURRENCE") from exc
            if u <= f:
                raise ValueError("INVALID_RECURRENCE")
    return copy.deepcopy(rec)


def parse_interval(valid_time_or_input=None, *, anchor=None, timezone: str = DEFAULT_TZ, **kwargs) -> dict:
    """校验/规范化区间。"""
    # 兼容位置参数或关键字
    if valid_time_or_input is None and "valid_time" in kwargs:
        valid_time_or_input = kwargs["valid_time"]
    raw = valid_time_or_input
    if isinstance(raw, dict) and "valid_time" in raw and isinstance(raw.get("valid_time"), dict):
        raw = raw["valid_time"]
    if isinstance(raw, dict) and "start_expr" in raw and "end_expr" in raw:
        if anchor is None:
            return {"ok": False, "error": "MISSING_ANCHOR"}
        s = normalize_time(raw["start_expr"], anchor, timezone=timezone)
        e = normalize_time(raw["end_expr"], anchor, timezone=timezone)
        if not s.get("ok") or not e.get("ok"):
            return {"ok": False, "error": "UNRESOLVED_RELATIVE"}
        raw = {"kind": "INTERVAL", "timezone": timezone,
               "start": s["valid_time"]["start"], "end": e["valid_time"]["start"],
               "end_inclusive": False}
    try:
        vt = _validate_valid_time(raw, timezone)
    except _InvalidTime:
        return {"ok": False, "error": "INVALID_TIME"}
    except Exception:
        return {"ok": False, "error": "INVALID_TIME"}

    if vt["kind"] == "RECURRING":
        try:
            vt["recurrence"] = _validate_recurrence(vt.get("recurrence"), vt.get("timezone") or timezone)
        except Exception:
            return {"ok": False, "error": "INVALID_RECURRENCE"}
        if isinstance(vt.get("end"), dict) and vt["end"].get("kind") in ("UNKNOWN", "RELATIVE"):
            vt["_unknown"] = True

    # open_ended 规则：end 为 null/OPEN 时必须 true
    end = vt.get("end")
    if vt["kind"] in ("INTERVAL", "RECURRING") and (end is None or (isinstance(end, dict) and end.get("kind") == "OPEN")):
        vt["open_ended"] = True
    elif vt["kind"] == "INTERVAL":
        vt["open_ended"] = bool(vt.get("open_ended", False)) if end is None else False

    if vt["kind"] == "INTERVAL":
        start = vt.get("start")
        end = vt.get("end")
        if (isinstance(start, dict) and isinstance(end, dict)
                and start.get("kind") == "KNOWN" and end.get("kind") == "KNOWN"):
            if start["_unit_start"] > end["_unit_start"]:
                return {"ok": False, "error": "INVALID_RANGE"}
    out = _normalize_valid_time(vt)
    out.update({"ok": True, "error": None})
    return out


def _interval_bounds_for_overlap(vt: dict) -> dict:
    kind = vt["kind"]
    open_ended = False
    if kind == "UNKNOWN":
        return {"unknown": True, "open_ended": False}
    start = vt.get("start") or {"kind": "OPEN"}
    end = vt.get("end")
    if kind == "POINT":
        end = start
    if start.get("kind") in ("UNKNOWN", "RELATIVE"):
        return {"unknown": True, "open_ended": open_ended}
    if end is None:
        end = {"kind": "OPEN", "at": None}
    if end.get("kind") in ("UNKNOWN", "RELATIVE"):
        return {"unknown": True, "open_ended": open_ended}
    if start.get("kind") == "OPEN":
        start_dt = None
        open_ended = True
    else:
        start_dt = start["_unit_start"]
    if end.get("kind") == "OPEN":
        end_dt = None
        open_ended = True
    else:
        end_dt = end["_unit_start"]
    end_incl = bool(vt.get("end_inclusive", False))
    if kind == "POINT":
        end_incl = True
    return {"unknown": False, "open_ended": open_ended, "start": start_dt, "end": end_dt,
            "end_inclusive": end_incl, "kind": kind}


def check_overlap(a, b, *, timezone: str = DEFAULT_TZ) -> dict:
    """纯区间结构关系；不判定业务对错、不改状态。"""
    if not isinstance(a, dict) or not isinstance(b, dict):
        return {"ok": False, "error": "INVALID_INPUT"}
    try:
        va = _validate_valid_time(a, a.get("timezone") or timezone)
        vb = _validate_valid_time(b, b.get("timezone") or timezone)
    except _InvalidTime:
        return {"ok": False, "error": "INVALID_TIME"}
    except Exception:
        return {"ok": False, "error": "INVALID_TIME"}
    ia = _interval_bounds_for_overlap(va)
    ib = _interval_bounds_for_overlap(vb)
    if ia["unknown"] or ib["unknown"]:
        return {"ok": True, "overlap": None, "relation": "UNKNOWN", "unknown": True,
                "open_ended": bool(ia.get("open_ended") or ib.get("open_ended")), "error": None}

    a_s, a_e = ia["start"], ia["end"]
    b_s, b_e = ib["start"], ib["end"]
    # 比较用哨兵：None 表示无界（仅在有向比较中按 -inf/+inf）
    def lt(x, y):  # x < y with None = -inf for starts handled separately
        return x < y

    # 计算重叠：半开区间 + 端点包含规则
    if a_e is not None and b_s is not None and a_e == b_s:
        overlap = bool(ia["end_inclusive"])
    elif b_e is not None and a_s is not None and b_e == a_s:
        overlap = bool(ib["end_inclusive"])
    else:
        a_before_b_end = (b_e is None) or (a_s is None) or (a_s < b_e)
        b_before_a_end = (a_e is None) or (b_s is None) or (b_s < a_e)
        overlap = bool(a_before_b_end and b_before_a_end)
        if a_s is None and b_e is None:
            overlap = True
        if a_e is None and b_s is None:
            overlap = True

    relation = "UNKNOWN"
    if not overlap:
        if a_e is not None and b_s is not None and a_e <= b_s:
            relation = "BEFORE"
        elif b_e is not None and a_s is not None and b_e <= a_s:
            relation = "AFTER"
        else:
            relation = "BEFORE"
    else:
        # SAME
        same = (a_s == b_s and a_e == b_e and ia["kind"] == ib["kind"]
                and (ia["end_inclusive"] == ib["end_inclusive"] or ia["kind"] == "POINT"))
        if same:
            relation = "SAME"
        else:
            def contains(x, y):
                xs_ok = True if x["start"] is None else (y["start"] is not None and x["start"] <= y["start"])
                if x["end"] is None:
                    xe_ok = True
                elif y["end"] is None:
                    xe_ok = False
                elif x["end"] > y["end"]:
                    xe_ok = True
                elif x["end"] < y["end"]:
                    xe_ok = False
                else:
                    xe_ok = (x["end_inclusive"] or not y["end_inclusive"])
                return xs_ok and xe_ok
            a_contains_b = contains(ia, ib)
            b_contains_a = contains(ib, ia)
            if a_contains_b and not b_contains_a:
                relation = "CONTAINS"
            elif b_contains_a and not a_contains_b:
                relation = "WITHIN"
            elif a_contains_b and b_contains_a:
                relation = "SAME"
            else:
                relation = "PARTIAL"
    return {"ok": True, "overlap": overlap, "relation": relation, "unknown": False,
            "open_ended": bool(ia["open_ended"] or ib["open_ended"]), "error": None}


def resolve_state(record, now, *, timezone: str = DEFAULT_TZ, conflicts=None) -> dict:
    """依据有效时间与当前时刻判定状态（只写规范化字段）。"""
    if not isinstance(record, dict) or "valid_time" not in record:
        return {"ok": False, "error": "INVALID_RECORD"}
    if record.get("type") not in TYPES:
        return {"ok": False, "error": "INVALID_RECORD"}
    try:
        now_dt = _parse_aware(now, timezone)
    except _InvalidTime:
        return {"ok": False, "error": "INVALID_TIME"}
    except ValueError:
        return {"ok": False, "error": "INVALID_TIME"}
    if not isinstance(record.get("valid_time"), dict):
        return {"ok": False, "error": "INVALID_RECORD"}
    if conflicts:
        for c in conflicts if isinstance(conflicts, list) else []:
            if isinstance(c, dict) and c.get("status") == "CONFLICT":
                return {"ok": True, "status": "DISPUTED", "evaluated_at": now_dt.isoformat(),
                        "open_ended": bool(record["valid_time"].get("open_ended", False)),
                        "code": "CONFLICT_PRESENT", "reason": "存在冲突记录，双方保留待验证"}

    vt_raw = record["valid_time"]
    if not isinstance(vt_raw, dict):
        return {"ok": False, "error": "INVALID_RECORD"}
    kind = vt_raw.get("kind")
    rtype = record.get("type")
    completion = record.get("completion")
    if kind == "UNKNOWN" or kind is None:
        if rtype == "Commitment" and completion not in ("done", "cancelled"):
            return {"ok": True, "status": "FUTURE", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                    "code": "COMMITMENT_TIME_UNKNOWN", "reason": "承诺未完成/未取消，时间未知"}
        return {"ok": True, "status": "UNKNOWN", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                "code": "TIME_UNKNOWN", "reason": "有效时间未知"}
    try:
        vt = _validate_valid_time(vt_raw, timezone)
    except _InvalidTime:
        return {"ok": True, "status": "UNKNOWN", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                "code": "UNRESOLVABLE", "reason": "有效时间结构无效"}
    if vt.get("_unknown"):
        if rtype == "Commitment" and completion not in ("done", "cancelled"):
            return {"ok": True, "status": "FUTURE", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                    "code": "COMMITMENT_TIME_UNKNOWN", "reason": "承诺未完成/未取消，时间未知"}
        return {"ok": True, "status": "UNKNOWN", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                "code": "TIME_UNKNOWN", "reason": "有效时间含未知边界"}

    if kind == "RECURRING":
        rec = vt.get("recurrence") or {}
        start = vt.get("start") or {}
        if start.get("kind") == "KNOWN":
            if now_dt < start["_unit_start"]:
                return {"ok": True, "status": "FUTURE", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                        "code": "RECURRENCE_NOT_STARTED", "reason": "规则尚未开始"}
        until = rec.get("until")
        if until is not None:
            try:
                until_dt = _parse_aware(until, rec.get("timezone") or vt.get("timezone") or timezone)
            except Exception:
                return {"ok": True, "status": "UNKNOWN", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                        "code": "UNRESOLVABLE", "reason": "until 无效"}
            if now_dt >= until_dt:
                return {"ok": True, "status": "HISTORICAL", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                        "code": "RECURRENCE_ENDED", "reason": "规则已到终止时间"}
        return {"ok": True, "status": "CURRENT", "evaluated_at": now_dt.isoformat(),
                "open_ended": until is None, "code": "RECURRENCE_ACTIVE",
                "reason": "规则处于生效期；未设 until 则 open_ended 为 true（每次重算）"}

    if kind == "POINT":
        start = vt.get("start")
        if not isinstance(start, dict) or start.get("kind") != "KNOWN":
            return {"ok": True, "status": "UNKNOWN", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                    "code": "TIME_UNKNOWN", "reason": "POINT 起点未知"}
        if now_dt < start["_unit_start"]:
            return {"ok": True, "status": "FUTURE", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                    "code": "POINT_IN_FUTURE", "reason": "时点在 now 之后"}
        if now_dt < start["_unit_end"]:
            return {"ok": True, "status": "CURRENT", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                    "code": "POINT_SAME_UNIT", "reason": "now 落在该精度单位内，不能更精确判定"}
        return {"ok": True, "status": "HISTORICAL", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                "code": "POINT_IN_PAST", "reason": "时点在 now 之前"}

    if kind == "INTERVAL":
        start = vt.get("start") or {"kind": "OPEN"}
        end = vt.get("end")
        end_inclusive = bool(vt.get("end_inclusive", False))
        if start.get("kind") == "KNOWN":
            su_start, su_end = start["_unit_start"], start["_unit_end"]
            prec = start.get("precision")
            if now_dt < su_start:
                return {"ok": True, "status": "FUTURE", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                        "code": "INTERVAL_NOT_STARTED", "reason": "区间尚未开始"}
            if now_dt < su_end and prec != "SECOND":
                return {"ok": True, "status": "UNKNOWN", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                        "code": "PRECISION_INSUFFICIENT", "reason": "now 落在起点精度单位内，无法判定"}
        if isinstance(end, dict) and end.get("kind") == "KNOWN":
            eu_start = end["_unit_start"]
            passed = (now_dt > eu_start) if end_inclusive else (now_dt >= eu_start)
            if passed:
                return {"ok": True, "status": "HISTORICAL", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                        "code": "INTERVAL_ENDED", "reason": "区间已结束"}
        open_ended = (end is None or (isinstance(end, dict) and end.get("kind") == "OPEN"))
        if open_ended:
            return {"ok": True, "status": "CURRENT", "evaluated_at": now_dt.isoformat(), "open_ended": True,
                    "code": "INTERVAL_OPEN", "reason": "区间在 now 前生效且无结束边界；open_ended 不是永久有效"}
        return {"ok": True, "status": "CURRENT", "evaluated_at": now_dt.isoformat(), "open_ended": False,
                "code": "INTERVAL_ACTIVE", "reason": "区间包含 now"}

    return {"ok": True, "status": "UNKNOWN", "evaluated_at": now_dt.isoformat(), "open_ended": False,
            "code": "UNRESOLVABLE", "reason": "无法落入判定规则"}


def _norm_value(v: Any) -> str:
    return re.sub(r"\s+", " ", str(v).strip()).casefold()


def detect_temporal_conflict(fact_a, fact_b, *, overlap=None) -> dict:
    """比较两条声明是否冲突；只检测，不删除、不覆盖。"""
    for fact in (fact_a, fact_b):
        if not isinstance(fact, dict):
            return {"ok": False, "error": "INVALID_FACT"}
        for k in ("id", "subject_key", "attribute", "value"):
            if k not in fact or fact.get(k) is None or fact.get(k) == "":
                return {"ok": False, "error": "INVALID_FACT"}

    if fact_a.get("subject_key") != fact_b.get("subject_key") or fact_a.get("attribute") != fact_b.get("attribute"):
        return {"ok": True, "status": "NO_CONFLICT", "reason": "different_attribute", "overlap": None, "error": None}

    sup_a = fact_a.get("supersedes") or []
    sup_b = fact_b.get("supersedes") or []
    if (isinstance(sup_a, list) and fact_b.get("id") in sup_a) or (isinstance(sup_b, list) and fact_a.get("id") in sup_b):
        return {"ok": True, "status": "NO_CONFLICT", "reason": "explicit_supersede", "overlap": None, "error": None}

    if _norm_value(fact_a.get("value")) == _norm_value(fact_b.get("value")):
        return {"ok": True, "status": "NO_CONFLICT", "reason": "same_value", "overlap": None, "error": None}

    va = fact_a.get("valid_time")
    vb = fact_b.get("valid_time")
    if va is None or vb is None:
        return {"ok": True, "status": "NEEDS_VERIFICATION", "reason": "temporal_invalid", "overlap": None, "error": None}

    if overlap is None:
        ov = check_overlap(va, vb)
    elif isinstance(overlap, dict):
        ov = overlap
    else:
        ov = {"ok": True, "overlap": bool(overlap), "unknown": False}

    if not ov.get("ok"):
        return {"ok": True, "status": "NEEDS_VERIFICATION", "reason": "temporal_invalid", "overlap": None, "error": None}
    if ov.get("unknown") or ov.get("overlap") is None:
        return {"ok": True, "status": "NEEDS_VERIFICATION", "reason": "temporal_unknown", "overlap": None, "error": None}
    if ov.get("overlap") is False:
        return {"ok": True, "status": "NO_CONFLICT", "reason": "not_overlapping", "overlap": False,
                "relation": ov.get("relation"), "error": None}
    return {"ok": True, "status": "CONFLICT", "reason": "same_attr_values_differ", "overlap": True,
            "relation": ov.get("relation"), "error": None}


def preserve_history(store, change) -> dict:
    """把变更追加到只追加日志；不修改/删除已有记录。DELETE 只留墓碑。"""
    if not isinstance(store, dict) or not isinstance(store.get("changes"), list):
        return {"ok": False, "error": "INVALID_TARGET"}
    if not isinstance(change, dict):
        return {"ok": False, "error": "MISSING_FIELD"}
    op = change.get("op")
    if op not in OPS:
        return {"ok": False, "error": "INVALID_OP"}
    if op == "DELETE":
        extra = set(change.keys()) - DELETE_ALLOWED_KEYS
        if extra:
            return {"ok": False, "error": "PRIVACY_FIELD_NOT_ALLOWED"}
    for k in ("target_layer", "target_id", "at", "reason"):
        if not change.get(k) or not isinstance(change.get(k), str):
            return {"ok": False, "error": "MISSING_FIELD"}
    if change.get("target_layer") not in LAYERS:
        return {"ok": False, "error": "INVALID_TARGET"}
    try:
        at_dt = _parse_aware(change["at"], DEFAULT_TZ)
    except _InvalidTime:
        return {"ok": False, "error": "INVALID_TIME"}
    except ValueError:
        return {"ok": False, "error": "INVALID_TIME"}
    if "evidence_refs" in change:
        refs = change.get("evidence_refs")
        if not isinstance(refs, list) or not all(isinstance(x, str) for x in refs):
            return {"ok": False, "error": "MISSING_FIELD"}

    entry = copy.deepcopy(change)
    utc_ts = at_dt.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    h8 = hashlib.sha256(f"{op}|{change['target_id']}|{change['at']}".encode("utf-8")).hexdigest()[:8]
    entry["id"] = f"chg_{utc_ts}_{h8}"
    if op == "DELETE":
        entry["tombstone"] = True
    store["changes"].append(copy.deepcopy(entry))
    return {"ok": True, "id": entry["id"], "entry": entry, "changes_count": len(store["changes"]), "error": None}
