"""Rescore inspectable fitted arrays; no training and no executable serialization."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import numpy as np
import pandas as pd
from .data import read_config, digest
from .models import basis, covariance
from .metrics import evaluate


def job(root, case):
    folder = root / "results" / case["phase"] / case["case"]
    meta = json.loads((folder / "complete.json").read_text())
    with np.load(folder / "predictions.npz", allow_pickle=False) as z:
        factor = float(z["target_scale"])
        y, dates = z["target"]/factor, pd.DatetimeIndex(z["dates"])
        test, train, fit = z["test"], z["train"], z["fit"]
        p, cp = z["original_point"]/factor, z["calendar_point"]/factor
        u, cu, lu = z["original_U"], z["calendar_U"], basis(y[train])
        s, cs, qq = z["original_scale"], z["calendar_scale"], z["qr_quantiles"]/factor
    config = read_config(root)
    models = {}
    for alias in ["M00", "M10", "M01", "M11", "MX", "H"]:
        point = cp if alias in ["M10", "M11", "MX"] else p
        rotation = lu if alias == "H" else cu if alias in ["M10", "M11", "MX"] else u
        scale = s if alias == "M01" else cs if alias in ["M11", "MX"] else np.ones(len(y))
        pars = meta["fit_metadata"]["distribution_parameters"][alias]
        model = {"kind": "mixed" if alias == "MX" else "gaussian", "point": point,
                 "U": rotation, "scale": scale, "pars": pars}
        if alias != "MX":
            model["mean"] = point+scale[:, None]*(np.array([p[1] for p in pars])@rotation.T)
            model["cov"] = covariance((rotation*np.array([p[2]**2 for p in pars]))@rotation.T)
        models[alias] = model
    models["Q"] = {"kind": "qr", "point": qq[:, 4], "quantiles": qq, "template": y[fit]-qq[fit, 4]}
    frames = []
    for alias, model in models.items():
        frame = evaluate(model, y, dates, test, factor, config["sensitivity_scenarios"], config["sensitivity_seed"])
        frame.insert(0, "model", alias); frames.append(frame)
    pd.concat(frames, ignore_index=True).to_csv(folder / "sensitivity.csv.gz", index=False,
                                               compression={"method": "gzip", "mtime": 0})
    stamp = {"primary_fingerprint": meta["fingerprint"],
             "predictions_sha256": digest(folder / "predictions.npz"),
             "scenarios": config["sensitivity_scenarios"], "seed": config["sensitivity_seed"],
             "output_sha256": digest(folder / "sensitivity.csv.gz")}
    (folder / "sensitivity_complete.json").write_text(json.dumps(stamp, indent=2)+"\n")
    return case["case"]


def run(root, selected=None, workers=1):
    cases = read_config(root)["cases"]
    if selected:
        cases = [c for c in cases if c["case"] in selected]
        if set(selected) != {c["case"] for c in cases}:
            raise ValueError("Unknown sensitivity cases")
    if workers == 1:
        for case in cases:
            print("SENSITIVITY " + job(root, case), flush=True)
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for future in as_completed([pool.submit(job, root, case) for case in cases]):
                print("SENSITIVITY " + future.result(), flush=True)
