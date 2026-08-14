# 比赛版清理计划

已从当前 Docker Compose 和 `.env.example` 移除 Redis、Milvus、Etcd、Embedding、本地模型和未使用的 Nginx 描述。没有执行数据卷删除命令。

旧 `contract.parse.*` 与 `contract.classify.*` Java 代码保留用于回归和已有数据兼容，但默认 Profile 不注册其接口、RabbitMQ 拓扑、Listener 或 Scheduler。`mvn test` 使用 `legacy-stage-api` 继续验证旧功能没有被破坏。比赛运行仅使用 `contract.audit.*`。

旧数据库表不自动 DROP。新功能只写 V007 新表。可选清理文件不含 DROP/DELETE；未来只有在备份、验收和用户明确批准后才能另做清理迁移。

旧阶段文档已归档到 `docs/archive/pre-competition-refactor`；当前 README 和验收文档不链接归档内容。
