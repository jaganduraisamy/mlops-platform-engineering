# 08: Security and governance

A model in production makes decisions for people. Governance is being able to answer, months later and to a stranger: what is this model, what made it, who changed it, and what could go wrong. This stage builds the answers from what stages 02 to 05 already recorded.

## Four questions, four tools

| Question | Idea | File |
|---|---|---|
| What made this model? | **Lineage**: data version, code version, run, model version | `lineage.py` |
| What is it, and where does it fail? | **Model card**: one page for a reader who was not there | `model_card.py` |
| Did a password or key reach Git? | **Secret scanning** before the commit | `secrets_check.py` |
| Who may change what? | **Least privilege** and **separation of duties** | `access.py` |

## Lineage

Stage 03 recorded the run and its settings. It did not record which data or which code. Ask "which data trained version 5?" and nobody can say.

```
data version (DVC md5) + code version (git commit) -> run -> model version -> champion
```

- The data version is already in Git as the `.dvc` pointer file of stage 02.
- The code version is the commit hash. If the tree has uncommitted changes the model cannot be rebuilt, so `-dirty` is added.
- MLflow **tags** hold both on the run, searchable in the UI.

The tags must be written **at training time**. `lineage.py` tags an old run only so you can see it work, and says so. Tagging afterwards writes today's commit on yesterday's model, which is a false record and worse than none.

## Model card

A short page, written for a reader outside the team: an auditor, a new colleague, a user. It holds the intended use, the data, the metrics next to a simple baseline, the limits, and the lineage. The numbers are filled in from the lineage so they cannot be copied wrong. The limits are written by a person, because only a person knows what the model has never seen.

## Secrets

An API key, a password or a private key in Git stays there. Anyone who ever cloned the repo has it, and deleting the file does not remove it from history. The only fix is to replace the secret, so catch it before the commit.

- Keep secrets out of code: environment variables locally, a secret manager in production (AWS Secrets Manager, GCP Secret Manager, Azure Key Vault, HashiCorp Vault).
- Scan every change. Real tools: `gitleaks`, `detect-secrets`, GitHub secret scanning. `secrets_check.py` is the idea in a few lines, with three rules.
- A scanner gives false alarms, such as an example in a comment. Your own comment can trip it, and that is normal: reword it or add it to an allow list.

## Access

- **Least privilege:** a role gets only the actions it needs.
- **Default deny:** anything not listed is refused.
- **Separation of duties:** the person who builds a model should not also put it in production. Then one mistake, or one bad actor, cannot do both.

Cloud platforms enforce this with IAM roles. In MLflow open source there is no built-in login at all, so this is a decision the platform around it has to make. `access.py` writes the policy as a table you can read, review and test.

## Rules that apply to a platform (notes, not code)

| Rule | What it asks of an ML platform |
|---|---|
| GDPR (EU personal data) | Know what personal data is in training data, a legal reason to use it, retention limits, and a way to delete a person's data. A trained model can still carry what it learned. |
| HIPAA (US health data) | Access controls, an audit log of who read what, encryption, agreements with every vendor that touches the data. |
| PCI DSS (card data) | Keep card data out of the ML system if you can, and out of logs. Strict access and encryption where you cannot. |

This dataset has no personal data: it is hourly counts and weather. Lineage, access control and audit logs are what you would reach for first if it did.

## Exercise

Run from the repo root with the project venv active. Stage 03 must have created a champion (`mlflow.db` exists).

1. Install and see the tests fail:

```bash
pip install -r 08_governance/requirements.txt
pytest 08_governance -x
```

2. Fill TODOs 1 to 4 in `lineage.py`. Then run it, and read the "before" and "after" lines:

```bash
python 08_governance/lineage.py
```

Open the MLflow UI (`mlflow ui --backend-store-uri sqlite:///mlflow.db`), find the run and look for the two tags.

3. Fill TODO 5 and 6 in `model_card.py`, then generate the card and read it as if you had never seen the project:

```bash
python 08_governance/model_card.py
```

4. Fill TODOs 7 and 8 in `secrets_check.py`. Run it on the repo, then plant a fake key and run it again. The shell joins the two quoted pieces, so this README does not contain a key itself:

```bash
python 08_governance/secrets_check.py
echo "key=AKIA""IOSFODNN7EXAMPLE" > leak.txt
python 08_governance/secrets_check.py; echo "exit code $?"
rm leak.txt
```

5. Fill TODO 9 in `access.py`, run it, then fix the policy (TODO 10) so no role can both register and promote:

```bash
python 08_governance/access.py
```

6. All checks together:

```bash
pytest 08_governance
```

`MODEL_CARD.md` is the result of step 3. It is not committed: it is yours to generate, and a card whose lineage says "unknown" (no tags yet) is not worth keeping.

## Optional: automatic lineage

`lineage.py` depends on someone tagging the run. [`openlineage/`](openlineage/README.md) shows the other way: the pipeline reports what each job read and wrote, and Marquez draws the graph. It needs Docker and the Airflow environment of stage 05, and is not part of the tests.

## Answer these before moving on

1. A model is wrong in production. Which three facts do you need to rebuild exactly the model that is live, and where does each come from here?
2. Why is it wrong to tag an old run with the current commit?
3. You pushed a key to a public repo and deleted it in the next commit. Is the problem solved? What do you do?
4. Why must the person who trains a model not be the one who promotes it? What does a small team do when one person has to do both?
5. Which line of the model card would you read first if the model started giving bad predictions, and why?

## Not here

A real identity provider and login for MLflow, an audit log service, encryption, a legal review of GDPR, HIPAA or PCI (these need lawyers, not code), and a secret manager such as Vault (the platform topics are listed in the roadmap).
