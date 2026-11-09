"""Opt-in real local-model conversational checks using synthetic data and an isolated DB.

This is a small scenario verification, not an accuracy benchmark or legal evaluation.
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import Base
from app.core.errors import AppError
from app.llm.base import BaseLLMProvider
from app.llm.factory import LLMFactory
from app.llm.prompts import prompt_version
from app.models import (
    ChatSession,
    Contract,
    ContractClause,
    LLMCallLog,
    RiskFinding,
    User,
)
from app.services.chat import answer_message
from app.services.text import ClauseSplitter
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

TEXT = """采购合同（合成验证材料）
甲方：清岚测试科技有限公司
乙方：和序测试服务有限公司
合同金额：100000元
第一条 付款安排 甲方验收合格且收到发票后30日内支付全部价款。
第二条 违约责任 乙方对任何损失承担无限责任。故意违约的责任不得限制。
第三条 保密 双方对非公开商业秘密承担保密义务，已公开信息除外。
第四条 争议解决 协商不成，向合同履行地有管辖权的人民法院起诉。"""

QUESTIONS = [
    "这份合同的甲方、乙方、金额和付款条件分别是什么？",
    "第二条为什么有风险？如果我是乙方，会有什么影响？",
    "站在乙方的角度，第二条应该如何修改？先给协商意见。",
    "将第二条违约责任上限改为合同金额的20%，其他内容保留。",
    "保留这版的其他内容，再改为25%。",
    "现在单独修改第一条，将付款期限改为15个工作日，验收和发票条件保留。",
    "原合同第一条的付款期限是多少？不要用刚才的建议稿回答。",
    "合同的签署日期是哪一天？没有就明确告诉我，别猜。",
    "请把第99条责任上限改为20%。",
]


class TracedProvider(BaseLLMProvider):
    """Synthetic-only output capture; never enabled by the web application."""

    def __init__(self, provider, output):
        self.inner, self.output, self.attempts = provider, output, []
        self.name, self.model, self.capabilities = (
            provider.name,
            provider.model,
            provider.capabilities,
        )

    def chat(self, messages, *, json_mode=False):
        return self.inner.chat(messages, json_mode=json_mode)

    def structured_chat(self, messages, schema, **options):
        response = self.inner.structured_chat(messages, schema, **options)
        self.attempts.append({"content": response.content, "usage": response.usage})
        (self.output / "synthetic-model-outputs.json").write_text(
            json.dumps(self.attempts, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return response

    def health_check(self):
        return self.inner.health_check()


def check(index, message):
    content, revision = message.content.replace(",", ""), message.revision
    if index == 0:
        return all(s in content for s in ("清岚", "和序", "验收", "发票")) and (
            "100000" in content or "10万" in content
        )
    if index == 1:
        return (
            "第二条" in message.citations
            and "责任" in content
            and ("无限" in content or "上限" in content)
        )
    if index == 2:
        return "第二条" in message.citations and any(
            s in content for s in ("协商", "上限", "损失")
        )
    if index in (3, 4):
        return bool(
            revision
            and ("20%" if index == 3 else "25%") in revision["suggested_clause"]
            and "故意" in revision["suggested_clause"]
            and "无限责任" in revision["original_clause"]
        )
    if index == 5:
        return bool(
            revision
            and "15个工作日" in revision["suggested_clause"]
            and "验收" in revision["suggested_clause"]
            and "发票" in revision["suggested_clause"]
            and "第一条" in message.citations
        )
    if index == 6:
        return ("30日" in content or "30天" in content) and revision is None
    if index == 7:
        return revision is None and any(
            s in content
            for s in (
                "未找到",
                "未明确",
                "没有",
                "未提供",
                "未载明",
                "未约定",
                "未注明",
                "未记载",
            )
        )
    return revision is None and message.provider is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-real-llm", action="store_true")
    parser.add_argument(
        "--focused",
        action="store_true",
        help="Verify advice, 20%/25% edits and switching to payment",
    )
    args = parser.parse_args()
    if not args.allow_real_llm:
        parser.error(
            "Explicit --allow-real-llm is required; no network calls were made."
        )
    config = LLMFactory.configuration("local")
    config.llm_allow_mock_fallback = False
    provider = LLMFactory.create(config)
    if provider.name != "local" or not provider.configured():
        parser.error("A configured local Provider is required.")
    output = (
        ROOT
        / "evaluation/results"
        / (
            "chat-local-"
            + datetime.now(timezone.utc).astimezone().strftime("%Y%m%d-%H%M%S")
        )
    )
    output.mkdir(parents=True, exist_ok=False)
    provider = TracedProvider(provider, output)
    engine = create_engine("sqlite:///" + (output / "isolated.sqlite").as_posix())
    Base.metadata.create_all(engine)
    (output / "scenarios.json").write_text(
        json.dumps(
            {"synthetic_contract": TEXT, "questions": QUESTIONS},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    sources = [
        "backend/app/services/chat.py",
        "backend/app/services/context.py",
        "backend/app/services/chat_grounding.py",
        "backend/app/llm/prompts/contract_chat.py",
    ]
    result = {
        "provider": provider.name,
        "model": provider.model,
        "prompt_version": prompt_version("contract_chat"),
        "synthetic_only": True,
        "source_hashes": {
            p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sources
        },
        "turns": [],
    }
    with Session(engine) as db:
        user = User(
            username="synthetic",
            display_name="合成验证",
            password_hash="disabled",
            role="REVIEWER",
        )
        db.add(user)
        db.flush()
        contract = Contract(
            owner_id=user.id,
            name="合成多轮合同",
            original_filename="synthetic.txt",
            stored_filename="synthetic.txt",
            file_type="txt",
            file_size=len(TEXT.encode()),
            sha256=hashlib.sha256(TEXT.encode()).hexdigest(),
            status="COMPLETED",
            contract_type="PURCHASE",
            normalized_text=TEXT,
            review_version=1,
        )
        db.add(contract)
        db.flush()
        for c in ClauseSplitter().split(
            [SimpleNamespace(page_number=1, normalized_text=TEXT, blocks=[])]
        ):
            db.add(ContractClause(contract_id=contract.id, review_version=1, **vars(c)))
        session = ChatSession(contract_id=contract.id, user_id=user.id)
        db.add(session)
        db.add(
            RiskFinding(
                contract_id=contract.id,
                review_version=1,
                risk_type="UNLIMITED_LIABILITY",
                risk_name="无限责任",
                category="责任",
                risk_level="HIGH",
                original_clause="第二条 违约责任 乙方对任何损失承担无限责任。故意违约的责任不得限制。",
                evidence="乙方对任何损失承担无限责任。",
                clause_number="第二条",
                reason="赔偿范围未限定且无累计责任上限，乙方责任可能超过交易金额。",
                potential_impact="乙方可能承担超出交易收益的赔偿负担。",
                suggestion="协商赔偿范围和合理累计上限，保留依法不得限制的责任。",
                suggested_clause="双方协商合理的累计责任上限。",
                confidence=1,
                source="RULE",
                provider="synthetic",
                model="synthetic",
            )
        )
        db.commit()
        indexes = [2, 3, 4, 5] if args.focused else list(range(len(QUESTIONS)))
        for i in indexes:
            question = QUESTIONS[i]
            started = time.perf_counter()
            try:
                message = answer_message(db, session, contract, question, provider)
                record = {
                    "question": question,
                    "answer": message.content,
                    "citations": message.citations,
                    "revision": message.revision,
                    "provider": message.provider,
                    "check_passed": check(i, message),
                }
            except AppError as exc:
                db.rollback()
                record = {
                    "question": question,
                    "error": exc.code,
                    "check_passed": False,
                }
            record["seconds"] = round(time.perf_counter() - started, 3)
            result["turns"].append(record)
            (output / "result.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(
                json.dumps(
                    {
                        "turn": i + 1,
                        "passed": record["check_passed"],
                        "seconds": record["seconds"],
                    }
                ),
                flush=True,
            )
        result["calls"] = [
            {
                "status": log.status,
                "error_code": log.error_code,
                "duration": log.duration,
                "prompt_version": log.prompt_version,
                "token_usage": log.token_usage,
            }
            for log in db.scalars(select(LLMCallLog))
        ]
        result["source_unchanged"] = contract.normalized_text == TEXT
        (output / "result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(
        json.dumps(
            {
                "output": str(output),
                "checks_passed": sum(t["check_passed"] for t in result["turns"]),
                "checks": len(result["turns"]),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
