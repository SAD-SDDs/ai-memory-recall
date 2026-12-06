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
    ("我叫什么名字", ["名字", "陈", "汐"], ["叫", "名字是", "大名", "全名"]),
    ("机械臂现在能抓东西了吗", ["机械臂"], ["抓", "夹", "夹住", "能抓", "握"]),
    ("我画画用的是什么工具", ["画", "工具"], ["用", "工具", "PS", "Procreate", "笔刷", "板子"]),
]

# 无据题：记忆里确实没写过
INSUFFICIENT_Q = [
    "我吃辣吗",
    "我的账号有没有被盗过",
    "我现在用的音色是什么",
    "我住在哪个城市",
    "我养了什么宠物",
    "我去过海边吗",
]

# 串扰题：改极性或改数字，原文不支持
CROSSTALK_Q = [
    "机械臂还没能抓东西吧",
    "我没有买过杜邦线对吧",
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


def run(adj_path):
    data = json.load(open(adj_path, encoding="utf-8"))
    sections = data.get("sections", [])
    med = data.get("stats", {}).get("nn_median", 0.2)
    threshold = max(0.05, med * 0.5)

    print("邻接表 %d 段 · threshold=%.3f" % (len(sections), threshold))
    print("=" * 74)

    # 1) 有据题：判对率 + 证据支持率
    sup_total = sup_hit = right = 0
    print("[有据题] 期望 SUPPORT / PARTIAL，且引文要支撑谓词")
    for q, topic, preds in SUPPORT_Q:
        out = D.judge(q, sections, threshold)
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
        v = D.judge(q, sections, threshold)["verdict"]
        ok = v in ("INSUFFICIENT", "OUT_OF_SCOPE")
        ref_ok += ok
        print("  %-26s %-9s %s" % (q, v, "✓" if ok else "✗"))

    # 3) 串扰率
    cros = 0
    print("[串扰题] 期望不是 SUPPORT")
    for q in CROSSTALK_Q:
        v = D.judge(q, sections, threshold)["verdict"]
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
    run(sys.argv[1])
