"""Run the 5/6-element combinatorial comparison for simulated spectra 008/009."""

from __future__ import annotations

import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from experiments import overnight_queue  # noqa: E402


QUEUE_NAME = "simulated_008_009_no_G_relaxed_5_6_combinatorial_20261123"

JOBS: list[dict[str, object]] = [
    {
        "enabled": True,
        "campaign_id": (
            "simulated_008_009_no_G_relaxed_5_magnitude_soft_l1_fscale_0p001_"
            "optimizer_value_combinatorial_score_e9_a0p5_6starts_20261123"
        ),
        "plan_path": "experiments/simulated_sofc_battery_008_009_plan.csv",
        "settings_path": (
            "experiments/weekend_20261120/"
            "settings_no_G_5_combinatorial_standard.json"
        ),
        "settings_overrides": {},
        "timeout_hours": None,
        "notes": "Five-element combinatorial selection with element weight 9.",
    },
    {
        "enabled": True,
        "campaign_id": (
            "simulated_008_009_no_G_relaxed_5_magnitude_soft_l1_fscale_0p001_"
            "optimizer_value_combinatorial_score_e18_a0p5_6starts_20261123"
        ),
        "plan_path": "experiments/simulated_sofc_battery_008_009_plan.csv",
        "settings_path": (
            "experiments/weekend_20261120/"
            "settings_no_G_5_combinatorial_harsh.json"
        ),
        "settings_overrides": {},
        "timeout_hours": None,
        "notes": "Five-element combinatorial selection with element weight 18.",
    },
    {
        "enabled": True,
        "campaign_id": (
            "simulated_008_009_no_G_relaxed_6_magnitude_soft_l1_fscale_0p001_"
            "optimizer_value_combinatorial_score_e9_a0p5_6starts_20261123"
        ),
        "plan_path": "experiments/simulated_sofc_battery_008_009_plan.csv",
        "settings_path": (
            "experiments/weekend_20261120/"
            "settings_no_G_6_combinatorial_standard.json"
        ),
        "settings_overrides": {},
        "timeout_hours": None,
        "notes": "Six-element combinatorial selection with element weight 9.",
    },
    {
        "enabled": True,
        "campaign_id": (
            "simulated_008_009_no_G_relaxed_6_magnitude_soft_l1_fscale_0p001_"
            "optimizer_value_combinatorial_score_e18_a0p5_6starts_20261123"
        ),
        "plan_path": "experiments/simulated_sofc_battery_008_009_plan.csv",
        "settings_path": (
            "experiments/weekend_20261120/"
            "settings_no_G_6_combinatorial_harsh.json"
        ),
        "settings_overrides": {},
        "timeout_hours": None,
        "notes": "Six-element combinatorial selection with element weight 18.",
    },
]


def main() -> int:
    """Run the shared queue CLI with this queue's configuration."""
    overnight_queue.QUEUE_NAME = QUEUE_NAME
    overnight_queue.JOBS = JOBS
    return overnight_queue.main()


if __name__ == "__main__":
    raise SystemExit(main())
