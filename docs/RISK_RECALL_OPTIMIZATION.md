# 风险召回优化记录（2026-11-03）

## 修改范围

本轮修改风险规则的语言变体识别、模型候选筛选、风险 Prompt、有限范围复核和本地 Provider 能力策略。PromptVersion 为 `v5-risk-recall`。

RiskMerger、canonical taxonomy、风险评分公式、OCR、Vision、数据库结构及 `/api/v1` 接口保持原有实现。没有更换模型、密钥、超时、初审批大小和并发设置。真实评测使用现有自托管模型，不调用云端 Qwen，不开启 Mock 降级。

## 规则和模型识别

- 保留每条企业规则的启用状态和合同类型范围；原有规则可直接生效，无须重写生产数据库中的规则数据。
- 支持无上限责任、任意终止、自行判断验收、既有知识产权转让、公开信息永久保密等语言变体；同时检查否定、背景权利保留及披露例外等保护条件。
- 自然日、工作日账期及比例在前的违约金先匹配现有企业正则，不改变自定义数值阈值。检测证据仍引用原句。违约金说明不再固定写50%，使用实际证据中的比例。
- 候选筛选同时考虑关键词、受限正则和风险维度。纯正则规则也可进入模型输入；输入保留原始关键词、正则及企业审核说明。规则是检查线索，不代表风险已经成立。
- 风险 Prompt 要求逐条款、逐维度检查多个独立风险，并区分正常保护条款；保留数字建议须有依据的约束。

## 有限范围复核

仅对已启用企业规则发现疑点、初审模型尚未识别该条款对应类型的候选，调用 `risk_recheck`。整体失衡等派生聚合类型不触发复核。输入包含目标条款、待检查维度及有限邻接上下文；模型可以返回空结果，不要求强制命中。

复核输出继续通过 Pydantic、逐字原文证据、实际条款定位和目标风险范围校验，然后进入原有 RiskMerger。错误及超过复核上限的候选以 warning 保留，不能显示为已完整审核。

默认设置：

```dotenv
LLM_RISK_RECHECK_ENABLED=true
LLM_RISK_RECHECK_MAX_BATCHES=2
LLM_RISK_RECHECK_MAX_CLAUSES=3
```

复核请求连同上下文也受 `LLM_RISK_BATCH_MAX_CHARS` 约束；过长候选不强行截断后认定。现有并发上限保持不变。正常条款没有相应疑点时不增加复核调用。额外调用可能增加耗时，必须以实测记录说明，不能预先承诺性能不变。

## 本地模型兼容策略

```dotenv
LOCAL_LLM_SUPPORTS_JSON=false
LOCAL_LLM_RISK_ENABLE_THINKING=false
```

两项为本地 Provider 的独立默认配置，不改变云端 Qwen 的强制 JSON 和风险 Thinking 策略。

`LOCAL_LLM_SUPPORTS_JSON=false` 表示不发送服务端强制 `response_format`，仍要求 JSON 文本并通过原有 Pydantic 校验及结构修复。`LOCAL_LLM_RISK_ENABLE_THINKING=false` 防止本轮观察到的推理内容耗尽输出预算。该选项与模型是否具有思考能力分别配置；本地 Provider 当前不宣称独立 reasoning token 预算已在服务器生效，启用前需校验服务端实际支持情况。

源码修复阶段没有修改实际 `.env`、Qwen API Key 和MySQL结构。用户确认运行目录后，切换阶段仅将本机 `.env` 中的APP_PORT、FRONTEND_PORT分别设为8001、5174，并补充5174的CORS来源；密钥和数据库连接保持原值。新服务已从fwwb目录启动并加载默认值，按原有机制登记新PromptVersion元数据，保留旧版本记录。

## 验证和证据

- Mock 回归覆盖语言变体、保护性条款、自定义数值阈值、纯正则候选、证据与目标范围检查、调用数和字符预算、失败可见性、本地与云端策略隔离。
- 36份真实模型回归使用与基线字节一致的合同、标注及企业规则快照，分别输出初审模型、复核后模型和规则混合结果。
- 另建20条构造对照（10正、10负），在本轮实现完成后、调用模型前冻结，给定合同类型，仅验证风险任务。不是独立法务盲测，不用于宣称真实业务准确率。
- 历史基线：`evaluation/results/local-live-20261103-compatible/`。
- 本轮完整回归：`evaluation/results/local-live-20261103-recall-final/`。
- 新构造对照：`evaluation/results/local-recall-controls-20261103/`。

每次评测独立保存预测、失败、耗时、哈希和模型来源；结果数据保存在隔离目录，LLM日志使用隔离SQLite，不写入生产业务数据库。正式数值以各目录完成后的 `summary.json` 和 `REPORT.md` 为准。

仅复算已有预测、不调用模型：

```powershell
.\.venv\Scripts\python.exe evaluation/live_local_benchmark.py --run-id local-live-20261103-recall-final --score-only
```

## 运行目录切换已完成

当前前端：http://127.0.0.1:5174；后端：http://127.0.0.1:8001。两项服务均由D:/Code/workspace/fwwb/ContractMind/scripts中的启动脚本管理。原D:/Code/workspace/ContractMind目录文件保留，仅停止其旧服务。

切换前核对111份合同文件、54份页面文件、93份裁图及158份报告，文件名和SHA-256全部一致；没有迁移、覆盖或删除合同。切换前无进行中的审核。管理员及审核员登录、前端代理、新版Prompt、CORS、已存合同下载及真实本地模型调用均通过。运行切换记录见storage/temp/runtime-switch-20261103.json。
