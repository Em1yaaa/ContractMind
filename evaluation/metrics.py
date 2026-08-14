from collections import Counter


def classification_accuracy(rows: list[dict]) -> float:
    if not rows:
        raise ValueError("classification metrics require at least one labelled sample")
    return sum(row["expectedType"] == row["predictedType"] for row in rows) / len(rows)


def micro_prf(rows: list[dict], expected_key: str, predicted_key: str) -> dict[str, float]:
    true_positive = false_positive = false_negative = 0
    for row in rows:
        expected = Counter(row[expected_key])
        predicted = Counter(row[predicted_key])
        true_positive += sum((expected & predicted).values())
        false_positive += sum((predicted - expected).values())
        false_negative += sum((expected - predicted).values())
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def per_label_prf(rows: list[dict], expected_key: str, predicted_key: str) -> dict[str, dict[str, float | int]]:
    labels = sorted({value for row in rows for key in (expected_key, predicted_key) for value in row[key]})
    result: dict[str, dict[str, float | int]] = {}
    for label in labels:
        tp = sum(label in row[expected_key] and label in row[predicted_key] for row in rows)
        fp = sum(label not in row[expected_key] and label in row[predicted_key] for row in rows)
        fn = sum(label in row[expected_key] and label not in row[predicted_key] for row in rows)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        result[label] = {"precision": precision, "recall": recall, "f1": f1, "support": tp + fn}
    return result


def classification_details(rows: list[dict]) -> dict:
    labels = sorted({row["expectedType"] for row in rows} | {row["predictedType"] for row in rows})
    matrix = {expected: {predicted: 0 for predicted in labels} for expected in labels}
    one_vs_rest = []
    for row in rows:
        matrix[row["expectedType"]][row["predictedType"]] += 1
        one_vs_rest.append({"expected": [row["expectedType"]], "predicted": [row["predictedType"]]})
    return {
        "accuracy": classification_accuracy(rows),
        "perClass": per_label_prf(one_vs_rest, "expected", "predicted"),
        "confusionMatrix": matrix,
    }
