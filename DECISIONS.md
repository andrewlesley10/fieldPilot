# FieldPilot engineering decisions

D-001 follows the [approval walkthrough](docs/approval-review.md). Every write requires human approval of the precise plan. Reconsider additional triage review if corrections become common.

D-002 uses Python 3.12, uv, Ruff, mypy, pytest and pre-commit. MaintainIQ already runs this stack locally. A pip and requirements.txt setup is initially smaller but would require another way to lock transitive dependencies. Revisit if the hand-off team has an established alternative.
