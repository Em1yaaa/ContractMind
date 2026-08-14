# 模型开发记录

## 当前正式路线

| 项目 | 当前值 |
|---|---|
| Provider | QwenApiProvider |
| 模型 | qwen-plus |
| 接入方式 | DashScope OpenAI-compatible API |
| 参数微调 | 未进行 |
| 本地模型/备用模型 | 无 |
| 输出约束 | response_format=json_object + 目标 Pydantic JSON Schema |
| 校验 | strict Pydantic、合同类型/风险/关系白名单、段落与条款 ID 校验 |
| 失败处理 | 未配置、认证、限流、超时、网络/上游、无效 JSON 明确错误码 |

## 已完成工程迭代

1. Provider 抽象与 `QWEN_API_ONLY` 路由，Key 为空时服务仍可启动并返回 `LLM_NOT_CONFIGURED`。
2. classification-v1、extraction-v1、risk-audit-v1、graph-v1、chat-advice-v2 版本化 Prompt；v2 明确禁止伪造法条、案号和权威出处。
3. 只选择标题、首段、关键词段和尾段，限制输入长度，不在日志记录合同全文。
4. Qwen 返回严格 JSON；结构无效返回 `QWEN_INVALID_JSON`，不接受未知枚举和越界证据。
5. 为真实模型补充响应模型 JSON Schema，减少字段缺失、额外字段和枚举漂移。
6. 模型调用日志关联 auditVersionId 和 attempt，记录模型、Prompt、耗时、token 与错误码，不记录输入全文。
7. 图谱或长合同请求建议 120 秒进程级超时；RabbitMQ 只进行有限重试。

## 测试策略

单元测试使用 httpx MockTransport，不依赖真实网络或真实 Key，覆盖成功、未配置、认证失败、限流、超时、网络失败、上游 5xx、未知枚举和 JSON Schema 提示。真实 Key 只用于人工端到端验证，不进入仓库与比赛包。

## 指标状态

| 指标 | 状态 | 原因 |
|---|---|---|
| 分类 Accuracy | NOT_EVALUATED | 尚未完成统一匿名标注集推理与统计 |
| 要素抽取 Precision/Recall/F1 | NOT_EVALUATED | 尚未完成字段级标注对齐 |
| 风险 Precision/Recall/F1 | NOT_EVALUATED | 尚未完成风险级人工复核 |

不得从单个演示合同、单元测试通过率或模型置信度推导上述指标。后续对比实验必须记录数据版本、Prompt 版本、模型版本、日期、错误案例和原始统计产物，并以 `docs/evaluation/final-metrics.json` 为唯一汇总入口。
