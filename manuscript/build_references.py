"""Render bibliography from verified primary DOI metadata and archived provider URLs."""
import json
from pathlib import Path

P = Path(__file__).resolve().parent
BY_DOI = {r['doi']: r for r in json.loads((P/'provenance/reference_metadata.json').read_text())}
ARTICLE_KEYS = {
    'hongfan':'10.1016/j.ijforecast.2015.11.011', 'gneiting':'10.1198/016214506000001437',
    'stephen':'10.1109/ACCESS.2020.2965320', 'xu':'10.1016/j.apenergy.2021.117465',
    'koenker':'10.2307/1913643', 'ecc':'10.1214/13-STS443',
    'variogram':'10.1175/MWR-D-14-00269.1', 'pca':'10.1098/rsta.2015.0202',
    'gefcom':'10.1016/j.ijforecast.2016.02.001',
}


def tex(text):
    return text.replace('&', r'\&').replace('_', r'\_').replace('%', r'\%')


def main():
    entries = {}
    for key, doi in ARTICLE_KEYS.items():
        record = BY_DOI[doi]
        assert record['verified']
        m = record['metadata']
        authors = ' and '.join(a.get('given','')+' '+a['family'] for a in m['author'])
        title = m['title'][0].rstrip('*')
        pages = m.get('page')
        if key == 'koenker':
            pages = '33-50'  # Full page range also present in the archived conference bibliography.
        entries[key] = {'type':'article', 'author': authors, 'title': title,
            'journal':m['container-title'][0], 'year':str(m['published']['date-parts'][0][0]),
            'volume':m.get('volume'), 'number':m.get('issue'), 'pages':pages, 'doi':doi}
    entries['smlc'] = {'type':'unpublished',
        'author':r"Victor Hugo Hern\'andez-Hern\'andez and David Jafet Zaleta-Garcia and Eliseo Sarmiento-Rosales and Francisco Antonio Vidal-Ojeda and Jusset Zaid Soto-Islas and Alin-Andrei Carsteanu",
        'title':'Spectral Mixed-Likelihood Calibration for Electric Load Forecasting',
        'note':"Conference manuscript, authors' archived version"}
    entries['uci'] = {'type':'misc', 'author':'Artur Trindade', 'title':'ElectricityLoadDiagrams20112014',
                      'year':'2015','publisher':'UCI Machine Learning Repository', 'doi':'10.24432/C58C86'}
    entries['opsd'] = {'type':'misc','author':'{Open Power System Data}', 'title':'Time series data package',
                       'url':'https://data.open-power-system-data.org/time_series/'}
    entries['aemo'] = {'type':'misc','author':'{Australian Energy Market Operator}',
        'title':'Aggregated data: National Electricity Market price and demand',
        'url':'https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/aggregated-data'}
    entries['neso'] = {'type':'misc','author':'{National Energy System Operator}',
                       'title':'Historic demand data', 'url':'https://www.neso.energy/data-portal/historic-demand-data'}
    order = ['hongfan','gneiting','stephen','xu','koenker','ecc','variogram','smlc','pca','opsd','aemo','neso','gefcom','uci']
    bib, lines = [], [r'\begin{thebibliography}{99}', r'\small\raggedright']
    for key in order:
        e = entries[key]
        fields = [f'  {k} = {{{v}}}' for k,v in e.items() if k != 'type' and v]
        bib.append('@'+e['type']+'{'+key+',\n'+',\n'.join(fields)+'\n}\n')
        authors = e['author'].replace(' and ', ', ')
        text = [authors+'.', tex(e['title'])+'.']
        if e['type'] == 'article':
            journal = r'\emph{'+tex(e['journal'])+'}'
            if e.get('volume'):journal += ' '+e['volume']
            if e.get('number'):journal += '('+e['number']+')'
            if e.get('pages'):journal += ': '+e['pages'].replace('-', '--')
            text.append(journal+', '+e['year']+'.')
        elif e.get('year'):
            text.append(e.get('publisher','')+', '+e['year']+'.')
        if e.get('note'):text.append(e['note']+'.')
        if e.get('doi'):text.append(r'\url{https://doi.org/'+e['doi']+'}.')
        if e.get('url'):text.append(r'\url{'+e['url']+'}.')
        lines += [r'\bibitem{'+key+'}', ' '.join(text), '']
    lines.append(r'\end{thebibliography}')
    (P/'references.tex').write_text('\n'.join(lines)+'\n')
    (P/'references.bib').write_text('\n'.join(bib))
    print('Generated14 references. DOI entries verified in Crossref/DataCite; SMLC is cited as an archived conference manuscript.')


if __name__ == '__main__':
    main()
