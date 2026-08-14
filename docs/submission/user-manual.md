# ContractMind 用户手册

## 1. 启动与访问

在 `D:\Code\workspace\fwwb_ContractMind` 按顺序执行：

```powershell
.\scripts\start-infrastructure.ps1
.\scripts\start-ai-service.ps1 -QwenTimeoutSeconds 120
.\scripts\start-backend.ps1 -QwenTimeoutSeconds 120
.\scripts\start-frontend.ps1
.\scripts\verify-running.ps1
```

浏览器访问 `http://127.0.0.1:5173`。账号与密码由管理员通过真实 `.env` 和数据库维护，文档不记录密码。

## 2. 登录与角色

登录后首页显示用户名、显示名称和角色。ADMIN 可进入审核任务和标准条款管理；LAW_USER/USER 只能访问自己拥有的合同。若 Token 过期，页面清理会话并返回登录页。

## 3. 上传合同

进入“合同工作台”，点击“上传合同”，可填写合同名称并选择 PDF、DOCX、JPG、JPEG 或 PNG，单文件最大 50 MB。请使用已匿名化、授权用于演示的合同。扩展名与真实文件签名不一致会被拒绝。

## 4. 发起统一审核

在合同列表点击“审核详情”，点击“开始完整审核”。页面每两秒查询一次状态，依次展示文档解析、类型识别、要素抽取、风险审核、知识图谱、报告生成和完成。运行期间按钮禁用；SUCCESS 或 FAILED 后停止轮询。重复运行请求由后端返回 409，不会创建两个并行任务。

## 5. 查看结果

- 审核概览：类型、置信度、风险等级、结果数量和版本。
- 关键要素：双方、日期、金额、期限、争议解决的原始值、标准化值和证据。
- 风险清单：等级、原因、依据、修改建议及原文位置。
- 标准条款比对：MATCHED、DEVIATED、MISSING 和补充建议。
- 合同知识图谱：实体节点、关系边及跨条款风险。
- 审核报告：内嵌 HTML；点击“打印 / 导出 PDF”，在浏览器打印对话框中选择“另存为 PDF”。

## 6. 反馈与修改咨询

在报告页选择反馈目标（分类、要素、风险、条款比对或整份报告）和反馈类型（正确、错误、遗漏或人工修改）；人工修改可以填写正确内容。系统记录操作者和当前审核版本。修改咨询中输入具体问题，Qwen 返回摘要和受影响条款建议；会话上下文保留在当前用户的咨询会话中。不要输入密码、Key 或无授权个人信息。

## 7. ADMIN 功能

审核任务页按状态查看 task、stage、attempt、worker 和错误码。只有 FAILED 任务显示“重试”，重试创建新的用户审核任务，不篡改旧失败记录。标准条款页可按合同类型查看、新增、编辑和删除条款；比赛演示建议只使用预先准备的匿名条款，避免现场误改。

## 8. 安全停止

```powershell
.\scripts\stop-applications.ps1
```

该脚本只停止由本项目脚本登记的 AI、后端和前端进程，不停止 Docker 数据服务。不要执行 `docker compose down -v`。模型输出用于辅助审核，不构成法律意见。
