import argparse
import hashlib
import json
from pathlib import Path

from evaluation import evaluate_records


def _read_dataset(path: Path) -> tuple[list[dict], str]:
    content = path.read_bytes()
    try:
        rows = [
            json.loads(line)
            for line in content.decode("utf-8").splitlines()
            if line.strip()
        ]
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read JSONL dataset: {error}") from error
    return rows, hashlib.sha256(content).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate ResumeAI skill and ranking metrics on manually labeled JSONL data."
    )
    parser.add_argument("dataset", type=Path, help="Path to the manually labeled JSONL dataset")
    parser.add_argument(
        "--resume-texts",
        type=Path,
        help="Optional JSON object mapping resume_id values to local resume text",
    )
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()

    records, dataset_hash = _read_dataset(args.dataset)
    resume_texts = {}
    if args.resume_texts:
        resume_texts = json.loads(args.resume_texts.read_text(encoding="utf-8"))
        if not isinstance(resume_texts, dict) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in resume_texts.items()
        ):
            raise ValueError("--resume-texts must contain a JSON object of string IDs to strings.")
    report = evaluate_records(records, resume_texts, dataset_hash)
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Evaluation report written to {args.output}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
