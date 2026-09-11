# 验证证据索引

本目录为实际运行产物，不是预设结果。

- pytest.xml：42项后端测试JUnit结果。
- playwright.json：4项真实Edge浏览器测试，无失败。
- check.log：Windows统一检查输出；frontend-build.log：最后一次样式修订后的构建输出。
- api_smoke_sqlite.json：标准端口上的DOCX/电子PDF/扫描PDF全链路。
- api_smoke_mysql.json：独立MySQL8.0.26实际迁移后的全链路。
- api_smoke_all_formats.json：扩展到PNG/JPG/混合PDF的全链路结果。
- openapi.json：运行时46路径接口快照。
- ui-*.png：浏览器页面/响应式截图；ui-risk.png最终检查隐藏跳转链接与证据定位。
- ui-export-report.pdf：浏览器实际下载的中文报告；pdf-pages为渲染检查图。
- checks.json：本次验证范围汇总，未验证项明确列出。

评测原始标注、程序预测和结果位于根目录evaluation。验证文件中的合同ID、耗时、平台路径仅是本次记录，业务代码不依赖这些数值。合成数据不用于证明真实业务准确率。可能保留早期运行的api_smoke.json，以带数据库名称的最新文件及完成报告为准。
