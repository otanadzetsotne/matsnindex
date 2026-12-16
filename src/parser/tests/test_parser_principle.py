import json

import pytest

from matsn_parser.common import VERSION
from matsn_parser.parser_principle import ParserPrinciple


def _parser(html: str, version: str = VERSION) -> ParserPrinciple:
    parser = ParserPrinciple(version)
    parser.prepare_html(html)
    return parser


def test_parse_builds_tree_meta_and_outputs(html):
    doc = _parser(html).parse()

    assert doc.meta == {'document_number': '123', 'title': 'კოდექსი'}
    assert [n.text for n in doc.nodes] == ['თავი I', 'თავი II']
    ch1 = doc.nodes[0]
    assert [a.text for a in ch1.children] == ['მუხლი 1. სათაური', 'მუხლი 2.']
    art1, art2 = ch1.children
    assert art1.parent is ch1
    assert [(n.kind, n.text) for n in art1.children] == [('subpoint', 'ა) ერთი'), ('subpoint', 'ბ) ორი')]
    assert all(n.parent is art1 for n in art1.children)
    assert art2.children[0].parent is art2

    data = json.loads(doc.to_json())
    assert data['nodes'][0]['children'][0]['text'] == 'მუხლი 1. სათაური'
    assert 'parent' not in data['nodes'][0]

    md = doc.to_markdown()
    assert md.startswith('# Meta\ndocument_number: 123\ntitle: კოდექსი\n# Content\n## თავი I\n### მუხლი 1. სათაური\nა) ერთი\nბ) ორი\n')


def test_default_version_from_common():
    assert ParserPrinciple().version == VERSION


def test_hash_depends_on_version_and_html_and_matches_document(html):
    a = _parser(html, 'a')
    assert a.get_hash() != _parser(html, 'b').get_hash()
    assert a.get_hash() != _parser(html + ' ', 'a').get_hash()
    assert a.parse().html_cache == a.get_hash()


def test_hash_and_parse_require_prepared_html():
    parser = ParserPrinciple()
    with pytest.raises(RuntimeError):
        parser.get_hash()
    with pytest.raises(RuntimeError):
        parser.parse()
