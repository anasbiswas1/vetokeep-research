# vetokeep-research

Late vetoes: certified deadlines and backup authority for multi-agent LLM review.

Several LLM reviewers check a document before it leaves an organisation. Privacy and compliance specialists hold the
veto but are slow, so systems that stop waiting can release a document whose specialist was about to reject it, and
an attacker who slows the specialist can make that happen on purpose. VetoKeep defers at certified deadlines and
lets a quick backup speak for a late specialist only where the data certify that the backup rarely approves what
the specialist rejects.

## Layout

- `src/` code: suite, policy and prompts, decision engine, calibration and certificate, replay, attacks, statistics
- `tests/` CPU tests, including the exhaustive check of Theorem 1
- `notebooks/` numbered notebooks; each ends with the standard commit cell
- `suite_data/` generated documents
- `reports/` outputs of the notebooks
- `docs/` plan v2 and amendments
- `tools/commit_cell.py` the single commit step

## Notebooks

| Notebook | What it does | Hardware |
|---|---|---|
| 00 | Setup, outbox suite, prompts, decision engine, Theorem 1 check, certificate sizes, stand-in dry run | CPU, no model calls |

## Licence

MIT
