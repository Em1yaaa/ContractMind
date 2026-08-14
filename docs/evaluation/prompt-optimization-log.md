# Prompt 优化记录

| 版本 | 范围 | 原因 | 数据集 | 结果 |
|---|---|---|---|---|
| classification-v1 / extraction-v1 / risk-audit-v1 / graph-v1 | 统一审核 | 初始结构化正式版本 | 尚无独立评测集 | NOT_EVALUATED |
| chat-advice-v2 | 咨询 | 禁止伪造法条、案号和权威出处，无法确认时提示人工核验 | 安全回归测试 | 工程测试通过；非指标优化 |

后续只允许用 development set 优化；每次必须新建版本并记录前后指标。test set 在最终冻结前不得查看或参与优化。
