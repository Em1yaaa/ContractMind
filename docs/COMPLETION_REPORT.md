# 项目完成报告

验证日期：2026-09-12。项目为 **SmartContractReview / 基于大模型的企业合同智能审核与风险预警系统**，界面品牌 ContractMind。代码直接位于当前 ContractMind 根目录，保留用户提供的 `参考资料/A24.docx`。

## 当前可用入口

| 项目 | 地址 / 配置 |
|---|---|
| 前端 | http://127.0.0.1:5173 |
| 后端 | http://127.0.0.1:8000 |
| Swagger / ReDoc | http://127.0.0.1:8000/docs / redoc |
| 健康检查 | http://127.0.0.1:8000/api/v1/health |
| 演示登录 | admin / Demo@2026! |
| 当前数据库 | MySQL（连接与健康检查正常） |
| 当前文本模型 | Qwen 兼容 Provider；自动测试固定 Mock |
| 当前 OCR | RapidOCR ONNX CPU正式主引擎；PaddleOCR保留为可选增强 |
| 当前视觉 | OpenCV候选检测，视觉大模型关闭 |

按用户最终要求使用5173和8000；复查时旧项目已停止，端口空闲。前后端由Windows启动脚本运行。演示库中保留开发/测试/评测创建的合成合同与历史记录，列表数量会随后续演示变化。

## 已完成的业务

文件上传与安全校验、DOCX段落/表格、电子/扫描/混合PDF、图片OCR、统一页坐标与原文框选；11种类型目录、5种合成类型演示、19项要素；19条初始风险政策、17条标准、规则+模型合并、标准召回/比对、required缺失、确定性评分；红章与签名区域候选；模型总结、两轮以上检索问答、原文/建议修订对照；HTML和中文PDF；人工反馈与JSON/JSONL导出。

完整Vue3工作台包含登录、Dashboard、上传、合同管理、详情6标签、规则库、标准库、合同助手、反馈、评测和系统设置。任务真实异步、阶段持久化、重审分版本；JWT撤销、过期、角色与资源归属校验；Prompt版本、调用元数据、评测Task/反馈溯源；46个OpenAPI路径。

模型业务只依赖LLMService；Qwen与Local用兼容Provider，支持超时/有限重试/结构修复/显式Mock回退。没有真实密钥写入代码或日志，没有用假文字代替OCR。

## 实际验证结果

| 检查 | 实际结果 | 证据 |
|---|---|---|
| Python依赖与import | 虚拟环境安装成功，pip check无冲突 | backend/requirements-lock.txt |
| Ruff | 通过 | verification/check.log |
| pytest | **93 passed，0失败**；2条第三方弃用提示 | verification/pytest.xml |
| TypeScript | vue-tsc通过 | verification/check.log |
| 生产构建 | Vite构建成功 | verification/frontend-build.log |
| 浏览器端到端 | **5 passed，0失败**，真实Edge浏览器；含有序多图上传和双页审核 | verification/playwright.json |
| SQLite API全链路 | DOCX、电子PDF、扫描PDF审核/报告/对话/反馈通过 | verification/api_smoke_sqlite.json |
| 全格式扩展验收 | DOCX、电子PDF、扫描PDF、PNG、JPG、混合PDF共6份全部通过 | verification/api_smoke_all_formats.json |
| MySQL8实际使用 | 隔离MySQL8.0.26迁移、中文数据、DOCX/PDF审核/报告/对话/反馈通过 | verification/api_smoke_mysql.json |
| OCR与候选 | 真实RapidOCR识别，扫描页有文本框、红章候选、签名不确定与空白区域 | API证据、ui-visual.png |
| PDF视觉检查 | 8页中文报告渲染检查，表格、分页、文字和裁图正常 | verification/ui-export-report.pdf、pdf-pages |
| Windows脚本 | PowerShell5.1安装后端/迁移/seed/生成Demo、启停/重启、统一检查实际运行 | scripts、verification/check.log |
| Docker | Compose配置检查通过；引擎未运行，未启动容器 | docker-compose.yml |

浏览器5项覆盖：多图自然排序/人工调序/双页审核；扫描文件至PDF下载完整流程；新增风险规则在新审核生效；1920/1366/390宽度响应式；重审v2、切回v1、清除选择回到当前版本及详情窄屏。另对多图上传桌面/手机布局、隐藏跳转链接和键盘焦点进行检查。

构建仍有Element Plus/ECharts单块大于500KB的体积提示，不是构建失败。pytest第三方提示为Starlette TestClient/httpx与AnyIO别名弃用，不影响当前通过结果；后续升级依赖时应复测。

### 审核样例实测

| SQLite样例 | 有值要素 | 风险条数 | 风险分 | 标准比对 | 视觉候选 |
|---|---:|---:|---:|---:|---:|
| purchase_risk.docx | 16 | 10 | 100 | 12 | 0（DOCX文本降级提示） |
| electronic_purchase_risk.pdf | 16 | 10 | 100 | 12 | 2 |
| scanned_purchase_risk.pdf | 15 | 7 | 94 | 12 | 3 |
| scanned_purchase_risk.png / jpg | 15 | 7 | 94 | 12 | 3 |
| mixed_contract.pdf | 16 | 17 | 100 | 12 | 5 |

这是特定合成文件和当前规则下的实际结果，不是所有合同的固定输出。扫描识别误差与较短正文会影响要素和风险数量。

### 评测

早期 Mock 基线包含10份合成DOCX，5类型各正常/风险一份：分类10/10；要素TP60/FP0/FN0；风险TP50/FP0/FN0，precision/recall/F1为1.0。见 `evaluation/evaluation_result.json` 与 `predictions.json`。

正式离线 `contracts_v1` 新增30份电子DOCX及逐份Ground Truth，PURCHASE、SALES、SERVICE、TECHNOLOGY、LEASE各6份，每类LOW/MEDIUM/HIGH各2份；校验器结果为30/30有效。运行器支持existing-results、显式安全门控的API模式、逐份落盘和断点续跑。本轮没有执行真实Qwen的30份全量评测，因此尚无可报告的模型分数。

数据与规则开发重叠，不能宣称已达到A24真实分类85%、要素F1 80%、风险precision/recall75%目标。调试时临时E2E规则曾造成额外5次风险命中，该次评测记录保留；删除确切测试规则后重新运行基线，而未改变标注以提高分数。正式评测应冻结规则/标准与模型配置并使用独立专家标注集。

## 降级与未验证边界

- Qwen 兼容接口已由人工审核流程连通；自动测试固定使用 Mock/MockTransport，不消耗真实模型。Local 和 VLM 仍需在对应部署环境验证。
- PaddleOCR 3.x适配已实现，当前未安装验证；实际OCR走RapidOCR。Tesseract为可选实现，需额外安装系统引擎和中文语言包。
- 无印章真伪、签字有效性或笔迹身份鉴定；复杂骑缝章、黑白印章、主体内部文字可靠匹配未实现，主体匹配UNVERIFIED。
- DOCX仅段落/表格逻辑页，不还原Word分页、不分析内嵌签章图片；扫描PDF/图片用于视觉演示。
- OCR后处理保守，复杂多栏、低清、严重倾斜、手写正文和跨页语义有限。没有真实OCR/视觉准确率。
- 聊天采用普通HTTP与检索上下文；未实现SSE token流，不自动覆盖原文件。
- 本地任务队列单后端进程；重启保留成果并标失败，不能从中断代码位置续跑；未实现Celery/Redis集群。
- 缺失政策主要通过required标准检测；主体信息未提取以空值显示，MISSING_PARTY目录项没有独立缺失主体风险生成器。所有缺失判断需结合原文人工确认。
- Docker未运行验证；无真实数据训练、微调权重、生产业务指标证明。PPT、演示视频与正式训练材料未作为此次软件输出生成。

## 启动与配置

已有依赖直接在根目录执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1
```

新机器先编辑 `.env`，执行 setup_windows.ps1；正式MySQL创建utf8mb4数据库及scr账号，设置DATABASE_URL，再运行init_db.ps1。数据库切换不自动迁移SQLite数据，建议对应独立STORAGE_ROOT。

Mock：LLM_PROVIDER=mock、VISION_PROVIDER=none。Qwen：LLM_PROVIDER=qwen，并填写QWEN_API_KEY、QWEN_BASE_URL、QWEN_MODEL。本地：LLM_PROVIDER=local，填写LOCAL_LLM_BASE_URL（含/v1）和LOCAL_LLM_MODEL，Key可空。都需重启后端；型号不写死在业务代码。

OCR：直接OCR_PROVIDER=rapid可使用已验证引擎；可选安装requirements-ocr.txt后使用Paddle。扫描Demo位于demo_data，文件清单见其README。演示流程：扫描上传→OCR框→要素→风险定位→标准比对→签章候选→20%责任上限两轮问答→PDF→反馈。

## 文件导航

根目录README提供完整安装和FAQ；docs含架构、API、数据库、模型、OCR、视觉、规则、评分、Prompt、设计、Windows部署、演示、评测、需求映射、默认假设、使用说明和训练记录。backend、frontend、scripts、demo_data、evaluation、storage、logs职责见README目录树。后续开发遵循根目录AGENTS.md。

本次未删除用户参考资料、未使用真实模型API余额、未修改既有MySQL80服务；用于验证的独立MySQL实例已关闭。
