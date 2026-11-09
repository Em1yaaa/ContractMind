import math
import re
from collections import Counter

from app.models import ClauseComparison, ContractClause, ContractElement, MissingClause, RiskFinding
from app.repositories.contracts import serialize, version_rows


class RetrievalProvider:
    def rank(self, query: str, documents: list[str]) -> list[int]:
        raise NotImplementedError


def tokenize(text: str) -> list[str]:
    normalized = re.sub(r"\s+", "", text.lower())
    return re.findall(r"[a-z0-9]+", normalized) + [
        normalized[i : i + 2] for i in range(max(0, len(normalized) - 1))
    ]


class KeywordRetrievalProvider(RetrievalProvider):
    def rank(self, query: str, documents: list[str]) -> list[int]:
        tokens = set(tokenize(query))
        corpus = [Counter(tokenize(document)) for document in documents]
        scores = []
        for index, counts in enumerate(corpus):
            score = sum(
                (1 + math.log(counts[token]))
                * math.log(1 + len(corpus) / (1 + sum(token in c for c in corpus)))
                for token in tokens
                if counts[token]
            ) / max(1, math.sqrt(sum(counts.values())))
            scores.append((score, index))
        return [index for _score, index in sorted(scores, key=lambda item: (-item[0], item[1]))]


TOPICS = (
    (("责任", "违约", "赔偿", "上限"), ("违约", "赔偿", "无限责任", "责任上限")),
    (("付款", "支付", "付钱", "账期"), ("付款", "支付", "价款", "结算")),
    (("交货", "交付", "验收"), ("交货", "交付", "验收")),
    (("保密", "秘密"), ("保密", "秘密")),
    (("管辖", "法院", "仲裁", "争议"), ("管辖", "法院", "仲裁", "争议")),
    (("知识产权", "著作权", "成果"), ("知识产权", "著作权", "成果")),
    (("解除", "终止", "退出"), ("解除", "终止")),
    (
        ("双方", "甲方", "乙方", "签署", "签订", "多少钱", "金额", "有效期", "期限"),
        ("甲方", "乙方", "签署", "签订", "金额", "期限"),
    ),
)
ARTICLE = re.compile(r"第\s*([零〇一二两三四五六七八九十百千\d]+)\s*条")
EDIT_VALUE_VERBS = r"改为|改成|修改为|调整为|调整至|替换为|设为|设置为|设定为|控制在|降至|提高到|缩短为|缩短至|缩短到|延长为|延长至|延长到"


def article_number(value: str) -> int | None:
    value = value.strip()
    if value.isdigit():
        return int(value)
    digits = dict(zip("零〇一二两三四五六七八九", (0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9)))
    total = current = 0
    for char in value:
        if char in digits:
            current = digits[char]
        elif char in "十百千":
            total += (current or 1) * {"十": 10, "百": 100, "千": 1000}[char]
            current = 0
        else:
            return None
    return total + current


def clause_identity(number: str) -> int | None:
    match = ARTICLE.search(number)
    if match:
        return article_number(match[1])
    match = re.fullmatch(r"(\d+)[.、．]?", number.strip())
    return int(match[1]) if match else None


def compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def request_intent(question: str) -> str:
    if re.search(
        EDIT_VALUE_VERBS
        + r"|重写|改写|帮我修改|请修改|继续修改|继续优化|再改|(?:请|帮我|再|并|同时)(?:补充|增加|添加)",
        question,
    ) and not re.search(r"不要|不必|无需|先不|别改", question):
        return "REWRITE"
    if re.search(r"怎么|如何|建议|意见|能否|是否|合理|公平", question):
        return "ADVICE"
    return "QUESTION"


class ContractContextService:
    def __init__(self, retriever: RetrievalProvider | None = None):
        self.retriever = retriever or KeywordRetrievalProvider()

    def build(self, db, contract, question: str, history: list) -> dict:
        clauses = version_rows(db, ContractClause, contract)
        history = [m for m in history if m.review_version == contract.review_version]
        risks = version_rows(db, RiskFinding, contract)
        comparisons = version_rows(db, ClauseComparison, contract)
        missing = version_rows(db, MissingClause, contract)
        intent = request_intent(question)
        topics = [words for aliases, words in TOPICS[:-1] if any(w in question for w in aliases)]
        if not topics and any(w in question for w in TOPICS[-1][0]):
            topics = [TOPICS[-1][1]]
        explicit = {article_number(m[1]) for m in ARTICLE.finditer(question)}
        exact = [i for i, c in enumerate(clauses) if clause_identity(c.clause_number) in explicit]
        topic_hits = [i for i, c in enumerate(clauses) if any(w in c.clause_text for t in topics for w in t)]
        title_hits = [
            i for i in topic_hits if any(w in clauses[i].clause_title[:24] for t in topics for w in t)
        ]
        # A fresh subject/explicit article takes priority over the previous conversation.
        recent = next((m for m in reversed(history) if m.role == "assistant" and m.citations), None)
        followup = not explicit and not topics and recent is not None
        focus = exact if explicit else (title_hits or topic_hits)
        if followup:
            focus = [i for i, c in enumerate(clauses) if c.clause_number in recent.citations]
            if recent.revision:
                draft_focus = [
                    i
                    for i, c in enumerate(clauses)
                    if c.clause_text == recent.revision.get("original_clause")
                ]
                focus = draft_focus or focus
        query = question + " " + " ".join(w for t in topics for w in t)
        if followup:
            query += " " + " ".join(m.content[:500] for m in history[-4:] if m.role == "user")
        documents = [
            c.clause_text + " " + " ".join(r.risk_name for r in risks if r.clause_number == c.clause_number)
            for c in clauses
        ]
        order = self.retriever.rank(query, documents)
        focus = sorted(focus, key=lambda i: order.index(i))
        # The selected order is also used by Mock and by the evidence validator.
        order = list(dict.fromkeys(focus + order))
        selected, budget = [], 24000
        for i in order[:8]:
            c = clauses[i]
            if budget <= 0:
                break
            complete = len(c.clause_text) <= budget
            text = c.clause_text if complete else c.clause_text[:budget]
            selected.append(
                {
                    "clause_number": c.clause_number,
                    "clause_title": c.clause_title,
                    "clause_text": text,
                    "page_number": c.page_start,
                    "complete": complete,
                }
            )
            budget -= len(text)
        selected_numbers = {c["clause_number"] for c in selected}
        all_texts = {c.clause_text for c in clauses}
        drafts = {}
        for m in history:
            if m.role == "assistant" and m.revision and m.revision.get("original_clause") in all_texts:
                number = next(
                    c.clause_number for c in clauses if c.clause_text == m.revision["original_clause"]
                )
                if number in selected_numbers and len(m.revision.get("suggested_clause", "")) <= 12000:
                    drafts[number] = {**m.revision, "clause_number": number}
        # Risk retrieval is independent of clause retrieval, so overview/missing risks aren't lost.
        risk_order = self.retriever.rank(query, [r.risk_name + r.evidence + r.reason for r in risks])
        overview = bool(re.search(r"哪些风险|所有风险|总体|整体|主要风险|高风险|风险概况", question))
        if overview:
            risk_order.sort(key=lambda i: {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(risks[i].risk_level, 3))
        risk_rows = [
            serialize(risks[i], exclude={"created_at", "updated_at", "reviewed_at"}) for i in risk_order[:12]
        ]
        risk_rows = [
            r
            for r in risk_rows
            if compact(r["evidence"]) and compact(r["evidence"]) in compact(contract.normalized_text)
        ]
        comparison_order = self.retriever.rank(
            query, [c.standard_name + c.actual_clause + c.difference for c in comparisons]
        )
        clarification = ""
        if explicit and len(exact) != len(explicit):
            clarification = "没有完整定位到指定条款，请确认条款编号，或粘贴需要讨论的条款原文。"
        elif intent == "REWRITE" and len(focus) != 1:
            clarification = "请明确要修改的一个条款编号或条款名称，以免修改到其他条款。"
        elif intent == "REWRITE" and not any(
            c["complete"] and c["clause_number"] == clauses[focus[0]].clause_number for c in selected
        ):
            clarification = "该条款过长，当前上下文未包含完整原文。请缩小修改范围，暂不生成整条替换稿。"
        return {
            "question": question,
            "intent": intent,
            "clarification": clarification,
            "review_version": contract.review_version,
            "contract_name": contract.name,
            "contract_type": contract.contract_type,
            "overview": {
                "risk_score": contract.risk_score,
                "risk_count": len(risks),
                "risk_levels": dict(Counter(r.risk_level for r in risks)),
                "ai_summary": contract.summary,
            },
            "focus_clause_numbers": [clauses[i].clause_number for i in focus],
            "clause_index": [
                {"clause_number": c.clause_number, "title": c.clause_title[:100]} for c in clauses[:300]
            ],
            "clauses": selected,
            "risks": risk_rows,
            "risk_context_complete": len(risks) <= 12 and len(risk_rows) == len(risks),
            "standards": [
                {
                    "name": c.standard_name,
                    "standard": c.standard_clause[:4000],
                    "status": c.status,
                    "actual_clause": c.actual_clause[:4000],
                    "clause_number": c.clause_number,
                    "difference": c.difference,
                    "reason": c.reason,
                    "suggestion": c.suggestion,
                }
                for c in (comparisons[i] for i in comparison_order[:6])
            ],
            "missing_clauses": [
                {"name": m.name, "reason": m.reason, "recommended_clause": m.recommended_clause}
                for m in missing[:8]
            ],
            "elements": [
                {
                    "key": e.key,
                    "label": e.label,
                    "value": e.value,
                    "source_text": e.source_text,
                    "confidence": e.confidence,
                }
                for e in version_rows(db, ContractElement, contract)
            ][:30],
            "latest_drafts": list(drafts.values())[-4:],
            "history": [
                {
                    "role": m.role,
                    "content": m.content[:1800],
                    "citations": m.citations,
                    "review_version": m.review_version,
                }
                for m in history[-12:]
            ],
        }
