# 合同审核离线评测

`datasets/contracts_v1` 是第一版正式离线评测集：30 份人工可控合成电子 DOCX，覆盖 PURCHASE、SALES、SERVICE、TECHNOLOGY、LEASE，每类 LOW、MEDIUM、HIGH 各 2 份。它适合工程回归和比赛材料准备，不代表真实合同准确率。

先校验数据集，不会启动审核或调用模型：

```powershell
.\.venv\Scripts\python.exe -m evaluation.validate_dataset --dataset contracts_v1
```

评测运行器默认只聚合已保存结果，不调用 API：

```powershell
.\.venv\Scripts\python.exe -m evaluation.run_dataset --dataset contracts_v1 --mode existing-results --run-id <run_id>
```

API 模式会逐份上传并审核，立即写入 `results/<run_id>/contracts/<contract_id>.json`。成功结果自动跳过；中断后用相同 `run-id` 继续；失败结果默认保留并跳过，可用 `--retry-failed` 重跑；`--only PUR-003,SAL-004` 可限制合同。

```powershell
$env:EVALUATION_USERNAME = '<管理员账号>'
$env:EVALUATION_PASSWORD = '<管理员密码>'
.\.venv\Scripts\python.exe -m evaluation.run_dataset --dataset contracts_v1 --mode api --run-id qwen-contracts-v1-001 --allow-real-llm
```

本地 API 使用真实 Provider 时，没有 `--allow-real-llm` 会在上传首份合同前拒绝执行。显式允许后会先打印数据集规模、Provider 和 Model 的费用警告。Mock Provider 无需该参数。自动测试阻断外部 HTTP，不能调用真实 Qwen。

每次聚合生成 `summary.json`、`per_contract.json`、`per_risk_type.csv`、`element_metrics.csv`、`standard_clause_confusion.csv`、`errors.json` 和 `REPORT.md`。指标包括合同分类、要素 exact/normalized、风险 micro/macro/per-type、两类 Missing、标准状态混淆矩阵、平均/P95 耗时、DEGRADED 和 LLM 错误率。

根目录旧的 `ground_truth.json`、`predictions.json` 和 `evaluation_result.json` 是早期 10 份 Mock 演示回归，仍可运行：

```powershell
.\.venv\Scripts\python.exe evaluation/evaluate.py --ground-truth evaluation/ground_truth.json --predictions evaluation/predictions.json --output evaluation/evaluation_result.json --synthetic
```

禁止修改标注来追求分数。Ground Truth 只允许评测工具读取；生产 Pipeline 不得依赖 `evaluation/datasets`。扫描件、OCR、印章和签名应放入后续独立的 `scan_robustness_v1`，不混入本数据集主指标。
