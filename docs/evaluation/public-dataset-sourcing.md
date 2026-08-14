# 公开合同评测数据来源审计

## 结论

截至 2026-07-19，尚未发现一个可以直接满足 ContractMind 全部要求的公开数据集：中文、五类合同各 10 份、六项要素金标准、当前 12 类风险金标准、明确许可、development/test 拆分，并且由未查看 Qwen 预测的独立标注者完成标注。

因此项目继续保持 `NOT_EVALUATED`。公开数据只作为候选原文来源；合同类型、甲乙方、签署日期、金额、履行期限、争议解决方式以及 12 类风险必须重新进行独立盲标和复核。

## 已确认来源

### CUAD v1

- 官方来源：The Atticus Project。
- 内容：510 份英文商业合同、13,000 多个专家标签、41 类审阅条款。
- 数据集许可：CC BY 4.0。
- 本地位置：`.runtime/evaluation-sources/cuad/`，仅在 D 盘运行目录，已排除 Git。
- 适用：采购/供应、销售/分销、外包/服务候选池和部分风险条款参考。
- 限制：没有足够的 NDA 和劳动合同；现有标签不等于 ContractMind 的六项要素及 12 类风险标签。CUAD datasheet 还提示其底层 EDGAR 合同权利状态需要使用者自行审查。

### ContractNLI

- 官方来源：Stanford NLP / Hitachi America。
- 内容：607 份英文 NDA，17 个假设及证据标注。
- 数据集许可：官方页面列明 CC BY 4.0。
- 适用：从中抽取 10 份 NDA 候选。
- 许可确认：数据负责人已于 2026-07-19 明确接受官方页面使用条款。
- 本地位置：`.runtime/evaluation-sources/contract-nli/`，仅在 D 盘运行目录，已排除 Git，并保留原始 `LICENSE`、`TERMS` 和 README。
- 限制：现有 NLI 标签不等于本项目金标准，仍须独立盲标六项要素和 12 类风险。

### 中国政府合同示范文本

- 国家市场监督管理总局合同示范文本库明确供公众查阅、下载和参照使用，包含买卖、服务等类型。
- 人社部门提供劳动合同示范文本；国家知识产权局提供代理委托合同示范文本。
- 优点：中文、结构规范、适合生成明确标记的人工合成合同。
- 限制：相关页面未统一声明 CC 或开放数据许可证。未经许可确认，不计入 `PUBLIC_LICENSED`；可在记录来源的前提下作为模板，制作并标记为 `SYNTHETIC_LABELLED` 的样本，但不能冒充真实合同。

## 目标样本表

| 类型 | 目标 | 当前可进入候选池 | 仍需处理 |
|---|---:|---:|---|
| PURCHASE | 10 | CUAD 可筛选 10 | 人工确认类型、许可链和六项要素 |
| SALES | 10 | CUAD 可筛选约 9，需补 1 | 补样并人工确认 |
| NDA | 10 | 已从 ContractNLI 建立 10 份候选 | 独立盲标并复核 |
| OUTSOURCING | 10 | CUAD 可筛选 10 | 人工确认类型、许可链和六项要素 |
| EMPLOYMENT | 10 | 未找到满足全部条件的现成中文开放集 | 获得书面授权，或用政府模板制作明确标记的人工合成集 |

候选标题匹配不是金标准。`evaluation/build_public_candidate_manifest.py` 只生成待审核队列，不会填写 `gold_type`、要素或风险。

## 推荐拆分

- 固定 50 份后再分层拆分：development 每类 6 份，共 30 份；test 每类 4 份，共 20 份。
- 同一模板、同一合同的修订版或高度相似文本必须进入同一 split，避免泄漏。
- test 原文和标签应存放在 `evaluation/private/test/` 或独立受控目录，禁止进入 Git、演示包和 Prompt 调优流程。
- 标注者 A 在看不到任何 Qwen 输出的环境中标注；标注者 B 独立复核；争议由第三人裁决。

## 风险覆盖检查

最终 50 份数据必须以矩阵方式检查当前 12 类白名单。每类至少包含正例和负例；另设完全无风险样本。不能为了凑数把“未提及条款”一律标成风险，必须遵循 `evaluation/risk/annotation-guideline.md` 并保存证据段落。

## 本地操作

```powershell
cd D:\Code\workspace\fwwb_ContractMind
.\ai-service\.venv\Scripts\python.exe evaluation\build_public_candidate_manifest.py
```

输出位于：

```text
D:\Code\workspace\fwwb_ContractMind\.runtime\evaluation-sources\candidate-manifest.csv
```

只有完成许可复核、脱敏、双人盲标、冻结 split 后，才能导入三个正式 `dataset.jsonl` 并解除 `NOT_EVALUATED`。
