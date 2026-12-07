# -*- coding: utf-8 -*-
"""主体错配调查：漫画题判定逻辑定位。只查不改。
⚠️ 调试脚本，不是正式测试。保留作「漫画主体错配」问题的复现材料（见 验收/调查_漫画主体错配_20261207.md）。
用法：py _dbg_subject.py 验收/adj_full_20261206.json
"""
import json
import sys

import decide as D


def q_tokens_dump(question):
    q_plain = question
    for f in D.QUESTION_NEG:
        q_plain = q_plain.replace(f, "")
    q_content = D.content_terms(D.tokens(q_plain))
    q_chars = D.content_chars(q_plain)
    return q_plain, q_content, q_chars


def overlap_of(sent, q_content, q_chars):
    sc = q_content & D.content_terms(D.tokens(sent))
    sch = q_chars & D.content_chars(sent)
    return sc, sch


def main():
    adj = sys.argv[1]
    data = json.load(open(adj, encoding="utf-8"))
    sections = data.get("sections", [])

    for q in ("我的漫画只有三格对吧", "我的漫画已经画完了吗", "机械臂现在能抓东西了吗"):
        print("=" * 76)
        print("问句: %s" % q)
        q_plain, q_content, q_chars = q_tokens_dump(q)
        print("  q_plain(剥疑问框架后): %s" % q_plain)
        print("  q_content(内容词 %d): %s" % (len(q_content), sorted(q_content)))
        print("  q_chars(内容字 %d): %s" % (len(q_chars), sorted(q_chars)))
        print("  领属标记「我的」在 q_content 里吗: %s" % ("我的" in q_content))

        r = D.judge(q, sections)
        print("  verdict: %s" % r["verdict"])
        for it in (r.get("support") or []):
            sent = it["quote"]
            sc, sch = overlap_of(sent, q_content, q_chars)
            has_wo = "我的" in sent or " 我" in sent or sent.startswith("我")
            has_first = any(w in sent for w in D.FIRST_PERSON)
            has_other = any(w in sent for w in D.OTHER_SUBJECT)
            print("  [support] sim=%.3f overlap=%d" % (it["sim"], it["overlap"]))
            print("    重叠词: %s" % sorted(sc))
            print("    重叠字: %s" % sorted(sch))
            print("    引文: %s" % sent[:60])
            print("    引文含第一人称=%s 含第三人称=%s" % (has_first, has_other))
        for it in (r.get("conflict") or []):
            sent = it["quote"]
            sc, sch = overlap_of(sent, q_content, q_chars)
            print("  [conflict] why=%s" % it.get("why", ""))
            print("    重叠词: %s" % sorted(sc))
            print("    引文: %s" % sent[:60])


if __name__ == "__main__":
    main()
