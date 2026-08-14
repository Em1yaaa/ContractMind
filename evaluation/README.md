# ContractMind 可复现评测

三个目录分别放置匿名化后的分类、要素抽取和风险识别结果。仓库不提交真实合同。

- `classification/results.jsonl`：每行至少含 `expectedType`、`predictedType`。
- `extraction/results.jsonl`：每行至少含 `expectedItems`、`predictedItems`，元素是规范化后的 `字段=值` 字符串。
- `risk/results.jsonl`：每行至少含 `expectedRisks`、`predictedRisks`，元素是风险类型编码。

运行：

```powershell
cd D:\Code\workspace\fwwb_ContractMind
.\ai-service\.venv\Scripts\python.exe evaluation\run_evaluation.py
```

任一数据集为空时脚本以 `NOT_EVALUATED` 退出，禁止生成或覆盖指标。
