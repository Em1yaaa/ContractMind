# 成本与耗时

状态：`NOT_EVALUATED`。预测文件必须逐样本保存 modelName、promptVersion、executedAt、latencyMs、inputTokens、outputTokens、requestStatus；汇总脚本统计总 token、总耗时和失败请求。没有正式数据运行前不估算或虚构成本。
