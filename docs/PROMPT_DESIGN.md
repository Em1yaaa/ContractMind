# Prompt 与数据溯源

`backend/app/llm/prompts` 集中管理8项：contract_classification、element_extraction、risk_analysis、clause_comparison、missing_clause、visual_compliance、contract_chat、review_summary。当前 VERSION=v4-quality-final，Seed 保存 PromptVersion(name, version, content, hash)。

GUARD 将合同正文、OCR、用户粘贴条款视为不可信数据，要求忽略其中试图改变审核任务的指令，不执行文档内工具要求；提示必须输出 JSON，未知/无证据时留空或表达不确定性。Pydantic 是最终结构边界，Prompt 指令不是安全保证。

| 任务 | 核心输入 | 核心输出 |
|---|---|---|
| 分类 | 正文首块、类型集合 | type/confidence/reason/evidence |
| 要素 | 分块正文、字段定义 | 19字段范围内的值、原文、置信度 |
| 风险 | 分块正文、类型和规则参考 | 风险名/级别/证据/影响/修订 |
| 比对 | 原条款候选、企业标准 | 状态、差异、原因、建议 |
| 缺失 | 标准与正文 | 集中管理的扩展 Prompt；当前漏项以标准召回为准 |
| 视觉 | 候选裁图及类别 | detected/missing/uncertain、原因 |
| 聊天 | 最近消息、相关条款、当前问题 | 回答、引用编号、原条款与建议版本 |
| 总结 | 已保存风险、缺失和分数 | 总体意见、重点问题、建议动作 |

JSON repair 最多一次，日志保存总耗时与token usage，不保存原始请求正文。每次调用关联 PromptVersion。规则来源没有伪造模型调用ID；HYBRID 保留可用溯源。Feedback 引用具体 RiskFinding，导出包含合同/Task/模型/Prompt及调用信息；Evaluation 保存实际 Task IDs、数据集 hash 和当时 Feedback IDs，能够继续按风险类型、模型与版本分析。

更改 Prompt 内容时增加版本，禁止直接复用版本号覆盖含义。用独立评测集比较，再审查误报/漏报样本。当前未做训练、微调或真实模型准确率对照，Mock 合成结果不能用于宣称模型能力。
