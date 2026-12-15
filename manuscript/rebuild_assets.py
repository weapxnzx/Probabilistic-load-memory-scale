"""Rebuild manuscript tables, macros and figures from the bundled frozen CSVs."""
import os
from pathlib import Path
import hashlib
import json
P = Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR', str(P/'.cache'/'matplotlib'))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

D = P / 'data'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'pdf.fonttype': 42, 'svg.hashsalt': 'slmc-revised-2026-12-08'})


def save(fig, name):
    for extension in ['pdf', 'png', 'svg']:
        metadata = {'CreationDate': None, 'ModDate': None} if extension == 'pdf' else {'Date': None} if extension == 'svg' else None
        fig.savefig(P/'figures'/f'{name}.{extension}', dpi=240, bbox_inches='tight', metadata=metadata)
    plt.close(fig)


def method():
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    ax.set(xlim=(0, 6.5), ylim=(0, 4.5)); ax.axis('off')
    def box(x, y, w, h, text, color='#e8f1f4', size=8.3):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=.035',
                                   facecolor=color, edgecolor='#345660', linewidth=.9))
        ax.text(x+w/2, y+h/2, text, ha='center', va='center', fontsize=size)
    def arrow(start, end, connection='arc3,rad=0'):
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle='->', mutation_scale=10,
                                    linewidth=1, color='#345660', connectionstyle=connection))
    box(.08, 3.05, 1.35, 1.0, 'Available at origin\nLoads at t-1, t-7\nCalendar inputs', size=8)
    box(1.68, 3.05, 1.20, 1.0, 'Ridge point $f_t$\n53 / 70 columns', size=8)
    box(3.12, 3.05, 1.25, 1.0, 'Residual PCA\nTraining OOF\nLaw fit: $C_{fit}$', '#eaf0e3', 8)
    box(4.62, 3.05, 1.78, 1.0, 'Predictive law\nGaussian / Mixed\n$Y_t=f_t+s_tUZ_t$', size=8)
    box(1.68, 1.50, 4.72, .95, 'Daily error-magnitude scale $s_t$\nCalendar + memory discrepancy + forecast shape\n+ strictly past 7/28-day error summaries', '#fff0d7')
    arrow((1.48, 3.55), (1.63, 3.55)); arrow((2.93, 3.55), (3.07, 3.55))
    arrow((4.42, 3.55), (4.57, 3.55))
    arrow((2.30, 3.02), (2.30, 2.49)); arrow((5.40, 2.49), (5.40, 3.01))
    widths = [2.1, 1.45, 1.35, 1.25]; x = .08
    labels = ['Train\nCV + OOF + scale fit', '$C_{fit}$\nLaw / ECC fit', '$C_{risk}$\nHeld aside', 'Test\nDaily losses']
    for w, label, color in zip(widths, labels, ['#dbeaf0', '#e5eedc', '#eeeeee', '#f8e1ce']):
        box(x, .25, w, .67, label, color, 7.7); x += w+.075
    ax.text(.08, 4.33, 'Point prediction, residual geometry and daily error magnitude', fontsize=9.3, weight='bold')
    save(fig, 'figure1_method')


def memory():
    data = pd.read_csv(D/'memory_by_cut.csv')
    summary = pd.read_csv(D/'table3.csv')
    families = {'AEMO-SA': 'AEMO', 'GEFCom': 'GEFCom', 'NESO-GB': 'NESO', 'UCI-fixed': 'UCI'}
    colors = {'OPSD': '#58748e', 'AEMO': '#bd7c36', 'GEFCom': '#8b5b91', 'NESO': '#388d87', 'UCI': '#a95651'}
    pairs = [('Original12', 'Lag1Full29'), ('Lag1Full29', 'Lag1Lag7Full53'), ('Original12', 'Lag1Lag7Full53')]
    fig, ax = plt.subplots(figsize=(6.5, 2.9))
    for i, (ref, can) in enumerate(pairs):
        part = data[(data.reference == ref) & (data.candidate == can)].sort_values('case')
        jitter = np.random.default_rng(42).uniform(-.17, .17, len(part))
        for j, row in enumerate(part.itertuples()):
            family = families.get(row.series, 'OPSD')
            ax.scatter(row.change_rmse_percent, i+jitter[j], s=20, color=colors[family], alpha=.85, linewidths=0)
        value = float(summary[(summary.reference == ref) & (summary.candidate == can)].source_balanced_median_percent.iloc[0])
        ax.scatter(value, i, marker='D', c='black', s=37, edgecolor='white', linewidth=.6, zorder=5)
    for family, color in colors.items():
        ax.scatter([], [], color=color, s=20, label=family)
    ax.scatter([], [], c='black', marker='D', s=30, label='Series-balanced median')
    ax.axvline(0, color='#444', lw=.9, ls='--')
    ax.set_yticks(range(3), ['A29 vs A12\nComplete previous day', 'A53 vs A29\nAdd previous week', 'A53 vs A12\nFull memory'])
    ax.invert_yaxis(); ax.grid(axis='x', alpha=.18)
    ax.set_xlabel('Paired RMSE change (%)'); ax.set_ylim(2.45, -.45)
    ax.legend(ncol=3, loc='upper center', bbox_to_anchor=(.5, -.32), frameon=False, fontsize=7.7)
    fig.tight_layout()
    save(fig, 'figure2_memory')


def contrasts():
    data = pd.read_csv(D/'paired_intervals.csv')
    data = data[(data.phase == 'confirmation') & (data.metric == 'crps') & (data.block == 14)]
    cases = sorted(data.case.unique())
    labels = [c.replace('AEMO-SA_', 'SA ').replace('_', ' ') for c in cases]
    fig, axes = plt.subplots(1, 3, figsize=(6.5, 3.45), sharey=True)
    for ax, contrast, title in zip(axes, ['calendar', 'scale_calendar', 'quantile'],
                                   ['(a) Calendar\nM10 vs M00', '(b) Daily scale\nM11 vs M10', '(c) QR-ECC\nM11 vs Q']):
        part = data[data.contrast == contrast].set_index('case').reindex(cases)
        for i, row in enumerate(part.itertuples()):
            color = '#147d89' if row.change < 0 else '#b26b2c'
            ax.plot([row.lower, row.upper], [i, i], color=color, linewidth=1.3)
            ax.plot(row.change, i, 'o', color=color, markersize=3.8)
        ax.axvline(0, color='#444', linewidth=.8, ls='--')
        ax.set_title(title, fontsize=8.6); ax.set_xlabel('CRPS change (%)', fontsize=8)
        ax.grid(axis='x', alpha=.18); ax.tick_params(axis='x', labelsize=7.4)
    axes[0].set_yticks(range(len(cases)), labels, fontsize=8)
    axes[0].invert_yaxis()
    fig.tight_layout(w_pad=.8)
    save(fig, 'figure3_confirmation')


def tables_and_macros():
    t1 = pd.read_csv(D/'table1.csv'); t3 = pd.read_csv(D/'table3.csv'); t4 = pd.read_csv(D/'table4.csv')
    macros = []
    prefixes = {'calendar': 'Cal', 'scale_original': 'ScaleOrig', 'scale_calendar': 'ScaleCal',
                'combination': 'Combo', 'historical_anchor': 'Anchor', 'mixed': 'Mix', 'quantile': 'Qr'}
    for row in t4.itertuples():
        suffix = 'Dev' if row.phase == 'development' else 'Add'
        prefix = prefixes[row.contrast]
        for key, label in [('crps', 'Crps'), ('nll', 'Nll'), ('rmse', 'Rmse'), ('vs', 'Vs')]:
            value = getattr(row, key)
            if pd.isna(value):
                continue
            digits = 4 if key == 'nll' else 2
            macros += [f'\\newcommand{{\\{prefix}{label}{suffix}}}{{{value:+.{digits}f}}}',
                       f'\\newcommand{{\\{prefix}{label}{suffix}Abs}}{{{abs(value):.{digits}f}}}']
        for key, label in [('cuts_improved', 'Wins'), ('cuts', 'Cuts'), ('series_improved', 'SeriesWins'),
                           ('series', 'Series'), ('cuts_ci_favorable', 'CiWins')]:
            macros.append(f'\\newcommand{{\\{prefix}{label}{suffix}}}{{{getattr(row,key)}}}')
    # Table 1: grouped ranges, not a single partition per row.
    lines = [r'\begin{table}[htbp]', r'\centering\small',
             r'\caption{Data sources and temporal coverage. Dates in each row summarize different cuts.}',
             r'\label{tab:data}', r'\setlength{\tabcolsep}{3.5pt}',
             r'\begin{tabular}{lcrrrr}\toprule',
             r'Series & Cuts & \shortstack{Earliest\\train date} & \shortstack{Latest\\train end} & \shortstack{Test coverage\\(year--month)} & \shortstack{Valid test\\days/cut}\\\midrule']
    for phase, heading in [('development', 'Development: 29 cuts, ten series, five families'), ('confirmation', 'Additional: eight cuts, seven series, two families')]:
        lines.append(r'\multicolumn{6}{l}{\textit{'+heading+r'}}\\')
        for row in t1[t1.phase == phase].itertuples():
            span = row.test_start[:7]+'--'+row.test_end[:7]
            days = str(row.test_days_min) if row.test_days_min == row.test_days_max else f'{row.test_days_min}--{row.test_days_max}'
            lines.append(f'{row.series} & {row.cuts} & {row.train_start} & {row.train_end} & {span} & {days}'+r'\\')
        lines.append(r'\addlinespace[3pt]')
    lines += [r'\bottomrule\end{tabular}', r'\begin{minipage}{\linewidth}\footnotesize',
              r'OPSD comprises AT, BE, CH, CZ, ES and FR. AEMO-SA is South Australia; NESO-GB is Great Britain. The latest training end and earliest test date can belong to different cuts; their apparent overlap in this summary is not within-cut leakage. Exact dates and split counts are retained in the bundled data files.',
              r'\end{minipage}\end{table}']
    (P/'tables/table1.tex').write_text('\n'.join(lines)+'\n')
    lines = [r'\begin{table}[htbp]\centering\small',
             r'\caption{Memory comparisons in the 29 development cuts. Negative changes favor the candidate.}', r'\label{tab:memory}',
             r'\begin{tabular}{lrrrr}\toprule',
             r'Candidate / reference & \shortstack{Median change\\by cut (\%)} & \shortstack{Series-balanced\\change (\%)} & \shortstack{Favorable\\series} & \shortstack{Favorable\\cuts}\\\midrule']
    aliases = {'Original12': 'A12', 'Lag1Full29': 'A29', 'Lag1Lag7Full53': 'A53'}
    for row in t3.itertuples():
        lines.append(f'{aliases[row.candidate]} / {aliases[row.reference]} & {row.median_by_cut_percent:.2f} & {row.source_balanced_median_percent:.2f} & {row.series_improved}/{row.series} & {row.cuts_improved}/{row.cuts}'+r'\\')
    lines += [r'\bottomrule\end{tabular}\end{table}']
    (P/'tables/table3.tex').write_text('\n'.join(lines)+'\n')
    lines = [r'\begin{table}[htbp]\centering\small',
             r'\caption{Paired probabilistic comparisons. Changes are medians within series followed by the median across series.}', r'\label{tab:probabilistic}',
             r'\setlength{\tabcolsep}{3.3pt}', r'\begin{tabular}{llrrrrccc}\toprule',
             r'Phase & Cand./ref. & \shortstack{$\Delta$CRPS\\(\%)} & \shortstack{$\Delta$NLL\\(nats/h)} & \shortstack{$\Delta$RMSE\\(\%)} & \shortstack{$\Delta$VS\\(\%)} & \shortstack{Series\\$<$0} & \shortstack{Cuts\\$<$0} & \shortstack{Cuts\\CI$<$0}\\\midrule']
    for panel, labels, title in [('A', ['calendar', 'scale_original', 'scale_calendar', 'combination', 'historical_anchor'], 'A. Calendar, scale and internal references'),
                                 ('B', ['mixed', 'quantile'], 'B. Mixed family selection and QR-ECC')]:
        lines.append(r'\multicolumn{9}{l}{\textit{'+title+r'}}\\')
        for label in labels:
            for phase, tag in [('development', 'D'), ('confirmation', 'A')]:
                row = t4[(t4.contrast == label) & (t4.phase == phase)].iloc[0]
                nll = '--' if pd.isna(row.nll) else f'{row.nll:+.4f}'
                lines.append(f'{tag} & {row.candidate}/{row.reference} & {row.crps:+.2f} & {nll} & {row.rmse:+.2f} & {row.vs:+.2f} & {row.series_improved}/{row.series} & {row.cuts_improved}/{row.cuts} & {row.cuts_ci_favorable}/{row.cuts}'+r'\\')
            lines.append(r'\addlinespace[2pt]')
    lines += [r'\bottomrule\end{tabular}', r'\begin{minipage}{\linewidth}\footnotesize',
              r'D: development; A: additional periods. Negative values favor the candidate. NLL is the joint daily log score divided by 24; it is not defined for Q. Counts refer to CRPS. CI$<$0 means an entire conditional 95\% interval below zero (14-day calendar blocks, 1,000 replicates). Intervals do not incorporate model-selection or refitting uncertainty; cut counts are not independent replications.',
              r'\end{minipage}\end{table}']
    (P/'tables/table4.tex').write_text('\n'.join(lines)+'\n')
    s = pd.read_csv(D/'scenario_sensitivity.csv'); s = s[s.contrast == 'mixed']
    rows = []
    for phase, tag in [('development', 'Development'), ('confirmation', 'Additional')]:
        for metric in ['crps', 'vs']:
            part = s[(s.phase == phase) & (s.metric == metric)]
            vals = part.groupby('series')[['primary_change', 'sensitivity_change']].median().median()
            count = int(part.sign_changed.sum())
            name = ('MixCrpsFlip' if metric == 'crps' else 'MixVsFlip')+('Dev' if phase == 'development' else 'Add')
            macros.append(f'\\newcommand{{\\{name}}}{{{count}}}')
            rows.append(f'{tag} & {metric.upper()} & {vals.primary_change:+.4f} & {vals.sensitivity_change:+.4f} & {count}/{len(part)}'+r'\\')
    (P/'tables/sensitivity.tex').write_text('\n'.join([
        r'\begin{table}[htbp]\centering\small',
        r'\caption{Monte Carlo sensitivity of MX relative to M11. Percent changes use series-balanced medians.}', r'\label{tab:sensitivity}',
        r'\begin{tabular}{llrrc}\toprule',
        r'Phase & Metric & \shortstack{1,024 scenarios\\seed 42} & \shortstack{2,048 scenarios\\seed 123} & \shortstack{Cuts changing\\sign}\\\midrule',
        *rows, r'\bottomrule\end{tabular}\end{table}'])+'\n')
    (P/'results_macros.tex').write_text('% Generated from data/table4.csv and scenario_sensitivity.csv.\n'+'\n'.join(macros)+'\n')


if __name__ == '__main__':
    for name in ['figures', 'tables']:
        (P/name).mkdir(exist_ok=True)
    tables_and_macros(); method(); memory(); contrasts()
    inputs = sorted(D.iterdir())
    (P/'provenance/assets_manifest.json').write_text(json.dumps({
        'source_files': {str(p.relative_to(P)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs if p.is_file()},
        'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'note': 'Frozen primary outputs; figures and numerical prose share these CSVs.'}, indent=2)+'\n')
    print('Generated tables1,3,4; sensitivity table; numerical macros; three figures (PDF/PNG/SVG).')
