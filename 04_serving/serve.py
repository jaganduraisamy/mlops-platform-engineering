"""Stage 04: serve the champion model over HTTP, and score a file in batch. Fill the TODOs in order.

Check:  pytest 04_serving -x
Export: python 04_serving/serve.py export            (copies the champion out of the registry)
Run:    uvicorn serve:app --app-dir 04_serving       (from the repo root)
Batch:  python 04_serving/serve.py batch data/hour.csv predictions.csv

This file imports no MLflow at the top on purpose: the Docker image only needs what
serving needs (see the README, "Docker").
"""

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI
from pydantic import BaseModel, Field

MODEL_DIR = Path(__file__).parent / "model"  # holds model.joblib and version.txt
FEATURES = [
    "season", "yr", "mnth", "hr", "holiday", "weekday",
    "workingday", "weathersit", "temp", "atemp", "hum", "windspeed",
]


# Given: the shape of one request. FastAPI rejects anything outside these ranges with a 422,
# the same idea as the data rules in stage 02, now at the API door.
class Hour(BaseModel):
    season: int = Field(ge=1, le=4)
    yr: int = Field(ge=0, le=1)
    mnth: int = Field(ge=1, le=12)
    hr: int = Field(ge=0, le=23)
    holiday: int = Field(ge=0, le=1)
    weekday: int = Field(ge=0, le=6)
    workingday: int = Field(ge=0, le=1)
    weathersit: int = Field(ge=1, le=4)
    temp: float = Field(ge=0, le=1)
    atemp: float = Field(ge=0, le=1)
    hum: float = Field(ge=0, le=1)
    windspeed: float = Field(ge=0, le=1)


def export_champion(dest: Path = MODEL_DIR) -> Path:
    """Copy the model that `champion` points at out of the registry into the folder `dest`.

    Write two files: `model.joblib` (joblib.dump) and `version.txt` (the registry version).
    Create the folder if needed. Return `dest`.

    Import registry inside this function (not at the top of the file):
      sys.path.insert(0, str(Path(__file__).parents[1] / "03_registry"))
      import registry as rg
    then rg.load_champion() is the model, and
      rg.MlflowClient().get_model_version_by_alias(rg.MODEL_NAME, rg.ALIAS).version
    is the version. The caller has already called rg.setup().
    """
    sys.path.insert(0, str(Path(__file__).parents[1] / "03_registry"))
    import registry as rg

    model = rg.load_champion()
    version = rg.MlflowClient().get_model_version_by_alias(rg.MODEL_NAME, rg.ALIAS).version
    dest.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, dest / "model.joblib")
    (dest / "version.txt").write_text(f"{version}\n")
    return dest


def load_model(model_dir: Path = MODEL_DIR):
    """Return (model, version): the model from `model.joblib` and the text of `version.txt`
    (without the trailing newline or spaces)."""
    model = joblib.load(model_dir / "model.joblib")
    version = (model_dir / "version.txt").read_text().strip()
    return model, version


def predict_one(model, hour: Hour) -> float:
    """Predicted rentals for one hour.

    Build a one-row DataFrame from `hour.model_dump()`, keep the columns in the order of
    FEATURES (the model expects that order), predict, and return the first value as a float.
    """
    row = pd.DataFrame([hour.model_dump()])[FEATURES]
    return float(model.predict(row)[0])


def batch_predict(csv_in: Path, csv_out: Path, model) -> int:
    """Score every row of the CSV `csv_in`: add a `prediction` column and save to `csv_out`
    (no row numbers). Return the number of rows. Needs only the FEATURES columns in the input."""
    df = pd.read_csv(csv_in)
    df["prediction"] = model.predict(df[FEATURES])
    df.to_csv(csv_out, index=False)
    return len(df)


# Given: the loaded model and its version, kept in memory while the server runs.
state: dict = {}


def current_dir() -> Path:
    return Path(os.environ.get("MODEL_DIR", MODEL_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["model"], state["version"] = load_model(current_dir())  # once, at startup
    yield


app = FastAPI(lifespan=lifespan)


# Given: is the process up? Orchestrators (Kubernetes, stage 09) poll a route like this.
@app.get("/health")
def health():
    return {"status": "ok"}


# Given: which model version is answering?
@app.get("/model")
def model_info():
    return {"version": state["version"]}


@app.post("/predict")
def predict(hour: Hour):
    """Return {"prediction": <float>, "model_version": <the version string>} for one hour."""
    return {"prediction": predict_one(state["model"], hour), "model_version": state["version"]}


@app.post("/reload")
def reload():
    """Load the model from disk again, without restarting the server, and return
    {"version": <the new version string>}. Use load_model(current_dir()) and update `state`."""
    state["model"], state["version"] = load_model(current_dir())
    return {"version": state["version"]}


if __name__ == "__main__":
    command, *args = sys.argv[1:] or ["help"]
    if command == "export":
        sys.path.insert(0, str(Path(__file__).parents[1] / "03_registry"))
        import registry

        registry.setup()
        print(f"exported to {export_champion()}")
    elif command == "batch" and len(args) == 2:
        model, version = load_model()
        print(f"scored {batch_predict(Path(args[0]), Path(args[1]), model)} rows with version {version}")
    else:
        print(__doc__)
