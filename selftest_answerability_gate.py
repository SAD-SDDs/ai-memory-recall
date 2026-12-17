"""min_query.py 的 answerability 槽位门 + 主体对齐测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import min_query as Q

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


def vt():
    return {
        "kind": "INTERVAL",
        "timezone": "Asia/Shanghai",
        "start": {"kind": "KNOWN", "at": "2026-01-01", "precision": "DAY"},
        "end": {"kind": "OPEN"},
        "end_inclusive": False,
        "recurrence": None,
        "expressions": [],
        "open_ended": True,
    }


def ev(eid):
    return {
        "id": eid,
        "source_kind": "document",
        "document_origin": "PRIMARY_DOCUMENT",
        "doc_id": "arxiv:demo-v1",
        "quote": "demo",
    }


def fact(fid, subject, attr, value, statement, ref, tags=None):
    return {
        "id": fid,
        "type": "State",
        "subject_key": subject,
        "attribute": attr,
        "value": value,
        "statement": statement,
        "tags": tags or [],
        "valid_time": vt(),
        "evidence_refs": [ref],
    }


def l2(sid, fact_id, subject, attr, value, conflict_state):
    return {
        "id": sid,
        "subject_key": subject,
        "attribute": attr,
        "value": value,
        "fact_ids": [fact_id],
        "status": "CURRENT",
        "conflict_state": conflict_state,
        "previous_state_id": None,
        "evaluated_at": "2026-12-17T02:00:00+08:00",
    }


def build_store(include_somem_bm25=True):
    facts = [
        fact(
            "ft_mgtm_bm25", "system:MGTM", "experiment_settings.bm25_parameters",
            "k1=1.5,b=0.75",
            "所有方法使用 BM25，参数为 k1 = 1.5 与 b = 0.75。",
            "ev_mgtm_bm25",
        ),
        fact(
            "ft_mgtm_retrieval", "system:MGTM", "retrieval_channels.three_non_exclusive",
            "三个非互斥通道",
            "MGTM 的 BM25 检索使用词法统计和通道融合。",
            "ev_mgtm_retrieval",
        ),
        fact(
            "ft_mgtm_stop", "system:MGTM", "retrieval_channels.stopwords",
            "the,a",
            "MGTM 的 BM25 检索使用停用词表，收录 the 和 a。",
            "ev_mgtm_stop",
        ),
        fact(
            "ft_somem_gpu", "system:SoMem", "experiment_settings.gpu",
            "NVIDIA A100",
            "SoMem 的评测实验在 NVIDIA A100 GPU 上运行。",
            "ev_somem_gpu",
        ),
        fact(
            "ft_somem_limit", "system:SoMem", "limitations.task_scope",
            "对话历史记忆问答",
            "SoMem 的评测实验在对话历史上运行，主要评估记忆问答。",
            "ev_somem_limit",
        ),
        fact(
            "ft_hkg_embed", "system:HarnessKG", "retrieval_config.embedding_model",
            "BGE-M3",
            "HarnessKG 检索阶段使用 BGE 嵌入模型来编码查询。",
            "ev_hkg_embed",
        ),
        fact(
            "ft_hkg_retrieval", "system:HarnessKG", "retrieval_config.method",
            "IDF 词法重叠与字符三元组",
            "HarnessKG 检索阶段使用 IDF 加权词法重叠与字符三元组。",
            "ev_hkg_retrieval",
        ),
        fact(
            "ft_hkg_hidden", "system:HarnessKG", "architecture.hidden_dim",
            "128",
            "语义速度门中的 MLP 隐藏层维度为 128。",
            "ev_hkg_hidden",
        ),
        fact(
            "ft_hkg_mlp_only", "system:HarnessKG", "volatility_gate.formula",
            "α_r=σ(MLP(φ(r)))",
            "语义速度门中的 MLP 使用公式 α_r = σ(MLP(φ(r))) 计算权重。",
            "ev_hkg_mlp_only",
        ),
        fact(
            "ft_hkg_params", "system:HarnessKG", "architecture.parameter_count",
            "7B",
            "HarnessKG 执行器模型的参数量为 7B。",
            "ev_hkg_params",
        ),
        fact(
            "ft_hkg_caption", "system:HarnessKG", "benchmark.image_caption",
            "红色汽车",
            "该图像样本的 caption 为红色汽车。",
            "ev_hkg_caption",
        ),
        fact(
            "ft_hkg_image_distractor", "system:HarnessKG", "benchmark.image_collection",
            "图像样本库",
            "该图像样本来自图像样本库。",
            "ev_hkg_image_distractor",
        ),
        fact(
            "ft_conf_a", "system:HarnessKG", "candidate_evaluation",
            "固定启发式评估",
            "HarnessKG 执行器模型采用固定规则评估。",
            "ev_conf_a",
        ),
        fact(
            "ft_conf_b", "system:HarnessKG", "candidate_evaluation",
            "模型自行评估",
            "HarnessKG 执行器模型采用模型自评。",
            "ev_conf_b",
        ),
    ]
    if include_somem_bm25:
        facts.append(fact(
            "ft_somem_bm25", "system:SoMem", "experiment_settings.bm25_parameters",
            "k1=1.2,b=0.6",
            "SoMem 使用 BM25 检索，k1 与 b 参数为 1.2 和 0.6。",
            "ev_somem_bm25",
        ))
    evs = [ev(fx["evidence_refs"][0]) for fx in facts]
    states = [
        l2("st_conf_a", "ft_conf_a", "system:HarnessKG", "candidate_evaluation", "固定启发式评估", "CONFIRMED"),
        l2("st_conf_b", "ft_conf_b", "system:HarnessKG", "candidate_evaluation", "模型自行评估", "CONFIRMED"),
    ]
    for fx in facts:
        if fx["id"].startswith("ft_conf_"):
            continue
        states.append(l2(
            "st_" + fx["id"], fx["id"], fx["subject_key"], fx["attribute"], fx["value"], "NONE"
        ))
    return {"L0_evidence": evs, "L1_facts": facts, "L2_states": states}


def main():
    store = build_store(True)
    now = "2026-12-17T02:00:00+08:00"

    # 1. 槽位触发但所有候选都不满足目标谓词 → INSUFFICIENT 且 citations=[]
    negative_cases = [
        ("停用词表", "MGTM 使用的 BM25 检索停用词表收录了哪些词？", "stopword_list"),
        ("GPU", "SoMem 的评测实验是在哪一款 GPU 上运行的？", "gpu_model"),
        ("嵌入模型", "HarnessKG 检索阶段用哪个嵌入模型来编码查询？", "embedding_model"),
        ("隐藏层维度", "语义速度门中的 MLP 隐藏层维度是多少？", "hidden_layer_dim"),
        ("参数量", "HarnessKG 执行器模型的参数量是多少？", "parameter_count"),
        ("caption", "该图像样本的 caption 是什么？", "caption"),
    ]
    for label, question, slot in negative_cases:
        s = build_store(True)
        # 删除能正面回答该槽位的事实，只留干扰事实
        drop_ids = {
            "stopword_list": {"ft_mgtm_stop"},
            "gpu_model": {"ft_somem_gpu"},
            "embedding_model": {"ft_hkg_embed"},
            "hidden_layer_dim": {"ft_hkg_hidden"},
            "parameter_count": {"ft_hkg_params"},
            "caption": {"ft_hkg_caption"},
        }[slot]
        s["L1_facts"] = [f for f in s["L1_facts"] if f["id"] not in drop_ids]
        r = Q.answer(question, s, now=now)
        check(r["answer_status"] == "INSUFFICIENT", f"{label}槽位缺失 → INSUFFICIENT")
        check(r.get("citations") == [], f"{label}槽位缺失 → citations=[]")
        check("answerability" in r.get("reason", ""), f"{label}槽位缺失 → reason 标明 answerability")
        check(any(x.get("reason") == "answerability_slot_mismatch" for x in r.get("excluded", [])),
              f"{label}槽位缺失 → excluded 记录槽位不匹配")
        if slot == "parameter_count":
            check(not r.get("conflict_pairs"), "参数槽位缺失时不因无关已存冲突对报 CONFLICT")

    # 2. 槽位满足 → 正常 SUPPORT 并引用对应事实
    positive_cases = [
        ("GPU", "SoMem 的评测实验是在哪一款 GPU 上运行的？", "ft_somem_gpu"),
        ("隐藏层维度", "语义速度门中的 MLP 隐藏层维度是多少？", "ft_hkg_hidden"),
        ("参数量", "执行器模型的参数量是多少？", "ft_hkg_params"),
        ("嵌入模型", "HarnessKG 检索阶段用哪个嵌入模型来编码查询？", "ft_hkg_embed"),
        ("停用词表", "MGTM 使用的 BM25 检索停用词表收录了哪些词？", "ft_mgtm_stop"),
        ("caption", "该图像样本的 caption 是什么？", "ft_hkg_caption"),
        (
            "BM25 k1",
            "SoMem 使用的 BM25 检索的 k1 与 b 参数分别取什么值？",
            "ft_somem_bm25",
        ),
    ]
    for label, question, want in positive_cases:
        r = Q.answer(question, store, now=now)
        ids = [c["fact_id"] for c in r.get("citations", [])]
        check(r["answer_status"] == "SUPPORT", f"{label}槽位满足 → SUPPORT")
        check(want in ids, f"{label}槽位满足 → 引用目标事实 {want}")

    # 3. 主体对齐：问题点名 SoMem，引用不能落到 MGTM 的 BM25 参数
    s_no_somem = build_store(False)
    r = Q.answer("SoMem 使用的 BM25 检索的 k1 与 b 参数分别取什么值？", s_no_somem, now=now)
    check(r["answer_status"] == "INSUFFICIENT", "SoMem 无 BM25 参数事实 → INSUFFICIENT")
    check(r.get("citations") == [], "SoMem 缺事实时不引 MGTM 事实")
    check(any(x.get("reason") == "answerability_subject_mismatch" for x in r.get("excluded", [])),
          "主体不匹配记入 excluded")

    # 4. 显式点名单侧仍需匹配槽位；scope 隔离逻辑不代替 answerability
    check(Q._answerability_slots("模型参数量是多少？")[0][0] == "parameter_count",
          "_answerability_slots 命中 parameter_count")
    check(not Q._answerability_slots("固定写单元的策略是什么？"), "无槽位提问不触发槽位门")

    print(f"\n{passed} passed, {failed} failed")
    if failures:
        print("FAILED:", "; ".join(failures))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
