from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Literal, get_args

NodeKind = Literal[
    'chapter',
    'part',
    'article',
    'subarticle',
    'point',
    'subpoint',
]

MetaKey = Literal[
    'document_number',
    'adoption_date',
    'publication_source',
    'registration_code',
    'title',
    'issuer',
    'document_type',
]

DocumentMeta = dict[MetaKey, str]

# Hierarchy depth of each kind: the order of NodeKind, top level first.
NODE_KIND_RANK: dict[NodeKind, int] = {kind: i for i, kind in enumerate(get_args(NodeKind))}

MARKDOWN_PREFIX: dict[NodeKind, str] = {
    'chapter': '## ',
    'part': '### ',
    'article': '#### ',
    'subarticle': '##### ',
    'point': '###### ',
    'subpoint': '',
}


@dataclass(eq=False)
class Node:
    kind: NodeKind
    text: str
    cache: str = ''  # text + parser version
    # Back-reference for tree navigation; not serialized to avoid a cycle.
    parent: Node | None = field(default=None, repr=False)
    children: list[Node] = field(default_factory=list)

    def add_child(self, child: Node) -> None:
        child.parent = self
        self.children.append(child)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Node:
        """Inverse of to_dict; parent links are restored."""
        if data['kind'] not in NODE_KIND_RANK:
            raise ValueError(f'Unknown node kind: {data["kind"]!r}')
        node = cls(kind=data['kind'], text=data['text'], cache=data['cache'])
        for child in data['children']:
            node.add_child(cls.from_dict(child))
        return node

    def to_dict(self) -> dict[str, Any]:
        return {
            'kind': self.kind,
            'text': self.text,
            'cache': self.cache,
            'children': [c.to_dict() for c in self.children],
        }

    def to_markdown(self) -> str:
        lines = [MARKDOWN_PREFIX[self.kind] + self.text]
        lines.extend(c.to_markdown() for c in self.children)
        return '\n'.join(lines)


@dataclass(eq=False)
class Document:
    parser_version: str
    html_cache: str  # raw html + parser version
    meta: DocumentMeta = field(default_factory=dict)
    nodes: list[Node] = field(default_factory=list)  # top-level nodes

    def __iter__(self) -> Iterator[Node]:
        """Yield every node in document order: each parent before its children (pre-order)."""
        stack = list(reversed(self.nodes))
        while stack:
            node = stack.pop()
            yield node
            stack.extend(reversed(node.children))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Document:
        """Inverse of to_dict."""
        return cls(
            parser_version=data['parser_version'],
            html_cache=data['html_cache'],
            meta=dict(data['meta']),
            nodes=[Node.from_dict(n) for n in data['nodes']],
        )

    @classmethod
    def from_json(cls, text: str) -> Document:
        """Inverse of to_json; takes the JSON text, not a file path."""
        return cls.from_dict(json.loads(text))

    def to_dict(self) -> dict[str, Any]:
        return {
            'parser_version': self.parser_version,
            'html_cache': self.html_cache,
            'meta': dict(self.meta),
            'nodes': [n.to_dict() for n in self.nodes],
        }

    def to_json(self, **kwargs: Any) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kwargs)

    def to_markdown(self) -> str:
        meta = '\n'.join(f'{key}: {value}' for key, value in self.meta.items())
        content = '\n'.join(n.to_markdown() for n in self.nodes)
        return f'# Meta\n{meta}\n# Content\n{content}'
