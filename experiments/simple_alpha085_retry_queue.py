"""Retry only the missing alpha=0.85 Simple simulation fits."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from experiments import overnight_queue  # noqa: E402


# CONFIGURATION: use new campaign IDs so completed fits remain untouched.
QUEUE_NAME = "simple_alpha085_missing_full_refit_20261204"
FULL_PLAN = "experiments/simple_alpha085_20261204/plan.csv"
FIFTEEN_PERCENT_PLAN = "experiments/simple_alpha085_20261204/plan_15_only.csv"
SETTINGS = "experiments/simple_alpha085_20261204/settings.json"

JOBS: list[dict[str, object]] = [
    {
        "enabled": True,
        "campaign_id": "simple_alpha085_no_G_relaxed_6_combinatorial_score_15pct_retry_20261204",
        "plan_path": FIFTEEN_PERCENT_PLAN,
        "settings_path": SETTINGS,
        "settings_overrides": {
            "grammar": "no_G_relaxed",
            "elements": 6,
            "circuit_path": "data/circuits/no_G_relaxed_elements_6.json",
            "sort_second_round": "combinatorial_score",
        },
        "timeout_hours": None,
        "notes": (
            "Only the missing 15% spectrum; reuse the original campaign's "
            "0%, 5%, and 10% fits."
        ),
    },
    {
        "enabled": True,
        "campaign_id": (
            "simple_alpha085_no_G_no_W_relaxed_6_lp_bic_full_refit_retry_20261204"
        ),
        "plan_path": FULL_PLAN,
        "settings_path": SETTINGS,
        "settings_overrides": {
            "grammar": "no_G_no_W_relaxed",
            "elements": 6,
            "circuit_path": "data/circuits/no_G_no_W_relaxed_elements_6.json",
            "sort_second_round": "lp_bic",
        },
        "timeout_hours": None,
        "notes": (
            "All four spectra; the original six-element W-free campaign "
            "never started fitting."
        ),
    },
    {
        "enabled": True,
        "campaign_id": (
            "simple_alpha085_no_G_no_W_relaxed_6_combinatorial_score_"
            "full_refit_retry_20261204"
        ),
        "plan_path": FULL_PLAN,
        "settings_path": SETTINGS,
        "settings_overrides": {
            "grammar": "no_G_no_W_relaxed",
            "elements": 6,
            "circuit_path": "data/circuits/no_G_no_W_relaxed_elements_6.json",
            "sort_second_round": "combinatorial_score",
        },
        "timeout_hours": None,
        "notes": (
            "All four spectra; the original six-element W-free campaign "
            "never started fitting."
        ),
    },
]


def main() -> int:
    """Use the shared queue CLI with the retry configuration."""
    overnight_queue.QUEUE_NAME = QUEUE_NAME
    overnight_queue.JOBS = JOBS
    return overnight_queue.main()


if __name__ == "__main__":
    raise SystemExit(main())
