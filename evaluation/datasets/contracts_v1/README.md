# contracts_v1

这是 30 份人工可控合成的企业电子 DOCX 合同评测集。文件没有使用真实企业合同或个人信息，也没有把风险标签写进合同正文。

## 分布

| 类型 | LOW | MEDIUM | HIGH | 合计 |
|---|---:|---:|---:|---:|
| PURCHASE | 2 | 2 | 2 | 6 |
| SALES | 2 | 2 | 2 | 6 |
| SERVICE | 2 | 2 | 2 | 6 |
| TECHNOLOGY | 2 | 2 | 2 | 6 |
| LEASE | 2 | 2 | 2 | 6 |
| 合计 | 10 | 10 | 10 | 30 |

合同 ID 固定为 `PUR-001` 至 `PUR-006`、`SAL-001` 至 `SAL-006`、`SER-001` 至 `SER-006`、`TEC-001` 至 `TEC-006`、`LEA-001` 至 `LEA-006`。每份合同都有标题、编号、主体、金额、日期、正文与签署区，并使用多种标题、措辞、条款顺序、元数据布局和字体。

评测集使用较宽的业务类型族。生产分类的 `OUTSOURCING` 归入 `SERVICE`，`TECH_SERVICE` 与 `SOFTWARE` 归入 `TECHNOLOGY`；原始预测仍保存在逐合同结果中，映射只用于分类 Accuracy，配置同时写入 manifest 和指标结果。

## 内容

- `documents/`：30 份主评测 DOCX。
- `ground_truth/`：逐合同 JSON 标注，含类型、风险层级、关键要素、canonical 风险证据、Missing 和标准条款预期。
- `manifest.json`：稳定 ID、相对路径、类型、风险层级和 DOCX SHA-256。

第 3 号样本均保留甲乙方名称，但省略信用代码、地址、授权代表与履约资格，标准状态为 `PARTIAL_MATCH`，且不进入 Missing。第 2、4、5、6 号样本分别形成通知送达、不可抗力、争议解决、责任上限等边界；责任上限条款存在无限责任偏差时按 `DEVIATION` 标注，避免同时标成 MISSING。

## 校验

```powershell
.\.venv\Scripts\python.exe -m evaluation.validate_dataset --dataset contracts_v1
```

校验器检查数量、ID、类型与风险层级分布、canonical 类型、证据原文、DOCX 哈希、日期和金额归一化、履行日期顺序、Missing/标准状态矛盾，以及生产审核代码对 Ground Truth 的隔离。

本集合与规则开发存在重叠，结果只能作为合成回归证据。第一次真实模型评测完成后，还需由未参与生成的法务人员盲审标注，并建立独立的真实脱敏测试集。
