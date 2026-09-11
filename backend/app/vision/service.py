import uuid

import cv2

from app.core.config import get_settings
from app.core.errors import AppError
from app.llm.service import LLMService
from app.schemas.domain import VisualResult
from app.vision.detectors import SealCandidateDetector, SignatureCandidateDetector, read_image
from app.vision.providers import LLMVisionProvider


class VisualInspectionService:
    def inspect(
        self, pages: list, contract_id: int, version: int, llm: LLMService
    ) -> tuple[list[VisualResult], list[str]]:
        config = get_settings()
        findings, warnings = [], []
        folder = config.storage_root / "crops" / str(contract_id) / str(version)
        folder.mkdir(parents=True, exist_ok=True)
        for page in pages:
            if not page.image_path:
                continue
            try:
                image = read_image(config.storage_root / page.image_path)
                candidates = SealCandidateDetector().detect(
                    image, page.page_number
                ) + SignatureCandidateDetector().detect(image, page.blocks, page.page_number)
                for candidate in candidates:
                    if candidate.bbox:
                        x1, y1, x2, y2 = (int(v) for v in candidate.bbox)
                        crop = image[y1:y2, x1:x2]
                        path = folder / f"{uuid.uuid4().hex}.png"
                        success, encoded = cv2.imencode(".png", crop)
                        if success:
                            encoded.tofile(str(path))
                            candidate.evidence_image = path.relative_to(config.storage_root).as_posix()
                            if config.vision_provider != "none":
                                try:
                                    result = LLMVisionProvider(llm).confirm(path, candidate.finding_type)
                                    candidate.status, candidate.confidence = result.status, result.confidence
                                    candidate.reason += " 视觉模型辅助意见：" + result.reason
                                    candidate.source = "HYBRID"
                                except AppError as exc:
                                    warnings.append(f"视觉模型不可用 ({exc.code})，保留 CV 候选")
                    findings.append(candidate)
            except Exception as exc:
                warnings.append(f"第{page.page_number}页视觉检查失败 ({type(exc).__name__})，文本审核继续")
        if not any(page.image_path for page in pages):
            warnings.append(
                "DOCX 当前采用文本/表格解析，未进行印章或签名图像检查；请上传扫描 PDF 或图片进行视觉审核。"
            )
        elif not findings:
            warnings.append("未检索到可靠的印章/签名候选；不代表合同缺少签章，请人工检查原件。")
        return findings, list(dict.fromkeys(warnings))

    @staticmethod
    def status() -> dict:
        config = get_settings()
        return {
            "status": "DISABLED" if config.vision_provider == "none" else "READY",
            "provider": config.vision_provider,
            "cv": "READY",
            "detail": "CV 候选检测可用；视觉模型可选，结果不鉴定真伪",
        }
