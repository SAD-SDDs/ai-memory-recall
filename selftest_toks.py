#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：token 边界。跑法： python selftest_toks.py"""

from calibrate import toks


def main():
    cases = []

    def chk(name, cond):
        cases.append((name, bool(cond)))

    t = toks("欢迎，但是")
    chk("不跨逗号拼「迎但」", "迎但" not in t)
    chk("逗号两侧各自成词", "欢迎" in t and "但是" in t)

    t = toks("欢迎但是")
    chk("连续汉字内部正常二元组", "欢但" in t or "迎但" in t)

    t = toks("欢迎！但是")
    chk("不跨感叹号", "迎但" not in t)

    t = toks("QQ 9.9.33-52230")
    chk("版本号不被拆碎", "9.9.33-52230" in t)
    chk("英文整词保留", "qq" in t)

    t = toks("QQ 机器人")
    chk("英文与中文分别处理", "qq" in t and "机器" in t and "器人" in t)

    t = toks("A/B 测试")
    chk("不跨斜杠拼", "a" in t and "b" in t and "测试" in t)

    t = toks("甲，乙")
    chk("单字段各自保留", t == ["甲", "乙"])

    bad = [n for n, ok in cases if not ok]
    for n, ok in cases:
        print(("PASS  " if ok else "FAIL  ") + n)
    print("-" * 46)
    print("%d / %d 通过" % (len(cases) - len(bad), len(cases)))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
