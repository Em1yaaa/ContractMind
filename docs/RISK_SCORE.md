# 确定性风险评分 v1

0–100 分，越高表示系统发现的复核事项越多/越严重；不是违法概率、损失概率或自动签署结论。由 Python RiskScoreService 计算，LLM 不直接决定分数。

```text
单项风险分 = round(等级权重 × max(0.35, confidence) × 类型系数, 2)
等级权重：HIGH 16，MEDIUM 7，LOW 2
类型系数：UNLIMITED_LIABILITY / AMOUNT_CONFLICT 为1.25，其余1
required缺失：HIGH 7，MEDIUM 4，LOW 2
视觉复核：MISSING 5，UNCERTAIN 2，DETECTED 0
最终分数 = min(100, round(所有分项之和))
```

分档：0–20 低，21–40 较低，41–60 中等，61–80 较高，81–100 高。页面“综合风险评分”与 Dashboard 都使用同一保存值。高风险合同统计阈值 >60。

例如一项 HIGH 无限责任、置信度0.86：16×0.86×1.25=17.2；一项中等缺失+4；一处 UNCERTAIN+2，总分23（较低）。较低不等于可以直接签署，必须看风险具体内容。

score_breakdown 保存所有分项、raw_total、cap、formula_version 和等级；重审不同规则/标准/模型可能改变风险与分数，旧版本快照保留。上限100可能使多份高风险合同同分，应结合风险清单排序人工处理。

缺失与已识别风险可能描述相关问题，v1没有跨类别因果去重；该限制在比赛讲解中应说明。置信度未校准，阈值/权重为演示政策，后续可用专家反馈制定新公式版本。pytest 检验确定性、空集合0、封顶100与合并结果。
