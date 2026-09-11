import re
from datetime import date
from decimal import Decimal

import regex

from app.schemas.domain import RiskItem


class RuleMatcher:
    def match(self, clauses: list, rules: list, contract_type: str) -> list[RiskItem]:
        findings = []
        for rule in rules:
            if not rule.enabled or (
                rule.applicable_contract_types and contract_type not in rule.applicable_contract_types
            ):
                continue
            for clause in clauses:
                text = clause.clause_text
                evidence = ""
                for keyword in rule.keywords:
                    for match in re.finditer(re.escape(keyword), text):
                        preceding = text[max(0, match.start() - 12) : match.start()]
                        if not re.search(
                            r"(?:不得|不承担|禁止|不享有|不适用|取消)[^。；\n]{0,8}$", preceding
                        ):
                            evidence = keyword
                            break
                    if evidence:
                        break
                if rule.regex_pattern:
                    try:
                        matched = regex.search(rule.regex_pattern, text, timeout=0.05)
                    except (TimeoutError, regex.error):
                        continue
                    evidence = matched.group(0) if matched else ""
                if evidence:
                    findings.append(self.finding(rule, clause, evidence, rule.description))
        return findings

    @staticmethod
    def finding(rule, clause, evidence: str, reason: str) -> RiskItem:
        return RiskItem(
            risk_type=rule.code,
            risk_name=rule.name,
            category=rule.category,
            risk_level=rule.default_level,
            original_clause=clause.clause_text,
            evidence=evidence,
            page_number=clause.page_start,
            bbox=clause.bbox,
            clause_number=clause.clause_number,
            reason=reason,
            potential_impact="可能增加履约、争议处理或赔偿成本；具体影响需结合交易背景确认。",
            matched_rule=rule.code,
            suggestion=rule.suggestion_template,
            suggested_clause=rule.suggestion_template,
            confidence=0.86,
            source="RULE",
        )

    def deterministic(self, clauses: list, rules: list) -> list[RiskItem]:
        by_code = {rule.code: rule for rule in rules if rule.enabled}
        results = []
        text = "\n".join(c.clause_text for c in clauses)
        dates = {}
        for label in ("履行开始日期", "履行结束日期", "签署日期"):
            match = re.search(label + r"\s*[:：|]\s*(\d{4})[年\-/](\d{1,2})[月\-/](\d{1,2})日?", text)
            if match:
                try:
                    dates[label] = (date(*(int(x) for x in match.groups())), match.group(0))
                except ValueError:
                    if "DATE_LOGIC" in by_code:
                        clause = next(c for c in clauses if match.group(0) in c.clause_text)
                        results.append(
                            self.finding(
                                by_code["DATE_LOGIC"],
                                clause,
                                match.group(0),
                                "日期不是有效日历日期，请核对原件或 OCR 结果。",
                            )
                        )
        if "DATE_LOGIC" in by_code and "履行开始日期" in dates and "履行结束日期" in dates:
            start, end = dates["履行开始日期"], dates["履行结束日期"]
            if start[0] > end[0]:
                clause = next(c for c in clauses if end[1] in c.clause_text)
                results.append(
                    self.finding(
                        by_code["DATE_LOGIC"],
                        clause,
                        end[1],
                        f"开始日期 {start[0]} 晚于结束日期 {end[0]}，顺序矛盾。",
                    )
                )
        if "DATE_LOGIC" in by_code and "签署日期" in dates and "履行结束日期" in dates:
            if dates["签署日期"][0] > dates["履行结束日期"][0]:
                evidence = dates["签署日期"][1]
                clause = next(c for c in clauses if evidence in c.clause_text)
                results.append(
                    self.finding(
                        by_code["DATE_LOGIC"],
                        clause,
                        evidence,
                        "签署日期晚于履行结束日期，请确认是否存在合法的追溯确认安排或日期录入错误。",
                    )
                )
        pattern = r"(?:合同总金额|合同总价|合同金额)\s*[:：为|]?\s*(?:人民币|CNY|￥|¥)?\s*([\d,，]+(?:\.\d+)?)\s*(万元|元)"
        amounts = list(re.finditer(pattern, text))
        values = {
            Decimal(m[1].replace(",", "").replace("，", "")) * (10000 if m[2] == "万元" else 1)
            for m in amounts
        }
        if len(values) > 1 and "AMOUNT_CONFLICT" in by_code:
            evidence = amounts[-1].group(0)
            clause = next(c for c in clauses if evidence in c.clause_text)
            results.append(
                self.finding(
                    by_code["AMOUNT_CONFLICT"],
                    clause,
                    evidence,
                    "同一合同中明确标注的合同总金额出现多个不同数值，请核对是否为修订、分期或附件冲突。",
                )
            )
        return results
