# ContractMind 详细解决方案

## 1. 设计目标

系统将一次合同审核建模为稳定的 `contract_audit_task` 与唯一 `contract_audit_version`。消息重投和任务重试复用同一版本；只有用户发起重新审核才创建新任务和更大的版本号。新版本完整成功后才成为查询结果，新审核失败不覆盖旧成功版本。

## 2. 前端与安全边界

Vue 3、TypeScript、Vite、Element Plus、Pinia 和 Axios 构成浏览器端。Token 保存在 sessionStorage，Axios 添加 Bearer 头，401 清理会话，路由守卫改善体验。真正的身份、角色、合同所有权和 ADMIN 权限全部由 Spring Security 与后端服务校验，前端菜单隐藏不是安全边界。

## 3. 文件与文档解析

Spring Boot 校验扩展名、MIME、文件签名、空文件和 50 MB 上限，再保存到 MinIO 私有桶。PDF 和 DOCX 在后端解析；图片及扫描页调用 FastAPI PaddleOCR。OCR 读取 EXIF Orientation，并在需要时比较四个方向候选，以平均置信度选择结果。解析结果按段落保存文本、页码和坐标，为后续证据定位提供稳定 ID。

## 4. 可靠异步审核

统一拓扑为 `contract.audit.exchange`、`contract.audit.queue`、retry exchange/queue 和 dead queue。消息只包含业务 ID，不包含合同全文。生产端使用 durable、persistent JSON、mandatory、publisher confirm/return，并在数据库事务提交后发布；消费端 manual ACK，通过数据库条件更新领取任务，不使用 `requeue=true` 无限循环。默认最多三次，TTL 重试，PENDING 补偿扫描，RUNNING 心跳和卡死恢复。

同一 task 按 `task_id` 查询或创建唯一 audit version；数据库唯一索引兜底并发。每次尝试以 auditVersionId 为稳定标识，分类、要素、风险、条款、图谱和报告按阶段原子替换，避免半新半旧和重复累积。

## 5. Qwen 唯一模型路线

FastAPI 的 `QwenApiProvider` 是正式唯一模型 Provider，模型为 qwen-plus。项目没有微调模型。每个能力使用版本化 Prompt，并把目标 Pydantic 响应模型的 JSON Schema随请求提供给 Qwen；返回内容必须是 JSON 对象，通过 strict Pydantic、枚举白名单、段落 ID 与标准条款 ID 校验后才可写库。合同输入进行长度限制和首段/关键词段/尾段选择，日志不输出合同全文或 API Key。

错误区分未配置、认证失败、限流、超时、网络/上游 5xx 和结构无效。可重试错误进入 RabbitMQ 有限重试；模型调用日志记录 operation、attempt、模型、Prompt 版本、耗时和 token 数，不记录 Prompt 或合同全文。

## 6. 审核能力

- 分类：白名单合同类型、置信度、理由和证据。
- 要素：双方、签署日期、金额、履行期限、争议解决；双方分别形成结构化字段。
- 风险：12 类白名单风险，包含等级、原文位置、原因、业务/法律依据、修改建议和建议条款。
- 条款比对：企业标准条款候选与合同段落的 MATCHED、DEVIATED、MISSING。
- 图谱：MySQL 中保存节点、边、审核版本和证据；业务层通过 Repository 读取，不宣称使用图数据库。
- 跨条款：确定性规则检查金额、主体别名、权利义务、日期和争议解决冲突，仅在证据满足时输出。
- 报告与闭环：HTML 报告、浏览器打印 PDF、版本化反馈和基于当前成功版本的修改咨询。

## 7. 数据与部署

MySQL 保存用户、合同元数据、任务、审核结果、图谱、反馈和聊天；MinIO 保存原件；RabbitMQ 负责异步任务。开发模式只将 MySQL、RabbitMQ、MinIO 放入 Docker，Vue、Spring Boot、FastAPI 在 Windows 主机运行。系统不依赖 Redis、Milvus、Etcd、Neo4j 或 GPU。

## 8. 当前限制

当前 Accuracy、F1、Precision、Recall 均为 `NOT_EVALUATED`；浏览器打印替代服务端 PDF 渲染；标准条款维护已有后端接口，比赛展示前端仅在本阶段提供基础管理视图；模型结果必须由专业人员复核，不构成法律意见。
