# experiments

Code for quick hypothesis checks. Rules are loose; quick-and-dirty code is fine.

- One hypothesis per folder `experiments/<YYYY-MM-DD>_<topic>/` with a `README.md`: hypothesis, how
  it was checked, conclusion.
- Import stand code from the dev-venv (`make venv`): `matsn_common`, service adapters, metrics from
  `matsn_eval.domain.metrics`. Metrics are computed with the same code as eval.
- Read data from `data/` (`matsn_common.config.data_paths()` with `MATSN_DATA_ROOT=./data`).
- What works moves into `src/` as an adapter behind an existing port and is run through `make eval`
  (ARCHITECTURE.md §8).

First planned experiments (ARCHITECTURE.md §10): article lengths in tokens for candidate models,
choosing an embedding model for Georgian.
