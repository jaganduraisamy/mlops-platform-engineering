"""Self-check for stage 08. Tiny made-up data, a throwaway MLflow database and a throwaway Git repo."""

import subprocess

import numpy as np
import pandas as pd
import pytest

import access as ac
import lineage as ln
import model_card as mc
import secrets_check as sc

rg = ln.rg


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "repo"
    folder.mkdir()
    git(folder, "init", "-q")
    (folder / "a.txt").write_text("one")
    git(folder, "add", ".")
    git(folder, "commit", "-q", "-m", "first")
    return folder


@pytest.fixture
def pointer(tmp_path):
    path = tmp_path / "hour.csv.dvc"
    path.write_text("outs:\n- md5: abc123def456\n  size: 10\n  hash: md5\n  path: hour.csv\n")
    return path


@pytest.fixture
def champion(tmp_path, monkeypatch):
    """A registered, promoted model version in a throwaway MLflow database."""
    monkeypatch.chdir(tmp_path)
    rg.setup(f"sqlite:///{tmp_path}/mlflow.db", "test-exp")
    rng = np.random.default_rng(0)
    df = pd.DataFrame(rng.random((120, len(rg.tr.FEATURES))), columns=rg.tr.FEATURES)
    df[rg.tr.TARGET] = df["temp"] * 100 + rng.random(120)
    run_id = rg.train_and_log(df.iloc[:80], df.iloc[80:], {"max_iter": 10}, "r")
    rg.promote("m", rg.register(run_id, "m"))
    return run_id


# --- lineage ---
def test_data_version(pointer):
    assert ln.data_version(pointer) == "abc123def456"


def test_git_commit_clean_then_dirty(repo):
    clean = ln.git_commit(repo)
    assert len(clean) == 40 and not clean.endswith("dirty")
    (repo / "a.txt").write_text("two")
    assert ln.git_commit(repo) == clean + "-dirty"


def test_lineage_of_tagged_run(champion, pointer, repo):
    client = ln.MlflowClient()
    ln.tag_run(client, champion, pointer, repo)
    info = ln.lineage(client, "m")
    assert info["version"] == 1 and info["run_id"] == champion
    assert info["data_md5"] == "abc123def456"
    assert info["git_commit"] == ln.git_commit(repo)
    assert info["params"]["max_iter"] == "10"
    assert info["val_mae"] >= 0


def test_lineage_of_untagged_run_says_unknown(champion):
    info = ln.lineage(ln.MlflowClient(), "m")
    assert info["data_md5"] == "unknown" and info["git_commit"] == "unknown"


# --- model card ---
INFO = {"model": "m", "version": 3, "run_id": "r1", "params": {"max_iter": "200"}, "val_mae": 31.5,
        "data_md5": "abc123", "git_commit": "deadbeef"}


def test_card_has_sections_in_order_and_the_numbers():
    card = mc.render(INFO, 41.2, 98.7, "- only one city")
    headings = [line for line in card.splitlines() if line.startswith("#")]
    assert headings == ["# Model card: m version 3", "## Intended use", "## Training data", "## Metrics",
                        "## Limitations", "## Lineage"]
    for text in ["31.5", "41.2", "98.7", "abc123", "deadbeef", "r1", "max_iter", "- only one city"]:
        assert text in card
    assert card.endswith("\n")


def test_limits_are_written():
    bullets = [line for line in mc.LIMITS.splitlines() if line.strip().startswith("- ")]
    assert len(bullets) >= 3


# --- secrets ---
def test_patterns_exist():
    assert {"aws_access_key", "private_key", "password_assignment"} <= set(sc.PATTERNS)


def test_scan_finds_each_kind():
    aws = "key = " + "AKIA" + "IOSFODNN7EXAMPLE"
    pem = "-----" + "BEGIN RSA PRIVATE KEY" + "-----"
    pwd = "DB_PASSWORD" + " = " + "'" + "hunter2hunter2" + "'"
    assert sc.scan(aws) == ["aws_access_key"]
    assert sc.scan(pem) == ["private_key"]
    assert sc.scan(pwd) == ["password_assignment"]


def test_scan_ignores_normal_text():
    assert sc.scan("password = os.environ['DB_PASSWORD']\nlearning_rate = 0.1") == []


def test_repo_has_no_secrets():
    assert sc.scan_repo() == {}


# --- access ---
def test_default_deny():
    assert ac.allowed(ac.POLICY, "ml_engineer", "train")
    assert not ac.allowed(ac.POLICY, "ml_engineer", "promote")
    assert not ac.allowed(ac.POLICY, "nobody", "read")


def test_violations_finds_roles_with_both():
    policy = {"a": {"register", "promote"}, "b": {"register"}, "c": {"promote"}, "d": {"promote", "register", "read"}}
    assert ac.violations(policy) == ["a", "d"]


def test_policy_separates_duties():
    assert ac.violations(ac.POLICY) == []
