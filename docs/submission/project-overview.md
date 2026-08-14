# ContractMind 项目概览

ContractMind 是面向企业合同场景的智能审核与风险预警系统。用户上传合同后，系统通过一个可追踪、可重试的异步任务完成文档解析、合同类型识别、关键要素抽取、风险识别、标准条款比对、知识图谱构建和 HTML 报告生成。结果保留审核版本、模型调用元数据和证据位置，便于人工复核、纠错和追溯。

## 已实现范围

- 登录、JWT、ADMIN/LAW_USER/USER 角色和合同所有者数据隔离。
- PDF、DOCX、JPG/JPEG/PNG 上传，MinIO 私有存储和限时下载地址。
- 文本 PDF、DOCX、图片、扫描 PDF 解析；PaddleOCR 支持 EXIF 和 0/90/180/270 度校正。
- RabbitMQ `contract.audit.*` 统一异步审核、发布确认、手动 ACK、有限重试、死信、补偿扫描和心跳恢复。
- Qwen API 合同分类；五类关键要素（双方、签署日期、合同金额、履行期限、争议解决）结构化抽取。
- 12 类风险识别，标准条款 MATCHED/DEVIATED/MISSING 比对和段落/页码/坐标证据。
- MySQL 节点/边合同图谱和确定性跨条款风险分析。
- 版本化 HTML 报告、浏览器打印 PDF、用户反馈和合同修改咨询。
- ADMIN 审核任务管理与标准条款后端管理接口。

## 真实架构

```text
Vue 3 + TypeScript + Element Plus + Pinia + Axios
                         │ HTTPS/JSON
                         ▼
Java 17 + Spring Boot + Security + MyBatis-Plus
        │              │                 │
        ▼              ▼                 ▼
      MySQL      RabbitMQ contract.audit.*      MinIO
                         │
                         ▼
Python 3.11 + FastAPI + PaddleOCR + QwenApiProvider
                         │
                         ▼
                    qwen-plus API
```

当前不使用 Redis、Milvus、Etcd、Neo4j、本地大模型、ChatGLM、LoRA 或双模型路线。Qwen-plus 未进行参数微调；模型可靠性通过 Prompt 工程、严格 JSON Schema、Pydantic 白名单校验、证据校验、规则库和确定性后处理保障。

## 评测声明

分类 Accuracy、要素抽取 F1、风险 Precision/Recall 当前均为 `NOT_EVALUATED`。仓库不虚构准确率、样本数量或比赛指标达成结论。匿名标注集评测安排在第七阶段与上一阶段的统一综合审查中执行。
