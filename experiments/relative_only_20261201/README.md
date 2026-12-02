# Relative-noise-only simulations 008/009

The new files `simulated_spectrum_008_relative_only_20261201.npz` and
`simulated_spectrum_009_relative_only_20261201.npz` live alongside the original
datasets in `data/simulation/generated/`, with matching PNG previews.

Only the absolute noise standard deviation changes, from 0.05 ohm to zero.
The generating circuits, parameters, 351 frequencies, 20 repeats, 15% relative
noise per real/imaginary component, and seed 42 are preserved. The simulator
first verifies that the saved settings reproduce the original measurements
exactly. Each new NPZ records the source filename, SHA-256, and old noise floor.

Generate the datasets from the repository root:

```bash
.venv/bin/python data/simulation/resimulate_008_009_relative_only.py
```

Existing NPZ and PNG files are preserved by numbered suffixes. On a repeated
generation, use the actual printed filenames in a new plan and queue rather
than changing inputs for an existing campaign.

The queue contains eight campaigns: element limits 5 and 6, `no_G_relaxed`
(with W) and `no_G_no_W_relaxed` (without W), each ranked by `lp_bic` and
`combinatorial_score`. Each campaign fits both datasets, for 16 dataset runs.
All use magnitude scaling, soft-L1 loss, f_scale 0.001, six starts, seed 42,
and `refine_all=true`. Combinatorial weights are explicitly 9 and 0.5, matching
the previous standard comparison. There are no queue-imposed timeouts.

```bash
.venv/bin/python experiments/relative_only_queue.py --dry-run
.venv/bin/python experiments/relative_only_queue.py --run
.venv/bin/python experiments/relative_only_queue.py --status
```

Queue state, logs and immutable inputs are stored under
`Results/overnight_queues/simulated_008_009_relative_only_full_refit_20261201/`.
Each campaign has a new name under `Results/campaigns/`; existing data, queues,
and results are preserved. The queue CLI refuses duplicate active launches
and does not retry completed or failed campaigns automatically.
