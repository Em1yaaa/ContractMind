from collections import defaultdict
from statistics import mean
from typing import Any

from app.risk_engine.taxonomy import CANONICAL_RISK_NAMES, canonical_risk_type

from evaluation.normalization import normalize_element

CONTRACT_TYPE_FAMILIES = {
    "OUTSOURCING": "SERVICE",
    "TECH_SERVICE": "TECHNOLOGY",
    "SOFTWARE": "TECHNOLOGY",
}


def contract_type_family(value: Any) -> str:
    normalized = str(value or "").upper()
    return CONTRACT_TYPE_FAMILIES.get(normalized, normalized)


def ratio(numerator: float, denominator: float) -> float:
    return round(numerator / denominator, 6) if denominator else 0.0


def prf(expected: set, predicted: set) -> dict[str, int | float]:
    true_positive = len(expected & predicted)
    false_positive = len(predicted - expected)
    false_negative = len(expected - predicted)
    precision = ratio(true_positive, true_positive + false_positive)
    recall = ratio(true_positive, true_positive + false_negative)
    return {
        "support": len(expected),
        "tp": true_positive,
        "fp": false_positive,
        "fn": false_negative,
        "precision": precision,
        "recall": recall,
        "f1": round(2 * precision * recall / (precision + recall), 6) if precision + recall else 0.0,
    }


def prediction_of(record: dict) -> dict:
    value = record.get("prediction", record)
    return value if isinstance(value, dict) else {}


def element_map(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, list):
        return {
            str(item.get("key")): {
                "raw": item.get("value"),
                "normalized": item.get("normalized_value"),
            }
            for item in value
            if isinstance(item, dict) and item.get("key")
        }
    return {}


def element_metrics(truth: list[dict], predictions: list[dict]) -> dict:
    predicted_by_id = {str(row.get("contract_id") or row.get("id")): prediction_of(row) for row in predictions}
    output = {}
    for mode, exact in (("exact", True), ("normalized", False)):
        expected_items, predicted_items = set(), set()
        per_field_expected: dict[str, set] = defaultdict(set)
        per_field_predicted: dict[str, set] = defaultdict(set)
        supports: dict[str, int] = defaultdict(int)
        correct: dict[str, int] = defaultdict(int)
        for row in truth:
            contract_id = str(row["contract_id"])
            expected = element_map(row.get("elements"))
            actual = element_map(predicted_by_id.get(contract_id, {}).get("elements"))
            for field, expected_value in expected.items():
                normalized_expected = normalize_element(field, expected_value, exact=exact)
                if normalized_expected is None:
                    continue
                supports[field] += 1
                expected_item = (contract_id, field, normalized_expected)
                expected_items.add(expected_item)
                per_field_expected[field].add(expected_item)
                normalized_actual = normalize_element(field, actual.get(field), exact=exact)
                if normalized_actual is not None:
                    predicted_item = (contract_id, field, normalized_actual)
                    predicted_items.add(predicted_item)
                    per_field_predicted[field].add(predicted_item)
                    if normalized_actual == normalized_expected:
                        correct[field] += 1
        fields = []
        for field in sorted(supports):
            field_result = prf(per_field_expected[field], per_field_predicted[field])
            fields.append(
                {
                    "field": field,
                    **field_result,
                    "accuracy": ratio(correct[field], supports[field]),
                }
            )
        output[mode] = {**prf(expected_items, predicted_items), "per_field": fields}
    return output


def risk_values(value: Any) -> set[str]:
    if not isinstance(value, list):
        return set()
    risks = set()
    for item in value:
        if isinstance(item, str):
            risks.add(canonical_risk_type(item))
        elif isinstance(item, dict):
            risks.add(
                canonical_risk_type(
                    str(item.get("canonical_type") or item.get("risk_type") or ""),
                    str(item.get("risk_name") or ""),
                )
            )
    return {risk for risk in risks if risk}


def risk_metrics(truth: list[dict], predictions: list[dict]) -> dict:
    predicted_by_id = {str(row.get("contract_id") or row.get("id")): prediction_of(row) for row in predictions}
    expected_pairs, predicted_pairs = set(), set()
    expected_by_type: dict[str, set[str]] = defaultdict(set)
    predicted_by_type: dict[str, set[str]] = defaultdict(set)
    per_contract = []
    for row in truth:
        contract_id = str(row["contract_id"])
        expected = risk_values(row.get("risks"))
        actual = risk_values(predicted_by_id.get(contract_id, {}).get("risks"))
        per_contract.append({"contract_id": contract_id, **prf(expected, actual)})
        for risk_type in expected:
            expected_pairs.add((contract_id, risk_type))
            expected_by_type[risk_type].add(contract_id)
        for risk_type in actual:
            predicted_pairs.add((contract_id, risk_type))
            predicted_by_type[risk_type].add(contract_id)

    labels = sorted(set(CANONICAL_RISK_NAMES) | set(expected_by_type) | set(predicted_by_type))
    per_type = []
    active = []
    for risk_type in labels:
        item = {"risk_type": risk_type, **prf(expected_by_type[risk_type], predicted_by_type[risk_type])}
        per_type.append(item)
        if item["support"] or item["fp"]:
            active.append(item)
    macro = {
        key: round(mean(float(item[key]) for item in active), 6) if active else 0.0
        for key in ("precision", "recall", "f1")
    }
    macro["label_count"] = len(active)
    return {
        "micro": prf(expected_pairs, predicted_pairs),
        "macro": macro,
        "per_type": per_type,
        "per_contract": per_contract,
    }


def missing_values(value: Any) -> set[tuple[str, str]]:
    if not isinstance(value, list):
        return set()
    output = set()
    for item in value:
        if isinstance(item, str):
            output.add(("KEY_REQUIRED_MISSING", item))
        elif isinstance(item, dict):
            code = str(item.get("code") or item.get("missing_code") or "")
            missing_type = str(item.get("missing_type") or "KEY_REQUIRED_MISSING")
            if code:
                output.add((missing_type, code))
    return output


def missing_metrics(truth: list[dict], predictions: list[dict]) -> dict:
    predicted_by_id = {str(row.get("contract_id") or row.get("id")): prediction_of(row) for row in predictions}
    expected, predicted = set(), set()
    for row in truth:
        contract_id = str(row["contract_id"])
        expected.update((contract_id, *item) for item in missing_values(row.get("missing_clauses")))
        actual = predicted_by_id.get(contract_id, {})
        predicted.update(
            (contract_id, *item)
            for item in missing_values(actual.get("missing_clauses", actual.get("missing", [])))
        )
    result = {"overall": prf(expected, predicted)}
    for missing_type in ("KEY_REQUIRED_MISSING", "STANDARD_ITEM_MISSING"):
        result[missing_type] = prf(
            {item for item in expected if item[1] == missing_type},
            {item for item in predicted if item[1] == missing_type},
        )
    return result


def standard_map(value: Any) -> dict[str, str]:
    if isinstance(value, dict):
        return {str(key): str(status) for key, status in value.items()}
    if isinstance(value, list):
        return {
            str(item.get("standard_name")): str(item.get("status"))
            for item in value
            if isinstance(item, dict) and item.get("standard_name")
        }
    return {}


def standard_metrics(truth: list[dict], predictions: list[dict]) -> dict:
    predicted_by_id = {str(row.get("contract_id") or row.get("id")): prediction_of(row) for row in predictions}
    confusion: dict[tuple[str, str], int] = defaultdict(int)
    total = correct = 0
    per_standard: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for row in truth:
        contract_id = str(row["contract_id"])
        expected = standard_map(row.get("standard_clause_expectations"))
        actual_record = predicted_by_id.get(contract_id, {})
        actual = standard_map(
            actual_record.get("standard_clause_expectations", actual_record.get("clause_comparisons", {}))
        )
        for name, expected_status in expected.items():
            predicted_status = actual.get(name, "NO_PREDICTION")
            confusion[(expected_status, predicted_status)] += 1
            total += 1
            correct += expected_status == predicted_status
            per_standard[name][1] += 1
            per_standard[name][0] += expected_status == predicted_status
    return {
        "accuracy": ratio(correct, total),
        "correct": correct,
        "total": total,
        "per_standard": [
            {"standard_name": name, "correct": values[0], "total": values[1], "accuracy": ratio(*values)}
            for name, values in sorted(per_standard.items())
        ],
        "confusion": [
            {"ground_truth": expected, "predicted": predicted, "count": count}
            for (expected, predicted), count in sorted(confusion.items())
        ],
    }


def percentile95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * 0.95 + 0.999999)))
    return round(ordered[index], 3)


def operational_metrics(predictions: list[dict]) -> dict:
    durations = [float(row["duration_seconds"]) for row in predictions if row.get("duration_seconds") is not None]
    degraded = sum(bool(row.get("degraded_stages")) for row in predictions)
    timeout = sum(any(str(code).startswith("LLM_TIMEOUT") for code in row.get("llm_errors", [])) for row in predictions)
    llm_error = sum(
        any(str(code).startswith("LLM_") and not str(code).startswith("LLM_TIMEOUT") for code in row.get("llm_errors", []))
        for row in predictions
    )
    count = len(predictions)
    return {
        "evaluated_contracts": count,
        "average_duration_seconds": round(mean(durations), 3) if durations else 0.0,
        "p95_duration_seconds": percentile95(durations),
        "degraded_count": degraded,
        "degraded_rate": ratio(degraded, count),
        "llm_timeout_count": timeout,
        "llm_timeout_rate": ratio(timeout, count),
        "llm_error_count": llm_error,
        "llm_error_rate": ratio(llm_error, count),
    }


def evaluate_dataset(truth: list[dict], predictions: list[dict]) -> dict:
    predicted_by_id = {str(row.get("contract_id") or row.get("id")): prediction_of(row) for row in predictions}
    classification_correct = sum(
        contract_type_family(predicted_by_id.get(str(row["contract_id"]), {}).get("contract_type"))
        == contract_type_family(row.get("contract_type"))
        for row in truth
    )
    return {
        "classification": {
            "accuracy": ratio(classification_correct, len(truth)),
            "correct": classification_correct,
            "total": len(truth),
            "prediction_family_mapping": CONTRACT_TYPE_FAMILIES,
        },
        "elements": element_metrics(truth, predictions),
        "risks": risk_metrics(truth, predictions),
        "missing_clauses": missing_metrics(truth, predictions),
        "standard_clauses": standard_metrics(truth, predictions),
        "operations": operational_metrics(predictions),
        "missing_prediction_ids": sorted(
            str(row["contract_id"]) for row in truth if str(row["contract_id"]) not in predicted_by_id
        ),
        "extra_prediction_ids": sorted(set(predicted_by_id) - {str(row["contract_id"]) for row in truth}),
    }
