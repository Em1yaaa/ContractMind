# A24 赛题要求追踪矩阵

规则：初始状态全部为 `[ ]`。只有代码实现、自动测试和真实样本/独立评测证据完整后才能改为 `[x]`。代码存在不代表指标达标。

| 编号 | 要求 | 实现位置 | 验证方式 | 目标 | 当前证据 | 状态 |
|---|---|---|---|---|---|---|
| T-01 | 至少 5 类合同 | Qwen classification-v1 | 五类匿名集 | 类型数 ≥ 5 | 白名单与测试已存在，待真实验收 | [ ] |
| T-02 | 分类准确率 | evaluation/classification | 独立测试集 | Accuracy ≥ 85% | NOT_EVALUATED | [ ] |
| T-03 | 合同双方 | extraction-v1 | 人工标注集 | 字段 P/R/F1 | 待真实评测 | [ ] |
| T-04 | 签署日期 | extraction-v1 | 人工标注集 | 字段 P/R/F1 | 待真实评测 | [ ] |
| T-05 | 合同金额 | extraction-v1 | 人工标注集 | 字段 P/R/F1 | 待真实评测 | [ ] |
| T-06 | 履行期限 | extraction-v1 | 人工标注集 | 字段 P/R/F1 | 待真实评测 | [ ] |
| T-07 | 争议解决 | extraction-v1 | 人工标注集 | 字段 P/R/F1 | 待真实评测 | [ ] |
| T-08 | 要素总体 F1 | evaluation/extraction | 独立测试集 | F1 ≥ 80% | NOT_EVALUATED | [ ] |
| T-09 | 至少 10 类风险 | risk-audit-v1、risk_rule | 白名单与数据库检查 | 类型数 ≥ 10 | 已定义 12 类，待真实验收 | [ ] |
| T-10 | 风险 Precision | evaluation/risk | 独立测试集 | ≥ 75% | NOT_EVALUATED | [ ] |
| T-11 | 风险 Recall | evaluation/risk | 独立测试集 | ≥ 75% | NOT_EVALUATED | [ ] |
| T-12 | 结构化审核报告 | audit_report、审核详情页 | 浏览器验收 | HTML/PDF | HTML 已实现，待打印 PDF 视觉验收 | [ ] |
| T-13 | 风险原文位置 | contract_paragraph、evidence_json | 点击/数据库抽查 | paragraph/page/bbox | 待真实样本验收 | [ ] |
| T-14 | 风险等级 | contract_risk_result | API/页面抽查 | 高/中/低 | 待真实样本验收 | [ ] |
| T-15 | 修改建议 | contract_risk_result | API/页面抽查 | 建议非空 | 待真实样本验收 | [ ] |
| T-16 | 缺失条款提醒 | clause_comparison_result | MISSING 样本 | 缺失可见 | 待真实样本验收 | [ ] |
| T-17 | Web 可视化 | ContractAuditView.vue | 浏览器人工验收 | 主流程可操作 | type-check/build 已通过，待浏览器验收 | [ ] |
| T-18 | 上传合同 | ContractController | 五种扩展名 | 格式/大小校验 | 原有自动测试通过，待复验 | [ ] |
| T-19 | 查看审核结果 | audit-result、审核详情页 | 端到端验收 | 完整显示 | 待真实验收 | [ ] |
| T-20 | 导出报告 | audit-report、浏览器打印 | HTML/打印 PDF | 可读输出 | 待视觉验收 | [ ] |
| T-21 | 反馈和人工修改 | audit_feedback | API/数据库 | 可追溯 | 待真实验收 | [ ] |
| F-01 | DOCX 段落解析 | DocxDocumentParser | 真实 DOCX | 保留段落 | 待复验 | [ ] |
| F-02 | PDF 分页解析 | PdfDocumentParser | 真实文本 PDF | 页码/段落 | 待复验 | [ ] |
| F-03 | 图片 OCR | FastAPI /ocr | 三方向中文图片 | 文本/框 | 自动测试通过，待复验 | [ ] |
| F-04 | 扫描 PDF OCR | PDFRenderer + /ocr | 真实扫描 PDF | 逐页 OCR | 已实现，待真实验收 | [ ] |
| F-05 | 结构化段落 | contract_paragraph | 数据库检查 | id/index/page/bbox | 待端到端验收 | [ ] |
| F-06 | Qwen 合同分类 | /ai/classify | Mock + 真实 Qwen | Qwen 唯一路由 | Mock 通过，待真实调用 | [ ] |
| F-07 | 分类证据 | audit_classification_result | API 抽查 | 定位证据 | 待真实验收 | [ ] |
| F-08 | 要素展示 | extraction-v1、Vue | API/页面 | 五项齐全 | 待真实验收 | [ ] |
| F-09 | 风险规则与大模型 | risk_rule、risk-audit-v1 | 12 类样本 | 等级/依据/建议 | 待真实验收 | [ ] |
| F-10 | 标准条款 CRUD | /api/admin/standard-clauses | ADMIN 权限验收 | 增删改查 | 待接口验收 | [ ] |
| F-11 | 条款比对 | clause_comparison_result | 三种状态样本 | MATCHED/DEVIATED/MISSING | 待真实验收 | [ ] |
| F-12 | 图文报告 | audit_report、Vue | 页面/PDF | 图表/定位/总结 | 待视觉验收 | [ ] |
| F-13 | 用户纠错 | /feedback | API/数据库 | 历史可追溯 | 待验收 | [ ] |
| I-01 | 多轮修改咨询 | /chat-advice | 连续三轮 | 定位/影响/风险 | 待真实 Qwen 验收 | [ ] |
| I-02 | 图谱跨条款风险 | ContractGraphRepository、CrossClauseRiskAnalyzer | 五类冲突样本 | 五类规则 | 待构造样本验收 | [ ] |
| S-01 | 项目概览 | docs/submission/project-overview.md | 内容复核 | 真实完整 | 待人工复核 | [ ] |
| S-02 | PPT 大纲 | docs/submission/ppt-outline.md | 内容复核 | 不夸大 | 待人工复核 | [ ] |
| S-03 | 详细方案 | docs/submission/detailed-solution.md | 内容复核 | 完整 | 待人工复核 | [ ] |
| S-04 | 演示视频脚本 | docs/submission/demo-video-script.md | 按脚本录制 | 可复现 | 尚未录制 | [ ] |
| S-05 | 用户手册 | docs/submission/user-manual.md | 新用户复现 | 可操作 | 待复现 | [ ] |
| S-06 | 模型与数据说明 | docs/model、docs/submission | 事实核对 | 不虚构微调 | 待人工复核 | [ ] |
| S-07 | 团队工作记录 | team-work-log-template.md | 团队填写 | 可追踪 | 模板已建，内容待填 | [ ] |
| D-01 | 低配置运行 | low-resource-deployment.md | CPU 环境验收 | 不需 GPU | 待真实环境验收 | [ ] |
