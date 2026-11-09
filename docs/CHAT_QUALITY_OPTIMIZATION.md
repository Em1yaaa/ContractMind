# 多轮合同问答与条款修改优化

日期：2026-11-03。前端入口：AI 合同助手、合同详情 → AI 助手。

## 使用方式

1. 合同完成审核后，在助手中选择该合同，或从风险卡片点击咨询。
2. 查事实：例如“合同双方是谁？付款触发条件和期限是什么？”；助手从原条款、要素及证据作答，缺少信息时说明。
3. 问风险：例如“第二条为什么有风险？如果我是乙方，有什么影响？”。
4. 问方案：例如“站在乙方角度，第二条应该如何修改？先给协商意见”。
5. 直接改写：例如“将第二条违约责任上限改为合同金额的20%，其他内容保留”。会显示原条款、完整建议条款、改动和理由。
6. 继续修改：例如“保留这版的其他内容，再改为25%”。以该条款最新草稿继续修改，原文栏始终引用真实合同。
7. 换条款：例如“现在修改第一条，将付款期限改为15个工作日，验收和发票条件保留”。
8. 可复制建议条款；建议稿不直接覆盖上传文件，也不自动重算风险分数。采用修改后，应另行确认合同并重新审核。

## 实现要点

- 检索：识别条款编号（含第十二条/第12条）、常见主题和最近修改对象。专门处理引用合同金额时同时出现“前言”和“责任条款”的情况，追问优先跟随实际修改条款。
- 上下文：读取当前审核版本最多24条历史消息，传入最近12条正文；独立传入相关条款的最新建议稿。最多提供8条原条款，原文总预算24000字符，超出时显式标记片段，不能以片段生成整条替换稿。
- 事实与风险：保留要素来源，提供风险证据、等级分布、标准差异及缺失提示，避免只取前8个要素或只取恰好有条款编号的风险。
- 编辑约束：本轮明确指令覆盖同事项的旧指令，其他约定应保留；切换主题时不沿用其他条款的修改条件。用户提供的20%等数字可以正常使用。
- 校验：引用必须属于已提供原文的条款；修改原文必须对应完整真实条款；核对指定比例、金额和期限。限制回答和建议稿中的无依据数值，支持常见百分比、金额和期限的等值写法及可验证的比例金额计算。
- 失败处理：结构校验及证据/编辑校验失败均有界修复；字符串引号错误使用针对性提示重新生成，不猜测修复合同内容。最终校验失败时不保存不可靠的对话建议，前端保留问题供修改重试。对象不清时先澄清。
- 版本：历史上下文按当前审核版本隔离；浏览器可携带审核版本，版本不一致返回409；生成过程中发生重审也拒绝保存。接口原有调用仍可省略版本参数。
- Prompt：问答独立版本为 `v6.1-chat-grounded`；审核任务和风险 Prompt 继续使用原 `v5-risk-recall`，历史版本记录保留。

## 修改文件

| 文件 | 用途 |
|---|---|
| `backend/app/services/context.py` | 检索、完整原文、历史与草稿上下文 |
| `backend/app/services/chat_grounding.py` | 原文、引用与数值指令校验 |
| `backend/app/services/chat.py` | 对话编排、有界纠正、审核版本检查 |
| `backend/app/llm/prompts/contract_chat.py` | 分场景问答、编辑、立场和数值约束 |
| `backend/app/llm/prompts/__init__.py` | 独立问答 Prompt 版本 |
| `backend/app/llm/service.py` | 按任务记录版本；问答 JSON 引号修复提示 |
| `backend/app/scripts/seed.py` | 注册独立 Prompt 版本 |
| `backend/app/schemas/domain.py` | 结构化回复约束、可选审核版本、空白输入校验 |
| `backend/app/api/chats.py` | 校验浏览器提交的审核版本 |
| `frontend/src/components/ContractChat.vue` | 待发问题、理由、复制、失败保留输入 |
| `frontend/src/views/ChatView.vue` | 传递所选合同审核版本 |
| `frontend/src/views/ContractDetailView.vue` | 传递详情审核版本 |
| `frontend/src/assets/review.css` | 建议条款换行和复制按钮 |
| `backend/tests/test_contract_chat.py` | 多轮、数值、原文、隔离、格式修复等回归 |
| `frontend/tests/contract-chat.spec.ts` | 对话等待、修改草稿、错误重试、切换合同 |
| `evaluation/chat_quality.py` | 显式开启的真实本地模型合成场景检查 |

## 验证与边界

交付检查结果：

| 检查 | 结果 |
|---|---|
| Ruff | 通过 |
| Pytest 全量 | 164通过，0失败（含 Mock API 审核、问答和报告流程） |
| Playwright 定向回归 | 12通过，0失败（对话2项、模型切换10项，拦截API，不调用真实模型） |
| TypeScript type-check / Vite build | 均通过；保留现有大型依赖分包提示 |
| 真实本地模型重点场景 | 4项通过：协商意见、20%改写、继续改为25%、切换到付款条款 |
| 服务检查 | 8001 / 5174正常，默认local；注册Prompt哈希与当前源码一致 |

真实模型最终记录：`evaluation/results/chat-local-20261103-173447/result.json`。使用 `Qwen3.8-27B-NVFP4`、`v6.1-chat-grounded`，模型及格式纠正调用均经 `LLMService`。这是小样本场景验证，不是“模型准确率100%”。原合同未被修改，正式业务数据库未写入合成验证数据。服务端可能有较长排队或生成耗时，逐轮时间保存在结果中。

自动化测试使用 Mock 和隔离 SQLite，阻断真实模型网络调用。浏览器测试通过拦截 API 使用模拟数据。真实本地模型检查独立运行，不属于 pytest，不写入正式业务数据库，不调用云端 Qwen。

验证命令：

```powershell
.\.venv\Scripts\python.exe -m ruff check backend evaluation --exclude evaluation/results
.\.venv\Scripts\python.exe -m pytest backend/tests --junitxml=docs/verification/pytest-chat.xml -q
cd frontend
npm.cmd run type-check
npm.cmd run build
$env:FRONTEND_URL='http://127.0.0.1:5174'
npx.cmd playwright test tests/contract-chat.spec.ts tests/model-switching.spec.ts
```

单独检查真实本地模型（需要已配置 local Provider）：

```powershell
.\.venv\Scripts\python.exe evaluation/chat_quality.py --allow-real-llm --focused
```

模型验证使用虚构企业和合成合同。它检查协商意见、20%→25%连续修改、切换付款条款等行为，不代表真实企业合同的总体准确率或法律效力。

开发验证中曾出现未转义引号导致的 JSON 失败，因此保留显式失败和有界纠正机制；模型及网络仍可能异常。数字与引用校验不能替代完整的语义及法律审查。

本轮不改变 MySQL 结构、审核评分、RiskMerger、OCR、Vision，也不改变模型密钥或云端/本地切换策略；未执行 Git 操作。
