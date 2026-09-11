# 印章和签名辅助检查

本模块定位可疑视觉区域，**不鉴定印章真伪、授权、签署法律效力或笔迹身份**。合成 Demo 的红章与折线笔画是人工生成测试图，不是真实签字公章。

## 实现

`vision/detectors.py` 独立于 OCR。SealCandidateDetector 用红色 HSV 掩膜、形态学、轮廓和尺寸/形状过滤发现红色候选；DETECTED 仅表示检测到候选。黑白印章、浅色章、小章和红色装饰可能漏检/误检。

SignatureCandidateDetector 从 OCR 的签名/授权代表/签字等锚点定位签署区域，再检查附近图像笔画，过滤印刷横线。存在笔画但不能确认是手写签名时为 UNCERTAIN；明显空白签名栏可为 MISSING。无可靠锚点不直接推断“未签署”，而是提示人工复核。

VisualInspectionService 为每个候选保存页码、bbox、confidence、status、source、evidence_image、related_party、reason。related_party 仅来自附近文字，印章主体匹配目前统一 UNVERIFIED，不执行不可靠的印章内部文字法律认证。

可选 BaseVisionProvider/LLMVisionProvider 二次复核裁图，成功来源为 HYBRID；失败保留 CV 与警告。默认 VISION_PROVIDER=none，仅关闭视觉模型，CV 继续。

## 产品交互与评分

页面显示疑似印章、签署区域、需人工复核和原因；点击定位原页并显示裁图。检测区域颜色与风险等级文字分开，避免“红框=法律无效”的误解。UNCERTAIN/MISSING 作为复核提醒加确定性分数；DETECTED 候选本身不扣分。

签署日期作为要素展示，缺失值为未提取；签署条款标准另行检查。当前不保证识别双方所有签署区，也不根据未检出推断缺章。复杂骑缝章、电子签章证书、签名验真、主体 OCR 模糊匹配尚未实现。

## 验证

真实扫描 Demo 通过 RapidOCR + CV 检出红章候选、人工笔画区（UNCERTAIN）和明显空白区（MISSING）；浏览器验证 bbox 联动与 PDF 裁图导出。这里只是合成场景功能验证，无训练数据、无生产准确率。未来需独立标注候选数据与专家复核，再评估检测 precision/recall。
