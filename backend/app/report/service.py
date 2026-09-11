from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader, select_autoescape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import get_settings

DISCLAIMER = "本系统生成内容仅用于辅助合同审核，不构成正式法律意见，最终审核结果应由专业法务人员确认。"


class ReportService:
    def html(self, result: dict) -> str:
        env = Environment(
            loader=FileSystemLoader(Path(__file__).parent / "templates"),
            autoescape=select_autoescape(["html", "xml"]),
        )
        return env.get_template("review.html").render(c=result, disclaimer=DISCLAIMER)

    def pdf(self, result: dict) -> bytes:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        styles = getSampleStyleSheet()
        body = ParagraphStyle(
            "CN",
            fontName="STSong-Light",
            fontSize=10,
            leading=17,
            spaceAfter=7,
            wordWrap="CJK",
            alignment=TA_LEFT,
        )
        title = ParagraphStyle(
            "CNTitle",
            parent=body,
            fontSize=22,
            leading=30,
            spaceAfter=15,
            textColor=colors.HexColor("#16253B"),
        )
        heading = ParagraphStyle(
            "CNHeading",
            parent=body,
            fontSize=14,
            leading=22,
            spaceBefore=12,
            spaceAfter=8,
            textColor=colors.HexColor("#2457D6"),
        )
        del styles
        story = []

        def para(text: object, style=body):
            return Paragraph(escape(str(text or "未提供")).replace("\n", "<br/>"), style)

        story.extend(
            [
                para("企业合同智能审核报告", title),
                para(result["name"], heading),
                para(
                    f"类型 {result['contract_type']} · 审核版本 {result['review_version']} · 风险评分 {result['risk_score']}/100"
                ),
                para(f"审核时间：{result.get('reviewed_at') or '处理中'}"),
                para(
                    f"模型：{(result.get('task') or {}).get('provider', '未知')} / {(result.get('task') or {}).get('model', '未知')}"
                ),
                para(DISCLAIMER),
            ]
        )
        if (result.get("task") or {}).get("provider") == "mock":
            story.append(para("Mock 演示模式：以下模型内容由离线关键词逻辑生成，不代表真实模型评测结果。"))
        for warning in result.get("warnings", []):
            story.append(para("注意：" + warning))
        story.append(para("关键要素", heading))
        rows = [[para("字段"), para("提取值")]] + [
            [para(e["label"]), para(e.get("value"))] for e in result.get("elements", [])
        ]
        table = Table(rows, colWidths=[40 * mm, 130 * mm], repeatRows=1, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF8")),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D9D9D9")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(table)
        story.append(para("风险条款与修改建议", heading))
        if not result.get("risks"):
            story.append(para("当前审核未输出有证据支持的风险，不代表合同不存在风险。"))
        for risk in result.get("risks", []):
            story.extend(
                [
                    para(
                        f"[{risk['risk_level']}] {risk['risk_name']} · {risk['clause_number']} · 第{risk.get('page_number') or '?'}页",
                        heading,
                    ),
                    para("原文：" + risk["original_clause"]),
                    para("证据：" + risk["evidence"]),
                    para("原因：" + risk["reason"]),
                    para("影响：" + risk["potential_impact"]),
                    para("建议：" + risk["suggestion"]),
                    para("建议条款：" + risk["suggested_clause"]),
                ]
            )
        story.append(para("缺失条款", heading))
        for item in result.get("missing_clauses", []):
            story.extend(
                [
                    para(f"[{item['risk_level']}] {item['name']}：{item['reason']}"),
                    para(item["recommended_clause"]),
                ]
            )
        story.append(para("企业标准条款比对", heading))
        for item in result.get("clause_comparisons", []):
            story.extend(
                [
                    para(f"{item['standard_name']} · {item['status']}", heading),
                    para("原文：" + item["actual_clause"]),
                    para("标准：" + item["standard_clause"]),
                    para("差异：" + item["difference"]),
                ]
            )
        story.append(para("印章与签名辅助检查", heading))
        for item in result.get("visual_findings", []):
            story.append(
                para(f"第{item['page_number']}页 {item['finding_type']} · {item['status']}：{item['reason']}")
            )
            if item.get("evidence_image"):
                path = get_settings().storage_root / item["evidence_image"]
                if path.exists():
                    from PIL import Image as PILImage

                    with PILImage.open(path) as img:
                        width, height = img.size
                    scale = min(70 * mm / width, 35 * mm / height)
                    story.append(Image(str(path), width=width * scale, height=height * scale, hAlign="LEFT"))
                    story.append(Spacer(1, 5 * mm))
        summary = result.get("summary", {})
        story.append(para("综合审核意见", heading))
        story.append(para(summary.get("overall_assessment", "AI 总结不可用，请人工复核已保存结果。")))
        for action in summary.get("priority_actions", []):
            story.append(para("• " + action))
        story.append(para("签署建议：" + summary.get("signing_recommendation", "需人工复核")))
        stream = BytesIO()
        document = SimpleDocTemplate(
            stream,
            pagesize=(210 * mm, 297 * mm),
            leftMargin=20 * mm,
            rightMargin=20 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
        )

        def footer(canvas, doc):
            canvas.setFont("STSong-Light", 9)
            canvas.setFillColor(colors.HexColor("#53647A"))
            canvas.drawString(20 * mm, 10 * mm, "SmartContractReview · 仅供辅助审核")
            canvas.drawRightString(190 * mm, 10 * mm, f"第 {doc.page} 页")

        document.build(story, onFirstPage=footer, onLaterPages=footer)
        return stream.getvalue()

    def save(self, result: dict) -> dict:
        folder = get_settings().storage_root / "reports" / str(result["id"]) / str(result["review_version"])
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "report.html").write_text(self.html(result), encoding="utf-8")
        output = {"html": True, "pdf": False}
        try:
            (folder / "report.pdf").write_bytes(self.pdf(result))
            output["pdf"] = True
        except Exception:
            output["pdf"] = False
        return output
