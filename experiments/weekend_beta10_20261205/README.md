# Weekend beta=10 reruns: 5–6 December 2026

The [schedule](schedule.csv) lists 41 archived campaigns (81 dataset runs) whose
first-stage budget was 7 or 15 evaluations per fitted parameter. All scheduled
campaigns allow **at most six elements**. The four archived seven-element
campaigns are excluded.

The queue runs jobs sequentially in the order shown. Start it around **08:00
Saturday, 5 December** (Europe/Ljubljana); the windows below allow roughly
twice the time of the archived runs. They are planning estimates, not automatic
start or stop times.

| Window | Phase | Jobs | Archived runtime |
| --- | --- | ---: | ---: |
| Sat 08:00–12:00 | Representative real-data comparisons | 4 | 1.78 h |
| Sat 12:00–22:00 | Simulated 008/009 and 012/013 comparisons | 10 | 4.79 h |
| Sat 22:00–Sun 02:00 | Earlier method and one-start controls | 27 | 1.57 h |

Sunday remains available for overruns and review. A five-element job has a
two-hour timeout; a six-element job has a four-hour timeout. Failed or timed-out
jobs are recorded and the queue continues.

The reruns use the current code's **beta=10** budget. They preserve each
campaign's dataset plan, element limit, scaling, loss, `f_scale`, number of
starts, ranking, and refinement rule. One-start controls remain one-start
controls, and campaigns that used the 20% refinement cutoff still use it.
Saved combinatorial weights are preserved where recorded; older BIC-only runs
that did not record weights use 9 and 0.5 for their auxiliary score. Each new
campaign ID ends in `_beta10_20261205`, leaving archived results untouched.

Validate the schedule without creating results:

```bash
.venv/bin/python experiments/weekend_beta10_20261205_queue.py --dry-run
```

When ready to start the weekend run from the repository root:

```bash
nohup .venv/bin/python -u experiments/weekend_beta10_20261205_queue.py --run >/dev/null 2>&1 &
```

Check progress with:

```bash
.venv/bin/python experiments/weekend_beta10_20261205_queue.py --status
tail -f Results/overnight_queues/beta10_reruns_20261205/queue.log
```

The queue has been dry-run validated, but no fits have been started.
