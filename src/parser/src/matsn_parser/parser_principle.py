import hashlib

from bs4 import BeautifulSoup

from common.dtypes.docs import NODE_KIND_RANK, Document, MetaKey, Node, NodeKind
from matsn_parser.common import VERSION

HTML_PARSER = 'html5lib'

# Georgian labels of the matsne.gov.ge document header table.
META_KEYS_MAP: dict[str, MetaKey] = {
    'დოკუმენტის ნომერი': 'document_number',
    'მიღების თარიღი': 'adoption_date',
    'გამოქვეყნების წყარო, თარიღი': 'publication_source',
    'სარეგისტრაციო კოდი': 'registration_code',
    'დოკუმენტის დასახელება': 'title',
    'დოკუმენტის მიმღები': 'issuer',
    'დოკუმენტის ტიპი': 'document_type',
}

# CSS class of a <p> in #maindoc -> node kind.
CLASS_KIND_MAP: dict[str, NodeKind] = {
    'sataurixml': 'chapter',
    'zogadinacilixml': 'part',
    'karixml': 'article',
    'karisataurixml': 'article',
    'tavixml': 'subarticle',
    'tavisataurixml': 'subarticle',
    'muxlixml': 'point',
    'abzacixml': 'subpoint',
}


def cache_key(html: str, version: str) -> str:
    return _hash(html, version)


def _hash(*parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode('utf-8'))
        h.update(b'\0')
    return h.hexdigest()


class Parser:
    def __init__(self, version: str = VERSION):
        self.version = version
        self._html: str | None = None

    def prepare_html(self, html: str) -> None:
        self._html = html

    def _require_html(self) -> str:
        if self._html is None:
            raise RuntimeError('No HTML: call prepare_html() first')
        return self._html

    def get_hash(self) -> str:
        """Cache key of the prepared HTML for this parser version."""
        return cache_key(self._require_html(), self.version)

    def parse(self) -> Document:
        html = self._require_html()
        soup = BeautifulSoup(html, HTML_PARSER)
        return Document(
            parser_version=self.version,
            html_cache=cache_key(html, self.version),
            meta=self.parse_meta(soup),
            nodes=self.parse_nodes(soup),
        )

    def parse_meta(self, soup: BeautifulSoup) -> dict[MetaKey, str]:
        raise NotImplementedError

    def parse_nodes(self, soup: BeautifulSoup) -> list[Node]:
        raise NotImplementedError


class ParserPrinciple(Parser):
    def parse_meta(self, soup: BeautifulSoup) -> dict[MetaKey, str]:
        header = soup.find('div', class_='document-header')
        if header is None:
            raise ValueError('No document-header div found')
        table = header.find('table')
        if table is None:
            raise ValueError('No meta table found')
        rows = table.find_all('tr')
        if not rows:
            raise ValueError('No meta rows found')

        meta: dict[MetaKey, str] = {}
        for tr in rows:
            tds = tr.find_all('td')
            if len(tds) != 2:
                continue
            key = META_KEYS_MAP.get(tds[0].text.strip())
            value = tds[1].text.strip()
            # The first occurrence wins: later rows repeat labels in sub-tables.
            if key is None or not value or key in meta:
                continue
            meta[key] = value
        return meta

    def parse_nodes(self, soup: BeautifulSoup) -> list[Node]:
        docs = soup.find_all('div', id='maindoc')
        if len(docs) != 1:
            raise ValueError(f'Expected 1 document, got {len(docs)}')
        doc = docs[0]
        for tag in doc.find_all(['button', 'style']):
            tag.decompose()

        # Consecutive paragraphs of the same kind form one node (e.g. an article
        # number and its title are separate <p>s). Subpoints are an exception: each
        # <p> is its own item of a list, so each becomes its own node.
        blocks: list[tuple[NodeKind, list[str]]] = []
        for p in doc.find_all('p'):
            classes = p.get('class') or []
            if len(classes) != 1:
                continue
            kind = CLASS_KIND_MAP.get(classes[0].strip())
            if kind is None:
                continue
            text = p.text.replace('\n', ' ').strip()
            if not text:
                continue
            if blocks and blocks[-1][0] == kind and kind != 'subpoint':
                blocks[-1][1].append(text)
            else:
                blocks.append((kind, [text]))

        roots: list[Node] = []
        stack: list[Node] = []
        for kind, texts in blocks:
            text = ' '.join(texts)
            node = Node(kind=kind, text=text, cache=_hash(text, self.version))
            rank = NODE_KIND_RANK[kind]
            while stack and NODE_KIND_RANK[stack[-1].kind] >= rank:
                stack.pop()
            if stack:
                stack[-1].add_child(node)
            else:
                roots.append(node)
            stack.append(node)
        return roots
