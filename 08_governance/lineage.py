"""Stage 08, part 1: lineage. From a model in production, find out exactly what made it. Fill the TODOs in order.

Check:  pytest 08_governance -x
Run:    python 08_governance/lineage.py     (from the repo root, after stage 03 has created a champion)

Lineage is the chain: data version -> code version -> run -> model version. Stage 03 recorded the run and
its settings, but not the data or the code. Without them nobody can rebuild the model or explain it.
"""

import json
import subprocess
import sys
from pathlib import Path

import yaml
from mlflow import MlflowClient

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "03_registry"))
import registry as rg  # noqa: E402

DATA_POINTER = ROOT / "data" / "clean" / "hour.csv.dvc"  # the small file DVC keeps in Git (stage 02)


def data_version(pointer: Path = DATA_POINTER) -> str:
    """The hash of the data version, read from a DVC pointer file.

    The file is YAML. Read it with yaml.safe_load(pointer.read_text()) and return
    ["outs"][0]["md5"]. Same data gives the same hash, one changed row gives another.
    """
    return yaml.safe_load(pointer.read_text())["outs"][0]["md5"]


def git_commit(repo: Path = ROOT) -> str:
    """The code version: the commit hash of `repo`, plus "-dirty" if it has uncommitted changes.

    Run git with subprocess.run([...], capture_output=True, text=True, check=True) and read .stdout.strip():
      git -C <repo> rev-parse HEAD
      git -C <repo> status --porcelain        (any output at all means uncommitted changes)
    A model trained from uncommitted code cannot be rebuilt, so the "-dirty" marks it.
    """
    def run(*args):
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()

    commit = run("rev-parse", "HEAD")
    return commit + "-dirty" if run("status", "--porcelain") else commit


def tag_run(client: MlflowClient, run_id: str, pointer: Path = DATA_POINTER, repo: Path = ROOT) -> None:
    """Write the data and code versions onto a run, as tags.

    client.set_tag(run_id, "data_md5", ...) and client.set_tag(run_id, "git_commit", ...)
    A tag is a label on a run, searchable in the MLflow UI. This belongs at training time,
    inside the code that trains, so the tag says what really went in.
    """
    client.set_tag(run_id, "data_md5", data_version(pointer))
    client.set_tag(run_id, "git_commit", git_commit(repo))


def lineage(client: MlflowClient, name: str = rg.MODEL_NAME, alias: str = rg.ALIAS) -> dict:
    """Everything known about the model that `alias` points at, as one dict.

    version = client.get_model_version_by_alias(name, alias)        has .version and .run_id
    run = client.get_run(version.run_id)                            has .data.params, .metrics, .tags
    Return {"model": name, "version": int(version.version), "run_id": ..., "params": run.data.params,
            "val_mae": run.data.metrics["val_mae"], "data_md5": ..., "git_commit": ...}
    A run without the tags gets the text "unknown": that is what a model with no lineage looks like.
    """
    version = client.get_model_version_by_alias(name, alias)
    run = client.get_run(version.run_id)
    return {
        "model": name,
        "version": int(version.version),
        "run_id": version.run_id,
        "params": run.data.params,
        "val_mae": run.data.metrics["val_mae"],
        "data_md5": run.data.tags.get("data_md5", "unknown"),
        "git_commit": run.data.tags.get("git_commit", "unknown"),
    }


def main() -> None:
    rg.setup()
    client = MlflowClient()
    run_id = client.get_model_version_by_alias(rg.MODEL_NAME, rg.ALIAS).run_id
    print("before:", lineage(client)["git_commit"], "(no tag yet)")
    tag_run(client, run_id)
    print(json.dumps(lineage(client), indent=2))
    print("\nNote: this tagged an OLD run with TODAY's commit. Only a tag written at training time is true.")


if __name__ == "__main__":
    main()
