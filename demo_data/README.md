# Synthetic Demo Data

本目录所有合同、企业名称、金额、印章及笔迹均为程序生成的合成演示数据，不代表企业真实资料，不用于签署或真实交易。

- 五类合同各有 `_normal.docx` 和 `_risk.docx`，共 10 份。normal 表示预期包含较完整保护条款，不保证无风险。
- `purchase_risk.docx`：高额违约金、无限责任、单方解除、付款周期过长等显著政策风险。
- `electronic_purchase_risk.pdf`：可直接提取文字的电子 PDF。
- `scanned_purchase_risk.png/.jpg/.pdf`：只有图像，必须真实 OCR；甲方合成红色候选与示例笔迹，乙方签署区域留空。
- `mixed_contract.pdf`：电子文本页 + 扫描页。
- `.txt` 用于核对合成原文；OCR 不读取该文件，也不读取 sidecar 来代替识别。
- 重建命令：`python -m app.scripts.generate_demo`。中文字体从系统读取，不复制字体进仓库。
