# 数据库

正式 MySQL 8，ORM SQLAlchemy 2，同步 PyMySQL；开发 SQLite 采用 WAL + foreign_keys。数据库连接不会隐式回退。配置和建库见 README / `scripts/create_mysql.sql`。

## 20 张业务表

| ORM 模型 | 职责与关键关联 |
|---|---|
| User | 唯一 username，password_hash，ADMIN/REVIEWER，enabled，last_login |
| RevokedToken | JWT jti 唯一，退出撤销，expiry |
| ContractType | 唯一 code，11 种分类目录 |
| Contract | owner_id，原文件名、UUID存储名、SHA256、类型、当前版本、状态、分数 |
| ContractPage | contract_id + review_version，页尺寸、OCR原始/规范文本、blocks、图路径 |
| ContractClause | 版本、编号、标题、正文、页区间、字符偏移、bbox |
| ContractElement | 版本、字段key/value、规范值、原文与置信度/位置 |
| ReviewTask | 合同、版本、provider/model/Prompt、阶段/进度、失败、历史快照 |
| RiskRule | 唯一code、适用类型、关键词、正则、等级、建议、开关 |
| RiskFinding | 原文、证据、位置、等级、影响、建议、规则/模型及调用关联 |
| StandardClause | 唯一code、合同类型、类别、标准内容、required、召回词、开关 |
| ClauseComparison | 版本、标准引用/快照、原条款、状态、相似度、差异 |
| MissingClause | 版本、名称/类别、等级、原因和推荐条款 |
| VisualFinding | 版本、页码/bbox、SEAL/SIGNATURE、状态、裁图、来源、主体未验证 |
| ChatSession | 合同与创建用户 |
| ChatMessage | 会话、role/content、引用、修订数据、provider/model |
| Feedback | user_id + risk_finding_id 唯一；正确/误报/修正；版本和模型溯源 |
| PromptVersion | prompt_name + prompt_version 唯一，内容hash和版本内容 |
| LLMCallLog | task/contract/Prompt、provider/model、耗时、usage、状态和输入hash |
| Evaluation | 数据集hash、样本数、metrics、synthetic、task IDs、反馈IDs快照 |

主要记录含创建/更新时间，长文本 MySQL 使用 LONGTEXT，JSON 列存储几何、分数明细和结构结果。合同关联数据按外键级联删除，用户/配置引用按模型约束处理，删除标准不破坏历史快照。分页列表风险计数使用聚合子查询，避免逐合同查询风险。

## 迁移与 Seed

初始迁移 `backend/alembic/versions/1d0dda5fda08_initial_schema.py` 是固定 DDL，不在迁移中调用动态 create_all。MySQL 表含 utf8mb4 设置。

```powershell
.venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head
.venv/Scripts/python.exe -m app.scripts.seed
```

Seed 按唯一 code/username/Prompt version 判重，创建 19 规则、17 标准、11 类型、8 Prompt 和环境变量管理员；重复运行不覆盖人工配置及密码。业务 schema 修改新增迁移；回滚迁移可能删除数据，先备份。

已在隔离的 MySQL 8.0.26 数据目录和 13307 端口完成真实迁移、中文写入、DOCX/PDF 审核/报告/对话/反馈验证，未更改既有 MySQL80 服务或猜测其密码。验证实例不作为演示数据库。见 `verification/api_smoke_mysql.json`。

备份需同时覆盖数据库和 `storage/contracts/pages/crops/reports`；SQLite 使用停服备份或数据库 backup API，不能只复制正在写入的主 `.db` 忽略 WAL。MySQL 用 mysqldump，密钥单独保管。
