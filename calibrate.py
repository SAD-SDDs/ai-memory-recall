#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
calibrate.py —— 记忆检索的「校准器」

给一段（或一堆）Markdown / 纯文本记忆文件，做三件事：
  1) 切段（按 # / ## 标题切，保留日期与原文）
  2) 建字二元组 TF-IDF 向量，算两两相似度，出邻接表
  3) 量分布：相邻相似度中位数、随机重排 1000 次的均值与标准差、z 值，
     并给出「拒绝阈值」的建议值

只用 Python 标准库。不联网、不装模型。

用法：
    python calibrate.py 你的记忆目录
    python calibrate.py 记忆.md --top-k 5 --repeats 1000 --out 邻接表.json

输出：
    - 屏幕报告（段数、分布、建议阈值）
    - 邻接表.json（每段 top-k 邻居 + 相似度）
"""

import argparse
import datetime
import hashlib
import json
import math
import os
import random
import re
import sys
from collections import Counter

# ---------- 切段 ----------

HEADING = re.compile(r"^(#{1,3})\s+(.*)$")


def split_sections(text, source):
    """按 # / ## / ### 标题切段。没有标题就整篇算一段。"""
    lines = text.splitlines()
    sections = []
    cur_title, cur_date, cur_line, buf = None, "", 1, []

    def flush(end_line):
        body = "\n".join(buf).strip()
        if body:
            sections.append({
                "source": source,
                "title": cur_title or "",
                "date": cur_date,
                "lines": [cur_line, end_line],
                "text": body,
            })

    for ln_no, ln in enumerate(lines, 1):
        m = HEADING.match(ln)
        if m:
            flush(ln_no - 1)
            buf = []
            cur_title = m.group(2).strip()
            cur_date = guess_date(cur_title)
            cur_line = ln_no
            continue
        buf.append(ln)
    flush(len(lines))
    return sections


DATE_PATTERNS = [
    re.compile(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})"),
    re.compile(r"(20\d{2})[-/.](\d{1,2})$"),
    re.compile(r"(\d{1,2})[-/.](\d{1,2})$"),
]


def guess_date(s):
    for i, p in enumerate(DATE_PATTERNS):
        m = p.search(s or "")
        if not m:
            continue
        g = m.groups()
        try:
            if i == 0:
                d = datetime.date(int(g[0]), int(g[1]), int(g[2]))
                return d.strftime("%Y-%m-%d")
            if i == 1:
                d = datetime.date(int(g[0]), int(g[1]), 1)
                return d.strftime("%Y-%m")
            month, day = int(g[1]), int(g[2])
            if 1 <= month <= 12 and 1 <= day <= 31:
                return "%02d-%02d" % (month, day)  # 年份不可知，不臆造
        except Exception:
            continue
    return ""


def stable_id(s):
    """内容指纹：同一段永远同一个 id，与文件顺序无关。"""
    h = hashlib.sha256()
    h.update(("source:%s\n" % s.get("source", "")).encode("utf-8"))
    h.update(("title:%s\n" % s.get("title", "")).encode("utf-8"))
    h.update(s.get("text", "").encode("utf-8"))
    return h.hexdigest()[:16]


# ---------- 向量 ----------

# 连续汉字区间；标点、空格、英文、数字都是边界，不允许跨边界拼二元组
CJK_RUN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
# 英文标识符、版本号（9.9.33-52230）、纯数字
TOKEN_LATIN = re.compile(
    r"[A-Za-z][A-Za-z0-9_]*"
    r"|[0-9]+(?:[._-][0-9A-Za-z]+)+"
    r"|[0-9]+"
)


def toks(text):
    """汉字二元组（只在连续汉字段内）+ 英文/数字/版本号整词。"""
    out = []
    for m in CJK_RUN.finditer(text):
        run = m.group()
        if len(run) == 1:
            out.append(run)
        else:
            out.extend(run[i:i + 2] for i in range(len(run) - 1))
    out.extend(t.lower() for t in TOKEN_LATIN.findall(text))
    return out


def build_vectors(sections):
    counts = [Counter(toks(s["text"])) for s in sections]
    n = len(sections)
    df = Counter()
    for c in counts:
        for t in c:
            df[t] += 1
    idf = {t: math.log((n + 1) / (d + 1)) + 1.0 for t, d in df.items()}

    vecs = []
    for c in counts:
        v = {t: (1 + math.log(f)) * idf[t] for t, f in c.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vecs.append({t: x / norm for t, x in v.items()})
    return vecs, idf, df


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())


def neighbors(vecs, k, sections=None):
    n = len(vecs)
    out = []
    for i in range(n):
        sims = [(cosine(vecs[i], vecs[j]), j) for j in range(n) if j != i]
        sims.sort(reverse=True)
        row = []
        for s, j in sims[:k]:
            item = {"i": j, "sim": round(s, 4)}
            if sections is not None:
                item["id"] = sections[j]["id"]
            row.append(item)
        out.append(row)
    return out


# ---------- 统计 ----------

def mean_std(xs):
    if not xs:
        return 0.0, 0.0
    m = sum(xs) / len(xs)
    var = sum((x - m) ** 2 for x in xs) / len(xs)
    return m, math.sqrt(var)


def pct(xs, p):
    if not xs:
        return 0.0
    xs = sorted(xs)
    idx = min(len(xs) - 1, max(0, int(round(p / 100.0 * (len(xs) - 1)))))
    return xs[idx]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", help="记忆文件或目录")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--repeats", type=int, default=1000)
    ap.add_argument("--out", default="")
    ap.add_argument("--min-chars", type=int, default=30, help="短于此长度的段丢弃")
    ap.add_argument("--omit-text", action="store_true",
                    help="邻接表里不存原文（默认存，判定层要靠它核对证据）")
    a = ap.parse_args()
    if a.top_k < 1:
        ap.error("--top-k 必须 >= 1")
    if a.repeats < 1:
        ap.error("--repeats 必须 >= 1")

    files = []
    if os.path.isdir(a.path):
        for root, _, names in os.walk(a.path):
            for nm in sorted(names):
                if nm.lower().endswith((".md", ".txt")):
                    files.append(os.path.join(root, nm))
    else:
        files.append(a.path)
    if not files:
        print("没找到 .md / .txt 文件")
        return 1

    sections = []
    for f in files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for s in split_sections(fh.read(), os.path.basename(f)):
                if len(s["text"]) >= a.min_chars:
                    sections.append(s)

    if len(sections) < 4:
        print("段数太少（%d 段），先确认切段规则" % len(sections))
        return 1

    for i, s in enumerate(sections, 1):
        # 稳定 id：内容一变才变，文件顺序/新增段落都不会让旧 id 位移
        s["id"] = stable_id(s)

    vecs, idf, df = build_vectors(sections)
    nbrs = neighbors(vecs, a.top_k, sections)

    # 相邻（这里指「邻接表第一名」）与随机对照
    first = [n[0]["sim"] for n in nbrs if n]
    m, sd = mean_std(first)

    all_sims = []
    for i in range(len(vecs)):
        for j in range(i + 1, len(vecs)):
            all_sims.append(cosine(vecs[i], vecs[j]))
    rnd = []
    rng = random.Random(20261203)
    for _ in range(a.repeats):
        rnd.append(sum(rng.choice(all_sims) for _ in range(len(first))) / max(1, len(first)))
    rm, rs = mean_std(rnd)
    z = (m - rm) / rs if rs > 1e-9 else float("inf")

    weak = sum(1 for x in first if x < 0.05)
    print("=" * 52)
    print("段数            %d（来自 %d 个文件）" % (len(sections), len(files)))
    print("总字符          %d" % sum(len(s["text"]) for s in sections))
    print("有日期的段      %d" % sum(1 for s in sections if s["date"]))
    print("-" * 52)
    print("最近邻相似度    均值 %.4f  中位 %.4f" % (m, pct(first, 50)))
    print("  分位          10%%=%.4f  25%%=%.4f  75%%=%.4f  90%%=%.4f"
          % (pct(first, 10), pct(first, 25), pct(first, 75), pct(first, 90)))
    print("随机配对        均值 %.4f  标准差 %.4f（重排 %d 次）" % (rm, rs, a.repeats))
    print("z 值            %.1f   （<3 说明这个切段法没抓住结构）" % z)
    print("弱连接          <0.05 占 %.1f%%" % (100.0 * weak / max(1, len(first))))
    print("-" * 52)

    med = pct(first, 50)
    suggest_reject = round(max(0.15, med * 1.2), 2)
    suggest_rel = round(med * 0.6, 2)
    print("建议阈值        拒绝线 ≈ %.2f（低于它一律回「没有」）" % suggest_reject)
    print("                弱相关 ≈ %.2f（只作参考，不单独支撑结论）" % suggest_rel)
    print("                这两个数只对这份语料成立，换语料要重算。")
    print("=" * 52)

    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.path if os.path.isfile(a.path) else files[0])), "邻接表.json")
    payload = {
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "corpus": {"files": len(files), "sections": len(sections)},
        "stats": {"nn_mean": round(m, 4), "nn_median": round(med, 4),
                  "random_mean": round(rm, 4), "random_std": round(rs, 4), "z": round(z, 2)},
        "thresholds": {"reject": suggest_reject, "weak": suggest_rel},
        "sections": [
            {
                "id": s["id"],
                "date": s["date"],
                "title": s["title"],
                "chars": len(s["text"]),
                "source": s["source"],
                "lines": s["lines"],
                **({} if a.omit_text else {"text": s["text"]}),
                "neighbors": nbrs[i],
            }
            for i, s in enumerate(sections)
        ],
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    print("邻接表已写入 %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
