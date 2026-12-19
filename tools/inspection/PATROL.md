# Patrol

Run `python -B tools/inspection/repository.py` from the repository root for an authorized review of this workspace and its parent. For a narrower review use `python -B tools/inspection/patrol.py issue PATH` with a tracked directory or file. Add other tracked paths as needed.

Give a fresh worker only the generated assignment path. Each worker returns one record per assigned file. Separate observation, judgment and owner decision. Keep the original labels in evidence. Use the [design questions](../../docs/design-questions.yaml) and [requirement questions](../../docs/demand-question-bank.yaml) when applicable.

Reconcile the workspace review with `python -B tools/inspection/repository.py --verify SNAPSHOT`. Reconcile a scoped review with `python -B tools/inspection/patrol.py collect RUN`. Review changed files again.
