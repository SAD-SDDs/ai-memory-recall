#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_evidence.py —— 规则版证据提取器（「老对话回看」的廉价替身）

职责：**只从原文里把线索抽出来，不下结论。**
对应架构铁律 #2：抽证据的和下结论的不是同一个东西——本模块不做 SUPPORT/CONFLICT，
只把三类「会让结论翻车」的线索显式标出来，交给判定层（或未来的独立校验方）去怀疑：

  1. 否定       句子里哪个说法被否定了（「没买」「没去过」）—— 别把否定句当支持。
  2. 更正       一句里自带了「以前 X 现在 Y」「其实是」「改名」「记错」—— 表示这句是**修正态**，
                旧说法已被它自己推翻，引用时要取「更正后」。
  3. 时间条件   句子里带「当时 / 那时候 / 在…的时候 / 截止…」或具体日期 —— 表示这句只在
                某个时间成立，不能当「现在依然如此」。

为什么不用模型：这些是中文里的固定标记，正则足够；模型读原文会「觉得自己读过」就判对，
不可复现。规则版可测、可重跑、引用可机械校验（与 decide.py 的 verified 同款）。

用法：
    python extract_evidence.py               # 跑自测
    python extract_evidence.py "句子"         # 抽单句线索（打印）
"""

import re

# ---------- 否定 ----------

NEG_WORDS = ("没有", "还没", "没", "从未", "从来不", "不曾", "未", "不是", "并非", "不", "别", "无")
# 问句里「有没有/是不是」只是语气，不是否定证据（与 decide.py 同一份语义）
QUESTION_NEG = ("有没有", "是不是", "能不能", "要不要", "会不会", "可不可以", "是否")
# 「不」的假否定搭配：这些词里的「不」不是否定（不错=好、不一会儿=很快、不巧=碰巧…）
FALSY_NEG = ("不错", "不赖", "不一会儿", "不巧", "不单", "不只", "不光", "不仅", "不止",
             "不妨", "不好意思", "了不起", "来不及", "怪不得")


def neg_spans(sent, window=8):
    """找出否定词，以及它邻接的「被否定的说法」片段。

    返回 [{"word": "没", "span": "没买过苹果"}]；句子里的否定词不贴在被否定的说法上，
    只返回 word、不返回 span。
    """
    t = sent
    for q in QUESTION_NEG:
        t = t.replace(q, "  ")
    # 假否定搭配先置成等长空格，避免「不错」里的「不」被当否定（保持位置对齐）
    for f in FALSY_NEG:
        t = re.sub(re.escape(f), lambda m: " " * len(m.group()), t)
    out = []
    covered = set()  # 已被更长否定词占用的字符位置，短词（「没」套在「还没」里）跳过
    for w in sorted(NEG_WORDS, key=len, reverse=True):
        for m in re.finditer(re.escape(w), t):
            if any(i in covered for i in range(m.start(), m.end())):
                continue
            for i in range(m.start(), m.end()):
                covered.add(i)
            lo = max(0, m.start() - 1)
            hi = min(len(t), m.end() + window)
            span = t[lo:hi].strip("，。；;、 ")
            out.append({"word": w, "span": span})
    return out


# ---------- 更正 ----------

BEFORE_WORDS = ("以前", "之前", "原来", "原先", "早先", "最初", "刚", "起先")
AFTER_WORDS = ("现在", "如今", "后来", "之后", "改成", "改成了", "换成", "换成了")

CORR_ACTUALLY = ("其实是", "实际上", "其实")
CORR_RENAMED = ("改名", "改叫", "改成", "更名", "换成了", "换成")
CORR_MISREM = ("记错", "记错了", "搞错", "弄错", "记岔", "误记")

# before/after 两端要去掉的噪声：标点、语气助词「了」、「把/将」这类介词、全半角引号。
# 注意不含「的」——「蓝色的」「绿色的」里的「的」是形容词词尾，strip 掉会把「绿色」抽短。
JUNK = "，。；;、 了把将「」『』\"'：:"

# 「改叫/改名」类句式里，旧名前的引导词和可能夹在中间的日期：
# 「以前叫阿青，2026-11-13 改叫阿远了」→ 旧值应该是「阿青」，不是整段修饰语。
OLD_PREFIX = ("以前叫", "原来叫", "原先叫", "曾经叫", "曾叫", "本来是", "原本是",
              "旧名是", "原名是", "以前是", "原来是", "旧名", "原名")
RE_TRAIL_DATE = re.compile(r"[,，\s]*\d{4}-\d{2}-\d{2}\s*$")


def _clean_old(s):
    for p in OLD_PREFIX:
        if s.startswith(p):
            s = s[len(p):]
            break
    s = RE_TRAIL_DATE.sub("", s)
    return s.strip(JUNK)


# 「以前 叫X，现在 改叫Y」里，X/Y 常带着谓语前缀（叫/是/改叫/改成）。
# 不剥掉的话，「我叫阿青」的「叫阿」会跟 after「改叫阿远」的「叫阿」撞上，
# 把「问旧名」误当成「也命中了新名」，反证被放过。
VERB_PREFIX = ("改名叫", "改叫", "改名为", "改成", "换成", "叫", "是")


def _strip_verb(s):
    for p in VERB_PREFIX:
        if s.startswith(p) and len(s) > len(p):
            return s[len(p):].strip(JUNK)
    return s


def correction(sent, window=12):
    """识别句子里的更正标记，抽出「更正前 / 更正后」。

    返回 None 或 {"type": ..., "before": str, "after": str}。
    type ∈ before_after / actually / renamed / misremembered / not_but。
    """
    # 1. 「以前 X 现在 Y」：before 词与 after 词成对出现
    for bw in BEFORE_WORDS:
        bm = sent.find(bw)
        if bm < 0:
            continue
        tail = sent[bm:]
        for aw in AFTER_WORDS:
            am = tail.find(aw)
            if am < 0:
                continue
            before = _strip_verb(sent[bm + len(bw):bm + am].strip(JUNK))
            after = _strip_verb(sent[bm + am + len(aw):bm + am + len(aw) + window].strip(JUNK))
            if before and after:
                return {"type": "before_after", "before": before, "after": after}
    # 2. 「X 其实是 / 实际上 / 其实 Y」：before = 标记词之前（可空，句首「其实」只是语气）
    for mk in CORR_ACTUALLY:
        if mk in sent:
            i = sent.find(mk)
            before = sent[:i].strip(JUNK)
            after = sent[i + len(mk):i + len(mk) + window].strip(JUNK)
            return {"type": "actually", "before": before, "after": after}
    # 3. 「X 改名 / 改叫 / 改成 / 换成 Y」：before = 标记词之前的旧名，after = 之后的新名。
    #    必须 before、after 都非空才算更正——「他改名了」这种没旧名的不算。
    #    before 要剥掉「以前叫/原来是」这类引导词和夹在中间的日期，只留旧值本身。
    for mk in CORR_RENAMED:
        if mk in sent:
            i = sent.find(mk)
            before = _clean_old(sent[:i])
            after = sent[i + len(mk):i + len(mk) + window].strip(JUNK)
            if before and after:
                return {"type": "renamed", "before": before, "after": after}
    # 4. 「记错了 / 搞错了」：before 取标记词之后被记错的说法（可空），after 留空。
    #    这种句式最杂（「记错」常和「其实」一起出现，会先被上面 actually 捕获），
    #    这里只兜底「我记错了 X」的 X。
    for mk in CORR_MISREM:
        if mk in sent:
            i = sent.find(mk) + len(mk)
            before = sent[i:i + window].strip(JUNK)
            if before:
                return {"type": "misremembered", "before": before, "after": ""}
    # 5. 「不是 X 而是 Y」
    if "不是" in sent and "而是" in sent:
        i = sent.find("不是") + 2
        j = sent.find("而是")
        before = sent[i:j].strip(JUNK)
        after = sent[j + 2:j + 2 + window].strip(JUNK)
        if before and after:
            return {"type": "not_but", "before": before, "after": after}
    return None


# ---------- 时间条件 ----------

TEMP_POINT = ("当时", "那时候", "那时", "当年", "这天", "那天", "那时侯")
TEMP_WINDOW = ("在", "的时候", "之前", "之前就", "后来", "之后")
TEMP_BOUND = ("截止", "截至", "为止", "目前", "现阶段", "如今", "眼下")
TEMP_ASPECT = ("已经", "已", "还没", "尚未", "刚", "正要", "打算", "准备")


def temporal(sent):
    """抽出句子的时间条件：具体日期、时间点、时间边界、时态。

    返回 {"dates": [...], "points": [...], "bounds": [...], "aspect": str|None}。
    """
    dates = attrs_dates(sent)
    points = [w for w in TEMP_POINT if w in sent]
    bounds = [w for w in TEMP_BOUND if w in sent]
    aspect = None
    for w in ("还没", "尚未"):
        if w in sent:
            aspect = "not_yet"
            break
    if aspect is None:
        for w in ("已经", "已", "刚"):
            if w in sent:
                aspect = "done"
                break
    if aspect is None:
        for w in ("打算", "准备", "正要", "将"):
            if w in sent:
                aspect = "planned"
                break
    return {"dates": dates, "points": points, "bounds": bounds, "aspect": aspect}


def sentences(text):
    """按中文句读切句（与 decide.py 同一套，这里独立实现避免依赖）。"""
    parts = re.split(r"(?<=[。！？!?；;\n])", text)
    return [p.strip() for p in parts if p.strip()]


def attrs_dates(sent):
    """本地日期抽取：YYYY-MM-DD / MM-DD。"""
    out = []
    for m in re.finditer(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})日?", sent):
        out.append("%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"(?<!\d)(\d{1,2})月(\d{1,2})日", sent):
        out.append("%02d-%02d" % (int(m.group(1)), int(m.group(2))))
    return out


# ---------- 聚合 ----------

def extract(sent):
    """单句线索聚合。返回可直接塞进判定层证据 dict 的字段。"""
    return {
        "text": sent,
        "negation": neg_spans(sent),
        "correction": correction(sent),
        "temporal": temporal(sent),
    }


def extract_section(section):
    """对一整段（或一个证据池 item）逐句抽线索。

    section 需有 text 字段；返回 [{...extract(sent)...}]，句子空/过短跳过。
    """
    text = section.get("text") or section.get("content") or ""
    out = []
    for sent in sentences(text):
        if len(sent) < 4:
            continue
        out.append(extract(sent))
    return out


# ---------- 自测 ----------

SELFTEST = [
    # (句子, 期望)
    # corr:type 只查类型；corr:type:before:after 额外查 before/after 是否抽准
    ("我还没买过苹果手机", "neg:还没", None),
    ("以前叫阿青，现在叫阿远", "corr:before_after", None),
    ("其实是记错了，那天没出门", "corr:actually", None),
    ("适者生存其实是稳定者生存", "corr:actually:适者生存:稳定者生存", None),
    ("把「机械臂」改叫「臂」了", "corr:renamed:机械臂:臂", None),
    ("不是蓝色的，而是绿色的", "corr:not_but:蓝色的:绿色的", None),
    ("当时我还在江城，后来搬到了别处", "temp:当时", None),
    ("截止 2026-11-23，进度停在 221 页", "temp:截止", None),
    ("今天天气不错", "neg:NONE", None),
]


def run_selftest():
    ok = 0
    for sent, want, _ in SELFTEST:
        e = extract(sent)
        flag = ""
        if want.startswith("neg:"):
            w = want[4:]
            hit = any(n["word"] == w for n in e["negation"]) if w != "NONE" else (not e["negation"])
            flag = "PASS" if hit else "FAIL"
        elif want.startswith("corr:"):
            parts = want.split(":")
            w = parts[1]
            c = e["correction"] or {}
            hit = c.get("type") == w
            if hit and len(parts) == 4:
                hit = c.get("before") == parts[2] and c.get("after") == parts[3]
            flag = "PASS" if hit else "FAIL"
        elif want.startswith("temp:"):
            w = want[5:]
            hit = w in e["temporal"]["points"] or w in e["temporal"]["bounds"]
            flag = "PASS" if hit else "FAIL"
        else:
            flag = "SKIP"
        if flag == "PASS":
            ok += 1
        print("%-4s %-22s => %s" % (flag, sent, flag))
        if flag == "FAIL":
            print("      实际:", e["negation"], e["correction"], e["temporal"])
    print("---- %d/%d 通过 ----" % (ok, len(SELFTEST)))
    return ok == len(SELFTEST)


def main():
    import sys
    if len(sys.argv) > 1:
        sent = sys.argv[1]
        import json
        print(json.dumps(extract(sent), ensure_ascii=False, indent=1))
        return 0
    return 0 if run_selftest() else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
