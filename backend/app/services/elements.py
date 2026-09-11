import re

from app.schemas.domain import ElementItem

FIELD_DEFINITIONS = {
    "contract_name": "合同名称",
    "contract_number": "合同编号",
    "party_a": "甲方完整名称",
    "party_b": "乙方完整名称",
    "signing_date": "签署日期",
    "amount": "合同金额",
    "currency": "币种",
    "start_date": "履行开始日期",
    "end_date": "履行结束日期",
    "term": "履行期限",
    "payment_method": "付款方式",
    "payment_cycle": "付款周期",
    "acceptance": "验收方式",
    "intellectual_property": "知识产权",
    "confidentiality": "保密约定",
    "liability": "违约责任",
    "dispute_resolution": "争议解决",
    "jurisdiction": "管辖法院或仲裁机构",
    "contact": "联系人",
}
PATTERNS = {
    "contract_number": r"合同编号\s*[:：]\s*([^\n|]+)",
    "party_a": r"甲方(?:[（(][^）)]+[）)])?\s*[:：]\s*([^\n|；;]+)",
    "party_b": r"乙方(?:[（(][^）)]+[）)])?\s*[:：]\s*([^\n|；;]+)",
    "signing_date": r"(?:签署日期|签订日期)\s*[:：]\s*(\d{4}[年\-/]\d{1,2}[月\-/]\d{1,2}日?)",
    "amount": r"(?:合同总金额|合同总价|合同金额|合同价款)\s*[:：为]?\s*(?:人民币|RMB|CNY|￥|¥)?\s*([\d,，]+(?:\.\d+)?\s*(?:万元|元))",
    "currency": r"(人民币|美元|欧元|CNY|USD|EUR)",
    "start_date": r"(?:履行开始日期|开始日期|起始日期)\s*[:：]\s*(\d{4}[年\-/]\d{1,2}[月\-/]\d{1,2}日?)",
    "end_date": r"(?:履行结束日期|结束日期|截止日期)\s*[:：]\s*(\d{4}[年\-/]\d{1,2}[月\-/]\d{1,2}日?)",
    "term": r"(?:履行期限|服务期限|合同期限)\s*[:：为]?\s*([^\n。]+)",
    "payment_method": r"(?:付款方式|支付方式)\s*[:：为]?\s*([^\n。]+)",
    "payment_cycle": r"((?:验收|发票|付款|支付)[^\n。]{0,55}?\d+\s*(?:日|天)[^\n。]{0,30})",
    "acceptance": r"([^\n。]*验收[^\n。]*)",
    "intellectual_property": r"([^\n。]*(?:知识产权|著作权)[^\n。]*)",
    "confidentiality": r"([^\n。]*保密[^\n。]*)",
    "liability": r"([^\n。]*(?:违约|赔偿责任)[^\n。]*)",
    "dispute_resolution": r"([^\n。]*(?:争议解决|仲裁|诉讼|人民法院)[^\n。]*)",
    "jurisdiction": r"([^\n。；;]*(?:人民法院|仲裁委员会)[^\n。；;]*)",
    "contact": r"(?:联系人|联系人员)\s*[:：]\s*([^\n]+)",
}


def extract_demo_elements(text: str) -> list[ElementItem]:
    elements = []
    for key, label in FIELD_DEFINITIONS.items():
        # DOCX tables preserve cell separators as '|'; accept them as field delimiters.
        pattern = PATTERNS.get(key, "").replace("[:：]", "[:：|]").replace("[:：为]", "[:：为|]")
        match = re.search(pattern, text) if pattern else None
        value = match.group(1).strip() if match else None
        source = match.group(0).strip() if match else ""
        if key == "contract_name" and text.strip():
            value = text.strip().splitlines()[0][:120]
            source = value
        normalized = value
        if value and key in {"signing_date", "start_date", "end_date"}:
            parts = re.findall(r"\d+", value)
            if len(parts) == 3:
                normalized = f"{int(parts[0]):04}-{int(parts[1]):02}-{int(parts[2]):02}"
        if value and key == "amount":
            number = re.search(r"[\d,，]+(?:\.\d+)?", value)
            if number:
                from decimal import Decimal

                normalized = str(
                    Decimal(number.group().replace(",", "").replace("，", ""))
                    * (10000 if "万元" in value else 1)
                )
        elements.append(
            ElementItem(
                key=key,
                label=label,
                value=value,
                normalized_value=normalized,
                confidence=0.86 if value else 0,
                source_text=source,
            )
        )
    return elements
