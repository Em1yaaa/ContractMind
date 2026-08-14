import pytest

from evaluation.metrics import classification_accuracy, classification_details, micro_prf


def test_classification_accuracy() -> None:
    rows = [
        {"expectedType": "SALES", "predictedType": "SALES"},
        {"expectedType": "NDA", "predictedType": "OTHER"},
    ]
    assert classification_accuracy(rows) == 0.5


def test_micro_precision_recall_f1() -> None:
    rows = [{"expected": ["A", "B"], "predicted": ["A", "C"]}]
    assert micro_prf(rows, "expected", "predicted") == {"precision": 0.5, "recall": 0.5, "f1": 0.5}


def test_empty_classification_cannot_be_reported_as_perfect() -> None:
    with pytest.raises(ValueError):
        classification_accuracy([])


def test_classification_details_include_confusion_and_per_class_metrics() -> None:
    result = classification_details([
        {"expectedType": "NDA", "predictedType": "NDA"},
        {"expectedType": "SALES", "predictedType": "NDA"},
    ])
    assert result["accuracy"] == 0.5
    assert result["confusionMatrix"]["SALES"]["NDA"] == 1
    assert result["perClass"]["NDA"]["precision"] == 0.5
