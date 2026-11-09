import json
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from app.llm.base import LLMResponse
from app.llm.factory import LLMFactory
from app.llm.prompts import VERSION, prompt_version
from app.llm.providers.mock import MockLLMProvider
from app.models import (
    ChatMessage,
    ChatSession,
    ClauseComparison,
    Contract,
    ContractClause,
    ContractElement,
    LLMCallLog,
    MissingClause,
    RiskFinding,
)
from app.schemas.domain import ChatAnswer
from app.services.chat import answer_message
from app.services.chat_grounding import numeric_values, requested_values, validate_answer
from app.services.context import ContractContextService, clause_identity, request_intent
from app.services.text import ClauseSplitter
from tests.helpers import upload_docx

TEXT = """采购合同
甲方：清岚测试公司
乙方：和序测试公司
合同金额：100000元
第一条 付款安排 甲方验收合格且收到发票后30日内支付价款。
第二条 违约责任 乙方对任何损失承担无限责任。故意违约的责任不得限制。
第三条 保密 双方对非公开商业秘密承担保密义务，已公开信息除外。
第四条 争议解决 协商不成，向合同履行地人民法院起诉。"""


def fixture_contract(authorized, db, text=TEXT):
    contract = db.get(Contract, upload_docx(authorized, text)["id"])
    contract.normalized_text, contract.review_version, contract.status = text, 1, "COMPLETED"
    for c in ClauseSplitter().split([SimpleNamespace(page_number=1, normalized_text=text, blocks=[])]):
        db.add(ContractClause(contract_id=contract.id, review_version=1, **vars(c)))
    session = ChatSession(contract_id=contract.id, user_id=contract.owner_id)
    db.add(session)
    db.commit()
    return contract, session


class ScriptedProvider(MockLLMProvider):
    def __init__(self, replies):
        super().__init__()
        self.replies, self.payloads = replies, []

    def chat(self, messages, *, json_mode=False):
        self.payloads.append(json.loads(messages[-1]["content"])["data"])
        reply = self.replies[min(len(self.payloads) - 1, len(self.replies) - 1)]
        if callable(reply):
            reply = reply(self.payloads[-1])
        return LLMResponse(json.dumps(reply, ensure_ascii=False))


def draft(context, percentage="20%"):
    c = next(c for c in context["clauses"] if c["clause_number"] == "第二条")
    return {
        "answer": "根据第二条生成建议稿，原合同尚未覆盖。",
        "citations": ["第二条"],
        "revision": {
            "original_clause": c["clause_text"],
            "suggested_clause": f"第二条 违约责任 乙方累计违约责任不超过合同金额的{percentage}。故意违约的责任不得限制。",
            "changes": ["调整累计赔偿上限"],
            "reason": "落实协商要求",
            "risk_reduction": "需人工复核",
        },
    }


def test_multi_turn_drafts_and_original_are_distinct(authorized, db):
    contract, session = fixture_contract(authorized, db)
    provider = ScriptedProvider(
        [draft, lambda c: draft(c, "25%"), {"answer": "原合同第二条仍为无限责任。", "citations": ["第二条"]}]
    )
    first = answer_message(db, session, contract, "将违约责任上限改为合同金额的20%", provider)
    # Referencing the price basis must not make the next edit target ambiguous.
    first.citations = ["第二条", "前言"]
    db.commit()
    second = answer_message(db, session, contract, "保留其他内容，再改为25%", provider)
    third = answer_message(db, session, contract, "原合同违约责任是怎么约定的？", provider)
    assert "20%" in first.revision["suggested_clause"]
    assert "25%" in second.revision["suggested_clause"]
    assert "无限责任" in second.revision["original_clause"]
    assert "故意违约的责任不得限制" in second.revision["suggested_clause"]
    assert provider.payloads[1]["latest_drafts"][0]["suggested_clause"] == first.revision["suggested_clause"]
    assert provider.payloads[2]["latest_drafts"][0]["suggested_clause"] == second.revision["suggested_clause"]
    assert third.revision is None and contract.normalized_text == TEXT
    assert db.scalar(select(func.count()).select_from(ChatMessage)) == 6
    assert db.scalar(select(LLMCallLog.prompt_version)) == "v6.1-chat-grounded"
    assert prompt_version("risk_analysis") == VERSION == "v5-risk-recall"


def test_wrong_numeric_edit_is_repaired_once(authorized, db):
    contract, session = fixture_contract(authorized, db)
    provider = ScriptedProvider([lambda c: draft(c, "30%"), draft])
    result = answer_message(db, session, contract, "把第二条的责任上限改为20%", provider)
    assert len(provider.payloads) == 2
    assert provider.payloads[1]["validation_feedback"]
    assert "20%" in result.revision["suggested_clause"]


def test_chat_json_repair_targets_unescaped_quote_problem(authorized, db):
    contract, session = fixture_contract(authorized, db)

    class BadQuotes(MockLLMProvider):
        calls = 0

        def chat(self, messages, *, json_mode=False):
            self.calls += 1
            if self.calls == 1:
                return LLMResponse('{"answer":"原文"无限责任"需修改"}')
            assert "未转义的英文双引号" in messages[-1]["content"]
            context = json.loads(messages[1]["content"])["data"]
            return LLMResponse(json.dumps(draft(context), ensure_ascii=False))

    provider = BadQuotes()
    result = answer_message(db, session, contract, "把第二条上限改为20%", provider)
    assert provider.calls == 2 and "20%" in result.revision["suggested_clause"]
    assert db.scalar(select(LLMCallLog)).token_usage["retry_count"] == 1


@pytest.mark.parametrize("failure", ["source", "number", "citation", "unchanged", "missing_revision"])
def test_unreliable_edit_not_saved(authorized, db, monkeypatch, failure):
    contract, session = fixture_contract(authorized, db)

    def bad(context):
        result = draft(context)
        if failure == "source":
            result["revision"]["original_clause"] = "第二条 伪造原文"
        elif failure == "number":
            result["revision"]["suggested_clause"] += "应在15个工作日内支付。"
        elif failure == "citation":
            result["citations"] = ["第九十九条"]
        elif failure == "unchanged":
            result["revision"]["suggested_clause"] = result["revision"]["original_clause"]
        else:
            result["revision"] = None
        return result

    provider = ScriptedProvider([bad])
    monkeypatch.setattr(LLMFactory, "create", lambda *args, **kwargs: provider)
    response = authorized.post(
        f"/api/v1/chat/sessions/{session.id}/messages", json={"content": "将第二条上限改为20%"}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "LLM_EVIDENCE_INVALID"
    assert len(provider.payloads) == 2
    assert db.scalar(select(func.count()).select_from(ChatMessage)) == 0


def test_new_topic_does_not_reuse_previous_focus(authorized, db):
    contract, session = fixture_contract(authorized, db)
    provider = ScriptedProvider([draft])
    answer_message(db, session, contract, "把违约责任上限改为20%", provider)
    history = list(db.scalars(select(ChatMessage)))
    context = ContractContextService().build(db, contract, "把付款期限改为15个工作日", history)
    assert context["focus_clause_numbers"] == ["第一条"]
    assert context["clarification"] == ""
    assert context["clauses"][0]["clause_number"] == "第一条"


def test_rereview_excludes_old_turns_and_drafts(authorized, db):
    contract, session = fixture_contract(authorized, db)
    provider = ScriptedProvider([draft])
    answer_message(db, session, contract, "把违约责任上限改为20%", provider)
    contract.review_version = 2
    # Simulate the new version's parsed clauses without changing its content.
    for c in list(db.scalars(select(ContractClause))):
        fields = {
            key: getattr(c, key)
            for key in (
                "clause_number",
                "clause_title",
                "clause_text",
                "page_start",
                "page_end",
                "position_start",
                "position_end",
            )
        }
        db.add(ContractClause(contract_id=contract.id, review_version=2, **fields))
    db.commit()
    result = answer_message(db, session, contract, "保留其他内容，再改为25%", provider)
    assert result.revision is None and "请明确" in result.content
    context = ContractContextService().build(
        db, contract, "违约责任怎么改？", list(db.scalars(select(ChatMessage)))
    )
    assert context["latest_drafts"] == []
    assert all(m["review_version"] == 2 for m in context["history"])
    assert len(provider.payloads) == 1


@pytest.mark.parametrize("question", ["帮我修改合同", "把第99条改为20%", "把第一条和第二条都改为20%"])
def test_ambiguous_or_unknown_target_clarifies_without_generation(authorized, db, question):
    contract, session = fixture_contract(authorized, db)
    provider = ScriptedProvider([])
    result = answer_message(db, session, contract, question, provider)
    assert result.revision is None and result.provider is None
    assert provider.payloads == []


def test_exact_chinese_article_and_long_complete_clause(authorized, db):
    long_clause = "第十二条 保密 " + "履行保密义务。" * 500 + "依法披露除外。"
    contract, _ = fixture_contract(authorized, db, TEXT + "\n" + long_clause)
    context = ContractContextService().build(db, contract, "请把第12条改写得更清楚", [])
    assert context["clauses"][0]["clause_text"] == long_clause
    assert context["clauses"][0]["complete"]
    assert context["clarification"] == ""
    assert clause_identity("第一百零二条") == 102


def test_incomplete_clause_is_not_rewritten(authorized, db):
    contract, session = fixture_contract(authorized, db, TEXT + "\n第五条 " + "条款内容。" * 5000)
    provider = ScriptedProvider([])
    result = answer_message(db, session, contract, "请改写第五条", provider)
    assert "未包含完整原文" in result.content and result.revision is None


def test_context_contains_full_elements_missing_and_unnumbered_risks(authorized, db):
    contract, _ = fixture_contract(authorized, db)
    for i in range(15):
        db.add(
            ContractElement(
                contract_id=contract.id,
                review_version=1,
                key=f"field{i}",
                label=f"字段{i}",
                value="原文值",
                source_text="乙方：和序测试公司",
            )
        )
    db.add(
        MissingClause(
            contract_id=contract.id,
            review_version=1,
            name="履行期限",
            category="期限",
            risk_level="MEDIUM",
            reason="缺少期限",
            recommended_clause="双方约定期限。",
        )
    )
    db.add(
        ClauseComparison(
            contract_id=contract.id,
            review_version=1,
            standard_name="付款",
            standard_clause="验收后30日支付",
            actual_clause="30日内支付",
            clause_number="第一条",
            similarity_score=1,
            status="PARTIAL_MATCH",
            difference="需明确起算点",
            risk_level="LOW",
            reason="明确起算条件",
            suggestion="保持验收和发票条件",
        )
    )
    db.add(
        RiskFinding(
            contract_id=contract.id,
            review_version=1,
            risk_type="UNLIMITED_LIABILITY",
            risk_name="无限责任",
            category="责任",
            risk_level="HIGH",
            original_clause="乙方对任何损失承担无限责任。",
            evidence="承担无限责任",
            clause_number="",
            reason="无上限",
            potential_impact="可能超额赔偿",
            suggestion="协商上限",
            suggested_clause="约定合理上限",
            confidence=1,
            source="RULE",
            provider="mock",
            model="test",
        )
    )
    db.commit()
    context = ContractContextService().build(db, contract, "有哪些风险和缺失条款？", [])
    assert len(context["elements"]) == 15
    assert context["risks"][0]["risk_name"] == "无限责任"
    assert context["overview"]["risk_count"] == 1
    assert context["missing_clauses"][0]["name"] == "履行期限"
    assert context["standards"][0]["actual_clause"] == "30日内支付"


def test_numeric_normalization_and_intent():
    assert numeric_values("20％、百分之二十、每日万分之五、15个工作日、30天、10万元") == {
        "20%",
        "0.05%",
        "15工作日",
        "30日",
        "100000元",
    }
    assert requested_values("将第二条从30%改为20%") == {"20%"}
    assert requested_values("将付款期限缩短到15个工作日") == {"15工作日"}
    assert request_intent("责任上限是否合理？") == "ADVICE"
    assert request_intent("风险会增加吗？") == "QUESTION"
    assert request_intent("不要改写，只解释风险") == "QUESTION"
    assert request_intent("将付款期限缩短到15个工作日") == "REWRITE"
    assert numeric_values("100,000元和20,000元") == {"100000元", "20000元"}


def test_advice_body_numbers_grounded_and_derived_amounts_allowed(authorized, db):
    contract, _ = fixture_contract(authorized, db)
    context = ContractContextService().build(db, contract, "第二条如何协商？", [])
    assert validate_answer(ChatAnswer(answer="建议责任上限为120%至150%。", citations=["第二条"]), context)
    context["question"] = "把第二条上限改为合同金额的20%"
    result = ChatAnswer.model_validate(draft(context))
    result.answer = "合同金额100,000元，20%为20,000元，作为建议稿上限。"
    assert validate_answer(result, context) == []


def test_rereview_during_model_request_is_not_saved(authorized, db):
    contract, session = fixture_contract(authorized, db)

    def rereview(context):
        contract.review_version = 2
        db.commit()
        return draft(context)

    from app.core.errors import AppError

    with pytest.raises(AppError) as error:
        answer_message(db, session, contract, "把第二条上限改为20%", ScriptedProvider([rereview]))
    assert error.value.code == "CHAT_VERSION_CHANGED"
    assert db.scalar(select(func.count()).select_from(ChatMessage)) == 0


def test_advice_can_decline_to_draft_and_cannot_use_excerpt_as_source(authorized, db):
    contract, _ = fixture_contract(authorized, db)
    context = ContractContextService().build(db, contract, "违约责任如何修改？", [])
    assert validate_answer(ChatAnswer(answer="建议协商合理赔偿上限", citations=["第二条"]), context) == []
    result = ChatAnswer.model_validate(draft(context))
    result.revision.original_clause = "乙方对任何损失承担无限责任。"
    assert validate_answer(result, context)


def test_chat_history_not_visible_to_other_user(authorized, db):
    from app.models import User

    contract, session = fixture_contract(authorized, db)
    other = User(username="other", display_name="其他用户", password_hash="unused", role="REVIEWER")
    db.add(other)
    db.commit()
    from app.core.security import current_user

    authorized.app.dependency_overrides[current_user] = lambda: other
    try:
        assert authorized.get(f"/api/v1/chat/sessions/{session.id}/messages").status_code == 404
        assert (
            authorized.post(
                f"/api/v1/chat/sessions/{session.id}/messages", json={"content": "查看合同"}
            ).status_code
            == 404
        )
    finally:
        authorized.app.dependency_overrides.pop(current_user)


def test_browser_version_and_blank_question_checked_before_generation(authorized, db, monkeypatch):
    _, session = fixture_contract(authorized, db)
    provider = ScriptedProvider([])
    monkeypatch.setattr(LLMFactory, "create", lambda *args, **kwargs: provider)
    url = f"/api/v1/chat/sessions/{session.id}/messages"
    response = authorized.post(url, json={"content": "修改条款", "review_version": 2})
    assert response.status_code == 409 and response.json()["code"] == "CHAT_VERSION_CHANGED"
    assert authorized.post(url, json={"content": "   "}).status_code == 422
    assert provider.payloads == []
