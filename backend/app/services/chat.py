from sqlalchemy import select

from app.core.errors import AppError
from app.llm.base import BaseLLMProvider
from app.llm.service import LLMService
from app.models import ChatMessage
from app.schemas.domain import ChatAnswer
from app.services.chat_grounding import repair_payload, validate_answer
from app.services.context import ContractContextService


def answer_message(
    db, session, contract, content: str, provider: BaseLLMProvider | None = None
) -> ChatMessage:
    if not contract.normalized_text:
        raise AppError("REVIEW_REQUIRED", "请先完成文档解析与审核", 409)
    review_version = contract.review_version
    history = list(
        db.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.session_id == session.id, ChatMessage.review_version == contract.review_version
            )
            .order_by(ChatMessage.id.desc())
            .limit(24)
        )
    )[::-1]
    context = ContractContextService().build(db, contract, content, history)
    llm = LLMService(db, contract.id, provider=provider)
    if context["clarification"]:
        result = ChatAnswer(answer=context["clarification"])
    else:
        result = llm.call("contract_chat", context, ChatAnswer)
        issues = validate_answer(result, context)
        if issues:
            result = llm.call("contract_chat", repair_payload(context, result, issues), ChatAnswer)
            if validate_answer(result, context):
                raise AppError(
                    "LLM_EVIDENCE_INVALID",
                    "回答未通过原文或修改指令校验，未保存不可靠建议。请明确条款和修改要求后重试。",
                    422,
                )
    if llm.warnings:
        result.answer += "\n\n" + "；".join(llm.warnings)
    db.refresh(contract)
    if contract.review_version != review_version:
        raise AppError("CHAT_VERSION_CHANGED", "合同已重新审核，请重新发送问题以使用最新版本。", 409)
    user_message = ChatMessage(
        session_id=session.id, role="user", content=content, review_version=contract.review_version
    )
    response = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=result.answer,
        citations=result.citations,
        revision=result.revision.model_dump() if result.revision else None,
        provider=llm.last_provider if not context["clarification"] else None,
        model=llm.last_model if not context["clarification"] else None,
        review_version=contract.review_version,
    )
    db.add_all([user_message, response])
    if not history:
        session.title = content[:80]
    db.commit()
    return response
