# 架构

## 请求与任务边界

FastAPI 路由负责认证、权限、参数和资源授权；Repository 统一版本查询/序列化；Service 编排业务。同步 SQLAlchemy Session 每请求/任务独立，SQLite 启用外键和 WAL，MySQL 连接池 pre-ping。数据库错误不回显 SQL 或凭据。

上传先校验再保存；重复的多图`files`字段按表单顺序规范方向并合成多页PDF，因此后续仍复用同一PDF解析、OCR、视觉和审核流水线。`POST /contracts/{id}/review` 返回 202，`LocalTaskRunner` 的两个后台工作线程执行 `ReviewPipeline.run(contract_id)`。队列有上限，合同状态通过条件更新阻止并发重审。当前只部署一个 Uvicorn 进程；未来可用 Celery 实现 TaskRunner，保持 Pipeline 和 HTTP 协议。

每阶段提交：PARSE → OCR → VISUAL_ANALYSIS → CLASSIFICATION → ELEMENT_EXTRACTION → CLAUSE_SPLITTING → RISK_ANALYSIS → CLAUSE_COMPARISON → MISSING_CLAUSE → SUMMARY → REPORT。上传阶段体现在文件请求，Task 保存当前阶段、进度、起止、警告与失败原因。重启将未完成任务置失败，不删除阶段成果。

## 数据流

解析器输出 ParsedPage，PDF 坐标统一为渲染图像像素，OCR 输出 OCRBlock。Vision 在同一坐标系裁图。条款保留页码和字符偏移；证据定位优先匹配文字块，退化为页级位置。DOCX 采用逻辑页，不能当打印页。

LLMService 管理 Prompt、Provider、Pydantic、修复一次、日志和显式 Mock 回退。分类/要素/风险输出有原文验证；无法定位的模型证据被丢弃并提示。模型风险与数据库规则去重合并，缺失条款独立存储，评分完全由 Python 决定。

每次重审递增 review_version。页、条款、要素、风险、视觉、比较均分版本；ReviewTask.result_snapshot 保存对应分类、分数、总结和警告。历史查询不覆盖旧文件或旧结果。反馈绑定具体风险版本，聊天绑定合同和用户会话。

## 失败隔离

单页 OCR 失败保留页并继续其他页；无有效文本才结束为失败。单个模型分块/标准语义比对失败保留规则/候选和提示。视觉模型失败保留 CV 候选。PDF 失败保留 HTML。已提交阶段不回滚为全部空白。

## 目录与扩展点

`api` HTTP；`core` 配置/权限/日志；`models` ORM；`schemas` 输入输出；`parsers` 文档；`ocr` OCR接口；`vision` 候选与VLM；`llm` 模型网关；`risk_engine` 规则/合并/评分；`services` 用例；`report` 报告；`scripts` 初始化和验证。

扩展 OCR 实现 BaseOCRProvider；扩展模型实现 BaseLLMProvider；扩展视觉复核实现 BaseVisionProvider；字段变更新增 Alembic 迁移。更换本地模型无需更改风险业务。当前分类首块、字符分块和关键词召回是工程基线，不宣称具备全合同长上下文推理能力。

参考：[FastAPI 后台任务](https://fastapi.tiangolo.com/tutorial/background-tasks/)。本项目采用可替换的本地线程执行器，耗时审查不占用发起 HTTP 请求。
