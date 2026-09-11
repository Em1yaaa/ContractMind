import logging
import re
from dataclasses import asdict

from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.llm.service import LLMService
from app.models import (
    Contract,
    ContractClause,
    ContractElement,
    ContractPage,
    ReviewTask,
    RiskFinding,
    RiskRule,
    StandardClause,
    VisualFinding,
)
from app.models.entities import utcnow
from app.ocr.postprocess import OCRPostProcessor
from app.ocr.service import get_ocr_service
from app.parsers.service import DocumentParser
from app.report.service import ReportService
from app.repositories.contracts import contract_result
from app.risk_engine.engine import HybridRiskEngine
from app.risk_engine.scoring import RiskScoreService
from app.schemas.domain import Classification, ElementResult, ReviewSummary
from app.services.elements import FIELD_DEFINITIONS
from app.services.standards import StandardClauseMatcher
from app.services.tasks import create_review_task
from app.services.text import ClauseSplitter, TextChunker, locate_evidence
from app.vision.service import VisualInspectionService

logger = logging.getLogger("scr")


class ReviewPipeline:
    def run(self, contract_id: int, task_id: int | None = None) -> None:
        with SessionLocal() as db:
            contract = db.get(Contract, contract_id)
            if contract is None:
                return
            task = db.get(ReviewTask, task_id) if task_id else create_review_task(db, contract)
            if task is None:
                return
            claim = db.execute(
                update(ReviewTask)
                .where(ReviewTask.id == task.id, ReviewTask.status == "PENDING")
                .values(status="RUNNING", started_at=utcnow())
            )
            db.commit()
            if claim.rowcount != 1:
                return
            db.refresh(task)
            version = task.review_version
            llm = LLMService(db, contract_id, task.id)
            warnings: list[str] = []

            def stage(name: str, progress: int, description: str) -> None:
                task.stage, task.progress, task.stage_description = name, progress, description
                contract.warnings = list(dict.fromkeys(warnings + llm.warnings))
                db.commit()
                logger.info(
                    "review_stage",
                    extra={
                        "contract_id": contract_id,
                        "task_id": task.id,
                        "stage": name,
                        "provider": task.provider,
                        "model": task.model,
                    },
                )

            try:
                config = get_settings()
                stage("PARSE", 5, "读取文档并保留段落、表格与页面位置")
                parsed = DocumentParser().parse(
                    config.storage_root / "contracts" / contract.stored_filename,
                    contract.file_type,
                    contract_id,
                    version,
                )
                pages = [
                    ContractPage(contract_id=contract_id, review_version=version, **asdict(page))
                    for page in parsed
                ]
                db.add_all(pages)
                db.commit()
                stage("OCR", 15, "识别扫描页面；电子文本直接保留")
                for page in pages:
                    if page.extraction_method != "NEEDS_OCR":
                        continue
                    try:
                        result = get_ocr_service().recognize(
                            config.storage_root / page.image_path, page.page_number
                        )
                        page.blocks = [block.model_dump() for block in result.blocks]
                        page.raw_ocr_text = "\n".join(block.text for block in result.blocks)
                        page.normalized_text = OCRPostProcessor().normalize(page.raw_ocr_text)
                        page.extraction_method = "OCR_" + result.provider.upper()
                        page.warning = result.warning
                        if result.warning:
                            warnings.append(f"第{page.page_number}页：{result.warning}")
                        if not page.normalized_text.strip():
                            page.warning = "OCR 未识别出文本，请核对图片质量"
                            warnings.append(f"第{page.page_number}页：{page.warning}")
                    except AppError as exc:
                        page.extraction_method, page.warning = "OCR_FAILED", exc.message
                        warnings.append(f"第{page.page_number}页 OCR 失败：{exc.message}")
                    db.commit()
                contract.normalized_text = "\n".join(page.normalized_text for page in pages)
                contract.status = "PARSED"
                db.commit()
                stage("VISUAL_ANALYSIS", 28, "定位印章候选与签名区域，保留不确定结果")
                visual_results, visual_warnings = VisualInspectionService().inspect(
                    pages, contract_id, version, llm
                )
                visuals = [
                    VisualFinding(contract_id=contract_id, review_version=version, **result.model_dump())
                    for result in visual_results
                ]
                db.add_all(visuals)
                warnings.extend(visual_warnings)
                db.commit()
                if not contract.normalized_text.strip():
                    raise AppError(
                        "OCR_FAILED", "未获得可审核文字；页面与视觉结果已保留，请检查 OCR 配置或更清晰原件"
                    )
                contract.status = "ANALYZING"
                stage("CLASSIFICATION", 36, "识别合同类型并记录原文依据")
                try:
                    classification = llm.call(
                        "contract_classification", {"text": contract.normalized_text[:4500]}, Classification
                    )
                    if classification.evidence and re.sub(r"\s+", "", classification.evidence) not in re.sub(
                        r"\s+", "", contract.normalized_text
                    ):
                        raise AppError("LLM_EVIDENCE_INVALID", "合同分类证据不在原文中")
                    if classification.contract_type != "OTHER" and (
                        not classification.evidence or classification.confidence < 0.5
                    ):
                        classification.contract_type = "OTHER"
                    contract.contract_type, contract.classification = (
                        classification.contract_type,
                        classification.model_dump(),
                    )
                except AppError as exc:
                    warnings.append(f"合同分类未完成 ({exc.code})；类型保留 OTHER")
                    contract.contract_type, contract.classification = (
                        "OTHER",
                        {"reason": exc.message, "confidence": 0, "evidence": ""},
                    )
                db.commit()
                stage("ELEMENT_EXTRACTION", 43, "分块提取主体、金额、日期与履行要素")
                elements = self._elements(contract.normalized_text, pages, llm, warnings)
                db.add_all(
                    [
                        ContractElement(contract_id=contract_id, review_version=version, **element)
                        for element in elements
                    ]
                )
                db.commit()
                stage("CLAUSE_SPLITTING", 52, "按条款编号切分并建立证据位置索引")
                clauses = [
                    ContractClause(contract_id=contract_id, review_version=version, **asdict(item))
                    for item in ClauseSplitter().split(pages)
                ]
                db.add_all(clauses)
                db.commit()
                stage("RISK_ANALYSIS", 60, "企业规则预筛、条款模型审核与风险去重")
                rules = list(db.scalars(select(RiskRule).where(RiskRule.enabled.is_(True))))
                risks, risk_warnings, provenance = HybridRiskEngine().analyze(
                    clauses, pages, rules, contract.contract_type, llm
                )
                stored_risks = []
                for risk in risks:
                    call_id, provider, model = provenance.get(
                        (risk.risk_type, risk.clause_number), (None, "rule", "enterprise-rules-v1")
                    )
                    stored_risks.append(
                        RiskFinding(
                            contract_id=contract_id,
                            review_version=version,
                            provider=provider,
                            model=model,
                            llm_call_id=call_id,
                            **risk.model_dump(),
                        )
                    )
                db.add_all(stored_risks)
                warnings.extend(risk_warnings)
                db.commit()
                stage("CLAUSE_COMPARISON", 74, "检索企业标准候选并比较实质差异")
                standards = list(db.scalars(select(StandardClause).where(StandardClause.enabled.is_(True))))
                comparisons, missing, standard_warnings = StandardClauseMatcher().compare(
                    standards, clauses, contract.contract_type, contract_id, version, llm
                )
                db.add_all(comparisons)
                db.commit()
                stage("MISSING_CLAUSE", 84, "记录未检索到的必备条款并计算风险评分")
                db.add_all(missing)
                warnings.extend(standard_warnings)
                score = RiskScoreService().calculate(stored_risks, missing, visuals)
                contract.risk_score, contract.score_breakdown = (
                    score["score"],
                    {"grade": score["grade"], **score["score_breakdown"]},
                )
                db.commit()
                stage("SUMMARY", 90, "基于结构化结果生成综合审核意见")
                try:
                    summary = llm.call(
                        "review_summary",
                        {
                            "contract_type": contract.contract_type,
                            "score": score["score"],
                            "elements": elements,
                            "risks": [
                                {"risk_name": r.risk_name, "risk_level": r.risk_level, "reason": r.reason}
                                for r in stored_risks
                            ],
                            "missing": [{"name": m.name, "risk_level": m.risk_level} for m in missing],
                            "visual": [
                                {"finding_type": v.finding_type, "status": v.status, "reason": v.reason}
                                for v in visuals
                            ],
                            "deviations": [
                                {"name": c.standard_name, "status": c.status}
                                for c in comparisons
                                if c.status != "MATCH"
                            ],
                        },
                        ReviewSummary,
                    )
                    contract.summary = summary.model_dump()
                except AppError as exc:
                    warnings.append(f"AI 总结生成失败 ({exc.code})；请人工复核已保存结果")
                    contract.summary = {
                        "overall_assessment": "AI 总结不可用，保留已完成的证据、规则和评分结果。",
                        "top_issues": [],
                        "priority_actions": [],
                        "signing_recommendation": "需人工复核",
                    }
                contract.reviewed_at = utcnow()
                stage("REPORT", 96, "生成 HTML 与中文 PDF 审核报告")
                output = ReportService().save(contract_result(db, contract))
                if not output["pdf"]:
                    warnings.append("PDF 生成失败，HTML 报告仍可导出")
                contract.status, task.status, task.progress = "COMPLETED", "SUCCESS", 100
                task.finished_at, task.stage_description = utcnow(), "审核完成，请结合证据进行人工复核"
                contract.warnings = list(dict.fromkeys(warnings + llm.warnings))
                task.result_snapshot = {
                    "classification": contract.classification,
                    "contract_type": contract.contract_type,
                    "risk_score": contract.risk_score,
                    "score_breakdown": contract.score_breakdown,
                    "summary": contract.summary,
                    "warnings": contract.warnings,
                    "status": contract.status,
                    "reviewed_at": contract.reviewed_at.isoformat(),
                }
                db.commit()
            except Exception as exc:
                db.rollback()
                contract = db.get(Contract, contract_id)
                task = db.get(ReviewTask, task.id)
                if contract and task:
                    code = exc.code if isinstance(exc, AppError) else "REVIEW_FAILED"
                    message = (
                        exc.message
                        if isinstance(exc, AppError)
                        else f"审核发生错误 ({type(exc).__name__})，已完成阶段仍然保留"
                    )
                    contract.status, task.status = "FAILED", "FAILED"
                    contract.warnings = list(dict.fromkeys(warnings + llm.warnings))
                    task.error_code, task.error_message, task.finished_at = code, message, utcnow()
                    db.commit()
                    logger.error(
                        "review_failed",
                        extra={
                            "contract_id": contract_id,
                            "task_id": task.id,
                            "stage": task.stage,
                            "error_code": code,
                        },
                    )

    @staticmethod
    def _elements(text: str, pages: list, llm: LLMService, warnings: list[str]) -> list[dict]:
        settings = get_settings()
        found = {}

        def compact(value: str) -> str:
            return re.sub(r"\s+", "", value)

        for chunk in TextChunker(settings.llm_chunk_size, settings.llm_chunk_overlap).split(text):
            try:
                result = llm.call(
                    "element_extraction",
                    {"text": chunk, "field_definitions": FIELD_DEFINITIONS},
                    ElementResult,
                )
                for element in result.elements:
                    if element.key not in FIELD_DEFINITIONS or element.value is None:
                        continue
                    if (
                        not element.source_text
                        or compact(element.source_text) not in compact(chunk)
                        or compact(element.value) not in compact(element.source_text)
                    ):
                        warnings.append(f"丢弃无原文依据的要素：{FIELD_DEFINITIONS[element.key]}")
                        continue
                    element.label = FIELD_DEFINITIONS[element.key]
                    element.page_number, element.bbox = locate_evidence(element.source_text, pages)
                    if element.key not in found or found[element.key].confidence < element.confidence:
                        found[element.key] = element
            except AppError as exc:
                warnings.append(f"部分要素提取失败 ({exc.code})，未猜测缺失值")
        return [
            found[key].model_dump()
            if key in found
            else {
                "key": key,
                "label": label,
                "value": None,
                "normalized_value": None,
                "confidence": 0,
                "source_text": "",
                "page_number": None,
                "bbox": None,
            }
            for key, label in FIELD_DEFINITIONS.items()
        ]
