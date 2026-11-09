"""Language variants for enabled enterprise policies, never evaluation labels.

Numeric variants are checked against the configured regex, preserving enterprise
thresholds. Evidence always refers to the original sentence, not rewritten text.
"""

import re

import regex

from app.risk_engine.taxonomy import canonical_risk_type

FOCUS = {
    "UNLIMITED_LIABILITY": "检查普通违约赔偿是否无金额上限；区分明确责任上限及法定例外。",
    "ASYMMETRIC_LIABILITY": "检查是否一方全面免责而另一方赔偿全部损失，区分按过错承担责任。",
    "UNILATERAL_TERMINATION": "检查一方能否任意终止并拒绝结算补偿，区分根本违约等明确解除条件。",
    "UNILATERAL_MODIFICATION": "检查一方可否单独变更价格、内容且另一方不能异议，区分双方书面同意。",
    "SUBJECTIVE_ACCEPTANCE": "检查验收是否由一方自行判断、以主观满意为准并排除异议，区分客观指标。",
    "OVERBROAD_CONFIDENTIALITY": "检查保密是否覆盖公开信息、永久且不允许依法披露；区分商业秘密及合理例外。",
    "OVERBROAD_IP_OWNERSHIP": "检查是否转让履约前已有成果、背景知识产权或通用工具；区分仅约定新增特定成果。",
    "LONG_PAYMENT_TERM": "结合企业付款规则检查账期及起算条件，识别自然日、工作日等不同表达。",
    "EXCESSIVE_LIQUIDATED_DAMAGES": "结合企业规则检查固定违约金及损失对应关系，比例可能在违约金词语之前。",
    "UNFAVORABLE_JURISDICTION": "检查是否由一方单独指定无合理联系的争议机构或境外法院。",
}

_PATTERNS = {
    "UNLIMITED_LIABILITY": r"(?:无上限(?:的)?责任|(?:责任|赔偿)(?:金额|总额)?[^。；\n]{0,12}(?:不受任何限制|不设(?:任何)?上限|无(?:任何)?上限))",
    "ASYMMETRIC_LIABILITY": r"(?:甲方|一方)[^。；\n]{0,8}不承担任何(?:违约|赔偿)?责任[^。\n]{0,35}(?:乙方|另一方)[^。\n]{0,15}(?:全部损失|一切损失)",
    "UNILATERAL_TERMINATION": r"(?:可|有权|享有)[^。；\n]{0,8}(?:任意|随时|无条件)(?:单方)?(?:终止|解除)",
    "UNILATERAL_MODIFICATION": r"(?:单方|自行)[^。；\n]{0,10}(?:变更|调整|修改)[^。；\n]{0,50}(?:不得异议|不得提出异议|无权异议|不得拒绝)",
    "SUBJECTIVE_ACCEPTANCE": r"(?:自行决定[^。；\n]{0,25}验收|自行判断[^。；\n]{0,25}验收|验收[^。；\n]{0,18}(?:主观满意|满意为准))",
    "OVERBROAD_CONFIDENTIALITY": r"(?:(?:一切|任何来源的|所有|任何)[^。；\n]{0,20}信息[^。；\n]{0,25}(?:永久|无限期)保密|(?:永久|无限期)保密[^。；\n]{0,30}(?:公开信息|依法披露))",
    "OVERBROAD_IP_OWNERSHIP": r"(?:(?:已有|既有|履约前|背景)[^。；\n]{0,45}知识产权[^。；\n]{0,25}(?:归甲方|归委托方|转让|无偿)|(?:所有知识产权|全部知识产权|通用工具)[^。；\n]{0,25}(?:一并转让|归甲方|归委托方))",
}

_ANCHORS = {
    "UNLIMITED_LIABILITY": ("责任", "赔偿"),
    "ASYMMETRIC_LIABILITY": ("责任", "赔偿"),
    "UNILATERAL_TERMINATION": ("解除", "终止"),
    "UNILATERAL_MODIFICATION": ("变更", "修改", "调整单价"),
    "SUBJECTIVE_ACCEPTANCE": ("验收",),
    "OVERBROAD_CONFIDENTIALITY": ("保密",),
    "OVERBROAD_IP_OWNERSHIP": ("知识产权", "通用工具", "既有成果"),
    "LONG_PAYMENT_TERM": ("付款", "支付"),
    "EXCESSIVE_LIQUIDATED_DAMAGES": ("违约金",),
    "UNFAVORABLE_JURISDICTION": ("管辖", "境外法院"),
}


def applies(rule, contract_type: str) -> bool:
    return bool(rule.enabled) and (
        not rule.applicable_contract_types or contract_type in rule.applicable_contract_types
    )


def safe_search(pattern: str, text: str):
    try:
        return regex.search(pattern, text, timeout=0.05) if pattern else None
    except (TimeoutError, regex.error):
        return None


def protected(text: str, start: int, kind: str) -> bool:
    before = text[max(0, start - 24) : start]
    if re.search(r"(?:不得|不承担|禁止|不享有|不适用|取消|不是|并非|而非)[^。；;\n]{0,12}$", before):
        return True
    # Scope exclusions in the same sentence must not become positive findings.
    if kind == "OVERBROAD_IP_OWNERSHIP" and re.search(
        r"(?:既有|已有|背景)[^。；\n]{0,20}(?:仍归|保留|不转让|不包括)|(?:不包括|排除)[^。；\n]{0,20}(?:既有|已有|背景)",
        text,
    ):
        return True
    if kind == "OVERBROAD_CONFIDENTIALITY" and re.search(
        r"(?:已公开|已经公开|依法披露)[^。；\n]{0,15}(?:除外|不受|不适用|不包括)|(?:允许|可以)依法披露", text
    ):
        return True
    if kind == "UNILATERAL_TERMINATION" and re.search(
        r"仅(?:在|当|限于)[^。；\n]{0,25}(?:根本违约|重大违约|法定解除)", text
    ):
        return True
    return False


def _sentences(text: str):
    for match in re.finditer(r"[^。；;\n]+[。；;]?", text):
        yield match.group(), match.start()


def evidence_for(rule, text: str) -> str:
    kind = canonical_risk_type(rule.code, rule.name)
    # Explicit regex remains authoritative for the enterprise numeric threshold.
    if rule.regex_pattern:
        match = safe_search(rule.regex_pattern, text)
        if match and not protected(text, match.start(), kind):
            negated_number = kind in {"LONG_PAYMENT_TERM", "EXCESSIVE_LIQUIDATED_DAMAGES"} and re.search(
                r"(?:不得|禁止|不是|并非|不采用|不适用)[^。；\n]{0,12}\d", match.group()
            )
            if not negated_number:
                return match.group()[:600]
        if kind not in {"LONG_PAYMENT_TERM", "EXCESSIVE_LIQUIDATED_DAMAGES"}:
            return ""
    else:
        for keyword in rule.keywords:
            for match in re.finditer(re.escape(keyword), text):
                if not protected(text, match.start(), kind):
                    return match.group()[:600]
    for sentence, offset in _sentences(text):
        if kind == "LONG_PAYMENT_TERM" and rule.regex_pattern:
            rewritten = re.sub(r"(\d+)\s*个?\s*(?:自然日|工作日)", r"\1日", sentence)
            match = safe_search(rule.regex_pattern, rewritten)
            if match and not protected(sentence, match.start(), kind):
                return sentence.strip()[:600]
        if kind == "EXCESSIVE_LIQUIDATED_DAMAGES" and rule.regex_pattern and "违约金" in sentence:
            for amount in re.finditer(r"\d+(?:\.\d+)?\s*[%％]", sentence):
                near = sentence[max(0, amount.start() - 35) : amount.end() + 20]
                if "违约金" in near and safe_search(rule.regex_pattern, "违约金" + amount.group()):
                    if not protected(sentence, amount.start(), kind):
                        return sentence.strip()[:600]
        pattern = _PATTERNS.get(kind)
        if pattern:
            match = re.search(pattern, sentence)
            if match and not protected(sentence, match.start(), kind):
                return sentence.strip()[:600]
    return ""


def relevant(rule, text: str) -> bool:
    kind = canonical_risk_type(rule.code, rule.name)
    return bool(evidence_for(rule, text)) or any(
        token in text for token in (*rule.keywords, *_ANCHORS.get(kind, ()))
    )


def rule_payload(rule) -> dict:
    kind = canonical_risk_type(rule.code, rule.name)
    return {
        "code": rule.code,
        "canonical_type": kind,
        "name": rule.name,
        "description": rule.description,
        "suggestion": rule.suggestion_template,
        "keywords": rule.keywords,
        "regex_pattern": rule.regex_pattern,
        "review_focus": FOCUS.get(kind, rule.description),
    }
