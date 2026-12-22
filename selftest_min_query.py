"""min_query.py 的最小验证测试。

覆盖：引对句、历史 vs 当前、状态链、删除证据不可见、无证据不补、
合成同主体同属性重叠冲突 → CONFLICT/DISPUTED。
"""

from __future__ import annotations

import copy
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import min_query as Q

ROOT = Path(__file__).resolve().parent
STORE1 = ROOT / "数据" / "记忆库-v0.1-试归档20-20261216.json"
STORE2 = ROOT / "数据" / "记忆库-v0.1-试归档20-岸-20261216.json"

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


def evidence_by_id(store, evidence_id):
    for e in store["L0_evidence"]:
        if e.get("id") == evidence_id:
            return e
    return None


def fact_by_id(store, fact_id):
    for f in store["L1_facts"]:
        if f.get("id") == fact_id:
            return f
    return None


def citation_by_fact(result, fact_id):
    for c in result.get("citations", []):
        if c.get("fact_id") == fact_id:
            return c
    return None


def main():
    s1 = load(STORE1)
    s2 = load(STORE2)
    now = "2026-12-16T20:30:00+08:00"

    # 1. 引对句：全名唯一命中；quote 与 L0 逐字一致；锚点/time 带出
    r = Q.answer("汐的全名是什么？", s1, now=now)
    check(r["answer_status"] == "SUPPORT", "全名问题 SUPPORT")
    check(len(r["citations"]) == 1, "全名问题只有一条引用")
    c = r["citations"][0]
    check(c["fact_id"] == "ft_1ca945c38b2f0cad", "全名引用正确 fact_id")
    ev = evidence_by_id(s1, c["evidence"][0]["evidence_id"])
    check(ev is not None and c["evidence"][0]["quote"] == ev.get("quote"), "全名 quote 与 L0 逐字一致")
    check(c["evidence"][0]["message_id"] == "52896", "全名锚点 message_id=52896")
    check(c["evidence"][0]["message_at"] == "2026-12-06T00:47:52+08:00", "全名锚点 message_at 正确")
    check(c["state_status"] == "CURRENT", "全名状态 CURRENT")
    check((c["valid_time"].get("start") or {}).get("at") == "2026-12-06T00:47:52+08:00", "全名 valid_time.start 正确")

    # 2. 历史 vs 当前：同 subject+attribute 的两个语音状态点在合适的 now 下分别 CURRENT/HISTORICAL
    r = Q.answer("汐的语音通道状态是什么？", s1, now="2026-12-07T20:43:37+08:00")
    check(r["answer_status"] == "SUPPORT", "语音状态问题 SUPPORT")
    old = citation_by_fact(r, "ft_2aaf063d8cd20431")
    new = citation_by_fact(r, "ft_49b6776318654f99")
    check(old is not None and new is not None, "语音状态两个历史/当前事实都在")
    check(old is not None and old["state_status"] == "HISTORICAL", "语音旧状态 HISTORICAL")
    check(new is not None and new["state_status"] == "CURRENT", "语音新状态 CURRENT")
    check(new is not None and new["evidence"][0]["message_id"] == "53364", "语音新状态引 53364")
    check(old is not None and old["evidence"][0]["message_id"] == "52907", "语音旧状态引 52907")
    r_late = Q.answer("汐的语音通道状态是什么？", s1, now=now)
    check(all(c["state_status"] == "HISTORICAL" for c in r_late["citations"]), "较晚 now 两条语音状态都 HISTORICAL")

    # 3. 状态链 F07→F08：previous_state_id 接上；不误判冲突
    r = Q.answer("岸的项目优先级是什么？", s2, now=now)
    check(r["answer_status"] == "SUPPORT", "项目优先级 SUPPORT")
    c7 = citation_by_fact(r, "ft_07ff5c59bd8bec9d")
    c8 = citation_by_fact(r, "ft_1ee6868ff673d923")
    check(c7 is not None and c8 is not None, "优先级两状态都在")
    check(c7 is not None and c7["stored_l2"]["l2_state_id"] == "st_969c587665b2873a", "F07 L2 id 正确")
    check(c8 is not None and c8["stored_l2"]["previous_state_id"] == "st_969c587665b2873a", "F08 previous 指向 F07")
    check(all(c["state_status"] == "HISTORICAL" for c in r["citations"]), "优先级状态链均 HISTORICAL")
    check(not r.get("conflict_pairs"), "改口链不误报 CONFLICT")

    # 4. 当前规则：CURRENT + open_ended
    r = Q.answer("岸的工作质量标准是什么？", s2, now=now)
    check(r["answer_status"] == "SUPPORT", "质量标准 SUPPORT")
    check(len(r["citations"]) == 1 and r["citations"][0]["fact_id"] == "ft_f5b1b4257574f4e2", "质量标准引用 F13")
    c = r["citations"][0]
    check(c["state_status"] == "CURRENT" and c["open_ended"] is True, "质量标准 CURRENT/open_ended")
    check(c["evidence"][0]["message_id"] == "54200", "质量标准锚点 54200")

    # 5. 删除证据不可见：仅剩墓碑时 INSUFFICIENT，无原文/PII
    r = Q.answer("岸的真实姓名是什么？", s2, now=now)
    check(r["answer_status"] == "INSUFFICIENT", "删除证据问题 INSUFFICIENT")
    check(r.get("citations") == [], "删除证据无引用")
    check(any(x.get("reason") == "evidence_deleted" for x in r.get("excluded", [])), "excluded 标 evidence_deleted")
    blob = json.dumps(r, ensure_ascii=False)
    check("陈洪尧" not in blob and "2025011427" not in blob, "输出不含已删姓名学号")
    c1 = fact_by_id(s1, "ft_d43639e6b943e64c")
    check(c1 is not None and "陈洪尧" not in json.dumps(s1, ensure_ascii=False), "第一批 store 无姓名学号")

    # 6. 无证据不补：无匹配事实 → INSUFFICIENT，空引用
    for label, q, store in [
        ("甜点", "汐最喜欢什么甜点？", s1),
        ("火星", "岸明天去火星吗？", s2),
    ]:
        r = Q.answer(q, store, now=now)
        check(r["answer_status"] == "INSUFFICIENT", f"{label}无证据 INSUFFICIENT")
        check(r.get("citations") == [], f"{label}无证据空引用")
        check(r.get("reason", ""), f"{label}有 reason")

    # 7. 冲突只读已存 L2 conflict_state：查询时不重跑 detect_temporal_conflict
    s3 = copy.deepcopy(s1)
    f_old = fact_by_id(s3, "ft_2aaf063d8cd20431")
    f_new = fact_by_id(s3, "ft_49b6776318654f99")
    check(f_old is not None and f_new is not None, "合成冲突前两条状态存在")
    if f_old is not None and f_new is not None:
        f_new["valid_time"] = copy.deepcopy(f_old["valid_time"])
        r = Q.answer("汐的语音通道状态是什么？", s3, now="2026-12-06T00:54:48+08:00")
        check(r["answer_status"] == "SUPPORT", "L2 无 CONFIRMED 时重叠不同值不判 CONFLICT")
        check(not r.get("conflict_pairs"), "L2 无 CONFIRMED 时 conflict_pairs 为空")
        for st in s3.get("L2_states", []):
            if (
                "ft_2aaf063d8cd20431" in (st.get("fact_ids") or [])
                or "ft_49b6776318654f99" in (st.get("fact_ids") or [])
            ):
                st["conflict_state"] = "CONFIRMED"
        r = Q.answer("汐的语音通道状态是什么？", s3, now="2026-12-06T00:54:48+08:00")
        check(r["answer_status"] == "CONFLICT", "合成冲突返回 CONFLICT")
        check(len(r.get("conflict_pairs", [])) >= 1, "conflict_pairs 非空")
        check(len(r["citations"]) == 2, "冲突引用两条")
        check(all(c["state_status"] == "DISPUTED" for c in r["citations"]), "冲突条目 resolve_state 为 DISPUTED")

    # 8. 新模块不依赖旧链路
    src = (ROOT / "min_query.py").read_text(encoding="utf-8")
    check("import decide" not in src and "import search" not in src and "import rerank" not in src
          and "import bm25" not in src.lower(), "min_query 不依赖旧 BM25/decide/search/rerank")

    # 9. CLI 可运行，输出 JSON 结构
    import min_query
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = min_query.main(["-q", "汐的全名是什么？", "-s", str(STORE1),
                             "--now", "2026-12-16T20:30:00+08:00"])
    check(rc == 0, "CLI 返回 0")
    try:
        out = json.loads(buf.getvalue())
        check(out["results"][0]["answer_status"] == "SUPPORT", "CLI JSON 答案 SUPPORT")
    except Exception as exc:  # noqa: BLE001
        check(False, f"CLI 输出可解析 JSON ({exc})")

    print(f"\n{passed} passed, {failed} failed")
    if failures:
        print("FAILED:", "; ".join(failures))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
