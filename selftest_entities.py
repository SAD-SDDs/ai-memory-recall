#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：实体合并类型门（三态：compatible / conflict / unknown）。

跑法： python selftest_entities.py
"""

from entities import merge_gate, normalize_type


def check(name, got, want):
    bads = ["%s=%r≠%r" % (k, got.get(k), v) for k, v in want.items() if got.get(k) != v]
    ok = not bads
    print("%s  %-22s %s" % ("PASS" if ok else "FAIL", name, "; ".join(bads) if bads else "ok"))
    return ok


def main():
    bad = 0
    cases = [
        ("同类人物", ("person", "person"), {"decision": "compatible"}),
        # 关键案例：洛拉（人物/昵称）vs LoRA（技术）——名称相似，类型冲突
        ("洛拉 vs LoRA", ("person", "concept"), {"decision": "conflict"}),
        ("未知类型", (None, "tool"), {"decision": "unknown"}),
        ("不认识类型", ("mystery", "tool"), {"decision": "unknown"}),
        ("空串", ("", "person"), {"decision": "unknown"}),
        ("工程归作品", ("project", "work"), {"decision": "compatible"}),
        ("软件插件归工具", ("software", "plugin"), {"decision": "compatible"}),
        ("人物 vs 工具", ("person", "tool"), {"decision": "conflict"}),
        ("工具 vs 技术概念", ("tool", "concept"), {"decision": "compatible"}),
        ("地方 vs 人物", ("place", "person"), {"decision": "conflict"}),
        ("作品 vs 人物", ("work", "person"), {"decision": "conflict"}),
        ("组织 vs 工具", ("org", "tool"), {"decision": "conflict"}),
    ]
    for name, args, want in cases:
        if not check(name, merge_gate(*args), want):
            bad += 1

    # 归一化不认识的类型不猜
    for raw, want in [("Project", "work"), ("MODEL", "tool"), ("", None),
                      ("mystery", None), (None, None)]:
        got = normalize_type(raw)
        ok = got == want
        print("%s  %-22s %r → %r" % ("PASS" if ok else "FAIL", "归一", raw, got))
        if not ok:
            bad += 1

    # 三条铁律写进输出：compatible 的说明里必须带「不等于实体同一」
    r = merge_gate("person", "person")
    ok = "不等于实体同一" in r["reason"]
    print("%s  %-22s %s" % ("PASS" if ok else "FAIL", "兼容≠同一", r["reason"][:40]))
    if not ok:
        bad += 1

    print("-" * 50)
    print("%d 项失败" % bad if bad else "全部通过")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
