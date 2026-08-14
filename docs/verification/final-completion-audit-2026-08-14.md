# ContractMind 最终收口审查（2026-08-14）

## 结论

项目的可自动化工程要求已经完成并重新回归：统一审核主链路、权限、文件解析/OCR、RabbitMQ可靠性、审核版本幂等、Qwen严格结构化协议、标准条款、图谱、报告、反馈、咨询、管理员功能、启动/停止/验收脚本和安全比赛包均存在且通过最新检查。

项目仍不能声明赛题模型指标达标。原因不是代码失败，而是缺少不少于50份已授权、脱敏、与Qwen预测隔离的独立人工金标准。分类Accuracy、要素F1、风险Precision/Recall继续保持`NOT_EVALUATED`。

## 本轮修复与补齐

1. 修复Windows进程同时含`Path`和`PATH`时`Start-Process`抛出重复键、后端无法启动的问题。归一化仅发生在启动脚本进程，不修改用户/系统环境变量。
2. 新增`scripts/verify-end-to-end.ps1`，不打印密码、JWT或合同正文，只读验证登录、角色、ADMIN权限、匿名401、合同列表、已有成功审核、HTML报告和图谱。
3. 审核报告页面新增“打印/导出PDF”入口。
4. 用户反馈界面支持选择分类、要素、风险、条款比对或整份报告，并记录`CORRECT / INCORRECT / MISSING / EDIT`以及修正文本，关联当前审核版本。
5. 重跑全部测试、运行态检查、数据库只读一致性检查、敏感扫描和比赛包构建。

## 2026-08-14 验证结果

| 检查 | 结果 |
|---|---|
| Backend `mvn clean package` | 103 tests，0 failures，0 errors，BUILD SUCCESS |
| AI Service pytest | 20 passed |
| AI Service Ruff | All checks passed |
| Evaluation pytest | 6 passed |
| Evaluation正式运行 | `NOT_EVALUATED`，三个gold集合均为空 |
| Frontend type-check | passed |
| Frontend production build | passed；仅主chunk大于500kB警告 |
| Docker Compose config | passed |
| MySQL/RabbitMQ/MinIO | healthy |
| AI/Backend/Frontend | HTTP 200 |
| `contract.audit.queue` | consumers=1 |
| 只读端到端 | ADMIN登录、401、合同列表、成功审核、报告、图谱通过 |
| 实库审核版本 | task=5，version=5，重复task version=0 |
| 规则数据 | risk_rule=12，standard_clause=24 |
| 模型调用 | model_invocation_log=31，其中qwen-plus=4 |
| 比赛包敏感扫描 | source/copy/final package passed |

## 交付物

- 源码根目录：`D:\Code\workspace\fwwb_ContractMind`
- 比赛包目录：`D:\Code\workspace\fwwb_ContractMind\dist\competition-package`
- 比赛ZIP：`D:\Code\workspace\fwwb_ContractMind\dist\ContractMind-competition-package.zip`
- 包内构建报告：`BUILD-REPORT.md`
- 包内逐文件校验：`SHA256SUMS.txt`

比赛包不包含真实`.env`、API Key、JWT、密码、真实合同、私有评测原文、依赖缓存、构建缓存或Docker数据。

## 不能由代码代理完成的人工作业

1. 补齐10份EMPLOYMENT候选；现有候选为PURCHASE、SALES、NDA、OUTSOURCING各10份。
2. 数据负责人复核全部50份来源、许可、去重和脱敏。
3. 标注者在看不到Qwen预测的情况下标注合同类型、双方、日期、金额、履行期限、争议解决和12类风险；第二人复核并裁决争议。
4. 固定development/test拆分，冻结Prompt后运行真实预测，计算并签字确认Accuracy、P/R/F1、成本和错误分析。
5. 在浏览器中人工检查PDF分页、中文字体、表格和颜色，保存正式样例PDF。
6. 项目介绍 PPT 已生成并完成逐页渲染检查；仍需团队录制演示视频、填写真实成员与分工记录。这些人工证据不能由程序伪造为已由团队完成。
7. 当前机器缺少LibreOffice，A24 DOCX已完整提取正文，但没有通过页面PNG视觉渲染门禁。

## 数据与环境保证

- 未修改真实`.env`。
- 未显示或提交任何密钥、密码、JWT或合同全文。
- 未删除数据库、合同、任务、版本、反馈、MinIO对象或Docker卷。
- 未执行`docker compose down -v`。
- 未修改Java、Maven、Node、Python或Docker Desktop全局配置。
- Maven继续使用现有`D:\DveSoftWare\Maven\repository`。
