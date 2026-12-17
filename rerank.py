#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rerank.py —— 便宜的三处检索加权（2026-12-16）

1. 别名实体归一（模块三）：在 ENTITY_DICT 里配置「规范名 → 别名」。
   命中的别名会替换成规范名（只改词集匹配用的副本，不改原文引用）。
   alias_bonus 不再全局加分；只在需要时通过 _mention_ok 加自己的消歧逻辑。
2. 主题/标签命中：source 文件名（去掉「场景-」前缀）与可选 tags 当作主题标签，
   和问句共字时给小权重；标题加权仍在 decide/search 里原有那一条，不重复改。
3. 最近提及：用段的 date（或标题里的日期）相对语料最新日期做一点点衰减，
   最多加 0.03，只用来打破接近的分数，不让时间盖过证据。

这三个开关都可通过 rerank={"alias": False, "metadata": False, "recency": False}
单独关掉做消融。默认全开。
"""

import datetime
import math
import os
import re
from collections import Counter

import calibrate as C

# 实体词典：规范名 → 别名（长词优先匹配）。这是示例配置，按自己的语料替换。
ENTITY_DICT = {
    "助手": ("小助手", "助手"),
    "用户": ("主人", "用户"),
}

DEFAULT_CONFIG = {"alias": True, "metadata": True, "recency": True}

_META_PER_HIT = 0.02
_META_CAP = 0.06
_RECENCY_MAX = 0.03
_RECENCY_HALF_LIFE_DAYS = 90.0
_DATE_RE = re.compile(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})")


def resolve(cfg=None):
    """把不完整的配置补成全量字典；None 表示默认全开。"""
    out = dict(DEFAULT_CONFIG)
    if cfg:
        out.update(cfg)
    return out


def _mention_ok(alias, text, start, end):
    """上下文消歧钩子：默认接受命中，可按语料在此排除复合词/泛称。"""
    return True


def alias_mentions(text):
    """按实体词典抽提及：长词优先、上下文消歧、互不重叠。

    返回 [(start, end, surface, canonical), ...]。
    """
    if not text:
        return []
    pairs = [(alias, canon) for canon, aliases in ENTITY_DICT.items() for alias in aliases]
    pairs.sort(key=lambda x: (-len(x[0]), x[0]))
    taken = [False] * len(text)
    out = []
    for alias, canon in pairs:
        start = 0
        while True:
            i = text.find(alias, start)
            if i < 0:
                break
            j = i + len(alias)
            if not any(taken[i:j]) and _mention_ok(alias, text, i, j):
                taken[i:j] = [True] * (j - i)
                out.append((i, j, alias, canon))
            start = i + 1
    out.sort()
    return out


def extract_entities(text):
    """返回文本里按词典+上下文消歧后的人物实体集合。"""
    return {canon for _, _, _, canon in alias_mentions(text)}


def alias_text(text, cfg=None):
    """把命中的别名片段替换为规范名，只供算向量/词集用，不改原文引用。"""
    if not text:
        return text or ""
    cfg = resolve(cfg)
    if not cfg.get("alias", True):
        return text
    mentions = alias_mentions(text)
    if not mentions:
        return text
    parts = []
    last = 0
    for start, end, _surface, canon in mentions:
        parts.append(text[last:start])
        parts.append(canon)
        last = end
    parts.append(text[last:])
    return "".join(parts)


def alias_groups_in(text):
    """兼容旧接口：返回文本里出现的实体规范名。"""
    return extract_entities(text)


def alias_bonus(text_a, text_b, cfg=None):
    """兼容旧接口：不再做全局 alias 加分，始终返回 0。"""
    return 0.0


def meta_text(section):
    """主题/标签文本：可选 tags + source 文件名去扩展名、去「场景-」前缀。"""
    parts = []
    tags = section.get("tags")
    if isinstance(tags, (list, tuple)):
        parts.extend(str(t) for t in tags if t)
    elif isinstance(tags, str) and tags:
        parts.append(tags)
    src = os.path.basename(str(section.get("source", "") or ""))
    base = os.path.splitext(src)[0]
    if base:
        if base.startswith("场景-"):
            base = base[3:]
        parts.append(base)
    return " ".join(parts)


def section_date(section):
    """从 date 字段或标题里取日期；取不到返回 None。"""
    for raw in (section.get("date"), section.get("title")):
        m = _DATE_RE.search(str(raw or ""))
        if m:
            try:
                return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                continue
    return None


def corpus_anchor(sections):
    ds = [d for d in (section_date(s) for s in sections) if d]
    return max(ds) if ds else None


def recency_bonus(section, anchor, cfg=None):
    cfg = resolve(cfg)
    if not cfg.get("recency", True) or anchor is None:
        return 0.0
    d = section_date(section)
    if d is None:
        return 0.0
    age = max(0, (anchor - d).days)
    return _RECENCY_MAX * (0.5 ** (age / _RECENCY_HALF_LIFE_DAYS))


def metadata_bonus(q_chars, section, content_chars_fn, cfg=None):
    cfg = resolve(cfg)
    if not cfg.get("metadata", True):
        return 0.0
    meta = meta_text(section)
    if not meta:
        return 0.0
    hit = q_chars & content_chars_fn(alias_text(meta, cfg))
    return min(_META_CAP, _META_PER_HIT * len(hit))


def unit_vec(tokens_list):
    c = Counter(tokens_list)
    v = {t: (1 + math.log(f)) for t, f in c.items()}
    n = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {t: x / n for t, x in v.items()}, set(c)
