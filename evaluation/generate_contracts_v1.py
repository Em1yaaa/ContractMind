"""Generate the fixed 30-document synthetic contracts_v1 dataset."""

import hashlib
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from evaluation.dataset import DATASETS_ROOT

TYPE_CONFIG = {
    "PURCHASE": {
        "prefix": "PUR",
        "titles": ["生产物料采购合同", "办公设备购销协议", "零部件年度采购合同", "实验器材采购协议", "包装材料供货合同", "工业备件采购合同"],
        "party_a": "澄川智造有限公司",
        "party_b": "远岑供应链有限公司",
        "scope": "乙方向甲方供应合同附件所列货物，规格、数量、交付地点及质量要求以经双方确认的采购清单为准。",
        "delivery": "乙方应按采购计划分批交货，货物毁损风险在甲方完成到货签收后转移。",
    },
    "SALES": {
        "prefix": "SAL",
        "titles": ["产品销售合同", "软件设备销售协议", "成套机具销售合同", "渠道订货协议", "仪器销售合同", "年度产品销售框架合同"],
        "party_a": "青岚科技股份有限公司",
        "party_b": "浦岳商贸有限公司",
        "scope": "甲方向乙方销售约定产品，品名、型号、数量和含税单价以双方盖章确认的订单为准。",
        "delivery": "甲方按订单约定将产品运至乙方指定地点，双方在交接单记录数量、外观和风险转移时间。",
    },
    "SERVICE": {
        "prefix": "SER",
        "titles": ["运营支持服务外包合同", "市场咨询服务外包协议", "设备维护服务外包合同", "财务顾问服务外包协议", "园区管理服务外包合同", "客户支持服务外包合同"],
        "party_a": "星屿实业有限公司",
        "party_b": "衡越企业服务有限公司",
        "scope": "乙方依据工作说明书向甲方提供专业服务，服务范围、人员安排和交付成果以双方书面确认内容为准。",
        "delivery": "乙方按月提交服务记录和阶段成果，甲方指定项目负责人完成接收并反馈待改进事项。",
    },
    "TECHNOLOGY": {
        "prefix": "TEC",
        "titles": ["技术开发合同", "系统集成技术协议", "工艺改进技术合同", "数据平台开发协议", "联合研发合同", "技术成果转化协议"],
        "party_a": "云策数字技术有限公司",
        "party_b": "砺新软件研究有限公司",
        "scope": "乙方根据需求说明完成技术方案、开发、测试和部署，双方通过里程碑评审确认阶段成果。",
        "delivery": "交付物包括源代码、部署文件、接口文档和测试报告，交付时间及环境要求见项目计划。",
    },
    "LEASE": {
        "prefix": "LEA",
        "titles": ["办公场地租赁合同", "仓储设施租赁协议", "生产设备租赁合同", "商铺租赁协议", "车辆租赁合同", "实验室租赁合同"],
        "party_a": "安澜资产运营有限公司",
        "party_b": "启禾创新有限公司",
        "scope": "甲方将合同所列场地或设备交付乙方使用，租赁标的现状、用途和附属设施以交接清单为准。",
        "delivery": "双方应在起租日前完成现场查验和交接，交接记录由授权代表签字确认。",
    },
}

RISK_PLANS = {
    "PURCHASE": {
        3: ["LONG_PAYMENT_TERM", "SUBJECTIVE_ACCEPTANCE"],
        4: ["EXCESSIVE_LIQUIDATED_DAMAGES", "OVERBROAD_CONFIDENTIALITY"],
        5: ["UNLIMITED_LIABILITY", "ASYMMETRIC_LIABILITY", "UNILATERAL_TERMINATION"],
        6: ["UNILATERAL_MODIFICATION", "OVERBROAD_IP_OWNERSHIP", "OVERBROAD_CONFIDENTIALITY", "LONG_PAYMENT_TERM"],
    },
    "SALES": {
        3: ["LONG_PAYMENT_TERM", "SUBJECTIVE_ACCEPTANCE"],
        4: ["EXCESSIVE_LIQUIDATED_DAMAGES", "ASYMMETRIC_LIABILITY"],
        5: ["UNILATERAL_TERMINATION", "UNILATERAL_MODIFICATION", "UNLIMITED_LIABILITY"],
        6: ["OVERBROAD_IP_OWNERSHIP", "OVERBROAD_CONFIDENTIALITY", "LONG_PAYMENT_TERM"],
    },
    "SERVICE": {
        3: ["LONG_PAYMENT_TERM", "SUBJECTIVE_ACCEPTANCE"],
        4: ["OVERBROAD_IP_OWNERSHIP", "OVERBROAD_CONFIDENTIALITY"],
        5: ["UNLIMITED_LIABILITY", "ASYMMETRIC_LIABILITY", "EXCESSIVE_LIQUIDATED_DAMAGES"],
        6: ["UNILATERAL_TERMINATION", "UNILATERAL_MODIFICATION", "LONG_PAYMENT_TERM", "OVERBROAD_CONFIDENTIALITY"],
    },
    "TECHNOLOGY": {
        3: ["OVERBROAD_IP_OWNERSHIP", "OVERBROAD_CONFIDENTIALITY"],
        4: ["LONG_PAYMENT_TERM", "SUBJECTIVE_ACCEPTANCE"],
        5: ["UNLIMITED_LIABILITY", "ASYMMETRIC_LIABILITY", "UNILATERAL_MODIFICATION", "OVERBROAD_IP_OWNERSHIP"],
        6: ["UNILATERAL_TERMINATION", "EXCESSIVE_LIQUIDATED_DAMAGES", "OVERBROAD_CONFIDENTIALITY", "LONG_PAYMENT_TERM"],
    },
    "LEASE": {
        3: ["LONG_PAYMENT_TERM", "EXCESSIVE_LIQUIDATED_DAMAGES"],
        4: ["UNILATERAL_TERMINATION", "UNILATERAL_MODIFICATION"],
        5: ["UNLIMITED_LIABILITY", "ASYMMETRIC_LIABILITY", "SUBJECTIVE_ACCEPTANCE"],
        6: ["OVERBROAD_CONFIDENTIALITY", "UNILATERAL_TERMINATION", "EXCESSIVE_LIQUIDATED_DAMAGES", "LONG_PAYMENT_TERM"],
    },
}

RISK_VARIANTS = {
    "LONG_PAYMENT_TERM": [
        "甲方在验收通过且收到发票后180个自然日内支付全部价款。",
        "双方完成结算确认之日起六个月内，付款方再向收款方支付相应款项。",
        "款项于验收完成后120个自然日支付。",
    ],
    "SUBJECTIVE_ACCEPTANCE": [
        "项目是否通过验收，以甲方单方满意为最终标准。",
        "甲方可自行决定交付成果是否达到验收要求，乙方不得提出异议。",
        "验收结论完全根据甲方主观评价作出。",
    ],
    "EXCESSIVE_LIQUIDATED_DAMAGES": [
        "乙方任何违约均应支付合同总金额50%的违约金。",
        "一方发生一次违约即按合同总价百分之四十支付违约金，且不因实际损失调整。",
        "违约方须支付相当于全部合同价款35%的固定违约金。",
    ],
    "UNLIMITED_LIABILITY": [
        "乙方对履约相关损失承担无限责任，累计赔偿不设上限。",
        "服务方承担全部损害赔偿，责任金额不受任何限制。",
        "责任方对因本合同产生的一切损失承担无上限责任。",
    ],
    "ASYMMETRIC_LIABILITY": [
        "甲方不承担任何违约责任，乙方应赔偿甲方全部损失。",
        "无论原因如何，乙方均承担全部损失，而甲方对乙方不负赔偿责任。",
        "提供方责任一律免除，接受方需补偿对方全部损害。",
    ],
    "UNILATERAL_TERMINATION": [
        "甲方有权随时单方解除合同，无需说明理由或给予补救期。",
        "委托方可任意终止本合同，乙方不得请求结算或补偿。",
        "提供方可依自身需要单方解除，另一方应立即停止使用并退出。",
    ],
    "UNILATERAL_MODIFICATION": [
        "甲方可以单方修改本合同内容，乙方无权提出异议。",
        "甲方发出的变更通知到达即生效，无须取得乙方同意。",
        "提供方可自行调整管理要求及费用标准，另一方必须接受。",
    ],
    "OVERBROAD_IP_OWNERSHIP": [
        "乙方履约前已有及履约中形成的全部知识产权均无偿归甲方所有。",
        "服务过程中涉及的所有知识产权及通用工具一并转让给委托方。",
        "无论是否属于乙方背景技术，本项目相关成果全部归甲方独占所有。",
    ],
    "OVERBROAD_CONFIDENTIALITY": [
        "乙方须对履约中接触的所有信息永久保密，不设任何例外。",
        "接收方对任何来源的信息承担无限期保密义务，包括已经公开的信息。",
        "使用方对与对方有关的一切信息永久保密，依法披露也不例外。",
    ],
}

RISK_LEVELS = {
    "LONG_PAYMENT_TERM": "MEDIUM",
    "SUBJECTIVE_ACCEPTANCE": "MEDIUM",
    "EXCESSIVE_LIQUIDATED_DAMAGES": "HIGH",
    "UNLIMITED_LIABILITY": "HIGH",
    "ASYMMETRIC_LIABILITY": "HIGH",
    "UNILATERAL_TERMINATION": "HIGH",
    "UNILATERAL_MODIFICATION": "HIGH",
    "OVERBROAD_IP_OWNERSHIP": "HIGH",
    "OVERBROAD_CONFIDENTIALITY": "MEDIUM",
}

RISK_SECTION = {
    "LONG_PAYMENT_TERM": "payment",
    "SUBJECTIVE_ACCEPTANCE": "acceptance",
    "EXCESSIVE_LIQUIDATED_DAMAGES": "liability",
    "UNLIMITED_LIABILITY": "liability",
    "ASYMMETRIC_LIABILITY": "liability",
    "UNILATERAL_TERMINATION": "termination",
    "UNILATERAL_MODIFICATION": "change",
    "OVERBROAD_IP_OWNERSHIP": "ip",
    "OVERBROAD_CONFIDENTIALITY": "confidentiality",
}

SECTION_TITLES = {
    "scope": "合同标的与范围",
    "delivery": "交付与接收",
    "payment": "价款与支付",
    "acceptance": "验收程序",
    "ip": "知识产权",
    "confidentiality": "保密义务",
    "data": "数据安全",
    "liability": "违约责任",
    "cap": "责任限制",
    "change": "合同变更",
    "termination": "解除与交接",
    "force": "不可抗力",
    "dispute": "争议解决",
    "notice": "通知送达",
}

ORDER_PATTERNS = [
    ["scope", "delivery", "payment", "acceptance", "ip", "confidentiality", "data", "liability", "cap", "change", "termination", "force", "dispute", "notice"],
    ["scope", "payment", "delivery", "liability", "cap", "acceptance", "confidentiality", "data", "ip", "termination", "change", "dispute", "force", "notice"],
    ["scope", "acceptance", "delivery", "payment", "ip", "liability", "confidentiality", "data", "change", "cap", "force", "termination", "notice", "dispute"],
]

AMOUNTS = [
    ("人民币100,000元", 100000),
    ("人民币壹拾贰万元整", 120000),
    ("CNY 180000元", 180000),
    ("人民币25万元", 250000),
    ("￥480,000元", 480000),
    ("人民币陆拾万元整", 600000),
]
SIGNING_DATES = ["2026年9月1日", "2026-09-02", "2026/09/03", "2026年09月04日", "2026-09-05", "2026/09/06"]
START_DATES = ["2026年10月1日", "2026-10-02", "2026/10/03", "2026年10月04日", "2026-10-05", "2026/10/06"]
END_DATES = ["2027年9月30日", "2027-10-01", "2027/10/02", "2027年10月03日", "2027-10-04", "2027/10/05"]


def normalized_date(raw: str) -> str:
    values = [int(item) for item in __import__("re").findall(r"\d+", raw)]
    return f"{values[0]:04}-{values[1]:02}-{values[2]:02}"


def risk_text(risk_type: str, seed: int) -> str:
    variants = RISK_VARIANTS[risk_type]
    return variants[seed % len(variants)]


def normal_sections(config: dict, payment_clause: str) -> dict[str, str]:
    return {
        "scope": config["scope"],
        "delivery": config["delivery"],
        "payment": payment_clause,
        "acceptance": "双方依合同附件列明的数量、功能、质量或服务指标验收，并在10个工作日内书面提出异议，乙方应在合理期限内整改。",
        "ip": "双方原有知识产权仍归各自所有；新增成果的权属和必要许可按照成果清单由双方书面确认。",
        "confidentiality": "双方仅对明确标识的非公开商业信息承担三年保密义务；已公开、合法取得及依法披露的信息除外。",
        "data": "双方仅在履行本合同所需范围内处理业务数据，采取访问控制、最小权限和加密措施；合作结束后按约定返还或删除数据。",
        "liability": "任何一方违约，应按过错程度赔偿对方能够证明的直接损失。",
        "cap": "除故意、重大过失及依法不得限制的责任外，任何一方累计赔偿责任不超过合同总金额。",
        "change": "合同内容的变更须经双方协商一致并书面签署，任何单方通知不改变原约定。",
        "termination": "一方严重违约且在书面催告后的合理期限内未补救，另一方可以解除合同；双方应结算已履行部分并完成交接。",
        "force": "发生不可抗力时，受影响方应及时通知、提供证明并采取合理减损措施，双方协商延期、部分履行或解除。",
        "dispute": "因本合同发生争议，双方先友好协商；协商不成，向合同履行地有管辖权的人民法院提起诉讼。",
        "notice": "双方确认首页地址及电子邮箱为通知地址，地址变更应书面告知，重要通知应保留送达记录。",
    }


def standard_expectations(contract_type: str, risks: list[str], missing_keys: set[str], partial: bool) -> dict[str, str]:
    risk_set = set(risks)
    values = {
        "合同主体": "PARTIAL_MATCH" if partial else "MATCH",
        "违约责任": "DEVIATION" if risk_set & {"EXCESSIVE_LIQUIDATED_DAMAGES", "UNLIMITED_LIABILITY", "ASYMMETRIC_LIABILITY"} else "MATCH",
        "责任上限": "MISSING" if "cap" in missing_keys else "DEVIATION" if "UNLIMITED_LIABILITY" in risk_set else "MATCH",
        "争议解决": "MISSING" if "dispute" in missing_keys else "MATCH",
        "不可抗力": "MISSING" if "force" in missing_keys else "MATCH",
        "保密义务": "DEVIATION" if "OVERBROAD_CONFIDENTIALITY" in risk_set else "MATCH",
        "合同变更": "DEVIATION" if "UNILATERAL_MODIFICATION" in risk_set else "MATCH",
        "解除与交接": "DEVIATION" if "UNILATERAL_TERMINATION" in risk_set else "MATCH",
        "通知送达": "MISSING" if "notice" in missing_keys else "MATCH",
        "签署生效": "MATCH",
    }
    if contract_type == "PURCHASE":
        values["付款约定"] = "DEVIATION" if "LONG_PAYMENT_TERM" in risk_set else "MATCH"
        values["验收程序"] = "DEVIATION" if "SUBJECTIVE_ACCEPTANCE" in risk_set else "MATCH"
    if contract_type == "SALES":
        values["交付安排"] = "MATCH"
    if contract_type == "SERVICE":
        values["知识产权"] = "DEVIATION" if "OVERBROAD_IP_OWNERSHIP" in risk_set else "MATCH"
        values["数据安全"] = "MATCH"
    return values


def add_metadata(document: Document, rows: list[tuple[str, str]], table_layout: bool) -> None:
    if table_layout:
        table = document.add_table(rows=0, cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = "Table Grid"
        for label, value in rows:
            cells = table.add_row().cells
            cells[0].text, cells[1].text = label, value
            cells[0].width, cells[1].width = Cm(4.2), Cm(11.2)
            cells[0].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cells[1].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cells[0].paragraphs[0].runs[0].bold = True
            for cell in cells:
                cell.paragraphs[0].paragraph_format.space_after = Pt(0)
    else:
        for label, value in rows:
            paragraph = document.add_paragraph()
            paragraph.add_run(f"{label}：").bold = True
            paragraph.add_run(value)


def configure_document(document: Document, font_name: str, font_size: float) -> None:
    section = document.sections[0]
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.4)
    section.left_margin = Cm(2.6)
    section.right_margin = Cm(2.6)

    normal = document.styles["Normal"]
    normal.font.name = font_name
    normal.font.size = Pt(font_size)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    normal.paragraph_format.line_spacing = 1.45
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.widow_control = True

    title_style = document.styles["Title"]
    title_style.font.name = font_name
    title_style.font.size = Pt(18)
    title_style.font.bold = True
    title_style.font.color.rgb = RGBColor(0, 0, 0)
    title_style.element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    title_style.paragraph_format.space_after = Pt(16)

    heading_style = document.styles["Heading 1"]
    heading_style.font.name = font_name
    heading_style.font.size = Pt(12.5)
    heading_style.font.bold = True
    heading_style.font.color.rgb = RGBColor(0, 0, 0)
    heading_style.element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    heading_style.paragraph_format.space_before = Pt(8)
    heading_style.paragraph_format.space_after = Pt(3)
    heading_style.paragraph_format.keep_with_next = True


def create_contract(contract_type: str, case_number: int, global_index: int, output: Path) -> tuple[dict, str]:
    config = TYPE_CONFIG[contract_type]
    prefix = config["prefix"]
    contract_id = f"{prefix}-{case_number:03}"
    title = config["titles"][case_number - 1]
    risks = RISK_PLANS[contract_type].get(case_number, [])
    tier = "LOW" if case_number <= 2 else "MEDIUM" if case_number <= 4 else "HIGH"
    partial_party = case_number == 3
    missing_keys = {2: {"notice"}, 4: {"force"}, 5: {"dispute"}, 6: {"cap"}}.get(case_number, set())
    if "UNLIMITED_LIABILITY" in risks:
        missing_keys.discard("cap")

    amount_raw, amount_value = AMOUNTS[case_number - 1]
    signing_date = SIGNING_DATES[case_number - 1]
    start_date = START_DATES[case_number - 1]
    end_date = END_DATES[case_number - 1]
    payment_method = ["银行转账", "对公账户电汇", "分期银行转账"][global_index % 3]
    normal_days = [30, 20, 15][global_index % 3]
    payment_clause = f"付款方在验收合格并收到合法有效发票后{normal_days}日内，以{payment_method}方式支付相应款项。"
    sections = normal_sections(config, payment_clause)

    risk_details = []
    grouped: dict[str, list[tuple[str, str]]] = {}
    for risk_index, risk_type in enumerate(risks):
        evidence = risk_text(risk_type, global_index + risk_index)
        grouped.setdefault(RISK_SECTION[risk_type], []).append((risk_type, evidence))
    for section, items in grouped.items():
        sections[section] = " ".join(evidence for _, evidence in items)
    if "UNLIMITED_LIABILITY" in risks:
        sections.pop("cap", None)
    for key in missing_keys:
        sections.pop(key, None)

    document = Document()
    font_name = ["Microsoft YaHei", "SimSun", "DengXian"][global_index % 3]
    configure_document(document, font_name, [10.5, 11, 11.5][global_index % 3])
    heading = document.add_paragraph(style="Title")
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = heading.add_run(title)
    title_run.font.name = font_name
    title_run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)

    contract_number = f"{prefix}-2026-{case_number:03}"
    metadata = [("合同编号", contract_number), ("甲方", config["party_a"]), ("乙方", config["party_b"])]
    if not partial_party:
        metadata.extend(
            [
                ("甲方统一社会信用代码", f"91310000{global_index:08d}A"),
                ("甲方地址", "上海市浦东新区启航路88号"),
                ("甲方授权代表", "陈明"),
                ("乙方统一社会信用代码", f"91330000{global_index:08d}B"),
                ("乙方地址", "杭州市滨江区新程路66号"),
                ("乙方授权代表", "林悦"),
                ("履约资格", "双方均依法设立、有效存续并具备履行本合同所需资格"),
            ]
        )
    metadata.extend(
        [
            ("合同金额", amount_raw),
            ("签署日期", signing_date),
            ("履行开始日期", start_date),
            ("履行结束日期", end_date),
            ("付款方式", payment_method),
        ]
    )
    add_metadata(document, metadata, table_layout=global_index % 2 == 0)
    document.add_paragraph("鉴于双方希望建立稳定、诚信的合作关系，经平等协商，就本合同事项达成如下约定。")

    order = ORDER_PATTERNS[global_index % len(ORDER_PATTERNS)]
    clause_by_section = {}
    clause_number = 0
    for key in order:
        if key not in sections:
            continue
        clause_number += 1
        label = f"第{clause_number}条"
        clause_by_section[key] = label
        paragraph = document.add_paragraph(style="Heading 1")
        paragraph.add_run(f"{label}  {SECTION_TITLES[key]}")
        document.add_paragraph(sections[key])
    for section, items in grouped.items():
        for risk_type, evidence in items:
            risk_details.append(
                {
                    "canonical_type": risk_type,
                    "level": RISK_LEVELS[risk_type],
                    "evidence": evidence,
                    "clause": clause_by_section[section],
                }
            )

    document.add_paragraph("（以下无正文，为签署区域）")
    signature = document.add_table(rows=4, cols=2)
    signature.style = "Table Grid"
    signature.cell(0, 0).text, signature.cell(0, 1).text = "甲方（盖章）", "乙方（盖章）"
    signature.cell(1, 0).text, signature.cell(1, 1).text = "授权代表签字：________", "授权代表签字：________"
    signature.cell(2, 0).text, signature.cell(2, 1).text = "签署地点：上海", "签署地点：上海"
    signature.cell(3, 0).text, signature.cell(3, 1).text = f"签署日期：{signing_date}", f"签署日期：{signing_date}"
    document.core_properties.title = title
    document.core_properties.subject = "企业合同"
    document.core_properties.author = "ContractMind Evaluation"
    document.core_properties.last_modified_by = "ContractMind Evaluation"
    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)

    payment_value = next(
        (item["evidence"] for item in risk_details if item["canonical_type"] == "LONG_PAYMENT_TERM"),
        payment_clause,
    )
    missing = []
    missing_definitions = {
        "cap": ("MISSING_LIABILITY_CAP", "KEY_REQUIRED_MISSING"),
        "dispute": ("MISSING_DISPUTE_RESOLUTION", "KEY_REQUIRED_MISSING"),
        "force": ("MISSING_FORCE_MAJEURE", "KEY_REQUIRED_MISSING"),
        "notice": ("MISSING_STANDARD_通知送达", "STANDARD_ITEM_MISSING"),
    }
    for key in sorted(missing_keys):
        code, missing_type = missing_definitions[key]
        missing.append({"code": code, "missing_type": missing_type})
    ground_truth = {
        "schema_version": "1.0",
        "contract_id": contract_id,
        "document": output.name,
        "contract_type": contract_type,
        "risk_tier": tier,
        "elements": {
            "contract_name": {"raw": title, "normalized": title},
            "contract_number": {"raw": contract_number, "normalized": contract_number},
            "party_a": {"raw": config["party_a"], "normalized": config["party_a"]},
            "party_b": {"raw": config["party_b"], "normalized": config["party_b"]},
            "amount": {"raw": amount_raw, "normalized": amount_value, "currency": "CNY"},
            "signing_date": {"raw": signing_date, "normalized": normalized_date(signing_date)},
            "start_date": {"raw": start_date, "normalized": normalized_date(start_date)},
            "end_date": {"raw": end_date, "normalized": normalized_date(end_date)},
            "payment_method": {"raw": payment_method, "normalized": payment_method},
            "payment_cycle": {"raw": payment_value},
        },
        "risks": sorted(risk_details, key=lambda item: (item["clause"], item["canonical_type"])),
        "missing_clauses": missing,
        "standard_clause_expectations": standard_expectations(
            contract_type, risks, missing_keys, partial_party
        ),
        "annotation_note": "人工可控合成标注；上线前须由独立法务复核。",
    }
    return ground_truth, tier


def generate() -> dict:
    base = DATASETS_ROOT / "contracts_v1"
    documents = base / "documents"
    ground_truth_dir = base / "ground_truth"
    documents.mkdir(parents=True, exist_ok=True)
    ground_truth_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    global_index = 0
    for contract_type, config in TYPE_CONFIG.items():
        for case_number in range(1, 7):
            global_index += 1
            contract_id = f"{config['prefix']}-{case_number:03}"
            document_path = documents / f"{contract_id}.docx"
            record, tier = create_contract(contract_type, case_number, global_index, document_path)
            truth_path = ground_truth_dir / f"{contract_id}.json"
            truth_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
            entries.append(
                {
                    "contract_id": contract_id,
                    "contract_type": contract_type,
                    "risk_tier": tier,
                    "document": f"documents/{document_path.name}",
                    "ground_truth": f"ground_truth/{truth_path.name}",
                    "sha256": hashlib.sha256(document_path.read_bytes()).hexdigest(),
                }
            )
    manifest = {
        "schema_version": "1.0",
        "dataset_id": "contracts_v1",
        "name": "企业合同电子DOCX离线评测集 v1",
        "description": "5类合同各6份，LOW/MEDIUM/HIGH各2份的人工可控合成集合。",
        "synthetic": True,
        "document_format": "DOCX",
        "expected_count": 30,
        "classification_mapping": {
            "OUTSOURCING": "SERVICE",
            "TECH_SERVICE": "TECHNOLOGY",
            "SOFTWARE": "TECHNOLOGY",
        },
        "contract_types": list(TYPE_CONFIG),
        "risk_tiers": ["LOW", "MEDIUM", "HIGH"],
        "contracts": entries,
    }
    (base / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    print(json.dumps(generate(), ensure_ascii=False, indent=2))
