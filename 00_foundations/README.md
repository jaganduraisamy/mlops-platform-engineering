# 00: Foundations

What MLOps is, and how a model gets built.

## Part 1: MLOps

**MLOps** is the practice of building, releasing and running machine learning models reliably.

| | DevOps | MLOps |
|---|---|---|
| What changes behaviour | code | code, **data** and the model |
| What you version | code, config | code, config, data, model |
| Tests | does the code work | also: is the data valid, is the model good enough |
| Failure | errors, crashes | also: every request succeeds but the answers got worse |
| Pipeline | CI, CD | CI, CD, CT (continuous training), CM (continuous monitoring) |

**Roles** (one person may do several):

| Role | Mainly owns |
|---|---|
| Data engineer | getting clean data in |
| Data scientist | features, model choice, evaluation |
| ML engineer | turning the model into a service |
| MLOps / platform engineer | pipelines, registry, deployment, monitoring |

**Lifecycle:**

```
problem -> data -> train -> evaluate -> register -> deploy -> monitor
             ^                                                   |
             +--------------- retrain when it degrades ----------+
```

## Part 2: how a model is built

A model is a function learned from examples instead of written by hand.

| Term | Meaning | Here |
|---|---|---|
| Example (row) | one observation | one hour |
| Feature | input the model sees | hour, weekday, temperature, ... |
| Label (target) | what to predict | `cnt`, bikes rented that hour |
| Training | finding the pattern in examples | `model.fit(X, y)` |
| Inference | predicting for new inputs | `model.predict(X)` |
| Parameters | learned from data | the split points of a tree |
| Hyperparameters | chosen by you | the maximum depth of a tree |

- **Regression** predicts a number (this stage). **Classification** predicts a category.
- **Train/test split:** score the model on rows it never saw. For time-ordered data, train on the past and test on the later period. A random split lets the model peek at the future.
- **Validation set:** a third part used to choose hyperparameters. If you choose them using the test set, the test score is too optimistic. This stage only observes the effect; stage 01 adds the validation set.
- **Baseline:** the simplest sensible guess. A model that cannot beat it is not worth deploying.
- **Data leakage:** a feature that gives away the answer, or would not be known when predicting.
- **MAE:** average of `|actual - predicted|`. "Off by N bikes on average."
- **RMSE:** square the errors, average, take the square root. Punishes large misses more.
- **Overfitting:** training error keeps falling while test error stops improving or rises. The model memorised instead of learning.
- **Decision tree:** repeated yes/no questions on features; each leaf predicts an average. Deeper means more questions.

Reading: [Google Machine Learning Crash Course](https://developers.google.com/machine-learning/crash-course), sections on regression, data and overfitting.

## Exercise

Run from the repo root with the venv active.

1. Get the data (about 280 KB, saved to `data/`, not committed):

```bash
python 00_foundations/download_data.py
```

2. Fill the TODOs in `exercises.py`, in order. Check as you go:

```bash
pytest 00_foundations -x
```

3. See your results:

```bash
python 00_foundations/exercises.py
```

## Columns of `hour.csv`

| Column | Meaning |
|---|---|
| `instant` | row number |
| `dteday` | date |
| `season`, `yr`, `mnth`, `hr`, `weekday` | calendar |
| `holiday`, `workingday` | day type |
| `weathersit` | 1 clear to 4 heavy rain or snow |
| `temp`, `atemp`, `hum`, `windspeed` | weather, scaled to 0..1 |
| `casual`, `registered` | the two kinds of riders |
| `cnt` | `casual + registered` |

## Answer these before moving on

1. Which columns must not be features, and why?
2. Why split by date instead of at random?
3. From which depth does extra depth mostly memorise? Compare how fast train MAE and test MAE fall.
4. Your model's MAE against the baseline's: is it worth deploying?
5. In this project, what could make a good model go bad after deployment?
