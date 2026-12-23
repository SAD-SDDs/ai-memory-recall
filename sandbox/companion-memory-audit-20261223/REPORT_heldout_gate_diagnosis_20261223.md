# Held-out gate diagnosis (2026-12-23)

Scope: read-only diagnosis of the frozen held-out set. No threshold, production, frozen archive, or recall code was modified.

## Frozen inputs

- `data/heldout_segments.json`: sha256 `45917ea0caa348d70a1607c71cfbfed6f20ff04bf38331cd2246460fb2511776`
- `data/heldout_queries.json`: sha256 `faf5b07409a1a0b4be0d93477f5e30ff27a0ef69bdd9fd2ca3cda349abcf1482`
- Baseline `out/heldout_abc.json`: sha256 `4ee7794807384d779d332aa172dc05573d003a300aa6d9e5c2ca10e084d7fb5c`
- Gate diagnosis `out/heldout_gate_diagnosis.json`: sha256 `97509c5e133d094357e3731cf4eaa5b3360f52edeb3b9998c285fddae1725ea6`
- Verification: 39/39 manual gate reconstructions match the real A/B/C search results (0 mismatches).

## Result

The held-out result stands: A has 4/11 support correct (plus one false SUPPORT on the 2 insufficient queries), while B and C have 0/11 support correct. B/C are **not** production-ready. This diagnosis identifies which gate caused each change and separates lexical ceiling from a gate bug.

Earlier baseline: A false SUPPORT 1/2; B/C false SUPPORT 0/2 but false refusal 11/11; C raw/verdict provenance path itself is verified by integration tests (20/20 sandbox + 4/4 integration), but it inherits B's gate behavior on held-out.

## Where B differs from A

### 1) A accepted support questions rejected by B/C

| query | A | B | failing gate(s) |
|---|---:|---:|---|
| hn-neg-1 support | score 1, cov 1 | score 1, cov 0.2352 | `pureCjkStrong` (cov>=0.7 and score>=0.8) + `coverageGate` (cov>=0.35) |
| hn-unit-1 support | score 1, cov 0.8 | score 1, cov 0.5107 | `pureCjkStrong` only (coverageGate passes) |
| hn-multi-1 support | score 1, cov 0.935, rareHit=true | score 1, cov 0.8562 | `rareGate` (top-entry rareHit=false) |
| hn-multi-2 support | score 1, cov 0.9006 | score 1, cov 0.5287 | `pureCjkStrong` |

The same changed denominator also blocks the false SUPPORT on insufficient `hn-neg-3` (A cov 1 → B cov 0.2774), which is the intended direction but shows the coverage change is not support-preserving.

### 2) Why coverage dropped: denominator inflation from overlapping CJK bigrams

B counts every cue token in the coverage denominator, including tokens with `df=0` (idf 3.7377 each) and tokens whose postings exist but were excluded from `scoreNorm` by `maxDfRatio`. Because Chinese text is tokenized into overlapping bigrams, normal phrases produce many missing/question-fragment bigrams:

- hn-neg-1: denom 6.8955 → 29.3215; 6 missing bigrams (`我现/在还/还每/天喝/喝咖/啡吗`) each idf 3.7377.
- hn-unit-1: 13.1953 → 20.6706; missing `是多/多少`.
- hn-multi-1: 40.6108 → 44.3484; missing `楼谁`.
- hn-multi-2: 26.5604 → 45.2488; 5 missing bigrams.
- hn-alias-1: 10.6412 → 36.8048; 7 missing bigrams, some are question-function fragments.

This is a gate-setting/meaning issue, not just “an old denominator bug”. The old denominator was also too generous (it ignored missing words), but changing the denominator without changing/justifying the 0.7 `pureCjkStrong` and 0.35 `coverageGate` rules turns almost every natural Chinese question into a refusal. **Do not fix by lowering thresholds to fit these 20 synthetic queries.**

### 3) Rare-hit semantics

hn-multi-1 is the one A-accepted support rejected by the `rareGate` alone: A's global `rareHit` was true, but B's top-entry-specific `rareHit` was false. The strict top-entry rule is semantically coherent (a global rare token in another entry should not make this entry strong), but in this case it rejects a gold-support hit. This is a separate failure from the denominator change.

### 4) Cases A already rejected (lexical ceiling)

- hn-neg-2 (insufficient) and hn-unit-2, hn-alias-1/2, hn-syn-1/2: rejected by A and B/C. Alias/synonym queries share only common bigrams with the gold entry (e.g. alias1 matched only 周五/放回/回工/工具/具箱; syn1 matched only 上个/个月), so lexical hit is genuinely partial. These need a semantic/evidence-judge layer, not lower lexical thresholds.
- hn-long-1: score 0.1981 < `minScore` 0.32 even though the unique `longtail778` token is present; the long entry's length-normalized BM25 score is low, and B coverage is 0.2609. The 600-token cap also hides the tail.
- hn-long-2: A cov 0.2534 / B cov 0.2431, failing coverage; raw accepted=false, so `UNREAD` is not triggered (C provenance path correctly stays INSUFFICIENT here). Head-side long-tail fact is not retrieved by the keyword score.

## What is proven / what is not

- Proven: C's provenance plumbing works where raw accepted+truncated occurs (integration fixture). Held-out itself produced no UNREAD case because the long-tail query was rejected before acceptance.
- Proven: B's denominator fix exposes a major gate calibration problem (support refusal 11/11); rareHit top-entry change adds one distinct live failure.
- Not proven: any threshold value generalizes; held-out has only 20 synthetic segments and is not real user memory. False CONFLICT N/A here (no conflict labels in this benchmark).
- Production and frozen `runs/round1-3` remain untouched.

## Dev set (for next iteration, not for this held-out)

Created separate synthetic dev set: `data/build_dev.mjs` → `data/dev_segments.json` (20 segments, sha256 `21b5dc0c0971e2e8bf2de742e4ca352d92a464c0e8c7947a2ba39209d6e80eea`) and `data/dev_queries.json` (13 queries: 11 support + 2 insufficient, sha256 `74141c9489aa879cecf8c1da06b2a8537e1a508162bbafec9664cbe4626f128e`). Held-out is frozen; mechanism changes should be designed and diagnosed on dev, then re-run on held-out without retuning.

## Expected risks by category before any mechanism change

| category | expected risk |
|---|---|
| negation | Removing missing-bigram coverage or lowering gates may increase false SUPPORT on negated questions; the gate must not be loosened globally. |
| unit | Lexical matching cannot distinguish `2.8 米` from `2.8 厘米`; lowering thresholds would accept wrong-unit answers. |
| entity_alias | Lexical layer has no alias bridge; lowering thresholds creates partial-match false positives without solving the alias gap. |
| multi_clause | Denominator change and top-entry `rareHit` fix pull in opposite directions on subclause disambiguation; must keep top-entry semantics and avoid global-rare leaks. |
| chinese_synonym | Word-level BM25 cannot close synonym gaps; a semantic/evidence-judge layer must carry this with explicit INSUFFICIENT, not lexical threshold tuning. |
| long_tail | 600-token truncation and length normalization require structural handling (provenance/sectioning); provenance alone cannot retrieve unaccepted head/tail facts. |

## Awaiting direction

No mechanism change is proposed as final yet. Minimum fix directions to review (not implemented): separate question-function/bigram-fragment mass from coverage denominator rather than blindly counting every overlapping bigram as a missing content token; keep the old coverage semantics explicit? Or adopt a different coverage denominator grounded in content tokens / stopword removal; decide whether top-entry rareHit is retained (it is semantically correct but needs evidence). All changes must show dev diagnostics and preserve held-out baseline.
