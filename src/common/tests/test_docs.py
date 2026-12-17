import pytest

from common.dtypes.docs import Document, Node


def _node(kind, text, *children):
    node = Node(kind, text)
    for child in children:
        node.add_child(child)
    return node


def test_iter_yields_nodes_in_document_order():
    doc = Document('v', 'h', nodes=[
        _node(
            'chapter', 'ch1',
            _node('article', 'a1', _node('point', 'p1', _node('subpoint', 's1')), _node('point', 'p2')),
            _node('article', 'a2'),
        ),
        _node('chapter', 'ch2', _node('article', 'a3')),
    ])

    expected = ['ch1', 'a1', 'p1', 's1', 'p2', 'a2', 'ch2', 'a3']
    assert [n.text for n in doc] == expected
    # Each iteration starts over.
    assert [n.text for n in doc] == expected


def test_iter_empty_document():
    assert list(Document('v', 'h')) == []


def test_json_round_trip_restores_tree_and_parents():
    doc = Document('v', 'h', meta={'title': 'კოდექსი'}, nodes=[
        _node('chapter', 'თავი I', _node('article', 'a1', _node('point', 'p1'))),
    ])
    doc.nodes[0].cache = 'c'

    loaded = Document.from_json(doc.to_json(indent=2))

    assert loaded.to_dict() == doc.to_dict()
    chapter, article, point = loaded
    assert chapter.parent is None
    assert article.parent is chapter
    assert point.parent is article


def test_from_dict_rejects_unknown_node_kind():
    data = Document('v', 'h', nodes=[Node('chapter', 'ch1')]).to_dict()
    data['nodes'][0]['kind'] = 'section'
    with pytest.raises(ValueError, match='section'):
        Document.from_dict(data)
