import argparse
import logging
import sys
from pathlib import Path

from common.dtypes.docs import Document
from matsn_chunker.chunker import Chunker
from matsn_chunker.storage import (
    get_dir_chunks,
    get_dir_docs,
    get_path_chunks_cache,
    get_path_docs_cache,
    is_cached,
    save_chunks_cached,
)

log = logging.getLogger('matsn_chunker')


def _find_docs(path: Path, docs_cache_path: Path) -> list[Path]:
    if not path.is_dir():
        return [path]
    # The parser keeps its cache index next to the documents; it is not a document.
    return [p for p in sorted(path.glob('*.json')) if p.resolve() != docs_cache_path.resolve()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog='matsn-chunker', description='Split parsed document JSON into chunks (JSON Lines).')
    ap.add_argument('inputs', nargs='*', type=Path,
                    help='document JSON files or directories with *.json (default: PATH_DOCS)')
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')

    docs_cache_path = get_path_docs_cache()
    inputs = args.inputs or [get_dir_docs()]
    files = [f for p in inputs for f in _find_docs(p, docs_cache_path)]
    if not files:
        log.error('No document JSON files in %s', ', '.join(map(str, inputs)))
        return 1

    chunks_dir = get_dir_chunks()
    cache_path = get_path_chunks_cache()
    chunker = Chunker()
    chunked = cached = failed = 0
    for f in files:
        try:
            chunker.eat_document(Document.from_json(f.read_text(encoding='utf-8')))
            key, name = chunker.get_hash(), f.stem + '.jsonl'
            if is_cached(key, name, cache_path, chunks_dir):
                cached += 1
                continue
            save_chunks_cached(chunker.chunk_document(), key, name, cache_path, chunks_dir)
            chunked += 1
        except Exception:
            # One bad document must not stop the batch; it is reported and counted.
            log.exception('Failed to chunk %s', f)
            failed += 1
    print(f'chunked {chunked}, from cache {cached}, failed {failed}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
