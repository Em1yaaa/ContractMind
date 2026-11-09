# ContractMind 比赛展示静态原型

这是与正式系统隔离的 Vue 3 高保真静态原型。页面只使用本地模拟数据，不连接后端、数据库、OCR、Vision 或 Qwen 服务。

## 启动

```powershell
cd D:\Code\workspace\fwwb\ContractMind\ui-prototype
npm install
npm run dev
```

浏览器打开：<http://127.0.0.1:4173>

生产构建与交互检查：

```powershell
npm run build
npm run test:e2e
```

开发服务运行时，可重新生成比赛截图：

```powershell
npm run capture
```

截图保存在 `screenshots` 目录。

## 页面入口

| 页面 | 地址 | 展示重点 |
| --- | --- | --- |
| 登录页 | `/#/login` | LegalTech 品牌叙事、演示账号、安全边界 |
| 智能工作台 | `/#/dashboard` | 核心能力、指标、审核流程和任务队列 |
| 合同智能审核 | `/#/upload` | 文档上传、多张扫描件排序、审核编排 |
| 合同中心 | `/#/contracts` | 合同资产、风险分布、状态筛选 |
| 审核详情 | `/#/review` | 原文证据、风险解释、建议、标准比对、视觉审核、报告 |
| AI 合同问答 | `/#/chat` | 基于证据的多轮问答与条款改写 |
| 规则与标准库 | `/#/knowledge` | 风险规则、企业标准条款与版本治理 |

## 演示账号

- 账号：`admin`
- 密码：`Demo@2026!`

账号仅用于静态交互演示，登录过程不发送任何网络请求。

## 设计说明

设计依据 `ui-ux-pro-max` 的设计系统流程生成并保存在 `design-system/contractmind-prototype/MASTER.md`。视觉采用深海军蓝智能工作区、暖白合同纸张、可信蓝操作色、青绿色 AI 状态色和克制的风险语义色。重点页面使用“原文文档 + 解释面板”的审查桌布局，让每项风险在同一视线内呈现原文、原因、影响和修改建议。

所有图标来自 `lucide-vue-next`，没有外部图片和字体依赖。动效会尊重系统的 `prefers-reduced-motion` 设置。
