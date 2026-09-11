# 评测设计与当前证据

## 当前数据

没有真实合同数据集。`evaluation/ground_truth.json`/jsonl 为10份合成合同标注，5类型各正常/风险一份；字段覆盖甲乙方、金额、签署日、开始日、结束日共60项；5份风险样本每份10类风险。数据与规则开发存在重叠，不能视为独立泛化测试。

真实执行 `python -m app.scripts.evaluate_demo` 后生成 predictions.json 和 evaluation_result.json，并在 Evaluation 表保存数据集hash、样本数、provider/model/Prompt、Task IDs、Feedback IDs快照。UI 不预填指标，只展示数据库运行结果。演示评测限制 Mock + Vision none，避免误触真实模型费用。

## 指标

- 分类 Accuracy = 正确类型数 / 全部标注合同数。缺失预测算错误。
- 要素：只在 Ground Truth 明确标注范围内比较归一化后的精确值，微平均TP/FP/FN；错误值既是FP也是FN，缺失值为FN。不是实体跨度级NER指标。
- 风险：每合同风险类型集合微平均 precision/recall/F1，重复同类型不重复计数；缺失预测算FN。
- JSON与JSONL兼容，校验唯一ID；额外预测ID单列报告；分母为零返回0。视觉与缺失条款不混入文本风险指标。

当前实际合成回归：分类1.0、要素TP60/FP0/FN0、风险TP50/FP0/FN0，F1均1.0。这些是有限且与开发重叠的合成样本结果，**不能证明达到A24的真实业务门槛**。文件中的实际运行记录为准。

```powershell
.venv/Scripts/python.exe -m app.scripts.evaluate_demo
.venv/Scripts/python.exe evaluation/evaluate.py --ground-truth evaluation/ground_truth.json --predictions evaluation/predictions.json --output evaluation/evaluation_result.json --synthetic
```

CLI比较模式会覆盖所选输出文件；建议真实评测另起文件名。不要修改标注以追求分数。实际模型评测可先通过ReviewPipeline跑独立脱敏集合并按predictions结构导出，使用相同指标器计算，单独标注synthetic=false与模型版本。

## 下一阶段方法

建立独立专家标注集，按合同类型、电子/扫描质量、风险类型分层，训练/验证/测试隔离；双人标注争议复核。报告样本数、阈值、模型/Prompt、OCR版本、置信区间及失败案例。OCR另评CER/字段错误率；视觉另评候选precision/recall和签署区域空白误报率，不评“真假章准确率”。

Feedback和LLMCallLog为优化提供溯源，当前尚无自动训练任务、LoRA或微调权重；`MODEL_TRAINING_RECORD.md`如实记录。
