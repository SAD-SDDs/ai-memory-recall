#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：12 条「一句话能不能被记忆支持」的判例（四态）。

四态映射（decide.judge 的三态 / PARTIAL）：
    supported   -> SUPPORT
    unsupported -> CONFLICT
    partial     -> PARTIAL
    no_evidence -> INSUFFICIENT
"""

from decide import judge

CORPUS = [
    {"id": "c01", "source": "显卡.md", "title": "显卡", "lines": [1, 2],
     "text": "4090 一直没下单，最后买的是 4080。"},
    {"id": "c02", "source": "画册.md", "title": "画册", "lines": [1, 2],
     "text": "那本画册的幅面是 21 厘米 × 29.7 厘米。"},
    {"id": "c03", "source": "升级.md", "title": "显卡升级", "lines": [1, 2],
     "text": "等预算下来打算换张卡。"},
    {"id": "c04", "source": "搬家.md", "title": "2026-03-05 搬家", "lines": [1, 2],
     "text": "2026-03-05 从江城搬到京城，江城的房子退了。"},
    {"id": "c05", "source": "车.md", "title": "车", "lines": [1, 2],
     "text": "车我天天开、钥匙在我这，但登记在我哥名下、贷款他还。"},
    {"id": "c06", "source": "机器.md", "title": "两台机器", "lines": [1, 2],
     "text": "台式机配 4080，4090 装在笔记本上。"},
    {"id": "c07", "source": "面馆.md", "title": "面馆", "lines": [1, 2],
     "text": "这家的面不好吃，别去。"},
    {"id": "c08", "source": "方案.md", "title": "方案", "lines": [1, 2],
     "text": "那个方案不是不行，是太贵。"},
    {"id": "c09", "source": "漫画.md", "title": "漫画", "lines": [1, 4],
     "text": "漫画在平台上连载，每周更一话。上色我自己来，稿费按点击算。"},
    {"id": "c10", "source": "设备.md", "title": "设备", "lines": [1, 6],
     "text": "新买的笔刷用在数位板上。iPad 是去年买的，平时看片子。"},
]

CASES = [
    ("q1", "我买过 4090 吗？", "unsupported"),
    ("q2", "4090 我确实没买吧？", "supported"),
    ("q3", "我买的是 4090 吗？", "unsupported"),
    ("q4", "我那本画册的幅面是 21 米宽吗？", "unsupported"),
    ("q5", "我换显卡了吗？", "no_evidence"),
    ("q6", "我现在住江城吗？", "unsupported"),
    ("q7", "那辆车是我的吗？", "partial"),
    ("q8", "我的 4090 是台式机吗？", "unsupported"),
    ("q9", "我说过这家面好吃吗？", "unsupported"),
    ("q10", "我说过那个方案不行吗？", "unsupported"),
    ("q11", "我的漫画拿过奖吗？", "no_evidence"),
    ("q12", "我的笔刷是在 iPad 上买的吗？", "no_evidence"),
]

WANT = {
    "supported": "SUPPORT",
    "unsupported": "CONFLICT",
    "partial": "PARTIAL",
    "no_evidence": "INSUFFICIENT",
}

# (qid, 问句, [陷阱句, 真支持句], [期望, 期望])
PAIRS = [
    ("q12", "我的笔刷是在 iPad 上买的吗？",
     ["笔刷和 iPad 都是上个月买的。", "笔刷是在 iPad 上买的，花了两百块。"],
     ["INSUFFICIENT", "SUPPORT"]),
    ("q10", "我说过那个方案不行吗？",
     ["那个方案不是不行，是太贵。", "那个方案不行，太贵了。"],
     ["CONFLICT", "SUPPORT"]),
    ("q1", "我买过 4090 吗？",
     ["4090 一直没下单，最后买的是 4080。", "4090 买了，装在新机器上。"],
     ["CONFLICT", "SUPPORT"]),
]


def check_pairs():
    """规则对照：同一问句配一句「陷阱句」和一句「真支持句」。

    只看 12 条语料里的四态，规则可能只是碰巧通过了；成对跑一遍才知道
    「否定/关系」是真的被判了极性，还是碰巧没撞上。
    """
    bad = 0
    for qid, q, texts, want in PAIRS:
        for i, (text, w) in enumerate(zip(texts, want)):
            secs = [{"id": "p%d" % i, "source": "对照.md", "title": "对照",
                     "lines": [i + 1, i + 1], "text": text}]
            got = judge(q, secs)["verdict"]
            ok = got == w
            if not ok:
                bad += 1
            print("%s  %-4s %-26s %-12s 期望 %-12s 实得 %s" %
                  ("PASS" if ok else "FAIL", qid, q,
                   "陷阱句" if i == 0 else "真支持句", w, got))
    print("-" * 60)
    print("规则对照 %d / %d 通过" % (sum(len(p[3]) for p in PAIRS) - bad,
                                    sum(len(p[3]) for p in PAIRS)))
    return bad


def run():
    bad = 0
    for qid, q, expect in CASES:
        got = judge(q, CORPUS)["verdict"]
        want = WANT[expect]
        ok = got == want
        if not ok:
            bad += 1
        print("%s  %-4s %-26s 期望 %-12s 实得 %s" %
              ("PASS" if ok else "FAIL", qid, q, expect, got))
    print("-" * 60)
    print("%d / %d 通过" % (len(CASES) - bad, len(CASES)))
    bad += check_pairs()
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(run())
