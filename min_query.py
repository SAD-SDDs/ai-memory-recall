"""最小查询/验证原型（新模块）。

只读 JSON store 的 L0_evidence / L1_facts / L2_states：
  1. 用简单字符/词重叠从 L1 取候选事实（不接 BM25/decide/search/rerank）；
  2. 只使用未删除的 L0 证据；墓碑证据不可见；
  3. 冲突只读取 store 已存的 L2 conflict_state=CONFIRMED，查询时不再重跑
     temporal.detect_temporal_conflict；原文/假设补充按 scope/version 隔离；
  4. 输出 SUPPORT / CONFLICT / INSUFFICIENT + 引用锚点、quote、time。
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import temporal
from memory_store import quote_hash

TZ = "Asia/Shanghai"
SH = timezone(timedelta(hours=8))
MIN_SCORE = 0.55
RELEVANCE_MARGIN = 0.15
CITATION_FACT_LIMIT = 5
CITATION_EVIDENCE_LIMIT = 2
PRIMARY_QUERY_TERMS = ("原文", "原论文", "第一版", "原版", "原始论文", "v1")
HYPOTHETICAL_QUERY_TERMS = (
    "反事实", "第二版", "版本2", "版本 2", "v2",
    "hypothetical", "counterfactual", "合成补充",
)
CROSS_SCOPE_CONFLICT_CUES = (
    "一致", "相同", "矛盾", "冲突", "相反", "还是", "究竟", "仍",
)
BOTH_SCOPE_TERMS = (
    "两版", "两个版本", "两版对比", "原文和假设", "原文与假设",
    "原文和反事实", "原文与反事实", "第一版和第二版", "第一版与第二版",
    "v1和v2", "v1与v2", "v1 和 v2", "v1 与 v2",
)

# answerability 槽位门：问题明确问某个技术槽位时，候选事实的文本必须至少
# 命中该槽位的证据词；否则只靠字符重叠不能算回答，返回 INSUFFICIENT + 空引用。
ANSWERABILITY_SLOT_RULES = (
    (
        "stopword_list",
        re.compile(r"停用词|stop\s*words?|stopword", re.I),
        re.compile(r"停用词|stop\s*words?|stopword", re.I),
    ),
    (
        "embedding_model",
        re.compile(r"嵌入模型|向量模型|embedding\s*model|编码模型|encoder\s*model", re.I),
        re.compile(
            r"嵌入模型|嵌入向量|向量模型|embedding\s*model|\bembedding\b|"
            r"编码模型|encoder\s*model",
            re.I,
        ),
    ),
    (
        "hidden_layer_dim",
        re.compile(
            r"隐藏层|隐藏维度|隐含层|hidden\s*(?:layer|dim|size)|hidden_dim|hidden\s+dim",
            re.I,
        ),
        re.compile(
            r"隐藏层|隐藏维度|隐含层|hidden\s*(?:layer|dim|size)|hidden_dim|hidden\s+dim",
            re.I,
        ),
    ),
    (
        "parameter_count",
        re.compile(
            r"参数量|参数规模|参数数目|多少参数|参数个数|parameter\s*count|"
            r"number\s+of\s+parameters|param\s*count",
            re.I,
        ),
        re.compile(
            r"参数量|参数规模|参数数目|参数数量|parameter\s*count|"
            r"number\s+of\s+parameters|param\s*count",
            re.I,
        ),
    ),
    (
        "gpu_model",
        re.compile(r"\bgpu\b|显卡|显存|a100|h100|v100|rtx\s*\d*|训练硬件", re.I),
        re.compile(r"\bgpu\b|显卡|显存|a100|h100|v100|rtx\s*\d*|训练硬件", re.I),
    ),
    (
        "caption",
        re.compile(r"\bcaption\b|图注|图片描述", re.I),
        re.compile(r"\bcaption\b|图注|图片描述", re.I),
    ),
    (
        "bm25_k1",
        re.compile(r"\bk1\b|bm25[^?？]{0,16}参数|bm25[^?？]{0,16}k1", re.I),
        re.compile(r"\bk1\b", re.I),
    ),
)
SUBJECT_TOKEN_RE = re.compile(r"[a-z][a-z0-9_]+")

STOP_PHRASES = [
    "是什么", "什么时候", "怎么样", "为什么", "在哪里", "哪一个", "哪些", "哪个",
    "有没有", "是不是", "能不能", "可不可以", "还记得", "记得吗", "请问", "一下",
    "现在", "当前", "目前", "此刻", "曾经", "之前", "之后",
]
STOP_CHARS = set(
    "的了吗呢吧啊呀是在有和就都也还曾曾经之前之后现在当前目前什么谁哪几多少"
    "怎么怎样如何我你他她它这那要会可以请一下哪些哪个"
)
ASCII_RE = re.compile(r"[a-z0-9]+")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _now_text(now: str | None = None) -> str:
    if now:
        return now
    return datetime.now(SH).replace(microsecond=0).isoformat()


def _query_tokens(question: str):
    s = question.lower()
    for p in STOP_PHRASES:
        s = s.replace(p, "")
    ascii_tokens = {t for t in ASCII_RE.findall(s) if len(t) >= 2}
    cjk_chars = set(CJK_RE.findall(s)) - STOP_CHARS
    return cjk_chars, ascii_tokens


def _fact_blob(fact: dict) -> str:
    value = fact.get("value")
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    parts = [
        str(fact.get("statement", "")),
        value,
        " ".join(str(x) for x in (fact.get("tags") or [])),
        str(fact.get("subject_key", "")),
        str(fact.get("attribute", "")),
    ]
    return " ".join(parts).lower()


def _match_score(question: str, fact: dict) -> float:
    q_cjk, q_ascii = _query_tokens(question)
    if not q_cjk and not q_ascii:
        return 0.0
    blob = _fact_blob(fact)
    b_cjk = set(CJK_RE.findall(blob))
    b_ascii = set(ASCII_RE.findall(blob))
    cjk_frac = (len(q_cjk & b_cjk) / len(q_cjk)) if q_cjk else None
    ascii_frac = (len(q_ascii & b_ascii) / len(q_ascii)) if q_ascii else None
    if q_cjk and q_ascii:
        return 0.55 * cjk_frac + 0.45 * ascii_frac
    if q_cjk:
        return cjk_frac
    return ascii_frac


def _evidence_provenance_issues(ev: dict) -> list[str]:
    """HELM 式引文出处校验：pointer 必须可解析、quote_hash 必须匹配。"""
    if not isinstance(ev, dict):
        return ["not_dict"]
    issues = []
    quote = ev.get("quote")
    if not isinstance(quote, str) or not quote:
        issues.append("quote_missing")
    elif ev.get("quote_hash") is not None and ev.get("quote_hash") != quote_hash(quote):
        issues.append("quote_hash_mismatch")
    kind = ev.get("source_kind")
    if kind == "message":
        for key in ("message_id", "speaker", "message_at"):
            if not ev.get(key):
                issues.append(f"missing_{key}")
    elif kind == "document":
        if "document_origin" in ev or "doc_id" in ev:
            cs, ce = ev.get("char_start"), ev.get("char_end")
            if (cs is None) != (ce is None):
                issues.append("missing_char_span")
            elif cs is not None:
                if not isinstance(cs, int) or not isinstance(ce, int) or cs < 0 or ce <= cs:
                    issues.append("invalid_char_span")
            ps, pe = ev.get("page_start"), ev.get("page_end")
            if (ps is None) != (pe is None):
                issues.append("missing_page_span")
            elif ps is not None and (
                not isinstance(ps, int) or not isinstance(pe, int) or ps < 1 or pe < ps
            ):
                issues.append("invalid_page_span")
        else:
            if not ev.get("file_path"):
                issues.append("missing_file_path")
            ls, le = ev.get("line_start"), ev.get("line_end")
            if not isinstance(ls, int) or not isinstance(le, int) or ls < 1 or le < ls:
                issues.append("invalid_line_span")
    else:
        issues.append("invalid_source_kind")
    return issues


def _visible_evidence(fact: dict, store: dict):
    ev_by_id = {e.get("id"): e for e in store.get("L0_evidence", [])}
    visible, deleted, invalid = [], [], []
    for eid in fact.get("evidence_refs", []):
        ev = ev_by_id.get(eid)
        if ev is None:
            invalid.append({"evidence_id": eid, "issues": ["unresolved_reference"]})
            continue
        if ev.get("deleted"):
            deleted.append(eid)
        else:
            issues = _evidence_provenance_issues(ev)
            if issues:
                invalid.append({"evidence_id": eid, "issues": issues})
            else:
                visible.append(ev)
    return visible, deleted, invalid


def _evidence_out(ev: dict) -> dict:
    out = {"evidence_id": ev.get("id")}
    for k in (
        "source_kind", "message_id", "speaker", "message_at", "quote",
        "file_path", "line_start", "line_end", "line_start", "line_end",
        "document_origin", "synthetic_label", "is_paper_quote",
        "doc_id", "doc_version", "doc_title", "doc_sha256", "doc_url",
        "published_at", "published_at_precision", "as_of", "retrieved_at",
        "snapshot_path", "snapshot_format", "snapshot_sha256",
        "text_snapshot_path", "text_snapshot_sha256", "text_extraction",
        "page_start", "page_end", "section", "char_start", "char_end",
        "quote_hash", "derived_from", "notes", "deleted",
    ):
        if k in ev:
            out[k] = ev[k]
    return out


def _vt_out(vt: dict | None) -> dict:
    vt = vt or {}
    out = {}
    for k in ("kind", "timezone", "start", "end", "end_inclusive",
              "recurrence", "expressions", "open_ended"):
        if k in vt:
            out[k] = copy.deepcopy(vt[k])
    return out


def _stored_l2_for_fact(store: dict, fact_id: str) -> dict | None:
    for st in store.get("L2_states", []):
        if fact_id in (st.get("fact_ids") or []):
            return {
                "l2_state_id": st.get("id"),
                "stored_status": st.get("status"),
                "previous_state_id": st.get("previous_state_id"),
                "conflict_state": st.get("conflict_state"),
                "evaluated_at": st.get("evaluated_at"),
            }
    return None


def _stored_l2_states_for_fact(store: dict, fact_id: str) -> list[dict]:
    return [
        st for st in store.get("L2_states", [])
        if fact_id in (st.get("fact_ids") or [])
    ]


def _stored_conflict_state(store: dict, fact_id: str) -> str:
    vals = [
        st.get("conflict_state")
        for st in _stored_l2_states_for_fact(store, fact_id)
    ]
    if "CONFIRMED" in vals:
        return "CONFIRMED"
    if "NEEDS_VERIFICATION" in vals:
        return "NEEDS_VERIFICATION"
    return "NONE"


def _evidence_scope(ev: dict) -> str:
    if (
        ev.get("synthetic_label")
        or ev.get("document_origin") in ("COUNTERFACTUAL_SUPPLEMENT", "SYNTHETIC_SUPPLEMENT")
        or str(ev.get("doc_id", "")).startswith("syn:")
    ):
        return "hypothetical"
    return "primary"


def _fact_scope(fact: dict, visible: list[dict]) -> str:
    scopes = {_evidence_scope(e) for e in visible}
    if scopes == {"hypothetical"}:
        return "hypothetical"
    if scopes == {"primary"}:
        return "primary"
    if not scopes:
        return "unknown"
    return "mixed"


def _question_scope(question: str) -> dict:
    q = question.lower()
    primary = any(t in q for t in PRIMARY_QUERY_TERMS)
    hypothetical = any(t in q for t in HYPOTHETICAL_QUERY_TERMS)
    if not hypothetical:
        for m in re.finditer("假设", q):
            i = m.start()
            prev = q[i - 1] if i > 0 else ""
            nxt = q[i + 2:i + 3]
            if prev == "的":
                continue
            if i == 0 or nxt in ("的", "版", "中", "里", "稿", "和", "与", "跟", "对", "比", "？", "?", "，", ","):
                hypothetical = True
                break
    both_term = any(t in q for t in BOTH_SCOPE_TERMS)
    both_named = (primary and hypothetical) or both_term
    cross_cue = any(t in q for t in CROSS_SCOPE_CONFLICT_CUES)
    if both_named:
        target = "both"
    elif hypothetical:
        target = "hypothetical"
    else:
        target = "primary"
    cross_allowed = cross_cue and both_named
    return {
        "primary": primary,
        "hypothetical": hypothetical,
        "both_named": both_named,
        "cross_cue": cross_cue,
        "target": target,
        "cross_scope_conflict_allowed": cross_allowed,
    }


def _store_subject_tokens(store: dict) -> list[str]:
    tokens = set()
    for fact in store.get("L1_facts", []):
        suffix = str(fact.get("subject_key", "")).split(":")[-1].strip().lower()
        if len(suffix) >= 2 and SUBJECT_TOKEN_RE.fullmatch(suffix):
            tokens.add(suffix)
    return sorted(tokens)


def _question_subjects(question: str, store: dict) -> list[str]:
    q = question.lower()
    found = []
    for token in _store_subject_tokens(store):
        if re.search(rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])", q):
            found.append(token)
    return found


def _answerability_slots(question: str) -> list[tuple[str, re.Pattern, re.Pattern]]:
    return [
        rule for rule in ANSWERABILITY_SLOT_RULES
        if rule[1].search(question)
    ]


def _answerability_gate(question: str, store: dict, live: list):
    subjects = _question_subjects(question, store)
    slots = _answerability_slots(question)
    if not subjects and not slots:
        return live, [], [], []
    kept, rejected = [], []
    for item in live:
        fact = item[1]
        blob = _fact_blob(fact)
        subject_ok = True
        if subjects:
            matched = [
                re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", blob)
                for t in subjects
            ]
            subject_ok = all(matched) if len(subjects) == 1 else any(matched)
        slot_ok = all(rule[2].search(blob) for rule in slots)
        if subject_ok and slot_ok:
            kept.append(item)
        else:
            if not subject_ok:
                why = "answerability_subject_mismatch"
            else:
                why = "answerability_slot_mismatch"
            rejected.append({
                "fact_id": fact.get("id"),
                "reason": why,
            })
    return kept, rejected, subjects, [rule[0] for rule in slots]


def _vt_start_key(fact: dict) -> str:
    vt = fact.get("valid_time") or {}
    start = vt.get("start") or {}
    at = start.get("at") if isinstance(start, dict) else None
    return str(at or "")


def _citation(fact: dict, visible: list[dict], store: dict, now_text: str,
              conflicts: list[dict], score: float) -> dict:
    resolved = temporal.resolve_state(fact, now_text, conflicts=conflicts)
    cited_visible = visible[:CITATION_EVIDENCE_LIMIT]
    return {
        "fact_id": fact.get("id"),
        "type": fact.get("type"),
        "tags": fact.get("tags", []),
        "subject_key": fact.get("subject_key"),
        "attribute": fact.get("attribute"),
        "value": fact.get("value"),
        "statement": fact.get("statement"),
        "time_confidence": fact.get("time_confidence"),
        "valid_time": _vt_out(fact.get("valid_time")),
        "state_status": resolved.get("status") if resolved.get("ok") else "UNKNOWN",
        "state_code": resolved.get("code"),
        "state_reason": resolved.get("reason"),
        "evaluated_at": resolved.get("evaluated_at"),
        "open_ended": bool(resolved.get("open_ended", False)),
        "stored_l2": _stored_l2_for_fact(store, fact.get("id")),
        "evidence": [_evidence_out(e) for e in cited_visible],
        "evidence_omitted": max(0, len(visible) - len(cited_visible)),
        "relevance": round(score, 4),
    }


def answer(question: str, store: dict, now: str | None = None) -> dict:
    """给定问题，从 store 取候选并输出 SUPPORT/CONFLICT/INSUFFICIENT。"""
    now_text = _now_text(now)
    scored = []
    for fact in store.get("L1_facts", []):
        if fact.get("confirmation_state") == "PENDING":
            continue
        s = _match_score(question, fact)
        if s >= MIN_SCORE:
            scored.append((s, fact))
    scored.sort(key=lambda x: (-x[0], _vt_start_key(x[1])), reverse=False)

    if not scored:
        return {
            "question": question,
            "now": now_text,
            "answer_status": "INSUFFICIENT",
            "reason": "没有匹配的事实/证据；不补全",
            "citations": [],
            "citations_omitted": 0,
            "excluded": [],
        }

    top = scored[0][0]
    relevant = [(s, f) for s, f in scored if s >= max(MIN_SCORE, top - RELEVANCE_MARGIN)]

    live = []
    excluded = []
    for s, f in relevant:
        vis, deleted, invalid = _visible_evidence(f, store)
        if invalid:
            excluded.append({
                "fact_id": f.get("id"),
                "reason": "provenance_invalid",
                "invalid_evidence": invalid,
            })
        elif vis:
            live.append((s, f, vis))
        else:
            excluded.append({
                "fact_id": f.get("id"),
                "reason": "evidence_deleted" if deleted else "no_evidence",
            })

    if not live:
        return {
            "question": question,
            "now": now_text,
            "answer_status": "INSUFFICIENT",
            "reason": "匹配到事实但没有可见证据（删除证据不可见/无证据）；不补全",
            "citations": [],
            "citations_omitted": 0,
            "excluded": excluded,
        }

    scope_info = _question_scope(question)
    if scope_info["target"] in ("primary", "hypothetical"):
        scoped_live = [
            x for x in live
            if _fact_scope(x[1], x[2]) == scope_info["target"]
        ]
        if not scoped_live:
            return {
                "question": question,
                "now": now_text,
                "answer_status": "INSUFFICIENT",
                "reason": f"指定 scope（{scope_info['target']}）内没有可见证据事实；不补全",
                "citations": [],
                "citations_omitted": 0,
                "excluded": excluded,
            }
        live = scoped_live

    live, gate_rejected, gate_subjects, gate_slots = _answerability_gate(
        question, store, live
    )
    excluded.extend(gate_rejected)
    if not live and gate_rejected:
        slot_text = ",".join(gate_slots) if gate_slots else "无"
        subject_text = ",".join(gate_subjects) if gate_subjects else "无"
        return {
            "question": question,
            "now": now_text,
            "answer_status": "INSUFFICIENT",
            "reason": (
                f"answerability 槽位门未通过（目标槽位:{slot_text}；主体:{subject_text}）；不补全"
            ),
            "citations": [],
            "citations_omitted": 0,
            "excluded": excluded,
        }

    conflict_pairs = []
    conflicts_by_fact: dict[str, list[dict]] = {}
    groups: dict[tuple, list] = {}
    for s, f, vis in live:
        key = (f.get("subject_key"), f.get("attribute"))
        groups.setdefault(key, []).append((s, f, vis))
    for items in groups.values():
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                fa, vis_a = items[i][1], items[i][2]
                fb, vis_b = items[j][1], items[j][2]
                if (
                    _stored_conflict_state(store, fa.get("id")) != "CONFIRMED"
                    or _stored_conflict_state(store, fb.get("id")) != "CONFIRMED"
                ):
                    continue
                if str(fa.get("value")).strip().casefold() == str(fb.get("value")).strip().casefold():
                    continue
                sa = _fact_scope(fa, vis_a)
                sb = _fact_scope(fb, vis_b)
                if sa != sb and not scope_info["cross_scope_conflict_allowed"]:
                    continue
                c = {
                    "ok": True,
                    "status": "CONFLICT",
                    "reason": "stored_l2_conflict_state",
                    "overlap": None,
                    "relation": "CONFIRMED",
                }
                conflict_pairs.append({
                    "fact_a": fa.get("id"),
                    "fact_b": fb.get("id"),
                    "reason": "stored_l2_conflict_state",
                    "overlap": None,
                    "relation": "CONFIRMED",
                    "scope_a": sa,
                    "scope_b": sb,
                })
                conflicts_by_fact.setdefault(fa["id"], []).append(c)
                conflicts_by_fact.setdefault(fb["id"], []).append(c)

    if conflict_pairs:
        involved = set()
        for p in conflict_pairs:
            involved.add(p["fact_a"])
            involved.add(p["fact_b"])
        chosen = [x for x in live if x[1].get("id") in involved]
        answer_status = "CONFLICT"
        reason = "已存 L2 conflict_state=CONFIRMED 的同主体/属性冲突（scope/version 已隔离）"
    else:
        chosen = live
        answer_status = "SUPPORT"
        reason = "命中事实且存在可见证据；无已存 CONFIRMED 冲突（状态由 temporal.resolve_state 重算）"

    citations = [
        _citation(f, vis, store, now_text, conflicts_by_fact.get(f.get("id"), []), s)
        for s, f, vis in chosen
    ]
    if "现在" in question or "当前" in question or "目前" in question or "此刻" in question:
        citations.sort(key=lambda c: (
            0 if c.get("state_status") == "CURRENT" else 1,
            -c.get("relevance", 0),
            c.get("fact_id", ""),
        ))
    else:
        citations.sort(key=lambda c: (-c.get("relevance", 0), c.get("fact_id", "")))

    citations_omitted = 0
    if not conflict_pairs and len(citations) > CITATION_FACT_LIMIT:
        citations_omitted = len(citations) - CITATION_FACT_LIMIT
        citations = citations[:CITATION_FACT_LIMIT]

    return {
        "question": question,
        "now": now_text,
        "answer_status": answer_status,
        "reason": reason,
        "conflict_pairs": conflict_pairs,
        "citations": citations,
        "citations_omitted": citations_omitted,
        "excluded": excluded,
    }


def _load_store(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="最小查询/验证原型（只读 store，不接旧检索链路）")
    parser.add_argument("--question", "-q", required=True)
    parser.add_argument("--store", "-s", action="append", dest="stores")
    parser.add_argument("--now", default=None, help="判定时刻，ISO8601；默认当前时间")
    args = parser.parse_args(argv)

    base = Path(__file__).resolve().parent
    stores = args.stores or [
        str(base / "数据" / "记忆库-v0.1-试归档20-20261216.json"),
    ]
    results = []
    for sp in stores:
        try:
            store = _load_store(sp)
            res = answer(args.question, store, now=args.now)
            res["store"] = sp
        except Exception as exc:  # noqa: BLE001
            res = {"store": sp, "question": args.question, "answer_status": "INSUFFICIENT",
                   "error": f"{type(exc).__name__}: {exc}", "citations": []}
        results.append(res)
    out = {"question": args.question, "now": args.now, "results": results}
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
