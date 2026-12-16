# 01. Parser and chunker: one code from HTML to chunks

First vertical slice (ARCHITECTURE.md §10, step 1). Place in the RAG frame:

```
raw HTML ──► [parser] ──► Document ──► [chunker] ──► Chunk ──► embedder → index → retrieval → LLM
              part A                    part B
```

Everything downstream finds exactly what these two stages kept. A lost article will never be found.
A part without an article number cannot be cited.

## Task

**Time:** part A — 1–1.5 h, part B — 1–1.5 h. Do them separately, in different sessions.

### Preparation (5 min)

1. Save the HTML of one code from matsne.gov.ge by hand to
   `data/raw/<doc_id>__<YYYY-MM-DD>.html`. `doc_id` is the document id from the URL, the date is the
   edition date.
2. Check that the article text is in the file itself: `grep -c "მუხლი" data/raw/*.html` should give
   many matches. If there are few, the page may load its text via a script. Then save it another way,
   e.g. "save as -> complete page".
3. `make venv` if you have not done it yet.

### Before coding: answer in writing under "My solution" (10 min)

1. Which hierarchy levels does your code have (კარი, თავი, მუხლი, ნაწილი, ქვეპუნქტი…) and how do you
   map them to `chapter | article | part | point`?
2. What do you do with articles that were repealed or lost force? Index them or not? How does that
   affect retrieval?
3. Where does the article text that comes before the first part live? Where is the article number?
4. Why does a chunk have separate `text` and `text_for_embedding`? What breaks if
   `text_for_embedding` has no context header?

### Part A — parser

Implement `parse_header` and `parse_nodes` in
[src/parser/src/matsn_parser/domain/html_parser.py](../src/parser/src/matsn_parser/domain/html_parser.py).
Everything else (source, cache, JSON writing) is already done.

**Criteria:**
- `make accept` — the tests in `src/parser/tests/test_acceptance.py` pass on your HTML:
  - valid tree shape;
  - articles are numbered and numbers are unique;
  - Georgian text is not lost (≥ 80% of the page text) and not duplicated (≤ 100%).
    If the page menu takes more than 20%, justify a different threshold (`PARSER_MIN_COVERAGE`) in
    your solution.
- `make local-parse` creates `data/parsed/<doc>.json`. Open it and compare 3 random articles with
  the site by eye.
- A repeated `make local-parse` prints "from cache 1". Bumping `PARSER_VERSION` makes the document
  get reprocessed.

### Part B — chunker

Implement `RecursiveStructuralChunker.chunk` in
[src/chunker/src/matsn_chunker/adapters/recursive_structural.py](../src/chunker/src/matsn_chunker/adapters/recursive_structural.py).
The tokenizer is `whitespace` for now; the real one comes with the embedding model choice.

**Criteria:**
- `make accept` — the tests in `src/chunker/tests/test_acceptance.py` pass. On a synthetic
  document they check:
  - the `max_tokens` limit including the header;
  - every word of the document lands in exactly one chunk;
  - an article that fits is one chunk;
  - parts that fit are not split;
  - a long article is split;
  - metadata, context header, stable and unique `chunk_id`.
- `make local-chunk` on your code. In `data/chunks/<chunk_set>/manifest.json` look at
  `token_length_stats` and answer in your solution:
  - how many chunks you got;
  - the p95 length;
  - how many articles had to be split by tokens, and why.
- A repeated `make local-chunk` takes the document from the cache. Changing `max_tokens` in the
  config creates a new `chunk_set`, and the old one stays.

**Out of scope:** embedder, index, HF tokenizer, overlap > 0.

### Hints

On request, step by step: question -> hint -> partial walkthrough -> solution.

## My solution

## Review (agent)

## Gaps and takeaways

---

## Stand check (agent, 2026-12-11)

- `make accept` on the stubs:
  - parser — 4 skipped, because there is no HTML in `data/raw`;
  - chunker — 8 errors `NotImplementedError: TODO(owner)`.

  The task reproduces.
- **The tests are satisfiable.** In a temporary folder outside the repository I wrote reference
  implementations: a simple parser for synthetic HTML (15 articles, a menu) and a recursive chunker.
  All 12 acceptance tests passed. The references were deleted; the repository contains no solution.
- **The tests catch typical bugs.** I injected two bugs and a test failed for each:
  - article text includes its parts' text -> `test_text_not_lost_and_not_duplicated` (ratio > 1);
  - limit ignores the header -> `test_no_chunk_exceeds_max_tokens`.
- `make test` (27 wiring tests) is unaffected; acceptance tests are excluded from it by a marker.
- **Not verified:**
  - the markup of a real matsne page: I did not download any HTML;
  - the 0.8 coverage threshold was tuned on synthetic data and may not fit a real page, which is why
    it is exposed as `PARSER_MIN_COVERAGE`.
