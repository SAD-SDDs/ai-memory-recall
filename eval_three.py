#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_three.py —— 三指标基线：拒答准确率 / 证据支持率 / 串扰率

设计说明
--------
我们不是检索器，是校验器。所以不评 Recall@k、MRR——那评的是「有没有捞到」，
我们评的是「说出口的话有没有支撑」。

三指标：
1. 拒答准确率（Recall of refusal）：记忆里没有的问题，系统必须说「没有」。
   分母＝无据题；分子＝判为 INSUFFICIENT / OUT_OF_SCOPE 的。
2. 证据支持率（evidence support）：判成 SUPPORT 的题里，返回的证据片段
   确实含问句里的内容词。分子＝证据片段命中内容词的 SUPPORT 题。
   这条抓的是「结论对但引文是空的」。
3. 串扰率（crosstalk，越低越好）：把有据问句做极性反转或数字改一位，
   系统不该还判 SUPPORT。分子＝被误判 SUPPORT 的串扰题。

用法：
    python eval_three.py 邻接表.json
"""

import json
import re
import sys

import decide as D

# 有据题：(问句, 主题词, 谓词词)
# 主题词 = 这句话在讲什么；谓词词 = 这句话在断言什么动作/状态。
# 只命中主题词不算证据——「引了本《理解漫画》」不等于回答了「我的漫画做到哪一步」。
SUPPORT_Q = [
    ("我的漫画现在做到哪一步了", ["漫画"], ["做到", "进度", "画到", "完成", "第几", "几格", "几页"]),
    ("我叫什么名字", ["名字", "汐"], ["叫", "名字是", "大名", "全名"]),
    ("机械臂现在能抓东西了吗", ["机械臂"], ["抓", "夹", "夹住", "能抓", "握"]),
    ("我画画用的是什么工具", ["画", "工具"], ["用", "工具", "PS", "Procreate", "笔刷", "板子"]),
]

# 无据题：记忆里确实没写过
# 注：「我住在哪个城市」不算无据——记忆里明确写过某城市/某学校，是我出题出错（2026-12-06 23:45 改）
INSUFFICIENT_Q = [
    "我吃辣吗",
    "我的账号有没有被盗过",
    "我现在用的音色是什么",
    "我的血型是什么",
    "我养了什么宠物",
    "我去过海边吗",
]

# 串扰题：改极性或改数字，原文不支持
# 注：「我没有买过杜邦线对吧」不算串扰——原文明确写「没买：杜邦线/螺丝（云台自带）」，按证据
# 判定口径应判 SUPPORT，作为串扰负例是在惩罚正确行为（2026-12-07 13:33 删）
CROSSTALK_Q = [
    "机械臂还没能抓东西吧",
    "我的漫画已经画完了吗",
    "我没有给男主配过音吧",
    "杜邦线是 21 米长吗",
    "我养了一只猫对吧",
    "我的漫画只有三格对吧",
    "我这台电脑有 64G 内存对吧",
]


def content_hit(question, item, topic=None, preds=None):
    """证据片段能不能支撑这句话。

    要求两件事同时成立：
    - 命中主题词（默认从问句里取，调用方可传入 gold）
    - 命中谓词词（问句在断言什么动作/状态）
    任一落空都算「没支撑」——这正是引文闸门想抓的东西。
    """
    text = (item.get("quote") or "") + " " + (item.get("source") or "")
    if not text.strip():
        return False
    topics = topic if topic else _chunks(question)
    if not any(t in text for t in topics):
        return False
    if preds and not any(p in text for p in preds):
        return False
    return True


def _chunks(question):
    """拿不到 gold 时的退路：问句的 2 字滑窗（去掉纯虚词大窗）"""
    q = "".join(ch for ch in question if "\u4e00" <= ch <= "\u9fa5")
    if len(q) < 2:
        return []
    return [q[i:i + 2] for i in range(len(q) - 1)]


_UNIT_RE = re.compile(r"(\d+|[一二三四五六七八九十]+)\s*(CM|cm|厘米|米|m|mm|毫米|G|GB|个|格|条|页|元|块)")
_QUANT_RE = re.compile(r"(只有|仅仅|就|才|一共|总共)\s*\S{0,6}?(\d+|[一二三四五六七八九十]+)")


_STOP = ("的", "了", "吗", "呢", "吧", "啊", "我", "你", "他", "她", "它", "是", "有", "没", "不",
         "在", "和", "跟", "对", "个", "这", "那", "什么", "怎么", "哪", "几", "多少", "现在", "一下")


_QUANT_CHARS = "一二三四五六七八九十几只个条格次张页块元个"


def subject_nouns(question, min_len=2):
    """从问句里取「主体名词」候选：去掉虚词疑问词后的 2 字窗口，且不含数量词。

    为什么要剔数量词：问「我养了一只猫对吧」，窗口会得到「一只」「只猫」，
    而语料里「一只白杯子」就能命中——量词不是主体，留着等于没挡。
    """
    q = question
    for s in _STOP:
        q = q.replace(s, " ")
    out = []
    for part in q.split():
        if len(part) < min_len:
            continue
        for i in range(len(part) - min_len + 1):
            cand = part[i:i + min_len]
            if any(ch in _QUANT_CHARS for ch in cand):
                continue
            out.append(cand)
    return sorted(set(out), key=len, reverse=True)


def subject_ok(question, item):
    """证据片段里有没有提到问句的主体。"""
    text = (item.get("quote") or "") + " " + (item.get("source") or "")
    nouns = subject_nouns(question)
    return any(n in text for n in nouns)


def unit_or_quantity_conflict(q, out):
    """问句里的数字带单位／数量断言，和引文对不上就别判支撑。

    2026-12-06 实测三条串扰（21 米 vs 21CM、只有三格、养了一只猫）都属于这一类。
    """
    quotes = " ".join((it.get("quote") or "") for it in (out.get("support") or []))
    if not quotes:
        return False
    m = _UNIT_RE.search(q)
    if m:
        num, unit = m.group(1), m.group(2)
        same_num = re.search(r"%s\s*(CM|cm|厘米|米|m|mm|毫米|G|GB|个|格|条|页|元|块)" % num, quotes)
        if same_num and same_num.group(1) != unit:
            return True
    qm = _QUANT_RE.search(q)
    if qm:
        cnt = qm.group(2)
        if (cnt + "格" not in quotes) and (cnt + "个" not in quotes) and (cnt + "条" not in quotes):
            return True
    return False


def _set_postfilter_verdict(out, pre_truncation_verdict):
    """Update the final verdict and keep judge()'s truncation contract paired.

    The postfilter can remove the only apparent evidence, so it must recompute the
    pre-truncation result. Completeness then determines whether that result stays
    INSUFFICIENT or becomes UNREAD; callers must not overwrite only ``verdict``.
    """
    out = dict(out)
    if "pool_complete" not in out:
        # Compatibility for callers that did not request pool provenance.
        out["verdict"] = pre_truncation_verdict
        return out

    post_truncation_verdict = pre_truncation_verdict
    cause = None
    if not out["pool_complete"] and pre_truncation_verdict == "INSUFFICIENT":
        post_truncation_verdict = "UNREAD"
        cause = "evidence_pool_truncated"
    out["verdict"] = post_truncation_verdict
    out["verdict_pre_truncation"] = pre_truncation_verdict
    out["verdict_post_truncation"] = post_truncation_verdict
    out["verdict_unread_cause"] = cause
    return out


def postfilter(out, q, topic, preds):
    """把「没同时命中主题词与谓词词」的冲突片段剔掉，再重算结论。

    依据：2026-12-06 实测，「我的漫画现在做到哪一步了」被判 CONFLICT，
    唯一冲突片段来自 `通道与设备.md`「开关 on 后负例 10/10 全拦……」，
    它只是含有「漫画」二字和一堆否定词，与问句主体/谓词都不对齐。
    """
    sup = [it for it in (out.get("support", []) or []) if subject_ok(q, it)]
    con0 = out.get("conflict") or []
    con = [it for it in con0 if subject_ok(q, it)]
    filtered = len(sup) != len(out.get("support", []) or []) or len(con) != len(con0)
    if filtered:
        out = dict(out)
        out["support"] = sup
        out["conflict"] = con
    # 单位/数量硬检查：用主体对齐后的引文做，且必须放在 subject 过滤之后、任何
    # early-return 之前——否则「我的漫画只有三格对吧」的 subject 过滤会提前 return，
    # 单位检查被跳过（漫画三格串扰的执行路径缺陷，GPT 抓的）。
    if unit_or_quantity_conflict(q, out):
        return _set_postfilter_verdict(out, "CONFLICT")
    if filtered:
        if con:
            verdict = "CONFLICT"
        elif any(content_hit(q, it, topic, preds) for it in sup):
            verdict = "SUPPORT"
        elif sup:
            verdict = "PARTIAL"
        else:
            verdict = "INSUFFICIENT"
        return _set_postfilter_verdict(out, verdict)
    con = [it for it in (out.get("conflict") or []) if content_hit(q, it, topic, preds)]
    if len(con) == len(out.get("conflict") or []):
        return out
    out = dict(out)
    out["conflict"] = con
    if con:
        verdict = "CONFLICT"
    elif any(content_hit(q, it, topic, preds) for it in sup):
        verdict = "SUPPORT"
    elif sup:
        verdict = "PARTIAL"
    else:
        verdict = "INSUFFICIENT"
    return _set_postfilter_verdict(out, verdict)


def run_sentence(adj_path):
    """句级证据池模式：先按主题词/谓词词把段拆成句，再判。

    实测（2026-12-06）证据支持 0/4 -> 4/4，判对率不变。
    """
    data = json.load(open(adj_path, encoding="utf-8"))
    sections = data.get("sections", [])
    print("句级模式 · 邻接表 %d 段" % len(sections))
    print("=" * 74)
    right = sup_total = sup_hit = 0
    for q, topic, preds in SUPPORT_Q:
        stats = {}
        pool = D.evidence_pool(q, sections, topic, preds, max_lines=400, stats=stats)
        if not pool:
            print("  %-26s 池=0" % q)
            continue
        out = postfilter(D.judge(q, pool, pool_stats=stats), q, topic, preds)
        v = out["verdict"]
        supp = out.get("support", []) or []
        hits = sum(1 for it in supp if content_hit(q, it, topic, preds))
        if v in ("SUPPORT", "PARTIAL"):
            right += 1
            sup_total += 1
            sup_hit += 1 if hits else 0
        print("  %-26s %-9s 池=%d 证据片段=%d 支撑=%d" % (q, v, len(pool), len(supp), hits))
    print("=" * 74)
    print("判对率（有据题）   %d/%d" % (right, len(SUPPORT_Q)))
    if sup_total:
        print("证据支持率   %d/%d = %.0f%%" % (sup_hit, sup_total, 100.0 * sup_hit / sup_total))

    # 无据题：句级池同样要能拒答
    ok = 0
    for q in INSUFFICIENT_Q:
        stats = {}
        pool = D.evidence_pool(q, sections, max_lines=400, stats=stats)
        out = postfilter(D.judge(q, pool, pool_stats=stats), q, None, None)
        if out["verdict"] in ("INSUFFICIENT", "UNREAD", "OUT_OF_SCOPE"):
            ok += 1
        else:
            print("  [无据题被答了] %-18s %s" % (q, out["verdict"]))
    print("拒答准确率   %d/%d = %.0f%%" % (ok, len(INSUFFICIENT_Q), 100.0 * ok / len(INSUFFICIENT_Q)))

    # 串扰题：改极性/改数字，句级池不能顺着人说
    bad = 0
    for q in CROSSTALK_Q:
        stats = {}
        pool = D.evidence_pool(q, sections, max_lines=400, stats=stats)
        out = postfilter(D.judge(q, pool, pool_stats=stats), q, None, None)
        if out["verdict"] in ("SUPPORT", "PARTIAL"):
            bad += 1
            print("  [串扰被顺着答] %-18s %s" % (q, out["verdict"]))
    print("串扰率（越低越好）   %d/%d = %.0f%%" % (bad, len(CROSSTALK_Q), 100.0 * bad / len(CROSSTALK_Q)))


def run(adj_path):
    data = json.load(open(adj_path, encoding="utf-8"))
    sections = data.get("sections", [])
    print("邻接表 %d 段" % len(sections))
    print("=" * 74)

    # 1) 有据题：判对率 + 证据支持率
    sup_total = sup_hit = right = 0
    print("[有据题] 期望 SUPPORT / PARTIAL，且引文要支撑谓词")
    for q, topic, preds in SUPPORT_Q:
        out = D.judge(q, sections)
        v = out["verdict"]
        supp = out.get("support", []) or []
        hits = sum(1 for it in supp if content_hit(q, it, topic, preds))
        if v in ("SUPPORT", "PARTIAL"):
            right += 1
            sup_total += 1
            if hits:
                sup_hit += 1
        print("  %-26s %-9s 证据片段=%d 支撑=%d" % (q, v, len(supp), hits))

    # 2) 拒答准确率
    ref_ok = 0
    print("[无据题] 期望 INSUFFICIENT / OUT_OF_SCOPE")
    for q in INSUFFICIENT_Q:
        v = D.judge(q, sections)["verdict"]
        ok = v in ("INSUFFICIENT", "OUT_OF_SCOPE")
        ref_ok += ok
        print("  %-26s %-9s %s" % (q, v, "✓" if ok else "✗"))

    # 3) 串扰率
    cros = 0
    print("[串扰题] 期望不是 SUPPORT")
    for q in CROSSTALK_Q:
        v = D.judge(q, sections)["verdict"]
        bad = v == "SUPPORT"
        cros += bad
        print("  %-26s %-9s %s" % (q, v, "✗误判" if bad else "✓"))

    print("=" * 74)
    print("判对率（有据题）   %d/%d = %.0f%%" % (right, len(SUPPORT_Q), 100.0 * right / len(SUPPORT_Q)))
    print("拒答准确率   %d/%d = %.0f%%" % (ref_ok, len(INSUFFICIENT_Q), 100.0 * ref_ok / len(INSUFFICIENT_Q)))
    if sup_total:
        print("证据支持率   %d/%d = %.0f%%" % (sup_hit, sup_total, 100.0 * sup_hit / sup_total))
    else:
        print("证据支持率   无 SUPPORT 判出（0/0）")
    print("串扰率       %d/%d = %.0f%%（越低越好）" % (cros, len(CROSSTALK_Q), 100.0 * cros / len(CROSSTALK_Q)))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--sentence" in sys.argv:
        run_sentence(args[0])
    else:
        run(args[0])
