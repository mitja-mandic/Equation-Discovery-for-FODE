# Simple circuit with alpha = 0.85

This study repeats simulation 012, `Rs + (R1 || CPE(Q1, alpha1))`, changing
only alpha1 from 0.5 to 0.85. Rs=0.2 ohm, R1=0.4 ohm and Q1=0.2 are retained,
as are the source's 351 frequencies, 20 repeats and seed 42.

Four relative-noise levels are generated: 0%, 5%, 10% and 15%, with no absolute
noise floor. All share the same underlying Gaussian draws. Each NPZ records
the source filename, SHA-256 and previous alpha value, with a matching PNG
preview under `data/simulation/generated/simple_alpha085_20261204/`.

```bash
.venv/bin/python data/simulation/generate_simple_alpha085.py
.venv/bin/python experiments/simple_alpha085_queue.py --dry-run
.venv/bin/python experiments/simple_alpha085_queue.py --run
.venv/bin/python experiments/simple_alpha085_queue.py --status
```

Generation preserves existing files with numbered suffixes. If generation is
repeated, use the actual printed paths in a separate plan and queue rather
than changing the inputs of an existing campaign.

Eight campaigns fit all four spectra (32 dataset fits): limits of 5 and 6
elements, each with `no_G_relaxed` (with W) and `no_G_no_W_relaxed` (without W),
and final ranking by either LP-BIC or the combinatorial score. Settings match
the previous noise study: six starts, seed 42, magnitude scaling, soft-L1 loss,
f_scale=0.001, optimizer value in the first round, combinatorial weights 9 and
0.5, and refinement of every circuit. Campaigns run sequentially without
queue-imposed timeouts.

All data and results have new paths. Queue state, logs and immutable inputs
are under `Results/overnight_queues/simple_alpha085_noise_sweep_full_refit_20261204/`;
results have distinct campaign IDs under `Results/campaigns/`. Existing studies
are preserved, and completed or failed campaigns are not retried automatically.

For the interrupted six-element jobs, see [README_retry.md](README_retry.md).
