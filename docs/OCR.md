# 文档解析与 OCR

DOCX 通过 python-docx 读取 XML body 中的段落和表格顺序，表格单元格用 ` | ` 分隔；按约2500字符切逻辑页。保留条款编号，暂不进行 Word 排版、页眉页脚/批注/修订内容完整还原。

PDF 使用 PyMuPDF 同时提取文本块和渲染 PNG。每页少于24个字母数字或替换字符比例异常时进入 OCR；所以混合 PDF 只对需要的页面 OCR。长边最多2400像素，最多100页（可配置），电子文字块坐标乘渲染比例。单张图片检查像素上限、EXIF方向并生成受控页面；多张图片逐张校验和校正EXIF方向，再按用户确认的顺序合成PDF，各图对应一页。

## Provider

BaseOCRProvider 的 recognize 返回 OCRResult：blocks 列表、width、height、provider、warning。每块字段 text、confidence、bbox=[x1,y1,x2,y2]、page_number、block_index。PaddleOCRProvider 对接 PaddleOCR 3.x predict；RapidOCRProvider 使用 ONNX CPU（实际验证）；TesseractOCRProvider 为可选实现，额外要求系统可执行文件与中文语言包。

当前 Windows 演示模板使用 rapid 作为正式主引擎，并将 fallback 设为 none；RapidOCR 正常可用时状态为 READY，不产生降级提示。PaddleOCR 和 Tesseract 保留为可选 Provider；只有显式配置其他主引擎且实际进入备用 Provider 时才记录 fallback warning。OCR_PROVIDER=none 适合只处理电子文档，会让扫描件明确失败。

```powershell
.venv/Scripts/python.exe -m pip install -r backend/requirements-ocr.txt
```

Paddle 首次模型下载可能较慢，赛前必须预热。本机未安装 Paddle，通过 RapidOCR 实际读到了扫描 Demo 的合同双方、金额、日期、风险语句和签署区。未测真实业务 OCR 准确率，不展示虚构百分比。

## 后处理与坐标

保存 raw_ocr_text 和 normalized_text。仅规整换行/全角空格/重复空白/汉字间布局空格，保守保留合同文字与标点，不自动改数字或替换疑似错字。复杂页眉页脚删除、自动纠错与跨栏顺序重建当前未启用，避免损坏证据。

原文页图与 SVG 坐标使用同一像素空间，缩放采用 viewBox。点击风险/要素优先返回实际文字块 bbox；无法定位时退到页/条款。单页失败标 warning 并继续，其余文本仍可审核；无有效正文则失败。

## 可重现检查

系统设置“测试 OCR”运行 demo_data/scanned_purchase_risk.png；API smoke 的扫描 PDF 检查真实非空 OCR blocks、印章/签名候选和全文后续审核。无需 Poppler、Office、外部 API Key。

参考：[PaddleOCR 3.x OCR Pipeline](https://paddlepaddle.github.io/PaddleOCR/main/en/version3.x/pipeline_usage/OCR.html)、[官方快速开始](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/quick_start.md)。
