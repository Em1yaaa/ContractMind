# ContractMind 比赛答辩 PPT 大纲

1. **封面**：项目名称、赛道、团队；不放密钥或真实合同截图。
2. **场景痛点**：人工审核耗时、标准不一致、证据难定位、跨条款矛盾难发现。
3. **产品闭环**：上传 → 解析 → 分类 → 要素 → 风险 → 条款 → 图谱 → 报告 → 反馈/咨询。
4. **真实技术架构**：Vue/Spring Boot/RabbitMQ/FastAPI/Qwen API/MySQL/MinIO；明确无 Redis、Milvus、Neo4j、本地模型。
5. **文档解析与 OCR**：PDF、DOCX、图片、扫描 PDF、EXIF 和四方向校正、段落/页码/坐标证据。
6. **结构化 Qwen 路线**：qwen-plus、无参数微调、版本化 Prompt、JSON Schema、Pydantic、白名单和确定性校验。
7. **分类与五类关键要素**：展示真实匿名样例结果，不给出未经评测的准确率。
8. **12 类风险与标准条款比对**：等级、原因、依据、建议，MATCHED/DEVIATED/MISSING。
9. **创新点一：版本化 MySQL 合同图谱**：节点/边/证据与跨条款确定性规则。
10. **创新点二：证据驱动修改咨询与反馈闭环**：不自动改文件，保留版本和操作者。
11. **可靠工程**：publisher confirm、manual ACK、有限重试、死信、补偿、心跳、task/version 幂等。
12. **权限与隐私**：角色、所有者隔离、MinIO 私有桶、日志脱敏、比赛包敏感扫描。
13. **低资源部署**：普通 CPU + Qwen API，无 GPU；MySQL/RabbitMQ/MinIO Docker，应用运行于 Windows。
14. **真实演示结果**：仅展示实际页面、任务、报告和测试结果；不把工程测试等同模型指标。
15. **评测状态与计划**：classification/extraction/risk 均为 NOT_EVALUATED；统一综合审查时使用匿名标注集计算。
16. **总结与展望**：在不改变当前单模型路线的前提下完善数据评测、条款库和交付复验。
