import json
import os
from pathlib import Path

from common.dotenv import doetnv_val
from matsn_chunker.chunker import Chunk


def get_dir_docs() -> Path:
    return Path(doetnv_val('PATH_DOCS'))


def get_path_docs_cache() -> Path:
    return Path(doetnv_val('PATH_DOCS_CACHE'))


def get_dir_chunks() -> Path:
    return Path(doetnv_val('PATH_CHUNKS'))


def get_path_chunks_cache() -> Path:
    return Path(doetnv_val('PATH_CHUNKS_CACHE'))


def _write_atomic(path: Path, text: str) -> None:
    # Write-then-rename so an interrupted run never leaves a truncated file.
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(text, encoding='utf-8')
    os.replace(tmp, path)


def load_cache(cache_path: Path) -> dict[str, str]:
    """Cache key (Chunker.get_hash) -> chunks file name in the chunks dir."""
    if not cache_path.exists():
        return {}
    data = json.loads(cache_path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'Chunks cache {cache_path} must be a JSON object')
    return data


def is_cached(key: str, name: str, cache_path: Path, chunks_dir: Path) -> bool:
    return load_cache(cache_path).get(key) == name and (chunks_dir / name).exists()


def save_chunks_cached(chunks: list[Chunk], key: str, name: str, cache_path: Path, chunks_dir: Path) -> None:
    _write_atomic(chunks_dir / name, ''.join(chunk.to_json() + '\n' for chunk in chunks))
    # The file is overwritten, so keys of its previous content must not point to it any more:
    # otherwise returning to old chunker settings would be a false cache hit.
    cache = {k: v for k, v in load_cache(cache_path).items() if v != name}
    cache[key] = name
    _write_atomic(cache_path, json.dumps(cache, ensure_ascii=False, indent=2))
