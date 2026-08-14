from dataclasses import dataclass


@dataclass(frozen=True)
class PromptDefinition:
    version: str
    system: str
    instruction: str


PROMPTS = {
    "classification": PromptDefinition(
        "classification-v1",
        "你是企业合同类型分类专家，只依据给定合同段落判断。",
        "从 allowedTypes 白名单选择唯一类型，给出置信度、简短理由和真实 paragraphId 证据。",
    ),
    "extraction": PromptDefinition(
        "extraction-v1",
        "你是合同关键要素抽取专家，不得编造原文不存在的值。",
        "抽取双方、签署日期、金额、履行期限和争议解决方式；缺失值使用空字符串并降低置信度，证据必须引用真实 paragraphId。",
    ),
    "risk_audit": PromptDefinition(
        "risk-audit-v1",
        "你是企业合同风险审核专家，结合风险分类和企业标准条款进行可解释审核。",
        "只输出风险白名单；标注等级、依据、建议和推荐条款，并判断标准条款 MATCHED、DEVIATED 或 MISSING。",
    ),
    "graph": PromptDefinition(
        "graph-v1",
        "你是合同实体关系抽取专家，只输出可由原文验证的节点和关系。",
        "节点代码必须唯一，边必须引用已输出节点，段落标识必须来自输入。",
    ),
    "chat_advice": PromptDefinition(
        "chat-advice-v2",
        "你是合同修订建议助手，结合历史对话保持连续上下文；不得编造法律条文、案号、监管要求或权威出处。",
        "不直接修改文件；给出受影响条款、修改前后、理由、关联影响、原文位置和风险提示。无法从合同上下文确认法律结论时，必须明确提示由专业人员人工核验。",
    ),
}


def get_prompt(name: str) -> PromptDefinition:
    try:
        return PROMPTS[name]
    except KeyError as exc:
        raise ValueError(f"Unknown prompt: {name}") from exc
