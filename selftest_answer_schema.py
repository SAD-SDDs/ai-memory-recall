"""early INSUFFICIENT 返回必须带 citations_omitted 的 schema 自测。

覆盖 min_query.answer() 的四条 early INSUFFICIENT 分支：
1. 无 scored；
2. 有候选但无可见证据（删除/无证据）；
3. 指定 hypothetical scope 内无可见事实；
4. answerability 槽位门全部拒绝。
另对 round1/dev 与 round3 冻结 store 跑全量 schema 检查。
"""

from __future__ import annotations

import json
from pathlib import Path

import min_query as Q

ROOT = Path(__file__).resolve().parent
STORE1 = ROOT / "数据" / "记忆库-v0.1-试归档20-20261216.json"
STORE2 = ROOT / "数据" / "记忆库-v0.1-试归档20-岸-20261216.json"
R1 = ROOT / "实验" / "round1"
R3 = ROOT / "实验" / "round3"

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


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def schema_check_one(res):
    """与 step4 只读诊断相同的输出 schema 约束。"""
    errs = []
    if not isinstance(res, dict):
        return ["result_not_dict"]
    co = res.get("citations_omitted")
    if not isinstance(co, int) or isinstance(co, bool):
        errs.append("missing_or_invalid_citations_omitted")
    elif co < 0:
        errs.append("negative_citations_omitted")
    cits = res.get("citations")
    if not isinstance(cits, list):
        errs.append("citations_not_list")
        cits = []
    if res.get("answer_status") == "INSUFFICIENT" and cits:
        errs.append("insufficient_with_citations")
    for i, c in enumerate(cits):
        if not isinstance(c, dict):
            errs.append(f"citation_{i}_not_dict")
            continue
        eo = c.get("evidence_omitted")
        if not isinstance(eo, int) or isinstance(eo, bool):
            errs.append(f"citation_{i}_missing_or_invalid_evidence_omitted")
        elif eo < 0:
            errs.append(f"citation_{i}_negative_evidence_omitted")
        if not isinstance(c.get("evidence"), list):
            errs.append(f"citation_{i}_evidence_not_list")
    return errs


def main():
    s1 = load(STORE1)
    s2 = load(STORE2)
    r1_store = load(R1 / "store_round1.json")
    r1_qs = load(R1 / "questions_round1.json")
    r1_cfg = load(R1 / "ingest_config.json")
    r3_store = load(R3 / "store_round3.json")
    r3_qs = load(R3 / "questions_round3.json")
    r3_cfg = load(R3 / "ingest_config.json")
    now = "2026-12-16T20:30:00+08:00"

    r3_q_by_id = {q["qid"]: q["question"] for q in r3_qs}
    cases = [
        ("no_scored", "汐最喜欢什么甜点？", s1, now, "没有匹配的事实/证据"),
        ("no_live_deleted", "岸的真实姓名是什么？", s2, now, "匹配到事实但没有可见证据"),
        ("scope_empty", "假设场景下岸的项目优先级是什么？", s2, now, "指定 scope（hypothetical）"),
        ("gate_empty", r3_q_by_id["K12"], r3_store, r3_cfg["fixed_now"], "answerability 槽位门未通过"),
    ]
    for label, question, store, at, reason_part in cases:
        res = Q.answer(question, store, now=at)
        check(res.get("answer_status") == "INSUFFICIENT", f"{label}: INSUFFICIENT")
        check(res.get("citations_omitted") == 0, f"{label}: citations_omitted == 0")
        check(res.get("citations") == [], f"{label}: citations 为空")
        check(reason_part in str(res.get("reason", "")), f"{label}: 命中预期 early 分支")
        errs = schema_check_one(res)
        check(errs == [], f"{label}: schema 无错误 {errs}")

    ok_res = Q.answer("汐的全名是什么？", s1, now=now)
    check(ok_res.get("answer_status") == "SUPPORT", "正常输出仍为 SUPPORT")
    check(schema_check_one(ok_res) == [], "正常输出 schema 无错误")

    for name, qs, store, cfg in [
        ("round1_dev", r1_qs, r1_store, r1_cfg),
        ("round3", r3_qs, r3_store, r3_cfg),
    ]:
        bad = []
        for q in qs:
            res = Q.answer(q["question"], store, now=cfg["fixed_now"])
            errs = schema_check_one(res)
            if errs:
                bad.append((q["qid"], errs))
        check(bad == [], f"{name} {len(qs)}题 schema 全部通过 {bad}")

    print(f"\n{passed} passed, {failed} failed")
    if failures:
        print("FAILED:", "; ".join(failures))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
