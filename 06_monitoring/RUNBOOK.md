# Runbook: bike demand API

A runbook is what the person on call reads at 3 a.m. It says what an alert means and what to do, so nobody has to guess. Keep each entry short and concrete.

Exercise (README step 8): fill every `TODO` below.

## HighErrorRate

- **What it means:** TODO (in one sentence: who is affected and how)
- **Check first:** TODO (two things to look at, with the exact command or Grafana panel)
- **Likely causes:** TODO (at least two)
- **Fix:** TODO (what to do for each cause, including the rollback command from stage 03)
- **Escalate to:** TODO (a role, and when)

## SlowPredictions

- **What it means:** TODO
- **Check first:** TODO
- **Likely causes:** TODO
- **Fix:** TODO
- **Escalate to:** TODO

## Data drift detected (from `drift.py`, not Prometheus)

- **What it means:** TODO
- **Check first:** TODO
- **Fix:** TODO (retraining is one option: which stage 05 command, and what must be true before the new model is promoted)
