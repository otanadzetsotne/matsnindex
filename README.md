# matsnindex

A learning RAG stand over Georgian legal codes (matsne.gov.ge). Architecture: [ARCHITECTURE.md](ARCHITECTURE.md).
The stand downloads nothing: HTML is placed into `data/raw/` by hand.

## Quick start

```bash
make venv     # dev-venv (Python 3.12, uv), all packages in editable mode
make test     # wiring tests
make accept   # task acceptance tests
make up       # docker: search, embedder, rag, backend, frontend (UI: http://localhost:8080)
```

Data chain (jobs): `make scrape` -> `make parse` -> `make chunk` -> `make index CHUNK_SET=...` -> `make eval SET=...`.
Every job also has a `local-*` variant that runs from the dev-venv without rebuilding images.

## What is done and what you write

The wiring is done: contracts (`src/common`), ports, HTTP and CLI entrypoints, caches, index
versioning, aliases, debug stages, model/index compatibility check, eval reports, compose.
The RAG logic is left as `NotImplementedError("TODO(owner): ...")` stubs. While a stage is not
implemented, rag answers `501` and names it.

| Slice step (§10) | What to implement | File |
|---|---|---|
| 1 | code HTML parsing | `src/parser/src/matsn_parser/domain/html_parser.py` |
| 1 | recursive structural chunker, HF tokenizer | `src/chunker/src/matsn_chunker/adapters/` |
| 2 | real embedding model | `src/embedder/src/matsn_embedder/adapters/sentence_transformer.py` |
| 2 | index settings / analyzers / mappings | `src/indexer/src/matsn_indexer/domain/mapping.py` |
| 2 | bm25 / knn / exact queries | `src/rag/src/matsn_rag/adapters/retrievers.py` |
| 3 | recall@k, MRR, article deduplication | `src/eval/src/matsn_eval/domain/metrics.py` |
| 3 | RRF | `src/rag/src/matsn_rag/adapters/fusion.py` |
| 4 | cross-encoder, LLM, prompt, citations | `src/rag/src/matsn_rag/adapters/{rerankers,llm}.py`, `domain/prompt.py` |

Fakes for wiring checks: the `fake/hash` model in the embedder (meaningless vectors), `EchoLLM` in rag,
`WhitespaceTokenizer` in the chunker. They are not suitable for experiments.

## What was verified (2026-12-11)

- `make venv` on Python 3.12.10 via uv. Versions: pydantic 2.14.4, fastapi 0.167.0, uvicorn 0.56.0,
  httpx 0.29.0, elasticsearch-py 9.6.1, pytest 9.2.0.
- `make test`: 27 tests pass. They cover contracts and hashes, edition selection in the chunker, the
  SQLite cache and index naming, the embedder (`fake/hash`: query and document give different vectors
  with the same `preprocessing_hash`, the truncated flag), rag orchestration on a fake backend (order,
  debug stages, `422` for `rerank_candidates < top_k` and for an index model mismatch, `501` on the
  bm25 stub), the backend proxy, and the overfetch and edition checks in eval.
- Services were started from the dev-venv (`make local-embedder/-rag/-backend/-frontend`):
  - `GET /models/fake/hash` responds;
  - the frontend -> backend -> rag chain reaches rag and returns `503 search_unavailable` because
    Elasticsearch was not running;
  - `make local-scrape` sees the HTML in `data/raw`;
  - `make local-parse` fails on `TODO(owner): parse_header`, as intended.
- **Not verified:** Docker is not installed on this machine, so `docker compose`, the Dockerfiles and
  the Elasticsearch 9.5.5 + analysis-icu image were not built. After installing Docker, run
  `make build && make up` and `curl localhost:9200`.
