# ContractMind 手机端 1.3

安装包：`dist/ContractMind-Mobile-1.3.apk`。应用名为ContractMind，可覆盖安装同签名的1.0/1.1/1.2版本。

## 使用

- 默认服务器：`http://172.11.22.22:8001`。点右上角账号按钮，修改地址并使用现有系统账号登录。校园服务当前不可用时，主界面仍可使用预置样本。
- 顶栏可切换“本地大模型”和“千问3.8”；真实审核与问答使用与网页相同的后端API，密钥仍在服务器管理。
- 审核页提供“上传合同”。支持单份PDF/DOCX，或同一合同的多张JPG/PNG，最多50张、合计30MB。Android通过系统文件选择器授权，不申请存储或相册权限。
- 多图可上下移动，点击“按名称排序”采用自然数字排序；按当前确认顺序上传。
- 自行上传的合同只有在登录并连接成功后才提交真实审核；任务按服务器进度完成，失败不会套用预置报告。
- 预置科研合作协议使用原a1～a4图片。按下“开始审核”后，约10秒完成不显示倍速标识的加速流程回放，流程时钟呈现约4分钟的过程。该回放不调用真实模型，数据来源说明保留在设置及报告中。
- 合同管理、要素、风险、标准比对、视觉候选、报告和合同问答在连接后读取真实数据；预置样本有独立的固定资料和回复。
- Android原文复制、打印/另存PDF使用系统功能；报告和修改建议仍需人工复核。

## 推荐录像路线

总览 → 审核 → 选择科研合作协议 → 调整照片顺序 → 按名称排序 → 开始审核 → 观看约10秒快进 → 风险原文定位 → 要素/标准比对/视觉审核 → 合同管理 → 两个规则库 → AI合同助手。

预置对话可使用：

1. 项目经费如何分配？
2. 将知识产权条款改为五方共同所有
3. 保留上一版，进一步补充对外许可须共同书面同意

## 重新构建与检查

需要JDK17、Android SDK Platform35、Build Tools35.0.0；Gradle8.10.2、Android Gradle Plugin8.7.3。已缓存依赖时可断网构建，首次构建可能下载依赖。

```powershell
# 在项目根目录
powershell -ExecutionPolicy Bypass -File mobile-demo/scripts/build.ps1 -Offline
.\.venv\Scripts\python.exe mobile-demo/scripts/preview.py
.\frontend\node_modules\.bin\playwright.cmd test -c mobile-demo/playwright.config.cjs
.\.venv\Scripts\python.exe mobile-demo/scripts/verify_package.py
```

电脑预览地址：`http://127.0.0.1:5185`。浏览器直连服务仍受CORS规则限制；安卓APK使用原生HTTP通道请求已配置服务器，不需要改动正式后端的CORS配置。

## 验证边界

7项Playwright流程检查使用Mock API，不调用真实Qwen。覆盖文案、手机宽度、排序、10秒回放、文件上传、任务与结果、模型切换/问答、规则更新和连接失败。检查记录在`verification/playwright.json`。

APK构建和签名检查、资源一致性与权限检查见`verification/package.json`。仅声明INTERNET权限；未打包账号、密码、Token或API密钥。密码和登录令牌仅在当前会话内使用。

校园服务器当前不可用，未声称已经实连校内模型；没有连接安卓真机或模拟器，文件选择、网络、剪贴板和打印仍需在目标手机验收。

原始参考图片与正式frontend/backend、数据库和审核逻辑没有改动。详情见`UPDATE_1.1.md`与`UPDATE_1.2.md`与`UPDATE_1.3.md`，没有执行Git操作。

技术参考：[Android AGP8.7环境要求](https://developer.android.com/build/releases/agp-8-7-0-release-notes?hl=en)、[Android本地WebView内容](https://developer.android.com/develop/ui/views/layout/webapps/load-local-content)。
