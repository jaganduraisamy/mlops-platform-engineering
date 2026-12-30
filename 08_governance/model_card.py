"""Stage 08, part 2: the model card. One page that tells a reader what the model is, what it is for and where it fails.

Check:  pytest 08_governance -x
Run:    python 08_governance/model_card.py     (from the repo root; writes 08_governance/MODEL_CARD.md)

Numbers come from the lineage, so they cannot be copied wrong. The limits are judgement, so a person writes them.
"""

import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import lineage as ln  # noqa: E402

rg, tr = ln.rg, ln.rg.tr

INTENDED_USE = (
    "Predict how many bikes will be rented in one hour (`cnt`), from the calendar and the weather, "
    "to plan how many bikes to place at a station. It supports a person's planning. It does not decide anything alone."
)

# Written by a person, not generated: the years and the one city in the data, what the model never sees
# (events, a strike, a new bus line), a wrong weather forecast, and what drift (stage 06) would do to it.
LIMITS = """\
- Trained on 2011 and 2012 from one city. Another city, or years later, is outside what it learned.
- It never sees events (a concert, a strike), road works or a new bus line, so such days are underpredicted.
- It trusts the weather input. A wrong forecast or a broken sensor gives a wrong prediction without any error.
- Error grows when the inputs drift (stage 06) or the season changes, so it needs retraining and monitoring."""


def render(info: dict, test_mae: float, baseline_mae: float, limits: str = LIMITS) -> str:
    """The card as Markdown text. `info` is the dict from lineage.lineage().

    Use these headings, in this order, each followed by a short body:
      "# Model card: {model} version {version}"
      "## Intended use"      INTENDED_USE
      "## Training data"     the data hash (info["data_md5"])
      "## Metrics"           validation MAE, test MAE, and the baseline MAE (the hourly average of stage 01),
                             so a reader sees whether the model beats the simple guess
      "## Limitations"       `limits`
      "## Lineage"           the run id, the git commit, and the params, one per line
    End the text with a newline.
    """
    params = "\n".join(f"- {key}: {value}" for key, value in info["params"].items())
    return (
        f"# Model card: {info['model']} version {info['version']}\n\n"
        f"## Intended use\n\n{INTENDED_USE}\n\n"
        f"## Training data\n\nBike Sharing hourly data, 2011 to 2012. Data hash (DVC md5): {info['data_md5']}\n\n"
        f"## Metrics\n\n"
        f"- validation MAE: {info['val_mae']:.1f}\n"
        f"- test MAE: {test_mae:.1f}\n"
        f"- baseline MAE (hourly average): {baseline_mae:.1f}\n\n"
        f"## Limitations\n\n{limits}\n\n"
        f"## Lineage\n\n"
        f"- run id: {info['run_id']}\n"
        f"- git commit: {info['git_commit']}\n"
        f"{params}\n"
    )


def main() -> None:
    rg.setup()
    client = ln.MlflowClient()
    info = ln.lineage(client)
    train, _, test = tr.split_three(tr.load_data())
    test_mae = tr.score(rg.load_champion(), test)
    card = render(info, test_mae, tr.baseline_mae(train, test))
    (HERE / "MODEL_CARD.md").write_text(card)
    print(card)


if __name__ == "__main__":
    main()
