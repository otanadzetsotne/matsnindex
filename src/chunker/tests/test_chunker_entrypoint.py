import json

import pytest

from common.dtypes.docs import Document, Node
from matsn_chunker import entrypoint
from matsn_chunker.chunker import Chunker


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    docs, chunks = tmp_path / 'docs', tmp_path / 'chunks'
    docs.mkdir()
    chapter = Node('chapter', 'თავი I', cache='h1')
    chapter.add_child(Node('article', 'მუხლი 1', cache='h2'))
    chapter.add_child(Node('article', 'მუხლი 2', cache='h3'))
    (docs / 'doc.json').write_text(Document('v', 'h', nodes=[chapter]).to_json(), encoding='utf-8')
    (docs / 'cache.json').write_text('{"h": "doc.json"}', encoding='utf-8')
    monkeypatch.setenv('PATH_DOCS', str(docs))
    monkeypatch.setenv('PATH_DOCS_CACHE', str(docs / 'cache.json'))
    monkeypatch.setenv('PATH_CHUNKS', str(chunks))
    monkeypatch.setenv('PATH_CHUNKS_CACHE', str(chunks / 'cache.json'))
    return docs, chunks


def test_saves_chunks_as_jsonl_and_skips_parser_cache(dirs, capsys):
    _, chunks = dirs

    assert entrypoint.main([]) == 0
    assert 'chunked 1, from cache 0, failed 0' in capsys.readouterr().out
    assert sorted(p.name for p in chunks.iterdir()) == ['cache.json', 'doc.jsonl']

    raw = (chunks / 'doc.jsonl').read_text(encoding='utf-8')
    assert 'მუხლი 1' in raw
    rows = [json.loads(line) for line in raw.splitlines()]
    assert [(r['text'], r['node_hash'], r['parent_context'], r['doc_hash']) for r in rows] == [
        ('მუხლი 1', 'h2', ['h1'], 'h'),
        ('მუხლი 2', 'h3', ['h1'], 'h'),
    ]
    assert all(r['hash'] for r in rows)


def test_cache_follows_settings_and_file(dirs, monkeypatch, capsys):
    _, chunks = dirs

    def run(size):
        monkeypatch.setattr(entrypoint, 'Chunker', lambda: Chunker(chunk_size=size))
        assert entrypoint.main([]) == 0
        return capsys.readouterr().out.strip()

    fresh, hit = 'chunked 1, from cache 0, failed 0', 'chunked 0, from cache 1, failed 0'
    assert run(500) == fresh
    assert run(500) == hit
    assert run(5) == fresh
    # Back to the old settings: the file now holds other chunks, so it must be rebuilt.
    assert run(500) == fresh
    (chunks / 'doc.jsonl').unlink()
    assert run(500) == fresh


def test_bad_document_does_not_stop_the_batch(dirs, capsys):
    docs, chunks = dirs
    (docs / 'bad.json').write_text('{', encoding='utf-8')

    assert entrypoint.main([str(docs)]) == 1
    assert 'chunked 1, from cache 0, failed 1' in capsys.readouterr().out
    assert not (chunks / 'bad.jsonl').exists()


def test_no_documents(dirs, tmp_path):
    empty = tmp_path / 'empty'
    empty.mkdir()
    assert entrypoint.main([str(empty)]) == 1
