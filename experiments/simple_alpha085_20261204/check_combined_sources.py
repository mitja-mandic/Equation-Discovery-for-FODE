"""Check the existing and retry fits as one complete alpha=0.85 study."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
CAMPAIGNS = PROJECT_DIR / "Results" / "campaigns"
MANIFEST = Path(__file__).with_name("combined_sources.json")


def source_runs(manifest: dict) -> list[tuple[str, str]]:
    """Expand the manifest into campaign and dataset pairs without copying runs."""
    datasets = manifest["dataset_ids"]
    pairs = [
        (campaign, dataset)
        for campaign in manifest["complete_existing_campaigns"]
        for dataset in datasets
    ]
    split = manifest["split_campaign"]
    original = set(split["original_dataset_ids"])
    retry = set(split["retry_dataset_ids"])
    if original & retry or original | retry != set(datasets):
        raise ValueError("Split campaign must cover each dataset exactly once")
    pairs.extend(
        (split["original_campaign"], dataset)
        for dataset in split["original_dataset_ids"]
    )
    pairs.extend((split["retry_campaign"], dataset) for dataset in split["retry_dataset_ids"])
    pairs.extend(
        (campaign, dataset)
        for campaign in manifest["full_retry_campaigns"]
        for dataset in datasets
    )
    if len(pairs) != 8 * len(datasets) or len(set(pairs)) != len(pairs):
        raise ValueError("Combined source manifest does not describe 8 distinct campaign sets")
    return pairs


def main() -> int:
    """Report ready fits; optionally fail until every retry result exists."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    pairs = source_runs(manifest)
    missing = []
    for campaign, dataset in pairs:
        run_dir = CAMPAIGNS / campaign / "runs" / dataset
        record_path = run_dir / "run.json"
        summaries = list((run_dir / "Results" / "fit_results").glob("*fit_summary_refined.json"))
        if not record_path.is_file() or len(summaries) != 1:
            missing.append((campaign, dataset))
            continue
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if record.get("dataset_id") != dataset or record.get("exit_code") != 0:
            missing.append((campaign, dataset))
    print(f"Ready refined fits: {len(pairs) - len(missing)}/{len(pairs)}")
    for campaign, dataset in missing:
        print(f"  missing: {campaign} / {dataset}")
    return int(args.require_complete and bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
