#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：句级证据池的 offset / 行号能回溯到原段落（GPT P0：证据溯源不失真）。

验的是架构铁律「每条证据能回溯到原文 id/source/lines/offset」：
evidence_pool 产出的每句，full_text[offset:offset+len(text)] 必须一字不差等于该句，
且 lines 必须指向它在原段落里的物理行，不是整段行号冒充。

GPT 补的第 3 项：同一句在段落里重复出现多次时，每次都要定位到正确的那一次
（offset 不同、各行号对），不能两次都指向第一次。
"""

from decide import evidence_pool

SECTIONS = [
    {"id": "x1", "source": "m.md", "lines": [10, 14],
     "text": "我的名字是汐，以前叫小臭鱼。\n我住在长沙，后来搬到了别处。\n画画用数位板和触控笔。\n画画用数位板和触控笔。"},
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

    # 重复句：同一句「画画用数位板和触控笔」在段里出现两次，
    # 两次 offset 必须不同、行号分别是 12 和 13、且各自回溯一字不差。
    reps = [it for it in pool if "触控笔" in it["text"]]
    if len(reps) != 2:
        print("FAIL  重复句应该捞出 2 次，实际 %d" % len(reps))
        bad += 1
    else:
        offs = [it["offset"] for it in reps]
        lines = [it["lines"][0] for it in reps]
        all_ok = all(
            it["full_text"][it["offset"]:it["offset"] + len(it["text"])] == it["text"]
            for it in reps
        )
        ok = all_ok and offs[0] != offs[1] and lines == [12, 13]
        flag = "PASS" if ok else "FAIL"
        if not ok:
            bad += 1
        print("%s  重复句 offset=%s line=%s 回溯=%s" % (flag, offs, lines, all_ok))

    print("-" * 60)
    print("%d 项检查，%d 失败" % (len(pool) + 1, bad))
    if not pool:
        print("池子空了——topic_terms 把段筛没了，检查用例语料")
        return 1
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
