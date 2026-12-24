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
import hashlib
import json
import math
import re
import sys
from collections import Counter

import calibrate as C
import extract_evidence as E
import rerank as R
import semantic as SEM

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

NEG_WORDS = ("没有", "没", "从未", "从来没有", "不曾", "未", "不是", "并非", "不", "别", "无",
             "作废", "取消", "放弃", "作罢")
# 问句里常见、但不带语义的碎片，避免把「有没有」当成否定证据
QUESTION_NEG = ("有没有", "是不是", "能不能", "要不要", "会不会", "可不可以", "是否")

# 只由这些字组成的二元组不带内容，不参与「内容重叠」判断
FUNC_CHARS = set("的 了 是 在 我 你 他 她 它 们 和 与 及 或 有 没 吗 呢 吧 啊 就 都 也 很 太 这 那 个 什 么 怎 为 哪 多 少 请 问 一 下 可 以 会 能 要 过 去 来 说 被".split())

# 数量词不是内容词：问「养了一只猫」不该跟「做一只手」重叠，
# 问「只有三格」不该跟「只有三条条幅」重叠。数字+量词的二元组一律不算。
NUM_CHARS = set("一二三四五六七八九十百千万亿两零")
QUANT_CHARS = set("只个条格页张本片部台辆把份次场米克斤升秒分天年月日岁位层间套双件批期届")
# 程度/范围副词：修饰语气，不构成可核对的内容
DEGREE_TERMS = ("只有", "只是", "就是", "还是", "也是", "都是", "才是")

FIRST_PERSON = ("我", "我们", "咱", "咱们")
# 指称：只有问句真正在问「是不是同一辆/原车」时，原文只说「一辆同型号」才算证据不足。
# 单纯「这辆/那辆」是随手指向（deixis），不构成身份要求，不能据此否掉「持有」这类事实。
IDENTITY_WORDS = ("原车", "同一辆", "同一台", "同一个", "就是原来那", "原来那辆", "卖回", "是不是那")
INDEF_WORDS = ("一辆", "一台", "一位", "一名", "一款", "同型号", "同款")
# 注意：某些人的记忆里「他」可能特指某个对象，不能一律当成「别人」；别人用明确第三人称复数/他者词。
OTHER_SUBJECT = ("她", "他们", "她们", "别人", "同事", "朋友", "同学")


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


# 「不」的假否定搭配：不错=好、不一会儿=很快…这些「不」不构成否定
FALSY_NEG = ("不错", "不赖", "不一会儿", "不巧", "不单", "不只", "不光", "不仅", "不止",
             "不妨", "不好意思", "了不起", "来不及", "怪不得")
_RE_NEG = re.compile("|".join(sorted((re.escape(w) for w in NEG_WORDS), key=len, reverse=True)))


def neg_parity(text):
    """窗口里有几处否定：奇数次=被否定，偶数次=双重否定（等于没否定）。

    「那个方案不是不行」= 可行。只数「有没有否定词」会把双重否定读成否定，
    再把问句的「不行」当成同向支持——方向反了。
    """
    t = text
    for q in QUESTION_NEG:
        t = t.replace(q, " ")
    for f in FALSY_NEG:
        # 等长占位，避免「不错」里的「不」被算成否定；保持位置不变
        t = t.replace(f, "\u3000" * len(f))
    return len(_RE_NEG.findall(t)) % 2 == 1


_SENT_BRACKETS = {"《": "》", "「": "」", "『": "』", "（": "）", "(": ")",
                  "【": "】", "“": "”"}


def _sentence_spans(text):
    """按句末标点切句；书名号/引号/括号里的 ！？； 不切。

    返回 [(sent, start, end), ...]，start/end 是 sent 在 text 里的真实位置。
    """
    out = []
    stack = []
    start = 0

    def emit(a, b):
        seg = text[a:b]
        s = seg.strip()
        if not s:
            return
        lead = len(seg) - len(seg.lstrip())
        out.append((s, a + lead, a + lead + len(s)))

    for i, ch in enumerate(text):
        if ch in _SENT_BRACKETS:
            stack.append(_SENT_BRACKETS[ch])
        elif stack and ch == stack[-1]:
            stack.pop()
        if ch in "。！？!?；;\n" and not stack:
            emit(start, i + 1)
            start = i + 1
    if start < len(text):
        emit(start, len(text))
    return out


def sentences(text):
    return [s for s, _, _ in _sentence_spans(text)]


def sentences_with_offsets(text):
    """把 text 切成 [(sent, start, end), ...]，start/end 是句子在 text 里的字符位置。

    与 sentences() 同一套断句（。！？；；\\n），但保留位置——句级证据要拿它回溯到
    原段落里做 verified 校验，不能拿「句子在句子里 offset=0」糊弄。
    """
    return _sentence_spans(text)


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

    「我以前住江城，后来搬到京城」→ ("我以前住江城，", "搬到京城")。
    问句问旧值（江城）是过时状态，问新值（京城）是当前状态——两者不能混成一个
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


def _date_of(temp):
    """取句内日期的第一条，并标明来源与精度。抽不到返回 (None, None, None)。

    日期只来自句内文本；「消息发送时间」我们没有单独存，所以不冒充事实发生日期。
    """
    dates = (temp or {}).get("dates") or []
    if not dates:
        return None, None, None
    d = dates[0]
    precision = "day" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) else "month_day"
    return d, "sentence_text", precision


def validity(sent, corr, temp):
    """Zep 双时间模型的轻量落点：按「值」记录时间线，而不是给一句话盖一个时间戳。

    Zep/Graphiti 给每条事实边记 t_valid / t_invalid（现实有效区间）和 t_created /
    t_expired（系统事务区间）。这里只借「旧值失效、新值生效」这一个结构，输出三条记录：

        old   旧值：valid_from（何时起成立，抽不到为 null），invalid_at（何时失效）
        new   新值：valid_from，invalid_at（新值何时失效，通常 null）
        event 事件：date + date_source + precision + basis，说明时间从哪来、有多准

    为什么要拆开：只给一对 valid_from/invalid_at 时，「更正日」会被同时塞进旧值的结束
    和新值的开始，读起来像「有效区间为空」。拆成三条后，同一天的关系是清楚的——
    旧值止于该日、新值始于该日，不是同一条记录的首尾相等。

    basis ∈ correction / shift / date / None。日期只来自句内文本（sentence_text），
    我们分不清「消息发送时间」和「事实发生时间」，所以不编。抽不到就 null；
    事实是否真的失效，仍由证据对质决定，不由本函数。
    """
    date, date_source, precision = _date_of(temp)
    ctype = (corr or {}).get("type")
    if ctype:
        old_v = (corr.get("before") or "").strip() or None
        new_v = (corr.get("after") or "").strip() or None
        return {
            "old": {"value": old_v, "valid_from": None, "invalid_at": date},
            "new": {"value": new_v, "valid_from": date, "invalid_at": None},
            "event": {
                "date": date,
                "date_source": date_source,
                "precision": precision,
                "basis": "correction",
                "note": "更正关系确定；旧值止于该日、新值始于该日"
                        if date else "更正关系确定；句内无日期，具体生效日未知",
            },
        }
    shift = split_time_shift(sent)
    if shift is not None:
        before, after = shift
        old_v = before.strip("，。；;、 ") or None
        new_v = after.strip("，。；;、 ") or None
        return {
            "old": {"value": old_v, "valid_from": None, "invalid_at": date},
            "new": {"value": new_v, "valid_from": date, "invalid_at": None},
            "event": {
                "date": date,
                "date_source": date_source,
                "precision": precision,
                "basis": "shift",
                "note": "「后来/之后」切换；旧值止于该日、新值始于该日"
                        if date else "「后来/之后」切换；句内无日期，具体切换日未知",
            },
        }
    if date:
        return {
            "old": None,
            "new": {"value": None, "valid_from": date, "invalid_at": None},
            "event": {
                "date": date,
                "date_source": date_source,
                "precision": precision,
                "basis": "date",
                "note": "该句所述时间为该日，是否仍有效未说明",
            },
        }
    return {
        "old": None,
        "new": {"value": None, "valid_from": None, "invalid_at": None},
        "event": {"date": None, "date_source": None, "precision": None,
                  "basis": None, "note": ""},
    }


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
        # 虚词+数字（有三/了两）是跨词切分，不算内容；数量词「一只/三格」保留在
        # 词集里（正确证据可能是「三格定稿」），但判定支持时只认实质词，见 substantive_terms
        if len(t) == 2:
            if (t[0] in FUNC_CHARS and t[1] in NUM_CHARS) or (t[0] in NUM_CHARS and t[1] in FUNC_CHARS):
                continue
        if t in DEGREE_TERMS:
            continue
        out.add(t)
    return out


def substantive_terms(term_set):
    """共享词里的实质内容：数量词（一只/三格）与程度词（只有）不能单独当支持。"""
    return {t for t in term_set
            if not (len(t) == 2 and t[0] in NUM_CHARS and t[1] in QUANT_CHARS)
            and t not in DEGREE_TERMS}


def content_chars(text):
    return set(ch for ch in text if "\u4e00" <= ch <= "\u9fff" and ch not in FUNC_CHARS)


def _title_only(sent, piece):
    """piece 只出现在《书名》里、正文别处没再出现 → 它只是书名的一部分，不是正文内容。

    问「我的漫画只有三格」撞上《理解漫画》的 PDF 记录：那是书名，不是「我的漫画」。
    """
    hit = False
    for m in re.finditer(r"《[^》]{0,40}》", sent):
        if piece in m.group(0):
            hit = True
            outside = sent[:m.start()] + sent[m.end():]
            if piece in outside:
                return False
    return hit


def negation_near(sent, terms, window=6):
    """否定词是否紧贴在「与问句重叠的词」旁边，且该说法的极性被反转。

    句子里随便一个「不」不算反证——必须贴在同一个说法上（「没买」「没去过」）。
    双重否定按偶数次算：「不是不行」= 可行，不能被当成「不行」。
    """
    for term in terms:
        if not term:
            continue
        for m in re.finditer(re.escape(term), sent):
            lo = max(0, m.start() - window)
            hi = min(len(sent), m.end() + window)
            if neg_parity(sent[lo:hi]):
                return True
    return False


# 未来意向：打算/准备/计划…是「还没发生」，不能当成已经发生的事实
FUTURE_WORDS = ("打算", "准备", "计划", "将要", "未来", "考虑", "想要", "想过")


def future_intent_near(sent, terms, window=10):
    """未来意向词是否贴着同一说法。命中说明这句只讲打算，事实没发生。"""
    for w in FUTURE_WORDS:
        i = sent.find(w)
        while i >= 0:
            piece = sent[max(0, i - window): i + len(w) + window]
            if any(t and t in piece for t in terms):
                return True
            i = sent.find(w, i + 1)
    return False


def attr_values_in(q_attrs, sent):
    """问句里给了、并且在这句里原样出现的属性值（数字/版本/日期/英文标识）。"""
    out = []
    low = sent.lower()
    for kind in ("num", "version", "date", "cnnum", "ascii"):
        for v in q_attrs.get(kind, []):
            if v and v.lower() in low:
                out.append(v)
    return out


NAMING_TERMS = ("叫", "叫做", "称呼", "名字", "名叫", "被称为", "称作")
QUESTION_INDICATORS = ("什么", "啥", "哪", "谁", "怎么", "多少", "几")

def _naming_asserts(question, before):
    """问句是否在断言「名字 = before」。

    「叫机械臂吗」「名叫机械臂」→ 断言；「叫什么」「什么名字」→ 问名字本身，不算。
    只认命名动词后紧跟（8 字内）before 的内容词。
    """
    if not question:
        return False
    if any(w in question for w in ("什么", "啥", "哪", "谁", "怎么", "多少")):
        return False
    b_terms = content_terms(tokens(before))
    if not b_terms:
        return False
    for verb in ("叫做", "名叫", "被称为", "称作", "称呼", "叫", "名字"):
        idx = 0
        while True:
            i = question.find(verb, idx)
            if i < 0:
                break
            tail = question[i + len(verb): i + len(verb) + 8]
            if any(t in tail for t in b_terms):
                return True
            idx = i + 1
    return False


def correction_conflict(q_content, q_chars, corr, question=""):
    """问句问的是「更正前的旧说法」→ 这是反证，不是支持。

    例：原文「以前叫阿青，现在改叫阿远了」，问「我叫阿青吗」——
    问句内容只命中 before（阿青）、不命中 after（阿远），说明问的是已被句子自己推翻的旧说法。
    返回 None（不涉及更正 / 问句也命中更正后 / 问句没在断言 before 是名字），否则返回一句人话原因。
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
    # 命名断言门：问「机械臂是什么颜色」「机械臂叫什么」不是问旧名，不能拦。
    if not _naming_asserts(question, before):
        return None
    return "更正句：原文「%s → %s」，问句问的是更正前的旧说法" % (before, after)



MOVE_PAT = re.compile(r"从([^，。；;]{1,8}?)搬(?:到|去)")


def move_away_conflict(question, sent, shared_content, shared_chars):
    """「从江城搬到京城」问「现在住江城吗」：X 是搬走的旧地址，不是现在的住处。"""
    m = MOVE_PAT.search(sent)
    if not m:
        return None
    origin = m.group(1)
    o_terms = content_terms(tokens(origin))
    o_chars = content_chars(origin)
    if (shared_content & o_terms) or (shared_chars & o_chars):
        return "时间不符：问的是搬走前的旧地址，原文说已从「%s」搬到别处" % origin
    return None


DEVICE_TERMS = ("台式机", "笔记本", "一体机", "平板", "手机", "数位板", "ipad", "主机",
                "显示器", "服务器", "掌机")


def attribution_conflict(question, sent, q_attrs):
    """「4090 是台式机吗」撞上「台式机配 4080，4090 装在笔记本上」：值绑错了对象。

    只查「X 是 Y 吗」且 Y 是设备类别的问句：在句子里找到 X 所在的子句，
    若该子句把 X 绑在另一个设备 Z 上，而 Y 出现在别处，就是交叉错位。
    """
    q = question.strip(" ？?。！!")
    if not q.endswith("吗"):
        return None
    core = q[:-1]
    if "是" not in core:
        return None
    left, right = core.rsplit("是", 1)
    right_low = right.lower()
    dev = [d for d in DEVICE_TERMS if d in right_low]
    if not dev:
        return None
    vals = [v for kind in ("num", "ascii", "version") for v in q_attrs.get(kind, [])]
    left_terms = content_terms(tokens(left)) | content_chars(left)
    for clause in re.split(r"[，,；;。]", sent):
        cl = clause.lower()
        if vals:
            hit_left = any(v.lower() in cl for v in vals)
        else:
            hit_left = any(t in clause for t in left_terms)
        if not hit_left:
            continue
        other = [d for d in DEVICE_TERMS if d in cl and d not in dev]
        if other and dev[0] in sent.lower():
            return "属性错位：原文把这个值绑在「%s」上，不是「%s」" % (other[0], dev[0])
    return None


_RE_ON_LOC = re.compile(r"在\s*([A-Za-z0-9][A-Za-z0-9 ]{0,15}?)\s*上")

PRED_HEADS = ("拿过", "得过", "获得", "买过", "换了", "换过", "去过", "住在", "住",
              "用", "买", "拿", "吃", "说", "画", "做", "叫", "是", "有", "换",
              "上色", "连载", "获奖", "投稿")


def subject_predicate(question):
    """把「我的 X + 谓语」拆成 (主语, 谓语)；拆不动返回 None。

    只对含「我的」的问句生效，避免影响普通问句。
    """
    if "我的" not in question:
        return None
    q = question.strip(" ？?。！!")
    for f in QUESTION_NEG:
        q = q.replace(f, "")
    i = q.find("我的")
    body = q[i + 2:]
    if not body:
        return None
    best = None
    for v in PRED_HEADS:
        j = body.rfind(v)
        if j < 0:
            continue
        # 取最靠后的谓语动词（主语是最长的那个名词短语）；
        # 同位置时取更长匹配——「漫画拿过奖」的「拿过」胜过「画」被当成动词。
        if best is None or (j, len(v)) > (best[0], len(best[1])):
            best = (j, v)
    if best is None:
        return None
    subj, pred = body[:best[0]].strip(" 的"), body[best[0]:]
    if not subj or not pred:
        return None
    return subj, pred


def support_shape_ok(question, sent, q_attrs):
    """支持的形状：问句的主语与谓语都得落在这句里。

    「我的漫画拿过奖吗」只撞上「漫画」（主语）不算支持——谓语「拿过奖」没出现，
    说明这条事实没被记录；「我的笔刷是在 iPad 上买的吗」只撞上「买」同理。
    """
    sp = subject_predicate(question)
    if not sp:
        return True
    subj, pred = sp
    s_side = content_chars(subj) | content_terms(tokens(subj))
    p_side = content_chars(pred) | content_terms(tokens(pred))
    sent_side = content_chars(sent) | content_terms(tokens(sent))
    vals = attr_values_in(q_attrs, sent)
    subj_ok = bool(s_side & sent_side) or bool(vals)
    pred_ok = bool(p_side & sent_side) or bool(vals)
    # 「在 iPad 上买的」这类地点关系：值、方位词、动词要贴着出现，才算同一句里
    # 把两者连起来；「笔刷和 iPad 都是上个月买的」只并列了主题词，关系是缺的。
    loc = _RE_ON_LOC.search(question)
    if loc:
        m = re.search(re.escape(loc.group(1)) + r".{0,2}上", sent, re.I)
        if not m:
            return False
        tail = sent[m.end():m.end() + 4]
        if p_side and not any(t in tail for t in p_side):
            return False
    return subj_ok and pred_ok


OWNERSHIP_MARK = ("名下", "登记在", "产权", "过户", "贷款", "按揭", "首付", "他出的钱",
                  "她出的钱", "借钱买的", "挂在他", "挂在她")
POSSESS_MARK = ("钥匙在我这", "我天天开", "我每天开", "我在开", "我开着", "我天天用",
                "我在用", "我拿着", "我保管", "停在我", "放我这", "归我用")


def ownership_split(question, sections):
    """「那辆车是我的吗」：持有被支持、所有权不支持 → PARTIAL。

    不拆命题就会整条判成支持（钥匙在我这）或整条判成冲突（登记在我哥名下）。
    只看问句是否在问「归我所有」，证据里分别找持有线索与所有权线索。
    """
    if not re.search(r"(?:是|归|属于)(?:我|我的)的?(?:吗|吧)", question):
        return None
    sup, con = [], []
    for s in sections:
        t = s.get("text") or s.get("content") or ""
        for sent in sentences(t):
            clauses = [c for c in re.split(r"[，,；;、]|但", sent) if c.strip()]
            for c in clauses:
                if any(w in c for w in OWNERSHIP_MARK):
                    con.append(_own_item(s, t, sent, c, "所有权不在「我」名下：%s" % c))
                elif any(w in c for w in POSSESS_MARK):
                    sup.append(_own_item(s, t, sent, c, "持有被支持：%s" % c))
    if not sup and not con:
        return None
    if sup and con:
        verdict = "PARTIAL"
    elif sup:
        verdict = "SUPPORT"
    else:
        verdict = "CONFLICT"
    return {"verdict": verdict, "support": sup[:3], "conflict": con[:3]}


def _own_item(sec, full_text, sent, clause, why):
    off = full_text.find(sent)
    return {
        "id": sec.get("id", ""),
        "source": sec.get("source", ""),
        "lines": sec.get("lines", []),
        "sim": 1.0,
        "overlap": len(clause),
        "quote": sent,
        "offset": off,
        "verified": off >= 0 and full_text[off:off + len(sent)] == sent,
        "why": why,
    }


# ---------- 证据判定层（模块二）：答案类型 / 完成态 / 主语归属 / 数字 / 书名作者 ----------

GRADE_RE = re.compile(r"(?:大|高|初|研)[一二三四]")
COLOR_CHARS = set("红橙黄绿青蓝紫黑白灰粉棕褐金银彩")
RE_TIME_SLOT = re.compile(
    r"(20\d{2}[-/.年]\d{1,2}|\d{1,2}[-/月]\d{1,2}日?|\d{1,2}[:：]\d{2}|"
    r"上午|下午|中午|晚上|凌晨|早上|今天|昨天|明天|周[一二三四五六日天]|星期|"
    r"每?[一二三四五六七八九十百\d]+\s*(?:分钟|小时|秒|天|周|个月|年)|"
    r"(?:[0-9]+|[一二三四五六七八九十两]+)\s*点(?:半|\s*\d{1,2}分)?|截止|之前|以前)")
RE_CLOCK_SLOT = re.compile(r"(?:[0-9]+|[一二三四五六七八九十两]+)\s*点(?:半|\s*\d{1,2}分)?")
RE_SCORE_SLOT = re.compile(r"(?:成绩|分数|得分|[0-9一二三四五六七八九十百]+\s*分)")
COMPLETION_Q = ("画完", "做完", "弄完", "完成", "做好", "搞定")
COMPLETION_DONE = ("画完", "做完", "弄完", "完成", "做好", "搞定", "定稿", "已画", "已做")
COMPLETION_NOT = ("待画", "待做", "待定", "待补", "待写", "待办", "待完成", "还没",
                  "尚未", "未完成", "未画", "未做", "没画完", "没做完", "没写完")
GENERIC_YESNO_WORDS = ("喜欢", "想要", "已经", "现在", "还是", "一共", "总共", "花了",
                       "花费", "真的", "可以", "是否")
BOOK_Q_RE = re.compile(r"《([^》]{1,40})》[^《》]{0,20}?(?:作者|写的)是\s*([^\s，。？?！!]+)")
AFTER_BOOK_RE = re.compile(r"《([^》]{1,40})》\s*([^\s，。；;、—\-–（）()]{2,24})")

# 模块五 B1：只做硬过滤与冲突集合（不调权重、不改阈值）
RE_YESNO_CLAIM = re.compile(r"吗|吧|是不是|是否|有没有|对不对|对吧|对吗")
RE_GRADE_ASK = re.compile(r"(?:大|高|初|研)几|几年级")
RE_SCHOOL_ASK = re.compile(
    r"(?:哪所|哪间|哪个|什么)(?:学校|大学|中学|小学)|"
    r"(?:读的|上的)(?:哪所|哪间)?(?:学校|大学|中学|小学)")
RE_SCHOOL_SLOT = re.compile(r"大学|学院|中学|小学|学校|校区")
RE_VOICE_ASK = re.compile(r"(?:什么|啥|哪个)音色|音色(?:是什么|是啥|用)")
RE_VOICE_SLOT = re.compile(r"(?:音色|声音|嗓音)\s*(?:是|用|为|叫|[:：])")
RE_ID_ASK = re.compile(r"(?:QQ号|qq号|微信号|手机号|电话号码|电话号)")
RE_ID_NUM = re.compile(r"\d{5,}")
RE_QTY_ASK = re.compile(r"多少|几岁|多大|多高|多长|多久|多重|几个|几位|几次")
RE_QTY_SLOT = re.compile(
    r"\d{1,2}:\d{2}|\d+(?:\.\d+)?\s*(?:岁|厘米|公分|米|公里|斤|公斤|克|分钟|小时|天|年|个月|周|"
    r"次|个|位|层|楼|度|分|秒|元|块|金|遍|只|条|张|本|页|件|人|点|级)|\d+\.\d+|"
    r"[一二三四五六七八九十百千万亿两]+(?:岁|厘米|公分|米|公里|斤|公斤|克|分钟|小时|天|年|"
    r"个月|周|次|个|位|层|楼|度|分|秒|元|块|金|遍|只|条|张|本|页|件|人|点|级)|"
    r"[一二三四五六七八九十两][零一二三四五六七八九十百千万亿两]+")
RE_DURATION_UNIT = re.compile(
    r"(\d+(?:\.\d+)?|[一二三四五六七八九十百千万两]+)\s*(分钟|个小时|小时|秒钟|秒)")
RE_TIMECODE = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)")
RE_AMOUNT = re.compile(
    r"(\d[\d,]*(?:\.\d+)?|[一二三四五六七八九十百千万亿两]+)\s*(块钱|块|元|金|美元|刀)")
TIME_OF_DAY_GROUPS = (
    ("凌晨",),
    ("早上", "上午"),
    ("中午",),
    ("下午",),
    ("晚上", "夜里", "深夜"),
)
CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def is_claim_question(question):
    return bool(RE_YESNO_CLAIM.search(question or ""))


def _parse_num_str(s):
    s = (s or "").replace(",", "").replace("，", "").strip()
    if not s:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return float(s)
    total = section = number = 0
    for ch in s:
        if ch in CN_DIGITS:
            number = CN_DIGITS[ch]
        elif ch == "十":
            section += (number or 1) * 10
            number = 0
        elif ch == "百":
            section += (number or 1) * 100
            number = 0
        elif ch == "千":
            section += (number or 1) * 1000
            number = 0
        elif ch == "万":
            total += (section + number) * 10000
            section = number = 0
        else:
            return None
    return float(total + section + number)


def _time_of_day_groups(text):
    return {i for i, group in enumerate(TIME_OF_DAY_GROUPS)
            if any(w in (text or "") for w in group)}


def _durations(text):
    out = []
    for m in RE_DURATION_UNIT.finditer(text or ""):
        val = _parse_num_str(m.group(1))
        if val is None:
            continue
        unit = m.group(2)
        sec = val * (60 if unit == "分钟" else 3600 if unit in ("小时", "个小时") else 1)
        out.append(sec)
    for m in RE_TIMECODE.finditer(text or ""):
        out.append(int(m.group(1)) * 60 + int(m.group(2)))
    return out


def _amounts(text):
    out = []
    for m in RE_AMOUNT.finditer(text or ""):
        val = _parse_num_str(m.group(1))
        if val is None:
            continue
        unit = m.group(2)
        kind = "元" if unit in ("块钱", "块", "元") else "美元" if unit in ("美元", "刀") else unit
        out.append((kind, val))
    return out


def claim_value_state(question, sent):
    """封闭断言问句（吗/吧/对吗…）的硬值过滤。

    返回 (conflict_reason, missing_slot)。只有是非/断言问句才检查；
    开放式问句不受影响（避免把问句里的序号/数字当断言）。
    """
    if not is_claim_question(question):
        return None, False
    conflict, missing = None, False
    qg = _time_of_day_groups(question)
    if qg:
        sg = _time_of_day_groups(sent)
        if sg and not (qg & sg):
            conflict = "时段不符：问句时段 %s / 原文 %s" % (sorted(qg), sorted(sg))
        elif not sg:
            missing = True
    qd = _durations(question)
    if qd:
        sd = _durations(sent)
        if sd:
            if not any(abs(x - y) < 1e-6 for x in qd for y in sd):
                conflict = "时长不符：问句 %s 秒 / 原文 %s 秒" % (qd, sd)
        else:
            missing = True
    qa = _amounts(question)
    if qa:
        sa = _amounts(sent)
        if sa:
            kinds = {k for k, _ in qa}
            same_kind = [(k, v) for k, v in sa if k in kinds]
            if same_kind:
                if not any(abs(qv - sv) < 1e-6 for k, qv in qa
                           for sk, sv in same_kind if k == sk):
                    conflict = "金额不符：问句 %s / 原文 %s" % (qa, sa)
            else:
                missing = True
        else:
            missing = True
    return conflict, missing


def grade_info(text):
    return set(GRADE_RE.findall(text or ""))


def answer_type_ok(question, sent):
    """答案类型槽：问颜色就要颜色词，问分数就要分数，问时间就要时间表达。"""
    if any(w in question for w in ("颜色", "什么色", "啥色")):
        if not any(c in sent for c in COLOR_CHARS):
            return False
    if re.search(r"(?:多少|几)\s*分", question):
        if not RE_SCORE_SLOT.search(sent):
            return False
    if any(w in question for w in ("什么时候", "何时")):
        if not RE_TIME_SLOT.search(sent):
            return False
    if RE_GRADE_ASK.search(question) and not grade_info(sent):
        return False
    if RE_SCHOOL_ASK.search(question) and not RE_SCHOOL_SLOT.search(sent):
        return False
    if RE_VOICE_ASK.search(question) and not RE_VOICE_SLOT.search(sent):
        return False
    if RE_ID_ASK.search(question):
        if not RE_ID_NUM.search(sent):
            return False
        # 问 QQ 号时，句子里还要有 QQ 语境（B 站 uid / message_id 不算 QQ 号）。
        if re.search(r"qq", question, re.I) and not re.search(r"qq", sent, re.I):
            return False
        if "微信" in question and "微信" not in sent:
            return False
        if ("手机号" in question or "电话" in question) and not any(
                w in sent for w in ("手机", "电话")):
            return False
    if RE_QTY_ASK.search(question) and not RE_QTY_SLOT.search(sent):
        specialized = (
            RE_GRADE_ASK.search(question) or RE_SCHOOL_ASK.search(question)
            or RE_VOICE_ASK.search(question) or RE_ID_ASK.search(question)
            or re.search(r"(?:多少|几)\s*分", question)
        )
        if not specialized:
            return False
    if "几点" in question and not (RE_CLOCK_SLOT.search(sent) or RE_TIME_SLOT.search(sent)):
        return False
    return True


def slot_required(question):
    """问句是否在问一个需要特定槽位的值（颜色/分数/时间/年级/学校/音色/ID/数量/钟点）。"""
    q = question or ""
    return bool(
        any(w in q for w in ("颜色", "什么色", "啥色"))
        or re.search(r"(?:多少|几)\s*分", q)
        or any(w in q for w in ("什么时候", "何时"))
        or RE_GRADE_ASK.search(q)
        or RE_SCHOOL_ASK.search(q)
        or RE_VOICE_ASK.search(q)
        or RE_ID_ASK.search(q)
        or RE_QTY_ASK.search(q)
        or "几点" in q
    )


def slot_required_strict(question):
    """模块五之前就存在的题型槽（颜色/分数/时间/钟点）：始终硬过滤，不参与缺失回退。"""
    q = question or ""
    return bool(
        any(w in q for w in ("颜色", "什么色", "啥色"))
        or re.search(r"(?:多少|几)\s*分", q)
        or any(w in q for w in ("什么时候", "何时"))
        or "几点" in q
    )


def section_slot_hit(question, text, q_content=None, q_chars=None, cfg=None):
    """段内是否有满足题型槽且与问句有内容/字符重叠的句子。

    给定 q_content/q_chars 时要求重叠；否则只要求槽位满足（用于判断候选池里是否
    出现任何满足槽位的段落）。
    """
    if not slot_required(question):
        return False
    for sent in sentences(text):
        if not answer_type_ok(question, sent):
            continue
        if q_content is None and q_chars is None:
            return True
        sn = R.alias_text(sent, cfg) if cfg else sent
        sc = (q_chars or set()) & content_chars(sn)
        sc = {c for c in sc if c not in NUM_CHARS and c not in QUANT_CHARS}
        if ((q_content or set()) & content_terms(tokens(sn))) or sc:
            return True
    return False


def completion_state(question, sent):
    if not any(w in question for w in COMPLETION_Q):
        return None
    if any(w in sent for w in COMPLETION_NOT):
        return "incomplete"
    if not any(w in sent for w in COMPLETION_DONE):
        return "missing"
    return "done"


def yesno_predicate_ok(question, sent):
    """是非问句：剥掉喜欢/已经/想要等泛词后，剩下的谓语字必须落在被引句里。"""
    q = question.strip()
    if not any(w in q for w in ("吗", "吧", "？", "?")):
        return True
    if any(w in q for w in ("什么", "哪", "谁", "多少", "几", "怎么", "为什么", "何时")):
        return True
    core = q
    for w in QUESTION_NEG + GENERIC_YESNO_WORDS + ("对吧", "对吗"):
        core = core.replace(w, "")
    need = content_chars(core)
    if not need:
        return True
    return bool(need & content_chars(sent))


def book_author_conflict(question, sent):
    m = BOOK_Q_RE.search(question)
    if not m:
        return None
    book = m.group(1).strip()
    claimed = re.sub(r"(对吧|对吗|吗|呢|吧|的|？|\?)+$", "", m.group(2)).strip()
    if not claimed or claimed.startswith(("谁", "哪", "什么")):
        return None
    for bm in AFTER_BOOK_RE.finditer(sent):
        b = bm.group(1).strip()
        cand = bm.group(2).strip()
        if any(x in cand for x in ("书内", "第", "页", "收到", "的", "了", "在", "和", "与", "及")):
            continue
        if b == book:
            if claimed not in cand and cand not in claimed:
                return "书名-作者不符：《%s》原文写「%s」，问句说「%s」" % (book, cand, claimed)
        elif claimed in cand:
            return "书名-作者不符：原文《%s》写「%s」，不是《%s》" % (b, cand, book)
    return None


def total_amount_conflict(question, sent):
    if not any(w in question for w in ("一共", "总共", "合计", "共花", "花了", "花费", "总价")):
        return None
    if any(w in question for w in ("多少", "几")):
        return None
    qn = attrs(question).get("num", [])
    if not qn:
        return None
    m = re.search(r"(?:共约?|总共|一共|合计|总价|共花|花了|花费)[^0-9]{0,8}(\d+(?:\.\d+)?)", sent)
    if not m:
        return None
    actual = m.group(1)
    if actual in qn:
        return None
    return "金额不符：问句说 %s，原文合计 %s" % (qn, actual)


def self_profile_guard(sec, sent):
    title = sec.get("title", "") or ""
    if "对方是谁" in title:
        return False
    if any(k in title for k in ("我是谁", "助手档案", "个人档案")):
        return True
    text = sec.get("text", "") or ""
    if text.lstrip().startswith("助手，也叫") or "我是助手" in sent:
        return True
    return False


def subject_conflict_guard(question, sec, sent, shared_content):
    if not ("我的" in question and shared_content):
        return None
    if not self_profile_guard(sec, sent):
        return None
    if any(w in sent for w in ("用户", "主人", "他")):
        return None
    return "主体归属不符：问句「我的」指用户，原文是助手自述"


def _judge_single(question, sections, top_n=8, min_sim=0.12, title_bonus=True, use_rrf=False,
                    rerank=None, section_min_sim=None, sent_min_sim=None):
    cfg = R.resolve(rerank)
    sec_gate_sim = min_sim if section_min_sim is None else section_min_sim
    sent_gate_sim = min_sim if sent_min_sim is None else sent_min_sim
    # 语料里同 id 的重复段（adj_full 201-240）会占掉 top_n 名额、重复进 support；
    # 排序前先按 id 去重，保留首次出现。
    seen_sec = set()
    uniq_sections = []
    for s in sections:
        sid = s.get("id") or (str(s.get("title", "")) + "\0" + str(s.get("text", ""))[:80])
        if sid in seen_sec:
            continue
        seen_sec.add(sid)
        uniq_sections.append(s)
    sections = uniq_sections
    q_norm = R.alias_text(question, cfg)
    qv, q_terms = unit_vec(tokens(q_norm))
    q_attrs = attrs(question)
    q_neg = has_negation(question)
    # 疑问框架（有没有/是不是…）只是问句语气，不是内容。
    # 剥掉它再算内容词，否则「有没有被…」会跟任何「有没有被…」的句子撞车。
    q_plain = R.alias_text(question, cfg)
    for f in QUESTION_NEG:
        q_plain = q_plain.replace(f, "")
    q_content = content_terms(tokens(q_plain))
    q_chars = content_chars(q_plain)
    q_first_person = any(w in question for w in FIRST_PERSON)
    # 开放式问句（什么/哪/怎么…）不构成「是不是」命题，否定极性对不上不算反证
    is_wh = any(w in question for w in ("什么", "哪", "怎么", "为什么", "多少", "谁", "如何",
                                         "几", "多久", "何时"))
    anchor = R.corpus_anchor(sections) if cfg.get("recency", True) else None

    scored = []
    for s in sections:
        body = s.get("text", "")
        if not body:
            continue
        # 标题里常有时日与主题（"# 2026-03-05 搬家"），向量要把它算进去
        full = (s.get("title", "") + "。\n" + body).strip()
        full_norm = R.alias_text(full, cfg)
        sv, _ = unit_vec(tokens(full_norm))
        s_terms = set(tokens(full_norm))
        base = C.cosine(qv, sv)
        # 标题常常就是主题词（"音色""工具""住哪"），问句短时给它加权
        title_chars = content_chars(R.alias_text(s.get("title", ""), cfg))
        title_hits = len(q_chars & title_chars)
        content_hits = len(q_content & s_terms)
        bonus = min(0.25, 0.05 * title_hits) if title_bonus else 0.0
        meta_bonus = R.metadata_bonus(q_chars, s, content_chars, cfg)
        rec_bonus = R.recency_bonus(s, anchor, cfg)
        scored.append({
            "sim": base + bonus + meta_bonus + rec_bonus,
            "section": s, "body": body, "terms": s_terms,
            "base": base, "title_hits": title_hits, "content_hits": content_hits,
            "meta_bonus": meta_bonus, "recency_bonus": rec_bonus,
        })
    if use_rrf:
        # 三路排名（词面余弦 / 标题命中 / 内容词命中）→ 倒数排名融合。
        # 不调权重：每路只贡献排名，天然抵消量纲差异。
        def _ranks(key):
            order = sorted(range(len(scored)), key=lambda i: -scored[i][key])
            return {i: r for r, i in enumerate(order, 1)}
        r1, r2, r3 = _ranks("base"), _ranks("title_hits"), _ranks("content_hits")
        for i in range(len(scored)):
            scored[i]["rrf"] = 1.0 / (60 + r1[i]) + 1.0 / (60 + r2[i]) + 1.0 / (60 + r3[i])
        scored.sort(key=lambda x: -x["rrf"])
    else:
        scored.sort(key=lambda x: -x["sim"])
    # 短问句的余弦天然偏低，不能拿「段间最近邻中位数」当检索门槛。
    # 取前 N 段进判定，由证据规则（属性齐 + 内容重叠）决定它们算不算证据。
    cands = [(x["sim"], x["section"], x["body"], x["terms"]) for x in scored[: max(1, top_n)]]
    # 本地离线语义候选通道（B2）：在原有 lexical top_n 之外补充 LSA 排序靠前的段落。
    # 只扩候选，不改原有权重/阈值；语义候选是独立候选，需走原有证据判定规则。
    sem_rank_by_id = {}
    if len(sections) >= 8:
        try:
            sem_hits = SEM.rank_sections(q_norm, sections, top_k=8)
        except Exception:
            sem_hits = []
        picked_ids = {
            (x["section"].get("id") or (str(x["section"].get("title", "")) + "\0" + str(x["section"].get("text", ""))[:80]))
            for x in scored[: max(1, top_n)]
        }
        by_sid = {
            (x["section"].get("id") or (str(x["section"].get("title", "")) + "\0" + str(x["section"].get("text", ""))[:80])): x
            for x in scored
        }
        for rank_i, (sidx, _sem_score) in enumerate(sem_hits):
            if not (0 <= sidx < len(sections)):
                continue
            sec = sections[sidx]
            sid = sec.get("id") or (str(sec.get("title", "")) + "\0" + str(sec.get("text", ""))[:80])
            sem_rank_by_id[sid] = rank_i
            if sid in picked_ids:
                continue
            x = by_sid.get(sid)
            if x is None:
                continue
            # 语义通道只补充原本段级过滤已能放行的段落；不放宽现有门槛。
            if x["sim"] < sec_gate_sim:
                continue
            picked_ids.add(sid)
            cands.append((x["sim"], x["section"], x["body"], x["terms"]))

    best_sim = cands[0][0] if cands else 0.0
    # 题型槽只在候选池里确实存在满足槽位的句子时才是硬过滤；
    # 若检索候选里一个槽位句都没有（如金标段没进 top_n），不能仅凭槽位缺失
    # 把原有内容重叠判定整体判成 INSUFFICIENT——那是检索召回不足，不是证据不存在。
    slot_req = slot_required(question)
    slot_available = slot_req and (
        slot_required_strict(question)
        or any(section_slot_hit(question, text, q_content, q_chars, cfg)
               for _, _, text, _ in cands)
    )
    enforce_slot = bool(slot_available)
    supports, conflicts, notes = [], [], []
    for idx, (sim, s, text, s_terms) in enumerate(cands):
        # 问句带具体值（日期/版本/数字）时，优先选「值对得上」的那一句，
        # 否则同一段里别的句子会把正常事实误判成冲突
        want_attr = any(q_attrs[k] for k in ("version", "date", "num", "cnnum"))
        best_score = (-1, -1, -1.0)
        best_sent = text[:200]
        for sent in sentences(text):
            sent_norm = R.alias_text(sent, cfg)
            st, _ = unit_vec(tokens(sent_norm))
            k = C.cosine(qv, st)
            hits = 0
            if want_attr:
                a_here = attrs(s.get("title", "") + "。" + sent)
                hits = sum(
                    1 for kind in ("version", "date", "num")
                    if q_attrs[kind] and (set(q_attrs[kind]) & set(a_here[kind]))
                )
            # 段里有多个句子时，先优先满足题型槽（多大→要有数量、哪里→要有地点词）的句子，
            # 再按属性命中/相似度选；否则同段里撞字最多的无关句会把合格句挤掉。
            slot_ok_sent = answer_type_ok(question, sent) if enforce_slot else True
            slot_here = 1 if (is_claim_question(question) or slot_ok_sent) else 0
            score = (hits, slot_here, k)
            if score > best_score:
                best_score = score
                best_sent = sent
        sent = best_sent

        # 证据词只按「被引用的那一句」算，不把标题/同段别的句子混进来。
        # 标题只负责检索排名；它跟问句撞词，不能让一句无关正文变成“证据”。
        sent_norm = R.alias_text(sent, cfg)
        sent_terms = tokens(sent_norm)
        shared_content = q_content & content_terms(sent_terms)
        shared_chars = q_chars & content_chars(sent_norm)
        # 单字证据里，「只」「三」这类量词/数字撞了不算内容（「养了一只猫」vs「做一只手」）
        shared_chars = {c for c in shared_chars if c not in NUM_CHARS and c not in QUANT_CHARS}
        # 「我的 X」：X 只出现在书名号里 → 那是书名，不是我的东西
        if q_first_person:
            shared_content = {t for t in shared_content if not _title_only(sent, t)}
            shared_chars = {c for c in shared_chars if not _title_only(sent, c)}
        # 日期/版本常写在标题里（"# 2026-03-05 搬家"），核对属性时把标题接上
        a_sent = attrs(s.get("title", "") + "。" + sent)
        # 值是否存在，按「整段」判断：同一段里别处的句子也能证明这个值
        sec_blob = s.get("title", "") + "。" + text
        sec_attrs = attrs(sec_blob)
        mm = value_mismatch(q_attrs, sec_blob)
        # 开放式问句（什么/哪/怎么…）里的数字常是序号或书名关键词，不是断言值；
        # 「值不符」只在封闭断言问句（吗/吧/对吗…）里当冲突理由，避免误冲突。
        mm_reason = mm if is_claim_question(question) else None
        attr_hit = any(
            q_attrs[k] and (set(q_attrs[k]) & set(a_sent[k]))
            for k in ("version", "date", "num", "cnnum", "ascii", "len")
        )
        # 段级门与句级门分开：段门只挡段落，句门在下面 strong 里单独判；默认同为 0.12
        # 相似度太低时，多数「相反」只是字面巧合；
        # 但「具体值原样命中」或「同类值不同」都是硬信号，不该被相似度门槛挡掉
        slot_gate = enforce_slot and section_slot_hit(question, text, q_content, q_chars, cfg)
        if sim < sec_gate_sim and not attr_hit and not (mm and shared_content) and not slot_gate:
            continue
        # 既没有内容重叠、也没有属性命中 → 这段不是证据，不进判决
        if not shared_content and not shared_chars and not attr_hit and not mm:
            continue

        # 未来意向（「等预算下来打算换张卡」）不是已发生的事实：
        # 问「换了吗」时它既不能支持、也不能当反证，只能算没记录。
        probe_terms = list(shared_content) + list(shared_chars) + attr_values_in(q_attrs, sent)
        if future_intent_near(sent, probe_terms) and any(
                k in question for k in ("过", "了", "吗", "吧", "没有", "是否")):
            notes.append({
                "id": s.get("id", ""), "source": s.get("source", ""),
                "lines": s.get("lines", []), "sim": round(sim, 4),
                "quote": sent, "offset": text.find(sent),
                "why": "原文只是未来意向（打算/准备…），事实还没发生",
            })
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
        claim_conflict, claim_missing = claim_value_state(question, sent)
        if claim_conflict:
            reasons.append(claim_conflict)
        sent_sim = best_score[2]
        strong = (bool(shared_content) or bool(shared_chars)) and (
            sent_sim >= sent_gate_sim or attr_hit)
        grade_q = grade_info(question)
        grade_s = grade_info(sent)
        grade_ok = True
        if grade_q:
            if grade_s and not (grade_q & grade_s):
                reasons.append("等级不符：问句 %s / 原文 %s" % (sorted(grade_q), sorted(grade_s)))
                grade_ok = False
            elif not (grade_q & grade_s):
                grade_ok = False
        ba_conflict = book_author_conflict(question, sent)
        if ba_conflict:
            reasons.append(ba_conflict)
        bt_conflict = total_amount_conflict(question, sent)
        if bt_conflict:
            reasons.append(bt_conflict)
        subject_conflict = subject_conflict_guard(question, s, sent, shared_content)
        if subject_conflict:
            reasons.append(subject_conflict)
        cs = completion_state(question, sent)
        if cs == "incomplete":
            reasons.append("原文说还没完成（待画/还没…）")
        sent_slot_ok = ((answer_type_ok(question, sent) if enforce_slot else True)
                        and cs not in ("missing", "incomplete")
                        and grade_ok and not ba_conflict and not bt_conflict and not subject_conflict
                        and not claim_missing)
        predicate_ok = yesno_predicate_ok(question, sent)
        # 时间态：问句问「现在」，证据句是「当时/后来变了」→ 不能当现在的支持。
        # 关键：时间不符 ≠ 事实冲突。「后来搬到京城」问「现在住京城吗」是支持（新值=现在），
        # 只有问「住江城吗」（旧值）才是冲突。所以按「后来」切新旧两区分别看。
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
            mv = move_away_conflict(question, sent, shared_content, shared_chars)
            if mv:
                reasons.append(mv)
        if q_first_person and shared_content and not want_attr and any(w in sent for w in OTHER_SUBJECT) and not any(w in sent for w in FIRST_PERSON):
            reasons.append("主体不符（问的是我，原文讲的是别人）")
        ac = attribution_conflict(question, sent, q_attrs)
        if ac:
            reasons.append(ac)
        neg_terms = list(shared_content) + list(shared_chars) + attr_values_in(q_attrs, sent)
        # 问句带具体值时，否定只有贴在那个具体值上才算数（「4090 一直没下单」）；
        # 不贴值的「不」可能是别的说法，不能拿来翻极性。
        attr_neg = any(negation_near(sent, [v], window=8) for v in attr_values_in(q_attrs, sent))
        if negation_near(sent, neg_terms) != q_neg and strong and not is_wh \
                and (not want_attr or attr_neg):
            reasons.append("否定极性相反（否定词紧贴同一说法，双重否定按偶数次算）")
        if mm_reason and (shared_content or shared_chars or attr_hit):
            kind, qv_list, sv_list = mm_reason
            reasons.append("值不符（%s）：问句 %s / 原文 %s" % (kind, qv_list, sv_list))
        corr = E.correction(sent)
        cc = correction_conflict(q_content, q_chars, corr, q_plain)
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
        # 只有相关度相当的段落才能否决；差得远的只当噪声。
        # 但有冲突理由的句子绝不能掉进下面的 support 分支（矛盾句不能反当支持证据）。
        if reasons:
            # 强否定/时段/金额/时长等硬冲突也收进冲突集合（不依赖句分值）
            hard_claim = bool(claim_conflict)
            if (idx <= 1 and sim >= max(sec_gate_sim, best_sim * 0.95)
                    or (mm_reason and idx == 0) or hard_claim):
                item["why"] = "；".join(reasons)
                conflicts.append(item)
            continue

        missing = [
            kind for kind in ("version", "date", "num")
            if q_attrs[kind] and not (set(q_attrs[kind]) & set(sec_attrs[kind]))
        ]
        # 英文标识（iPad / Python）是关系词：它必须在被引用的这句里，不能靠同段别句凑
        missing_ascii = [v for v in q_attrs.get("ascii", []) if v.lower() not in sent.lower()]
        # 支持必须有实质证据：实义词重叠，或足够强的单字重叠（量词/数字不算）
        if not missing and not missing_ascii and sent_slot_ok and predicate_ok \
                and (substantive_terms(shared_content) or shared_chars) \
                and support_shape_ok(question, sent, q_attrs):
            item["why"] = "属性齐、内容重叠（词 %d / 字 %d）" % (len(shared_content), len(shared_chars))
            supports.append(item)

    if conflicts:
        verdict = "CONFLICT"
    elif supports:
        verdict = "SUPPORT"
    else:
        verdict = "INSUFFICIENT"

    seen, uniq_supports = set(), []
    for item in supports:
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        uniq_supports.append(item)
    if sem_rank_by_id and uniq_supports:
        # 仅调整证据展示顺序：把语义排序靠前的已有支持证据前置（最多 2 条），不改 verdict/门槛。
        tagged = sorted(
            [(sem_rank_by_id.get(item.get("id"), 99999), i, item) for i, item in enumerate(uniq_supports)],
            key=lambda t: (t[0], t[1]),
        )
        front = [item for _, _, item in tagged[:2]]
        fids = {item["id"] for item in front}
        uniq_supports = front + [item for item in uniq_supports if item["id"] not in fids]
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
        "support": uniq_supports[:3],
        "conflict": uniq_conflicts[:3],
        "notes": notes[:3],
        "min_sim": round(min_sim, 3),
        "section_min_sim": round(sec_gate_sim, 3),
        "sent_min_sim": round(sent_gate_sim, 3),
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


_MAX_LINES_UNSET = object()

# evidence_pool 的引擎硬上限（句数）。max_lines=None 不再意味着真的无界：
# 它会被钳到这个上限，避免调用方重试 UNREAD 时把整个巨大语料拆句入池。
# 显式 max_lines 超过它也直接 ValueError。2000 是防失控的安全阀，不是评测调出来的阈值。
EVIDENCE_POOL_HARD_MAX_LINES = 2000


def evidence_pool(question, sections, topic_terms=None, pred_terms=None,
                  max_lines=_MAX_LINES_UNSET, stats=None):
    """把「段」拆成「句」，只留可能支撑这句话的句子，作为证据池。

    为什么要有这一层：按段取证据时，一句关键话会被整段里其它内容稀释，
    判定就会「结论对、引文不对」。实测（2026-12-06）：同一个语料，
    段级证据支持 0/4，句级 4/4。

    topic_terms / pred_terms 由调用方给（问句的主语词、谓词词）；
    两者都不给时不筛（全量进池，最多 max_lines 截断）——调用方应传这两个词，
    否则 240 段语料超 400 句时会截断丢句。返回的每一项形状与 sections 一致，
    可直接喂 judge()；额外带 offset/full_text，让判定层能把句子回溯到原段落位置
    做 verified 校验、并算准物理行号。

    max_lines 规则：topic_terms / pred_terms 都为空时，max_lines 必须显式传入
    （整数 = 上限；None = 由引擎硬上限截断，不再是无界），省略直接 ValueError，
    避免默认 400 静默截断。两者有任一时，省略 max_lines 仍沿用兼容默认 400。
    引擎硬上限 EVIDENCE_POOL_HARD_MAX_LINES（当前 2000 句）：显式 max_lines 超过它
    直接 ValueError；传 None 时钳到它（stats["hard_cap_applied"]=True）。

    stats 不为 None 时写入池统计：pool_size / max_lines / max_lines_requested /
    hard_cap_applied / cap_hit / truncated / eligible_sentences / dropped_sentences /
    dropped_ids / dropped_ids_digest / dropped_sentence_ranges / candidate_sections。
    max_lines 数的是通过筛选后的 eligible 句（不是扫描行数）。
    dropped_sentence_ranges 是句级截断来源：按首次出现顺序的
    {section_id, section_index, start_sentence_idx, count} 列表。sentence_idx 是
    对该 section 正文调用 sentences_with_offsets() 得到的 0 基句序号（包含因短句、
    echoes_question、pred_terms 等没进 eligible 的句子）。count 是同一 section 内
    句序号连续被截掉的句数（相邻截断句合并为一段）。与可能和保留池重叠的
    section 级 dropped_ids 不同，它精确到「section 内第几句开始被截」。
    """
    if max_lines is _MAX_LINES_UNSET:
        if not topic_terms and not pred_terms:
            raise ValueError(
                "evidence_pool: topic_terms/pred_terms 都为空时必须显式传 max_lines"
                "（正整数 = 上限；None = 由引擎硬上限 %d 句截断）"
                % EVIDENCE_POOL_HARD_MAX_LINES
            )
        max_lines = 400
    max_lines_requested = max_lines
    if max_lines is not None:
        if not isinstance(max_lines, int) or isinstance(max_lines, bool) or max_lines <= 0:
            raise ValueError("evidence_pool: max_lines 必须是正整数或 None")
        if max_lines > EVIDENCE_POOL_HARD_MAX_LINES:
            raise ValueError(
                "evidence_pool: max_lines 超过引擎硬上限 %d 句；请收窄 topic_terms/pred_terms 或分批读取"
                % EVIDENCE_POOL_HARD_MAX_LINES
            )
    hard_cap_applied = max_lines is None
    if hard_cap_applied:
        max_lines = EVIDENCE_POOL_HARD_MAX_LINES

    def body(s):
        return s.get("text") or s.get("content") or ""

    pool = []
    eligible = 0
    dropped_sentences = 0
    dropped_ids = []
    dropped_sentence_ranges = []
    for sec_idx, s in enumerate(sections):
        t = body(s)
        if not t:
            continue
        if topic_terms and not any(k in t for k in topic_terms):
            continue
        raw_lines = s.get("lines")
        base_line = raw_lines[0] if isinstance(raw_lines, (list, tuple)) and raw_lines else 1
        for sent_idx, (sent, start, _end) in enumerate(sentences_with_offsets(t)):
            if len(sent) < 6:
                continue
            # 记忆里如果把问句本身抄了一遍（测试题清单、验收记录），那不是事实，是本子：
            # 2026-12-06 实测「我的漫画现在做到哪一步了」被判 CONFLICT，唯一冲突片段
            # 就是 `通道与设备.md` 里那张「六条问句」的清单。
            if question and echoes_question(sent, question):
                continue
            if pred_terms and not any(p in sent for p in pred_terms):
                continue
            eligible += 1
            if len(pool) >= max_lines:
                if stats is None:
                    return pool
                dropped_sentences += 1
                sid = s.get("id")
                if sid is not None and sid not in dropped_ids:
                    dropped_ids.append(sid)
                last = dropped_sentence_ranges[-1] if dropped_sentence_ranges else None
                if (
                    last is not None
                    and last["section_index"] == sec_idx
                    and last["start_sentence_idx"] + last["count"] == sent_idx
                ):
                    last["count"] += 1
                else:
                    dropped_sentence_ranges.append({
                        "section_id": sid,
                        "section_index": sec_idx,
                        "start_sentence_idx": sent_idx,
                        "count": 1,
                    })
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
    if stats is not None:
        stats.clear()
        stats.update({
            "pool_size": len(pool),
            "max_lines": max_lines,
            "max_lines_requested": max_lines_requested,
            "hard_cap_applied": hard_cap_applied,
            "cap_hit": bool(len(pool) >= max_lines),
            "truncated": bool(dropped_sentences > 0),
            "eligible_sentences": eligible,
            "dropped_sentences": dropped_sentences,
            "dropped_ids": dropped_ids,
            "dropped_sentence_ranges": dropped_sentence_ranges,
            # dropped_ids 的稳定摘要：同样被截的 id 列表重跑得到同一个值，
            # 不同 cap 的运行可以只 diff 这个字段看丢弃集合有没有变。
            "dropped_ids_digest": (
                hashlib.sha256(json.dumps(dropped_ids, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
                if dropped_ids else None
            ),
            "candidate_sections": len(sections),
        })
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
    """拿锚点回原语料查，把「找不到」拆成可区分的状态。

    Zep 的 Episode 子图让事实可回溯到原文；但「回溯失败」有多种原因，不能一律
    当成模型编造。这里把三个独立信号分开记：

      source_found   当前参与检查的语料里能不能找到这条来源（按 id 或 source 匹配）
      position_ok    offset 是否落在原文合法范围内
      quote_ok       引文是否在 offset 处一字不差

    status 的语义（不要混）：
      OK                          来源在、位置合法、引文一致
      SOURCE_NOT_FOUND_IN_CORPUS  当前语料里没有这条来源。**不等于「从没记录」**——
                                  归档不全、来源被过滤、索引没更新都会落到这里
      POSITION_OUT_OF_RANGE       offset 越界或缺失，无法验证引文
      QUOTE_MISMATCH              位置合法但引文对不上。可能是引用编造，也可能是
                                  原文被改、offset 过期、编码/换行规范化导致偏移、
                                  或重复句定位到了另一处——不单独等于造假

    found / verified 保留为兼容字段：found=source_found，verified=quote_ok。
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
        source_found = True
        position_ok = isinstance(off, int) and 0 <= off < len(t)
        quote_ok = bool(position_ok and q and t[off:off + len(q)] == q)
        if quote_ok:
            status = "OK"
        elif not position_ok:
            status = "POSITION_OUT_OF_RANGE"
        else:
            status = "QUOTE_MISMATCH"
        slines = s.get("lines") or [1, 1]
        base = slines[0] if isinstance(slines, (list, tuple)) and slines else 1
        ln = base + t[:off].count("\n") if quote_ok else None
        return {
            "found": source_found,
            "verified": quote_ok,
            "source_found": source_found,
            "position_ok": position_ok,
            "quote_ok": quote_ok,
            "status": status,
            "id": s.get("id", ""),
            "source": s.get("source") or s.get("file") or asrc or "",
            "lines": [ln, ln] if ln is not None else slines,
            "text": t,
            "quote": q,
        }
    return {
        "found": False,
        "verified": False,
        "source_found": False,
        "position_ok": False,
        "quote_ok": False,
        "status": "SOURCE_NOT_FOUND_IN_CORPUS",
        "id": "",
        "source": asrc or "",
        "lines": anchor.get("lines", []),
        "text": "",
        "quote": anchor.get("quote", ""),
    }


def judge(question, sections, top_n=8, min_sim=0.12, title_bonus=True, use_rrf=False,
          rerank=None, section_min_sim=None, sent_min_sim=None, pool_stats=None):
    def attach(out):
        if pool_stats is not None:
            out = dict(out)
            out["pool_stats"] = pool_stats
            truncated = bool(pool_stats.get("truncated"))
            out["pool_complete"] = not truncated
            verdict = out.get("verdict")
            # 截断前后的判定成对出现（不截断或未改判时两者相等），调用方不需要猜哪个键存在。
            pre = verdict
            cause = None
            if truncated and verdict == "INSUFFICIENT":
                verdict = "UNREAD"
                cause = "evidence_pool_truncated"
            out["verdict"] = verdict
            out["verdict_pre_truncation"] = pre
            out["verdict_post_truncation"] = verdict
            # 只有 UNREAD 带原因；另一种原因 entry_truncated 来自归档索引 provenance 路径。
            out["verdict_unread_cause"] = cause
        return out

    if is_open_question(question):
        return attach({
            "verdict": "OUT_OF_SCOPE",
            "question": question,
            "reason": "开放式问句，不可命题化（这是证据层的覆盖边界，不是判定失败）",
            "claims": [],
            "support": [],
            "conflict": [],
            "considered": [],
        })

    # 「X 是我的吗」要拆成两条：持有（钥匙/在用）与所有权（登记/贷款）。不拆就会
    # 整条判成支持或整条判成冲突，丢掉「部分支持」。
    ow = ownership_split(question, sections)
    if ow:
        return attach({
            "verdict": ow["verdict"],
            "question": question,
            "claims": [question.strip(" ？?。")],
            "claim_verdicts": [ow["verdict"]],
            "support": ow["support"],
            "conflict": ow["conflict"],
            "notes": [],
            "considered": [],
            "min_sim": round(min_sim, 3),
        })

    claims = split_claims(question)
    results = [_judge_single(c, sections, top_n, min_sim, title_bonus, use_rrf, rerank=rerank,
                             section_min_sim=section_min_sim, sent_min_sim=sent_min_sim)
               for c in claims]

    def gather(key):
        out = []
        seen = set()
        for i, r in enumerate(results):
            for it in r.get(key, []):
                k = (it.get("id", ""), it.get("quote", ""))
                if k in seen:
                    continue
                seen.add(k)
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

    return attach({
        "verdict": verdict,
        "question": question,
        "claims": claims,
        "claim_verdicts": verdicts,
        "support": gather("support"),
        "conflict": gather("conflict"),
        "notes": gather("notes"),
        "considered": results[0].get("considered", []) if results else [],
        "min_sim": round(min_sim, 3),
    })


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adj", help="calibrate.py 生成的 邻接表.json")
    ap.add_argument("question", help="要核对的问题")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    ap.add_argument("--candidates", type=int, default=8, help="进判定的候选段数（默认 8）")
    ap.add_argument("--min-sim", type=float, default=0.12,
                    help="低于它只算字面巧合，不参与判定（默认 0.12）")
    ap.add_argument("--rrf", action="store_true",
                    help="候选段排序改用三路倒数排名融合（余弦/标题/内容词）")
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

    out = judge(a.question, sections, max(1, a.candidates), a.min_sim, use_rrf=a.rrf)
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
