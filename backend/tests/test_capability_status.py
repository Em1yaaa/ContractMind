from types import SimpleNamespace

from app.ocr.service import OCRService
from app.vision.service import VisualInspectionService


def test_rapidocr_primary_is_ready_without_fallback(monkeypatch):
    monkeypatch.setattr(
        "app.ocr.service.get_settings",
        lambda: SimpleNamespace(ocr_provider="rapid", ocr_fallback_provider="none"),
    )
    service = OCRService()
    monkeypatch.setattr(service.providers["rapid"], "installed", lambda: True)

    status = service.status()

    assert status["status"] == "READY"
    assert status["configured"] == "rapid"
    assert status["active"] == "rapid"
    assert status["fallback"] is False


def test_opencv_ready_with_vlm_disabled_keeps_vision_ready(monkeypatch):
    monkeypatch.setattr(
        "app.vision.service.get_settings",
        lambda: SimpleNamespace(vision_provider="none", llm_supports_vision=False),
    )
    monkeypatch.setattr(VisualInspectionService, "_opencv_available", staticmethod(lambda: True))

    status = VisualInspectionService.status()

    assert status["status"] == "READY"
    assert status["cv"] == "READY"
    assert status["vlm"] == "DISABLED"
    assert "VLM 增强复核未启用" in status["detail"]


def test_unavailable_opencv_and_disabled_vlm_is_not_ready(monkeypatch):
    monkeypatch.setattr(
        "app.vision.service.get_settings",
        lambda: SimpleNamespace(vision_provider="none", llm_supports_vision=False),
    )
    monkeypatch.setattr(VisualInspectionService, "_opencv_available", staticmethod(lambda: False))

    status = VisualInspectionService.status()

    assert status["status"] == "NOT_INSTALLED"
    assert status["cv"] == "NOT_INSTALLED"
    assert status["vlm"] == "DISABLED"


def test_docx_without_images_does_not_change_system_vision_capability(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "app.vision.service.get_settings",
        lambda: SimpleNamespace(
            vision_provider="none",
            llm_supports_vision=False,
            storage_root=tmp_path,
        ),
    )
    monkeypatch.setattr(VisualInspectionService, "_opencv_available", staticmethod(lambda: True))
    service = VisualInspectionService()

    findings, warnings = service.inspect([], contract_id=1, version=1, llm=None)

    assert findings == []
    assert any("未进行印章或签名图像检查" in warning for warning in warnings)
    assert service.status()["status"] == "READY"


def test_system_status_exposes_independent_cv_and_vlm_states(authorized):
    response = authorized.get("/api/v1/system/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ocr"] == {
        "status": "READY",
        "configured": "rapid",
        "active": "rapid",
        "fallback": False,
        "detail": "依赖可用；实际推理请运行 OCR 测试",
    }
    assert payload["vision"]["status"] == "READY"
    assert payload["vision"]["cv"] == "READY"
    assert payload["vision"]["vlm"] == "DISABLED"
