import html
import importlib.metadata
import json
import platform
import re
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from .analysis import run_analysis
from .data import digest, read_config

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "svg.hashsalt": "loadpaper-v0.1", "axes.spines.top": False,
                     "axes.spines.right": False, "savefig.facecolor": "white"})


def latex_escape(value):
    text = str(value)
    return "".join({"\\": r"\textbackslash{}", "_": r"\_", "%": r"\%", "&": r"\&",
                    "#": r"\#", "$": r"\$", "{": r"\{", "}": r"\}"}.get(c, c) for c in text)


def export_table(frame, path, caption):
    frame.to_csv(path.with_suffix(".csv"), index=False)
    formatted = frame.copy()
    for column in formatted:
        if pd.api.types.is_float_dtype(formatted[column]):
            formatted[column] = formatted[column].map(lambda x: "NA" if pd.isna(x) else f"{x:.4f}")
    body = formatted.to_html(index=False, escape=True, border=0)
    path.with_suffix(".html").write_text("<!doctype html><meta charset='utf-8'><title>"+html.escape(caption)+
        "</title><style>body{font:14px sans-serif;margin:24px}table{border-collapse:collapse}th,td{padding:7px;border-bottom:1px solid #ddd;text-align:left}caption{font-weight:bold}</style><h1>"+
        html.escape(caption)+"</h1>"+body)
    latex_caption = re.sub(r"^Table\s+\d+\.\s*", "", caption)
    lines = [r"\begin{table}[htbp]", r"\centering", r"\caption{"+latex_escape(latex_caption)+"}",
             r"\label{tab:"+path.name+"}",
             r"\resizebox{\linewidth}{!}{%", r"\begin{tabular}{"+"l"*len(frame.columns)+"}", r"\hline",
             " & ".join(latex_escape(c) for c in frame.columns)+r" \\ \hline"]
    for row in formatted.itertuples(index=False, name=None):
        lines.append(" & ".join(latex_escape(v) for v in row)+r" \\")
    lines += [r"\hline", r"\end{tabular}}", r"\end{table}"]
    path.with_suffix(".tex").write_text("\n".join(lines)+"\n")
    return body


def save_figure(fig, path):
    fig.savefig(path.with_suffix(".png"), dpi=220, bbox_inches="tight")
    fig.savefig(path.with_suffix(".svg"), bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)


def method_figure(path):
    fig, ax = plt.subplots(figsize=(11.6, 6.0))
    ax.set(xlim=(0, 12), ylim=(0, 6)); ax.axis("off")
    def box(x, y, w, h, text, color="#e8f2f4"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.10",
                                   linewidth=1, edgecolor="#42606b", facecolor=color))
        ax.text(x+w/2, y+h/2, text, ha="center", va="center", fontsize=10)
    def arrow(a, b):
        ax.annotate("", b, a, arrowprops={"arrowstyle": "->", "color": "#42606b", "lw": 1.4})
    box(.2, 3.7, 2.5, 1.35, "Available before day t\n24 values from t-1\n24 values from t-7\nCalendar variables")
    box(3.3, 3.9, 2.1, .95, "Ridge predictor\n53 or 70 columns")
    box(6.0, 3.9, 2.1, .95, "Residual PCA\nOOF training errors")
    box(8.8, 3.7, 2.9, 1.35, "Predictive distribution\nGaussian / Mixed\nFixed / daily scale")
    arrow((2.8, 4.35), (3.2, 4.35)); arrow((5.5, 4.35), (5.9, 4.35)); arrow((8.2, 4.35), (8.7, 4.35))
    box(3.3, 1.8, 4.8, 1.05, "Daily scale model\nCalendar + memory discrepancy + forecast shape\n+ errors observed strictly before day t", "#fff2dc")
    arrow((4.35, 3.8), (4.35, 2.95)); arrow((8.2, 2.3), (10.2, 3.6))
    ax.text(6, 5.55, "Information and uncertainty are evaluated through separate paired contrasts", ha="center", fontsize=12, weight="bold")
    x = .2
    for w, label, color in [(4.3, "Train\nTemporal CV + OOF + PCA + scale fit", "#d8e9ed"),
                             (2.2, "C_fit\nLaw calibration", "#e7efe1"),
                             (1.8, "C_risk\nHeld aside", "#efefef"),
                             (2.7, "Test\nDaily losses", "#f9e3ce")]:
        box(x, .45, w, .80, label, color); x += w+.20
    ax.text(.2, .05, "QR shares the enriched point-model inputs; explicit rolling-error inputs of the scale layer are additional.", fontsize=9)
    save_figure(fig, path)


def contrast_figure(pairs, path):
    data = pairs[(pairs.phase == "confirmation") & (pairs.metric == "crps") & (pairs.block == 14)]
    cases = sorted(data.case.unique())
    fig, axes = plt.subplots(1, 3, figsize=(11.4, 4.7), sharey=True)
    for ax, label, title in zip(axes, ["calendar", "scale_calendar", "quantile"],
                               ["A. Calendar: M10 vs M00", "B. Scale: M11 vs M10", "C. QR-ECC: M11 vs Q"]):
        values = data[data.contrast == label].set_index("case").reindex(cases)
        for i, row in enumerate(values.itertuples()):
            color = "#087e8b" if row.change < 0 else "#ad5f23"
            ax.plot([row.lower, row.upper], [i, i], color=color, lw=1.7)
            ax.plot(row.change, i, "o", color=color, ms=5)
        ax.axvline(0, color="#444", lw=1, ls="--")
        ax.set(title=title, xlabel="CRPS change (%)")
        ax.grid(axis="x", alpha=.2)
    axes[0].set_yticks(range(len(cases)), cases)
    axes[0].invert_yaxis()
    fig.suptitle("Additional periods: paired contrasts and conditional 95% intervals", fontsize=12, y=.98)
    fig.text(.5, .02, "Negative favors candidate. Calendar-block bootstrap: 14 days, 1,000 replicates. Eight periods, seven series.", ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .06, 1, .93))
    save_figure(fig, path)


def theory_checks(output):
    rng = np.random.default_rng(42)
    q, _ = np.linalg.qr(rng.normal(size=(24, 24)))
    residual, mu = rng.normal(size=24), rng.normal(size=24)
    sd = np.exp(rng.normal(size=24)); scale = 1.7
    covariance = (q*(sd*sd))@q.T
    mean = scale*(mu@q.T)
    modal = (residual/scale)@q
    modal_nll = .5*np.mean(np.log(2*np.pi*sd*sd)+((modal-mu)/sd)**2)+np.log(scale)
    ch = np.linalg.cholesky(covariance*scale**2)
    z = np.linalg.solve(ch, residual-mean)
    joint_nll = .5*(24*np.log(2*np.pi)+2*np.log(np.diag(ch)).sum()+z@z)/24
    error = float(abs(modal_nll-joint_nll))
    result = {"orthogonality_error": float(abs(q.T@q-np.eye(24)).max()),
              "conditional_density_nll_per_hour_error": error,
              "passed": error < 1e-10, "scope": "numerical algebra check, not a novelty or real-data mechanism proof"}
    if not result["passed"]:
        raise ValueError("Density/Jacobian check failed")
    (output / "S3_theory_checks.json").write_text(json.dumps(result, indent=2)+"\n")
    (output / "S3_theory.txt").write_text(
        "MINIMUM MATHEMATICAL SPECIFICATION\n\n"
        "For orthogonal U, point forecast f_t, positive scale s_t and modal densities g_j,\n"
        "q(y|I_t)=s_t^(-24) product_j g_j([U^T(y-f_t)/s_t]_j).\n"
        "Thus NLL/hour is mean modal NLL + log(s_t). Scaling targets by a positive\n"
        "training constant a adds log(a) on restoration to physical/numerical units.\n"
        "Gaussian calibration may shift the distribution mean relative to f_t; the\n"
        "reported point RMSE is for f_t.\n\n"
        "Scale-mixture interpretation: if R=sZ, s>0, Z independent standard normal,\n"
        "E[R^2]=E[s^2], E[R^4]=3E[s^4]. Excess kurtosis is\n"
        "3 Var(s^2)/(E[s^2])^2. This identity is classical and does not establish\n"
        "independence/normality of standardized real residuals or mathematical priority.\n")


def build(root, source, requested_output=None):
    output = requested_output.resolve() if requested_output else root / "outputs" / source
    output.mkdir(parents=True, exist_ok=True)
    tables, figures = output / "tables", output / "figures"
    tables.mkdir(exist_ok=True); figures.mkdir(exist_ok=True)
    results = run_analysis(root, source, output)
    captions = {
        "table1": "Table 1. Data sources and temporal evaluation coverage",
        "table2": "Table 2. Fixed model comparisons and information availability",
        "table3": "Table 3. Point-forecast memory comparisons (RMSE changes, %)",
        "table4": "Table 4. Paired probabilistic comparisons; source-balanced changes",
    }
    views = {}
    for key in ["table1", "table2", "table3", "table4"]:
        views[key] = export_table(results[key], tables / key, captions[key])
    # Compact publication panels retain the exact full-precision CSV as the data source.
    t4 = results["table4"].copy()
    t4["series_CRPS"] = t4.series_improved.astype(str)+"/"+t4.series.astype(str)
    t4["cuts_CRPS"] = t4.cuts_improved.astype(str)+"/"+t4.cuts.astype(str)
    for panel in ["A", "B"]:
        small = t4[t4.panel == panel][["phase", "contrast", "crps", "rmse", "nll", "vs", "series_CRPS", "cuts_CRPS"]]
        export_table(small, tables / ("table4"+panel), captions["table4"]+" — panel "+panel)
    method_figure(figures / "figure1_method")
    contrast_figure(results["paired"], figures / "figure2_contrasts")
    theory_checks(output / "supplementary")
    (output / "supplementary/S2_methods.txt").write_text(
        "CRPS primary; RMSE of base point, NLL/hour and VS(p=.5) secondary.\n"
        "Differences paired within cut. Median within each series, then median across series.\n"
        "Percent changes for CRPS/RMSE/VS; additive nats/hour for NLL. No pooled raw-source scores.\n"
        "Intervals: circular calendar blocks14d,1000 replicates,seed42; sensitivities7/28d\n"
        "are exported in S1_paired_intervals.csv. These condition on fitted models and omit\n"
        "training/selection uncertainty. No global significance or independence of cuts asserted.\n"
        "Sample sensitivity command: see README.txt. Primary sample1024,seed42.\n"
        "Point CV lambda grid .01/.1/1/10/100/1000; scale1/10/100/1000. Temporal splits\n"
        "and case list in config/protocol.json. C_fit calibrates modal laws; C_risk held aside.\n"
        "Memory experiment uses the historical CV convention; probabilistic experiment uses\n"
        "prefix-nested OOF. Full53=53columns; enriched point design=70columns including redundancy.\n"
        "The scale layer additionally uses enriched calendar, memory discrepancies, forecast\n"
        "shape and strictly lagged7/28day error summaries. QR has the same70point inputs,\n"
        "not all explicit scale inputs. QR nine quantiles,alpha.01,constant extreme completion,\n"
        "linear interpolation; ECC templates use C_fit residuals only. No QR density defined.\n"
        "Case-specific hyperparameters and arrays are stored in results/ when refitting.\n"
        "These are retrospective paper selections. See frozen secondary declarations.\n")
    content = ["<!doctype html><html lang='es'><meta charset='utf-8'><title>Artículo mínimo — evidencia reproducible</title>",
        "<style>body{font:15px/1.5 system-ui;max-width:1450px;margin:36px auto;padding:0 24px;color:#243746}h1,h2{color:#164f5b}table{border-collapse:collapse;font-size:12px}td,th{padding:6px;border-bottom:1px solid #ddd;text-align:left} .scroll{overflow:auto}img{width:100%;max-width:1200px} .note{padding:14px;background:#fff3df}a{color:#087e8b}</style>",
        "<h1>Artículo mínimo: tablas, figuras y trazabilidad</h1>",
        "<p>Modo de generación: <strong>"+html.escape(source)+"</strong>. "+
        ("Reconstrucción desde pérdidas diarias congeladas; no vuelve a entrenar." if source == "reference" else "Resultados recalculados después de ajustar los modelos desde las curvas procesadas.")+"</p>",
        "<div class='note'>La auditoría numérica comprueba archivos, fechas, particiones y cálculos. Las comparaciones son retrospectivas/secundarias. QR comparte las entradas del predictor, no todas las de la escala. No hay una superioridad general acreditada frente a QR.</div>",
        "<h2>Figura 1. Método</h2><img src='figures/figure1_method.svg' alt='Método y cronología'>"]
    for key in ["table1", "table2", "table3", "table4"]:
        content += ["<h2>"+captions[key]+"</h2><div class='scroll'>"+views[key]+"</div>",
                    "<p><a href='tables/"+key+".csv'>CSV completo</a> · <a href='tables/"+key+".tex'>LaTeX</a></p>"]
    content += ["<p>Valores negativos favorecen al candidato. NLL es diferencia en nats/h; las demás diferencias son porcentajes. NA indica que no existe NLL para QR. Las medianas por corte y por serie no son intercambiables. Tabla1 muestra rangos entre cortes, no un único entrenamiento conjunto.</p>",
        "<h2>Figura 2. Consistencia temporal</h2><img src='figures/figure2_contrasts.svg' alt='Tres contrastes por periodo con intervalos'>",
        "<p>Intervalos condicionales95%, bloques14d,1000réplicas. Ocho periodos de siete series y dos familias. Se conservan casos adversos.</p>",
        "<h2>Suplemento</h2><ul>"]
    sensitivity_path = output / "supplementary/S2_scenario_sensitivity.csv"
    if sensitivity_path.exists():
        sens = pd.read_csv(sensitivity_path)
        changes = sens[sens.sign_changed].groupby(["contrast", "metric"]).size()
        if len(changes):
            labels = "; ".join(f"{contrast}/{metric}: {count} cortes" for (contrast, metric), count in changes.items())
            content.insert(-1, "<div class='note'><strong>Sensibilidad numérica:</strong> al cambiar semilla y número de escenarios se invierte el signo de algunas diferencias pequeñas: "+
                           html.escape(labels)+". Esas diferencias requieren interpretación prudente; no acreditan superioridad estable de Mixed. El detalle completo está en S2.</div>")
    for path in sorted((output / "supplementary").iterdir()):
        content.append("<li><a href='supplementary/"+path.name+"'>"+path.name+"</a></li>")
    content += ["</ul><p><a href='validation.json'>Auditoría</a> · <a href='build_manifest.json'>Versiones y hashes</a></p></html>"]
    (output / "report.html").write_text("\n".join(content))
    assets = [p for p in output.rglob("*") if p.is_file() and p.name != "build_manifest.json"]
    manifest = {"source": source, "python": sys.version, "platform": platform.platform(),
        "versions": {name: importlib.metadata.version(name) for name in
                     ["numpy", "pandas", "scipy", "scikit-learn", "matplotlib", "holidays"]},
        "protocol_sha256": digest(root / "config/protocol.json"),
        "source_files": {str(p.relative_to(root)): digest(p) for p in sorted((root / "src/loadpaper").glob("*.py"))},
        "output_files": {str(p.relative_to(output)): digest(p) for p in sorted(assets)}}
    (output / "build_manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps({"source": source, "tables": 4, "figures": 2, "report": str(output / "report.html")}))
    return output
