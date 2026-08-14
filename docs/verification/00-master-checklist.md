# 比赛总验收清单

只有记录了命令、日期、样本和输出证据后才能勾选。

- [x] Docker Compose 只启动 MySQL、RabbitMQ、MinIO。
- [x] 默认 RabbitMQ 只声明 `contract.audit.*`。
- [x] PDF、DOCX、图片和扫描 PDF 均完成真实解析验收。
- [ ] 五种主合同类型真实评测 Accuracy ≥ 85%。
- [ ] 五项关键要素真实评测 F1 ≥ 80%。
- [ ] 至少 10 类风险真实评测 Precision、Recall 均 ≥ 75%。
- [ ] 报告含定位、等级、建议和缺失条款，并成功打印为 PDF。
- [ ] 反馈、图谱、五类跨条款规则和修改咨询完成现场验收。
- [x] 密钥、真实合同、`.env` 未进入提交包。
- [x] 三端测试、Compose 校验、关键词扫描和只读端到端验收均通过。

当前不能勾选指标项：数据状态为 `NOT_EVALUATED`。

## 2026-07-19 统一审查

- [x] 后端完整测试和打包通过。
- [x] AI pytest 与 Ruff通过，自动测试无真实 Qwen 网络调用。
- [x] 前端 type-check 与 build 通过。
- [x] Compose 与 PowerShell 语法通过。
- [x] 三个容器 healthy，`contract.audit.queue` 消费者为 1。
- [x] 401/403、ADMIN/USER、所有者隔离通过。
- [x] DOCX、文本 PDF、普通图片、旋转图片、扫描 PDF 上传与异常文件校验通过。
- [x] 旋转 OCR 返回 90° 且置信度通过。
- [x] 已有完整审核的分类、要素、条款、图谱、报告、反馈和咨询可查询。
- [x] task/version 一对一与重试幂等通过。
- [ ] 分类 Accuracy ≥ 85%（NOT_EVALUATED）。
- [ ] 要素 F1 ≥ 80%（NOT_EVALUATED）。
- [ ] 风险 Precision/Recall ≥ 75%（NOT_EVALUATED）。

## 2026-08-14 最终收口复审

- [x] 后端 103 项测试与可执行 JAR 打包通过。
- [x] AI Service 20 项 pytest、Ruff 通过。
- [x] 评测设施 6 项测试通过，空 gold/prediction 正确保持 `NOT_EVALUATED`。
- [x] 前端 type-check 与生产构建通过。
- [x] MySQL、RabbitMQ、MinIO healthy，AI/后端/前端 HTTP 200，审核消费者为 1。
- [x] 管理员登录、ADMIN ping、匿名 `/me` 401、合同列表、已有成功审核、HTML报告和图谱只读验收通过。
- [x] 实库 5 个 task 对应 5 个 version，重复 task version 为 0；12 条风险规则、24 条标准条款存在。
- [x] 实库存在 `qwen-plus` 调用记录；未输出 API Key、Token 或合同正文。
- [x] 新增显式打印/导出 PDF 按钮，以及正确、错误、遗漏、人工修改四类结构化反馈界面。
- [x] 比赛 ZIP、BUILD-REPORT 与逐文件 SHA-256 清单已生成，源目录和成品敏感扫描通过。
- [ ] 五类独立人工评测指标仍为 `NOT_EVALUATED`，禁止用工程测试代替。
- [x] 项目介绍 PPT 已生成并完成逐页渲染检查。
- [ ] PDF 打印视觉效果、演示视频和团队签字记录仍需人工完成。
