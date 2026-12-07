"""Run the scheduled beta=10 reruns for campaigns with at most six elements."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from experiments import overnight_queue  # noqa: E402
from fitting_parameters.train_refactored import (  # noqa: E402
    INITIAL_MAX_NFEV_PER_PARAMETER,
)


# CONFIGURATION: edit the enabled column in schedule.csv to skip a job.
QUEUE_NAME = "beta10_reruns_20261205"
ARCHIVE_DIR = PROJECT_DIR / "Results" / "campaigns" / "beta_not_10"
SCHEDULE_PATH = PROJECT_DIR / "experiments" / "weekend_beta10_20261205" / "schedule.csv"


def build_jobs() -> list[dict[str, object]]:
    """Use frozen schedule rows and archived inputs to prepare distinct reruns."""
    if INITIAL_MAX_NFEV_PER_PARAMETER != 10:
        raise ValueError("The first-round budget is no longer beta=10")

    with (ARCHIVE_DIR / "manifest.csv").open(newline="", encoding="utf-8") as source:
        archived_budgets = {
            row["campaign"]: int(row["initial_max_nfev_per_parameter"])
            for row in csv.DictReader(source)
        }

    jobs = []
    with SCHEDULE_PATH.open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            if row["enabled"] != "1":
                continue
            old_id = row["source_campaign"]
            old_dir = ARCHIVE_DIR / old_id
            settings_path = old_dir / "settings.json"
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            if archived_budgets[old_id] != int(row["source_beta"]):
                raise ValueError(f"Archived budget changed for {old_id}")
            if int(settings["elements"]) != int(row["max_elements"]):
                raise ValueError(f"Element limit changed for {old_id}")
            if int(settings["elements"]) >= 7:
                raise ValueError(f"Seven-element campaign excluded: {old_id}")
            if int(settings["number_starts"]) != int(row["number_starts"]):
                raise ValueError(f"Initial-start count changed for {old_id}")

            jobs.append({
                "enabled": True,
                "campaign_id": row["new_campaign"],
                "plan_path": str(old_dir / "plan.csv"),
                "settings_path": str(settings_path),
                "settings_overrides": {
                    "number_starts": int(row["number_starts"]),
                    "refine_all": row["refine_all"] == "true",
                    "combinatorial_element_weight": float(row["element_weight"]),
                    "combinatorial_arrangement_weight": float(row["arrangement_weight"]),
                },
                "timeout_hours": 4 if int(row["max_elements"]) == 6 else 2,
                "notes": f"Beta=10 rerun of {old_id} (formerly beta={row['source_beta']}).",
            })
    return jobs


def main() -> int:
    """Use the shared queue's dry-run, run, and status commands."""
    overnight_queue.QUEUE_NAME = QUEUE_NAME
    overnight_queue.JOBS = build_jobs()
    return overnight_queue.main()


if __name__ == "__main__":
    raise SystemExit(main())
