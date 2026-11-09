KEY_REQUIRED_MISSING = "KEY_REQUIRED_MISSING"
STANDARD_ITEM_MISSING = "STANDARD_ITEM_MISSING"

MISSING_CODES_BY_STANDARD = {
    "STD_CAP": "MISSING_LIABILITY_CAP",
    "STD_DISPUTE": "MISSING_DISPUTE_RESOLUTION",
    "STD_FORCE": "MISSING_FORCE_MAJEURE",
}

MISSING_CODES_BY_NAME = {
    "责任上限": "MISSING_LIABILITY_CAP",
    "争议解决": "MISSING_DISPUTE_RESOLUTION",
    "不可抗力": "MISSING_FORCE_MAJEURE",
}

KEY_REQUIRED_NAMES = {
    "合同主体",
    "付款约定",
    "验收程序",
    "违约责任",
    "责任上限",
    "争议解决",
    "不可抗力",
    "保密义务",
    "知识产权",
    "数据安全",
    "解除与交接",
    "交付安排",
    "劳动报酬与工时",
    "保密信息例外",
    "签署生效",
}


def missing_type_for_standard(standard) -> str:
    return KEY_REQUIRED_MISSING if standard.required else STANDARD_ITEM_MISSING


def missing_type_for_result(name: str, reason: str = "") -> str:
    if reason.startswith("关键必备条款：") or name in KEY_REQUIRED_NAMES:
        return KEY_REQUIRED_MISSING
    return STANDARD_ITEM_MISSING


def canonical_missing_code(name: str, standard_code: str = "") -> str:
    if standard_code in MISSING_CODES_BY_STANDARD:
        return MISSING_CODES_BY_STANDARD[standard_code]
    if name in MISSING_CODES_BY_NAME:
        return MISSING_CODES_BY_NAME[name]
    normalized = "_".join((name or "STANDARD_ITEM").upper().split())
    return f"MISSING_STANDARD_{normalized}"
