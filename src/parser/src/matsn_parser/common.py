import json
import os
from pathlib import Path

from common.dotenv import doetnv_val
from common.dtypes.docs import Document

# Bump to invalidate the parse cache: it is part of every cache key.
VERSION = '0.0.1'


def get_dir_docs() -> Path:
    return Path(doetnv_val('PATH_DOCS'))


def get_path_docs_cache() -> Path:
    return Path(doetnv_val('PATH_DOCS_CACHE'))


def _write_atomic(path: Path, text: str) -> None:
    # Write-then-rename so an interrupted run never leaves a truncated JSON.
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(text, encoding='utf-8')
    os.replace(tmp, path)


def load_cache(cache_path: Path) -> dict[str, str]:
    """Cache key (html + parser version hash) -> document JSON file name in the docs dir."""
    if not cache_path.exists():
        return {}
    data = json.loads(cache_path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'Docs cache {cache_path} must be a JSON object')
    return data


def get_parse_cached(key: str, cache_path: Path, docs_dir: Path) -> Path | None:
    """Path of the cached document JSON, or None if absent or the file was removed."""
    name = load_cache(cache_path).get(key)
    if name is None:
        return None
    path = docs_dir / name
    return path if path.exists() else None


def save_parse_cached(doc: Document, name: str, cache_path: Path, docs_dir: Path) -> Path:
    path = docs_dir / name
    _write_atomic(path, doc.to_json(indent=2))
    cache = load_cache(cache_path)
    cache[doc.html_cache] = name
    _write_atomic(cache_path, json.dumps(cache, ensure_ascii=False, indent=2))
    return path
