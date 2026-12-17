"""文档 L0 扩展校验 + min_query 文档锚点输出自检。

覆盖：真实论文快照/文本哈希与 char slice、PDF 页偏移、原文/合成标记、
旧式文档兼容、valid_time 的 DOCUMENT_DATE basis、min_query doc/page/char 锚点、
文档证据墓碑删除不可见，以及失败路径拒收。
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import memory_store as ms
import min_query

ROOT = Path(r"D:\大肥鱼工作区")
BASE = ROOT / "开源" / "ai-memory-recall"
SCHEMA = BASE / "设计" / "04-文档证据schema扩展示意-20261216.json"
MANIFEST = ROOT / "实验素材" / "papers" / "manifest-papers-20261216.json"
TZ = "Asia/Shanghai"
T0 = "2026-12-16T20:10:00+08:00"
T1 = "2026-12-16T20:10:01+08:00"
T2 = "2026-12-16T20:10:02+08:00"
T3 = "2026-12-16T20:10:03+08:00"
T4 = "2026-12-16T20:10:04+08:00"
NOW = "2026-12-16T20:00:00+08:00"

results: list[tuple[str, bool, str]] = []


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


def expect_error(fn, *needles):
    try:
        fn()
    except Exception as exc:
        msg = str(exc)
        for needle in needles:
            if needle not in msg:
                raise AssertionError(f"error {msg!r} missing {needle!r}")
        return True
    raise AssertionError("did not raise")


def load_schema():
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


def load_offsets():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {p["doc_id"]: p["page_offsets"] for p in manifest["papers"]}


def doc_example(schema, offsets, index: int):
    d = copy.deepcopy(schema["evidence_examples"][index])
    d.pop("id", None)
    if d.get("page_start") is not None and d["doc_id"] in offsets:
        d["page_offsets"] = list(offsets[d["doc_id"]])
    return d


def new_doc_store(schema, offsets, index: int = 0, t0: str = T0):
    store = ms.new_store(t0)
    ev = ms.add_evidence(store, doc_example(schema, offsets, index), at=t0,
                         reason="selftest document evidence")
    return store, ev


def doc_vt(ev, resolution_basis: str = "DOCUMENT_DATE"):
    return {
        "kind": "INTERVAL",
        "timezone": TZ,
        "start": {"kind": "KNOWN", "at": "2026-12-09", "precision": "DAY",
                  "event_ref": None, "relation": None},
        "end": {"kind": "OPEN", "at": None, "precision": None,
                "event_ref": None, "relation": None},
        "end_inclusive": False,
        "recurrence": None,
        "expressions": [],
        "basis": [{
            "boundary": "start",
            "evidence_id": ev["id"],
            "quote": ev["quote"],
            "doc_id": ev["doc_id"],
            "doc_version": ev["doc_version"],
            "page_start": ev["page_start"],
            "page_end": ev["page_end"],
            "char_start": ev["char_start"],
            "char_end": ev["char_end"],
            "published_at": ev["published_at"],
            "resolution_basis": resolution_basis,
        }],
        "open_ended": True,
    }


def main() -> int:
    schema = load_schema()
    offsets = load_offsets()
    expected_ids = [e["id"] for e in schema["evidence_examples"]]

    store = ms.new_store(T0)
    evs = []
    for i in range(3):
        d = doc_example(schema, offsets, i)
        evs.append(ms.add_evidence(store, d, at=T0 if i == 0 else (T1 if i == 1 else T2),
                                   reason=f"schema example {i}"))
    check("example_ids_match_schema", lambda: [e["id"] for e in evs] == expected_ids)
    check("store_validates_three_doc_examples", lambda: ms.validate_store(store) == [])
    check("doc_evidence_fields_verbatim", lambda: (
        evs[0]["doc_id"] == "arxiv:2612.14626"
        and evs[0]["page_start"] == 1 and evs[0]["page_end"] == 1
        and evs[0]["char_start"] == 1419 and evs[0]["char_end"] == 1495
        and evs[0]["quote_hash"] == ms.quote_hash(evs[0]["quote"])
        and evs[2]["synthetic_label"] == "COUNTERFACTUAL"
        and evs[2]["is_paper_quote"] is False
        and evs[2]["doc_id"] == "syn:mgtm-v2-01"
    ))

    # --- 文档有效时间 basis + L2 派生 ---
    vt = doc_vt(evs[0])
    fact = ms.add_fact(store, {
        "type": "Event",
        "tags": ["论文", "MGTM"],
        "subject_key": "paper:arxiv:2612.14626",
        "attribute": "write_unit_definition",
        "value": "disjoint adjacent write units",
        "statement": "MGTM 把交互流切成互不相连的相邻写入单元",
        "valid_time": vt,
        "time_confidence": "EXPLICIT",
        "evidence_refs": [evs[0]["id"]],
    }, at=T3, reason="document evidence fact")
    check("doc_fact_validates", lambda: ms.validate_store(store) == [])
    state = ms.derive_state(store, fact["id"], now=NOW, recorded_at=NOW)
    check("doc_fact_l2_current", lambda: (
        state["status"] == "CURRENT" and state["open_ended"] is True
        and ms.validate_store(store) == []
    ))

    # --- min_query 读取 document evidence 并输出 doc/page/char 锚点 ---
    ans = min_query.answer("MGTM 把交互流切成互不相连的相邻写入单元是什么？", store, now=NOW)
    check("min_query_document_support", lambda: (
        ans["answer_status"] == "SUPPORT" and len(ans.get("citations", [])) >= 1
    ))
    if ans.get("answer_status") == "SUPPORT" and ans.get("citations"):
        evout = ans["citations"][0]["evidence"][0]
        check("min_query_document_anchor_fields", lambda: (
            evout.get("source_kind") == "document"
            and evout.get("doc_id") == "arxiv:2612.14626"
            and evout.get("doc_version") == "v1"
            and evout.get("document_origin") == "PRIMARY_DOCUMENT"
            and evout.get("is_paper_quote") is True
            and evout.get("page_start") == 1 and evout.get("page_end") == 1
            and evout.get("char_start") == 1419 and evout.get("char_end") == 1495
            and evout.get("quote") == evs[0]["quote"]
            and evout.get("doc_sha256") == evs[0]["doc_sha256"]
            and evout.get("snapshot_path") == evs[0]["snapshot_path"]
        ))
    else:
        check("min_query_document_anchor_fields", lambda: False)

    # --- 文档证据墓碑：清理 quote/副本，证据不可见 ---
    tomb = copy.deepcopy(store)
    ms.tombstone_evidence(tomb, evs[0]["id"], at=T4, reason="selftest privacy tombstone")
    tev = next(e for e in tomb["L0_evidence"] if e["id"] == evs[0]["id"])
    check("doc_tombstone_clears_quote_and_copies", lambda: (
        tev["deleted"] is True and tev["quote"] == ""
        and tev["quote_hash"] == ms.quote_hash("")
        and tev["doc_id"] == "arxiv:2612.14626"
        and "MGTM partitions" not in json.dumps(tomb, ensure_ascii=False)
        and ms.validate_store(tomb) == []
    ))
    ans_tomb = min_query.answer("MGTM 把交互流切成互不相连的相邻写入单元是什么？", tomb, now=NOW)
    check("doc_tombstone_hidden_from_min_query", lambda: (
        ans_tomb["answer_status"] == "INSUFFICIENT"
        and ans_tomb.get("citations") == []
        and any(x.get("reason") == "evidence_deleted" for x in ans_tomb.get("excluded", []))
    ))

    # --- 失败路径：字段/哈希/切片/页/合成标记 ---
    def bad_add(mutator, *needles):
        store2 = ms.new_store(T0)
        d = doc_example(schema, offsets, 0)
        mutator(d)
        return expect_error(lambda: ms.add_evidence(store2, d, at=T0, reason="bad doc"), *needles)

    check("reject_primary_synthetic_label", lambda: bad_add(
        lambda d: d.update(synthetic_label="SYNTHETIC"),
        "primary document synthetic_label must be null"))
    check("reject_primary_is_paper_quote_false", lambda: bad_add(
        lambda d: d.update(is_paper_quote=False),
        "primary document is_paper_quote must be true"))
    check("reject_primary_doc_url_null", lambda: bad_add(
        lambda d: d.update(doc_url=None),
        "primary document doc_url required"))
    check("reject_primary_derived_from", lambda: bad_add(
        lambda d: d.update(derived_from={"doc_id": "arxiv:2612.14626"}),
        "primary document must not have derived_from"))
    check("reject_synthetic_label_missing", lambda: bad_add(
        lambda d: (d.update(document_origin="COUNTERFACTUAL_SUPPLEMENT"), d.pop("synthetic_label", None)),
        "non-primary document requires synthetic_label"))
    check("reject_synthetic_is_paper_quote_true", lambda: bad_add(
        lambda d: d.update(document_origin="COUNTERFACTUAL_SUPPLEMENT", synthetic_label="COUNTERFACTUAL",
                           is_paper_quote=True),
        "non-primary document is_paper_quote must be false"))
    check("reject_synthetic_missing_derived_from", lambda: bad_add(
        lambda d: d.update(document_origin="COUNTERFACTUAL_SUPPLEMENT", synthetic_label="COUNTERFACTUAL",
                           is_paper_quote=False, derived_from=None),
        "synthetic document requires non-empty derived_from"))
    check("reject_synthetic_doc_id_prefix", lambda: bad_add(
        lambda d: d.update(document_origin="COUNTERFACTUAL_SUPPLEMENT", synthetic_label="COUNTERFACTUAL",
                           is_paper_quote=False, derived_from={"doc_id": "arxiv:2612.14626"}),
        "non-primary document doc_id must start with syn:"))
    check("reject_synthetic_label_origin_mismatch", lambda: bad_add(
        lambda d: d.update(document_origin="SYNTHETIC_SUPPLEMENT"),
        "synthetic supplement label mismatch"))
    check("reject_snapshot_hash_mismatch", lambda: bad_add(
        lambda d: d.update(snapshot_sha256="0" * 64),
        "snapshot_sha256 does not match snapshot file"))
    check("reject_doc_sha_mismatch", lambda: bad_add(
        lambda d: d.update(doc_sha256="0" * 64),
        "doc_sha256 does not match snapshot file"))
    check("reject_text_snapshot_hash_mismatch", lambda: bad_add(
        lambda d: d.update(text_snapshot_sha256="0" * 64),
        "text_snapshot_sha256 mismatch"))
    check("reject_quote_hash_mismatch", lambda: bad_add(
        lambda d: d.update(quote_hash="sha256:" + "0" * 64),
        "quote_hash mismatch"))
    check("reject_quote_slice_mismatch", lambda: bad_add(
        lambda d: d.update(char_start=d["char_start"] + 1),
        "quote does not match text_snapshot"))
    check("reject_char_range_invalid", lambda: bad_add(
        lambda d: d.update(char_end=d["char_start"]),
        "invalid char_start/char_end"))
    check("reject_page_offsets_missing", lambda: bad_add(
        lambda d: d.pop("page_offsets", None),
        "page_offsets required for paged document"))
    check("reject_page_range_invalid", lambda: bad_add(
        lambda d: d.update(page_start=2, page_end=1),
        "invalid page range"))
    check("reject_page_offsets_inconsistent", lambda: bad_add(
        lambda d: d.update(page_start=2, page_end=2),
        "page_start/page_end inconsistent"))
    check("reject_page_offsets_invalid_order", lambda: bad_add(
        lambda d: d.update(page_offsets=[0, 500, 400]),
        "invalid page_offsets"))
    check("reject_published_at_format", lambda: bad_add(
        lambda d: d.update(published_at="2026/12/09"),
        "must match DAY"))
    check("reject_snapshot_missing_file", lambda: bad_add(
        lambda d: d.update(snapshot_path=r"D:\大肥鱼工作区\experiment\missing.pdf"),
        "snapshot_path not found"))
    check("reject_text_snapshot_missing_file", lambda: bad_add(
        lambda d: d.update(text_snapshot_path=r"D:\大肥鱼工作区\experiment\missing.txt"),
        "text_snapshot_path not found"))
    check("reject_as_of_invalid", lambda: bad_add(
        lambda d: d.update(as_of="not-a-date"),
        "as_of must be date or RFC3339"))
    check("reject_retrieved_at_no_tz", lambda: bad_add(
        lambda d: d.update(retrieved_at="2026-12-16 20:00"),
        "retrieved_at must be RFC3339"))
    check("reject_missing_published_at", lambda: bad_add(
        lambda d: d.pop("published_at", None),
        "missing published_at"))
    check("reject_missing_doc_title", lambda: bad_add(
        lambda d: d.pop("doc_title", None),
        "missing doc_title"))
    check("reject_bad_snapshot_format", lambda: bad_add(
        lambda d: d.update(snapshot_format="docx"),
        "invalid snapshot_format"))

    # --- 失败路径：valid_time 的 document basis ---
    def bad_fact(mut_vt, *needles):
        store2, ev2 = new_doc_store(schema, offsets, 0)
        bad = doc_vt(ev2)
        mut_vt(bad)
        return expect_error(lambda: ms.add_fact(store2, {
            "type": "Event", "tags": [], "subject_key": "paper:x", "attribute": "a",
            "value": 1, "statement": "x", "valid_time": bad,
            "time_confidence": "EXPLICIT", "evidence_refs": [ev2["id"]],
        }, at=T1, reason="bad basis"), *needles)

    check("reject_doc_basis_wrong_resolution", lambda: bad_fact(
        lambda vt: vt["basis"][0].update(resolution_basis="DOCUMENT_AS_OF"),
        "DOCUMENT_DATE"))
    check("reject_doc_basis_missing_page", lambda: bad_fact(
        lambda vt: vt["basis"][0].pop("page_start", None),
        "document anchor mismatch"))
    check("reject_doc_basis_missing_basis", lambda: bad_fact(
        lambda vt: vt.update(basis=[]),
        "must carry a message anchor basis or document basis"))

    print(f"\nDOCUMENT_EVIDENCE_SELFTEST {sum(1 for _, ok, _ in results if ok)}/{len(results)} passed")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
