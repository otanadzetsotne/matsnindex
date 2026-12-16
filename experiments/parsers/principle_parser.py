import os
import traceback
from pathlib import Path
from bs4 import BeautifulSoup

from common.dtypes.docs import MetaKey

SCHEMA_VERSION = '0.0.0'

PATH_PRINCIPLE = './data/raw/16426_2026-12-16.html'
PATH_MD = './data/md/16426_2026-12-16.md'
PARSER = 'html5lib'

VALID_META_KEYS = [
    'დოკუმენტის ნომერი',
    'მიღების თარიღი',
    'გამოქვეყნების წყარო, თარიღი',
    'სარეგისტრაციო კოდი',
    'დოკუმენტის დასახელება',
    'დოკუმენტის მიმღები',
    'დოკუმენტის ტიპი',
]

META_KEYS_MAPS: dict[str, MetaKey] = {
    'დოკუმენტის ნომერი': 'document_number',
    'მიღების თარიღი': 'adoption_date',
    'გამოქვეყნების წყარო, თარიღი': 'publication_source',
    'სარეგისტრაციო კოდი': 'registration_code',
    'დოკუმენტის დასახელება': 'title',
    'დოკუმენტის მიმღები': 'issuer',
    'დოკუმენტის ტიპი': 'document_type',
}

KEYS_MAP = {
    'sataurixml': 'chapter',
    'zogadinacilixml': 'article',
    'karixml': 'part',
    'karisataurixml': 'part',
    'tavixml': 'subpart',
    'tavisataurixml': 'subpart',
    'muxlixml': 'point',
    'abzacixml': 'subpoint',
}

STARTERS_MAPS = {
    'chapter': '##',
    'article': '###',
    'part': '####',
    'subpart': '#####',
    'point': '######',
    'subpoint': '',
}


def read_html(path: str | Path) -> str:
    try:
        with open(path, 'r') as file:
            return file.read()
    except Exception as e:
        raise e


def get_soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, PARSER)


def parse_meta(soup: BeautifulSoup) -> dict:
    try:
        meta = soup.find_all('div', class_='document-header')
        if not meta:
            raise ValueError('No meta div found')

        meta = meta[0].find_all('table')
        if not meta:
            raise ValueError('No meta table found')

        meta = meta[0].find_all('tr')
        if not meta:
            raise ValueError('No meta tr found')

        info = {}
        for tr in meta:
            tds = tr.find_all('td')

            if len(tds) != 2:
                continue

            title = tds[0].text.strip()
            value = tds[1].text.strip()

            if not title or not value:
                continue

            if title not in VALID_META_KEYS:
                continue

            if title in info:
                continue

            info[title] = value

        return info

    except Exception as e:
        raise e


def parse_doc(soup: BeautifulSoup) -> str:
    starters_keys = STARTERS_MAPS.keys()
    starters = dict.fromkeys(starters_keys, False)
    starter_content = ''
    content = ''

    try: 
        docs = soup.find_all('div', id='maindoc')
        if len(docs) != 1:
            raise ValueError(f'Expected 1 document, got {len(docs)}')

        doc = docs[0]
        for i in doc.find_all(['button', 'style']):
            i.decompose()

        leftover = doc.find_all(['button', 'style'])
        if leftover:
            raise ValueError(f'Expected no buttons or styles, got {len(leftover)}')

        for p in doc.find_all('p'):
            if 'class' not in p.attrs or len(p.attrs['class']) != 1:
                continue

            class_ = p.attrs['class'][0].strip()
            class_type = KEYS_MAP.get(class_, None)
            if not class_type:
                continue

            if class_type not in starters:
                continue

            if not starters[class_type]:
                starters = dict.fromkeys(starters_keys, False)
                starters[class_type] = True

                content += starter_content.strip() + '\n'
                starter_content = STARTERS_MAPS[class_type] + ' '
                
            add_content = p.text.replace('\n', ' ').strip()
            add_content += ' ' if class_type != 'subpoint' else '\n'
            starter_content += add_content
        
        content = content.strip()
        return content

    except Exception as e:
        raise e


def main():
    try:
        html = read_html(PATH_PRINCIPLE)
        soup = get_soup(html)
        meta = parse_meta(soup)
        content = parse_doc(soup)

        result = ''
        result += '# Meta\n'
        result += '\n'.join({f'{key}: {item}' for key, item in meta.items()})
        result += '\n# Content\n'
        result += content

        Path(PATH_MD).parent.mkdir(parents=True, exist_ok=True)
        with open(PATH_MD, 'w') as file:
            file.write(result)

    except Exception as e:
        print(traceback.format_exc())
        print(e)


if __name__ == '__main__':
    main()
