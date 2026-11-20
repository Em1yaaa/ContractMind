import hashlib

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hasher
from app.llm.prompts import GUARD, PROMPTS, prompt_version
from app.models import ContractType, PromptVersion, RiskRule, RiskSuggestion, StandardClause, User
from app.risk_engine.taxonomy import RISK_TYPE_ALIASES
from app.scripts.seed_data import RULE_DATA, STANDARD_DATA, TYPES
from app.scripts.suggestion_seed_data import SUGGESTION_DATA


def seed() -> dict:
    settings = get_settings()
    with SessionLocal() as db:
        if settings.demo_admin_username and settings.demo_admin_password:
            if not db.scalar(select(User.id).where(User.username == settings.demo_admin_username)):
                if len(settings.demo_admin_password) < 8:
                    raise ValueError("DEMO_ADMIN_PASSWORD must contain at least 8 characters")
                db.add(
                    User(
                        username=settings.demo_admin_username,
                        password_hash=hasher.hash(settings.demo_admin_password),
                        display_name="法务管理员",
                        role="ADMIN",
                    )
                )
        for code, name in TYPES.items():
            if not db.scalar(select(ContractType.id).where(ContractType.code == code)):
                db.add(ContractType(code=code, name=name))
        for code, name, category, level, keywords, pattern, suggestion in RULE_DATA:
            compatible_codes = [
                legacy for legacy, canonical in RISK_TYPE_ALIASES.items() if canonical == code
            ] + [code]
            if not db.scalar(select(RiskRule.id).where(RiskRule.code.in_(compatible_codes))):
                db.add(
                    RiskRule(
                        code=code,
                        name=name,
                        category=category,
                        default_level=level,
                        keywords=keywords,
                        regex_pattern=pattern,
                        suggestion_template=suggestion,
                        description=f"企业演示审核政策：{name}。命中需结合交易背景人工复核。",
                        condition_description="关键词/受限正则匹配；缺失、金额、日期由确定性检查处理；阈值不是法律规定。",
                        applicable_contract_types=[],
                    )
                )
        for code, name, category, keywords, kind, required, level, content in STANDARD_DATA:
            if not db.scalar(select(StandardClause.id).where(StandardClause.code == code)):
                db.add(
                    StandardClause(
                        code=code,
                        name=name,
                        clause_category=category,
                        keywords=keywords,
                        contract_type=kind,
                        required=required,
                        risk_level_if_missing=level,
                        standard_text=content,
                        description="合成企业标准模板，正式使用前请由法务定制。",
                    )
                )
        for item in SUGGESTION_DATA:
            if db.scalar(select(RiskSuggestion.id).where(RiskSuggestion.name == item["name"])):
                continue
            standard = (
                db.scalar(
                    select(StandardClause).where(StandardClause.code == item["standard_code"])
                )
                if item.get("standard_code")
                else None
            )
            db.add(
                RiskSuggestion(
                    risk_type=item["risk_type"],
                    applicable_contract_types=item.get("applicable_contract_types", []),
                    party_role=item.get("party_role", "ANY"),
                    condition_text=item.get("condition_text", ""),
                    name=item["name"],
                    description=item.get("description", ""),
                    recommended_action=item.get("recommended_action", "REPLACE"),
                    template_text=item["template_text"],
                    alternatives=item.get("alternatives", []),
                    is_mandatory=item.get("is_mandatory", False),
                    standard_clause_id=standard.id if standard else None,
                    priority=item.get("priority", 50),
                    enabled=True,
                )
            )
        for name, content in PROMPTS.items():
            if not db.scalar(
                select(PromptVersion.id).where(
                    PromptVersion.prompt_name == name, PromptVersion.prompt_version == prompt_version(name)
                )
            ):
                full = GUARD + "\n" + content
                db.add(
                    PromptVersion(
                        prompt_name=name,
                        prompt_version=prompt_version(name),
                        content=full,
                        content_hash=hashlib.sha256(full.encode()).hexdigest(),
                    )
                )
        db.commit()
    return {"rules": len(RULE_DATA), "standard_clauses": len(STANDARD_DATA), "types": len(TYPES)}


if __name__ == "__main__":
    print(seed())
