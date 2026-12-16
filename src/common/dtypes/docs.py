from __future__ import annotations

import json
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
    meta: dict[MetaKey, str] = field(default_factory=dict)
    nodes: list[Node] = field(default_factory=list)  # top-level nodes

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
