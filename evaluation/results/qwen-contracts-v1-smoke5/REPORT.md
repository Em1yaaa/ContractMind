# 企业合同电子DOCX离线评测集 v1报告

生成时间：2026-09-12T17:39:33+08:00

> 本报告来自人工可控合成电子DOCX数据集，用于工程回归和比赛材料准备，不代表真实业务准确率。

## 评测概况

- 数据集：contracts_v1
- 数据集规模：30份；取得结果：5份；成功：5份
- 合同类型分布：LEASE=6, PURCHASE=6, SALES=6, SERVICE=6, TECHNOLOGY=6
- 风险等级分布：HIGH=10, LOW=10, MEDIUM=10
- Provider：qwen
- Model：qwen3.8-max

## 核心指标

| 指标 | 结果 |
|---|---:|
| 合同分类 Accuracy | 16.67% |
| 关键要素 Normalized F1 | 27.01% |
| 风险 Micro Precision | 100.00% |
| 风险 Micro Recall | 14.55% |
| 风险 Micro F1 | 25.40% |
| 风险 Macro F1 | 20.30% |
| Missing Clause F1 | 24.00% |
| 标准条款状态 Accuracy | 9.09% |
| 平均审核耗时 | 78.000秒 |
| P95审核耗时 | 92.000秒 |
| DEGRADED比例 | 100.00% |
| LLM_TIMEOUT比例 | 0.00% |
| LLM_ERROR比例 | 100.00% |

## Ground Truth风险分布

| Canonical risk type | Support |
|---|---:|
| ASYMMETRIC_LIABILITY | 5 |
| EXCESSIVE_LIQUIDATED_DAMAGES | 6 |
| LONG_PAYMENT_TERM | 10 |
| OVERBROAD_CONFIDENTIALITY | 8 |
| OVERBROAD_IP_OWNERSHIP | 5 |
| SUBJECTIVE_ACCEPTANCE | 5 |
| UNILATERAL_MODIFICATION | 5 |
| UNILATERAL_TERMINATION | 6 |
| UNLIMITED_LIABILITY | 5 |

## 表现最差的5个风险类型

| Risk type | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| ASYMMETRIC_LIABILITY | 5 | 0.00% | 0.00% | 0.00% |
| OVERBROAD_IP_OWNERSHIP | 5 | 0.00% | 0.00% | 0.00% |
| UNILATERAL_MODIFICATION | 5 | 0.00% | 0.00% | 0.00% |
| UNLIMITED_LIABILITY | 5 | 0.00% | 0.00% | 0.00% |
| OVERBROAD_CONFIDENTIALITY | 8 | 100.00% | 12.50% | 22.22% |

## 解读边界

- 风险按每份合同内的canonical type去重后计分，重复Finding不会增加FP。
- 要素同时输出原始值Exact与字段归一化结果；日期、金额、主体名称和付款周期采用字段规则。
- KEY_REQUIRED_MISSING与STANDARD_ITEM_MISSING分别统计，PARTIAL_MATCH不计为MISSING。
- 扫描件、OCR、印章和签名不属于本数据集主指标，后续应由scan_robustness_v1单独评测。
