import re

CANONICAL_RISK_NAMES = {
    "LONG_PAYMENT_TERM": "付款周期过长",
    "SUBJECTIVE_ACCEPTANCE": "验收标准由甲方主观决定",
    "EXCESSIVE_LIQUIDATED_DAMAGES": "固定违约金比例过高",
    "UNLIMITED_LIABILITY": "无限责任",
    "ASYMMETRIC_LIABILITY": "双方赔偿责任不对等",
    "UNILATERAL_TERMINATION": "单方解除权缺少合理边界",
    "UNILATERAL_MODIFICATION": "单方修改权且相对方无异议权",
    "OVERBROAD_IP_OWNERSHIP": "知识产权归属范围过宽",
    "OVERBROAD_CONFIDENTIALITY": "保密范围、期限与例外边界过宽",
    "MISSING_DISPUTE_RESOLUTION": "争议解决条款缺失",
    "MISSING_LIABILITY_CAP": "责任上限条款缺失",
    "MISSING_FORCE_MAJEURE": "不可抗力条款缺失",
    "RIGHTS_OBLIGATIONS_IMBALANCE": "整体权利义务失衡",
    "OVERALL_IMBALANCE": "合同整体失衡",
}

RISK_TYPE_ALIASES = {
    "LONG_PAYMENT": "LONG_PAYMENT_TERM",
    "PAYMENT_TERM_TOO_LONG": "LONG_PAYMENT_TERM",
    "UNCLEAR_ACCEPTANCE": "SUBJECTIVE_ACCEPTANCE",
    "SUBJECTIVE_ACCEPTANCE_STANDARD": "SUBJECTIVE_ACCEPTANCE",
    "EXCESSIVE_PENALTY": "EXCESSIVE_LIQUIDATED_DAMAGES",
    "HIGH_LIQUIDATED_DAMAGES": "EXCESSIVE_LIQUIDATED_DAMAGES",
    "UNEQUAL_COMPENSATION": "ASYMMETRIC_LIABILITY",
    "UNEQUAL_LIABILITY": "ASYMMETRIC_LIABILITY",
    "UNILATERAL_CHANGE": "UNILATERAL_MODIFICATION",
    "UNCLEAR_IP": "OVERBROAD_IP_OWNERSHIP",
    "BROAD_IP_OWNERSHIP": "OVERBROAD_IP_OWNERSHIP",
    "UNBALANCED_CONFIDENTIALITY": "OVERBROAD_CONFIDENTIALITY",
    "PERPETUAL_CONFIDENTIALITY": "OVERBROAD_CONFIDENTIALITY",
    "MISSING_DISPUTE": "MISSING_DISPUTE_RESOLUTION",
    "MISSING_CAP": "MISSING_LIABILITY_CAP",
    "UNFAIR_OBLIGATIONS": "RIGHTS_OBLIGATIONS_IMBALANCE",
}

RISK_NAME_ALIASES = {
    "付款周期过长": "LONG_PAYMENT_TERM",
    "验收合格后180日付款，账期过长": "LONG_PAYMENT_TERM",
    "验收标准不明确": "SUBJECTIVE_ACCEPTANCE",
    "验收完全以甲方满意为准": "SUBJECTIVE_ACCEPTANCE",
    "违约金比例偏高": "EXCESSIVE_LIQUIDATED_DAMAGES",
    "违约金比例畸高（50%）": "EXCESSIVE_LIQUIDATED_DAMAGES",
    "赔偿责任不对等": "ASYMMETRIC_LIABILITY",
    "单方解除权": "UNILATERAL_TERMINATION",
    "甲方享有无条件单方解除权": "UNILATERAL_TERMINATION",
    "单方修改权": "UNILATERAL_MODIFICATION",
    "甲方单方修改合同且乙方无异议权": "UNILATERAL_MODIFICATION",
    "知识产权分配不清": "OVERBROAD_IP_OWNERSHIP",
    "知识产权归属约定过于宽泛": "OVERBROAD_IP_OWNERSHIP",
    "保密义务边界不清": "OVERBROAD_CONFIDENTIALITY",
    "保密义务无期限且未明确范围与例外": "OVERBROAD_CONFIDENTIALITY",
    "权利义务失衡": "RIGHTS_OBLIGATIONS_IMBALANCE",
    "整体权利义务严重失衡": "RIGHTS_OBLIGATIONS_IMBALANCE",
}

AGGREGATE_RISK_TYPES = {"RIGHTS_OBLIGATIONS_IMBALANCE", "OVERALL_IMBALANCE"}

SYSTEMIC_IMBALANCE_TYPES = {
    "SUBJECTIVE_ACCEPTANCE",
    "EXCESSIVE_LIQUIDATED_DAMAGES",
    "UNLIMITED_LIABILITY",
    "ASYMMETRIC_LIABILITY",
    "UNILATERAL_TERMINATION",
    "UNILATERAL_MODIFICATION",
    "OVERBROAD_IP_OWNERSHIP",
    "OVERBROAD_CONFIDENTIALITY",
}

RISK_EVIDENCE_SIGNALS = {
    "LONG_PAYMENT_TERM": ("180日", "180天", "付款", "支付"),
    "SUBJECTIVE_ACCEPTANCE": ("满意为准", "自行决定验收", "验收"),
    "EXCESSIVE_LIQUIDATED_DAMAGES": ("50%", "50％", "违约金"),
    "UNLIMITED_LIABILITY": ("无限责任", "不设上限"),
    "ASYMMETRIC_LIABILITY": ("不承担任何责任", "承担全部损失"),
    "UNILATERAL_TERMINATION": ("单方解除", "随时解除", "任意解除"),
    "UNILATERAL_MODIFICATION": ("单方修改", "单方变更", "无权提出异议"),
    "OVERBROAD_IP_OWNERSHIP": ("全部归甲方", "所有知识产权"),
    "OVERBROAD_CONFIDENTIALITY": ("永久保密", "所有信息", "任何信息"),
}

RISK_REASON_OVERRIDES = {
    "LONG_PAYMENT_TERM": "付款周期较长，将显著增加资金占用及回款风险。",
    "EXCESSIVE_LIQUIDATED_DAMAGES": (
        "合同约定固定50%违约金，且未体现其与可能实际损失之间的对应关系，"
        "存在金额显著高于实际损失并产生调整争议的风险。"
    ),
    "OVERBROAD_IP_OWNERSHIP": (
        "知识产权归属虽有约定，但范围覆盖全部履约成果且未区分背景知识产权、"
        "新增成果与必要使用许可，归属范围过宽。"
    ),
}

RISK_SUGGESTION_OVERRIDES = {
    "LONG_PAYMENT_TERM": "结合交付、验收、开票节点协商明确合理付款期限，并设置逾期责任。",
    "EXCESSIVE_LIQUIDATED_DAMAGES": (
        "结合可预见损失、违约情形及合同金额设置合理的违约金计算方式和调整机制。"
    ),
    "OVERBROAD_IP_OWNERSHIP": (
        "区分双方背景知识产权与履约新增成果，并明确转让、许可、使用范围和费用。"
    ),
}


def _type_key(value: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", (value or "").upper()).strip("_")


def canonical_risk_type(risk_type: str, risk_name: str = "") -> str:
    """Return a stable type while retaining unknown enterprise rule codes."""
    key = _type_key(risk_type)
    if key in CANONICAL_RISK_NAMES:
        return key
    if key in RISK_TYPE_ALIASES:
        return RISK_TYPE_ALIASES[key]
    name = (risk_name or "").strip()
    if name in RISK_NAME_ALIASES:
        return RISK_NAME_ALIASES[name]
    for alias, canonical in RISK_NAME_ALIASES.items():
        if len(alias) >= 6 and alias in name:
            return canonical
    return key or risk_type


def canonical_risk_name(risk_type: str, risk_name: str) -> str:
    canonical = canonical_risk_type(risk_type, risk_name)
    if (risk_name or "").strip() in RISK_NAME_ALIASES:
        return CANONICAL_RISK_NAMES.get(canonical, risk_name)
    return (risk_name or "").strip() or CANONICAL_RISK_NAMES.get(canonical, canonical)


def is_aggregate_risk(risk_type: str, risk_name: str = "") -> bool:
    return canonical_risk_type(risk_type, risk_name) in AGGREGATE_RISK_TYPES


def systemic_assessment(risk_types: list[str] | set[str]) -> str:
    concrete = {canonical_risk_type(item) for item in risk_types} & SYSTEMIC_IMBALANCE_TYPES
    if len(concrete) >= 3:
        return "本合同多个具体条款共同显示双方权利义务存在系统性失衡，以上判断不另计为独立风险。"
    return ""
