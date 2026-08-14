# Qwen API 比赛基线

唯一比赛模型路由为 `QWEN_API_ONLY / qwen_api`。调用链是 Vue → Spring Boot → FastAPI → Qwen API。API Key 只从环境变量读取；后端和前端均不接触 Key。

模型输出使用 JSON mode、Pydantic `extra=forbid`、枚举白名单、有限本地 JSON 修复、超时和最多两次重试。日志只记录 requestId、模型、Prompt 版本、耗时和 token 数，不记录合同全文。

基线能力：合同分类、五项关键要素、12 类风险、条款差异、图谱节点/关系和修改咨询。实际指标必须由 `evaluation/run_evaluation.py` 计算。
