# 清理报告

- Docker Compose 当前只包含 MySQL、RabbitMQ、MinIO。
- `.env.example` 已移除 Redis、Milvus、Etcd、Embedding 和本地模型配置。
- 旧阶段文档移动到 `docs/archive/pre-competition-refactor`，当前 README 不引用它们。
- 旧解析/分类 Java 实现暂时保留以保护已有数据和回归测试，但默认 Profile 不注册其 Controller、Rabbit 拓扑、Listener 或恢复任务；仅 Maven 回归测试启用 `legacy-stage-api`。
- 旧数据库表没有 DROP；可选清理 SQL 也不含破坏性语句。
- 真实 `.env` 未修改，未执行 `docker compose down -v`。

说明：这是一种有意的可回滚兼容边界。比赛默认运行时只有统一 `contract.audit.*` 任务系统。
