from typing import Annotated, Literal

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import current_user, require_admin, require_roles
from app.core.workflow import ROLE_ADMIN, ROLE_APPROVER, ROLE_BUSINESS, ROLE_REVIEWER
from app.llm.factory import LLMFactory
from app.models import User

DB = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]
AdminUser = Annotated[User, Depends(require_admin)]
BusinessUser = Annotated[User, Depends(require_roles(ROLE_BUSINESS, ROLE_ADMIN))]
ReviewerUser = Annotated[User, Depends(require_roles(ROLE_REVIEWER, ROLE_ADMIN))]
ApproverUser = Annotated[User, Depends(require_roles(ROLE_APPROVER, ROLE_ADMIN))]
StaffUser = Annotated[User, Depends(require_roles(ROLE_REVIEWER, ROLE_APPROVER, ROLE_ADMIN))]


def selected_model_settings(
    user: CurrentUser,
    provider: Annotated[Literal["qwen", "local", "mock"] | None, Header(alias="X-LLM-Provider")] = None,
) -> Settings:
    config = LLMFactory.configuration(provider) if provider else get_settings()
    if provider and provider != "mock" and not LLMFactory.create(config).configured():
        raise AppError("LLM_NOT_CONFIGURED", "所选模型尚未配置，请联系管理员配置后端环境", 400)
    return config


ModelSettings = Annotated[Settings, Depends(selected_model_settings)]
