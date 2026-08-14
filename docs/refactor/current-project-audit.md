# 比赛导向重构前审计（2026-07-18）

## 赛题依据

已读取 `docs/competition/A24.docx` 的 OOXML 全文。赛题明确要求：至少五类合同且分类 Accuracy ≥ 85%；五项关键要素且 F1 ≥ 80%；至少十类风险且 Precision/Recall ≥ 75%；结构化报告、Web 上传查看导出和反馈，并鼓励咨询与知识图谱创新。

本机缺少 LibreOffice/soffice，无法按文档技能流程把 DOCX 渲染成页面 PNG，因此只完成了全文抽取核对，未声称视觉渲染验收通过。

## 重构前已有能力

- Spring Security、JWT、三角色和合同所有者隔离。
- 私有 MinIO、文件头/扩展名/大小/SHA 校验。
- DOCX、文本 PDF、图片 OCR 与 OCR 旋转校正。
- 第五阶段解析 RabbitMQ 可靠发布、手动 ACK、有限重试、死信、心跳恢复。
- 第六阶段规则优先分类和独立分类 RabbitMQ 拓扑。
- 后端 31 个测试类、86 个测试；AI 12 个测试；Vue 5 个页面。

## 主要缺口

- 扫描 PDF 只返回需要 OCR，没有逐页渲染识别。
- 文本没有统一 paragraphId/page/boundingBox。
- 规则分类优先，不符合比赛 Qwen API 唯一路由。
- 解析和分类有两套重复 RabbitMQ 拓扑、Listener 和恢复任务。
- 没有五要素、12 类风险、标准条款、版本化报告、反馈、咨询或图谱。
- 没有匿名评测数据和可复现指标报告。
- Compose 含未被业务使用的 Redis、Milvus、Etcd。

## 数据与安全决定

旧表和数据卷保留，不执行 DROP、DELETE 或 `docker compose down -v`。新架构使用 V007 前向迁移；真实 `.env`、密钥和真实合同不修改、不提交。
