# API 使用

完整、与代码同步的请求/返回 Schema 见运行中的 `/docs`、`/redoc`、`/openapi.json`。基址 `/api/v1`。本机与模板后端端口均为8000。

## 认证

`POST /auth/login` JSON `{"username":"admin","password":"Demo@2026!"}`，成功返回 access_token/token_type/user。后续请求头 `Authorization: Bearer <token>`。`GET /auth/me` 查自己，`POST /auth/logout` 撤销当前 Token。密码以 Argon2 保存，登录失败有短时限流。

ADMIN 可查看所有合同并管理配置；REVIEWER 仅自己的合同。合同文件、页面图、裁图、报告、聊天均执行归属检查。Swagger 使用 HTTPBearer 授权。

## 核心端点

| 方法 | 路径 | 行为 |
|---|---|---|
| GET | /health | 无需登录，检查数据库 |
| GET | /contracts | 分页、搜索、类型/状态/风险筛选 |
| POST | /contracts/upload | 单文件使用multipart `file`；有序多图使用重复的`files`字段；返回201 |
| GET / DELETE | /contracts/{id} | 当前/指定 version 详情；删除关联数据及文件 |
| POST | /contracts/{id}/review、/re-review | 创建后台任务，返回 202；同合同忙时 409 |
| GET | /contracts/{id}/review-status | 当前 Task 阶段、进度、失败信息 |
| GET | /contracts/{id}/reviews | 历史 Task / 模型 / 版本 |
| GET | /contracts/{id}/pages、/clauses、/elements、/risks | 当前或 version 结果 |
| GET | /contracts/{id}/visual-findings、/clause-comparisons、/missing-clauses | 审核结果 |
| GET | /contracts/{id}/file | 原件，认证下载 |
| GET | /contracts/{id}/pages/{page_id}/image | 页图，OCR bbox 与此图像素一致 |
| GET | /contracts/{id}/visual-findings/{finding_id}/image | 视觉候选裁图 |
| GET | /contracts/{id}/report/html、/report/pdf | 认证导出，可带 version |
| GET / POST | /risk-rules、/standard-clauses | 查询 / ADMIN 新增 |
| PUT / DELETE | /risk-rules/{id}、/standard-clauses/{id} | ADMIN 修改 / 删除 |
| POST | /risks/{risk_id}/feedback | 正确/误报/修正；同用户同风险更新 |
| GET | /feedback | 权限范围内反馈列表 |
| GET | /feedback/export/json、/feedback/export/jsonl | ADMIN 导出反馈及模型/Prompt 溯源 |
| GET / POST | /contracts/{id}/chat/sessions | 会话列表/创建 |
| GET / POST | /chat/sessions/{id}/messages | 历史/发送，201 返回回复及 revision |
| GET | /dashboard/statistics | 指标、趋势、分布、近期合同、TOP 风险 |
| GET | /system/status、/llm/status | DB/模型/OCR/视觉及脱敏配置 |
| POST | /llm/test、/ocr/test、/vision/test、/database/test | ADMIN 主动验证；真实模型可能计费 |
| GET | /system/llm-calls、/system/prompts | ADMIN 调用元数据和 Prompt 版本 |
| GET | /evaluations | 实际持久化的评测记录 |
| POST | /evaluations/run-demo | ADMIN 运行 10 份合成 Mock 评测 |
| GET | /demo/contracts | 内置合成文件列表 |
| POST | /demo/contracts/{filename}/upload | 白名单 Demo 上传到当前账号 |

若本表中的简写与代码参数冲突，以 OpenAPI 为准；`docs/verification/openapi.json` 提供本次运行的快照。

多图上传只接受PNG/JPG/JPEG，服务端严格按multipart中重复`files`字段的出现顺序生成多页PDF，不按文件名二次排序。前端负责自然排序和人工调序。默认每张不超过30MB、最多50张且合计不超过100MB；对应配置为`MAX_UPLOAD_SIZE_MB`、`MAX_IMAGE_UPLOAD_COUNT`、`MAX_IMAGE_BATCH_SIZE_MB`。原来的单`file`调用保持兼容。

## 错误

统一返回 `{"code":"...","message":"...","detail":null,"request_id":"..."}`。400 文件/业务输入错误；401 Token；403 权限；404 资源；409 状态或编码冲突；413 文件超限；422 Schema；503 数据库不可用。Task 内部失败在状态接口显示，不伪装为空成功。PDF 下载使用 Blob，不把二进制当 JSON。

## 演示调用

```powershell
$base = 'http://127.0.0.1:8000/api/v1'
$login = Invoke-RestMethod "$base/auth/login" -Method Post -ContentType 'application/json' -Body '{"username":"admin","password":"Demo@2026!"}'
$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod "$base/contracts" -Headers $headers
```

完整上传/轮询/报告/聊天/反馈可执行 `python -m app.scripts.smoke --base-url http://127.0.0.1:8000`。禁止将 Token、合同原文或 API Key 写入共享日志。
