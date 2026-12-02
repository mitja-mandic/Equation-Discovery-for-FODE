# Relative-noise sweep queue

The plan selects 12 spectra: clean, 5%, and 10% relative Gaussian noise for
source circuits 008, 009, 012, and 013. Every selected file is in
`data/simulation/generated/noise_sweep_20261202/` and has no absolute noise.
That generated-data directory is ignored by Git. On another machine, copy
the 12 NPZ files or regenerate them from the source spectra with
`.venv/bin/python -m data.simulation.generate_noise_sweep` before validating
the queue.

The queue has eight campaigns: 5 and 6 element limits, `no_G_relaxed` (with W)
and `no_G_no_W_relaxed` (without W), with either `lp_bic` or
`combinatorial_score` selecting the final circuit. Each campaign fits all 12
datasets, for 96 dataset fits total. All campaigns use magnitude residual
scaling, soft-L1 loss, `f_scale=0.001`, six starts, seed 42, optimizer value in
round one, and `refine_all=true`. The combinatorial element and arrangement
weights are 9 and 0.5. Jobs run sequentially without queue-imposed timeouts.

From the repository root, validate and then launch when ready:

```bash
.venv/bin/python experiments/noise_sweep_queue.py --dry-run
nohup .venv/bin/python -u experiments/noise_sweep_queue.py --run >/dev/null 2>&1 &
.venv/bin/python experiments/noise_sweep_queue.py --status
```

Queue state and logs are stored under
`Results/overnight_queues/simulated_noise_sweep_5_6_w_now_20261202/`.
Campaign results are stored under `Results/campaigns/` with distinct IDs.
