import json
from pathlib import Path

from edxso_discovery.analysis import OfflineDemoEncoder
from edxso_discovery.evaluation import assert_thresholds, evaluate_result, load_gold_labels
from edxso_discovery.pipeline import run_pipeline_from_files


ROOT = Path(__file__).resolve().parents[1]


def test_fixture_evaluation_meets_regression_thresholds() -> None:
    result = run_pipeline_from_files(
        "K12 B2B Sales",
        posts_path=ROOT / "data" / "fixtures" / "demo_posts.csv",
        commenters_path=ROOT / "data" / "fixtures" / "demo_commenters.csv",
        encoder=OfflineDemoEncoder(),
    )
    metrics = evaluate_result(
        result,
        load_gold_labels(ROOT / "data" / "fixtures" / "gold_labels.json"),
    )
    assert metrics["post_precision_at_5"] == 1.0
    assert metrics["post_recall_at_5"] == 1.0
    assert metrics["commenter_coverage"] == 1.0
    assert metrics["duplicate_rate"] > 0
    assert metrics["explanation_evidence_coverage"] == 1.0
    assert_thresholds(metrics)


def test_gold_labels_are_json_and_do_not_contain_real_profile_urls() -> None:
    payload = json.loads(
        (ROOT / "data" / "fixtures" / "gold_labels.json").read_text(encoding="utf-8")
    )
    assert payload["dataset"] == "synthetic_fixture"
    assert all(not str(name).startswith("https://www.linkedin.com") for name in payload["profile_categories"])
