"""Single source for tables, figures and text: paired daily losses, never bar subtraction."""
import json
import numpy as np
import pandas as pd
from .config import PAIRS, MEMORY
from .data import load_case, read_config, verify_assets


def daily_path(root, case, source):
    if source == "reference":
        return root / "data/reference/daily" / case["phase"] / (case["case"]+".csv.gz")
    return root / "results" / case["phase"] / case["case"] / "daily.csv.gz"


def change(candidate, reference, metric):
    if metric == "nll":
        return candidate-reference
    if metric == "rmse":
        return 100*(np.sqrt(candidate/reference)-1)
    return 100*(candidate/reference-1)


def bootstrap_weights(dates, block, count, seed):
    calendar = pd.date_range(dates.min(), dates.max())
    n = len(calendar)
    starts = np.random.default_rng(seed).integers(0, n, (count, int(np.ceil(n/block))))
    indices = ((starts[:, :, None]+np.arange(block)) % n).reshape(count, -1)[:, :n]
    weights = np.array([np.bincount(row, minlength=n) for row in indices], dtype=float)
    return weights[:, calendar.get_indexer(dates)]


def validate_frame(frame, expected_dates, aliases):
    expected = list(pd.DatetimeIndex(expected_dates).strftime("%Y-%m-%d"))
    if set(frame.model) != set(aliases):
        raise ValueError("Incomplete or unexpected model set")
    for alias, part in frame.groupby("model", sort=False):
        dates = pd.to_datetime(part.date).dt.strftime("%Y-%m-%d").tolist()
        if dates != expected:
            raise ValueError(f"{alias}: dates do not equal the configured test dates")
        if not np.isfinite(part[["mse", "crps", "vs"]]).all().all():
            raise ValueError(f"{alias}: nonfinite losses")
        if alias != "Q" and not np.isfinite(part.nll).all():
            raise ValueError(f"{alias}: missing NLL")
        if alias == "Q" and part.nll.notna().any():
            raise ValueError("QR NLL must be missing")
    pivot = frame.pivot(index="date", columns="model", values="mse")
    for a, b in [("M00", "M01"), ("M10", "M11"), ("M11", "MX")]:
        if not np.allclose(pivot[a], pivot[b], rtol=1e-10, atol=1e-10):
            raise ValueError(f"Point forecast losses differ: {a}/{b}")


def validate(root, source="reference"):
    manifest = verify_assets(root)
    config = read_config(root)
    cases = []
    for case in config["cases"]:
        if source == "results":
            from .fit import fingerprint
            from .data import digest
            folder = root / "results" / case["phase"] / case["case"]
            completion = json.loads((folder / "complete.json").read_text())
            if completion["fingerprint"] != fingerprint(root):
                raise ValueError("Stale fit; rerun fit: " + case["case"])
            for filename, expected in completion["outputs_sha256"].items():
                if digest(folder / filename) != expected:
                    raise ValueError("Modified fit output; refit: " + case["case"])
        y, dates, features, masks = load_case(root, case)
        if not np.isfinite(y).all() or not dates.is_monotonic_increasing or dates.has_duplicates:
            raise ValueError("Invalid curves: " + case["case"])
        last = None
        partition = {}
        for key in ["train", "fit", "risk", "test"]:
            d = dates[masks[key]]
            if len(d) < 60 or (last is not None and d.min() <= last):
                raise ValueError("Invalid partition: " + case["case"])
            last = d.max()
            partition[key] = {"start": str(d.min().date()), "end": str(d.max().date()), "days": len(d)}
        frame = pd.read_csv(daily_path(root, case, source))
        validate_frame(frame, dates[masks["test"]], config["models"])
        cases.append({**case, "partitions": partition, "n_full53": features["Lag1Lag7Full53"].shape[1]})
    return {"passed": True, "scope": "asset hashes, processed curves, date alignment, partitions, finite losses and point-loss invariance",
            "source": source, "cases": cases, "frozen_files_checked": len(manifest["files"]),
            "limits": ["This does not establish provider raw-file ingestion or data-redistribution rights.",
                       "Secondary and retrospective comparisons retain their status.",
                       "QR matches point-model inputs, not every explicit scale-layer input.",
                       "Numerical verification does not establish novelty, general superiority or coverage guarantees."]}


def run_analysis(root, source, output):
    config = read_config(root)
    audit = validate(root, source)
    supplementary = output / "supplementary"; supplementary.mkdir(parents=True, exist_ok=True)
    table1, paired, absolute = [], [], []
    for case_info in audit["cases"]:
        case = next(c for c in config["cases"] if c["case"] == case_info["case"])
        row = {k: case[k] for k in ["case", "family", "series", "phase"]}
        for partition, values in case_info["partitions"].items():
            row.update({partition+"_"+k: v for k, v in values.items()})
        row["target_units"] = "archived internal units; see DATA_DICTIONARY.txt"
        table1.append(row)
        frame = pd.read_csv(daily_path(root, case, source))
        by_model = {alias: f.set_index("date") for alias, f in frame.groupby("model", sort=False)}
        dates = pd.DatetimeIndex(pd.to_datetime(by_model["M00"].index))
        weights = {block: bootstrap_weights(dates, block, config["bootstrap_replicates"], config["seed"])
                   for block in config["bootstrap_blocks"]}
        for alias, part in by_model.items():
            absolute.append({"case": case["case"], "series": case["series"], "phase": case["phase"],
                             "model": alias, "crps": part.crps.mean(), "rmse": np.sqrt(part.mse.mean()),
                             "nll": part.nll.mean(), "vs": part.vs.mean()})
        for panel, label, ref, can in PAIRS:
            a, b = by_model[can], by_model[ref]
            if not a.index.equals(b.index):
                raise ValueError("Unpaired dates")
            for metric in ["crps", "rmse", "nll", "vs"]:
                column = "mse" if metric == "rmse" else metric
                x, y = a[column].to_numpy(), b[column].to_numpy()
                if not np.isfinite(x).all() or not np.isfinite(y).all():
                    continue
                observed = float(change(x.mean(), y.mean(), metric))
                for block, w in weights.items():
                    den = w.sum(1)
                    values = change(w@x/den, w@y/den, metric)
                    lo, hi = np.quantile(values, [.025, .975])
                    paired.append({"phase": case["phase"], "case": case["case"], "series": case["series"],
                                   "panel": panel, "contrast": label, "reference": ref, "candidate": can,
                                   "metric": metric, "block": block, "change": observed,
                                   "lower": float(lo), "upper": float(hi)})
    cuts = pd.DataFrame(table1)
    cuts.to_csv(supplementary / "S1_partitions.csv", index=False)
    t1 = cuts.groupby(["phase", "family", "series"], sort=False).agg(
        cuts=("case", "size"), train_start=("train_start", "min"), train_end=("train_end", "max"),
        test_start=("test_start", "min"), test_end=("test_end", "max"),
        test_days_min=("test_days", "min"), test_days_max=("test_days", "max")).reset_index()
    pairs = pd.DataFrame(paired)
    pairs.to_csv(supplementary / "S1_paired_intervals.csv", index=False)
    # Optional Monte Carlo sensitivity is available only after portable refitting.
    sensitivity_rows = []
    if source == "results":
        for case in config["cases"]:
            path = root / "results" / case["phase"] / case["case"] / "sensitivity.csv.gz"
            if not path.exists():
                continue
            from .data import digest
            stamp = json.loads(path.with_name("sensitivity_complete.json").read_text())
            primary_stamp = json.loads(path.with_name("complete.json").read_text())
            if (stamp["primary_fingerprint"] != primary_stamp["fingerprint"]
                    or stamp["predictions_sha256"] != digest(path.with_name("predictions.npz"))
                    or stamp["output_sha256"] != digest(path)):
                raise ValueError("Stale or modified sensitivity: " + case["case"])
            primary = pd.read_csv(daily_path(root, case, "results"))
            secondary = pd.read_csv(path)
            primary = {k: f.set_index("date") for k, f in primary.groupby("model")}
            secondary = {k: f.set_index("date") for k, f in secondary.groupby("model")}
            for _, label, ref, can in PAIRS:
                for metric in ["crps", "vs"]:
                    if not secondary[can].index.equals(primary[can].index):
                        raise ValueError("Sensitivity date mismatch")
                    a = float(change(primary[can][metric].mean(), primary[ref][metric].mean(), metric))
                    b = float(change(secondary[can][metric].mean(), secondary[ref][metric].mean(), metric))
                    sensitivity_rows.append({"case": case["case"], "series": case["series"],
                        "phase": case["phase"], "contrast": label, "metric": metric,
                        "primary_change": a, "sensitivity_change": b,
                        "difference_percentage_points": b-a, "sign_changed": bool((a < 0) != (b < 0))})
    if sensitivity_rows:
        pd.DataFrame(sensitivity_rows).to_csv(supplementary / "S2_scenario_sensitivity.csv", index=False)
    pd.DataFrame(absolute).to_csv(supplementary / "S1_absolute_metrics.csv", index=False)
    principal = pairs[pairs.block == 14]
    by_series = principal.groupby(["phase", "panel", "contrast", "reference", "candidate", "metric", "series"]).change.median().reset_index()
    by_series.to_csv(supplementary / "S1_by_series.csv", index=False)
    summary = []
    for keys, group in principal.groupby(["phase", "panel", "contrast", "reference", "candidate", "metric"], sort=False):
        phase, panel, label, ref, can, metric = keys
        series = group.groupby("series").change.median()
        summary.append({"phase": phase, "panel": panel, "contrast": label, "reference": ref,
                        "candidate": can, "metric": metric, "change": series.median(),
                        "series": len(series), "series_improved": int((series < 0).sum()),
                        "cuts": len(group), "cuts_improved": int((group.change < 0).sum()),
                        "cuts_ci_favorable": int((group.upper < 0).sum())})
    summary = pd.DataFrame(summary)
    summary.to_csv(supplementary / "S1_summary_long.csv", index=False)
    t4 = summary.pivot(index=["panel", "phase", "contrast", "reference", "candidate"], columns="metric", values="change").reset_index()
    crps = summary[summary.metric == "crps"]
    t4 = t4.merge(crps[["phase", "contrast", "series", "series_improved", "cuts", "cuts_improved", "cuts_ci_favorable"]], on=["phase", "contrast"])
    # Memory experiment is kept separate: different CV convention and only 29 development cuts.
    if source == "reference":
        memory = pd.read_csv(root / "data/reference/memory_daily.csv.gz")
    else:
        rows = []
        for case in config["cases"]:
            if case["phase"] != "development":
                continue
            f = pd.read_csv(root / "results" / case["phase"] / case["case"] / "memory.csv.gz")
            f.insert(0, "case", case["case"]); f.insert(1, "series", case["series"]); rows.append(f)
        memory = pd.concat(rows, ignore_index=True)
    memory_details, memory_summary = [], []
    for (case, series), group in memory.groupby(["case", "series"], sort=False):
        daily = group.pivot(index="date", columns="config", values="mse")
        if daily[MEMORY].isna().any().any():
            raise ValueError("Missing memory dates")
        for ref, can in [(MEMORY[0], MEMORY[1]), (MEMORY[1], MEMORY[2]), (MEMORY[0], MEMORY[2])]:
            memory_details.append({"case": case, "series": series, "reference": ref, "candidate": can,
                                   "change_rmse_percent": change(daily[can].mean(), daily[ref].mean(), "rmse")})
    memory_details = pd.DataFrame(memory_details)
    memory_details.to_csv(supplementary / "S1_memory_by_cut.csv", index=False)
    for (ref, can), group in memory_details.groupby(["reference", "candidate"], sort=False):
        series = group.groupby("series").change_rmse_percent.median()
        memory_summary.append({"reference": ref, "candidate": can,
            "median_by_cut_percent": group.change_rmse_percent.median(),
            "source_balanced_median_percent": series.median(), "series": len(series),
            "series_improved": int((series < 0).sum()), "cuts": len(group),
            "cuts_improved": int((group.change_rmse_percent < 0).sum())})
    t3 = pd.DataFrame(memory_summary)
    t2 = pd.DataFrame([
        {"id": "A12", "point_inputs": "12", "point_calendar": "original", "scale_inputs": "none", "law": "point only", "role": "memory baseline"},
        {"id": "A29", "point_inputs": "29", "point_calendar": "original", "scale_inputs": "none", "law": "point only", "role": "full previous day"},
        {"id": "A53", "point_inputs": "53", "point_calendar": "original", "scale_inputs": "none", "law": "point only", "role": "full day and week"},
        *[{"id": k, "point_inputs": "70" if k in ["M10", "M11", "MX", "Q"] else "53",
           "point_calendar": "enriched" if k in ["M10", "M11", "MX", "Q"] else "original",
           "scale_inputs": "calendar+memory+shape+past errors" if k in ["M01", "M11", "MX"] else "fixed / implicit QR",
           "law": "Mixed" if k == "MX" else "QR-ECC" if k == "Q" else "Gaussian",
           "role": "historical load-PCA anchor" if k == "H" else "residual PCA" if k != "Q" else "matched point-model inputs only"}
          for k in ["M00", "M10", "M01", "M11", "MX", "Q", "H"]],
    ])
    (output / "validation.json").write_text(json.dumps(audit, indent=2)+"\n")
    return {"table1": t1, "table2": t2, "table3": t3, "table4": t4,
            "paired": pairs, "summary": summary, "audit": audit}


def compare_refit(root, output):
    rows = []
    for case in read_config(root)["cases"]:
        path = daily_path(root, case, "results")
        if not path.exists():
            continue
        fitted = pd.read_csv(path)
        frozen = pd.read_csv(daily_path(root, case, "reference"))
        merged = frozen.merge(fitted, on=["model", "date"], suffixes=("_reference", "_refit"), validate="one_to_one")
        if len(merged) != len(frozen) or len(merged) != len(fitted):
            raise ValueError("Unmatched refit rows")
        for alias, part in merged.groupby("model"):
            for metric in ["mse", "crps", "vs", "nll"]:
                a, b = part[metric+"_reference"].to_numpy(), part[metric+"_refit"].to_numpy()
                if alias == "Q" and metric == "nll":
                    continue
                relative = np.max(abs(a-b)/np.maximum(abs(a), 1e-12))
                absolute = np.max(abs(a-b))
                match = np.allclose(a, b, rtol=2e-6, atol=1e-8)
                rows.append({"case": case["case"], "model": alias, "metric": metric,
                             "max_relative_error": relative, "max_absolute_error": absolute,
                             "within_numeric_tolerance": bool(match)})
    frame = pd.DataFrame(rows)
    output.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output / "refit_comparison.csv", index=False)
    memory_rows = []
    frozen_memory = pd.read_csv(root / "data/reference/memory_daily.csv.gz")
    for case in read_config(root)["cases"]:
        path = root / "results" / case["phase"] / case["case"] / "memory.csv.gz"
        if case["phase"] != "development" or not path.exists():
            continue
        fitted = pd.read_csv(path)
        reference = frozen_memory[frozen_memory.case == case["case"]]
        combined = reference.merge(fitted, on=["config", "date"], suffixes=("_reference", "_refit"), validate="one_to_one")
        if len(combined) != len(reference) or len(combined) != len(fitted):
            raise ValueError("Unmatched memory refit dates")
        for name, part in combined.groupby("config"):
            a, b = part.mse_reference.to_numpy(), part.mse_refit.to_numpy()
            memory_rows.append({"case": case["case"], "config": name,
                                "max_relative_error": float(np.max(abs(a-b)/np.maximum(abs(a), 1e-12))),
                                "within_numeric_tolerance": bool(np.allclose(a, b, rtol=2e-6, atol=1e-8))})
    pd.DataFrame(memory_rows).to_csv(output / "memory_refit_comparison.csv", index=False)
    if memory_rows and not all(r["within_numeric_tolerance"] for r in memory_rows):
        raise ValueError("Memory refits differ beyond tolerance")
    return frame
