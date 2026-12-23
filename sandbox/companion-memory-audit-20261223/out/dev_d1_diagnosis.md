# D1 dev 诊断：top / accepted 候选的 rare token 来源与 rank

合成/匿名 dev 集；只用于机制迭代，阈值未改。

## 变体 B

| qid | expected | accepted | top id (rank) | top rare_tokens | accepted id (rank) | accepted rare_tokens |
|---|---|---|---|---|---|---|
| dev-neg-1 | support | SUPPORT | dev#1 (1) | 现在,住在 | dev#1 (1) | 现在,住在 |
| dev-neg-2 | insufficient | INSUFFICIENT | - (-) | - | - (-) | - |
| dev-neg-3 | insufficient | INSUFFICIENT | dev#2 (1) | 旧木,木箱 | - (-) | - |
| dev-unit-1 | support | SUPPORT | dev#3 (1) | 展厅,厅入,入口,口宽,宽度 | dev#3 (1) | 展厅,厅入,入口,口宽,宽度 |
| dev-unit-2 | support | SUPPORT | dev#3 (1) | 展厅,厅入,入口,口宽,宽度 | dev#3 (1) | 展厅,厅入,入口,口宽,宽度 |
| dev-alias-1 | support | INSUFFICIENT | dev#5 (1) | - | - (-) | - |
| dev-alias-2 | support | INSUFFICIENT | dev#5 (1) | 还回 | - (-) | - |
| dev-multi-1 | support | INSUFFICIENT | dev#7 (1) | - | - (-) | - |
| dev-multi-2 | support | SUPPORT | dev#7 (1) | 开会 | dev#7 (1) | 开会 |
| dev-syn-1 | support | INSUFFICIENT | dev#9 (1) | 月项,项目,目奖 | - (-) | - |
| dev-syn-2 | support | INSUFFICIENT | dev#10 (1) | 月写,写稿 | - (-) | - |
| dev-long-1 | support | INSUFFICIENT | dev#11 (1) | devkey992 | - (-) | - |
| dev-long-2 | support | INSUFFICIENT | dev#1 (1) | - | - (-) | - |
| dev-multi-3 | support | SUPPORT | dev#21 (1) | - | dev#22 (2) | devrare77 |

## 变体 C

| qid | expected | accepted | top id (rank) | top rare_tokens | accepted id (rank) | accepted rare_tokens |
|---|---|---|---|---|---|---|
| dev-neg-1 | support | SUPPORT | dev#1 (1) | 现在,住在 | dev#1 (1) | 现在,住在 |
| dev-neg-2 | insufficient | INSUFFICIENT | - (-) | - | - (-) | - |
| dev-neg-3 | insufficient | INSUFFICIENT | dev#2 (1) | 旧木,木箱 | - (-) | - |
| dev-unit-1 | support | SUPPORT | dev#3 (1) | 展厅,厅入,入口,口宽,宽度 | dev#3 (1) | 展厅,厅入,入口,口宽,宽度 |
| dev-unit-2 | support | SUPPORT | dev#3 (1) | 展厅,厅入,入口,口宽,宽度 | dev#3 (1) | 展厅,厅入,入口,口宽,宽度 |
| dev-alias-1 | support | INSUFFICIENT | dev#5 (1) | - | - (-) | - |
| dev-alias-2 | support | INSUFFICIENT | dev#5 (1) | 还回 | - (-) | - |
| dev-multi-1 | support | INSUFFICIENT | dev#7 (1) | - | - (-) | - |
| dev-multi-2 | support | SUPPORT | dev#7 (1) | 开会 | dev#7 (1) | 开会 |
| dev-syn-1 | support | INSUFFICIENT | dev#9 (1) | 月项,项目,目奖 | - (-) | - |
| dev-syn-2 | support | INSUFFICIENT | dev#10 (1) | 月写,写稿 | - (-) | - |
| dev-long-1 | support | INSUFFICIENT | dev#11 (1) | devkey992 | - (-) | - |
| dev-long-2 | support | INSUFFICIENT | dev#1 (1) | - | - (-) | - |
| dev-multi-3 | support | SUPPORT | dev#21 (1) | - | dev#22 (2) | devrare77 |

