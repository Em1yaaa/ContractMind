# 最终指标状态

当前状态：`NOT_EVALUATED`。

第八阶段评测基础设施已完成：分类、要素和风险分别使用独立 gold `dataset.jsonl` 与 `predictions.jsonl`，空数据不会产生假 100%。运行 `ai-service\.venv\Scripts\python.exe -m evaluation.run_all` 可校验格式并生成结果。

项目已经提供可复现计算脚本，但仓库中没有真实合同、完整匿名标注集或带真实 Qwen Key 产生的比赛预测集。因此不能声称分类准确率、要素 F1、风险 Precision/Recall 已达到赛题阈值。

完成匿名标注并运行 `.\ai-service\.venv\Scripts\python.exe evaluation\run_evaluation.py` 后，以生成的 JSON 为唯一指标依据，再更新需求追踪矩阵。
