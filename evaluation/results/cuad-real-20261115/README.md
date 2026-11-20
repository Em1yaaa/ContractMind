# CUAD 真实合同条款识别评测（2026-11-15）

## 目的

在公开的真实商业合同上测试条款识别能力，回答“离开合成集后系统还能找到多少条款”。本结果不是风险判断准确率，也不是法律盲审结论。

## 数据

- 来源：CUAD v1（Contract Understanding Atticus Dataset），HuggingFace `theatticusproject/cuad`，CC BY 4.0。
- 规模：从 510 份 SEC 公开合同中筛选 20 份，正文 12,000–40,000 字符。
- 类别：Uncapped Liability、Cap On Liability、Termination For Convenience、Ip Ownership Assignment。
- 查询：20 份 × 4 类 = 80 次。
- 合同为公开披露文件，包含公司名称，不属于企业内部合同，未做二次脱敏。

## 模型与调用

- Provider：`local`；模型：`Qwen3.8-27B-NVFP4`；服务：`https://<SELF_HOSTED_LLM_HOST>/v1`（已脱敏）。
- 未调用云端千问（dashscope）。
- temperature=0，max_tokens=2000，上下文截断 45,000 字符。
- 输出要求：逐字原文片段 JSON；无匹配返回空数组；解析失败重试一次。

## 指标

- Precision：命中预测片段 / 全部预测片段。
- Recall：命中标注片段 / 全部标注片段。
- F1：Precision 与 Recall 的调和平均。
- 存在性准确率：预测“有/无”与 CUAD 标注“有/无”一致的比例。

匹配规则：归一化后互为子串，或长度 ≥30 且相似度 ≥0.6。

## 结果

| 指标 | 数值 |
|---|---:|
| 查询数 | 80 |
| 预测 / 标注片段 | 129 / 97 |
| Micro Precision | 54.3% |
| Micro Recall | 76.1% |
| Micro F1 | 63.4% |
| 存在性准确率 | 81.3%（65/80） |
| 调用失败 | 0 |
| 平均 / P95 / 最大耗时 | 13.4s / 27.8s / 52.7s |
| 累计 Token | 485,055 |

分类别结果见 `metrics.json` 与报告正文。

## 文件

- `predictions.json`：逐查询的 gold、预测片段、耗时、Token。
- `metrics.json`：分类别与 micro 指标。
- `selected_contracts.json`：20 份合同标题。
- `run.json`：模型、参数、时间与口径。

## 限制

- 英文公开合同，不代表中文企业合同。
- CUAD 标签是条款类别，不是风险等级；本结果不能表述为风险识别准确率。
- 类别语义存在交叠（Uncapped/Cap、IP Ownership/License），匹配口径会影响分数。
- 未做法务盲审，未做多次重复与置信区间。
- `local` 为远程自托管 HTTPS 服务，不是本机离线推理。
