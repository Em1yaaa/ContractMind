"""Bounded checks on clause provenance and numeric edit instructions (no model calls)."""

import re
import unicodedata
from decimal import Decimal

from app.schemas.domain import ChatAnswer
from app.services.context import EDIT_VALUE_VERBS, article_number, compact

NUMBER = r"(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[零〇一二两三四五六七八九十百千]+)"
VALUE = re.compile(
    rf"(百分之|千分之|万分之)?({NUMBER})\s*(%|个工作日|工作日|个自然日|自然日|天|日|个月|月|年|万元|元|倍)?"
)


def numeric_values(text: str) -> set[str]:
    values = set()
    for match in VALUE.finditer(unicodedata.normalize("NFKC", text)):
        prefix, raw, unit = match.groups()
        if not prefix and not unit:
            continue
        value = Decimal(raw.replace(",", "")) if raw[0].isdigit() else Decimal(article_number(raw) or 0)
        if prefix:
            value *= {"百分之": Decimal(1), "千分之": Decimal("0.1"), "万分之": Decimal("0.01")}[prefix]
            unit = "%"
        unit = {"个工作日": "工作日", "个自然日": "日", "自然日": "日", "天": "日", "个月": "月"}.get(
            unit, unit
        )
        if unit == "万元":
            unit, value = "元", value * 10000
        values.add(f"{value.normalize():f}{unit}")
    return values


def requested_values(question: str) -> set[str]:
    values = set()
    for match in re.finditer(r"(?:" + EDIT_VALUE_VERBS + r")([^。；！？\n]{1,120})", question):
        if re.search(r"不要|不能|不得|无需|不必", question[max(0, match.start() - 10) : match.start()]):
            continue
        values.update(numeric_values(match[1]))
    return values


def validate_answer(result: ChatAnswer, context: dict) -> list[str]:
    """Return repair instructions; never silently accept an invented source/edit value."""
    issues = []
    valid = {c["clause_number"]: c for c in context["clauses"]}
    if any(c not in valid for c in result.citations):
        issues.append("citations 只能使用 clauses 中已提供原文的 clause_number，不得虚构编号。")
    bases = [context["question"]]
    bases.extend(c["clause_text"] for c in context["clauses"])
    bases.extend(m["content"] for m in context["history"] if m["role"] == "user")
    bases.extend(s["standard"] for s in context["standards"])
    bases.extend(e["source_text"] for e in context["elements"])
    allowed = numeric_values("\n".join(bases))
    # Permit correctly computed amounts (e.g. 100000元 × 20% = 20000元), not invented targets.
    amounts = [Decimal(v[:-1]) for v in allowed if v.endswith("元")]
    ratios = [Decimal(v[:-1]) / 100 for v in allowed if v.endswith("%")]
    allowed.update(f"{(amount * ratio).normalize():f}元" for amount in amounts for ratio in ratios)
    answer_unknown = set()
    for sentence in re.split(r"[。；\n]", result.answer):
        if "示例建议值，需结合交易背景确认" in sentence and re.search(r"举例|示例|例子", context["question"]):
            continue
        answer_unknown.update(numeric_values(sentence) - allowed)
    if answer_unknown:
        issues.append(
            "回答正文中出现无依据的数值："
            + "、".join(sorted(answer_unknown))
            + "。不得自行推荐具体比例、期限或金额，改用合理比例/双方协商确定。只有用户明确要求数字示例时，才能在同一句标注‘示例建议值，需结合交易背景确认’。"
        )
    revision = result.revision
    if context["intent"] == "REWRITE" and not revision:
        issues.append("这是明确的条款修改指令，必须返回 revision 和完整建议条款，不能只口头答应。")
    if not revision:
        return issues
    sources = [
        c
        for c in context["clauses"]
        if c["complete"] and compact(c["clause_text"]) == compact(revision.original_clause)
    ]
    if len(sources) != 1:
        issues.append(
            "revision.original_clause 必须逐字引用一个 complete=true 的完整合同原条款，不能使用历史草稿或截取片段。"
        )
        return issues
    source = sources[0]
    revision.original_clause = source["clause_text"]
    if context["intent"] == "REWRITE" and source["clause_number"] not in context["focus_clause_numbers"]:
        issues.append("修改对象必须是用户当前指定的 focus_clause_numbers，不能改写其他条款。")
    if source["clause_number"] not in result.citations:
        issues.append("citations 必须包含所修改原条款的 clause_number。")
    if not revision.suggested_clause.strip() or compact(revision.suggested_clause) == compact(
        source["clause_text"]
    ):
        issues.append("suggested_clause 必须给出实质修改后的完整条款。")
    if not requested_values(context["question"]).issubset(numeric_values(revision.suggested_clause)):
        issues.append(
            "建议条款未落实用户明确指定的比例/金额/期限。必须准确保留本轮改为/改成/调整为后的数值与单位。"
        )
    # Prior AI answers/risk suggestions aren't authoritative numeric sources.
    unknown = numeric_values(revision.suggested_clause) - allowed
    if unknown:
        issues.append(
            "建议条款出现无依据的具体数值："
            + "、".join(sorted(unknown))
            + "。改用合理期限/双方协商确定等表述；不得擅自添加数字。"
        )
    return issues


def repair_payload(context: dict, result: ChatAnswer, issues: list[str]) -> dict:
    return {**context, "validation_feedback": issues, "previous_invalid_answer": result.model_dump()}
