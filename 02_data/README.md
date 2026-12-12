# 02: Data

Models are only as good as their data, and bad data fails silently: training still runs and scores still print. This stage makes the data trustworthy and reproducible.

## ETL and layers

**ETL** is extract, transform, load:

| Step | Here |
|---|---|
| Extract | read the raw file |
| Transform | clean it |
| Load | write the clean file |

Keep the layers apart: **raw** (`data/hour.csv`, exactly as downloaded, never edited) and **clean** (`data/clean/hour.csv`, produced by a script). If the clean file is wrong, fix the script and rebuild it from raw. Later stages add more layers, such as features.

## What goes wrong with data

Missing rows, repeated rows, values out of range (a 25th hour), a changed meaning of a column, a source that stops updating. A model trained on that still runs. So treat data like code: write rules and run them automatically.

Look at what the dataset already tells you: 17,379 rows, but two years of hourly data should have 17,544. Some hours have no row at all, and `cnt` is never 0.

## Data validation with Great Expectations

[Great Expectations](https://docs.greatexpectations.io) (GX Core) turns rules into objects:

- An **expectation** is one rule, such as "`hr` is between 0 and 23".
- A **batch** is the data being checked.
- Validating gives a **result** with `success` true or false.

GX checks one column at a time. A rule about several columns, such as `cnt = casual + registered`, needs a column of its own; `with_checks` in `validate.py` adds `cnt_gap` for that.

A check that exits with an error code stops a pipeline. Stage 05 uses that: bad data, no training.

## Data versioning with DVC

Git is made for text, not for data files that change. [DVC](https://dvc.org) keeps a small pointer file in Git and the data in a separate store:

```
data/clean/hour.csv.dvc   -> in Git: a hash, a few lines
data/clean/hour.csv       -> not in Git: stored by hash in the DVC store
```

Each Git commit then points at one exact version of the data, so you can go back to the data a model was trained on.

## Exercise

Run from the repo root with the venv active. The raw data comes from stage 00 (`data/hour.csv`).

1. Install (adds Great Expectations and DVC, a larger download):

```bash
pip install -r 02_data/requirements.txt
```

2. Part 1. Fill the TODOs 1 to 4 in `clean.py`. Check, then run:

```bash
pytest 02_data -x
```

```bash
python 02_data/clean.py
```

3. Part 2. Fill the TODOs 5 and 6 in `validate.py`. Check, then run:

```bash
pytest 02_data -x
```

```bash
python 02_data/validate.py
```

4. Break it on purpose. Open `data/clean/hour.csv`, change one `hr` to 25, and run `validate.py` again: it must fail. Then rebuild the file with `clean.py` and see it pass.

5. Version the clean data with DVC. Set up DVC and turn off its usage reporting:

```bash
dvc init
```

```bash
dvc config core.analytics false
```

Track the file. This creates `data/clean/hour.csv.dvc`; commit that, not the CSV:

```bash
dvc add data/clean/hour.csv
```

```bash
git add data/clean/hour.csv.dvc .dvc .dvcignore
```

```bash
git commit -m "Track clean data with DVC"
```

Create a store outside the repo and push the data to it. `--local` keeps this machine-specific path out of Git:

```bash
dvc remote add -d --local store "$HOME/dvc-store/mlops-platform-engineering"
```

```bash
dvc push
```

6. Make a second version. This keeps only the 2012 rows, then tracks and commits it:

```bash
python -c "import pandas as pd; p='data/clean/hour.csv'; d=pd.read_csv(p); d[d.yr==1].to_csv(p, index=False)"
```

```bash
dvc add data/clean/hour.csv && git add data/clean/hour.csv.dvc && git commit -m "Keep only 2012 rows" && dvc push
```

7. Go back to version 1, then forward again:

```bash
git checkout HEAD~1 -- data/clean/hour.csv.dvc && dvc checkout
```

```bash
git checkout HEAD -- data/clean/hour.csv.dvc && dvc checkout
```

Count the rows (`wc -l data/clean/hour.csv`) after each step.

DVC commits in step 5 and 6 change your Git history, so do them when you are ready; tell me when you want a check.

## Columns added or checked

| Column | Meaning |
|---|---|
| `timestamp` | `dteday` plus `hr`, added by `clean.py` |
| `cnt_gap` | `cnt - casual - registered`, built only inside the checks |

## Answer these before moving on

1. Why keep raw data untouched and produce clean data by script?
2. 165 hours have no row and `cnt` is never 0. What is the most likely explanation, and what are two ways to handle it? What would each change for a model?
3. The expectations pass on today's data. Name one problem in future data they would miss.
4. What does a `.dvc` file hold, and what is stored where?
5. Where would you put the validation step in a pipeline, and what should happen when it fails?

## Not here

Fixing bad data automatically, schema registries, large data (Spark, stage 07), data lineage (stage 08).
