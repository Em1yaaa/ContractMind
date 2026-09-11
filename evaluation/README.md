# 合成演示与独立数据评测

`ground_truth.json` 是人工按生成器预期内容编写的合成标注，非生产真实数据。
`predictions.json` 必须由实际运行产生，`evaluation_result.json` 为程序计算结果。

运行整个 Mock 审核后评测：`python -m app.scripts.evaluate_demo`。需先迁移、seed、生成 Demo，且必须 Mock + Vision none，不发生真实 API 消费。运行记录关联 ReviewTask、Prompt 版本和 Feedback 快照。

比较已有数据（JSON / JSONL）：

```powershell
.\.venv\Scripts\python.exe evaluation/evaluate.py --ground-truth evaluation/ground_truth.json --predictions evaluation/predictions.json --output evaluation/evaluation_result.json --synthetic
```

每条记录为：`{"id":"unique-id","contract_type":"PURCHASE","elements":{"party_a":"甲公司","amount":"100000"},"risks":["UNLIMITED_LIABILITY"]}`。

分类为单标签 Accuracy；要素在 Ground Truth 明确标注字段范围内按归一化值精确匹配（null 表示确认不存在）；风险按合同内风险类型集合微平均。缺失预测算漏报。额外预测 ID 单列报告。分母为零返回 0。缺失条款与视觉候选不混入文本风险指标。

真实脱敏专家标注集应独立于训练/规则开发集。当前合成数据与规则开发存在重叠，不能证明 A24 的真实业务指标。本项目当前未进行模型训练或微调。
