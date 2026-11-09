"""Validate an offline dataset without running contract review."""

import argparse
import json

from evaluation.dataset import validate_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验合同审核离线评测集")
    parser.add_argument("--dataset", default="contracts_v1")
    args = parser.parse_args(argv)
    result = validate_dataset(args.dataset)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
