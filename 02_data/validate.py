"""Stage 02, part 2: check the clean data against rules with Great Expectations.

Check:  pytest 02_data -x
Run:    python 02_data/validate.py
"""

import sys
from pathlib import Path

import great_expectations as gx
import pandas as pd

CLEAN = Path(__file__).parents[1] / "data" / "clean" / "hour.csv"


# Given: Great Expectations checks one column at a time, so a rule about several columns
# needs a column of its own. `cnt_gap` is 0 on every row where cnt = casual + registered.
def with_checks(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(cnt_gap=df["cnt"] - df["casual"] - df["registered"])


# Given: a Great Expectations context that lives in memory only and prints no progress bars.
def new_context():
    context = gx.get_context(mode="ephemeral")
    context.variables.progress_bars = {"globally": False, "metric_calculations": False}
    return context


def expectations() -> list:
    """Return the rules the data must obey. Each is an object from `gx.expectations`:

      ExpectColumnValuesToBeBetween(column=..., min_value=..., max_value=...)   (a bound may be left out)
      ExpectColumnValuesToBeInSet(column=..., value_set=[...])
      ExpectColumnValuesToNotBeNull(column=...)

    Return these seven, one object each:
      hr between 0 and 23          weathersit in 1, 2, 3, 4      cnt not null
      cnt at least 0               temp between 0 and 1          hum between 0 and 1
      cnt_gap between 0 and 0
    """
    e = gx.expectations
    return [
        e.ExpectColumnValuesToBeBetween(column="hr", min_value=0, max_value=23),
        e.ExpectColumnValuesToBeInSet(column="weathersit", value_set=[1, 2, 3, 4]),
        e.ExpectColumnValuesToNotBeNull(column="cnt"),
        e.ExpectColumnValuesToBeBetween(column="cnt", min_value=0),
        e.ExpectColumnValuesToBeBetween(column="temp", min_value=0, max_value=1),
        e.ExpectColumnValuesToBeBetween(column="hum", min_value=0, max_value=1),
        e.ExpectColumnValuesToBeBetween(column="cnt_gap", min_value=0, max_value=0),
    ]


def failures(df: pd.DataFrame) -> list[str]:
    """Check `with_checks(df)` against every rule. Return one "rule:column" text per failed rule,
    for example "expect_column_values_to_be_between:hr". Return [] when all pass.

    The Great Expectations calls:
      context = new_context()
      asset = context.data_sources.add_pandas("pandas").add_dataframe_asset("hour")
      definition = asset.add_batch_definition_whole_dataframe("whole")
      batch = definition.get_batch(batch_parameters={"dataframe": data})
      result = batch.validate(expectation)
    `result.success` is True or False. The text parts are `result.expectation_config.type`
    and `result.expectation_config.kwargs["column"]`.
    """
    context = new_context()
    asset = context.data_sources.add_pandas("pandas").add_dataframe_asset("hour")
    definition = asset.add_batch_definition_whole_dataframe("whole")
    batch = definition.get_batch(batch_parameters={"dataframe": with_checks(df)})
    found = []
    for expectation in expectations():
        result = batch.validate(expectation)
        if not result.success:
            config = result.expectation_config
            found.append(f"{config.type}:{config.kwargs['column']}")
    return found


def main() -> None:
    problems = failures(pd.read_csv(CLEAN))
    if problems:
        print("data check FAILED:")
        for problem in problems:
            print(f"  {problem}")
        sys.exit(1)  # a non-zero exit stops a pipeline
    print("data check passed")


if __name__ == "__main__":
    main()
