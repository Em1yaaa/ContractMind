from io import BytesIO

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.ocr import decode_image_with_orientation, recognize_with_rotation

client = TestClient(main.app)


class FakeEngine:
    def recognize(self, image):
        return {
            "text": "合同文字",
            "lines": [
                {
                    "text": "合同文字",
                    "confidence": 0.98,
                    "box": [[0, 0], [10, 0], [10, 10], [0, 10]],
                }
            ],
            "averageConfidence": 0.98,
            "language": "zh",
            "detectedRotation": 0,
        }


def image_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (20, 20), "white").save(output, format="PNG")
    return output.getvalue()


def test_ocr_response(monkeypatch):
    monkeypatch.setattr(main, "get_ocr_engine", lambda: FakeEngine())
    response = client.post(
        "/ocr", files={"file": ("a.png", image_bytes(), "image/png")}
    )
    assert response.status_code == 200
    assert response.json()["lines"][0]["confidence"] == 0.98


def test_non_image_rejected():
    response = client.post(
        "/ocr", files={"file": ("a.txt", b"x", "text/plain")}
    )
    assert response.status_code == 400


def test_empty_rejected():
    response = client.post("/ocr", files={"file": ("a.png", b"", "image/png")})
    assert response.status_code == 400


def test_engine_error_is_sanitized(monkeypatch):
    class Broken:
        def recognize(self, image):
            raise RuntimeError("secret path")

    monkeypatch.setattr(main, "get_ocr_engine", lambda: Broken())
    response = client.post(
        "/ocr", files={"file": ("a.png", image_bytes(), "image/png")}
    )
    assert response.status_code == 503
    assert "secret path" not in response.text


def test_exif_orientation_is_applied():
    output = BytesIO()
    image = Image.new("RGB", (80, 40), "white")
    exif = Image.Exif()
    exif[274] = 6
    image.save(output, format="JPEG", exif=exif)

    decoded, detected_rotation = decode_image_with_orientation(
        output.getvalue(), max_pixels=10_000
    )

    assert decoded.shape[:2] == (80, 40)
    assert detected_rotation == 90


def test_rotated_ninety_degrees_selects_readable_candidate(monkeypatch):
    class RotationEngine:
        def recognize(self, image):
            readable = image.shape[0] > image.shape[1]
            text = "可读合同正文" if readable else "乱码"
            confidence = 0.96 if readable else 0.39
            return {
                "text": text,
                "lines": [{"text": text, "confidence": confidence, "box": []}],
                "averageConfidence": confidence,
                "language": "zh",
                "detectedRotation": 0,
            }

    monkeypatch.setattr(main, "get_ocr_engine", lambda: RotationEngine())
    output = BytesIO()
    Image.new("RGB", (80, 40), "white").save(output, format="PNG")
    response = client.post(
        "/ocr", files={"file": ("rotated.png", output.getvalue(), "image/png")}
    )
    assert response.status_code == 200
    assert response.json()["text"] == "可读合同正文"
    assert response.json()["detectedRotation"] == 90


def test_low_confidence_warning_does_not_log_ocr_text(caplog):
    secret_text = "不得写入日志的合同全文"

    class LowConfidenceEngine:
        def recognize(self, image):
            return {
                "text": secret_text,
                "lines": [{"text": secret_text, "confidence": 0.2, "box": []}],
                "averageConfidence": 0.2,
                "language": "zh",
                "detectedRotation": 0,
            }

    recognize_with_rotation(LowConfidenceEngine(), np.zeros((20, 20, 3)))

    assert "OCR result confidence is low" in caplog.text
    assert secret_text not in caplog.text
