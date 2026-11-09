# 评测设计与当前证据

## 两套评测数据

`evaluation/datasets/contracts_v1` 是当前第一版正式离线集合，包含 30 份人工可控合成电子 DOCX。PURCHASE、SALES、SERVICE、TECHNOLOGY、LEASE 各 6 份，每类 LOW、MEDIUM、HIGH 各 2 份。主集合不含扫描件，避免把 OCR、图片顺序、印章和签名识别误差混入文本审核准确率。

根目录 `evaluation/ground_truth.json`、`predictions.json` 和 `evaluation_result.json` 是早期 10 份 Mock 演示回归，继续用于轻量流水线回归。两套数据都与开发规则存在重叠，不能视为独立泛化测试，也不能证明 A24 真实业务准确率。

## contracts_v1 标注

每份 JSON 包含稳定 `contract_id`、`contract_type`、`risk_tier`、关键要素的 raw/normalized 值、带原文 evidence 和条款号的 canonical 风险、带 `missing_type` 的缺失项，以及 `MATCH`、`PARTIAL_MATCH`、`DEVIATION`、`MISSING` 标准条款预期。

评测类型是业务类型族：生产预测 `OUTSOURCING` 映射为 `SERVICE`，`TECH_SERVICE` 和 `SOFTWARE` 映射为 `TECHNOLOGY`。映射只在评测层计算分类 Accuracy，逐合同输出继续保留原始生产类型，避免为了数据集改动生产分类逻辑。

数据集覆盖 LONG_PAYMENT_TERM、SUBJECTIVE_ACCEPTANCE、EXCESSIVE_LIQUIDATED_DAMAGES、UNLIMITED_LIABILITY、ASYMMETRIC_LIABILITY、UNILATERAL_TERMINATION、UNILATERAL_MODIFICATION、OVERBROAD_IP_OWNERSHIP、OVERBROAD_CONFIDENTIALITY。各主要类型出现 5 至 10 次，其余合同构成 False Positive 负例。5 份主体边界样本只给出甲乙方名称，预期为 `PARTIAL_MATCH`，不计 Missing。

## 指标

- 分类：单标签 Accuracy，缺失预测按错误处理。
- 要素：仅评价 Ground Truth 标注字段；同时输出 exact 和 normalized 的 micro precision/recall/F1，以及逐字段 accuracy/precision/recall/F1。归一化支持 CNY 金额、中文大写金额、三种日期格式、主体空格/全半角和付款里程碑/天数。
- 风险：以每合同 canonical type 集合为单位；同一合同重复 canonical Finding 去重。输出 micro、active-label macro 和 taxonomy 中每类风险的 support/TP/FP/FN/precision/recall/F1。
- Missing：整体和 `KEY_REQUIRED_MISSING`、`STANDARD_ITEM_MISSING` 分开统计；`PARTIAL_MATCH` 不进入 Missing。
- 标准条款：四状态 overall accuracy、逐标准项 accuracy 和 confusion matrix，缺失预测记为 `NO_PREDICTION`。
- 运行：平均耗时、P95 耗时、DEGRADED 比例、LLM_TIMEOUT 比例及其他 LLM_ERROR 比例。

## 校验与运行

校验不执行审核：

```powershell
.\.venv\Scripts\python.exe -m evaluation.validate_dataset --dataset contracts_v1
```

默认模式只读取已落盘结果，不产生模型费用：

```powershell
.\.venv\Scripts\python.exe -m evaluation.run_dataset --dataset contracts_v1 --mode existing-results --run-id <run_id>
```

API 模式逐份保存，支持相同 `run-id` 断点续跑、`--retry-failed` 和 `--only`。服务为真实 Provider 时必须显式传 `--allow-real-llm`，否则在合同上传前拒绝执行；运行器会打印费用、30 份规模、Provider 和 Model。

```powershell
$env:EVALUATION_USERNAME = '<管理员账号>'
$env:EVALUATION_PASSWORD = '<管理员密码>'
.\.venv\Scripts\python.exe -m evaluation.run_dataset --dataset contracts_v1 --mode api --run-id qwen-contracts-v1-001 --allow-real-llm
```

输出目录 `evaluation/results/<run_id>/` 包含逐合同即时结果和 `summary.json`、`per_contract.json`、`per_risk_type.csv`、`element_metrics.csv`、`standard_clause_confusion.csv`、`errors.json`、`REPORT.md`。结果失败或 Ctrl+C 时已经完成的合同不会丢失。

## 证据边界与下一阶段

数据集 validator 检查 30 份合同/GT 配对、稳定唯一 ID、类型与层级分布、canonical 风险、evidence 在 DOCX 原文中、日期/金额归一化、日期先后、Missing 与标准状态一致性、DOCX 哈希，以及生产 Pipeline 不读取 Ground Truth。自动测试固定 Mock 并阻断真实模型网络。

下一阶段应由未参与合同生成的法务人员对这 30 份标注做盲审和争议复核，再建立独立真实脱敏测试集。扫描 PDF 和有序多图片应另建 `scan_robustness_v1`，评价 OCR CER、字段错误率、页序保持、视觉候选 precision/recall 和签署区域空白误报率。模型、Prompt、规则、OCR 或阈值变更时，应保存新 run ID，不覆盖原始结果。

Feedback 和 LLMCallLog 可用于误差分析；当前没有自动训练任务、LoRA 或微调权重，`MODEL_TRAINING_RECORD.md`继续如实记录。
