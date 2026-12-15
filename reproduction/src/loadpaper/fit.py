import importlib.metadata
import json
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
import pandas as pd
from .config import MEMORY
from .data import load_case, calendar, digest, read_config
from .models import predict_oof, basis, scale_features, fit_scale, law, quantile_fit, choose_lambda, ridge
from .metrics import evaluate


def jsonable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def fingerprint(root):
    import hashlib
    files = [root / "src/loadpaper" / name for name in
             ["config.py", "data.py", "models.py", "metrics.py", "fit.py"]]
    files += [root / "config/protocol.json", root / "data/manifest.json", root / "requirements.txt"]
    return hashlib.sha256("".join(digest(p) for p in files).encode()).hexdigest()


def job(root, case, force=False):
    start = time.time()
    folder = root / "results" / case["phase"] / case["case"]
    folder.mkdir(parents=True, exist_ok=True)
    stamp = fingerprint(root)
    marker = folder / "complete.json"
    if marker.exists() and not force:
        old = json.loads(marker.read_text())
        hashes = old.get("outputs_sha256", {})
        if (old["fingerprint"] == stamp and hashes
                and all((folder / name).is_file() and digest(folder / name) == value
                        for name, value in hashes.items())):
            return {"case": case["case"], "status": "cached"}
    # A failed refit must never leave an old completion marker or stale sensitivity.
    marker.unlink(missing_ok=True)
    (folder / "sensitivity.csv.gz").unlink(missing_ok=True)
    (folder / "sensitivity_complete.json").unlink(missing_ok=True)
    config = read_config(root)
    raw, dates, features, masks = load_case(root, case)
    tr, cf, te = masks["train"], masks["fit"], masks["test"]
    assert dates[tr].max() < dates[cf].min() < dates[masks["risk"]].min() < dates[te].min()
    factor = float(raw[tr].std())
    y = raw/factor
    x = features["Lag1Lag7Full53"]
    cal = calendar(dates, case["series"])
    predictions, residuals, rotations, scales, metadata = {}, {}, {}, {}, {}
    for name, design in [("original", x), ("calendar", np.c_[x, cal])]:
        pred, pm = predict_oof(design, y, int(tr.sum()))
        residual = y-pred
        rotation = basis(residual[tr & np.isfinite(residual).all(1)])
        assert np.max(abs(rotation.T@rotation-np.eye(24))) < 1e-10
        z = scale_features(x, dates, pred, residual, cal)
        scale, sm = fit_scale(z, residual, tr)
        predictions[name], residuals[name], rotations[name], scales[name] = pred, residual, rotation, scale
        metadata[name] = {"point": pm, "scale": sm}
    p, r, u, s = (predictions["original"], residuals["original"], rotations["original"], scales["original"])
    cp, cr, cu, cs = (predictions["calendar"], residuals["calendar"], rotations["calendar"], scales["calendar"])
    models = {"M00": law(p, r, cf, u), "M10": law(cp, cr, cf, cu),
              "M01": law(p, r, cf, u, scale=s), "M11": law(cp, cr, cf, cu, scale=cs),
              "MX": law(cp, cr, cf, cu, mixed=True, scale=cs),
              "H": law(p, r, cf, basis(y[tr]))}
    qq = quantile_fit(np.c_[x, cal], y, tr)
    models["Q"] = {"kind": "qr", "point": qq[:, 4], "quantiles": qq,
                   "template": y[cf]-qq[cf, 4]}
    frames = []
    for alias, model in models.items():
        frame = evaluate(model, y, dates, te, factor, config["scenarios"], config["seed"])
        frame.insert(0, "model", alias)
        frames.append(frame)
    pd.concat(frames, ignore_index=True).to_csv(folder / "daily.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    if case["phase"] == "development":
        memory_rows = []
        # Preserve the historical memory comparison's distinct CV convention and units.
        for name in MEMORY:
            xx = features[name]
            lam = choose_lambda(xx[tr], raw[tr], historical=True)
            pred = ridge(xx[tr], raw[tr], lam)(xx[te])
            for date, error in zip(dates[te], raw[te]-pred):
                memory_rows.append({"date": str(date.date()), "config": name,
                                    "mse": float(np.mean(error**2)), "mae": float(abs(error).mean())})
            metadata[name] = {"lambda": lam}
        pd.DataFrame(memory_rows).to_csv(folder / "memory.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    # Safe, inspectable arrays and JSON. No pickle or executable model blobs.
    np.savez_compressed(folder / "predictions.npz", dates=dates.values, target=raw,
                        train=tr, fit=cf, risk=masks["risk"], test=te, target_scale=factor,
                        original_point=p*factor, calendar_point=cp*factor,
                        original_scale=s, calendar_scale=cs, original_U=u, calendar_U=cu,
                        qr_quantiles=qq*factor)
    metadata["distribution_parameters"] = {alias: model.get("pars") for alias, model in models.items()}
    versions = {name: importlib.metadata.version(name) for name in
                ["numpy", "pandas", "scipy", "scikit-learn", "holidays"]}
    record = {"case": case["case"], "phase": case["phase"], "fingerprint": stamp,
              "seconds": time.time()-start, "target_scale": factor, "models": list(models),
              "fit_metadata": metadata, "python": sys.version, "platform": platform.platform(),
              "versions": versions, "status": "refitted"}
    output_names = ["daily.csv.gz", "predictions.npz"]
    if case["phase"] == "development":
        output_names.append("memory.csv.gz")
    record["outputs_sha256"] = {name: digest(folder / name) for name in output_names}
    marker.write_text(json.dumps(record, indent=2, default=jsonable)+"\n")
    return {k: record[k] for k in ["case", "phase", "seconds", "status"]}


def fit(root, selected=None, workers=1, force=False):
    cases = read_config(root)["cases"]
    if selected:
        cases = [c for c in cases if c["case"] in selected]
        unknown = set(selected)-{c["case"] for c in cases}
        if unknown:
            raise ValueError("Unknown cases: " + ", ".join(sorted(unknown)))
    results = []
    if workers == 1:
        for case in cases:
            result = job(root, case, force)
            print(json.dumps(result), flush=True); results.append(result)
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(job, root, case, force) for case in cases]
            for future in as_completed(futures):
                result = future.result()
                print(json.dumps(result), flush=True); results.append(result)
    return results
