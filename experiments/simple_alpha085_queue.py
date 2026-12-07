"""Full refits of the simple alpha=0.85 circuit at all study noise levels."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from experiments import overnight_queue  # noqa: E402


# CONFIGURATION: 2 element limits x 2 grammars x 2 final ranking settings.
QUEUE_NAME = "simple_alpha085_noise_sweep_full_refit_20261204"
PLAN_PATH = "experiments/simple_alpha085_20261204/plan.csv"
SETTINGS_PATH = "experiments/simple_alpha085_20261204/settings.json"
ELEMENT_LIMITS = (5, 6)
GRAMMARS = ("no_G_relaxed", "no_G_no_W_relaxed")
FINAL_RANKINGS = ("lp_bic", "combinatorial_score")

JOBS: list[dict[str, object]] = [
    {
        "enabled": True,
        "campaign_id": (
            f"simple_alpha085_{grammar}_{elements}_{ranking}_full_refit_20261204"
        ),
        "plan_path": PLAN_PATH,
        "settings_path": SETTINGS_PATH,
        "settings_overrides": {
            "grammar": grammar,
            "elements": elements,
            "circuit_path": f"data/circuits/{grammar}_elements_{elements}.json",
            "sort_second_round": ranking,
        },
        "timeout_hours": None,
        "notes": (
            "Simple Rs + (R1 || CPE), alpha1=0.85; relative noise 0/5/10/15%; "
            "six starts, full refinement, combinatorial e9/a0.5."
        ),
    }
    for elements in ELEMENT_LIMITS
    for grammar in GRAMMARS
    for ranking in FINAL_RANKINGS
]


def main() -> int:
    """Use the shared queue CLI with separate data, snapshots and results."""
    overnight_queue.QUEUE_NAME = QUEUE_NAME
    overnight_queue.JOBS = JOBS
    return overnight_queue.main()


if __name__ == "__main__":
    raise SystemExit(main())
