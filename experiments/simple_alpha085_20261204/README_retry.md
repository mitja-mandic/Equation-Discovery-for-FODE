# Retry the missing alpha=0.85 Simple fits

The original queue completed five campaigns and three of four spectra in the
six-element, with-W combinatorial campaign. Its remaining jobs failed when the
Python executable path changed. This retry queue preserves all 23 successful
fits and runs only the nine missing fits:

| Retry job | Spectra to fit |
| --- | --- |
| Six elements, with W, combinatorial score | 15% only |
| Six elements, without W, LP-BIC | 0%, 5%, 10%, 15% |
| Six elements, without W, combinatorial score | 0%, 5%, 10%, 15% |

Run from the repository root with the working project environment:

```bash
.venv/bin/python experiments/simple_alpha085_retry_queue.py --dry-run
.venv/bin/python experiments/simple_alpha085_retry_queue.py --run
.venv/bin/python experiments/simple_alpha085_retry_queue.py --status
.venv/bin/python experiments/simple_alpha085_20261204/check_combined_sources.py --require-complete
```

The queue uses new campaign IDs and writes under
`Results/overnight_queues/simple_alpha085_missing_full_refit_20261204/`.
It does not overwrite or rerun successful fits. The
[`combined_sources.json`](combined_sources.json) manifest identifies which
original or retry campaign supplies each spectrum for the eventual report
update. The checker resolves all 32 refined summaries through that manifest;
before the retry runs, it reports 23 ready and nine missing.
