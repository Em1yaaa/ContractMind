"""Compare JSON/JSONL predictions to ground truth; never calls a model."""

import argparse
import json
from pathlib import Path

from app.services.evaluation import evaluate_records, read_records

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("evaluation_result.json"))
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    metrics = evaluate_records(
        read_records(args.ground_truth), read_records(args.predictions)
    )
    output = {"synthetic": args.synthetic, "metrics": metrics}
    args.output.write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(output, ensure_ascii=False, indent=2))
