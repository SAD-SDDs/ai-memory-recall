#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：三态判定在 8 个既定例子上的表现。跑法： python selftest_decide.py"""

from decide import judge

CORPUS = [
    {"source": "a.md", "title": "2026-03-05 搬家", "lines": [1, 3],
     "text": "今天搬到了新房子，旧房子在三楼，搬了一整天。"},
    {"source": "a.md", "title": "显卡", "lines": [5, 7],
     "text": "我买了 4090 显卡，花了一万五，装在新机器上。"},
    {"source": "a.md", "title": "日本", "lines": [9, 11],
     "text": "我从来没有去过日本，只在电视里看过。"},
    {"source": "a.md", "title": "Python 版本", "lines": [13, 15],
     "text": "我在用 Python 3.11.4 跑脚本，虚拟环境在 D 盘。"},
    {"source": "b.md", "title": "猫", "lines": [1, 3],
     "text": "家里有两只猫，一只叫豆豆，一只叫团团。"},
    {"source": "c.md", "title": "名字", "lines": [1, 2],
     "text": "以前叫阿青，现在改叫阿远了。"},
    {"source": "d.md", "title": "机械臂", "lines": [1, 2],
     "text": "把机械臂改叫爪子了。"},
]

CASES = [
    ("我有没有买 4090", "SUPPORT"),
    ("我买了 3090 吗", "CONFLICT"),
    ("我 2026-03-05 搬家了吗", "SUPPORT"),
    ("我 2026-05-01 搬家了吗", "CONFLICT"),
    ("我去过日本吗", "CONFLICT"),
    ("我用 Python 3.11.4 吗", "SUPPORT"),
    ("我用 Python 3.12 吗", "CONFLICT"),
    ("我养了狗吗", "INSUFFICIENT"),
    ("我叫阿青吗", "CONFLICT"),
    ("我叫阿远吗", "SUPPORT"),
    ("我的机械臂叫机械臂吗", "CONFLICT"),
    ("我的机械臂叫爪子吗", "SUPPORT"),
    # 命名断言门（2026-12-09）：问新名/问属性不能被当成「问旧名」拦
    ("我的机械臂叫什么", "SUPPORT"),
    ("机械臂叫什么名字", "SUPPORT"),
]


def main():
    sections = []
    for i, s in enumerate(CORPUS, 1):
        s = dict(s)
        s["id"] = "t%02d" % i
        sections.append(s)

    bad = 0
    for q, want in CASES:
        got = judge(q, sections)["verdict"]
        ok = "PASS" if got == want else "FAIL"
        if got != want:
            bad += 1
        print("%s  %-24s 期望 %-12s 实得 %s" % (ok, q, want, got))
    print("-" * 46)
    print("%d / %d 通过" % (len(CASES) - bad, len(CASES)))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
