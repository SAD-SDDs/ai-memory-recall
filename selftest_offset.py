#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：句级证据池的 offset / 行号能回溯到原段落（GPT P0：证据溯源不失真）。

验的是架构铁律「每条证据能回溯到原文 id/source/lines/offset」：
evidence_pool 产出的每句，full_text[offset:offset+len(text)] 必须一字不差等于该句，
且 lines 必须指向它在原段落里的物理行，不是整段行号冒充。
"""

from decide import evidence_pool

SECTIONS = [
    {"id": "x1", "source": "m.md", "lines": [10, 13],
     "text": "我的名字是汐，以前叫小臭鱼。\n我住在长沙，后来搬到了别处。\n画画用数位板和触控笔。"},
]


def main():
    pool = evidence_pool("我住哪", SECTIONS, topic_terms=["住", "长沙"], pred_terms=None)
    bad = 0
    for item in pool:
        ft = item["full_text"]
        off = item["offset"]
        sent = item["text"]
        ok_offset = ft[off:off + len(sent)] == sent
        expect_line = 10 + ft[:off].count("\n")
        ok_line = item["lines"][0] == expect_line
        flag = "PASS" if (ok_offset and ok_line) else "FAIL"
        if not (ok_offset and ok_line):
            bad += 1
        print("%s  %-22s offset=%-3d line=%d (期望行 %d) 回溯=%s" % (
            flag, sent[:20], off, item["lines"][0], expect_line, ok_offset))
    print("-" * 60)
    print("%d/%d 通过" % (len(pool) - bad, len(pool)))
    if not pool:
        print("池子空了——topic_terms 把段筛没了，检查用例语料")
        return 1
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
