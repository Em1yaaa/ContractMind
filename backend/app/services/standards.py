import re
from difflib import SequenceMatcher
from types import SimpleNamespace

from app.core.config import get_settings
from app.core.errors import AppError
from app.llm.service import LLMCallRequest, LLMService
from app.models import ClauseComparison, MissingClause
from app.schemas.domain import ComparisonResult
from app.services.missing import KEY_REQUIRED_MISSING, missing_type_for_standard

CATEGORY_ANCHORS = {
    "主体": ("甲方：", "乙方：", "统一社会信用代码", "住所", "地址", "授权代表"),
    "付款": ("付款", "支付", "发票", "账期", "结算"),
    "验收": ("验收", "交付", "整改", "异议", "技术指标"),
    "责任": ("违约", "赔偿", "责任上限", "直接损失", "过错"),
    "争议": ("争议", "法院", "仲裁", "诉讼", "管辖"),
    "不可抗力": ("不可抗力", "免责", "减损"),
    "保密": ("保密", "非公开", "商业秘密", "依法披露"),
    "知识产权": ("知识产权", "著作权", "专利", "背景知识产权", "许可"),
    "权利义务": ("变更", "修改", "协商一致", "书面确认"),
    "解除": ("解除", "终止", "催告", "交接"),
    "通知": ("通知", "送达", "电子邮箱", "通知地址"),
    "签署": ("签署", "签字", "签章", "盖章", "生效", "授权代表", "签署日期"),
}

CODE_ANCHORS = {
    "STD_CAP": ("责任上限", "赔偿上限", "累计赔偿", "累计责任", "不超过"),
}


class StandardClauseMatcher:
    def candidates(self, standard, clauses: list, elements: list | None = None) -> list:
        keywords = standard.keywords or [standard.name]
        anchors = CODE_ANCHORS.get(
            standard.code, CATEGORY_ANCHORS.get(standard.clause_category, ())
        )
        scored = []
        for index, clause in enumerate(clauses):
            text = clause.clause_text
            title = clause.clause_title or ""
            if standard.code == "STD_PARTIES" and not self._is_party_candidate(
                clause, index, elements or []
            ):
                continue
            keyword_hits = sum(keyword in text for keyword in keywords)
            anchor_hits = sum(anchor in text for anchor in anchors)
            heading_tokens = (
                {standard.name}
                if standard.code in CODE_ANCHORS
                else {standard.name, standard.clause_category}
            )
            heading_hits = sum(token in title for token in heading_tokens if token)
            structured_hits = self._structured_hits(standard.code, text, elements or [])
            if not (keyword_hits or anchor_hits or heading_hits or structured_hits):
                continue
            similarity = SequenceMatcher(
                None,
                re.sub(r"\s+", "", text)[:1200],
                re.sub(r"\s+", "", standard.standard_text)[:1200],
            ).ratio()
            score = (
                heading_hits * 8
                + keyword_hits * 6
                + min(anchor_hits, 4) * 2
                + structured_hits * 5
                + similarity * 2
                + (3 if standard.code == "STD_PARTIES" and index == 0 else 0)
            )
            scored.append((score, -index, clause))
        return [
            clause
            for score, _, clause in sorted(scored, key=lambda item: (item[0], item[1]), reverse=True)
            if score >= 4
        ][:3]

    @staticmethod
    def _is_party_candidate(clause, index: int, elements: list) -> bool:
        text = clause.clause_text
        explicit = bool(
            re.search(r"(?:^|\n)\s*(?:甲方|乙方)\s*[:：]", text)
            or any(word in text for word in ("统一社会信用代码", "法定代表人", "住所"))
        )
        structured = any(
            item.get("key") in {"party_a", "party_b"}
            and item.get("source_text")
            and item["source_text"] in text
            for item in elements
        )
        return explicit or structured or (index == 0 and clause.clause_number == "前言")

    @staticmethod
    def _structured_hits(code: str, text: str, elements: list) -> int:
        relevant_keys = {
            "STD_PARTIES": {"party_a", "party_b"},
            "STD_PAYMENT": {"amount"},
            "STD_SIGN": {"signing_date"},
        }.get(code, set())
        return sum(
            item.get("key") in relevant_keys
            and bool(item.get("source_text"))
            and item["source_text"] in text
            for item in elements
        )

    @staticmethod
    def _candidate_excerpt(standard, clause) -> str:
        anchors = tuple(
            dict.fromkeys(
                (standard.keywords or [])
                + list(
                    CODE_ANCHORS.get(
                        standard.code, CATEGORY_ANCHORS.get(standard.clause_category, ())
                    )
                )
            )
        )
        segments = [
            segment.strip()
            for segment in re.split(r"(?<=[。！？；;])|\n+", clause.clause_text)
            if segment.strip()
        ]
        selected = [segment for segment in segments if any(anchor in segment for anchor in anchors)]
        if standard.code == "STD_PARTIES":
            selected = [
                segment
                for segment in segments
                if re.search(r"(?:甲方|乙方)\s*[:：]", segment)
                or any(
                    word in segment
                    for word in (
                        "统一社会信用代码",
                        "法定代表人",
                        "授权代表",
                        "履约资格",
                        "主体资格",
                        "合法存续",
                        "住所",
                        "地址",
                    )
                )
            ]
        elif standard.code == "STD_SIGN":
            selected = [
                segment
                for segment in segments
                if any(word in segment for word in CATEGORY_ANCHORS["签署"])
            ]
        return "\n".join(dict.fromkeys(selected))[:1400]

    def compare(
        self,
        standards: list,
        clauses: list,
        kind: str,
        contract_id: int,
        version: int,
        llm: LLMService,
        elements: list | None = None,
    ) -> tuple[list[ClauseComparison], list[MissingClause], list[str]]:
        applicable = [
            standard
            for standard in standards
            if standard.enabled and standard.contract_type in {"ALL", kind}
        ]
        prepared = []
        requests: list[LLMCallRequest] = []
        for standard in applicable:
            candidates = self.candidates(standard, clauses, elements)
            actual = "\n".join(
                excerpt
                for clause in candidates
                if (excerpt := self._candidate_excerpt(standard, clause))
            )[:3600]
            similarity = (
                round(SequenceMatcher(None, actual, standard.standard_text).ratio(), 4)
                if actual
                else 0
            )
            item = {
                "standard": standard,
                "candidates": candidates,
                "actual": actual,
                "similarity": similarity,
                "request_index": None,
            }
            if actual:
                item["request_index"] = len(requests)
                requests.append(
                    LLMCallRequest(
                        "clause_comparison",
                        {
                            "standard": standard.standard_text,
                            "actual": actual,
                            "name": standard.name,
                        },
                        ComparisonResult,
                        batch_index=len(requests) + 1,
                    )
                )
            prepared.append(item)
        for request in requests:
            request.batch_count = len(requests)

        if hasattr(llm, "call_many"):
            outcomes = llm.call_many(
                requests,
                max_workers=get_settings().llm_comparison_max_concurrency,
            )
        else:
            outcomes = []
            for request in requests:
                try:
                    outcomes.append(
                        SimpleNamespace(
                            result=llm.call(request.name, request.payload, request.schema),
                            error=None,
                        )
                    )
                except AppError as exc:
                    outcomes.append(SimpleNamespace(result=None, error=exc))

        comparisons: list[ClauseComparison] = []
        missing: list[MissingClause] = []
        warnings: list[str] = []
        for item in prepared:
            standard = item["standard"]
            candidates = item["candidates"]
            actual = item["actual"]
            request_index = item["request_index"]
            missing_detail = "在已解析正文中未检索到对应内容，建议人工确认并补充。"
            if request_index is None:
                result = ComparisonResult(
                    status="MISSING",
                    difference="未检索到匹配的条款候选。",
                    reason="按企业标准关键词检索；需确认同义表述及解析完整性。",
                    risk_level=standard.risk_level_if_missing,
                    suggestion=standard.standard_text,
                )
            else:
                outcome = outcomes[request_index]
                if outcome.error:
                    warnings.append(
                        f"{standard.name} 语义比对失败 ({outcome.error.code})；"
                        "保留文本候选供人工复核"
                    )
                    result = ComparisonResult(
                        status="PARTIAL_MATCH",
                        difference="已找到候选，模型语义判断不可用。",
                        reason="仅保留确定性检索结果，不推断等价。",
                        risk_level="MEDIUM",
                        suggestion=standard.standard_text,
                    )
                else:
                    result = outcome.result
                missing_detail = (
                    "已检索到相关候选，但模型判断未覆盖标准要求；请结合候选人工确认。"
                )
            if standard.code == "STD_PARTIES":
                result = self._party_comparison(actual, elements or [], standard.standard_text)
                missing_detail = "未识别到甲方或乙方主体信息，建议核对合同首页并补充。"
            if result.status == "MISSING":
                missing.append(
                    self._missing_clause(
                        standard,
                        contract_id,
                        version,
                        missing_detail,
                    )
                )
            comparisons.append(
                ClauseComparison(
                    contract_id=contract_id,
                    review_version=version,
                    standard_clause_id=standard.id,
                    standard_name=standard.name,
                    standard_clause=standard.standard_text,
                    actual_clause=actual,
                    clause_number=", ".join(clause.clause_number for clause in candidates),
                    similarity_score=item["similarity"],
                    **result.model_dump(),
                )
            )
        return comparisons, missing, warnings

    @staticmethod
    def _party_comparison(actual: str, elements: list, suggestion: str) -> ComparisonResult:
        element_values = {
            item.get("key"): item.get("value")
            for item in elements
            if item.get("key") in {"party_a", "party_b"} and item.get("value")
        }

        def named(label: str, key: str) -> bool:
            match = re.search(
                rf"(?:^|\n)\s*{label}\s*[:：]\s*([^\n；;，,]{{2,100}})", actual
            )
            return bool(match and match.group(1).strip(" _—-")) or bool(element_values.get(key))

        has_a, has_b = named("甲方", "party_a"), named("乙方", "party_b")
        if not has_a and not has_b:
            return ComparisonResult(
                status="MISSING",
                difference="未识别到甲方或乙方名称。",
                reason="合同主体信息完全缺失，无法确认签约双方。",
                risk_level="HIGH",
                suggestion=suggestion,
            )

        credit_codes = re.findall(r"(?<![0-9A-Z])[0-9A-Z]{18}(?![0-9A-Z])", actual.upper())
        credit_complete = len(set(credit_codes)) >= 2 or actual.count("统一社会信用代码") >= 2
        address_complete = len(re.findall(r"(?:甲方|乙方)[^\n]{0,8}(?:地址|住所)", actual)) >= 2
        representative_complete = (
            len(re.findall(r"(?:甲方|乙方)[^\n]{0,8}(?:授权代表|法定代表人)", actual)) >= 2
        )
        qualification_complete = bool(re.search(r"(?:履约|签约|主体)资格|合法存续", actual))
        missing_fields = [
            label
            for complete, label in (
                (has_a and has_b, "一方主体名称"),
                (credit_complete, "统一社会信用代码"),
                (address_complete, "双方地址"),
                (representative_complete, "双方授权代表"),
                (qualification_complete, "履约资格说明"),
            )
            if not complete
        ]
        if missing_fields:
            return ComparisonResult(
                status="PARTIAL_MATCH",
                difference="主体信息不完整，缺少：" + "、".join(missing_fields) + "。",
                reason="已识别到至少一方主体名称，不属于合同主体完全缺失。",
                risk_level="MEDIUM",
                suggestion=suggestion,
            )
        return ComparisonResult(
            status="MATCH",
            difference="甲乙方名称、信用代码、地址、授权代表和履约资格信息均已覆盖。",
            reason="主体信息覆盖企业标准要求。",
            risk_level="LOW",
            suggestion=suggestion,
        )

    @staticmethod
    def _missing_clause(standard, contract_id: int, version: int, detail: str) -> MissingClause:
        missing_type = missing_type_for_standard(standard)
        prefix = "关键必备条款：" if missing_type == KEY_REQUIRED_MISSING else "企业标准项："
        return MissingClause(
            contract_id=contract_id,
            review_version=version,
            name=standard.name,
            category=standard.clause_category,
            risk_level=standard.risk_level_if_missing,
            reason=prefix + detail,
            recommended_clause=standard.standard_text,
        )

