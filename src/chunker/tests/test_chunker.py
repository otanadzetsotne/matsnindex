import pytest

from common.dtypes.docs import Document, Node
from matsn_chunker.chunker import Chunk, Chunker


def _chunk(**overrides) -> Chunk:
    fields = {
        'text': 'ტექსტი',
        'parent_context': ['p1', 'p2'],
        'parent_context_str': 'P1\nP2',
        'doc_hash': 'd',
        'node_hash': 'n',
        'chunker_version': '1',
        'chunk_size': 500,
    }
    return Chunk(**(fields | overrides))


def test_hash_is_stable():
    assert _chunk().hash == _chunk().hash


@pytest.mark.parametrize('overrides', [
    {'text': 'სხვა'},
    {'parent_context': ['p2', 'p1']},
    {'parent_context': ['p1p2']},
    {'parent_context': []},
    {'chunker_version': '2'},
])
def test_hash_depends_on_text_parents_and_version(overrides):
    assert _chunk(**overrides).hash != _chunk().hash


def _texts(text: str, chunk_size: int, overlap: int) -> list[str]:
    doc = Document('v', 'h', nodes=[Node('point', text)])
    return [c.text for c in Chunker(chunk_size, overlap).eat_document(doc).chunk_document()]


@pytest.mark.parametrize('text, chunk_size, overlap, expected', [
    # Ordinary overlap.
    ('aa bb cc dd', 8, 3, ['aa bb cc', 'cc dd']),
    # No overlap: the word that did not fit is not lost.
    ('aa bb cc dd', 5, 0, ['aa bb', 'cc dd']),
    # Word longer than the chunk: alone, and between ordinary words.
    ('abcdefghijkl', 5, 2, ['abcde', 'fghij', 'kl']),
    ('x abcdefghijkl y', 5, 2, ['x', 'abcde', 'fghij', 'kl y']),
    # Word of exactly the chunk size.
    ('x abcde y', 5, 3, ['x', 'abcde', 'y']),
    # The overlap does not fit together with the next word.
    ('aaaa bb cccccccc', 9, 4, ['aaaa bb', 'cccccccc']),
    # Fewer words before the crossing than the overlap asks for.
    ('a bbbbbbbb', 9, 5, ['a', 'bbbbbbbb']),
])
def test_chunk_text(text, chunk_size, overlap, expected):
    assert _texts(text, chunk_size, overlap) == expected


def test_parent_context_goes_from_top_level_down():
    chapter = Node('chapter', 'ch', cache='h1')
    article = Node('article', 'art', cache='h2')
    chapter.add_child(article)
    article.add_child(Node('point', 'aa bb', cache='h3'))
    doc = Document('v', 'h', nodes=[chapter, Node('chapter', 'alone', cache='h4')])

    chunks = Chunker(chunk_size=2, overlap=0).eat_document(doc).chunk_document()

    assert [(c.text, c.parent_context, c.parent_context_str) for c in chunks] == [
        ('aa', ['h1', 'h2'], 'ch\nart'),
        ('bb', ['h1', 'h2'], 'ch\nart'),
        ('al', [], ''),
        ('on', [], ''),
        ('e', [], ''),
    ]
