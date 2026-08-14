# ContractMind 低资源部署与恢复

## 1. 适用架构与最低资源

本方案只包含 MySQL 8、RabbitMQ 3、MinIO、Java 17 Spring Boot、Python 3.11 FastAPI/PaddleOCR、Vue 3 和外部 qwen-plus API。没有 Milvus、Redis、Etcd、Neo4j 或本地大模型，不需要独立显卡。

- 最低演示配置：4 核 CPU、8 GB 内存、D 盘 20 GB 可用空间、稳定网络。
- 推荐配置：6～8 核 CPU、16 GB 内存、D 盘 40 GB 以上可用空间。
- 资源限制：上传 50 MB、PDF 500 页、模型输入长度限制、单审核消费者、最多三次重试。

## 2. D 盘与 Docker Desktop

项目必须位于 `D:\Code\workspace\fwwb_ContractMind`。Docker Desktop 数据磁盘位置由用户在 Docker Desktop 设置中手工改到 D 盘；项目脚本不会读取后写回该设置，也不会修改 C 盘、用户级/系统级环境变量或全局软件配置。Docker Desktop 和 Windows 自身仍可能在系统目录维护程序日志，这是宿主软件行为，不是项目脚本写入。

## 3. 开发模式部署

MySQL、RabbitMQ、MinIO 运行于 Docker；Spring Boot、FastAPI、Vue 运行于 Windows 主机。主机连接容器映射端口时使用 `localhost`；只有容器之间通信才使用 `rabbitmq`、`mysql`、`minio` 等 Compose 服务名。

首次由用户手工创建真实 `.env`：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
Copy-Item .env.example .env
notepad .env
```

不要提交 `.env`。启动：

```powershell
.\scripts\start-infrastructure.ps1
.\scripts\start-ai-service.ps1 -QwenTimeoutSeconds 120
.\scripts\start-backend.ps1 -QwenTimeoutSeconds 120
.\scripts\start-frontend.ps1
.\scripts\verify-running.ps1
```

图谱或长合同的 Qwen 调用可能超过 20 秒，建议进程级 120 秒。脚本不会静默修改 `.env`，只对当前子进程生效。

## 4. 安全停止与重启

```powershell
.\scripts\stop-applications.ps1
# Docker 数据服务可继续运行；需要再次使用时重新执行三个 start-*.ps1
```

停止脚本只处理 `.runtime/pids.json` 中由项目脚本登记且创建时间匹配的进程及其子进程，不执行按名称杀死 java/python/node。不要执行 `docker compose down -v`，不要删除命名卷。

## 5. 备份

所有备份目标先由用户在 D 盘创建，例如 `D:\ContractMindBackup\2026-07-18`；命令中的密码从当前 PowerShell 环境读取，不写入文件名或终端记录。

MySQL 逻辑备份：

```powershell
docker compose exec -T mysql sh -lc 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD exec mysqldump -uroot --single-transaction --routines --triggers contractmind' |
  Set-Content -Encoding utf8 D:\ContractMindBackup\2026-07-18\contractmind.sql
```

MinIO 使用客户端镜像或已安装的 `mc` 将 `contract-files` 镜像到 D 盘受控目录；执行前手工确认目标为空且有足够空间。不要把备份放进仓库或比赛包。

RabbitMQ 配置（用户、vhost、权限、策略，不含消息数据）：

```powershell
docker exec contractmind-rabbitmq rabbitmqctl export_definitions /tmp/definitions.json
docker cp contractmind-rabbitmq:/tmp/definitions.json D:\ContractMindBackup\2026-07-18\rabbitmq-definitions.json
```

## 6. 恢复与故障任务

- MySQL 恢复前先停止应用进程，并由用户确认目标数据库和备份版本；不要自动 DROP。新环境可先用迁移初始化，再导入经确认的备份。
- MinIO 恢复使用 `mc mirror` 从 D 盘备份到私有桶，先核对对象数和 SHA-256。
- RabbitMQ 定义通过 management API/rabbitmqctl 导入；队列消息本身不作为持久业务事实，PENDING/RETRY_WAIT 补偿扫描会依据 MySQL 恢复发布。
- 失败审核由 ADMIN 在 `/admin/audit-tasks` 页面重试；这会创建新用户审核 task，不修改旧失败记录。

检查死信：

```powershell
docker exec contractmind-rabbitmq rabbitmqctl list_queues -p contractmind name messages consumers
```

确认一个 task 只有一个 version：

```sql
SELECT t.id AS task_id, COUNT(v.id) AS version_count,
       MIN(v.id) AS audit_version_id, MIN(v.version_no) AS version_no
FROM contract_audit_task t
LEFT JOIN contract_audit_version v ON v.task_id=t.id
GROUP BY t.id
HAVING COUNT(v.id) <> 1;
```

结果应为空。历史失败 task/version 必须保留；最新查询只返回状态为 SUCCESS 的最高版本。

## 7. 当前评测状态

低资源部署通过不代表模型指标达标。分类 Accuracy、要素 F1、风险 Precision/Recall 仍为 `NOT_EVALUATED`，将在统一综合审查中计算。
