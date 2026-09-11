"""Reproducible synthetic contract fixtures, never real company documents."""

import json
import os
from pathlib import Path

import pymupdf
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from PIL import Image, ImageDraw, ImageFont

from app.core.config import ROOT
from app.scripts.seed_data import STANDARD_DATA

TYPE_NAMES = {
    "PURCHASE": "采购合同",
    "SALES": "销售合同",
    "NDA": "保密协议",
    "OUTSOURCING": "服务外包合同",
    "EMPLOYMENT": "劳动合同",
}
CHINESE = [
    "零",
    "一",
    "二",
    "三",
    "四",
    "五",
    "六",
    "七",
    "八",
    "九",
    "十",
    "十一",
    "十二",
    "十三",
    "十四",
    "十五",
    "十六",
    "十七",
    "十八",
    "十九",
    "二十",
]


def demo_text(kind: str, risky: bool) -> tuple[str, list[tuple[str, str]]]:
    name = TYPE_NAMES[kind]
    prefix = [
        ("合同编号", f"SYN-{kind}-{'RISK' if risky else 'NORMAL'}-001"),
        ("甲方", "澄川智造有限公司（合成主体）"),
        ("乙方", "远岑技术有限公司（合成主体）"),
        ("合同金额", "人民币100000元"),
        ("签署日期", "2026年09月01日"),
        ("履行开始日期", "2026年09月01日"),
        ("履行结束日期", "2027年08月31日"),
    ]
    if kind == "EMPLOYMENT":
        prefix[2] = ("乙方", "示例员工（合成人物）")
    lines = [name, "本文件为比赛合成演示数据，不用于真实交易。"] + [
        f"{key}：{value}" for key, value in prefix
    ]
    if risky:
        clauses = [
            "标的与期限 履行期限：一年；乙方按附件完成约定交付。",
            "付款安排 付款方式：银行转账；甲方在验收合格后180日内付款。",
            "验收标准 验收以甲方满意为准，是否通过由甲方自行决定验收。",
            "违约责任 乙方违约时应支付合同总金额的50%作为违约金。违约金比例：50%。",
            "赔偿安排 乙方承担无限责任，甲方不承担任何责任。",
            "合同解除 甲方有权随时单方解除合同且无需补偿乙方。",
            "合同变更 甲方可单方修改合同内容，乙方无权提出异议。",
            "知识产权 履约中产生的所有知识产权全部归甲方所有。",
            "保密安排 乙方须对所有信息永久保密。",
        ]
    else:
        clauses = ["标的与期限 履行期限：一年；双方按附件确认交付物、数量和质量。"]
        for _code, title, _category, _keywords, applicable, _required, _level, content in STANDARD_DATA:
            if applicable in {"ALL", kind}:
                clauses.append(title + " " + content)
        if kind != "PURCHASE":
            clauses.append("付款方式 付款方式：银行转账；验收合格后30日内支付约定款项。")
    for i, clause in enumerate(clauses, 1):
        lines.append(f"第{CHINESE[i]}条 {clause}")
    lines.extend(
        [
            "甲方授权代表签字：________________",
            "乙方授权代表签字：________________",
            "签署日期：2026年09月01日",
        ]
    )
    return "\n".join(lines), prefix


def write_docx(path: Path, text: str, metadata: list[tuple[str, str]]) -> None:
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = Inches(0.65)
    section.left_margin = section.right_margin = Inches(0.75)
    normal = document.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.1
    lines = text.splitlines()
    title = document.add_paragraph(lines[0], "Title")
    for run in title.runs:
        run.font.color.rgb = __import__("docx.shared", fromlist=["RGBColor"]).RGBColor(0, 0, 0)
        run.font.size = Pt(19)
    document.add_paragraph(lines[1])
    table = document.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for key, value in metadata:
        cells = table.add_row().cells
        cells[0].text, cells[1].text = key, value
    for row in table.rows:
        for cell in row.cells:
            borders = OxmlElement("w:tcBorders")
            for side in ("top", "left", "bottom", "right"):
                edge = OxmlElement("w:" + side)
                edge.set(qn("w:val"), "single")
                edge.set(qn("w:sz"), "4")
                edge.set(qn("w:color"), "D9D9D9")
                borders.append(edge)
            cell._tc.get_or_add_tcPr().append(borders)
    for line in lines[2 + len(metadata) :]:
        document.add_paragraph(line)
    document.core_properties.title = lines[0]
    document.core_properties.author = "SmartContractReview Synthetic Demo"
    document.save(path)


def write_electronic_pdf(path: Path, text: str) -> None:
    document = pymupdf.open()
    page = document.new_page()
    y = 50
    for line in text.splitlines():
        chunks = [line[i : i + 44] for i in range(0, len(line), 44)] or [""]
        for chunk in chunks:
            if y > 790:
                page = document.new_page()
                y = 50
            page.insert_text((45, y), chunk, fontname="china-s", fontsize=11)
            y += 19
    document.save(path)
    document.close()


def chinese_font(size: int):
    candidates = [
        Path(os.environ.get("WINDIR", "")) / "Fonts" / name
        for name in ("msyh.ttc", "simhei.ttf", "simsun.ttc")
    ]
    candidates += [
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
    ]
    for path in candidates:
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    raise RuntimeError("未找到中文字体。Windows 请安装中文字体；Linux 安装 fonts-noto-cjk。")


def write_scan(folder: Path) -> None:
    image = Image.new("RGB", (1240, 1754), "#fffefb")
    draw = ImageDraw.Draw(image)
    font, title_font = chinese_font(27), chinese_font(42)
    draw.text((85, 65), "采购合同", font=title_font, fill="#161616")
    lines = [
        "合成演示扫描件 / 不用于真实交易",
        "合同编号：SYN-SCAN-RISK-001",
        "甲方：澄川智造有限公司",
        "乙方：远岑技术有限公司",
        "合同金额：人民币100000元",
        "签署日期：2026年09月01日",
        "履行开始日期：2026年09月01日",
        "履行结束日期：2027年08月31日",
        "第一条 标的与期限",
        "履行期限：一年。乙方按照附件交付设备和服务。",
        "第二条 付款安排",
        "付款方式：银行转账。甲方在验收合格后180日内付款。",
        "第三条 验收标准",
        "验收以甲方满意为准。",
        "第四条 违约责任",
        "违约金比例：50%。乙方承担无限责任。",
        "第五条 合同解除",
        "甲方可随时单方解除合同且无需补偿。",
        "第六条 合同变更",
        "甲方可单方修改合同内容。",
        "第七条 保密义务",
        "乙方须对所有信息永久保密。",
    ]
    y = 135
    for line in lines:
        draw.text((85, y), line, font=font, fill="#202020")
        y += 46
    draw.text((85, 1235), "甲方授权代表签字：", font=font, fill="#222222")
    draw.text((85, 1395), "乙方授权代表签字：", font=font, fill="#222222")
    draw.line([(345, 1437), (705, 1437)], fill="#555555", width=2)
    # Artificial pen strokes, intentionally not a real person's signature.
    stroke = [
        (350, 1278),
        (385, 1225),
        (370, 1283),
        (420, 1250),
        (445, 1277),
        (468, 1228),
        (450, 1285),
        (515, 1257),
        (540, 1272),
        (600, 1240),
    ]
    draw.line(stroke, fill="#223553", width=4, joint="curve")
    draw.ellipse((790, 1175, 1030, 1415), outline="#cb2d32", width=9)
    draw.ellipse((803, 1188, 1017, 1402), outline="#cb2d32", width=2)
    draw.text((838, 1250), "合成印章", font=chinese_font(30), fill="#cb2d32")
    draw.text((855, 1298), "仅供演示", font=chinese_font(23), fill="#cb2d32")
    draw.text((85, 1535), "注：图中印章及笔迹均为程序生成的合成候选。", font=chinese_font(24), fill="#666666")
    draw.text((85, 1580), "乙方签署区故意留空，用于辅助检查演示。", font=chinese_font(24), fill="#666666")
    image.save(folder / "scanned_purchase_risk.png")
    image.save(folder / "scanned_purchase_risk.jpg", quality=91)
    document = pymupdf.open()
    page = document.new_page()
    page.insert_image(page.rect, filename=str(folder / "scanned_purchase_risk.png"))
    document.save(folder / "scanned_purchase_risk.pdf")
    document.close()


def generate() -> list[dict]:
    folder = ROOT / "demo_data"
    folder.mkdir(exist_ok=True)
    manifest = []
    for kind in TYPE_NAMES:
        for risky in (False, True):
            text, metadata = demo_text(kind, risky)
            stem = kind.lower() + ("_risk" if risky else "_normal")
            write_docx(folder / (stem + ".docx"), text, metadata)
            (folder / (stem + ".txt")).write_text(text, encoding="utf-8")
            manifest.append(
                {
                    "id": stem,
                    "file": stem + ".docx",
                    "contract_type": kind,
                    "synthetic": True,
                    "risk_variant": risky,
                }
            )
    write_electronic_pdf(folder / "electronic_purchase_risk.pdf", demo_text("PURCHASE", True)[0])
    write_scan(folder)
    mixed = pymupdf.open(folder / "electronic_purchase_risk.pdf")
    with pymupdf.open(folder / "scanned_purchase_risk.pdf") as scanned:
        mixed.insert_pdf(scanned)
    mixed.save(folder / "mixed_contract.pdf")
    mixed.close()
    (folder / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    print(
        f"Generated {len(generate())} synthetic DOCX contracts plus electronic/scanned/mixed PDFs and images."
    )
