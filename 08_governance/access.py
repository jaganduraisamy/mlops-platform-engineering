"""Stage 08, part 4: who may do what. Fill the TODOs in order.

Check:  pytest 08_governance -x
Run:    python 08_governance/access.py

Least privilege: each role gets only the actions it needs. Separation of duties: the person who builds a
model must not also be the one who puts it in production, so one mistake or one bad actor cannot do both.
Cloud platforms enforce this with IAM roles; here it is a plain table you can read and test.
"""

# The actions are the stage 03 steps: read the registry, train a run, register a version,
# promote a version to champion, roll back.
POLICY: dict[str, set[str]] = {
    "viewer": {"read"},
    "ml_engineer": {"read", "train", "register"},
    "release_manager": {"read", "promote", "rollback"},
    # admin once held "promote" and "rollback" too, which broke the separation of duties (see violations()).
    "admin": {"read", "train", "register"},
}


# Given: default deny. A role that does not exist, or an action not listed, is refused.
def allowed(policy: dict[str, set[str]], role: str, action: str) -> bool:
    return action in policy.get(role, set())


def violations(policy: dict[str, set[str]]) -> list[str]:
    """The roles that can both "register" and "promote", sorted by name.

    One role holding both can build a model and put it in production alone: no second pair of eyes.
    """
    return sorted(role for role, actions in policy.items() if {"register", "promote"} <= actions)


def main() -> None:
    for role, actions in POLICY.items():
        print(f"{role:16s} {', '.join(sorted(actions))}")
    bad = violations(POLICY)
    print(f"\nroles that can both register and promote: {bad or 'none'}")


if __name__ == "__main__":
    main()
