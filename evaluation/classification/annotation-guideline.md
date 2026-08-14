# 分类标注规范

每行 JSON 必须包含 `sampleId`、`split`、`sourceType`、`sourceLicense`、`expectedType`。标注者只能依据原合同独立判断，不能查看模型预测。开发集可用于 Prompt 优化，测试集必须在最终冻结前隔离。冲突样本由第二名标注者复核并记录裁决，不删除难例。
