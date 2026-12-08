"""Command-line entry point for the school influencer discovery pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edxso_discovery.analysis import OfflineDemoEncoder  # noqa: E402
from edxso_discovery.config import DEFAULT_PHRASE  # noqa: E402
from edxso_discovery.evaluation import (  # noqa: E402
    EvaluationError,
    assert_thresholds,
    evaluate_result,
    load_gold_labels,
)
from edxso_discovery.exports import write_exports  # noqa: E402
from edxso_discovery.pipeline import run_pipeline_from_files  # noqa: E402
from edxso_discovery.storage import SQLiteStore, persist_pipeline_result  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rank school-ecosystem profiles from authorised CSV/JSON imports."
    )
    parser.add_argument("--phrase", default=DEFAULT_PHRASE)
    parser.add_argument("--posts", required=True, type=Path)
    parser.add_argument("--commenters", required=True, type=Path)
    parser.add_argument("--format", choices=("csv", "json", "both"), default="both")
    parser.add_argument("--output-dir", type=Path, default=Path("exports"))
    parser.add_argument(
        "--mock-embeddings",
        action="store_true",
        help="Use deterministic offline embeddings for fixtures/tests; not production analysis.",
    )
    parser.add_argument(
        "--evaluate",
        action="store_true",
        help="Evaluate the run against a synthetic or supplied gold-label JSON file.",
    )
    parser.add_argument(
        "--gold-labels",
        type=Path,
        default=ROOT / "data" / "fixtures" / "gold_labels.json",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=ROOT / "data" / "schoolsignal.sqlite3",
        help="Local SQLite run store (use --no-persist for a stateless run).",
    )
    parser.add_argument(
        "--no-persist",
        action="store_true",
        help="Do not save this run to the local SQLite store.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = run_pipeline_from_files(
            args.phrase,
            posts_path=args.posts,
            commenters_path=args.commenters,
            encoder=OfflineDemoEncoder() if args.mock_embeddings else None,
        )
        paths = write_exports(
            result,
            args.output_dir,
            export_format=args.format,
        )
        run_id = None
        if not args.no_persist:
            args.db.parent.mkdir(parents=True, exist_ok=True)
            with SQLiteStore(args.db) as store:
                run_id = persist_pipeline_result(
                    result,
                    store,
                    source_type="authorised_import",
                    source_ref=str(args.posts),
                )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(f"Phrase: {result.phrase}")
    print(f"Selected posts: {len(result.selected_posts)}")
    print(f"Unique commenter profiles: {len(result.profiles)}")
    if result.warning:
        print(f"Warning: {result.warning}")
    if run_id:
        print(f"SQLite run: {run_id} ({args.db})")
    if args.evaluate:
        try:
            metrics = evaluate_result(result, load_gold_labels(args.gold_labels))
            assert_thresholds(metrics)
        except EvaluationError as exc:
            print(f"Evaluation failed: {exc}", file=sys.stderr)
            return 3
        for name, value in metrics.items():
            print(f"{name}: {value:.4f}")
    for kind, path in paths.items():
        print(f"{kind.upper()} export: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
