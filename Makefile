# Stand commands. Docker variants have no prefix; dev-venv variants use the local- prefix.
SHELL := /bin/bash
SERVICES := common scraper parser chunker indexer embedder rag backend frontend eval
VENV := .venv
PY := $(VENV)/bin/python
export GIT_SHA := $(shell git rev-parse HEAD 2>/dev/null || echo unknown)

CHUNKER_CONFIG ?= configs/chunker/default.json
ANALYZER ?= standard
ALIAS ?= chunks
SET ?= manual_v1
PIPELINE ?= configs/pipelines/bm25.json
K ?= 10
EMBEDDING_MODEL_ID ?= fake/hash

# For local-*: host paths and addresses
LOCAL_ENV := MATSN_DATA_ROOT=./data MATSN_REPORTS_ROOT=./reports \
	SEARCH_URL=http://localhost:9200 EMBEDDER_URL=http://localhost:8001 \
	RAG_URL=http://localhost:8002 BACKEND_URL=http://localhost:8003 \
	EMBEDDING_MODEL_ID=$(EMBEDDING_MODEL_ID)

.PHONY: help venv test accept up down build logs scrape parse chunk index eval \
	local-scrape local-parse local-chunk local-index local-eval \
	local-embedder local-rag local-backend local-frontend exp-principle

help:
	@grep -E '^[a-z-]+:' Makefile | cut -d: -f1

# ---------- dev-venv ----------
venv:
	uv venv --python 3.12 $(VENV)
	uv pip install --python $(PY) pytest $(foreach s,$(SERVICES),-e src/$(s))

test:
	$(VENV)/bin/pytest -q

accept:
	MATSN_DATA_ROOT=./data $(VENV)/bin/pytest -q -m acceptance

# ---------- docker ----------
.env:
	cp .env.example .env

build: .env
	docker compose --profile jobs build

up: .env
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

scrape: .env
	docker compose run --rm scraper
parse: .env
	docker compose run --rm parser matsn-parser
chunk: .env
	docker compose run --rm chunker matsn-chunker --config /$(CHUNKER_CONFIG)
index: .env
	docker compose run --rm indexer matsn-indexer --chunk-set $(CHUNK_SET) --model-id $(EMBEDDING_MODEL_ID) --analyzer $(ANALYZER) --alias $(ALIAS)
eval: .env
	docker compose run --rm eval matsn-eval run --set $(SET) --pipeline /$(PIPELINE) --k $(K)

# ---------- dev-venv (no image rebuild) ----------
local-scrape:
	$(LOCAL_ENV) $(VENV)/bin/matsn-scraper
local-parse:
	$(LOCAL_ENV) $(VENV)/bin/matsn-parser
local-chunk:
	$(LOCAL_ENV) $(VENV)/bin/matsn-chunker --config $(CHUNKER_CONFIG)
local-index:
	$(LOCAL_ENV) $(VENV)/bin/matsn-indexer --chunk-set $(CHUNK_SET) --model-id $(EMBEDDING_MODEL_ID) --analyzer $(ANALYZER) --alias $(ALIAS)
local-eval:
	$(LOCAL_ENV) $(VENV)/bin/matsn-eval run --set $(SET) --pipeline $(PIPELINE) --k $(K)
local-embedder:
	$(LOCAL_ENV) $(VENV)/bin/uvicorn matsn_embedder.entrypoint:app --port 8001
local-rag:
	$(LOCAL_ENV) $(VENV)/bin/uvicorn matsn_rag.entrypoint:app --port 8002
local-backend:
	$(LOCAL_ENV) $(VENV)/bin/uvicorn matsn_backend.entrypoint:app --port 8003
local-frontend:
	$(LOCAL_ENV) $(VENV)/bin/uvicorn matsn_frontend.entrypoint:app --port 8080

# ---------- experiments ----------
# Experiments are plain scripts, not installed packages: put src on the path so `common` resolves.
# Paths in the script are relative to the repo root, so run from here.
exp-principle:
	PYTHONPATH=src $(PY) experiments/parsers/principle_parser.py
