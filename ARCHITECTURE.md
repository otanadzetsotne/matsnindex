# matsnindex — stand architecture

A learning stand for studying RAG systems on a corpus of Georgian legal codes (matsne.gov.ge).
This is **not a production service**. The architecture targets experiments, comparing approaches,
reproducible measurements and inspecting intermediate data. Load, fault tolerance and security are
out of scope.

Status: v6, fixed on 2026-12-10 after 4 rounds of independent review.

## 1. Stand goals

- Go through the full RAG cycle: data → parsing → chunking → embeddings → index → retrieval →
  rerank → generation → evaluation.
- Change **one** pipeline parameter at a time: chunker, embedding model, analyzer, retriever, fusion,
  reranker or LLM. Then measure the effect on a fixed eval set and compare runs.
- See intermediate results at every step: chunks, candidates of each retriever, fusion, rerank.
- Check hypotheses quickly in `experiments/` with the same code as in `src/`, and move what works
  into `src/` as an adapter.

Non-goals: scaling, authorization, HA, CI/CD (maybe later).

## 2. Big picture

```
            OFFLINE (jobs: start and finish)
 ┌───────────┐  raw/*.html  ┌────────┐ parsed/*.json ┌──────────┐ chunks/<chunk_set>/ ┌─────────┐
 │ scraper   │─────────────▶│ parser │──────────────▶│ chunker  │────────────────────▶│ indexer │
 │ (stub)    │              └────────┘               └──────────┘                     └────┬────┘
 └───────────┘                                                          /embed (document)  │ bulk
      ▲ HTML is placed by hand                                 ┌──────────┐◀───────────────┤
                                                               │ embedder │                ▼
            ONLINE (services: always running)                  └──────────┘      ┌───────────────┐
                                                                    ▲ /embed     │ search engine │
 ┌──────────┐ HTTP ┌─────────┐ HTTP ┌───────────────────────────────┴──┐ query  │ BM25 + kNN    │
 │ frontend │─────▶│ backend │─────▶│ rag                               │───────▶│ versioned     │
 └──────────┘      └─────────┘      │ retrievers → fusion → rerank → LLM│        │ indexes       │
                                    └──────┬────────────────────────────┘        └───────────────┘
                                           │ LLMPort (API or local)
                                           ▼
                                      ┌─────────┐
                                      │   llm   │
                                      └─────────┘
 ┌──────┐  HTTP: /config, /retrieve?debug, /answer  (black box + explicit pipeline)
 │ eval │──────────────▶ rag            → reports/<run_id>/
 └──────┘
```

| Component | Type | Own folder in `src/` | Why separate |
|---|---|---|---|
| scraper | job, stub | yes | the "where data comes from" boundary. Downloads nothing: HTML is placed by hand |
| parser | job | yes | HTML → structured JSON |
| chunker | job | yes | the main subject of experiments. Chunks can be inspected before indexing |
| indexer | job | yes | chunk embedding, cache, writing to the search engine |
| embedder | service | yes | one embedding implementation for corpus and queries. Models are selected by `model_id` |
| search engine | service | `src/search_engine/`: Dockerfile only | `FROM elasticsearch` + the `analysis-icu` plugin. BM25, vectors and metadata in one place |
| rag | service | yes | retrievers → fusion → rerank → generate |
| backend | service | yes | API for the frontend, home of future auth |
| frontend | service | yes | UI |
| llm (local) | service, optional | no (ready-made image) | local model instead of an API |
| eval | job | yes | metrics, reports, run comparison |

## 3. Data and contracts between stages

Jobs exchange data via files in the shared `data/` volume. Contracts are pydantic models in `common`.

```
data/
  raw/<doc_id>__<edition_date>.html     # placed by hand, source of truth
  parsed/<doc_id>__<edition_date>.json  # Document
  chunks/<chunk_set>/*.jsonl            # Chunk; chunk_set = <chunker_version>-<chunker_config_hash>
  chunks/<chunk_set>/manifest.json      # chunker config, versions, length stats
  cache/embeddings/<model_slug>.sqlite  # embedding cache, owned by indexer
  eval/<set_name>.jsonl                 # eval sets (EvalItem)
reports/<run_id>/                       # eval results
```

`data/` and `reports/` stay out of git: matsne HTML and derived data are not committed.
Only `data/eval/` with hand-written questions goes into git.

### Identifiers

- `doc_id` is the document id on matsne. `edition_date` is the edition date (consolidated version).
  Two editions of the same code are different files.
- An article is uniquely identified by the pair `(doc_id, article_number)`: article numbers repeat
  across codes.
- **Edition rule: one `chunk_set` (and therefore one index) contains exactly one edition of each
  code.** The `{doc_id: edition_date}` map is part of the chunker config and of
  `chunker_config_hash`. Different editions do not compete in top-k and are not merged during
  deduplication. Comparing editions means comparing indexes.

### Models (`common/contracts`)

- **Document**: `schema_version`, `doc_id`, `edition_date`, `title`, `document_type`, `source_url`,
  `raw_hash`, `parser_version`, matsne header fields (`document_type`, `document_number`, `adoption_date`,
  `publication_source`, `registration_code`, `issuer`; `title` is the header's document name),
  `nodes` — a tree of
  `{kind: chapter|article|part|point, number, title, text, children}`.
- **Chunk**: `chunk_id`, `doc_id`, `edition_date`, `article_number`, `path`
  (e.g. `["chapter 3", "article 172", "part 2"]`), `text`, `text_for_embedding`
  (text + context header), `text_hash`, `chunk_set`.
- **EmbedRequest**: `model_id`, `input_type: query|document`, `texts`.
  Model prefixes and instructions (e.g. `query:` / `passage:`) are added by the model adapter, not by
  the caller.
- **EmbedResponse**: `model_id` (with revision), `dims`, `normalized`, `similarity`,
  `preprocessing_hash`, `vectors`, `truncated: list[bool]` (per text: whether the model cut it at
  `max_seq_len`).
- **ModelInfo** (`GET /models/{model_id}` on the embedder): `revision`, `dims`, `similarity`,
  `normalized`, `max_seq_len`, `preprocessing_hash`. `preprocessing_hash` is a hash of the full
  model adapter config, **independent of `input_type`**: both prefixes or instructions, normalize,
  max_seq_len, pooling. The indexer reads ModelInfo before embedding and builds the cache key and the
  index mapping from it.
- **PipelineConfig**: `index`, `retrievers` (bm25 / knn / exact / native_hybrid),
  `k_per_retriever`, `fusion` (`rrf`, `rrf_k`), `rerank_candidates` (how many post-fusion candidates
  go to rerank), `rerank` (model or `none`), `top_k`, `llm` (model, temperature, prompt_version),
  `filters`.
- **RetrieveRequest/Response**: `query`, `pipeline?: PipelineConfig`, `debug: bool`.
  The response contains the final chunks, the **effective pipeline** (env defaults + request
  overrides), the real index name and its `_meta`. With `debug`, also the stages (see §6).
- **AnswerRequest/Response**: the same, plus an answer with citations (`chunk_id`, `doc_id`,
  `article_number`, `path`).
- **EvalItem**: `id`, `question`, `lang`, `expected: [{doc_id, edition_date, article_number, part?}]`,
  `source: manual|synthetic`.

### Chunking

Chunking is recursive and follows the document structure: article → part → point. Text is split by
tokens only when a piece does not fit into `max_tokens`. Every chunk carries its path in the
hierarchy and a context header, so that "part 3" knows its article.

The limit is set explicitly in the chunker config: `max_tokens` and `tokenizer_id`. The embedder
model's tokenizer is not hardwired into the chunker, so chunks do not depend on which model the
embedder currently runs. The parameters (`max_tokens`, `tokenizer_id`, `overlap`, header template) are
part of `chunker_config_hash`. If a model with a different tokenizer cuts text more aggressively, that
is a separate `chunk_set`, not a hidden side effect.

## 4. Search engine

Choice: **Elasticsearch**, because it is more in demand in job postings.
Per Sumble data for 2025-10…2026-08, ES has about 48.7k postings, OpenSearch about 13.1k
([ES](https://sumble.com/tech/elasticsearch), [OpenSearch](https://sumble.com/tech/opensearch)).
The gap is narrowing. No separate statistics for ML/RAG postings were found.

**License.** According to an Elastic employee on the
[forum](https://discuss.elastic.co/t/use-of-retrievers-in-the-search-api/379145), the RRF retriever and
the linear retriever require an Enterprise license and return 403 on Basic (not checked against the
subscription matrix). This does not affect the stand: the main fusion is done in rag code (§6). The
`native_hybrid` adapter on Basic is `query` + `knn` in one request (linear score sum) or a trial
license.

- **Why not FAISS.** The index lives in process memory, with no metadata or filters. Storage and
  consistency with a DB would have to be written by hand.
- **Why not a pure vector DB.** Legal queries contain many exact matches ("article 172", terms), so
  BM25 is needed. A BM25 + kNN hybrid is simpler to keep in one engine.

**Index fields:**
- `text` — BM25 with the analyzer from the config;
- `title_path` — headings and path, a separate BM25 field with boost;
- `embedding` — dense / knn vector; `dims` and `similarity` come from `EmbedResponse`, never typed by
  hand;
- metadata for filters and exact lookup: `doc_id`, `edition_date`, `document_type`, `article_number`,
  `path`.

**Index versions:**
- Index name: `chunks-<chunk_set>-<model_slug>-<analyzer>-<hash8>`, where `hash8` is a hash of the
  full `_meta`. The name is lowercase and has no `/`, so `model_id` is turned into a slug. If an
  index with that name already exists, the indexer leaves it alone and says so (`--force` recreates).
- The mapping `_meta` stores the full values: `model_id` with revision, `dims`, `similarity`,
  `preprocessing_hash`, `chunk_set`, `chunker_config`, `editions`, `analyzer`, `truncated_count`,
  indexer git sha, `git_dirty` and the `git diff` hash.
- The `chunks` alias points to the default index. Switching the alias is atomic. Old indexes remain
  and can be addressed explicitly via `pipeline.index`.

**Georgian.** ES has no built-in Georgian language analyzer (checked against the
[list of language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer)).
The analyzer is an index parameter. Candidates to compare: `standard`, `icu_tokenizer`, n-gram.
`icu_tokenizer` requires the
[analysis-icu](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu) plugin, which
is not part of the official image, so it is installed in a thin Dockerfile.

## 5. Reindexing and cache

Logically it is always "rebuild everything". In practice the rebuild is incremental thanks to caching:

| Stage | Cache key | Invalidated when |
|---|---|---|
| parse | `raw_hash` + `parser_version` | the HTML or the parser changes |
| chunk | `Document` hash (parse result) + `chunker_config_hash` | the document, parser or chunker config changes |
| embed | `text_hash(text_for_embedding)` + `model_id@revision` + `input_type` + `preprocessing_hash` | the chunk text, model or preprocessing changes |

The embedding cache is owned by the indexer: one SQLite file per model. The key is built from
ModelInfo (`GET /models/{model_id}`), so the embedder is called only on cache misses.
The `truncated` flag is stored in the cache record next to the vector. `truncated_count` in the
`manifest` and `_meta` is computed by the indexer over all chunks of the index, not per embedder call,
so the value does not depend on the cache state. Without this, chunk tails silently fail to reach the
vector and conclusions about chunkers get distorted.

## 6. Online request path

1. frontend → backend `POST /ask`.
2. backend → rag `POST /answer`, default pipeline.
3. rag runs the pipeline: env defaults, overridden by `pipeline` from the request.
   1. **Retrievers** run independently, each with its own `k_per_retriever` candidates:
      - `bm25` — over `text` and `title_path`;
      - `knn` — query vector from the embedder, `input_type=query`;
      - `exact` — filter by `doc_id` + `article_number` when the query references an article;
      - `native_hybrid` — engine-side hybrid, a separate adapter for comparison.
   2. **Fusion**: RRF in rag code with an explicit `rrf_k`. This keeps the mechanism visible and
      independent of the engine's license features.
   3. **Rerank**: the first `rerank_candidates` after fusion → cross-encoder or `none` → `top_k`.
   4. **Generate**: LLMPort, a prompt with the chunks and a requirement to cite the article.
4. The answer with citations goes back.

**rag endpoints:**
- `POST /retrieve` — retrieval only, no LLM. With `debug=true` it returns each stage separately:
  candidates of each retriever (`chunk_id`, score, rank), the fusion result, the rerank result and the
  time of each stage.
- `POST /answer` — retrieval + generation. With `debug=true` it also returns the prompt.
- `GET /config` — the default config: the real index name behind the alias, the index `_meta`,
  models, versions, git sha.

**Index/model compatibility.** The query model is not chosen separately; the index defines it.
rag takes `model_id@revision` from the `_meta` of the selected index and calls `/embed` with that
`model_id`. It then compares `model_id@revision`, `dims` and `preprocessing_hash` from the response
with `_meta`. On mismatch it returns a clear 422 error and does not crash.
The embedder serves several models by `model_id`, so comparing models needs no restart.

## 7. Evaluation (eval)

Eval is a job. It talks to rag only over HTTP, sets `pipeline` explicitly and writes to the report the
config **returned by rag** (effective pipeline, index name and `_meta` from every rag response), not
its own.

**Retrieval metrics:**
- **Article level** (primary): results are deduplicated to `(doc_id, article_number)`, then recall@k
  and MRR are computed. Here k is the number of unique articles after deduplication. Eval requests
  results with headroom (`top_k` = k × `overfetch`, default 5) and cuts to k unique articles after
  deduplication. `rerank_candidates` and `k_per_retriever` remain experiment parameters. If
  `rerank_candidates < top_k` or the retrievers do not return enough candidates, eval fails with an
  error instead of silently replacing parameters. If there are fewer than k unique articles, this is
  recorded in `per_query.jsonl`. This makes it fair to compare chunkers of different granularity.
- **Chunk level** (auxiliary): recall@k over chunks and the share of "extra" chunks of the same article
  in the results.
- Per-stage breakdown from `debug`: recall of each retriever, after fusion and after rerank.

**Answer metrics:** faithfulness and citation correctness, i.e. the cited article is in `expected`.
Assessed via LLM-as-judge and/or manual labeling. The judge is a model different from the generator,
or at least explicitly pinned. `temperature=0`.

**Reproducibility.** Every run creates `reports/<run_id>/`, where
`run_id = <YYYY-MM-DD>_<HHMMSS>-<hash8>`. `hash8` is computed from the full manifest: the config
returned by rag, the index `_meta`, the eval set hash, git sha, `git_dirty` and the `git diff` hash. A
repeated run of the same config gets a new folder, while an identical `hash8` shows the config is the
same. Eval never overwrites an existing folder.
- `manifest.json` — pipeline, real index name and its `_meta`, eval set hash and name, git sha,
  models (generator, judge, embedder) with revisions, prompt versions, temperature and seed;
- `metrics.json` — summary metrics;
- `per_query.jsonl` — per question: stages from `debug`, the answer, scores. This is the data for
  error analysis.

A row is also appended to the shared `reports/runs.csv`. Runs on uncommitted code are marked `dirty`.

**Subcommands:**
- `eval run` — run a set;
- `eval compare <run_a> <run_b>` — metrics table and the questions where the runs diverged;
- `eval generate` — synthetic questions into `data/eval/` (`source: synthetic`). They are reviewed by
  hand before use.

Eval checks every `(doc_id, edition_date)` pair in `expected` against the index `_meta.editions`.
Mismatching questions are skipped and listed separately in the report.

Metrics live in an importable module of the eval package, so `experiments/` compute them with the
same code.

## 8. Service internals (hexagonal)

Inside each service:
- `domain/` — logic without I/O;
- `ports/` — interfaces this service needs;
- `adapters/` — implementations;
- `entrypoint` — CLI for a job, HTTP for a service.

Ports are defined in the consuming service. `common` holds only shared DTOs, contracts and config
utilities, no business logic.

| Port | Where | Adapters |
|---|---|---|
| `DocumentSource` | parser | `LocalDirSource` (now), `MatsneHttpSource` (stub) |
| `Chunker` | chunker | `RecursiveStructuralChunker`, others for comparison |
| `Tokenizer` | chunker | by `tokenizer_id` |
| `EmbeddingModel` | embedder | various models. The adapter knows the query/document prefixes |
| `EmbeddingCache` | indexer | SQLite |
| `SearchIndex` | indexer, rag | Elasticsearch |
| `Retriever` | rag | bm25, knn, exact, native_hybrid |
| `Fusion` | rag | RRF, none |
| `Reranker` | rag | cross-encoder, none |
| `LLM` | rag, eval | API provider, local model |

### Path from `experiments/` to `src/`

1. Every `src/<svc>/` is an installable package. One dev-venv on the host:
   `pip install -e src/common -e src/chunker -e src/rag -e src/eval …`.
   Notebooks import the same adapters and metrics.
2. A hypothesis is checked in `experiments/<YYYY-MM-DD>_<topic>/` any way you like; quick-and-dirty
   code is fine there.
3. What works becomes an adapter behind an existing port in `src/`, is run through `eval run`, and the
   report is compared with the baseline via `eval compare`.

Jobs can be run locally from the dev-venv with the same paths via env, without rebuilding images.

## 9. Repository layout and running

```
matsnindex/
  ARCHITECTURE.md
  README.md
  compose.yaml            # all services; jobs under the "jobs" profile
  .env.example            # in git; .env is not
  Makefile or sh/         # up, down, parse, chunk, index, eval, compare
  src/
    common/               # package: contracts, config
    scraper/  parser/  chunker/  indexer/  embedder/  rag/  backend/  frontend/  eval/
    search_engine/        # Dockerfile only: elasticsearch + analysis-icu
      (each has: Dockerfile, README.md, pyproject.toml, src/, tests/)
  experiments/            # free-form code for hypotheses
  data/                   # volume, outside git (except data/eval/)
  reports/                # outside git
```

**Config:**
- One `.env` per stand. It holds host paths (`DIR_DATA=./data`), service addresses
  (`EMBEDDER_URL`, `LLM_URL`, `SEARCH_URL`), the LLM key, the default pipeline.
- Inside containers the paths are fixed (`/data/raw`, `/data/parsed`, …) and mounted from
  `DIR_DATA`.
- The LLM key is visible to all services. This is a deliberate simplification for the stand.

**Running:**
- `docker compose up -d` — start services;
- `docker compose run --rm <job>` — run a job;
- `--profile` — extra instances (e.g. a local llm).

**macOS and accelerators.** Docker Desktop containers on a Mac apparently do not see MPS (not
verified). So a second mode is supported as standard: embedder, reranker and llm run natively on the
host — embedder and llm as HTTP services, and rag entirely from the dev-venv, because the reranker
lives inside rag as an in-process adapter. Services in compose reach them via
`http://host.docker.internal:<port>` (set in `EMBEDDER_URL`, `LLM_URL`, `RAG_URL`). The Docker
variant is for Linux/GPU and for models that run fine on CPU.

## 10. Build order (vertical slice)

1. One code: raw → parser → chunker. Inspect chunks and `manifest.json` by eye. In `experiments/`,
   measure article lengths in tokens for candidate models.
2. embedder + indexer + search engine → `rag /retrieve?debug`, `/config`.
3. eval: 20 hand-written questions (`EvalItem`). Compare article-level recall@k for bm25, knn and
   bm25+knn+RRF, plus 2–3 analyzers. Add `eval compare`.
4. reranker, then LLM and `/answer`, answer metrics.
5. backend + frontend.

## 11. Later (out of v1)

Some mechanisms are described upfront but are not part of the first version. Add them when needed:
- the `native_hybrid` adapter;
- `eval generate` (synthetic questions);
- chunk-level metrics;
- `reports/runs.csv` and `eval compare` as a table. In v1, `metrics.json` and `diff` are enough;
- `git_dirty` and the `git diff` hash. In v1, git sha only;
- LLM-as-judge. In v1, citations are checked by hand;
- native macOS mode. Details are written after the first real speed measurement.

## 12. Language decisions

- **Query language is Georgian**, same as the corpus (decided 2026-12-10). No query translation is
  needed; BM25 and kNN are compared in the same language. The eval set is written in Georgian,
  `EvalItem.lang = "ka"`.

## 13. Open questions

- The embedding model for Georgian is chosen in `experiments/`.
