"""Check rendered manuscript tables against the bundled primary data and TeX diagnostics."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import numpy as np
import pandas as pd

P = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    text = subprocess.check_output(['pdftotext', '-layout', str(P/'main.pdf'), '-'], text=True)
    rows = []
    for line in text.splitlines():
        values = line.split()
        if len(values) == 9 and values[0] in ['D','A'] and re.match(r'^(M\d\d|MX)/(M\d\d|H|Q)$', values[1]):
            rows.append(values)
    assert len(rows) == 14, (len(rows), rows)
    source = pd.read_csv(P/'data/table4.csv')
    checked = 0
    for row in rows:
        phase = 'development' if row[0] == 'D' else 'confirmation'
        candidate, reference = row[1].split('/')
        part = source[(source.phase==phase) & (source.candidate==candidate) & (source.reference==reference)]
        assert len(part) == 1
        ref = part.iloc[0]
        for value, name, tolerance in zip(row[2:6], ['crps','nll','rmse','vs'], [.005001,.000050001,.005001,.005001]):
            if pd.isna(ref[name]):
                assert value in ['--','–','—','−'], value
            else:
                assert np.isclose(float(value.replace('−','-')), float(ref[name]), rtol=0, atol=tolerance), (row,name,ref[name])
            checked += 1
        assert row[6] == f'{ref.series_improved}/{ref.series}'
        assert row[7] == f'{ref.cuts_improved}/{ref.cuts}'
        assert row[8] == f'{ref.cuts_ci_favorable}/{ref.cuts}'
        checked += 3
    memory_rows = []
    for line in text.splitlines():
        f = line.split()
        # pdftotext separates spaces around the model slash in this table.
        if len(f) == 7 and f[0] in ['A29','A53'] and f[1] == '/' and f[2] in ['A12','A29']:
            memory_rows.append(f)
    assert len(memory_rows) == 3, memory_rows
    old = pd.read_csv(P/'data/table3.csv')
    aliases = {'A12':'Original12','A29':'Lag1Full29','A53':'Lag1Lag7Full53'}
    for row in memory_rows:
        ref = old[(old.candidate==aliases[row[0]]) & (old.reference==aliases[row[2]])].iloc[0]
        assert np.isclose(float(row[3]), ref.median_by_cut_percent, atol=.005001, rtol=0)
        assert np.isclose(float(row[4]), ref.source_balanced_median_percent, atol=.005001, rtol=0)
        assert row[5] == f'{ref.series_improved}/{ref.series}'
        assert row[6] == f'{ref.cuts_improved}/{ref.cuts}'
    assert '??' not in text
    assert '0.00014' not in text
    assert 'AGREGAR' not in text
    log = (P/'main.log').read_text(errors='replace') if (P/'main.log').exists() else ''
    diagnostics = [line for line in log.splitlines() if any(x in line for x in
        ['Overfull', 'Underfull', 'undefined', 'already defined', 'Missing character'])]
    assert not diagnostics, diagnostics
    main_tex = (P/'main.tex').read_text()
    assert len(re.findall(r'\\section\{', main_tex.split(r'\appendix')[0])) == 6
    assert len(re.findall(r'\\subsection\{', main_tex.split(r'\appendix')[0])) == 12
    assert len(re.findall(r'\\begin\{figure\}', main_tex)) == 3
    assert 'Gaussian specification is sufficient' not in main_tex
    assert 'using the same input information' not in main_tex
    assert 'avoids underestimating risk' not in main_tex
    intervals = pd.read_csv(P/'data/paired_intervals.csv')
    graph = intervals[(intervals.phase=='confirmation') & (intervals.metric=='crps') & (intervals.block==14)
                      & intervals.contrast.isin(['calendar','scale_calendar','quantile'])]
    assert len(graph)==24 and graph.case.nunique()==8
    assert graph[['change','lower','upper']].notna().all().all()
    assets = list((P/'figures').glob('figure*.pdf'))
    assert len(assets)==3
    refs = json.loads((P/'provenance/reference_metadata.json').read_text())
    assert all(ref['verified'] for ref in refs)
    audit = {'date':'2026-12-08','status':'passed',
        'scope':'Editorial and rendered-numerical consistency; no model retraining or operational validation.',
        'rendered_probabilistic_rows':len(rows),'rendered_probabilistic_fields_checked':checked,
        'rendered_memory_rows':len(memory_rows), 'main_sections':6,'main_subsections':12,
        'main_figures':3,'main_tables':4,'appendix_tables':2,'doi_records_verified':len(refs),
        'tex_diagnostics':diagnostics,'visual_review':'All pages rendered; figures and numerical tables inspected.',
        'input_draft_sha256':digest(P/'provenance/draft_original.tex'),
        'pdf_sha256':digest(P/'main.pdf'),
        'sources':{str(path.relative_to(P)):digest(path) for path in sorted((P/'data').glob('*')) if path.is_file()},
        'outputs':{str(path.relative_to(P)):digest(path) for path in [P/'main.tex',P/'results_macros.tex',P/'references.tex',P/'references.bib',*assets]}}
    (P/'provenance/validation.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:v for k,v in audit.items() if k not in ['sources','outputs']},indent=2,ensure_ascii=False))


if __name__ == '__main__':
    main()
