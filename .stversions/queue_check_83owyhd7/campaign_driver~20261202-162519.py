import sys
from pathlib import Path
sys.path.insert(0, '/home/mitja-mandic/Work/Equation-Discovery-for-FODE')
from experiments import run_experiments as r
r.CAMPAIGNS_DIR=Path('/home/mitja-mandic/Work/Equation-Discovery-for-FODE/queue_check_83owyhd7/campaigns')
raise SystemExit(r.main())
