# ContractMind 学习与开发路线

这份路线按“项目需要什么就学什么”安排，不要求先把全部技术学完。你已经掌握 Spring Boot、MyBatis、Vue 和 MySQL，因此应把它们作为主干，其他组件只学习当前模块需要的最小知识。

## 你的开发环境清单

### 现在必须安装

| 软件 | 建议版本 | 用途 | 验证命令 |
|---|---|---|---|
| Git | 当前稳定版 | 版本管理 | `git --version` |
| JDK | 17 LTS | 后端编译运行 | `java -version` |
| Maven | 3.9.x | 后端依赖与构建 | `mvn -version` |
| Node.js | 20.19+ LTS | Vue/Vite 工具链 | `node -v` |
| npm | 随 Node 安装 | 前端依赖 | `npm -v` |
| Python | 3.11.x | AI 服务 | `python --version` |
| Docker Desktop | 当前稳定版 | 一键运行中间件 | `docker --version` |
| Docker Compose | v2 | 多容器编排 | `docker compose version` |
| IntelliJ IDEA | 2024+ | Java 开发 | IDE About 页面 |
| VS Code | 当前稳定版 | Vue/Python 开发 | `code --version` |

Windows 11 推荐额外安装 WSL2 和 Ubuntu。所有 `.sh` 命令在 WSL2 Ubuntu 中执行。若电脑内存只有 8 GB，可以先只启动 MySQL、Redis、RabbitMQ、MinIO；开发向量检索时再启动 Etcd 和 Milvus：

```bash
docker compose --env-file .env up -d mysql redis rabbitmq minio
docker compose --env-file .env up -d etcd milvus
```

### 以后按需申请或安装

- Qwen/DashScope API Key：开始模型调用模块时申请，目前健康检查不需要。
- OCR：开发扫描件解析时安装 Tesseract OCR；第一版先完成 DOCX/PDF 文本解析。
- API 测试工具：可用 IntelliJ HTTP Client、Postman 或 Apifox，任选一个即可。
- 数据库客户端：IDEA Database、DBeaver 或 Navicat，任选一个即可。
- Nginx：本地开发暂时不必单独安装，部署阶段使用 Docker 镜像。

## 学习原则

1. 每次只学习当前迭代会用到的组件。
2. 先能用，再理解常见配置，最后学习原理和性能优化。
3. 每学一个组件都完成“启动、连接、写入、读取、故障查看”五项练习。
4. 不在本项目里直接复制无法解释的代码；重要类和配置要能用自己的话说明。

## 阶段 0：开发工具与 Docker（1–2 天）

学习目标：

- 理解镜像、容器、端口映射、数据卷和 Docker 网络。
- 会使用 `docker compose up -d`、`ps`、`logs`、`exec`、`down`。
- 理解 `.env` 为什么不能提交 Git。

完成标准：六个基础服务能启动，能根据日志判断哪个服务失败。

## 阶段 1：三个应用骨架（1–2 天，当前阶段）

### 后端需要学

- Maven 的 `pom.xml`、依赖、生命周期和 `mvn spring-boot:run`。
- Spring Boot 配置文件与 `${ENV:default}` 环境变量语法。
- REST Controller 和 Actuator health。
- Spring Security 的过滤器链、无状态 Session、公开与受保护接口。

练习：访问 `/api/health`；再访问受保护接口，观察未认证请求返回 401、已认证但权限不足返回 403 的区别。

### 前端需要学

- Vite 的开发服务器、构建命令和代理。
- Vue 3 `<script setup>`、`ref`、`onMounted`。
- Axios 请求与 TypeScript interface。
- Element Plus 组件的按页面使用方式。

练习：分别在后端开启和关闭时刷新首页，观察连接状态变化。

### AI 服务需要学

- Python 虚拟环境、pip 与 `pyproject.toml`。
- FastAPI 路由、Pydantic 配置和 Uvicorn。
- pytest 的最小测试写法。

练习：访问 `/health` 和 `/docs`，在 Swagger 页面调用健康接口。

完成标准：三个工程都能独立启动，前端显示“后端连接正常”，后端和 AI 测试通过。

## 阶段 2：登录与 JWT 鉴权（3–4 天）

学习顺序：

1. Spring Security 的 `PasswordEncoder`、`UserDetailsService` 和认证流程。
2. JWT 的 Header/Payload/Signature、过期时间；明确 JWT 不是加密。
3. MyBatis Plus 的 Entity、Mapper、Service 与分页。
4. Vue Router 路由守卫、Pinia 状态管理、Axios 拦截器。

开发成果：管理员初始化、登录接口、JWT 过滤器、获取当前用户、登录页面、受保护路由。不要把 JWT 放在 URL；日志不得输出密码或完整 Token。

## 阶段 3：合同上传与 MinIO（3–5 天）

先学习 HTTP multipart 上传、文件 MIME/扩展名校验、文件大小限制、对象存储的 bucket/object key、预签名 URL。开发合同元数据表、上传接口、MinIO 存储和文件列表。

安全重点：随机对象名、白名单格式、限制大小、禁止用户控制磁盘路径、真实合同不得作为测试数据提交。

## 阶段 4：RabbitMQ 异步任务（2–4 天）

先理解生产者、消费者、Exchange、Queue、Routing Key、ACK、重试和死信队列。只把“合同解析任务”异步化，不要一开始把所有操作都放入 MQ。

完成标准：上传后快速返回任务 ID，后台消费任务；失败能重试且不会无限循环。

## 阶段 5：文档解析与 OCR（5–7 天）

先支持 DOCX 和文本 PDF，再支持扫描 PDF/图片 OCR。学习 python-docx、PyMuPDF/pdfplumber、文本段落与页码定位、Tesseract。解析结果必须保留原文位置，供风险报告引用。

## 阶段 6：Qwen API 与结构化抽取（5–7 天）

学习大模型消息结构、Token、temperature、超时、限流、重试、结构化 JSON 输出、Pydantic 校验和成本统计。先做合同分类与五个关键要素抽取，再做风险识别。

不要先学习模型训练；第一版用 API + 评测集完成稳定链路。Prompt 不写死在 Controller 中，应版本化管理。

## 阶段 7：Embedding 与 Milvus（4–6 天）

学习向量、余弦相似度、切片、Embedding、Collection、索引和 Top-K。用标准条款做小规模检索练习，再接入条款比对。Etcd 是 Milvus 元数据依赖，当前不需要单独编程。

## 阶段 8：反馈、评测与报告（5–7 天）

实现人工确认/驳回、修改建议、审核报告与评测脚本。至少持续记录合同分类 Accuracy、要素抽取 F1、风险识别 Precision/Recall，并建立脱敏测试集。

## 阶段 9：部署与 DevOps（3–5 天）

学习多阶段 Dockerfile、Nginx 反向代理、日志、健康检查、资源限制、备份和 CI。先做单机 Docker Compose 演示部署，再考虑云服务器。生产环境必须替换开发密码并关闭不必要端口。

## 推荐的每周节奏

- 40%：实现当前迭代。
- 30%：学习当前组件并做最小实验。
- 20%：测试和排错。
- 10%：补文档、提交记录和演示素材。

每个阶段结束保留截图、测试结果、关键决策和问题记录，这些可以直接用于比赛要求的开发过程记录、详细方案与演示材料。
