from sqlalchemy import select

from app.core.errors import AppError
from app.llm.service import LLMService
from app.models import ChatMessage
from app.schemas.domain import ChatAnswer
from app.services.context import ContractContextService


def answer_message(db, session, contract, content: str) -> ChatMessage:
    if not contract.normalized_text:
        raise AppError("REVIEW_REQUIRED", "请先完成文档解析与审核", 409)
    history = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.id.desc())
            .limit(8)
        )
    )[::-1]
    context = ContractContextService().build(db, contract, content, history)
    llm = LLMService(db, contract.id)
    result = llm.call("contract_chat", context, ChatAnswer)
    valid_numbers = {clause["clause_number"] for clause in context["clauses"]}
    result.citations = [citation for citation in result.citations if citation in valid_numbers]
    if result.revision and result.revision.original_clause not in [
        c["clause_text"] for c in context["clauses"]
    ]:
        raise AppError("LLM_EVIDENCE_INVALID", "修改建议未引用检索到的原条款，本次建议未保存")
    if llm.warnings:
        result.answer += "\n\n" + "；".join(llm.warnings)
    user_message = ChatMessage(
        session_id=session.id, role="user", content=content, review_version=contract.review_version
    )
    response = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=result.answer,
        citations=result.citations,
        revision=result.revision.model_dump() if result.revision else None,
        provider=llm.last_provider,
        model=llm.last_model,
        review_version=contract.review_version,
    )
    db.add_all([user_message, response])
    if not history:
        session.title = content[:80]
    db.commit()
    return response
