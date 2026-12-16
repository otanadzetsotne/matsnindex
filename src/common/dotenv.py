import os
from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(usecwd=True))

def doetnv_val(key: str):
    value = os.environ.get(key)
    if not value:
        raise ValueError(f'Not found dotenv value "{key}"')
    return value
