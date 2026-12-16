import os
from functools import lru_cache
from pathlib import Path

from common.dotenv import doetnv_val


VERSION = '0.0.0'


def get_dir_docs() -> Path:
    return Path(doetnv_val('PATH_DOCS'))


def get_path_docs_cache() -> Path:
    return Path(doetnv_val('PATH_DOCS_CACHE'))


def save_parse_cached(version, html):
    pass

def get_parse_cached(version, html):
    pass
