"""Backward-compatible entry point for the three isolated evaluation tracks."""

from evaluation.run_all import main


if __name__ == "__main__":
    raise SystemExit(main())
