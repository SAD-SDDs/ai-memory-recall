# 冻结：删 threshold 僵尸参数（commit 060c328）

日期：2026-12-07
性质：**清理，不是优化**。删前删后行为完全一致，证明 threshold 从未参与过滤。成果是「少了一个会误导人的参数」，不是「判定更准了」。

## 改动

- 8 文件，21 insertions / 36 deletions，净删 15 行。
- `decide.py`：`_judge_single` / `judge` 签名去掉 threshold 位置参数；返回 dict 删 `"threshold"` 字段；main CLI 删 `--threshold` 参数与计算，显示行改「相似度下限」。
- 7 个调用文件（eval_three / eval_real_questions / eval_recall / selftest_acceptance / selftest_decide / selftest_p1 / selftest_claims）去掉 threshold 实参。
- 保留：`calibrate.py` 邻接表 stats 的 `thresholds` 字段名（数据字段，不是判定参数）。

## 删前 = 删后（基线，零行为变化）

| 测试 | 结果 |
|---|---|
| selftest_decide | 12/12 |
| selftest_acceptance | 22/22 |
| selftest_p1 | 5/5 |
| selftest_offset | 5 项 0 失败 |
| extract_evidence | 9/9 |
| eval_three 段级 | 判对 3/4、证据支持 0/3、拒答 6/6、串扰 2/8 |
| eval_three 句级 | 判对 4/4、证据支持 4/4、拒答 6/6、串扰 0/8 |
| eval_real_questions | 标题加权开 9/10、关 8/10 |

## 为什么删（证据链）

1. `threshold = max(0.05, nn_median*0.5) = max(0.05, 0.1718*0.5) = 0.0859` < `min_sim = 0.12`，永远被 min_sim 先拦，拦不到任何候选。
2. 8 个调用点传值五花八门（0.0 / 0.05 / 0.12 / 中位数一半），结果完全一致——接口有配置能力、实际无行为差异。
3. 删 15 行回归数字纹丝不动，第三条与前两条构成完整证据链。

## 遗留（下次从第一项开始）

- **fallback 先调查、后实现**（2026-12-07 GPT 修正的顺序）：先拿那道 fallback 让串扰 2/8→3/8 的串扰题做对照——存旧版候选池、存 fallback 版候选池，看正确证据是否被过滤掉、best match 是否变化。查清是「召回损失」还是「排序/判定问题」再决定：召回损失→修筛选规则；只是噪声抢第一→是候选排序或判定策略问题，不是 fallback 本身。原则：不能为实现历史设计承诺牺牲已验证的判定质量。当前状态=「已知设计限制，待重新设计」，不是「待补的 bug」。
- `max_lines` 改名 `max_sentences`（它限的是句子数不是原文行数，命名误导）：单独提交，不跟 fallback 混。
- 句级池接正式路径：先影子运行——段级正式判定不变，句级并行给结果、比差异；差异解释清楚后才切换。
