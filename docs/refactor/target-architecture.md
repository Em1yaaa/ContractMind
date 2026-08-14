# ContractMind 比赛版目标架构

```text
Vue 3 → Spring Boot API → MySQL / MinIO
                        → contract.audit.* → Audit Worker
                                                ├─ PDF/DOCX/OCR
                                                ├─ FastAPI → Qwen API
                                                ├─ MySQL 标准条款
                                                ├─ MySQL 合同图谱与跨条款规则
                                                └─ HTML 报告
```

默认运行时只有一套持久化审核拓扑：主交换机/队列、TTL 重试交换机/队列、死信交换机/队列。消息只含任务、合同、文档和尝试次数等业务 ID，不含合同全文。

每次审核创建不可变版本。只有全部步骤成功后才把合同状态更新为 `AUDITED`；失败版本标记 `FAILED`，旧成功版本仍可查询。

FastAPI 的 `ContractLlmProvider` 是技术中立边界，当前且唯一实现为 `QwenApiProvider`。前端不知道 Provider、密钥或数据库表结构。

图谱业务依赖 `ContractGraphRepository`，当前唯一实现为 `MysqlContractGraphRepository`。这只是存储隔离，不宣称支持其他图数据库。
