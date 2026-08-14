# 要素标注规范

每行包含 `sampleId`、数据来源、拆分和 `expectedFields`。字段至少包括 PARTY_A、PARTY_B、SIGNING_DATE、CONTRACT_AMOUNT、PERFORMANCE_TERM，并按赛题口径标注 DISPUTE_RESOLUTION。缺失字段使用空字符串，不得猜测；证据位置单独记录段落、页码、偏移和 boundingBox（可用时）。标准答案不得来自被测模型。
