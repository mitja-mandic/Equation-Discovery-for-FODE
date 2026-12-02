"""Full refits of the 0/5/10% relative-noise simulation study."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from experiments import overnight_queue  # noqa: E402


# CONFIGURATION: 2 element limits x 2 grammars x 2 final ranking settings.
QUEUE_NAME = "simulated_noise_sweep_5_6_w_now_20261202"
PLAN_PATH = "experiments/noise_sweep_20261202/plan.csv"
SETTINGS_PATH = "experiments/noise_sweep_20261202/settings.json"
ELEMENT_LIMITS = (5, 6)
GRAMMARS = ("no_G_relaxed", "no_G_no_W_relaxed")
FINAL_RANKINGS = ("lp_bic", "combinatorial_score")

JOBS: list[dict[str, object]] = [
    {
        "enabled": True,
        "campaign_id": (
            f"simulated_noise_sweep_{grammar}_{elements}_{ranking}_"
            "full_refit_20261202"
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
            "Twelve clean/5%/10% relative-noise spectra from 008/009/012/013; "
            "six starts, full refit, combinatorial e9/a0.5."
        ),
    }
    for elements in ELEMENT_LIMITS
    for grammar in GRAMMARS
    for ranking in FINAL_RANKINGS
]


def main() -> int:
    """Use the shared queue CLI with this study's settings."""
    overnight_queue.QUEUE_NAME = QUEUE_NAME
    overnight_queue.JOBS = JOBS
    return overnight_queue.main()


if __name__ == "__main__":
    raise SystemExit(main())
