from pathlib import Path

import cv2
import numpy as np

from app.schemas.domain import VisualResult


def read_image(path: Path):
    # imread on Windows can fail for Unicode paths.
    image = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Unreadable image")
    return image


class SealCandidateDetector:
    def detect(self, image, page_number: int) -> list[VisualResult]:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (0, 90, 70), (12, 255, 255)) | cv2.inRange(
            hsv, (165, 90, 70), (180, 255, 255)
        )
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        height, width = image.shape[:2]
        findings = []
        for contour in contours:
            area = cv2.contourArea(contour)
            x, y, w, h = cv2.boundingRect(contour)
            if (
                not 0.0008 * width * height <= area <= 0.12 * width * height
                or min(w, h) < 25
                or not 0.45 < w / h < 2.2
            ):
                continue
            perimeter = cv2.arcLength(contour, True)
            circularity = min(1.0, 4 * np.pi * area / max(perimeter**2, 1))
            confidence = min(0.85, 0.45 + 0.3 * circularity)
            findings.append(
                VisualResult(
                    page_number=page_number,
                    finding_type="SEAL",
                    bbox=[x, y, x + w, y + h],
                    confidence=round(confidence, 3),
                    status="DETECTED",
                    source="CV",
                    reason="HSV 红色区域与轮廓形状满足印章候选条件；不能据此判断真伪或法律效力。"
                    + ("候选位于页面上部，请核对是否为标识或水印。" if y < height * 0.4 else ""),
                )
            )
        return findings


class SignatureCandidateDetector:
    def detect(self, image, blocks: list[dict], page_number: int) -> list[VisualResult]:
        height, width = image.shape[:2]
        anchors = [
            block
            for block in blocks
            if block.get("bbox")
            and any(word in block["text"] for word in ("签字", "签名", "授权代表", "法定代表人"))
        ]
        findings = []
        for block in anchors[-4:]:
            x1, y1, x2, y2 = (int(v) for v in block["bbox"])
            line_height = max(20, y2 - y1)
            if y1 < height * 0.45:
                continue
            # Use the space after the signature label; if insufficient, retain uncertainty.
            left, top = min(width - 1, x2 + 6), max(0, y1 - line_height // 2)
            right, bottom = min(width, left + int(width * 0.24)), min(height, y2 + line_height * 2)
            if right - left < 30 or bottom <= top:
                continue
            roi = image[top:bottom, left:right]
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            dark = cv2.inRange(gray, 0, 145)
            # Remove horizontal underlines so an empty signature line is not a signature.
            lines = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((1, max(20, roi.shape[1] // 3)), np.uint8))
            ink = cv2.subtract(dark, lines)
            ratio = float(np.count_nonzero(ink)) / max(1, ink.size)
            empty = ratio < 0.002 and block.get("confidence", 0) >= 0.65
            party = "甲方" if "甲方" in block["text"] else "乙方" if "乙方" in block["text"] else None
            findings.append(
                VisualResult(
                    page_number=page_number,
                    finding_type="SIGNATURE",
                    bbox=[left, top, right, bottom],
                    confidence=0.7 if empty else min(0.6, 0.3 + ratio * 2),
                    status="MISSING" if empty else "UNCERTAIN",
                    source="CV",
                    related_party=party,
                    reason="签字标签右侧候选区域明显空白，需核实签字是否位于其他位置。"
                    if empty
                    else "签署标签附近检测到墨迹，规则方法无法区分手写签名与印刷文本，需人工复核。",
                )
            )
        if not findings and any(any(word in b["text"] for word in ("签字", "签名", "盖章")) for b in blocks):
            findings.append(
                VisualResult(
                    page_number=page_number,
                    finding_type="SIGNATURE",
                    confidence=0.2,
                    status="UNCERTAIN",
                    source="CV",
                    reason="存在签署相关文字，但未可靠定位可检查的签名区域。",
                )
            )
        return findings
