import argparse
import logging
import sys
from pathlib import Path

from matsn_parser.common import get_dir_docs, get_parse_cached, get_path_docs_cache, save_parse_cached
from matsn_parser.parser_principle import ParserPrinciple

log = logging.getLogger('matsn_parser')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog='matsn-parser', description='Parse raw matsne HTML into document JSON.')
    ap.add_argument('inputs', nargs='*', type=Path, default=[Path('./data/raw')],
                    help='HTML files or directories with *.html (default: ./data/raw)')
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')

    files: list[Path] = []
    for p in args.inputs:
        files.extend(sorted(p.glob('*.html')) if p.is_dir() else [p])
    if not files:
        log.error('No HTML files in %s', ', '.join(map(str, args.inputs)))
        return 1

    docs_dir = get_dir_docs()
    cache_path = get_path_docs_cache()
    parser = ParserPrinciple()
    parsed = cached = failed = 0
    for f in files:
        try:
            parser.prepare_html(f.read_text(encoding='utf-8'))
            if get_parse_cached(parser.get_hash(), cache_path, docs_dir) is not None:
                cached += 1
                continue
            save_parse_cached(parser.parse(), f.stem + '.json', cache_path, docs_dir)
            parsed += 1
        except Exception:
            # One bad page must not stop the batch; it is reported and counted.
            log.exception('Failed to parse %s', f)
            failed += 1
    print(f'parsed {parsed}, from cache {cached}, failed {failed}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
