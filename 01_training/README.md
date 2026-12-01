# 01: Training

Choose and tune a model without fooling yourself. Same data and question as stage 00.

## Three-way split

Stage 00 picked a depth by looking at the test score. That makes the score too optimistic. Split by date into three parts:

| Part | Period | Used for |
|---|---|---|
| Train | before 2012-04-01 | the model learns |
| Validation | 2012-04-01 to 2012-06-30 | you choose settings |
| Test | 2012-07-01 onwards | final score, once |

## Gradient boosting

One decision tree either misses patterns (shallow) or memorises (deep). **Gradient boosting** builds many small trees one after another, each correcting the errors left by the ones before. It is a common strong choice for table data. Here: scikit-learn's `HistGradientBoostingRegressor`.

| Hyperparameter | Meaning | Too high |
|---|---|---|
| `learning_rate` | how much each tree corrects | jumps past good fits |
| `max_iter` | number of trees | slow, can overfit |
| `max_leaf_nodes` | size of each tree | overfits |

## Tuning with Optuna

**Hyperparameter tuning** means trying settings and keeping the best on validation. [Optuna](https://optuna.org) does the loop:

- A **study** is one search. A **trial** is one attempt.
- You write an **objective**: take a `trial`, pick settings with `trial.suggest_*`, return the error.
- Optuna uses earlier trials to choose the next settings.

```python
x = trial.suggest_float("x", 0.01, 1.0, log=True)  # a decimal, searched on a log scale
n = trial.suggest_int("n", 10, 100)                # a whole number
```

## Exploring data and features

Do this on the **training** part only, so validation and test stay unseen.

- **Exploring:** summarise the data before modelling. TODO 7 builds average rentals per hour for working and non-working days. Compare the two columns.
- **Feature engineering:** make a new input from existing columns. TODO 8 adds `rush_hour`.

Then compare the validation error with and without it, and with what 30 tuning trials gained. Judge each change by measuring: a feature that sounds useful can make a model worse, and two gains do not always add up. TODOs 1 to 6 keep using the original columns.

## CPU vs GPU

A GPU does the same arithmetic on thousands of values at once. That pays off for large neural networks. These models on about 17,000 rows train in seconds on a CPU, so a GPU would add cost and setup for nothing. As a platform engineer: request GPUs only when the workload shows it needs them.

The same holds for CPU cores. `training.py` limits training to one thread, because using every core made the full run several times slower on an 18-core laptop. Compare for yourself:

```bash
time python 01_training/training.py
```

```bash
time OMP_NUM_THREADS=8 python 01_training/training.py
```

In Kubernetes, a CPU request or limit and the thread count of a training job should be set together.

## Exercise

Run from the repo root with the venv active.

1. Install (adds Optuna):

```bash
pip install -r 01_training/requirements.txt
```

2. Fill the TODOs in `training.py`, in order. Check as you go:

```bash
pytest 01_training -x
```

3. See your results:

```bash
python 01_training/training.py
```

The data comes from stage 00 (`data/hour.csv`).

## Answer these before moving on

1. Why is validation separate from test?
2. How much did gradient boosting gain over the baseline, and how much did tuning add on top?
3. Why retrain on train plus validation before the final test?
4. Is the final test error higher or lower than the validation error? What could explain it?
5. Which gained more: one new feature or 30 tuning trials? What does that suggest about where to spend effort?

## Not here

Other model families (linear models, random forests, forecasting). Prophet comes in stage 13, where it forecasts load.
