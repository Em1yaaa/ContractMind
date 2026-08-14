# Prompt 版本记录

| Prompt | 当前版本 | 输出结构 |
|---|---:|---|
| classification | classification-v1 | 类型、中文名、置信度、理由、定位证据 |
| extraction | extraction-v1 | 甲方、乙方、签署日期、金额、履行期限、争议解决 |
| risk_audit | risk-audit-v1 | 12 类风险、等级、依据、建议、标准条款差异 |
| graph | graph-v1 | 白名单节点和关系 |
| chat_advice | chat-advice-v1 | 摘要与逐条修改建议 |

版本由 `ai-service/app/llm/prompt_registry.py` 集中维护。修改 Prompt 时必须新增版本和评测记录，不得静默覆盖。
