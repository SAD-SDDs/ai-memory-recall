#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selftest_state.py — 状态页证据自检。

状态页里每条判断后面挂证据：`[section_id]「原句」`。
晚上跑一遍，回答三个问题：

  1. 引用的 section 还在吗？        （不在 → BROKEN）
  2. 原句还能在这段原文里逐字找到吗？（找不到 → CHANGED）
  3. 原句现在还支持这条判断吗？      （脚本不替你答：它把「判断」和「原句」
                                      并排打出来，由人/夜间模型复核）

脚本只验证据链，不验推理。这是刻意的——「我觉得不对」不是自检结果，
「引用的那段话不在了」才是。

用法：
    python selftest_state.py state_page.md --adj 验收/adj_full_20261206.json
    python selftest_state.py state_page.md --adj adj.json --strict --json result.json

--strict  把「没挂引用」也算失败（默认只警告）
--json    把结果写成 JSON

退出码：0 = 全部有据；1 = 有断引用/原文变了/（strict 下）没挂引用；2 = 参数或文件错误
"""

import argparse
import json
import re
import sys

# 一行里的引用：- 文字 [id]「原句」 行尾可以有批注
LIST_RE = re.compile(r'^\s*[-*]\s+')
CITE_RE = re.compile(r'\[([0-9a-fA-F]{6,16})\]\s*[「"](.+?)[」"]')
# 挂了 id 但没跟引号的
BARE_ID_RE = re.compile(r'\[([0-9a-fA-F]{6,16})\]')


def norm(s: str) -> str:
    """把空白全部去掉，再比对；换行/缩进/空格差异不算原文变化。"""
    return re.sub(r'\s+', '', s or '')


def load_adj(path: str) -> dict:
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    secs = data.get('sections')
    if not isinstance(secs, list):
        raise SystemExit(f'邻接表里没有 sections 数组：{path}')
    by_id = {}
    for s in secs:
        sid = s.get('id')
        if sid:
            by_id[str(sid)] = s
    return {'sections': secs, 'by_id': by_id, 'meta': {k: data.get(k) for k in ('generated_at', 'corpus', 'stats')}}


def parse_state(path: str):
    """返回 (显式条目, 疑似条目)。显式条目 = 带 [id]「原句」的判断。"""
    entries, partials = [], []
    with open(path, 'r', encoding='utf-8') as f:
        for lineno, line in enumerate(f, 1):
            if not LIST_RE.match(line):
                continue
            m = CITE_RE.search(line)
            if m:
                claim = LIST_RE.sub('', line, count=1)
                claim = CITE_RE.sub('', claim)
                claim = re.split(r'\s*←\s*', claim)[0].strip('　 \t')
                entries.append({
                    'line': lineno,
                    'claim': claim,
                    'id': m.group(1).lower(),
                    'quote': m.group(2).strip(),
                })
                continue
            bare = BARE_ID_RE.search(line)
            claim = LIST_RE.sub('', line, count=1)
            claim = re.split(r'\s*←\s*', claim)[0].strip('　 \t')
            if bare:
                partials.append({
                    'line': lineno, 'claim': claim, 'id': bare.group(1).lower(),
                    'reason': f'挂了 id 但没有「原句」，应为 [id]「原句」',
                })
            else:
                partials.append({
                    'line': lineno, 'claim': claim, 'id': '',
                    'reason': '没挂引用',
                })
    return entries, partials


def check(adj: dict, entry: dict) -> dict:
    sec = adj['by_id'].get(entry['id'])
    if sec is None:
        return {'status': 'BROKEN', 'reason': '邻接表里没有这个 section id',
                'section_title': None}
    text = sec.get('text') or ''
    if norm(entry['quote']) and norm(entry['quote']) in norm(text):
        return {'status': 'OK', 'reason': '', 'section_title': sec.get('title')}
    return {
        'status': 'CHANGED',
        'reason': '原句已不在该段原文里（文章改过或引文抄错）',
        'section_title': sec.get('title'),
        'current_head': text[:80].replace('\n', ' '),
    }


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser(description='状态页证据自检：引用还在不在、原文还对不对')
    ap.add_argument('state_page', help='状态页 markdown 路径')
    ap.add_argument('--adj', required=True, help='邻接表 JSON（calibrate.py 的产物）')
    ap.add_argument('--strict', action='store_true', help='「没挂引用」也算失败')
    ap.add_argument('--json', dest='json_out', help='把结果写成 JSON')
    args = ap.parse_args()

    try:
        adj = load_adj(args.adj)
    except (OSError, json.JSONDecodeError) as e:
        print(f'读邻接表失败：{e}', file=sys.stderr)
        return 2
    try:
        entries, partials = parse_state(args.state_page)
    except OSError as e:
        print(f'读状态页失败：{e}', file=sys.stderr)
        return 2

    results = []
    counts = {'OK': 0, 'BROKEN': 0, 'CHANGED': 0, 'NO_REF': 0}
    for e in entries:
        r = check(adj, e)
        r.update({'line': e['line'], 'claim': e['claim'], 'id': e['id'], 'quote': e['quote']})
        results.append(r)
        counts[r['status']] += 1

    # 没挂引用 / 挂得不对：算 NO_REF
    for p in partials:
        results.append({
            'status': 'NO_REF', 'line': p['line'], 'claim': p['claim'], 'id': p['id'],
            'quote': '', 'reason': p['reason'],
        })
        counts['NO_REF'] += 1

    print(f'状态页自检 · {args.state_page}')
    print(f'依据 · {args.adj}（{len(adj["sections"])} 段）')
    print()
    for r in results:
        tag = r['status']
        mark = {'OK': '[OK]', 'BROKEN': '[BROKEN]', 'CHANGED': '[CHANGED]', 'NO_REF': '[NO_REF]'}[tag]
        title = r.get('section_title') or '（未知段）'
        print(f'{mark} [{r["line"]}] {r["claim"][:60]}')
        print(f'    ↳ {r["id"]} · {title}')
        if r['status'] == 'OK':
            print('    ↳ 原句仍在，依据完整')
        elif r['status'] == 'BROKEN':
            print(f'    ↳ ✘ {r["reason"]}——引用断了，这条判断要么删、要么换依据')
        elif r['status'] == 'CHANGED':
            print(f'    ↳ ≠ {r["reason"]}')
            print(f'    ↳ 该段现在开头：{r.get("current_head", "")}')
            print('    ↳ 请人工复核：原文改的是什么意思、这条判断还成不成立')
        else:
            print(f'    ↳ ? {r["reason"]}')
        print()

    print('—— 统计 ——')
    print(f'有据 {counts["OK"]} / 断引用 {counts["BROKEN"]} / 原文变了 {counts["CHANGED"]} / 没挂引用 {counts["NO_REF"]}')
    print('说明：第 3 问（原句还支不支持这条判断）脚本不自动答，需人工或夜间模型复核。')

    if args.json_out:
        with open(args.json_out, 'w', encoding='utf-8') as f:
            json.dump({'state_page': args.state_page, 'adj': args.adj,
                       'counts': counts, 'results': results}, f, ensure_ascii=False, indent=2)
        print(f'结果已写入 {args.json_out}')

    bad = counts['BROKEN'] + counts['CHANGED'] + (counts['NO_REF'] if args.strict else 0)
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
