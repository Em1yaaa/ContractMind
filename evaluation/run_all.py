from pathlib import Path

from evaluation.classification.run_evaluation import run as run_classification
from evaluation.common import write_json
from evaluation.extraction.run_evaluation import run as run_extraction
from evaluation.risk.run_evaluation import run as run_risk


def main() -> int:
    root = Path(__file__).parent
    result = {
        "classification": run_classification(root / "classification"),
        "extraction": run_extraction(root / "extraction"),
        "risk": run_risk(root / "risk"),
    }
    result["status"] = "EVALUATED" if all(value["status"] == "EVALUATED" for value in result.values()) else "NOT_EVALUATED"
    write_json(root.parent / "docs" / "evaluation" / "final-metrics.json", result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
