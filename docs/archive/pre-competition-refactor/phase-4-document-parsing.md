# ContractMind 第四阶段：合同文档解析与文本预处理

## 实现范围与设计调整

支持 PDFBox 3.0.8 提取 PDF、Apache POI 5.5.1 提取 DOCX 段落和表格、FastAPI + PaddleOCR 3.7.0 图片 OCR，以及文本清洗、重叠分段、解析任务、状态/内容/chunk 查询和前端预览。没有引入 RabbitMQ、Redis、LLM、Prompt、RAG、Embedding 或 Milvus。

当前采用同步解析：接口会等待解析完成，OCR 最长等待 120 秒；数据库任务模型和业务边界保留，下一阶段可替换成 RabbitMQ 异步消费。这样不会引入进程重启即丢失任务的内存异步队列。

扫描 PDF 当前返回 `SCANNED_PDF_OCR_REQUIRED`，不会自动逐页 OCR。越权仍统一返回 404。重解析失败只新增失败任务并保留旧成功内容。

## V004 增量迁移

只执行 [V004__create_document_parsing_tables.sql](../docker/mysql/migrations/V004__create_document_parsing_tables.sql)。它新增：

- `contract_parse_task`：PENDING/PARSING/SUCCESS/FAILED 任务。
- `contract_parsed_content`：每份合同唯一的最新成功内容。
- `contract_text_chunk`：带顺序、偏移和字符数的分段。

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
docker cp .\docker\mysql\migrations\V004__create_document_parsing_tables.sql contractmind-mysql:/tmp/V004.sql
docker exec -it contractmind-mysql mysql -uroot -p -e "source /tmp/V004.sql"
```

验证：

```sql
USE contractmind;
SHOW TABLES LIKE 'contract_parse%';
SHOW TABLES LIKE 'contract_text_chunk';
SELECT COUNT(*) FROM contract;
SELECT COUNT(*) FROM sys_user;
```

不要执行 `docker compose down -v`。已有数据库只执行 V004；`init.sql` 只供未来全新数据卷初始化。

## 新增环境变量

```text
OCR_SERVICE_BASE_URL=http://localhost:8000
OCR_CONNECT_TIMEOUT_SECONDS=5
OCR_READ_TIMEOUT_SECONDS=120
```

本次只更新 `.env.example`，没有修改真实 `.env`。Spring Boot 与 OCR 都在 Windows 本机运行，因此使用 `localhost:8000`。

## OCR 环境安装

所有虚拟环境、pip 缓存和模型目录应放在 D 盘：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind\ai-service
py -3.11 -m venv .venv
$env:PIP_CACHE_DIR='D:\Code\workspace\fwwb_ContractMind\.pip-cache'
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

`paddleocr` 与 `paddlepaddle` 体积较大。第一次启动会下载模型；可先设置模型缓存到 D 盘：

```powershell
$env:PADDLE_HOME='D:\Code\workspace\fwwb_ContractMind\.paddle'
$env:PADDLE_PDX_CACHE_HOME='D:\Code\workspace\fwwb_ContractMind\.paddlex'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

如果 Windows CPU 安装失败，优先确认 Python 必须为 3.11 64 位并重新创建干净虚拟环境。Docker CPU 方案可作为后续部署备选，本阶段不要求 GPU、CUDA 或把大型模型打进项目仓库。

## 启动顺序

```powershell
# 1. MySQL 与 MinIO
Set-Location D:\Code\workspace\fwwb_ContractMind
docker compose up -d mysql minio

# 2. OCR（新终端）
Set-Location D:\Code\workspace\fwwb_ContractMind\ai-service
$env:PADDLE_HOME='D:\Code\workspace\fwwb_ContractMind\.paddle'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3. 后端（新终端，继续设置原有 JWT/MySQL/MinIO 变量）
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
$env:MAVEN_OPTS='-Djava.io.tmpdir=D:\Code\workspace\fwwb_ContractMind\.tmp'
mvn "-Dmaven.repo.local=D:\Code\workspace\fwwb_ContractMind\.m2" spring-boot:run

# 4. 前端（新终端）
Set-Location D:\Code\workspace\fwwb_ContractMind\frontend
$env:npm_config_cache='D:\Code\workspace\fwwb_ContractMind\.npm-cache'
npm.cmd run dev
```

OCR 健康检查：`Invoke-RestMethod http://localhost:8000/health`。

## 接口

- `POST /api/contracts/{id}/parse`
- `POST /api/contracts/{id}/reparse`
- `GET /api/contracts/{id}/parse-status`
- `GET /api/contracts/{id}/parsed-content`
- `GET /api/contracts/{id}/chunks?page=1&size=20`

先按第二/三阶段方法登录并保存 `$headers`，然后：

```powershell
Invoke-RestMethod -Method Post -Uri 'http://localhost:8080/api/contracts/1/parse' -Headers $headers
Invoke-RestMethod -Uri 'http://localhost:8080/api/contracts/1/parse-status' -Headers $headers
Invoke-RestMethod -Uri 'http://localhost:8080/api/contracts/1/parsed-content' -Headers $headers
Invoke-RestMethod -Uri 'http://localhost:8080/api/contracts/1/chunks?page=1&size=20' -Headers $headers
Invoke-RestMethod -Method Post -Uri 'http://localhost:8080/api/contracts/1/reparse' -Headers $headers
```

测试文件要求：PDF 必须有至少 20 个可复制字符且未加密；DOCX 使用 `.docx` 而不是旧 `.doc`；图片使用真实 JPG/JPEG/PNG。不要使用真实客户合同，验收文件必须脱敏。

## 错误码

`FILE_NOT_FOUND`、`UNSUPPORTED_FORMAT`、`ENCRYPTED_PDF`、`SCANNED_PDF_OCR_REQUIRED`、`CORRUPTED_DOCUMENT`、`OCR_SERVICE_UNAVAILABLE`、`OCR_EMPTY_RESULT`、`PARSE_INTERNAL_ERROR`。重复解析返回 409 `PARSE_ALREADY_RUNNING`；越权和不存在合同返回 404；未登录返回 401。

## 前端验收

进入 `/contracts`，打开合同详情：开始解析按钮在 PARSING 时禁用；失败显示错误码和重试；成功显示解析器、完成时间、字符/段落数，可切换原始文本与清洗文本，并分页展开 chunk。文本用普通文本绑定，不使用 `v-html`，单次预览最多 20,000 字符。

## 测试

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
mvn "-Dmaven.repo.local=D:\Code\workspace\fwwb_ContractMind\.m2" test

Set-Location D:\Code\workspace\fwwb_ContractMind\ai-service
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .

Set-Location D:\Code\workspace\fwwb_ContractMind\frontend
npm.cmd run type-check
npm.cmd run build
```

## 学习顺序

1. PDFBox 的 `PDDocument`、加密检测、文本层和扫描 PDF 区别。
2. POI 的段落、表格、OOXML ZIP 结构和 ZIP Bomb 防护。
3. FastAPI `UploadFile`、Pydantic 响应模型、HTTP 超时和 PaddleOCR 推理结果。
4. 为什么文件解析应在长事务外完成，最终结果再用短事务原子替换。
5. 条件更新防并发、失败任务与旧成功内容共存、段落优先的重叠 chunk。

常见问题：8000 不通会得到 `OCR_SERVICE_UNAVAILABLE`；PDF 无文字层会得到 `SCANNED_PDF_OCR_REQUIRED`；损坏 DOCX 会得到 `CORRUPTED_DOCUMENT`；模型首次下载慢属于正常现象。端口或本地环境冲突请先检查后再由你决定是否调整。
