import math
import re
from collections import Counter

from app.models import ClauseComparison, ContractClause, ContractElement, RiskFinding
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
        return [index for _score, index in sorted(scores, reverse=True)]


class ContractContextService:
    def __init__(self, retriever: RetrievalProvider | None = None):
        self.retriever = retriever or KeywordRetrievalProvider()

    def build(self, db, contract, question: str, history: list) -> dict:
        clauses = version_rows(db, ContractClause, contract)
        query = question
        if len(question) < 28 and history:
            query += " " + " ".join(message.content for message in history[-4:] if message.role == "user")
        order = self.retriever.rank(query, [c.clause_text for c in clauses])
        numeral = re.search(r"第\s*([一二三四五六七八九十\d]+)\s*条", question)
        if numeral:
            chinese = {
                str(i): n
                for i, n in enumerate(["零", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十"])
            }
            number = numeral[1]
            aliases = {f"第{number}条", f"第{chinese.get(number, number)}条", number + "."}
            exact = [i for i, c in enumerate(clauses) if c.clause_number in aliases]
            order = exact + [i for i in order if i not in exact]
        selected = [clauses[i] for i in order[:4]]
        selected_numbers = {c.clause_number for c in selected}
        risks = [r for r in version_rows(db, RiskFinding, contract) if r.clause_number in selected_numbers]
        comparisons = [
            c
            for c in version_rows(db, ClauseComparison, contract)
            if any(n in c.clause_number for n in selected_numbers)
        ]
        return {
            "question": question,
            "contract_type": contract.contract_type,
            "clauses": [
                {
                    "clause_number": c.clause_number,
                    "clause_text": c.clause_text[:2400],
                    "page_number": c.page_start,
                }
                for c in selected
            ],
            "risks": [serialize(r, exclude={"created_at", "updated_at", "reviewed_at"}) for r in risks[:6]],
            "standards": [
                {"name": c.standard_name, "standard": c.standard_clause, "status": c.status}
                for c in comparisons[:3]
            ],
            "elements": [
                {"key": e.key, "value": e.value}
                for e in version_rows(db, ContractElement, contract)
                if e.value
            ][:8],
            "history": [{"role": m.role, "content": m.content[:1500]} for m in history[-8:]],
        }
