"""最小 JSON 记忆库 v0.1：L0 证据 / L1 事实 / L2 状态 + 变更日志。

范围：按 01-最小数据模型-v0.1-20261216.md 落三例；不接检索、不改旧代码。
时间标准化/状态判定/冲突/历史由 temporal.py 负责。
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import unicodedata
from datetime import datetime, timezone

import temporal

SCHEMA_VERSION = "0.1"
LAYERS = ("L0", "L1", "L2", "L3")
FACT_TYPES = {"Entity", "Event", "State", "Commitment"}
TIME_CONFIDENCE = {"EXPLICIT", "RELATIVE_RESOLVED", "UNKNOWN"}
STATUSES = {"CURRENT", "HISTORICAL", "FUTURE", "UNKNOWN", "DISPUTED"}
CONFLICT_STATES = {"NONE", "POTENTIAL", "CONFIRMED"}
CONFIRMATION_STATES = {"CONFIRMED", "PENDING"}
CHANGE_OPS = {"CREATE", "UPDATE", "SUPERSEDE", "INVALIDATE", "DELETE"}
ID_RE = re.compile(r"^(ev|ft|st|ix)_[0-9a-f]{16}([0-9a-f]{8})?$")
CHG_RE = re.compile(r"^chg_\d{8}T\d{6}Z_[0-9a-f]{8}$")
DEFAULT_TZ = "Asia/Shanghai"
DOCUMENT_ORIGINS = {"PRIMARY_DOCUMENT", "SYNTHETIC_SUPPLEMENT", "COUNTERFACTUAL_SUPPLEMENT"}
SYNTHETIC_LABELS = {"SYNTHETIC", "COUNTERFACTUAL"}
DOCUMENT_FORMATS = {"pdf", "html", "txt"}
DOCUMENT_PRECISIONS = {"DAY", "MONTH", "YEAR"}
DOC_EXT_MARKERS = (
    "document_origin", "doc_id", "doc_version", "is_paper_quote",
    "text_snapshot_path", "published_at", "char_start",
)


def _nfc(value):
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, list):
        return [_nfc(v) for v in value]
    if isinstance(value, dict):
        return {_nfc(k): _nfc(v) for k, v in value.items()}
    return value


def canonical_json(obj) -> str:
    return json.dumps(_nfc(obj), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def valid_time_hash(vt: dict) -> str:
    """语义时间哈希：排除证据锚点 basis，墓碑清理 quote 时不改变内容 ID。"""
    if not isinstance(vt, dict):
        return "UNKNOWN"
    if vt.get("kind") == "UNKNOWN":
        return "UNKNOWN"
    sem = {k: v for k, v in vt.items() if k != "basis"}
    return sha256_hex(canonical_json(sem))


def canonical_value(value) -> str:
    if isinstance(value, str):
        return _nfc(value)
    return canonical_json(value)


def quote_hash(quote: str) -> str:
    return "sha256:" + sha256_hex(_nfc(quote))


def _has_tz(s: str) -> bool:
    try:
        dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return dt.tzinfo is not None
    except Exception:
        return False


def _is_date_or_rfc3339(s: str) -> bool:
    if not isinstance(s, str) or not s:
        return False
    if re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", s):
        return True
    return _has_tz(s)


def _is_hex64(s) -> bool:
    return isinstance(s, str) and bool(re.fullmatch(r"[0-9a-f]{64}", s))


def _file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_extended_document(data: dict) -> bool:
    return any(k in data for k in DOC_EXT_MARKERS)


def _validate_document_ext(rec: dict, *, check_files: bool = True) -> list[str]:
    """文档 L0 扩展字段校验（不通过即拒收；旧式 file_path/line 文档不走这里）。"""
    errors: list[str] = []
    rid = rec.get("id") or "document"

    def err(msg: str):
        errors.append(f"{rid}: {msg}")

    if rec.get("source_kind") != "document":
        err("source_kind must be document")
    origin = rec.get("document_origin")
    label = rec.get("synthetic_label")
    is_quote = rec.get("is_paper_quote")
    if origin not in DOCUMENT_ORIGINS:
        err(f"invalid document_origin: {origin}")
    for key in ("doc_id", "doc_version", "doc_title"):
        if not isinstance(rec.get(key), str) or not rec.get(key):
            err(f"missing {key}")
    doc_id = rec.get("doc_id")
    if origin == "PRIMARY_DOCUMENT":
        if label is not None:
            err("primary document synthetic_label must be null")
        if is_quote is not True:
            err("primary document is_paper_quote must be true")
        if isinstance(doc_id, str) and doc_id.startswith("syn:"):
            err("primary document doc_id must not start with syn:")
        if not isinstance(rec.get("doc_url"), str) or not rec.get("doc_url"):
            err("primary document doc_url required")
        if rec.get("derived_from") not in (None, {}):
            err("primary document must not have derived_from")
    elif origin in DOCUMENT_ORIGINS:
        if label not in SYNTHETIC_LABELS:
            err("non-primary document requires synthetic_label SYNTHETIC/COUNTERFACTUAL")
        if is_quote is not False:
            err("non-primary document is_paper_quote must be false")
        if isinstance(doc_id, str) and not doc_id.startswith("syn:"):
            err("non-primary document doc_id must start with syn:")
        if not isinstance(rec.get("derived_from"), dict) or not rec.get("derived_from"):
            err("synthetic document requires non-empty derived_from")
        if origin == "SYNTHETIC_SUPPLEMENT" and label != "SYNTHETIC":
            err("synthetic supplement label mismatch")
        if origin == "COUNTERFACTUAL_SUPPLEMENT" and label != "COUNTERFACTUAL":
            err("counterfactual supplement label mismatch")
        if rec.get("doc_url") is not None and not isinstance(rec.get("doc_url"), str):
            err("doc_url must be string or null")
    for key in ("doc_sha256", "snapshot_sha256", "text_snapshot_sha256"):
        if not _is_hex64(rec.get(key)):
            err(f"{key} must be sha256 hex64")
    for key in ("snapshot_path", "text_snapshot_path"):
        if not isinstance(rec.get(key), str) or not rec.get(key):
            err(f"missing {key}")
    if rec.get("snapshot_format") not in DOCUMENT_FORMATS:
        err("invalid snapshot_format")
    if not isinstance(rec.get("text_extraction"), str) or not rec.get("text_extraction"):
        err("missing text_extraction")
    pub = rec.get("published_at")
    prec = rec.get("published_at_precision")
    if prec not in DOCUMENT_PRECISIONS:
        err("invalid published_at_precision")
    if not isinstance(pub, str) or not pub:
        err("missing published_at")
    elif pub != "UNKNOWN":
        if prec == "DAY" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pub):
            err("published_at must match DAY (YYYY-MM-DD)")
        elif prec == "MONTH" and not re.fullmatch(r"\d{4}-\d{2}", pub):
            err("published_at must match MONTH (YYYY-MM)")
        elif prec == "YEAR" and not re.fullmatch(r"\d{4}", pub):
            err("published_at must match YEAR (YYYY)")
    if rec.get("as_of") is not None and not _is_date_or_rfc3339(rec["as_of"]):
        err("as_of must be date or RFC3339")
    if not _has_tz(rec.get("retrieved_at", "")):
        err("retrieved_at must be RFC3339 with timezone")
    ps, pe = rec.get("page_start"), rec.get("page_end")
    if ps is None and pe is None:
        if rec.get("snapshot_format") == "pdf":
            err("pdf document requires page_start/page_end")
    elif type(ps) is not int or type(pe) is not int:
        err("page_start/page_end must be int or both null")
    elif ps < 1 or pe < ps:
        err("invalid page range")
    offsets = rec.get("page_offsets")
    if ps is not None or pe is not None:
        if not isinstance(offsets, list) or not offsets or not all(type(x) is int and x >= 0 for x in offsets):
            err("page_offsets required for paged document")
        elif offsets[0] != 0 or any(a >= b for a, b in zip(offsets, offsets[1:])):
            err("invalid page_offsets")
        elif type(ps) is int and type(pe) is int and pe > len(offsets):
            err("page_end exceeds page_offsets")
    cs, ce = rec.get("char_start"), rec.get("char_end")
    if type(cs) is not int or type(ce) is not int or cs < 0 or ce <= cs:
        err("invalid char_start/char_end")
    if rec.get("section") is not None and not isinstance(rec.get("section"), str):
        err("section must be string or null")
    deleted = rec.get("deleted") is True
    quote = rec.get("quote")
    if not deleted:
        if not isinstance(quote, str) or not quote:
            err("quote required")
        elif rec.get("quote_hash") != quote_hash(quote):
            err("quote_hash mismatch")
    elif isinstance(quote, str) and quote != "":
        err("deleted evidence must clear quote")
    if check_files and not deleted:
        snapshot = rec.get("snapshot_path")
        text_path = rec.get("text_snapshot_path")
        text_content = None
        if isinstance(snapshot, str) and snapshot:
            if not os.path.isfile(snapshot):
                err("snapshot_path not found")
            else:
                try:
                    actual = _file_sha256(snapshot)
                except Exception as exc:
                    err(f"cannot read snapshot_path: {exc}")
                else:
                    if actual != rec.get("doc_sha256"):
                        err("doc_sha256 does not match snapshot file")
                    if actual != rec.get("snapshot_sha256"):
                        err("snapshot_sha256 does not match snapshot file")
        if isinstance(text_path, str) and text_path:
            if not os.path.isfile(text_path):
                err("text_snapshot_path not found")
            else:
                try:
                    with open(text_path, "rb") as f:
                        raw = f.read()
                    text_content = raw.decode("utf-8")
                except Exception as exc:
                    err(f"cannot read text_snapshot_path: {exc}")
                else:
                    if hashlib.sha256(raw).hexdigest() != rec.get("text_snapshot_sha256"):
                        err("text_snapshot_sha256 mismatch")
                    if (
                        type(cs) is int and type(ce) is int and 0 <= cs < ce <= len(text_content)
                        and text_content[cs:ce] != quote
                    ):
                        err("quote does not match text_snapshot[char_start:char_end]")
                    elif type(cs) is int and type(ce) is int and not (0 <= cs < ce <= len(text_content)):
                        err("char range outside text snapshot")
                    if (
                        text_content is not None and type(ps) is int and type(pe) is int
                        and isinstance(offsets, list) and offsets
                        and all(type(x) is int for x in offsets)
                        and offsets[0] == 0
                        and all(a < b for a, b in zip(offsets, offsets[1:]))
                        and pe <= len(offsets)
                        and type(cs) is int and type(ce) is int
                    ):
                        ranges = [
                            (offsets[i], offsets[i + 1] if i + 1 < len(offsets) else len(text_content))
                            for i in range(len(offsets))
                        ]
                        touched = [i + 1 for i, (a, b) in enumerate(ranges) if cs < b and ce > a]
                        if not touched or touched[0] != ps or touched[-1] != pe:
                            err("page_start/page_end inconsistent with page_offsets and char span")
    return errors


def new_store(created_at: str) -> dict:
    if not _has_tz(created_at):
        raise ValueError("created_at must be RFC3339 with timezone")
    return {
        "schema_version": SCHEMA_VERSION,
        "created_at": created_at,
        "updated_at": created_at,
        "L0_evidence": [],
        "L1_facts": [],
        "L2_states": [],
        "change_log": [],
    }


def _existing(store: dict, record_id: str):
    for key in ("L0_evidence", "L1_facts", "L2_states"):
        for rec in store[key]:
            if rec.get("id") == record_id:
                return rec
    for rec in store["change_log"]:
        if rec.get("id") == record_id:
            return rec
    return None


def _allocate_id(prefix: str, basis: dict, store: dict) -> str:
    h = sha256_hex(canonical_json(basis))
    for n in (16, 24):
        cid = f"{prefix}_{h[:n]}"
        if _existing(store, cid) is None:
            return cid
    raise ValueError(f"ID collision for {prefix}")


def _record_hash(record: dict) -> str:
    return sha256_hex(canonical_json(record))


def _append_change(store: dict, *, op: str, target_layer: str, target_id: str,
                   at: str, reason: str, evidence_refs=None,
                   before_hash=None, after_hash=None) -> dict:
    if op not in CHANGE_OPS:
        raise ValueError(f"invalid change op: {op}")
    if target_layer not in LAYERS:
        raise ValueError(f"invalid target_layer: {target_layer}")
    if not _has_tz(at):
        raise ValueError("change at must be RFC3339 with timezone")
    if not isinstance(reason, str) or not reason:
        raise ValueError("change reason required")
    dt = datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone(timezone.utc)
    ts = dt.strftime("%Y%m%dT%H%M%SZ")
    h8 = sha256_hex(canonical_json({"op": op, "target_id": target_id, "at": at}))[:8]
    cid = f"chg_{ts}_{h8}"
    if _existing(store, cid) is not None:
        raise ValueError(f"duplicate change id: {cid}")
    entry = {
        "id": cid,
        "op": op,
        "target_layer": target_layer,
        "target_id": target_id,
        "before_hash": before_hash,
        "after_hash": after_hash,
        "at": at,
        "reason": reason,
    }
    if evidence_refs is not None:
        entry["evidence_refs"] = list(evidence_refs)
    store["change_log"].append(entry)
    return entry


def add_evidence(store: dict, data: dict, *, at: str, reason: str = "新增 L0 证据") -> dict:
    """新增 L0 原始证据。quote 必须逐字原文；缺锚点直接拒绝。"""
    if not isinstance(data, dict):
        raise ValueError("evidence must be dict")
    if not _has_tz(at):
        raise ValueError("at must be RFC3339 with timezone")
    kind = data.get("source_kind")
    if kind not in {"message", "document"}:
        raise ValueError("source_kind must be message/document")
    quote = data.get("quote")
    if not isinstance(quote, str) or not quote:
        raise ValueError("quote required")
    if data.get("quote_hash") is not None and data.get("quote_hash") != quote_hash(quote):
        raise ValueError("quote_hash mismatch")
    rec = {
        "layer": "L0",
        "schema_version": SCHEMA_VERSION,
        "source_kind": kind,
        "quote": quote,
        "quote_hash": quote_hash(quote),
        "deleted": False,
    }
    if kind == "message":
        for key in ("session_id", "message_id", "speaker", "message_at"):
            if not data.get(key):
                raise ValueError(f"message evidence missing {key}")
        if not _has_tz(data["message_at"]):
            raise ValueError("message_at must be RFC3339 with timezone")
        rec["session_id"] = str(data["session_id"])
        rec["message_id"] = str(data["message_id"])
        rec["speaker"] = str(data["speaker"])
        rec["message_at"] = data["message_at"]
        if data.get("seq") is not None:
            rec["seq"] = data["seq"]
        if data.get("turn") is not None:
            rec["turn"] = data["turn"]
    elif _is_extended_document(data):
        for key in (
            "document_origin", "synthetic_label", "is_paper_quote",
            "doc_id", "doc_version", "doc_title", "doc_sha256", "doc_url",
            "published_at", "published_at_precision", "as_of", "retrieved_at",
            "snapshot_path", "snapshot_format", "snapshot_sha256",
            "text_snapshot_path", "text_snapshot_sha256", "text_extraction",
            "page_start", "page_end", "page_offsets", "section",
            "char_start", "char_end", "derived_from", "notes",
        ):
            if key in data:
                rec[key] = copy.deepcopy(data[key])
        errors = _validate_document_ext(rec, check_files=True)
        if errors:
            raise ValueError("; ".join(errors))
    else:
        for key in ("file_path", "line_start", "line_end"):
            if data.get(key) is None:
                raise ValueError(f"document evidence missing {key}")
        if not isinstance(data["line_start"], int) or not isinstance(data["line_end"], int):
            raise ValueError("line_start/line_end must be int")
        if data["line_start"] < 1 or data["line_end"] < data["line_start"]:
            raise ValueError("invalid line range")
        if data.get("as_of") is not None and not _is_date_or_rfc3339(data["as_of"]):
            raise ValueError("as_of must be date or RFC3339")
        rec["file_path"] = str(data["file_path"])
        rec["line_start"] = data["line_start"]
        rec["line_end"] = data["line_end"]
        if data.get("as_of") is not None:
            rec["as_of"] = data["as_of"]
    if kind == "message":
        basis = {
            "source_kind": kind,
            "session_id": rec.get("session_id"),
            "message_id": rec.get("message_id"),
            "file_path": rec.get("file_path"),
            "line_start": rec.get("line_start"),
            "line_end": rec.get("line_end"),
            "quote": quote,
        }
    elif _is_extended_document(rec):
        basis = {
            "source_kind": "document",
            "doc_id": rec.get("doc_id"),
            "doc_version": rec.get("doc_version"),
            "char_start": rec.get("char_start"),
            "char_end": rec.get("char_end"),
            "quote": quote,
        }
    else:
        basis = {
            "source_kind": kind,
            "session_id": rec.get("session_id"),
            "message_id": rec.get("message_id"),
            "file_path": rec.get("file_path"),
            "line_start": rec.get("line_start"),
            "line_end": rec.get("line_end"),
            "quote": quote,
        }
    h = sha256_hex(canonical_json(basis))
    for n in (16, 24):
        cid = f"ev_{h[:n]}"
        ex = _existing(store, cid)
        if ex is None:
            rec["id"] = cid
            break
        if ex.get("layer") == "L0" and not ex.get("deleted") and ex.get("quote") == quote:
            return ex
    else:
        raise ValueError("evidence ID collision")
    store["L0_evidence"].append(rec)
    _append_change(store, op="CREATE", target_layer="L0", target_id=rec["id"], at=at,
                   reason=reason, after_hash=_record_hash(rec))
    return rec


def _evidence_map(store: dict) -> dict:
    return {r["id"]: r for r in store["L0_evidence"]}


def _validate_fact_basis(store: dict, rec: dict) -> list[str]:
    errors = []
    vt = rec.get("valid_time")
    if not isinstance(vt, dict):
        return ["valid_time must be dict"]
    kind = vt.get("kind")
    if kind not in {"POINT", "INTERVAL", "RECURRING", "UNKNOWN"}:
        return [f"invalid valid_time.kind: {kind}"]
    evs = _evidence_map(store)
    refs = rec.get("evidence_refs") or []
    basis = vt.get("basis") or []
    for ref in refs:
        if ref not in evs:
            errors.append(f"evidence_refs unknown: {ref}")
    has_message_basis = False
    has_document_basis = False
    for b in basis:
        eid = b.get("evidence_id")
        ev = evs.get(eid)
        if ev is None:
            errors.append(f"basis evidence unknown: {eid}")
            continue
        if eid not in refs:
            errors.append(f"basis evidence not in evidence_refs: {eid}")
        if ev.get("deleted"):
            if b.get("quote") not in ("", None):
                errors.append(f"basis quote must be cleared for deleted evidence {eid}")
        elif b.get("quote") != ev.get("quote"):
            errors.append(f"basis quote mismatch for {eid}")
        if ev.get("source_kind") == "message":
            if b.get("message_id") != ev.get("message_id") or b.get("message_at") != ev.get("message_at"):
                errors.append(f"basis message anchor mismatch for {eid}")
            else:
                has_message_basis = True
        elif ev.get("source_kind") == "document" and "document_origin" in ev:
            doc_match = True
            for key in (
                "doc_id", "doc_version", "page_start", "page_end",
                "char_start", "char_end", "published_at",
            ):
                if b.get(key) != ev.get(key):
                    errors.append(f"basis document anchor mismatch for {eid} ({key})")
                    doc_match = False
            if b.get("resolution_basis") != "DOCUMENT_DATE":
                errors.append(f"basis resolution_basis must be DOCUMENT_DATE for {eid}")
                doc_match = False
            if doc_match:
                has_document_basis = True
    if kind != "UNKNOWN":
        if not basis:
            errors.append("non-UNKNOWN valid_time must carry basis anchors")
        if not has_message_basis and not has_document_basis:
            errors.append("non-UNKNOWN valid_time must carry a message anchor basis or document basis")
    if kind == "UNKNOWN" and rec.get("time_confidence") != "UNKNOWN":
        errors.append("UNKNOWN valid_time requires time_confidence=UNKNOWN")
    if kind != "UNKNOWN" and rec.get("time_confidence") == "UNKNOWN":
        errors.append("known valid_time cannot have time_confidence=UNKNOWN")
    return errors


def add_fact(store: dict, data: dict, *, at: str, reason: str = "新增 L1 事实") -> dict:
    """新增 L1 原子事实；status 不在 L1，锚点缺失直接拒绝。"""
    if not isinstance(data, dict):
        raise ValueError("fact must be dict")
    if not _has_tz(at):
        raise ValueError("at must be RFC3339 with timezone")
    if "status" in data:
        raise ValueError("status must stay in L2/derived view, not L1")
    typ = data.get("type")
    if typ not in FACT_TYPES:
        raise ValueError(f"invalid fact type: {typ}")
    for key in ("subject_key", "attribute", "statement"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise ValueError(f"missing {key}")
    if "value" not in data:
        raise ValueError("missing value")
    confirmation_state = data.get("confirmation_state")
    if confirmation_state is not None and confirmation_state not in CONFIRMATION_STATES:
        raise ValueError("invalid confirmation_state")
    tags = data.get("tags")
    if not isinstance(tags, list):
        raise ValueError("tags must be list")
    refs = data.get("evidence_refs")
    if not isinstance(refs, list) or not refs:
        raise ValueError("evidence_refs required (at least 1)")
    evs = _evidence_map(store)
    for ref in refs:
        if ref not in evs:
            raise ValueError(f"unknown evidence_ref: {ref}")
        if evs[ref].get("deleted"):
            raise ValueError(f"evidence deleted: {ref}")
    vt = data.get("valid_time")
    if vt is None:
        raise ValueError("valid_time required (may be UNKNOWN object)")
    try:
        temporal.resolve_state({"type": typ, "valid_time": vt}, at)
    except Exception as exc:
        raise ValueError(f"invalid valid_time: {exc}")
    tc = data.get("time_confidence")
    if tc not in TIME_CONFIDENCE:
        raise ValueError("invalid time_confidence")
    recorded_at = at
    vt_hash = valid_time_hash(vt)
    basis_obj = {
        "type": typ,
        "subject_key": data["subject_key"],
        "attribute": data["attribute"],
        "canonical_value": canonical_value(data["value"]),
        "valid_time_hash": vt_hash,
    }
    rec = {
        "layer": "L1",
        "schema_version": SCHEMA_VERSION,
        "type": typ,
        "tags": list(tags),
        "subject_key": data["subject_key"],
        "attribute": data["attribute"],
        "value": data["value"],
        "statement": data["statement"],
        "valid_time": vt,
        "time_confidence": tc,
        "recorded_at": recorded_at,
        "evidence_refs": list(dict.fromkeys(refs)),
    }
    if confirmation_state is not None:
        rec["confirmation_state"] = confirmation_state
    if "supersedes" in data:
        rec["supersedes"] = list(data["supersedes"])
    if "conflicts_with" in data:
        rec["conflicts_with"] = list(data["conflicts_with"])
    if data.get("notes") is not None:
        rec["notes"] = data["notes"]
    errors = _validate_fact_basis(store, rec)
    if errors:
        raise ValueError("; ".join(errors))
    h = sha256_hex(canonical_json(basis_obj))
    for n in (16, 24):
        cid = f"ft_{h[:n]}"
        ex = _existing(store, cid)
        if ex is None:
            rec["id"] = cid
            break
        if ex.get("layer") == "L1":
            before = _record_hash(ex)
            changed = False
            merged = list(dict.fromkeys((ex.get("evidence_refs") or []) + rec["evidence_refs"]))
            if merged != ex.get("evidence_refs"):
                ex["evidence_refs"] = merged
                changed = True
            if confirmation_state == "CONFIRMED" and ex.get("confirmation_state") == "PENDING":
                ex["confirmation_state"] = "CONFIRMED"
                changed = True
            if changed:
                _append_change(store, op="UPDATE", target_layer="L1", target_id=ex["id"], at=at,
                               reason="同内容重复提取：合并证据引用/确认状态", before_hash=before,
                               after_hash=_record_hash(ex), evidence_refs=rec["evidence_refs"])
            return ex
    else:
        raise ValueError("fact ID collision")
    store["L1_facts"].append(rec)
    _append_change(store, op="CREATE", target_layer="L1", target_id=rec["id"], at=at,
                   reason=reason, evidence_refs=rec["evidence_refs"],
                   after_hash=_record_hash(rec))
    return rec


def confirm_fact(store: dict, fact_id: str, *, at: str,
                 reason: str = "记忆点确认：PENDING→CONFIRMED") -> dict:
    """把 PENDING 的 L1 事实提升为 CONFIRMED；默认状态无字段时视为 CONFIRMED。"""
    if not _has_tz(at):
        raise ValueError("at must be RFC3339 with timezone")
    fact = next((r for r in store.get("L1_facts", []) if r.get("id") == fact_id), None)
    if fact is None:
        raise ValueError(f"unknown fact_id: {fact_id}")
    state = fact.get("confirmation_state")
    if state == "PENDING":
        before = _record_hash(fact)
        fact["confirmation_state"] = "CONFIRMED"
        _append_change(store, op="UPDATE", target_layer="L1", target_id=fact_id, at=at,
                       reason=reason, before_hash=before, after_hash=_record_hash(fact))
    return fact


def derive_state(store: dict, fact_id: str, *, now: str, recorded_at: str | None = None,
                 previous_state_id: str | None = None, conflict_state: str = "NONE",
                 reason: str | None = None) -> dict:
    """按 temporal.resolve_state 派生 L2 状态并写 L2（status 只在 L2）。"""
    if not _has_tz(now) or not _has_tz(recorded_at or now):
        raise ValueError("now/recorded_at must be RFC3339 with timezone")
    if conflict_state not in CONFLICT_STATES:
        raise ValueError("invalid conflict_state")
    fact = next((r for r in store["L1_facts"] if r["id"] == fact_id), None)
    if fact is None:
        raise ValueError(f"unknown fact_id: {fact_id}")
    if "status" in fact:
        raise ValueError("L1 fact must not contain status")
    try:
        res = temporal.resolve_state(fact, now)
    except Exception as exc:
        raise ValueError(f"resolve_state failed: {exc}")
    if not res.get("ok"):
        raise ValueError(f"resolve_state rejected: {res}")
    status = res.get("status")
    if status not in STATUSES:
        raise ValueError(f"invalid status: {status}")
    vt = fact["valid_time"]
    vt_hash = valid_time_hash(vt)
    basis_obj = {
        "subject_key": fact["subject_key"],
        "attribute": fact["attribute"],
        "value": canonical_value(fact["value"]),
        "status": status,
        "valid_time_hash": vt_hash,
        "previous_state_id": previous_state_id,
    }
    state = {
        "layer": "L2",
        "schema_version": SCHEMA_VERSION,
        "subject_key": fact["subject_key"],
        "attribute": fact["attribute"],
        "value": fact["value"],
        "fact_ids": [fact_id],
        "status": status,
        "valid_time": copy.deepcopy(vt),
        "recorded_at": recorded_at or now,
        "evaluated_at": now,
        "previous_state_id": previous_state_id,
        "conflict_state": conflict_state,
        "reason": reason or "按 temporal.resolve_state 派生",
        "open_ended": bool(res.get("open_ended", vt.get("open_ended", False))),
    }
    h = sha256_hex(canonical_json(basis_obj))
    for n in (16, 24):
        sid = f"st_{h[:n]}"
        ex = _existing(store, sid)
        if ex is None:
            state["id"] = sid
            break
        if ex.get("layer") == "L2":
            return ex
    else:
        raise ValueError("state ID collision")
    store["L2_states"].append(state)
    _append_change(store, op="CREATE", target_layer="L2", target_id=state["id"],
                   at=recorded_at or now, reason="写入 L2 派生状态",
                   evidence_refs=list(fact.get("evidence_refs") or []),
                   after_hash=_record_hash(state))
    return state


def tombstone_evidence(store: dict, evidence_id: str, *, at: str, reason: str) -> dict:
    """按文档做隐私墓碑：清空 quote，只留墓碑元数据；日志只记哈希。"""
    ev = next((r for r in store["L0_evidence"] if r["id"] == evidence_id), None)
    if ev is None:
        raise ValueError(f"unknown evidence_id: {evidence_id}")
    if ev.get("deleted"):
        return ev
    if not _has_tz(at):
        raise ValueError("at must be RFC3339 with timezone")
    before = _record_hash(ev)
    ev["deleted"] = True
    ev["quote"] = ""
    ev["quote_hash"] = quote_hash("")
    # 原文相关副本也清掉：L1 事实 / L2 状态时间依据里的 quote 副本
    for layer_key in ("L1_facts", "L2_states"):
        for rec in store.get(layer_key, []):
            vt = rec.get("valid_time")
            if isinstance(vt, dict):
                for b in vt.get("basis") or []:
                    if b.get("evidence_id") == evidence_id:
                        b["quote"] = ""
    _append_change(store, op="DELETE", target_layer="L0", target_id=evidence_id, at=at,
                   reason=reason, before_hash=before, after_hash=_record_hash(ev))
    return ev


def validate_store(store: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(store, dict):
        return ["store must be dict"]
    for key in ("L0_evidence", "L1_facts", "L2_states", "change_log"):
        if not isinstance(store.get(key), list):
            errors.append(f"missing/invalid {key}")
    if errors:
        return errors
    if not _has_tz(store.get("created_at", "")):
        errors.append("invalid created_at")
    if not _has_tz(store.get("updated_at", "")):
        errors.append("invalid updated_at")
    seen = set()
    for rec in store["L0_evidence"]:
        if not isinstance(rec, dict):
            errors.append("L0 record must be dict")
            continue
        rid = rec.get("id", "")
        if not isinstance(rid, str) or not ID_RE.match(rid) or not rid.startswith("ev_"):
            errors.append(f"bad L0 id: {rid}")
        if rid in seen:
            errors.append(f"duplicate id: {rid}")
        seen.add(rid)
        if rec.get("layer") != "L0":
            errors.append(f"{rid}: layer must be L0")
        if rec.get("source_kind") not in {"message", "document"}:
            errors.append(f"{rid}: bad source_kind")
        quote = rec.get("quote")
        if not isinstance(quote, str):
            errors.append(f"{rid}: quote must be string")
        elif rec.get("deleted") is True:
            if quote != "":
                errors.append(f"{rid}: deleted evidence must clear quote")
            if rec.get("quote_hash") != quote_hash(""):
                errors.append(f"{rid}: deleted evidence quote_hash must be cleared")
        else:
            if not quote:
                errors.append(f"{rid}: quote required")
            if rec.get("quote_hash") != quote_hash(quote):
                errors.append(f"{rid}: quote_hash mismatch")
        if rec.get("source_kind") == "message":
            for key in ("session_id", "message_id", "speaker", "message_at"):
                if not rec.get(key):
                    errors.append(f"{rid}: missing {key}")
            if not _has_tz(rec.get("message_at", "")):
                errors.append(f"{rid}: invalid message_at")
        elif rec.get("source_kind") == "document":
            if "document_origin" in rec or "doc_id" in rec:
                errors.extend(_validate_document_ext(rec, check_files=True))
            else:
                if not rec.get("file_path"):
                    errors.append(f"{rid}: missing file_path")
                ls, le = rec.get("line_start"), rec.get("line_end")
                if not isinstance(ls, int) or not isinstance(le, int) or ls < 1 or le < ls:
                    errors.append(f"{rid}: invalid line range")
                if rec.get("as_of") is not None and not _is_date_or_rfc3339(rec["as_of"]):
                    errors.append(f"{rid}: invalid as_of")
    for rec in store["L1_facts"]:
        if not isinstance(rec, dict):
            errors.append("L1 record must be dict")
            continue
        rid = rec.get("id", "")
        if not isinstance(rid, str) or not ID_RE.match(rid) or not rid.startswith("ft_"):
            errors.append(f"bad L1 id: {rid}")
        if rid in seen:
            errors.append(f"duplicate id: {rid}")
        seen.add(rid)
        if rec.get("layer") != "L1":
            errors.append(f"{rid}: layer must be L1")
        if "status" in rec:
            errors.append(f"{rid}: status must not be in L1")
        if rec.get("type") not in FACT_TYPES:
            errors.append(f"{rid}: bad type")
        if not isinstance(rec.get("tags"), list):
            errors.append(f"{rid}: tags must be list")
        for key in ("subject_key", "attribute", "statement"):
            if not isinstance(rec.get(key), str) or not rec[key]:
                errors.append(f"{rid}: missing {key}")
        if rec.get("time_confidence") not in TIME_CONFIDENCE:
            errors.append(f"{rid}: bad time_confidence")
        if "confirmation_state" in rec and rec.get("confirmation_state") not in CONFIRMATION_STATES:
            errors.append(f"{rid}: bad confirmation_state")
        if not _has_tz(rec.get("recorded_at", "")):
            errors.append(f"{rid}: bad recorded_at")
        vt = rec.get("valid_time")
        if isinstance(vt, dict):
            try:
                temporal.resolve_state(rec, rec["recorded_at"])
            except Exception as exc:
                errors.append(f"{rid}: invalid valid_time: {exc}")
            errors.extend(f"{rid}: {e}" for e in _validate_fact_basis(store, rec))
            vt_hash = valid_time_hash(vt)
            basis_obj = {
                "type": rec.get("type"),
                "subject_key": rec.get("subject_key"),
                "attribute": rec.get("attribute"),
                "canonical_value": canonical_value(rec.get("value")),
                "valid_time_hash": vt_hash,
            }
            h = sha256_hex(canonical_json(basis_obj))
            suffix = rid[3:] if rid.startswith("ft_") else ""
            if suffix not in (h[:16], h[:24]):
                errors.append(f"{rid}: id does not match content hash")
        else:
            errors.append(f"{rid}: valid_time must be dict")
    for rec in store["L2_states"]:
        if not isinstance(rec, dict):
            errors.append("L2 record must be dict")
            continue
        rid = rec.get("id", "")
        if not isinstance(rid, str) or not ID_RE.match(rid) or not rid.startswith("st_"):
            errors.append(f"bad L2 id: {rid}")
        if rid in seen:
            errors.append(f"duplicate id: {rid}")
        seen.add(rid)
        if rec.get("layer") != "L2":
            errors.append(f"{rid}: layer must be L2")
        if rec.get("status") not in STATUSES:
            errors.append(f"{rid}: bad status")
        if rec.get("conflict_state") not in CONFLICT_STATES:
            errors.append(f"{rid}: bad conflict_state")
        for key in ("subject_key", "attribute", "reason"):
            if not isinstance(rec.get(key), str) or not rec[key]:
                errors.append(f"{rid}: missing {key}")
        for key in ("recorded_at", "evaluated_at"):
            if not _has_tz(rec.get(key, "")):
                errors.append(f"{rid}: bad {key}")
        fids = rec.get("fact_ids")
        if not isinstance(fids, list) or not fids:
            errors.append(f"{rid}: fact_ids required")
        else:
            for fid in fids:
                if not any(r.get("id") == fid for r in store["L1_facts"]):
                    errors.append(f"{rid}: unknown fact_id {fid}")
        prev = rec.get("previous_state_id")
        if prev is not None and not any(r.get("id") == prev for r in store["L2_states"]):
            errors.append(f"{rid}: unknown previous_state_id {prev}")
        vt = rec.get("valid_time")
        if not isinstance(vt, dict):
            errors.append(f"{rid}: valid_time must be dict")
        else:
            vt_hash = valid_time_hash(vt)
            basis_obj = {
                "subject_key": rec.get("subject_key"),
                "attribute": rec.get("attribute"),
                "value": canonical_value(rec.get("value")),
                "status": rec.get("status"),
                "valid_time_hash": vt_hash,
                "previous_state_id": prev,
            }
            h = sha256_hex(canonical_json(basis_obj))
            suffix = rid[3:] if rid.startswith("st_") else ""
            if suffix not in (h[:16], h[:24]):
                errors.append(f"{rid}: id does not match content hash")
    log_ids = set()
    created = set()
    for ch in store["change_log"]:
        if not isinstance(ch, dict):
            errors.append("change entry must be dict")
            continue
        cid = ch.get("id", "")
        if not isinstance(cid, str) or not CHG_RE.match(cid):
            errors.append(f"bad change id: {cid}")
        if cid in log_ids:
            errors.append(f"duplicate change id: {cid}")
        log_ids.add(cid)
        for key in ("op", "target_layer", "target_id", "at", "reason"):
            if not ch.get(key):
                errors.append(f"{cid}: missing {key}")
        if ch.get("op") not in CHANGE_OPS:
            errors.append(f"{cid}: bad op")
        if not _has_tz(ch.get("at", "")):
            errors.append(f"{cid}: bad at")
        dt = None
        try:
            dt = datetime.fromisoformat(str(ch.get("at")).replace("Z", "+00:00")).astimezone(timezone.utc)
        except Exception:
            pass
        if dt is not None and ch.get("op") in CHANGE_OPS and ch.get("target_id"):
            expected = f"chg_{dt.strftime('%Y%m%dT%H%M%SZ')}_{sha256_hex(canonical_json({'op': ch['op'], 'target_id': ch['target_id'], 'at': ch['at']}))[:8]}"
            if cid != expected:
                errors.append(f"{cid}: change id does not match op/target_id/at")
        layer = ch.get("target_layer")
        target_map = {"L0": "L0_evidence", "L1": "L1_facts", "L2": "L2_states"}
        if layer in target_map and not any(r.get("id") == ch.get("target_id") for r in store[target_map[layer]]):
            errors.append(f"{cid}: unknown target {ch.get('target_id')}")
        if ch.get("op") == "CREATE":
            created.add((layer, ch.get("target_id")))
        if ch.get("evidence_refs"):
            for eid in ch["evidence_refs"]:
                if not any(r.get("id") == eid for r in store["L0_evidence"]):
                    errors.append(f"{cid}: unknown evidence_ref {eid}")
    for layer, key in (("L0", "L0_evidence"), ("L1", "L1_facts"), ("L2", "L2_states")):
        for rec in store[key]:
            if (layer, rec.get("id")) not in created:
                errors.append(f"{rec.get('id')}: missing CREATE change log")
    return errors


def save_store(store: dict, path: str, *, at: str | None = None) -> None:
    if at is not None:
        if not _has_tz(at):
            raise ValueError("at must be RFC3339 with timezone")
        store["updated_at"] = at
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(store, f, ensure_ascii=False, indent=1)
        f.write("\n")


def load_store(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)
