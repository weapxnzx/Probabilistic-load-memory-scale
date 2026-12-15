"""Read public Crossref metadata to verify primary bibliography entries."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote

DOIS = [
    '10.1016/j.ijforecast.2015.11.011',
    '10.1198/016214506000001437',
    '10.2307/1913643',
    '10.1175/MWR-D-14-00269.1',
    '10.1214/13-STS443',
    '10.1109/ACCESS.2020.2965320',
    '10.1016/j.apenergy.2021.117465',
    '10.1098/rsta.2015.0202',
    '10.1016/j.ijforecast.2016.02.001',
    '10.24432/C58C86',
]


def get(doi):
    url = 'https://api.crossref.org/works/' + quote(doi, safe='')
    try:
        request = Request(url, headers={'User-Agent': 'LoadForecastManuscriptBibliography/1.0'})
        with urlopen(request, timeout=25) as response:
            message = json.load(response)['message']
        return {'doi': doi, 'verified': True, 'metadata': {k: message.get(k) for k in
                ['title', 'author', 'container-title', 'volume', 'issue', 'page', 'article-number',
                 'published', 'published-print', 'published-online', 'URL', 'link', 'abstract']}}
    except Exception as exc:
        return {'doi': doi, 'verified': False, 'error': str(exc)}


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(get, DOIS))
    path = Path(__file__).with_name('reference_metadata.json')
    path.write_text(json.dumps(rows, indent=2, ensure_ascii=False)+'\n')
    for row in rows:
        print(row['doi'], row['verified'], row.get('metadata', {}).get('title', row.get('error')))
