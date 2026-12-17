from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Optional
from common.dtypes.docs import Document, Node, DocumentMeta

chunk_size = 500
overlap = 100
chunker_version = '0.0.3'


def _hash(*parts: str) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(part.encode('utf-8'))
        h.update(b'\0')  # separator, so shifting text between parts changes the hash
    return h.hexdigest()


@dataclass(eq=False)
class Chunk:
    text: str
    parent_context: list[str]  # list of node hashes
    parent_context_str: str  # texts of the same nodes, top level first, one per line
    doc_hash: str
    node_hash: str
    chunker_version: str
    chunk_size: int

    hash: str = field(init=False)

    def __post_init__(self) -> None:
        self.hash = _hash(self.text, *self.parent_context, self.chunker_version)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, **kwargs: Any) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kwargs)


class Chunker:
    _doc: Document

    def __init__(self, chunk_size: int = chunk_size, overlap: int = overlap, chunker_version: str = chunker_version) -> None:
        self._chunk_size = chunk_size
        self._overlap = overlap
        self._chunker_version = chunker_version

    def eat_document(self, doc: Document) -> Chunker:
        self._doc = doc
        return self

    def get_hash(self) -> str:
        """Cache key of the current document for this chunker version and settings."""
        return _hash(self._doc.html_cache, self._chunker_version, str(self._chunk_size), str(self._overlap))

    def chunk_document(self) -> list[Chunk]:
        chunks = []
        for node in self._doc.nodes:
            chunks += self._chunk_node(node, [])
        return chunks

    def _chunk_node(self, node: Node, parents: list[Node]) -> list:
        chunks = []
        if node.children:
            for child_node in node.children:
                chunks += self._chunk_node(child_node, parents + [node])
        else:
            chunks += self._gen_chunks(node, parents)
        
        return chunks

    def _split_words(self, text: str) -> list[str]:
        """Split by spaces; words longer than the chunk size are cut into pieces that fit."""
        size = self._chunk_size
        return [
            word[start:start + size]
            for word in text.split(' ')
            for start in range(0, max(len(word), 1), size)  # max: keep empty words
        ]

    def _gen_chunks(self, node: Node, parents: list[Node]) -> list:
        chunks = []
        chunk_str = ''
        words = self._split_words(node.text)
        # parents go from the top-level node down to the direct parent
        parent_hashes = [p.cache for p in parents]
        parent_context_str = '\n'.join(p.text for p in parents)
        i = 0
        while i < len(words):
            chunk_str_appended = (chunk_str + ' ' + words[i]).strip()
            chunk_size_crossed = len(chunk_str_appended) > self._chunk_size

            if chunk_size_crossed:
                # Step back for the overlap, but only while words[i] still fits into the next chunk:
                # otherwise it would cross the limit again at the same place, forever.
                new_i = i
                while (
                    new_i > 0
                    and len(' '.join(words[new_i - 1:i])) < self._overlap
                    and len(' '.join(words[new_i - 1:i + 1])) <= self._chunk_size
                ):
                    new_i -= 1
                i = new_i - 1  # incremented at the end of the loop
            else:
                chunk_str = chunk_str_appended

            split_chunks = chunk_size_crossed or i == len(words) - 1

            if split_chunks:
                chunk = Chunk(
                    text=chunk_str,
                    parent_context=parent_hashes,
                    parent_context_str=parent_context_str,
                    doc_hash=self._doc.html_cache,
                    node_hash=node.cache,
                    chunker_version=self._chunker_version,
                    chunk_size=self._chunk_size,
                )
                chunks.append(chunk)
                chunk_str = ''

            i += 1

        return chunks


if __name__ == '__main__':
    doc_path = 'data/docs/16426_2026-12-16.json'
    with open(doc_path, 'r') as f:
        doc = Document.from_json(f.read())
    
    if not doc:
        raise RuntimeError(f'Doc not found: {doc_path}')

    chunks = Chunker().eat_document(doc).chunk_document()
    for chunk in chunks:
        print(f'"{chunk.parent_context_str}" -> "{chunk.text}"\n')
