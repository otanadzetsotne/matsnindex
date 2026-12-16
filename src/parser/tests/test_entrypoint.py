import json

from matsn_parser import entrypoint
from matsn_parser.parser_principle import ParserPrinciple


def _setup(tmp_path, monkeypatch, html):
    raw = tmp_path / 'raw'
    raw.mkdir()
    (raw / 'doc__2026-12-16.html').write_text(html, encoding='utf-8')
    docs = tmp_path / 'docs'
    monkeypatch.setenv('PATH_DOCS', str(docs))
    monkeypatch.setenv('PATH_DOCS_CACHE', str(docs / 'cache.json'))
    return raw, docs


def test_parse_saves_json_and_uses_cache(tmp_path, monkeypatch, capsys, html):
    raw, docs = _setup(tmp_path, monkeypatch, html)

    assert entrypoint.main([str(raw)]) == 0
    assert 'parsed 1, from cache 0' in capsys.readouterr().out
    doc = json.loads((docs / 'doc__2026-12-16.json').read_text(encoding='utf-8'))
    assert doc['meta']['document_number'] == '123'
    cache = json.loads((docs / 'cache.json').read_text(encoding='utf-8'))
    assert cache == {doc['html_cache']: 'doc__2026-12-16.json'}

    assert entrypoint.main([str(raw)]) == 0
    assert 'parsed 0, from cache 1' in capsys.readouterr().out


def test_version_bump_and_missing_json_reparse(tmp_path, monkeypatch, capsys, html):
    raw, docs = _setup(tmp_path, monkeypatch, html)
    entrypoint.main([str(raw)])

    (docs / 'doc__2026-12-16.json').unlink()
    entrypoint.main([str(raw)])
    assert 'parsed 1, from cache 0' in capsys.readouterr().out.splitlines()[-1]

    monkeypatch.setattr(entrypoint, 'ParserPrinciple', lambda: ParserPrinciple('9.9.9'))
    entrypoint.main([str(raw)])
    assert 'parsed 1, from cache 0' in capsys.readouterr().out
    assert len(json.loads((docs / 'cache.json').read_text(encoding='utf-8'))) == 2


def test_bad_html_counts_as_failed(tmp_path, monkeypatch, capsys, html):
    raw, _ = _setup(tmp_path, monkeypatch, html)
    (raw / 'bad.html').write_text('<html></html>', encoding='utf-8')
    assert entrypoint.main([str(raw)]) == 1
    assert 'failed 1' in capsys.readouterr().out
