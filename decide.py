#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
decide.py —— 证据判定层（三态）

检索负责「把候选缩到几段」，这个脚本负责「拿原文核对，然后只给三种结论」：

    支持 (SUPPORT)   原文直接支持问题里的命题
    冲突 (CONFLICT)  原文明确给出相反信息（否定/数值不符）
    不足 (INSUFFICIENT) 找不到足以支持或反驳的原文

设计约束（与 README 的产品原则一致）：
  * 只用 Python 标准库，不联网
  * 结论由本脚本下，不让模型「觉得自己读过原文」就算验证
  * 每条证据都必须是原文子串，引用可回溯到 id / 文件 / 行号
  * 阈值随语料走：默认从邻接表 stats 的 nn_median 推，参数可覆盖

用法：
    python decide.py 邻接表.json "我 2026-03 有没有搬家"
    python decide.py 邻接表.json "..." --json
"""

import argparse
import json
import math
import re
import sys
from collections import Counter

import calibrate as C
import extract_evidence as E

# ---------- 属性抽取（机器可复现，不交给模型） ----------

RE_VERSION = re.compile(r"\d+(?:\.\d+)+")
RE_DATE = re.compile(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})日?")
RE_DATE_MD = re.compile(r"(?<!\d)(\d{1,2})月(\d{1,2})日")
RE_NUM = re.compile(r"(?<![\d.])\d+(?![\d.])")
RE_ASCII = re.compile(r"[A-Za-z][A-Za-z0-9_\-]{1,}")
RE_CNNUM = re.compile(r"[一二三四五六七八九十两]+万?")
# 数字+长度单位：只比「量」不比「序数」（(?<!第) 排除「第 21 页」这种页码/序数）
RE_LEN = re.compile(r"(?<!第)(\d+|[一二三四五六七八九十两]+)\s*(cm|mm|m|千米|公里|米|分米|厘米|毫米)", re.IGNORECASE)
LEN_NORM = {"cm": "厘米", "m": "米", "mm": "毫米", "千米": "公里", "公里": "公里",
            "米": "米", "分米": "分米", "厘米": "厘米", "毫米": "毫米"}

NEG_WORDS = ("没有", "没", "从未", "从来没有", "不曾", "未", "不是", "并非", "不", "别", "无")
# 问句里常见、但不带语义的碎片，避免把「有没有」当成否定证据
QUESTION_NEG = ("有没有", "是不是", "能不能", "要不要", "会不会", "可不可以", "是否")

# 只由这些字组成的二元组不带内容，不参与「内容重叠」判断
FUNC_CHARS = set("的 了 是 在 我 你 他 她 它 们 和 与 及 或 有 没 吗 呢 吧 啊 就 都 也 很 太 这 那 个 什 么 怎 为 哪 多 少 请 问 一 下 可 以 会 能 要 过 去 来 说 被".split())

FIRST_PERSON = ("我", "我们", "咱", "咱们")
# 指称：只有问句真正在问「是不是同一辆/原车」时，原文只说「一辆同型号」才算证据不足。
# 单纯「这辆/那辆」是随手指向（deixis），不构成身份要求，不能据此否掉「持有」这类事实。
IDENTITY_WORDS = ("原车", "同一辆", "同一台", "同一个", "就是原来那", "原来那辆", "卖回", "是不是那")
INDEF_WORDS = ("一辆", "一台", "一位", "一名", "一款", "同型号", "同款")
OTHER_SUBJECT = ("他", "她", "他们", "她们", "别人", "同事", "朋友", "同学")


def attrs(text):
    """抽出机器可比的属性：版本号 / 日期 / 数字 / 英文标识符 / 长度（数字+单位）。"""
    out = {"version": [], "date": [], "num": [], "ascii": [], "cnnum": [], "len": []}
    for m in RE_VERSION.finditer(text):
        out["version"].append(m.group(0))
    for m in RE_DATE.finditer(text):
        out["date"].append("%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in RE_DATE_MD.finditer(text):
        out["date"].append("%02d-%02d" % (int(m.group(1)), int(m.group(2))))
    stripped = RE_VERSION.sub(" ", RE_DATE.sub(" ", text))
    for m in RE_NUM.finditer(stripped):
        out["num"].append(m.group(0))
    for m in RE_ASCII.finditer(text):
        out["ascii"].append(m.group(0).lower())
    for m in RE_CNNUM.finditer(text):
        out["cnnum"].append(m.group(0))
    for m in RE_LEN.finditer(text):
        out["len"].append((m.group(1), LEN_NORM[m.group(2).lower()]))
    return out


def has_negation(text):
    t = text
    for q in QUESTION_NEG:
        t = t.replace(q, " ")
    return any(w in t for w in NEG_WORDS)


def sentences(text):
    parts = re.split(r"(?<=[。！？!?；;\n])", text)
    return [p.strip() for p in parts if p.strip()]


def sentences_with_offsets(text):
    """把 text 切成 [(sent, start, end), ...]，start/end 是句子在 text 里的字符位置。

    与 sentences() 同一套断句（。！？；；\\n），但保留位置——句级证据要拿它回溯到
    原段落里做 verified 校验，不能拿「句子在句子里 offset=0」糊弄。
    """
    out = []
    for m in re.finditer(r"[^。！？!?；;\n]*[。！？!?；;\n]|[^。！？!?；;\n]*$", text):
        s = m.group(0).strip()
        if s:
            out.append((s, m.start(), m.end()))
    return out


def tokens(text):
    return C.toks(text)


def unit_vec(tokens_list):
    c = Counter(tokens_list)
    v = {t: (1 + math.log(f)) for t, f in c.items()}
    n = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {t: x / n for t, x in v.items()}, set(c)


# ---------- 判定 ----------

def value_mismatch(q_attrs, sent):
    """问句里给了具体值，证据句里有同类值但不相等 → 冲突。"""
    a = attrs(sent)
    for kind in ("version", "date", "cnnum"):
        qv = q_attrs[kind]
        if not qv:
            continue
        sv = a[kind]
        if not sv:
            continue
        if not (set(qv) & set(sv)):
            return kind, qv, sv
    # num：数字原样命中才算一致；数字对不上 → 冲突（3090 vs 4090）
    qv = q_attrs["num"]
    if qv:
        sv = a["num"]
        if sv and not (set(qv) & set(sv)):
            return "num", qv, sv
    # 长度：数字相同但单位不同（21 米 vs 21 厘米）→ 值不同
    for qnum, qunit in q_attrs.get("len", []):
        for snum, sunit in a.get("len", []):
            if qnum == snum and qunit != sunit:
                return "长度", [qnum + qunit], [snum + sunit]
    return None


TEMP_SHIFT = ("后来", "之后", "以后")
TEMP_NOW = ("目前", "如今", "眼下", "现阶段")
TEMP_ASK_PAST = ("当时", "那时候", "那时", "当年", "那天", "那时侯")


def temporal_state(sent, temp):
    """证据句的时间态：changed=明确后来变了 / past=只说当时 / current=明确现在 / unknown。"""
    if any(w in sent for w in TEMP_SHIFT):
        return "changed"
    if temp.get("points"):
        return "past"
    if any(w in sent for w in TEMP_NOW):
        return "current"
    return "unknown"


def wants_now(question, q_attrs):
    """问句是否问「现在」状态：无具体日期、无「当时」引导。"""
    if q_attrs.get("date"):
        return False
    if any(w in question for w in TEMP_ASK_PAST):
        return False
    return True


def split_time_shift(sent):
    """按「后来/之后/以后」把句切成 (旧值区, 新值区)。没有切换返回 None。

    「我以前住长沙，后来搬到北京」→ ("我以前住长沙，", "搬到北京")。
    问句问旧值（长沙）是过时状态，问新值（北京）是当前状态——两者不能混成一个
    「时间不符」，否则「后来搬到北京」问「现在住北京吗」会被误判成冲突。
    """
    idx = -1
    for w in TEMP_SHIFT:
        i = sent.find(w)
        if i >= 0 and (idx < 0 or i < idx):
            idx = i
    if idx < 0:
        return None
    return sent[:idx], sent[idx:]


def validity(sent, corr, temp):
    """Zep 双时间模型的轻量落点：这条证据里的事实「从何时起有效、旧值何时失效」。

    Zep/Graphiti 给每条事实边记四个时间戳（t_valid / t_invalid / t_created / t_expired），
    新边和旧边时间重叠且矛盾时，把旧边的 t_invalid 设成新边的 t_valid——不删旧的，
    只标「自此刻起不再成立」。我们抽不到那么多，只抽能被机械确认的三类：

      correction  更正句（以前 X 现在 Y / 改名 / 不是 X 而是 Y）→ 新旧同句，旧值自该句所述时刻失效
      shift       含「后来/之后/以后」→ 旧值自切换点起不再成立
      date        只有具体日期 → valid_from = 该日期，失效时间未说明（不猜）

    抽不到返回 null，不编造时间。是否真的失效，仍由「有没有相反证据」决定，不由本函数。
    """
    dates = (temp or {}).get("dates") or []
    primary = dates[0] if dates else None
    ctype = (corr or {}).get("type")
    if ctype:
        return {
            "valid_from": primary,
            "invalid_at": primary,
            "basis": "correction",
            "note": "更正句自带新旧值；旧值自%s起失效" % (primary or "该句所述时刻"),
        }
    if any(w in sent for w in TEMP_SHIFT):
        return {
            "valid_from": primary,
            "invalid_at": primary,
            "basis": "shift",
            "note": "「后来/之后」切换；旧值自%s起不再成立" % (primary or "该句所述时刻"),
        }
    if primary:
        return {
            "valid_from": primary,
            "invalid_at": None,
            "basis": "date",
            "note": "该句所述时间为 %s，未说明何时失效" % primary,
        }
    return {"valid_from": None, "invalid_at": None, "basis": None, "note": ""}


def content_terms(term_set):
    """去掉只由虚字组成的二元组，剩下的才算「内容重叠」。"""
    out = set()
    for t in term_set:
        if len(t) == 2 and all(ch in FUNC_CHARS for ch in t):
            continue
        # 纯数字 token（21/64/100）是属性值不是内容词：问「杜邦线 21 米」不该跟
        # 「第 21 页」重叠。数字对齐走 value_mismatch / attr_hit，不走内容重叠。
        if t.isdigit():
            continue
        out.add(t)
    return out


def content_chars(text):
    return set(ch for ch in text if "\u4e00" <= ch <= "\u9fff" and ch not in FUNC_CHARS)


def negation_near(sent, terms, window=6):
    """否定词是否紧贴在「与问句重叠的词」旁边。

    句子里随便一个「不」不算反证——必须贴在同一个说法上（「没买」「没去过」）。
    """
    for term in terms:
        if not term:
            continue
        for m in re.finditer(re.escape(term), sent):
            lo = max(0, m.start() - window)
            hi = min(len(sent), m.end() + window)
            piece = sent[lo:hi]
            if any(w in piece for w in NEG_WORDS):
                return True
    return False


def correction_conflict(q_content, q_chars, corr):
    """问句问的是「更正前的旧说法」→ 这是反证，不是支持。

    例：原文「以前叫小臭鱼，现在改叫汐了」，问「我叫小臭鱼吗」——
    问句内容只命中 before（小臭鱼）、不命中 after（汐），说明问的是已被句子自己推翻的旧说法。
    返回 None（不涉及更正 / 问句也命中更正后），否则返回一句人话原因。
    """
    if not corr:
        return None
    before = (corr.get("before") or "").strip("，。；;、 ")
    after = (corr.get("after") or "").strip("，。；;、 的了")
    if not before:
        return None
    # 用二元组（content_terms）而非单字：before/after 常带共享谓语「叫」「住在」，
    # 单字 content_chars 会撞上问句里的同一谓语字（「我叫X」的「叫」），误判 hit_after。
    b_terms = content_terms(tokens(before))
    if not (q_content & b_terms):
        return None
    if after and (q_content & content_terms(tokens(after))):
        return None  # 问句也命中更正后的说法 → 正常支持 after
    return "更正句：原文「%s → %s」，问句问的是更正前的旧说法" % (before, after)


def _judge_single(question, sections, top_n=8, min_sim=0.12, title_bonus=True):
    q_tokens = tokens(question)
    qv, q_terms = unit_vec(q_tokens)
    q_attrs = attrs(question)
    q_neg = has_negation(question)
    # 疑问框架（有没有/是不是…）只是问句语气，不是内容。
    # 剥掉它再算内容词，否则「有没有被…」会跟任何「有没有被…」的句子撞车。
    q_plain = question
    for f in QUESTION_NEG:
        q_plain = q_plain.replace(f, "")
    q_content = content_terms(tokens(q_plain))
    q_chars = content_chars(q_plain)
    q_first_person = any(w in question for w in FIRST_PERSON)
    # 开放式问句（什么/哪/怎么…）不构成「是不是」命题，否定极性对不上不算反证
    is_wh = any(w in question for w in ("什么", "哪", "怎么", "为什么", "多少", "谁", "如何"))

    scored = []
    for s in sections:
        body = s.get("text", "")
        if not body:
            continue
        # 标题里常有时日与主题（"# 2026-03-05 搬家"），向量要把它算进去
        full = (s.get("title", "") + "。\n" + body).strip()
        sv, s_terms = unit_vec(tokens(full))
        base = C.cosine(qv, sv)
        # 标题常常就是主题词（"音色""工具""住哪"），问句短时给它加权
        title_chars = content_chars(s.get("title", ""))
        bonus = min(0.25, 0.05 * len(q_chars & title_chars)) if title_bonus else 0.0
        scored.append((base + bonus, s, body, s_terms))
    scored.sort(key=lambda x: -x[0])
    # 短问句的余弦天然偏低，不能拿「段间最近邻中位数」当检索门槛。
    # 取前 N 段进判定，由证据规则（属性齐 + 内容重叠）决定它们算不算证据。
    cands = scored[: max(1, top_n)]

    best_sim = cands[0][0] if cands else 0.0
    supports, conflicts, notes = [], [], []
    for idx, (sim, s, text, s_terms) in enumerate(cands):
        # 问句带具体值（日期/版本/数字）时，优先选「值对得上」的那一句，
        # 否则同一段里别的句子会把正常事实误判成冲突
        want_attr = any(q_attrs[k] for k in ("version", "date", "num", "cnnum"))
        best = (-1.0, 0, text[:200])
        for sent in sentences(text):
            st, _ = unit_vec(tokens(sent))
            k = C.cosine(qv, st)
            hits = 0
            if want_attr:
                a_here = attrs(s.get("title", "") + "。" + sent)
                hits = sum(
                    1 for kind in ("version", "date", "num")
                    if q_attrs[kind] and (set(q_attrs[kind]) & set(a_here[kind]))
                )
            score = (hits, k)
            if score > (best[1], best[0]):
                best = (k, hits, sent)
        sent = best[2]

        # 证据词只按「被引用的那一句」算，不把标题/同段别的句子混进来。
        # 标题只负责检索排名；它跟问句撞词，不能让一句无关正文变成“证据”。
        sent_terms = tokens(sent)
        shared_content = q_content & content_terms(sent_terms)
        shared_chars = q_chars & content_chars(sent)
        # 日期/版本常写在标题里（"# 2026-03-05 搬家"），核对属性时把标题接上
        a_sent = attrs(s.get("title", "") + "。" + sent)
        # 值是否存在，按「整段」判断：同一段里别处的句子也能证明这个值
        sec_blob = s.get("title", "") + "。" + text
        sec_attrs = attrs(sec_blob)
        mm = value_mismatch(q_attrs, sec_blob)
        attr_hit = any(
            q_attrs[k] and (set(q_attrs[k]) & set(a_sent[k]))
            for k in ("version", "date", "num", "cnnum")
        )
        # 相似度太低时，多数「相反」只是字面巧合；
        # 但「具体值原样命中」或「同类值不同」都是硬信号，不该被相似度门槛挡掉
        if sim < min_sim and not attr_hit and not (mm and shared_content):
            continue
        # 既没有内容重叠、也没有属性命中 → 这段不是证据，不进判决
        if not shared_content and not shared_chars and not attr_hit and not mm:
            continue

        # 指称检查：问「原车/同一辆」，原文只写「一辆同型号」→ 不足，不能判支持
        if any(w in question for w in IDENTITY_WORDS) and not any(w in sent for w in ("原", "这辆", "那辆")) \
                and any(w in sent for w in INDEF_WORDS):
            notes.append({
                "id": s.get("id", ""), "source": s.get("source", ""),
                "lines": s.get("lines", []), "sim": round(sim, 4),
                "quote": sent, "offset": text.find(sent),
                "why": "指称不明确：问句指特定个体，原文只给了「同型号」的另一个个体",
            })
            continue

        reasons = []
        sent_sim = best[0]
        strong = bool(shared_content) and (sent_sim >= 0.12 or attr_hit)
        # 时间态：问句问「现在」，证据句是「当时/后来变了」→ 不能当现在的支持。
        # 关键：时间不符 ≠ 事实冲突。「后来搬到北京」问「现在住北京吗」是支持（新值=现在），
        # 只有问「住长沙吗」（旧值）才是冲突。所以按「后来」切新旧两区分别看。
        temp = E.temporal(sent)
        want_now = wants_now(question, q_attrs)
        if want_now:
            shift = split_time_shift(sent)
            if shift is not None:
                before, after = shift
                hit_before = (shared_content and any(t in before for t in shared_content)) or \
                             (shared_chars and any(c in before for c in shared_chars))
                hit_after = (shared_content and any(t in after for t in shared_content)) or \
                            (shared_chars and any(c in after for c in shared_chars))
                if hit_before and not hit_after:
                    reasons.append("时间不符：问的是「后来」之前的旧状态，原文说后来变了")
                # hit_after（问新值）或两边都沾（mixed）→ 不拦，走正常判定
            elif temporal_state(sent, temp) == "past":
                # 只有「当时/那时候」没有「后来」→ 只说当时没说现在，跳过
                continue
        if q_first_person and shared_content and not want_attr and any(w in sent for w in OTHER_SUBJECT) and not any(w in sent for w in FIRST_PERSON):
            reasons.append("主体不符（问的是我，原文讲的是别人）")
        if negation_near(sent, list(shared_content) + list(shared_chars)) != q_neg and strong and not is_wh and not want_attr:
            reasons.append("否定极性相反（否定词紧贴同一说法）")
        if mm and (shared_content or shared_chars or attr_hit):
            kind, qv_list, sv_list = mm
            reasons.append("值不符（%s）：问句 %s / 原文 %s" % (kind, qv_list, sv_list))
        corr = E.correction(sent)
        cc = correction_conflict(q_content, q_chars, corr)
        if cc:
            reasons.append(cc)

        # 句级证据（evidence_pool 产出）带 full_text：offset 由池子算好，verified 必须在
        # 原段落 full_text 上验，不能拿「句子在句子里 offset=0」糊弄——否则引用对、位置假。
        full_text = s.get("full_text")
        if full_text is not None:
            off = s.get("offset", full_text.find(sent))
            verified = off >= 0 and full_text[off:off + len(sent)] == sent
        else:
            off = text.find(sent)
            # 引用必须能在原文该位置一字不差地找到，否则视为幻觉
            verified = off >= 0 and text[off:off + len(sent)] == sent
        item = {
            "id": s.get("id", ""),
            "source": s.get("source", ""),
            "lines": s.get("lines", []),
            "sim": round(sim, 4),
            "overlap": len(shared_content) + len(shared_chars),
            "quote": sent,
            "offset": off,
            "verified": verified,
            # 证据线索：更正 / 时间条件 / 有效区间（只暴露给上层与调试看，判定走上面的 reasons）
            "correction": corr,
            "temporal": temp,
            "validity": validity(sent, corr, temp),
        }
        # 只有相关度相当的段落才能否决；差得远的只当噪声
        if reasons and (idx <= 1 and sim >= max(min_sim, best_sim * 0.95) or (mm and idx == 0)):
            item["why"] = "；".join(reasons)
            conflicts.append(item)
            continue

        missing = [
            kind for kind in ("version", "date", "num")
            if q_attrs[kind] and not (set(q_attrs[kind]) & set(sec_attrs[kind]))
        ]
        if not missing and (shared_content or shared_chars or not q_content):
            item["why"] = "属性齐、内容重叠（词 %d / 字 %d）" % (len(shared_content), len(shared_chars))
            supports.append(item)

    if conflicts:
        verdict = "CONFLICT"
    elif supports:
        verdict = "SUPPORT"
    else:
        verdict = "INSUFFICIENT"

    seen, uniq_conflicts = set(), []
    for c in conflicts:
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        uniq_conflicts.append(c)

    return {
        "verdict": verdict,
        "question": question,
        "question_attrs": q_attrs,
        "question_negated": q_neg,
        "support": supports[:3],
        "conflict": uniq_conflicts[:3],
        "notes": notes[:3],
        "min_sim": round(min_sim, 3),
        "considered": [
            {"id": s.get("id", ""), "sim": round(sim, 4)}
            for sim, s, _, _ in cands
        ],
    }


# ---------- 命题级：拆 claim、四态聚合 ----------

OPEN_PAT = ("为什么", "为啥", "怎么看", "怎么想", "什么感觉", "意味", "评价", "讲讲", "说说", "描述", "你觉得", "觉得", "认为", "怪谁")
CLAIM_SEP = re.compile(r"[，,；;]|并且|而且|同时|另外")


def is_open_question(q):
    """开放式问句不构成可命题化的陈述，直接标 OUT_OF_SCOPE，不许硬套四态。"""
    if any(w in q for w in OPEN_PAT):
        return True
    return False


def split_claims(q):
    """把一句问话拆成 1..3 条可独立核验的 claim（规则版，拆不动就退回整句）。"""
    parts = [p.strip(" ？?。") for p in CLAIM_SEP.split(q)]
    parts = [p for p in parts if len(p) >= 4]
    return parts if 1 < len(parts) <= 3 else [q.strip(" ？?。")]


def question_core(question, drop=("我的", "我们的", "现在", "目前", "一下", "了吗", "了", "吗", "呢", "的", "？", "?", "，", ",", " ")):
    """去掉虚词后的问句核心串：用来识别「记忆里把问句抄了一遍」的记录。

    为什么不用问句前 N 字：问句是「我的漫画现在做到哪一步了」，
    记忆里写的是「漫画做到哪」——中间差了「现在」，前 8 字对不上。
    """
    q = question
    for d in drop:
        q = q.replace(d, "")
    return q


def echoes_question(sent, question, win=4):
    """句子里是否含着问句的核心串（连续 win 字），是则它不是证据，是对问句的引用。"""
    core = question_core(question)
    if len(core) < win:
        return False
    return any(core[i:i + win] in sent for i in range(len(core) - win + 1))


def evidence_pool(question, sections, topic_terms=None, pred_terms=None, max_lines=400):
    """把「段」拆成「句」，只留可能支撑这句话的句子，作为证据池。

    为什么要有这一层：按段取证据时，一句关键话会被整段里其它内容稀释，
    判定就会「结论对、引文不对」。实测（2026-12-06）：同一个语料，
    段级证据支持 0/4，句级 4/4。

    topic_terms / pred_terms 由调用方给（问句的主语词、谓词词）；
    两者都不给时不筛（全量进池，最多 max_lines 截断）——调用方应传这两个词，
    否则 240 段语料超 400 句时会截断丢句。返回的每一项形状与 sections 一致，
    可直接喂 judge()；额外带 offset/full_text，让判定层能把句子回溯到原段落位置
    做 verified 校验、并算准物理行号。
    """
    def body(s):
        return s.get("text") or s.get("content") or ""

    pool = []
    for s in sections:
        t = body(s)
        if not t:
            continue
        if topic_terms and not any(k in t for k in topic_terms):
            continue
        raw_lines = s.get("lines")
        base_line = raw_lines[0] if isinstance(raw_lines, (list, tuple)) and raw_lines else 1
        for sent, start, _end in sentences_with_offsets(t):
            if len(sent) < 6:
                continue
            # 记忆里如果把问句本身抄了一遍（测试题清单、验收记录），那不是事实，是本子：
            # 2026-12-06 实测「我的漫画现在做到哪一步了」被判 CONFLICT，唯一冲突片段
            # 就是 `通道与设备.md` 里那张「六条问句」的清单。
            if question and echoes_question(sent, question):
                continue
            if pred_terms and not any(p in sent for p in pred_terms):
                continue
            line_no = base_line + t[:start].count("\n")
            pool.append({
                "id": s.get("id"),
                "source": s.get("source") or s.get("file") or "",
                "lines": [line_no, line_no],
                "text": sent,
                # 句级证据的回溯锚点：offset 是句子在原段落里的字符位置，
                # full_text 是原段落完整文本——verified 要在 full_text 上验，不是句子上验
                "offset": start,
                "full_text": t,
            })
            if len(pool) >= max_lines:
                return pool
    return pool


def anchor_of(item):
    """证据条目的持久化锚点：只留能独立定位原文的字段，能存进记忆卡/归档。

    Zep 的 Episode 子图把原始消息和事实边双向索引（事实可回溯到原文 episode，
    episode 也能查回它产生的实体和事实）。这里的锚点是那套索引的单跳版：
    判定结论 → 原文段落 → 行号，随时可复验。
    """
    return {
        "id": item.get("id", ""),
        "source": item.get("source", ""),
        "lines": item.get("lines", []),
        "offset": item.get("offset"),
        "quote": item.get("quote", ""),
    }


def locate(anchor, sections):
    """拿锚点回原语料查：区分「原文里确实没有」和「有、只是召回没捞到」。

    返回 found / verified 两个独立信号：
      found=False    当前语料里找不到这条证据的来源（换了语料，或记忆卡是别处写的）
      verified=False 找到了原段落，但引文不在 offset 处一字不差（引用是编的/被改过）
    只有 found 且 verified 才算「原文在、引用准」。
    """
    aid = anchor.get("id")
    asrc = anchor.get("source")
    for s in sections:
        if aid and s.get("id") != aid:
            continue
        if not aid and asrc and (s.get("source") or s.get("file")) != asrc:
            continue
        t = s.get("text") or s.get("content") or ""
        off = anchor.get("offset")
        q = anchor.get("quote") or ""
        ok = isinstance(off, int) and off >= 0 and bool(q) and t[off:off + len(q)] == q
        slines = s.get("lines") or [1, 1]
        base = slines[0] if isinstance(slines, (list, tuple)) and slines else 1
        ln = base + t[:off].count("\n") if ok else None
        return {
            "found": True,
            "verified": ok,
            "id": s.get("id", ""),
            "source": s.get("source") or s.get("file") or asrc or "",
            "lines": [ln, ln] if ln is not None else slines,
            "text": t,
            "quote": q,
        }
    return {
        "found": False,
        "verified": False,
        "id": "",
        "source": asrc or "",
        "lines": anchor.get("lines", []),
        "text": "",
        "quote": anchor.get("quote", ""),
    }


def judge(question, sections, top_n=8, min_sim=0.12, title_bonus=True):
    if is_open_question(question):
        return {
            "verdict": "OUT_OF_SCOPE",
            "question": question,
            "reason": "开放式问句，不可命题化（这是证据层的覆盖边界，不是判定失败）",
            "claims": [],
            "support": [],
            "conflict": [],
            "considered": [],
        }

    claims = split_claims(question)
    results = [_judge_single(c, sections, top_n, min_sim, title_bonus) for c in claims]

    def gather(key):
        out = []
        for i, r in enumerate(results):
            for it in r.get(key, []):
                it = dict(it)
                it["claim"] = claims[i]
                out.append(it)
        return out

    verdicts = [r["verdict"] for r in results]
    if "CONFLICT" in verdicts:
        verdict = "CONFLICT"
    elif all(v == "SUPPORT" for v in verdicts):
        verdict = "SUPPORT"
    elif "SUPPORT" in verdicts and "INSUFFICIENT" in verdicts:
        verdict = "PARTIAL"
    else:
        verdict = "INSUFFICIENT"

    return {
        "verdict": verdict,
        "question": question,
        "claims": claims,
        "claim_verdicts": verdicts,
        "support": gather("support"),
        "conflict": gather("conflict"),
        "notes": gather("notes"),
        "considered": results[0].get("considered", []) if results else [],
        "min_sim": round(min_sim, 3),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adj", help="calibrate.py 生成的 邻接表.json")
    ap.add_argument("question", help="要核对的问题")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    ap.add_argument("--candidates", type=int, default=8, help="进判定的候选段数（默认 8）")
    ap.add_argument("--min-sim", type=float, default=0.12,
                    help="低于它只算字面巧合，不参与判定（默认 0.12）")
    a = ap.parse_args()

    with open(a.adj, encoding="utf-8") as fh:
        data = json.load(fh)
    sections = data.get("sections", [])
    if not sections:
        print("邻接表里没有 sections（是不是用了 --omit-text？）")
        return 1
    if not any("text" in s for s in sections):
        print("邻接表没有存原文，无法核对证据；重跑 calibrate.py（去掉 --omit-text）")
        return 1

    out = judge(a.question, sections, max(1, a.candidates), a.min_sim)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    label = {"SUPPORT": "支持", "PARTIAL": "部分支持", "CONFLICT": "冲突", "INSUFFICIENT": "不足", "OUT_OF_SCOPE": "超出覆盖范围"}[out["verdict"]]
    print("=" * 50)
    print("问题    %s" % out["question"])
    print("结论    %s" % label)
    print("相似度下限 %.3f" % a.min_sim)
    shown = out["conflict"] or out["support"]
    for it in shown:
        print("-" * 50)
        print("证据    %s  %s:%s  相似度 %.3f" % (it["id"], it["source"], it["lines"], it["sim"]))
        print("原文    %s" % it["quote"])
        print("理由    %s" % it["why"])
    if out["verdict"] == "INSUFFICIENT":
        print("-" * 50)
        print("最接近的几段都不足以支持或反驳，按规则回答「没有记录」。")
        for c in out["considered"][:3]:
            print("  候选 %s 相似度 %.3f" % (c["id"], c["sim"]))
    print("=" * 50)
    return 0


if __name__ == "__main__":
    sys.exit(main())
