# 第六、七阶段统一综合审查

审查日期：2026-07-18 至 2026-07-19（Asia/Shanghai）  
Git 分支：`main`  
起始 commit：`7914e98c736605e7dcb2548783f086e611eda57c`

## 范围与事实来源

按实际代码、V006-V008 迁移、运行中 MySQL/RabbitMQ/MinIO、A24 原始要求、README、verification 与 submission 材料依次核对。未删除数据库、任务、版本、合同、反馈、MinIO 文件或 Docker 卷；未修改真实 `.env`，未执行 `docker compose down -v`。A24 正文已只读提取；本机缺少 LibreOffice，因此没有完成 Word 版式渲染检查。

环境：Java 17.0.5、Maven 3.9.11、Node 24.16.0、npm 12.0.1、Python 3.11.5、Docker 29.6.1。项目与本次产物均位于 D 盘。

## 发现与修复

| # | 级别 | 根因 | 修复 |
|---|---|---|---|
| 1 | 中 | PID 注册缺少可执行路径，启动超时残留进程/PID | 注册路径；停止时校验 PID、路径、创建时间；启动失败清理本次进程树和注册项 |
| 2 | 中 | 前端增量缓存和构建输出落在受保护的源码目录 | tsbuildinfo 与 Vite 产物统一写到 `.runtime`，使用 runner 配置加载器 |
| 3 | 中 | 启动/比赛包 Maven 命令未强制 D 盘仓库 | 增加 `MAVEN_REPO_LOCAL`，默认使用现有 `D:\DveSoftWare\Maven\repository`，拒绝 C 盘仓库 |
| 4 | 中 | 后端保存 `modelName=Qwen` 而忽略 `modelVersion=qwen-plus` | 新调用优先保存 `modelVersion`，旧协议缺失时才回退 `modelName`；增加回归测试 |
| 5 | 中 | 咨询 Prompt 未明确禁止伪造法条/案号 | 升级 `chat-advice-v2`，要求无法确认时人工核验；增加测试 |
| 6 | 高 | 评测仅有合并结果脚本，缺少 gold/prediction 隔离、分项指标和空集保护 | 建立 classification/extraction/risk 独立管线、错误文件、元数据校验与 6 项评测测试 |
| 7 | 低 | 项目根残留旧 npm/pip/Paddle 可再生缓存 | 校验绝对路径后仅删除三个缓存目录，运行缓存继续位于 `.runtime` |

## 安全与业务一致性

- Spring Security 对匿名/越权分别返回 JSON 401/403；`/api/admin/**` 后端强制 ADMIN。
- 真实验收：ADMIN 与 USER 登录及 `/me` 为 200；匿名 `/me` 为 401；USER 访问 ADMIN 为 403；USER 访问其他所有者合同为 404。
- 合同查询按 owner 隔离，ADMIN 可查看全量；MinIO bucket 无公共策略，object key 由日期和 UUID 生成。
- 上传限制为 50 MiB，校验扩展名、Content-Type、magic number；DOCX 要求 OOXML 核心项，POI 设置 ZIP bomb 限制；PDF 限页、限文本、拒绝加密文件。
- 报告使用 `HtmlUtils.htmlEscape` 转义动态内容；异常接口不返回堆栈、SQL、密钥或合同全文。
- 同一 audit task 由 `uk_audit_version_task` 保证一个 version；实库 task 1-4 各一个 version，没有重复 task/version 或多个当前 SUCCESS 版本。
- 重试对同一 auditVersion 原子清理并重建各阶段物化结果；新失败版本不会切换旧成功结果。模型调用日志按 attempt 保留。

## Qwen 与证据

正式 Provider 仅为 `QwenApiProvider / qwen-plus`。分类、抽取、风险、图谱、咨询均使用版本化 Prompt、目标 Pydantic JSON Schema、strict 校验、枚举白名单和有限 JSON 修复。401/403、429、超时、网络失败、上游 5xx 与无效 JSON 有独立错误码；自动测试全部使用 Mock。日志只记录 requestId、版本、耗时和 token 计数，不记录 Key 或合同全文。

当前证据以真实 paragraphId 为强制关联，页码与 boundingBox 在解析可得时保存；字符 offset 尚未形成所有结果统一必填字段，列入已知限制而不虚构完成。

## RabbitMQ 与数据库

- 运行容器仅 MySQL、RabbitMQ、MinIO，全部 healthy。
- `contract.audit.exchange/queue/retry.exchange/retry.queue/dlx/dead.queue` 均 durable；主队列消费者 1，旧 parse/classify 消费者 0。
- publisher confirm/return、mandatory、persistent JSON、manual ACK、30 秒 TTL、有界 3 次重试、死信、PENDING 补偿、心跳与 stuck 恢复均由代码和测试覆盖。
- 队列消息只包含 schemaVersion、messageId、taskId、contractId、documentId、attempt、createdAt，不含正文或密钥。
- 实库包含 12 条风险规则、24 条标准条款；`uk_audit_version_task`、合同版本号和消息 ID 唯一索引存在。

## 自动与真实验收结果

- 后端：103 项完整测试通过并成功打包；模型版本修复定向 2 项通过（最终完整构建见比赛包报告）。
- AI：20 项 pytest、Ruff 通过；无真实网络调用。
- 评测设施：6 项测试通过；空数据运行输出 `NOT_EVALUATED`。
- 前端：`npm run type-check`、`npm run build` 通过；仅有大 chunk 警告，不影响构建成功。
- 五种匿名文件上传均 201：正确 DOCX、文本 PDF、普通中文图片、旋转 90° 图片、扫描 PDF。伪扩展名/损坏 DOCX 为 400，超大文件为 413，重复文件为 409。
- OCR：普通图片 6 行、置信度 0.9999、旋转 0；旋转图 6 行、置信度 0.9999、检测旋转 90；均返回 200，未记录全文。
- 已有合同 1 的 task 4 / version 4 为 SUCCESS：分类 1、要素 6、条款比对 5、图谱 14 节点/17 边、报告 1、反馈 1、咨询会话 1。风险结果为 0，表示该样本未命中风险，不伪造风险条数。

## 未完成人工事项与 NOT_EVALUATED

尚缺至少 50 份已授权、脱敏、独立人工标注且按 development/test 隔离的合同。因此分类 Accuracy、逐类 P/R/F1、要素 P/R/F1、风险 P/R/F1、真实调用成本与最终错误分析仍为 `NOT_EVALUATED`。这不是代码测试失败，不能用工程测试或模型置信度替代。

## 结论

可自动修复的问题均已修复并回归；三端、Docker、RabbitMQ、权限、真实上传/OCR、已有完整审核、task/version 幂等均通过。允许进入第八阶段的评测基础设施和人工标注准备，但最终比赛指标只有在独立数据到位后才能勾选。
