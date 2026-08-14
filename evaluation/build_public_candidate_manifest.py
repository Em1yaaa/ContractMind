"""Build an unlabelled candidate manifest from a locally downloaded CUAD archive.

This script does not create gold labels. Title matching only finds candidates for
independent human review; it must never be treated as ground truth.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".runtime" / "evaluation-sources" / "cuad" / "CUADv1.json"
CONTRACT_NLI_ROOT = (
    ROOT / ".runtime" / "evaluation-sources" / "contract-nli" / "contract-nli"
)
OUTPUT = ROOT / ".runtime" / "evaluation-sources" / "candidate-manifest.csv"

RULES = {
    "PURCHASE": re.compile(r"purchase|procurement|supply", re.IGNORECASE),
    "SALES": re.compile(r"sales|sale|distribution|reseller", re.IGNORECASE),
    "OUTSOURCING": re.compile(
        r"outsourcing|service|consulting|hosting", re.IGNORECASE
    ),
}


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"CUAD source not found: {SOURCE}")

    records = json.loads(SOURCE.read_text(encoding="utf-8"))["data"]
    selected: list[dict[str, str | int]] = []
    used_indexes: set[int] = set()

    for proposed_type, pattern in RULES.items():
        matches = [
            (index, record)
            for index, record in enumerate(records)
            if pattern.search(record.get("title", "")) and index not in used_indexes
        ][:10]
        for index, record in matches:
            used_indexes.add(index)
            selected.append(
                {
                    "candidate_id": f"CUAD-{index:04d}",
                    "source_id": "CUAD_V1",
                    "source_record_index": index,
                    "title": record.get("title", ""),
                    "proposed_queue": proposed_type,
                    "gold_type": "",
                    "split": "",
                    "license_reviewed": "false",
                    "independently_annotated": "false",
                    "review_status": "PENDING",
                }
            )

    contract_nli_train = CONTRACT_NLI_ROOT / "train.json"
    if contract_nli_train.exists():
        nda_documents = json.loads(contract_nli_train.read_text(encoding="utf-8"))[
            "documents"
        ][:10]
        for document in nda_documents:
            selected.append(
                {
                    "candidate_id": f"CONTRACT-NLI-{document['id']}",
                    "source_id": "CONTRACT_NLI",
                    "source_record_index": document["id"],
                    "title": document["file_name"],
                    "proposed_queue": "NDA",
                    "gold_type": "",
                    "split": "",
                    "license_reviewed": "true",
                    "independently_annotated": "false",
                    "review_status": "PENDING",
                }
            )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(selected[0]))
        writer.writeheader()
        writer.writerows(selected)

    print(f"Wrote {len(selected)} unlabelled candidates to {OUTPUT}")
    print("EMPLOYMENT is intentionally not fabricated by this script.")


if __name__ == "__main__":
    main()
