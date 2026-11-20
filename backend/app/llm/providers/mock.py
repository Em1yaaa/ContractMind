import json
import re
from difflib import SequenceMatcher

from app.core.config import Settings
from app.llm.base import BaseLLMProvider, LLMResponse, ModelCapabilities
from app.services.elements import extract_demo_elements

CLASSIFIERS = [
    ("NDA", ("保密协议", "NDA")),
    ("EMPLOYMENT", ("劳动合同",)),
    ("OUTSOURCING", ("服务外包", "外包服务")),
    ("PURCHASE", ("采购合同",)),
    ("SALES", ("销售合同",)),
    ("LEASE", ("租赁合同",)),
    ("SOFTWARE", ("软件开发合同",)),
    ("TECH_SERVICE", ("技术服务合同",)),
    ("COOPERATION", ("合作协议",)),
    ("LOAN", ("借款合同",)),
]


class MockLLMProvider(BaseLLMProvider):
    """Offline, keyword-driven simulation. Never claims learned/legal accuracy."""

    name = "mock"
    model = "mock-keyword-v1"
    capabilities = ModelCapabilities(supports_streaming=False)

    def __init__(self, settings: Settings | None = None):
        self.settings = settings

    def chat(self, messages: list[dict], *, json_mode: bool = False) -> LLMResponse:
        request = next(
            (
                json.loads(m["content"])
                for m in messages
                if m["role"] == "user" and m["content"].startswith('{"task"')
            ),
            {"task": "ping", "data": {}},
        )
        task, data = request["task"], request["data"]
        if task == "contract_classification":
            text = data.get("text", "")
            kind, evidence = "OTHER", ""
            for code, words in CLASSIFIERS:
                evidence = next((word for word in words if word in text[:1500]), "")
                if evidence:
                    kind = code
                    break
            output = {
                "contract_type": kind,
                "confidence": 0.86 if kind != "OTHER" else 0.2,
                "reason": "Mock 演示：根据合同标题关键词分类"
                if kind != "OTHER"
                else "证据不足，保留其他类型",
                "evidence": evidence,
            }
        elif task == "element_extraction":
            output = {
                "elements": [
                    element.model_dump()
                    for element in extract_demo_elements(data.get("text", ""))
                    if element.value is not None
                ]
            }
        elif task in {"risk_analysis", "risk_recheck"}:
            # Evidence-anchored demo hypotheses; enterprise rules remain the primary detector.
            risks = []
            signals = [
                ("UNLIMITED_LIABILITY", "无限责任", "无限责任", "HIGH", "责任"),
                ("UNILATERAL_TERMINATION", "单方解除", "单方解除权", "HIGH", "解除"),
                ("UNILATERAL_CHANGE", "单方修改", "单方修改权", "HIGH", "权利义务"),
            ]
            for clause in data.get("clauses", []):
                text = clause["clause_text"]
                for code, keyword, name, level, category in signals:
                    if keyword not in text or re.search(
                        r"(?:不得|不承担|禁止|不享有)[^。；]{0,8}" + keyword, text
                    ):
                        continue
                    risks.append(
                        {
                            "risk_type": code,
                            "risk_name": name,
                            "category": category,
                            "risk_level": level,
                            "original_clause": text,
                            "evidence": keyword,
                            "clause_number": clause["clause_number"],
                            "reason": f"Mock 演示：原文出现“{keyword}”，可能扩大一方负担，需结合交易背景复核。",
                            "potential_impact": "可能造成不可控履约成本或责任分配失衡。",
                            "matched_rule": code,
                            "suggestion": "采用双方对等约定并设置适当边界。",
                            "suggested_clause": "双方经协商一致履行本合同；除法定例外，责任限于可证明的直接损失及双方书面约定的责任上限。",
                            "confidence": 0.8,
                            "source": "LLM",
                        }
                    )
            output = {"risks": risks}
        elif task in {"clause_comparison", "missing_clause"}:
            actual, standard = data.get("actual", ""), data.get("standard", "")
            similarity = SequenceMatcher(None, actual, standard).ratio()
            deviation = any(
                word in actual
                for word in (
                    "无限责任",
                    "单方解除",
                    "单方修改",
                    "180日",
                    "180天",
                    "无须",
                    "无需",
                    "50%",
                    "全部归甲方",
                )
            )
            status = (
                "MISSING"
                if not actual
                else "DEVIATION"
                if deviation
                else "MATCH"
                if similarity > 0.75
                else "PARTIAL_MATCH"
            )
            output = {
                "status": status,
                "difference": "候选条款包含扩大单方权利或义务的表达。"
                if deviation
                else "按文本覆盖度进行演示比对，具体法律等价性需人工复核。",
                "reason": "Mock 关键词与文本相似度比对。",
                "risk_level": "HIGH" if deviation else "MEDIUM" if status != "MATCH" else "LOW",
                "suggestion": standard,
            }
        elif task == "review_summary":
            risks, missing = data.get("risks", []), data.get("missing", [])
            high = [r for r in risks if r["risk_level"] == "HIGH"]
            issues = (
                [r["risk_name"] for r in high[:4]]
                + ["未检索到" + m["name"] for m in missing[:2]]
            )[:5]
            systemic = data.get("systemic_assessment", "")
            output = {
                "overall_assessment": (
                    f"Mock 演示审核发现 {len(risks)} 项风险与 {len(missing)} 项缺失标准。"
                    f"{systemic}建议结合交易背景逐项复核。"
                ),
                "top_issues": issues,
                "priority_actions": ["优先协商高风险责任与解除条款", "补充必要条款并确认双方签署信息"]
                if issues
                else ["核对主体、金额与附件，提交专业法务确认"],
                "signing_recommendation": "NOT_RECOMMENDED"
                if len(high) >= 3
                else "RECOMMENDED_AFTER_REVISION"
                if risks or missing
                else "RECOMMENDED",
            }
        elif task == "risk_suggestion":
            suggestions = []
            for item in data.get("risks", []):
                enterprise = item.get("enterprise_suggestions") or []
                template = enterprise[0]["template_text"] if enterprise else ""
                used = [row["id"] for row in enterprise if row.get("id")]
                suggestion_text = (
                    template
                    if template
                    else "双方应就本条责任范围、限额与例外情形另行书面约定；未约定的，以可证明的直接损失为限。"
                )
                suggestions.append(
                    {
                        "risk_type": item.get("risk_type", ""),
                        "clause_number": item.get("clause_number", ""),
                        "suggestion_text": suggestion_text
                        + (f"（结合{item.get('clause_number') or '相关条款'}的上下文调整表述）" if template else ""),
                        "rationale": "Mock 演示：优先采用企业建议方向，并结合合同原文补充适用范围。"
                        if template
                        else "Mock 演示：未匹配企业建议，以下为模型生成文本，需人工确认。",
                        "reference": enterprise[0]["name"] if enterprise else "",
                        "used_library_ids": used,
                        "confidence": 0.82 if template else 0.55,
                    }
                )
            output = {"suggestions": suggestions}
        elif task == "contract_chat":
            output = self._answer(data)
        else:
            output = {"answer": "Mock 模式运行正常；未调用任何网络服务。"}
        return LLMResponse(
            json.dumps(output, ensure_ascii=False),
            {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        )

    def _answer(self, data: dict) -> dict:
        question = data.get("question", "")
        clauses = data.get("clauses", [])
        risks = data.get("risks", [])
        history = data.get("history", [])
        subject = (
            question + " " + " ".join(m.get("content", "") for m in history[-4:] if m.get("role") == "user")
        )
        candidates = sorted(
            clauses,
            key=lambda c: sum(
                word in c["clause_text"] and word in subject
                for word in ("违约", "责任", "付款", "知识产权", "解除", "保密")
            ),
            reverse=True,
        )
        selected = candidates[0] if candidates else None
        if any(word in question for word in ("修改", "改成", "改为", "上限", "更公平")) and selected:
            ratio = re.search(r"(\d+(?:\.\d+)?)\s*%", question)
            cap = ratio.group(1) + "%" if ratio else "双方书面协商确定的比例"
            if "知识产权" in question:
                suggested = "双方各自已有知识产权仍归原权利人所有。新成果的归属、授权范围、费用和交付材料由双方在附件中明确约定，任何转让须经权利人书面同意。"
            else:
                suggested = f"因一方违约导致的赔偿以可证明的直接损失为限，累计赔偿责任原则上不超过合同总金额的{cap}；故意、重大过失及依法不得限制的责任除外。"
            return {
                "answer": "已生成建议条款。原合同保持不变，请由法务审查例外责任和适用范围后决定采用。此为 Mock 演示建议。",
                "citations": [selected["clause_number"]],
                "revision": {
                    "original_clause": selected["clause_text"],
                    "suggested_clause": suggested,
                    "changes": [
                        f"明确责任边界与上限（{cap}）"
                        if "知识产权" not in question
                        else "区分既有权利与新增成果",
                        "保留需要专业判断的例外情形",
                    ],
                    "reason": "减少单方负担并提高条款可执行性。",
                    "risk_reduction": "需结合全文复核，未估算降低后的评分。",
                },
            }
        if risks:
            risk = risks[0]
            return {
                "answer": f"依据检索到的 {risk.get('clause_number', '相关条款')}：{risk['reason']}\n\n可能影响：{risk['potential_impact']}\n建议：{risk['suggestion']}\n\n这是 Mock 模式的证据检索与解释，需人工复核。",
                "citations": [risk.get("clause_number", "")],
                "revision": None,
            }
        return {
            "answer": "根据当前检索到的条款：\n"
            + (
                selected["clause_text"] + "\n请核对双方权利义务和适用范围。此为 Mock 演示。"
                if selected
                else "暂未找到足够证据，请先完成审核或指明条款编号。"
            ),
            "citations": [selected["clause_number"]] if selected else [],
            "revision": None,
        }

    def health_check(self) -> dict:
        return {"status": "CONNECTED", **self.get_model_info(), "detail": "离线关键词演示，无网络调用"}
