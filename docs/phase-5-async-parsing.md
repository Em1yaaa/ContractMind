# ContractMind 第五阶段：RabbitMQ 异步解析

## 本阶段范围

本阶段把第四阶段的同步 PDF、DOCX、图片 OCR 解析改为 RabbitMQ 异步任务。没有开发合同分类、要素抽取、风险识别、LLM、RAG、Embedding、Milvus 或审核报告，也没有引入 Redis。

## 拓扑

```text
POST /parse
  -> contract.parse.exchange --contract.parse.execute--> contract.parse.queue
       -> Consumer -> SUCCESS
       -> 可重试错误 -> contract.parse.retry.exchange -> contract.parse.retry.queue
                          --TTL 30s / DLX--> contract.parse.exchange
       -> 最终失败/非法消息 -> contract.parse.dlx -> contract.parse.dead.queue
```

所有交换机、队列和绑定由 Spring AMQP 声明。队列与消息均持久化。主队列拒绝且不重新入队的消息进入死信交换机；重试队列到期后回到主交换机。消息只包含 `schemaVersion`、`messageId`、`taskId`、`contractId`、`documentId`、`attempt`、`createdAt`，不包含合同文本、文件二进制或密钥。

## V005 数据库迁移

已有数据库只执行一次：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
docker cp .\docker\mysql\migrations\V005__add_async_parse_task_fields.sql contractmind-mysql:/tmp/V005.sql
docker exec -it contractmind-mysql mysql -uroot -p -e "source /tmp/V005.sql"
```

验证：

```powershell
docker exec -it contractmind-mysql mysql -uroot -p -e "USE contractmind; SHOW COLUMNS FROM contract_parse_task; SHOW INDEX FROM contract_parse_task;"
```

V005 增加 `message_id`、`attempt_count`、`next_retry_at`、`heartbeat_at`、`worker_id`、`failure_type`。历史字段 `retry_count` 保留兼容，但第五阶段统一以 `attempt_count` 表示已经开始执行的次数。不要重复执行 V005，不要执行 `docker compose down -v`。

## 环境变量

```text
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5672
RABBITMQ_USERNAME=contractmind
RABBITMQ_PASSWORD=<本地密码>
RABBITMQ_VHOST=contractmind
RABBITMQ_PUBLISH_CONFIRM_TIMEOUT_SECONDS=5
PARSE_RETRY_MAX_ATTEMPTS=3
PARSE_RETRY_DELAY_MILLISECONDS=30000
PARSE_STUCK_TIMEOUT_SECONDS=300
PARSE_RECOVERY_SCAN_MILLISECONDS=60000
PARSE_RECOVERY_ENABLED=true
```

只把这些变量加入你本机已有的 `.env` 或启动终端，密码以本机配置为准。本次代码没有修改真实 `.env`。

## 启动顺序（Windows PowerShell）

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
docker compose up -d mysql rabbitmq minio
docker compose ps

# 图片解析时另开终端启动 OCR
Set-Location D:\Code\workspace\fwwb_ContractMind\ai-service
$env:PADDLE_HOME='D:\Code\workspace\fwwb_ContractMind\.paddle'
$env:PADDLE_PDX_CACHE_HOME='D:\Code\workspace\fwwb_ContractMind\.paddlex'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 后端（在终端设置真实 JWT/MySQL/MinIO/RabbitMQ 变量）
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
$env:MAVEN_OPTS='-Duser.home=D:\Code\workspace\fwwb_ContractMind\.maven-home'
mvn "-Dmaven.repo.local=D:\Code\workspace\fwwb_ContractMind\.m2\repository" spring-boot:run

# 前端
Set-Location D:\Code\workspace\fwwb_ContractMind\frontend
$env:npm_config_cache='D:\Code\workspace\fwwb_ContractMind\.npm-cache'
npm.cmd run dev
```

管理台：<http://localhost:15672>。应能看到主队列、重试队列和死信队列。健康检查：`Invoke-RestMethod http://localhost:8080/actuator/health`。指标示例：`Invoke-RestMethod http://localhost:8080/actuator/metrics/contractmind.parse.success`。

## 接口和验收

`POST /api/contracts/{id}/parse` 与 `/reparse` 返回 HTTP 202 和 PENDING；前端每 2 秒调用 `GET /api/contracts/{id}/parse-status`，SUCCESS/FAILED 后停止。重复解析正在运行的合同返回 409。RabbitMQ 发布失败返回 503，但数据库 PENDING 任务由补偿扫描恢复。

```powershell
$result = Invoke-RestMethod -Method Post -Uri 'http://localhost:8080/api/contracts/1/parse' -Headers $headers
$result
Invoke-RestMethod -Uri 'http://localhost:8080/api/contracts/1/parse-status' -Headers $headers
```

PDF、DOCX、图片分别上传后执行上述命令，接口应立即返回，最终状态应为 SUCCESS。图片还需要 OCR 服务运行。

ADMIN 接口：

```powershell
Invoke-RestMethod -Uri 'http://localhost:8080/api/admin/parse-tasks?page=1&size=20' -Headers $adminHeaders
Invoke-RestMethod -Uri 'http://localhost:8080/api/admin/parse-dead-letter-summary' -Headers $adminHeaders
Invoke-RestMethod -Method Post -Uri 'http://localhost:8080/api/admin/parse-tasks/10/retry' -Headers $adminHeaders
```

人工重试会创建新任务，保留原失败任务历史。普通用户访问管理接口返回 403。

## 重试、死信与恢复

- OCR 暂时不可用、临时存储/数据库错误及可恢复内部错误会重试。
- 不支持格式、加密 PDF、扫描 PDF、损坏文档、OCR 空结果、文件不存在直接失败。
- 默认最多执行 3 次。不会使用 `requeue=true` 形成无限循环。
- Worker 在获取文件、解析完成、清洗完成和保存前更新心跳。
- 每分钟扫描 PENDING 未投递任务和心跳超过 5 分钟的 PARSING 任务。
- 正常 OCR 最长约 120 秒，小于默认 300 秒卡死阈值。
- 失败不会删除已有成功的 `contract_parsed_content` 和 chunk；只有新一次成功才原子替换。
- 日志只记录 message/task/contract/attempt/errorCode，不记录合同全文、密码或密钥。

## 前端验收

进入 `/contracts`，点击解析后应立即显示 PENDING/PARSING，并展示 attempt、最大次数、心跳和下次重试时间。SUCCESS/FAILED 后轮询停止，关闭弹窗或离开页面也会清理计时器。ADMIN 可进入 `/admin/parse-tasks` 查看任务并重试 FAILED 任务。

## 学习路线

1. RabbitMQ exchange、queue、binding 和 routing key。
2. publisher confirm、publisher return、mandatory 与持久化。
3. 手动 ACK、拒绝、死信交换机和 TTL 重试队列。
4. 至少一次投递下的数据库幂等和条件更新。
5. 事务提交后发布、补偿扫描与 Outbox 模式的差异。
6. 心跳、租约、卡死恢复和多实例竞争。
7. Micrometer Counter、Timer、Gauge 与 Actuator。

常见问题：15672 是管理端口，5672 是应用 AMQP 端口；本机后端使用 `localhost`，容器内应用使用服务名 `rabbitmq`。如果端口已占用，请先运行 `Get-NetTCPConnection -LocalPort 5672,15672`，确认冲突后由你决定修改 `.env` 映射和应用连接端口。
