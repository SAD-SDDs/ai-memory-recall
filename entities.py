#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""entities.py —— 实体合并的类型门。

借两个教训（理念，不抄代码）：
  · Mem0 PR #5497：实体抽取漏掉 entity_type 时，同名不同类会被错误合并
    （例如把「洛拉」和「LoRA」当成一个东西），所以合并前先过类型门。
  · Graphiti / Zep 的 entity resolution：实体解析要拿名字、摘要、类型一起判，
    类型冲突是硬拒绝，类型缺失是「不自动合并」而不是「默认合并」。

类型门只回答一件事：**这两条实体的类型允许不允许合并**。三态：
    compatible  类型明确且兼容 → 允许进入下一步（名字相似度、来源）
    conflict    类型明确且冲突 → 拒绝合并
    unknown     任一方类型缺失/不认识 → 不自动合并，保留为独立实体

三条铁律：
  1. 类型兼容是合并的必要条件，不是充分条件。
     两个实体都是人物 ≠ 同一个人；都是工具 ≠ 同一件工具。
     名字相似度、来源、人工确认，缺一不可。
  2. 「实体合并」和「实体关联」是两件事。
     人物可以使用工具、项目可以是人物创作的——类型不同不妨碍**关联**，
     只妨碍**合并成一个实体**。
  3. 不认识的类型按未知处理，不猜、不降级成默认类型。
"""

# 语料里真实出现过的类型（200 条标注的「对象」列 + 记忆卡 entities）。
TYPES = ("person", "place", "tool", "concept", "work", "org")

# 同义归一：项目归作品，软件/模型/插件归工具，游戏/视频/画作归作品。
# 归一后仍保持 unknown 的原样，不硬塞进任何一族。
_NORMALIZE = {
    "project": "work",
    "software": "tool",
    "model": "tool",
    "plugin": "tool",
    "game": "work",
    "video": "work",
    "art": "work",
    "picture": "work",
    "persona": "person",
}

# 兼容表（对称）：只有明确同类/同族才允许进入下一步。
# tool 与 concept 互认——同一个技术既可被标成「工具」也可被标成「技术概念」，
# 但这只说明「可以继续判」，不说明「就是同一个」。
_COMPAT = {
    "person": {"person"},
    "place": {"place"},
    "tool": {"tool", "concept"},
    "concept": {"concept", "tool"},
    "work": {"work"},
    "org": {"org"},
}


def normalize_type(t):
    """把类型名归一到 TYPES；空值、未知字符串一律返回 None（= 未知）。"""
    if not t:
        return None
    t = str(t).strip().lower()
    t = _NORMALIZE.get(t, t)
    return t if t in TYPES else None


def merge_gate(type_a, type_b):
    """判断两条实体的类型是否允许合并。返回 {decision, normalized, reason}。

    decision ∈ compatible / conflict / unknown。
    注意：compatible 只是「可以进入下一步」，不是「可以合并」。
    """
    a = normalize_type(type_a)
    b = normalize_type(type_b)
    if a is None or b is None:
        return {
            "decision": "unknown",
            "normalized": [a, b],
            "reason": "类型缺失或无法识别（%r / %r），不自动合并，保留独立实体"
                      % (type_a, type_b),
        }
    if b in _COMPAT.get(a, set()):
        return {
            "decision": "compatible",
            "normalized": [a, b],
            "reason": "类型兼容（%s / %s），可进入名字与来源的下一步；类型相同不等于实体同一"
                      % (a, b),
        }
    return {
        "decision": "conflict",
        "normalized": [a, b],
        "reason": "类型冲突（%s / %s），拒绝合并；如确有联系，应记为实体的「关联」而非并成一个"
                  % (a, b),
    }
