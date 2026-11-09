from fastapi import APIRouter
from sqlalchemy import select

from app.api.dependencies import DB, CurrentUser, ModelSettings
from app.core.errors import AppError
from app.llm.factory import LLMFactory
from app.models import ChatMessage, ChatSession
from app.repositories.contracts import get_contract, serialize
from app.schemas.domain import MessageInput
from app.services.chat import answer_message

router = APIRouter(tags=["AI 合同助手"])


@router.post("/contracts/{contract_id}/chat/sessions", status_code=201)
def new_session(contract_id: int, db: DB, user: CurrentUser):
    get_contract(db, contract_id, user)
    session = ChatSession(contract_id=contract_id, user_id=user.id)
    db.add(session)
    db.commit()
    return serialize(session)


@router.get("/contracts/{contract_id}/chat/sessions")
def sessions(contract_id: int, db: DB, user: CurrentUser):
    get_contract(db, contract_id, user)
    return [
        serialize(session)
        for session in db.scalars(
            select(ChatSession)
            .where(ChatSession.contract_id == contract_id, ChatSession.user_id == user.id)
            .order_by(ChatSession.id.desc())
        )
    ]


def accessible_session(db, session_id, user):
    session = db.get(ChatSession, session_id)
    if not session or session.user_id != user.id:
        raise AppError("NOT_FOUND", "会话不存在", 404)
    contract = get_contract(db, session.contract_id, user)
    return session, contract


@router.get("/chat/sessions/{session_id}/messages")
def messages(session_id: int, db: DB, user: CurrentUser):
    accessible_session(db, session_id, user)
    return [
        serialize(message)
        for message in db.scalars(
            select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.id)
        )
    ]


@router.post("/chat/sessions/{session_id}/messages", status_code=201)
def message(session_id: int, body: MessageInput, db: DB, user: CurrentUser, config: ModelSettings):
    session, contract = accessible_session(db, session_id, user)
    if body.review_version is not None and body.review_version != contract.review_version:
        raise AppError("CHAT_VERSION_CHANGED", "请切换到合同最新审核版本，再继续对话或修改条款。", 409)
    return serialize(answer_message(db, session, contract, body.content.strip(), LLMFactory.create(config)))
