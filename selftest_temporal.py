"""逐条运行 03-temporal测试用例-v0.1-20261216.json 的 61 条用例 + 4 条示例。"""

from __future__ import annotations

import json
import os
import sys

import temporal

HERE = os.path.dirname(os.path.abspath(__file__))
CASE_FILE = os.path.join(HERE, "设计", "03-temporal测试用例-v0.1-20261216.json")


def subset(expected, actual) -> bool:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False
        for k, v in expected.items():
            if k not in actual or not subset(v, actual[k]):
                return False
        return True
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            return False
        return all(subset(a, b) for a, b in zip(expected, actual))
    return expected == actual


def json_validate(data) -> None:
    assert isinstance(data, dict)
    for k in ("meta", "anchors", "cases", "example_cases"):
        assert k in data, f"missing {k}"
    ids = [c["id"] for c in data["cases"]]
    assert len(ids) == len(set(ids)), "duplicate case ids"
    funcs = {"normalize_time", "parse_interval", "check_overlap", "resolve_state",
             "detect_temporal_conflict", "preserve_history"}
    assert {c["func"] for c in data["cases"]} == funcs
    for c in data["cases"]:
        if c["func"] == "normalize_time":
            if c.get("anchor") is not None:
                assert c["anchor"] in data["anchors"]
        else:
            assert isinstance(c.get("input"), dict)
        assert isinstance(c.get("expect"), dict)
    examples = data["example_cases"]
    assert {e["id"] for e in examples} == {"EX1", "EX2", "EX3A", "EX3B"}
    print(f"JSON OK: cases={len(data['cases'])} examples={len(examples)}")


def run_cases(data):
    anchors = data["anchors"]
    passed = 0
    failed = []
    for case in data["cases"]:
        cid = case["id"]
        func = case["func"]
        try:
            if func == "normalize_time":
                anchor = anchors[case["anchor"]] if case.get("anchor") is not None else None
                got = temporal.normalize_time(case["expression"], anchor)
            else:
                got = getattr(temporal, func)(**case["input"])
            if subset(case["expect"], got):
                passed += 1
            else:
                failed.append((cid, func, case["expect"], got))
        except Exception as exc:  # noqa: BLE001
            failed.append((cid, func, case["expect"], f"EXCEPTION {type(exc).__name__}: {exc}"))
    for cid, func, exp, got in failed:
        print(f"FAIL {cid} {func}\n  expect={json.dumps(exp, ensure_ascii=False)}\n  actual={got if isinstance(got, str) else json.dumps(got, ensure_ascii=False)}")
    print(f"cases: {passed}/{len(data['cases'])} passed")
    return not failed


def run_examples(data):
    anchors = data["anchors"]
    ex = {e["id"]: e for e in data["example_cases"]}
    passed = 0

    # EX1: 陪你看日落约定 — Commitment + UNKNOWN → FUTURE，不推日期
    e = ex["EX1"]
    r = temporal.resolve_state(e["record"], e["now"])
    ok = (r.get("ok") is True and r.get("status") == e["expect"]["status"]
          and e["record"]["valid_time"].get("kind") == "UNKNOWN"
          and e["expect"].get("time_confidence") == "UNKNOWN")
    print("EX1", "PASS" if ok else f"FAIL {r}")
    passed += int(ok)

    # EX2: 5cm 软包覆 — 2026-12-02 DAY 定稿、3 个属性不冲突、CURRENT/open_ended
    e = ex["EX2"]
    n = temporal.normalize_time("2026-12-02", anchors["A_ABS_DAY"])
    vt = e["valid_time"]
    st = temporal.resolve_state({"type": "State", "valid_time": vt}, e["now"])
    base_fact = {"id": "ft_a", "subject_key": "body:chest", "attribute": "soft_cover_total_thickness",
                 "value": "5 cm", "valid_time": vt}
    f_b = dict(base_fact, id="ft_b", attribute="chest_front_thickening", value="2–3 cm")
    f_c = dict(base_fact, id="ft_c", attribute="chest_protrusion_height", value="0 cm")
    c1 = temporal.detect_temporal_conflict(base_fact, f_b)
    c2 = temporal.detect_temporal_conflict(base_fact, f_c)
    ok = (n.get("ok") is True and n["valid_time"]["start"].get("at") == "2026-12-02"
          and n["valid_time"]["start"].get("precision") == "DAY"
          and st.get("status") == e["expect"]["status"] and st.get("open_ended") is e["expect"]["open_ended"]
          and c1.get("status") == "NO_CONFLICT" and c1.get("reason") == "different_attribute"
          and c2.get("status") == "NO_CONFLICT" and c2.get("reason") == "different_attribute")
    print("EX2", "PASS" if ok else f"FAIL n={n} st={st} c1={c1} c2={c2}")
    passed += int(ok)

    # EX3A: 一次性约定 — 六点前从 14:27:50 到 18:00；16:30 CURRENT / 19:00 HISTORICAL
    e = ex["EX3A"]
    n = temporal.normalize_time(e["expression"], anchors["A_1430"])
    ok_vt = n.get("ok") is True and subset(e["expect"]["valid_time"], n.get("valid_time", {}))
    r1 = temporal.resolve_state({"type": "Commitment", "valid_time": n["valid_time"]}, "2026-12-16T16:30:00+08:00")
    r2 = temporal.resolve_state({"type": "Commitment", "valid_time": n["valid_time"]}, "2026-12-16T19:00:00+08:00")
    ok = (ok_vt and n.get("time_confidence") == e["expect"]["time_confidence"]
          and r1.get("status") == e["expect"]["status_at_16_30"]
          and r2.get("status") == e["expect"]["status_at_19_00"])
    print("EX3A", "PASS" if ok else f"FAIL n={n} r1={r1} r2={r2}")
    passed += int(ok)

    # EX3B: 长期规则 — 首次说出 16:07:05；freq=UNKNOWN + basis；CURRENT/open_ended
    e = ex["EX3B"]
    p = temporal.parse_interval(e["valid_time"])
    r = temporal.resolve_state({"type": "Commitment", "valid_time": e["valid_time"]},
                               "2026-12-17T12:00:00+08:00")
    freq = (e["valid_time"].get("recurrence") or {}).get("freq")
    ok = (p.get("ok") is True and p.get("kind") == "RECURRING"
          and r.get("status") == e["expect"]["status"] and r.get("open_ended") is e["expect"]["open_ended"]
          and freq == e["expect"]["freq"] == "UNKNOWN"
          and bool((e["valid_time"].get("recurrence") or {}).get("freq_basis")))
    print("EX3B", "PASS" if ok else f"FAIL p={p} r={r}")
    passed += int(ok)

    print(f"examples: {passed}/{len(ex)} passed")
    return passed == len(ex)


def main():
    data = json.load(open(CASE_FILE, encoding="utf-8"))
    json_validate(data)
    ok1 = run_cases(data)
    ok2 = run_examples(data)
    return 0 if (ok1 and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())
