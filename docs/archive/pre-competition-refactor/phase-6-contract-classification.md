# ContractMind 第六阶段：合同类型识别

## 1. 本阶段范围

合同解析成功后，所有者或 ADMIN 可以提交异步分类任务。Spring Boot 内置可测试的 `rule-v1` 规则分类器，集中维护以下类型：

| 代码 | 中文名称 |
|---|---|
| SALES | 买卖合同 |
| SERVICE | 服务合同 |
| LEASE | 租赁合同 |
| EMPLOYMENT | 劳动合同 |
| LOAN | 借款合同 |
| CONSTRUCTION | 建设工程合同 |
| NDA | 保密协议 |
| LICENSE | 许可合同 |
| AGENCY | 代理合同 |
| OTHER | 其他合同 |

规则分类放在后端，是因为它不依赖模型或网络，适合在 RabbitMQ Worker 内稳定执行和单元测试。FastAPI 提供可选 `/classify-contract` Qwen 适配层；只有规则置信度低于阈值且配置启用时后端才调用它。Qwen 关闭或 Key 为空时两个应用仍能启动。

本阶段没有实现风险审核、RAG、Embedding、Milvus 检索或报告生成。

## 2. 数据库迁移 V006

迁移新增：

- `contract_classification_task`：保留每次分类/重分类/ADMIN 重试历史，并保存消息、尝试次数、心跳和错误状态。
- `contract_classification_result`：每个合同最多一条当前结果。新任务只有成功后才原子替换它，因此重分类失败不会删除旧成功结果。

已有数据库只执行一次：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
docker cp .\docker\mysql\migrations\V006__add_contract_classification.sql contractmind-mysql:/tmp/V006.sql
docker exec -it contractmind-mysql mysql -uroot -p -e "source /tmp/V006.sql"
```

这里的 `-p` 会安全提示输入本机 MySQL root 密码。不要把密码写进命令历史。验证：

```powershell
docker exec -it contractmind-mysql mysql -uroot -p -e "USE contractmind; SHOW TABLES LIKE 'contract_classification%'; SHOW INDEX FROM contract_classification_task;"
```

不要执行 `docker compose down -v`。修改 `docker/mysql/init.sql` 只影响未来的全新数据卷，不能代替现有库执行 V006。

## 3. 环境变量

后端分类任务：

```text
CLASSIFICATION_MAX_ATTEMPTS=3
CLASSIFICATION_RETRY_DELAY_MILLISECONDS=30000
CLASSIFICATION_STUCK_TIMEOUT_SECONDS=300
CLASSIFICATION_RECOVERY_SCAN_MILLISECONDS=60000
CLASSIFICATION_RECOVERY_ENABLED=true
CLASSIFICATION_QWEN_ENABLED=false
CLASSIFICATION_QWEN_THRESHOLD=0.55
CLASSIFICATION_QWEN_FALLBACK_OTHER=true
AI_SERVICE_BASE_URL=http://localhost:8000
```

AI Service 可选 Qwen 配置：

```text
QWEN_ENABLED=false
QWEN_API_KEY=
QWEN_API_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
QWEN_MODEL=qwen-plus
QWEN_TIMEOUT_SECONDS=20
CLASSIFICATION_MAX_INPUT_CHARS=200000
CLASSIFICATION_PROMPT_CHARS=20000
```

默认全部使用规则分类，不需要 Qwen Key。启用 Qwen 时，后端和 AI Service 两侧都要启用对应开关。真实 Key 只放本机环境变量或未提交的 `.env`，不要写入仓库和日志。

## 4. RabbitMQ 拓扑与可靠性

| 用途 | 名称 |
|---|---|
| 主交换机 | `contract.classify.exchange` |
| 主队列 | `contract.classify.queue` |
| 重试交换机 | `contract.classify.retry.exchange` |
| 重试队列 | `contract.classify.retry.queue` |
| 死信交换机 | `contract.classify.dlx` |
| 死信队列 | `contract.classify.dead.queue` |

交换机、队列和消息均持久化。发布使用 mandatory、publisher confirm 和 return；事务提交后才发送。消费使用手动 ACK，数据库条件更新领取任务，失败不会 `requeue=true` 无限循环。默认最多 3 次、间隔 30 秒；PENDING 会补偿发布，CLASSIFYING 通过心跳超时恢复。非法消息拒绝后进入死信。消息只含 schemaVersion、messageId、taskId、contractId、parsedContentId、attempt、createdAt，不含合同全文或密钥。

## 5. API

| 方法 | 地址 | 说明 |
|---|---|---|
| POST | `/api/contracts/{id}/classify` | 首次分类，返回 202 |
| POST | `/api/contracts/{id}/reclassify` | 新建重分类任务，返回 202 |
| GET | `/api/contracts/{id}/classification` | 当前成功结果 |
| GET | `/api/contracts/{id}/classification-status` | 最新任务和当前结果 |
| PUT | `/api/contracts/{id}/classification` | 所有者或 ADMIN 人工修正 |
| GET | `/api/admin/classification-tasks` | ADMIN 任务列表 |
| GET | `/api/admin/classification-dead-letter-summary` | ADMIN 失败汇总 |
| POST | `/api/admin/classification-tasks/{taskId}/retry` | ADMIN 为失败任务创建新任务 |
| POST | `http://localhost:8000/classify-contract` | FastAPI 严格 Qwen 适配接口 |

未解析成功或已有运行中任务返回 409。普通用户访问 ADMIN API 返回 403。人工修正请求示例：

```json
{"typeCode":"SERVICE","correctionReason":"法务复核后确认为技术服务合同"}
```

## 6. Windows PowerShell 启动顺序

所有缓存和模型目录显式放在项目所在的 D 盘：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
docker compose up -d mysql rabbitmq minio
docker compose ps

# 终端 1：AI Service（纯规则模式可不启动；图片 OCR 或 Qwen 增强时启动）
Set-Location D:\Code\workspace\fwwb_ContractMind\ai-service
$env:PADDLE_HOME='D:\Code\workspace\fwwb_ContractMind\.paddle'
$env:PADDLE_PDX_CACHE_HOME='D:\Code\workspace\fwwb_ContractMind\.paddlex'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 终端 2：后端。先在本终端设置 JWT/MySQL/MinIO/RabbitMQ 的真实本机变量
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
$env:MAVEN_OPTS='-Duser.home=D:\Code\workspace\fwwb_ContractMind\.maven-home'
mvn "-Dmaven.repo.local=D:\Code\workspace\fwwb_ContractMind\.m2\repository" spring-boot:run

# 终端 3：前端
Set-Location D:\Code\workspace\fwwb_ContractMind\frontend
$env:npm_config_cache='D:\Code\workspace\fwwb_ContractMind\.npm-cache'
npm.cmd run dev
```

Docker Desktop 的 Linux VM/镜像数据目录可能仍默认位于 C 盘。这不是项目文件能控制的；启动 Docker 前请在 Docker Desktop 的 Resources/Advanced（不同版本名称可能略有区别）确认 Disk image location。若要迁移位置，请先由你决定并使用 Docker Desktop 官方界面操作。

## 7. 真实验收

先登录并保存 Token（替换用户名和密码；不要把真实密码提交）：

```powershell
$login = Invoke-RestMethod -Method Post -Uri 'http://localhost:8080/api/auth/login' -ContentType 'application/json' -Body (@{ username='admin'; password='<你的密码>' } | ConvertTo-Json)
$headers = @{ Authorization = "Bearer $($login.token)" }
$contractId = 1
```

合同必须已经是 `PARSED`：

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8080/api/contracts/$contractId/classify" -Headers $headers
Start-Sleep -Seconds 2
Invoke-RestMethod -Uri "http://localhost:8080/api/contracts/$contractId/classification-status" -Headers $headers | ConvertTo-Json -Depth 8
Invoke-RestMethod -Uri "http://localhost:8080/api/contracts/$contractId/classification" -Headers $headers | ConvertTo-Json -Depth 8
```

人工修正：

```powershell
$body = @{ typeCode='SERVICE'; correctionReason='人工验收确认' } | ConvertTo-Json
Invoke-RestMethod -Method Put -Uri "http://localhost:8080/api/contracts/$contractId/classification" -Headers $headers -ContentType 'application/json' -Body $body
```

ADMIN 管理和指标：

```powershell
Invoke-RestMethod -Uri 'http://localhost:8080/api/admin/classification-tasks' -Headers $headers
Invoke-RestMethod -Uri 'http://localhost:8080/api/admin/classification-dead-letter-summary' -Headers $headers
Invoke-RestMethod -Uri 'http://localhost:8080/actuator/metrics/contractmind.classification.success' -Headers $headers
```

RabbitMQ 管理台为 <http://localhost:15672>。前端进入合同详情后每 2 秒轮询一次分类状态，SUCCESS 或 FAILED 后停止，关闭页面会清理定时器。

## 8. 自动化检查

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
$env:MAVEN_OPTS='-Duser.home=D:\Code\workspace\fwwb_ContractMind\.maven-home'
mvn "-Dmaven.repo.local=D:\Code\workspace\fwwb_ContractMind\.m2\repository" test

Set-Location D:\Code\workspace\fwwb_ContractMind\frontend
$env:npm_config_cache='D:\Code\workspace\fwwb_ContractMind\.npm-cache'
npm.cmd run type-check
npm.cmd run build

Set-Location D:\Code\workspace\fwwb_ContractMind\ai-service
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider
.\.venv\Scripts\python.exe -m ruff check . --no-cache
```

## 9. 已知限制

- `rule-v1` 主要依赖标题和中文关键词/条款特征，不是法律语义模型；边界合同可能落到 OTHER。
- Qwen 路径已提供严格 JSON、白名单、长度限制和错误转换，但默认关闭；自动化测试不会调用真实网络。
- 当前最终结果表只保存最新结果；机器任务历史保留在任务表，人工修正保留最后机器任务的 taskId。
- 前端合同列表为展示分类状态会对当前页已解析合同各发一次状态请求；数据量变大后可在列表 API 聚合优化。
- Vite 构建会提示主包超过 500 kB，当前不影响功能，后续可拆分 Element Plus 和公共依赖。
