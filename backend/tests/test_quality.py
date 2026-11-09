import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import select

from app.llm.prompts import VERSION
from app.llm.prompts.risk_analysis import RISK_ANALYSIS_V1
from app.llm.service import LLMService
from app.models import RiskRule, StandardClause
from app.report.service import ReportService, pdf_paragraph_markup, pdf_safe_text
from app.risk_engine.evidence import trim_evidence, trim_risk_context
from app.risk_engine.merger import RiskMerger
from app.risk_engine.rule_matcher import RuleMatcher
from app.risk_engine.scoring import RiskScoreService
from app.risk_engine.taxonomy import canonical_risk_type, systemic_assessment
from app.schemas.domain import ComparisonResult, RiskItem
from app.services.evaluation import canonical_risk_metrics, evaluate_records
from app.services.missing import KEY_REQUIRED_MISSING, STANDARD_ITEM_MISSING, missing_type_for_standard
from app.services.standards import StandardClauseMatcher
from app.services.text import Clause
from app.services.timezone import display_datetime, project_isoformat
from tests.helpers import docx_bytes, review


def clause(text: str, number: str = "第一条", title: str | None = None) -> Clause:
    return Clause(number, title or text[:20], text, 1, 1, 0, len(text))


def risk(
    risk_type: str,
    name: str,
    text: str,
    *,
    number: str = "第一条",
    source: str = "RULE",
    level: str = "HIGH",
    confidence: float = 0.86,
) -> RiskItem:
    return RiskItem(
        risk_type=risk_type,
        risk_name=name,
        category="责任",
        risk_level=level,
        original_clause=text,
        evidence=text,
        page_number=1,
        clause_number=number,
        reason=f"{source} reason",
        potential_impact=f"{source} impact",
        matched_rule=risk_type if source == "RULE" else None,
        suggestion=f"{source} suggestion",
        suggested_clause=f"{source} clause",
        confidence=confidence,
        source=source,
    )


def test_canonical_aliases_cover_legacy_rule_codes():
    assert canonical_risk_type("LONG_PAYMENT") == "LONG_PAYMENT_TERM"
    assert canonical_risk_type("EXCESSIVE_PENALTY") == "EXCESSIVE_LIQUIDATED_DAMAGES"
    assert canonical_risk_type("UNCLEAR_IP") == "OVERBROAD_IP_OWNERSHIP"
    assert canonical_risk_type("UNILATERAL_CHANGE") == "UNILATERAL_MODIFICATION"


def test_rule_and_llm_same_modification_merge_to_hybrid(db):
    rule_row = db.scalar(select(RiskRule).where(RiskRule.code == "UNILATERAL_MODIFICATION"))
    text = "第七条 合同变更 甲方可单方修改合同内容，乙方无权提出异议。"
    rule_item = RuleMatcher().match([clause(text, "第七条")], [rule_row], "PURCHASE")[0]
    llm_item = risk(
        "UNILATERAL_MODIFICATION",
        "甲方单方修改合同且乙方无异议权",
        text,
        number="第七条",
        source="LLM",
        confidence=0.82,
    )
    merged = RiskMerger().merge([rule_item, llm_item])
    assert len(merged) == 1
    assert merged[0].risk_type == "UNILATERAL_MODIFICATION"
    assert merged[0].source == "HYBRID"
    assert "无异议" in merged[0].risk_name
    assert merged[0].reason == "LLM reason"


def test_distinct_liability_dimensions_survive_same_clause():
    text = "第五条 乙方承担无限责任，甲方不承担任何责任。"
    merged = RiskMerger().merge(
        [
            risk("UNLIMITED_LIABILITY", "无限责任", text, number="第五条"),
            risk("ASYMMETRIC_LIABILITY", "双方赔偿责任不对等", text, number="第五条"),
        ]
    )
    assert {item.risk_type for item in merged} == {
        "UNLIMITED_LIABILITY",
        "ASYMMETRIC_LIABILITY",
    }


def test_aggregate_finding_is_suppressed_and_preserved_for_summary():
    concrete = risk(
        "UNILATERAL_MODIFICATION", "单方修改权", "甲方可单方修改合同。", number="第七条"
    )
    aggregate = risk(
        "OVERALL_IMBALANCE", "整体权利义务严重失衡", "乙方无权提出异议。", number="第七条"
    )
    merged = RiskMerger().merge([concrete, aggregate])
    assert [item.risk_type for item in merged] == ["UNILATERAL_MODIFICATION"]
    assert systemic_assessment(
        {"UNILATERAL_MODIFICATION", "UNILATERAL_TERMINATION", "ASYMMETRIC_LIABILITY"}
    )


def test_duplicate_risks_score_once():
    item = risk("UNLIMITED_LIABILITY", "无限责任", "乙方承担无限责任。")
    result = RiskScoreService().calculate([item, item.model_copy(deep=True)], [], [])
    assert result["score"] == 15
    assert result["score_breakdown"]["high_count"] == 1


def test_same_clause_score_contribution_is_capped():
    items = [
        risk("UNLIMITED_LIABILITY", "无限责任", "乙方承担无限责任。", number="第五条"),
        risk(
            "ASYMMETRIC_LIABILITY",
            "双方赔偿责任不对等",
            "甲方不承担任何责任。",
            number="第五条",
        ),
    ]
    result = RiskScoreService().calculate(items, [], [])
    assert result["score"] == 20
    assert result["score_breakdown"]["base_score"] == 30
    assert result["score_breakdown"]["clause_caps_applied"] == [
        {"clause_number": "第五条", "before": 30, "after": 20}
    ]


def test_evidence_trimming_stops_before_signature_block():
    text = (
        "第九条 保密安排 乙方须对所有信息永久保密。\n"
        "甲方授权代表签字：________________\n乙方授权代表签字：________________"
    )
    evidence = trim_evidence(text, text, "OVERBROAD_CONFIDENTIALITY")
    assert evidence == "乙方须对所有信息永久保密。"
    assert evidence in text and "授权代表" not in evidence


def test_party_candidates_exclude_liability_and_termination(db):
    standard = db.scalar(select(StandardClause).where(StandardClause.code == "STD_PARTIES"))
    clauses = [
        clause("采购合同\n甲方：甲公司\n乙方：乙公司", "前言", "采购合同"),
        clause("第五条 乙方承担无限责任。", "第五条"),
        clause("第六条 甲方可随时解除合同。", "第六条"),
    ]
    candidates = StandardClauseMatcher().candidates(standard, clauses)
    actual = "\n".join(StandardClauseMatcher()._candidate_excerpt(standard, item) for item in candidates)
    assert candidates == [clauses[0]]
    assert "无限责任" not in actual and "解除合同" not in actual


def test_signature_candidate_returns_only_signature_excerpt(db):
    standard = db.scalar(select(StandardClause).where(StandardClause.code == "STD_SIGN"))
    item = clause(
        "第九条 保密安排 乙方须对所有信息永久保密。\n"
        "甲方授权代表签字：____\n乙方授权代表签字：____\n签署日期：2026年09月01日",
        "第九条",
    )
    matcher = StandardClauseMatcher()
    candidates = matcher.candidates(standard, [item])
    excerpt = matcher._candidate_excerpt(standard, candidates[0])
    assert "授权代表签字" in excerpt and "签署日期" in excerpt
    assert "永久保密" not in excerpt


def test_missing_items_distinguish_required_and_standard(db):
    cap = db.scalar(select(StandardClause).where(StandardClause.code == "STD_CAP"))
    notice = db.scalar(select(StandardClause).where(StandardClause.code == "STD_NOTICE"))
    _, missing, _ = StandardClauseMatcher().compare(
        [cap, notice], [], "PURCHASE", 999, 1, LLMService(db)
    )
    assert {item.name for item in missing} == {"责任上限", "通知送达"}
    assert missing_type_for_standard(cap) == KEY_REQUIRED_MISSING
    assert missing_type_for_standard(notice) == STANDARD_ITEM_MISSING
    assert next(item for item in missing if item.name == "责任上限").reason.startswith("关键必备条款")
    assert next(item for item in missing if item.name == "通知送达").reason.startswith("企业标准项")


def test_canonical_evaluation_metrics_and_element_modes():
    metrics = canonical_risk_metrics(
        ["LONG_PAYMENT", "UNLIMITED_LIABILITY", "EXTRA"],
        ["LONG_PAYMENT_TERM", "UNLIMITED_LIABILITY", "SUBJECTIVE_ACCEPTANCE"],
    )
    assert metrics == {
        "tp": 2,
        "fp": 1,
        "fn": 1,
        "precision": 0.666667,
        "recall": 0.666667,
        "f1": 0.666667,
    }
    result = evaluate_records(
        [{"id": "a", "contract_type": "PURCHASE", "elements": {"amount": "100，000"}}],
        [{"id": "a", "contract_type": "PURCHASE", "elements": {"amount": "100,000"}}],
    )
    assert result["classification_accuracy"] == 1
    assert result["elements_exact"]["f1"] == 0
    assert result["elements_normalized"]["f1"] == 1


def test_purchase_ground_truth_fixture_matches_mock_pipeline(authorized):
    fixture_path = Path(__file__).parents[2] / "evaluation" / "fixtures" / "purchase_risk_ground_truth.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    source = (Path(__file__).parents[2] / "demo_data" / "purchase_risk.txt").read_text(
        encoding="utf-8"
    )
    uploaded = authorized.post(
        "/api/v1/contracts/upload",
        files={
            "file": (
                "purchase_risk.docx",
                docx_bytes(source),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    ).json()
    result = review(authorized, uploaded["id"])
    assert {item["risk_type"] for item in result["risks"]} == set(fixture["risks"])
    assert len(result["risks"]) == 9
    assert {
        item["missing_code"]
        for item in result["missing_clauses"]
        if item["missing_type"] == KEY_REQUIRED_MISSING
    } == set(fixture["missing"])
    assert result["risk_score"] == 95
    assert "系统性失衡" in result["summary"]["overall_assessment"]


def test_party_names_without_credit_codes_are_partial_not_missing(db):
    standard = db.scalar(select(StandardClause).where(StandardClause.code == "STD_PARTIES"))
    llm = SimpleNamespace(
        call=lambda *args: ComparisonResult(
            status="MISSING",
            difference="模型误判为缺失",
            reason="模型结果应被确定性主体覆盖纠正",
            risk_level="HIGH",
            suggestion=standard.standard_text,
        )
    )
    comparisons, missing, _ = StandardClauseMatcher().compare(
        [standard],
        [clause("采购合同\n甲方：澄川智造有限公司\n乙方：远岑技术有限公司", "前言")],
        "PURCHASE",
        999,
        1,
        llm,
    )
    assert comparisons[0].status == "PARTIAL_MATCH"
    assert "主体信息不完整" in comparisons[0].difference
    assert not missing


def test_party_state_is_missing_only_when_absent_and_matches_when_complete():
    compare = StandardClauseMatcher._party_comparison
    assert compare("", [], "标准主体条款").status == "MISSING"
    complete = (
        "甲方：澄川智造有限公司\n甲方统一社会信用代码：91310000123456789A\n"
        "甲方地址：上海市\n甲方授权代表：张三\n"
        "乙方：远岑技术有限公司\n乙方统一社会信用代码：91310000987654321B\n"
        "乙方地址：杭州市\n乙方授权代表：李四\n双方均合法存续并具备履约资格。"
    )
    assert compare(complete, [], "标准主体条款").status == "MATCH"


def test_risk_context_stops_at_signature_and_next_clause():
    source = (
        "第九条 保密安排 乙方须对所有信息永久保密。\n"
        "甲方授权代表签字：________________\n"
        "乙方授权代表签字：________________\n"
        "第十条 其他约定 双方另行协商。"
    )
    assert trim_risk_context(source, "永久保密") == "第九条 保密安排 乙方须对所有信息永久保密。"


def test_report_timezone_converts_utc_to_asia_shanghai():
    reviewed_at = datetime(2026, 9, 12, 7, 8, 0)
    assert display_datetime(reviewed_at) == "2026-09-12 15:08:00"
    assert project_isoformat(reviewed_at) == "2026-09-12T15:08:00+08:00"
    html = ReportService().html(
        {
            "name": "时区测试",
            "contract_type": "PURCHASE",
            "review_version": 1,
            "reviewed_at": reviewed_at,
            "task": None,
            "risk_score": 0,
            "warnings": [],
            "elements": [],
            "risks": [],
            "missing_clauses": [],
            "clause_comparisons": [],
            "visual_findings": [],
            "summary": {},
            "score_breakdown": {},
        }
    )
    assert "2026-09-12 15:08:00（Asia/Shanghai）" in html


def test_pdf_uses_safe_fallbacks_for_unsupported_symbols():
    assert pdf_safe_text("类型 · 版本 — 修改前 → 修改后") == "类型 / 版本 - 修改前 -> 修改后"
    assert "□" not in pdf_safe_text("重点 • 说明…")
    assert '<font name="Helvetica"> PDF / v4</font>' in pdf_paragraph_markup("报告 PDF / v4")


def test_risk_prompt_forbids_unanchored_numeric_suggestions():
    assert VERSION == "v5-risk-recall"
    for example in ("20%", "30日", "15个工作日", "5年", "每日万分之五"):
        assert example in RISK_ANALYSIS_V1
    assert "示例建议值，需结合交易背景确认" in RISK_ANALYSIS_V1
    assert "企业标准条款已有明确数值时可以引用" in RISK_ANALYSIS_V1
