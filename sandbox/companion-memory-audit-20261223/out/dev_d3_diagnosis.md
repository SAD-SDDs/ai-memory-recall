# D3 dev 诊断：top / accepted 的 rare token 来源、gate_channel、content_matched、rank

合成/匿名 dev 集；仅机制迭代；官方阈值未改。

## 变体 B

| qid | expected | verdict | accepted_channel | top id (rank) | top gate/rare/content | accepted id (rank) | accepted gate/rare/content |
|---|---|---|---|---|---|---|---|
| dev-neg-1 | support | SUPPORT | rare | dev#1 (1) rare rare=[现在,住在] cm=5 | dev#1 (1) rare rare=[现在,住在] cm=5 |
| dev-neg-2 | insufficient | INSUFFICIENT | - | - (-) - rare=[] cm=0 | - (-) - rare=[] cm=0 |
| dev-neg-3 | insufficient | INSUFFICIENT | - | dev#2 (1) - rare=[旧木,木箱] cm=2 | - (-) - rare=[] cm=0 |
| dev-unit-1 | support | SUPPORT | rare | dev#3 (1) rare rare=[展厅,厅入,入口,口宽,宽度] cm=5 | dev#3 (1) rare rare=[展厅,厅入,入口,口宽,宽度] cm=5 |
| dev-unit-2 | support | SUPPORT | rare | dev#3 (1) rare rare=[展厅,厅入,入口,口宽,宽度] cm=5 | dev#3 (1) rare rare=[展厅,厅入,入口,口宽,宽度] cm=5 |
| dev-alias-1 | support | INSUFFICIENT | - | dev#5 (1) - rare=[] cm=2 | - (-) - rare=[] cm=0 |
| dev-alias-2 | support | INSUFFICIENT | - | dev#5 (1) - rare=[还回] cm=5 | - (-) - rare=[] cm=0 |
| dev-multi-1 | support | SUPPORT | strong_cjk | dev#7 (1) strong_cjk rare=[] cm=18 | dev#7 (1) strong_cjk rare=[] cm=18 |
| dev-multi-2 | support | SUPPORT | rare | dev#7 (1) rare rare=[开会] cm=10 | dev#7 (1) rare rare=[开会] cm=10 |
| dev-syn-1 | support | INSUFFICIENT | - | dev#9 (1) - rare=[月项,项目,目奖] cm=3 | - (-) - rare=[] cm=0 |
| dev-syn-2 | support | INSUFFICIENT | - | dev#10 (1) - rare=[月写,写稿] cm=2 | - (-) - rare=[] cm=0 |
| dev-long-1 | support | INSUFFICIENT | - | dev#11 (1) - rare=[devkey992] cm=1 | - (-) - rare=[] cm=0 |
| dev-long-2 | support | INSUFFICIENT | - | dev#1 (1) - rare=[] cm=2 | - (-) - rare=[] cm=0 |
| dev-multi-3 | support | SUPPORT | rare | dev#21 (1) - rare=[] cm=7 | dev#22 (2) rare rare=[devrare77] cm=8 |

## 变体 C

| qid | expected | verdict | accepted_channel | top id (rank) | top gate/rare/content | accepted id (rank) | accepted gate/rare/content |
|---|---|---|---|---|---|---|---|
| dev-neg-1 | support | SUPPORT | rare | dev#1 (1) rare rare=[现在,住在] cm=5 | dev#1 (1) rare rare=[现在,住在] cm=5 |
| dev-neg-2 | insufficient | INSUFFICIENT | - | - (-) - rare=[] cm=0 | - (-) - rare=[] cm=0 |
| dev-neg-3 | insufficient | INSUFFICIENT | - | dev#2 (1) - rare=[旧木,木箱] cm=2 | - (-) - rare=[] cm=0 |
| dev-unit-1 | support | SUPPORT | rare | dev#3 (1) rare rare=[展厅,厅入,入口,口宽,宽度] cm=5 | dev#3 (1) rare rare=[展厅,厅入,入口,口宽,宽度] cm=5 |
| dev-unit-2 | support | SUPPORT | rare | dev#3 (1) rare rare=[展厅,厅入,入口,口宽,宽度] cm=5 | dev#3 (1) rare rare=[展厅,厅入,入口,口宽,宽度] cm=5 |
| dev-alias-1 | support | INSUFFICIENT | - | dev#5 (1) - rare=[] cm=2 | - (-) - rare=[] cm=0 |
| dev-alias-2 | support | INSUFFICIENT | - | dev#5 (1) - rare=[还回] cm=5 | - (-) - rare=[] cm=0 |
| dev-multi-1 | support | SUPPORT | strong_cjk | dev#7 (1) strong_cjk rare=[] cm=18 | dev#7 (1) strong_cjk rare=[] cm=18 |
| dev-multi-2 | support | SUPPORT | rare | dev#7 (1) rare rare=[开会] cm=10 | dev#7 (1) rare rare=[开会] cm=10 |
| dev-syn-1 | support | INSUFFICIENT | - | dev#9 (1) - rare=[月项,项目,目奖] cm=3 | - (-) - rare=[] cm=0 |
| dev-syn-2 | support | INSUFFICIENT | - | dev#10 (1) - rare=[月写,写稿] cm=2 | - (-) - rare=[] cm=0 |
| dev-long-1 | support | INSUFFICIENT | - | dev#11 (1) - rare=[devkey992] cm=1 | - (-) - rare=[] cm=0 |
| dev-long-2 | support | INSUFFICIENT | - | dev#1 (1) - rare=[] cm=2 | - (-) - rare=[] cm=0 |
| dev-multi-3 | support | SUPPORT | rare | dev#21 (1) - rare=[] cm=7 | dev#22 (2) rare rare=[devrare77] cm=8 |

