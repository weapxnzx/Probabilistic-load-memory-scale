import json
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import holidays
from .config import COUNTRY


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_config(root):
    return json.loads((root / "config" / "protocol.json").read_text())


def curves(root, case):
    with np.load(root / "data" / "processed" / case["dataset"], allow_pickle=False) as z:
        return z[case["series"]], pd.DatetimeIndex(z[case["series"] + "_dates"])


def inputs(y, dates):
    i1 = dates.get_indexer(dates - pd.Timedelta(days=1))
    i7 = dates.get_indexer(dates - pd.Timedelta(days=7))
    keep = (i1 >= 0) & (i7 >= 0)
    d = dates[keep]
    a, b = y[i1[keep]], y[i7[keep]]
    dow, month = d.dayofweek, d.month
    c = np.column_stack([np.sin(2*np.pi*dow/7), np.cos(2*np.pi*dow/7),
                         np.sin(2*np.pi*month/12), np.cos(2*np.pi*month/12), dow >= 5])
    basic = np.column_stack([a.mean(1), a.std(1), a[:, [0, 6, 12, 18, 23]]])
    return y[keep], d, {"Original12": np.c_[c, basic],
                        "Lag1Full29": np.c_[c, a], "Lag1Lag7Full53": np.c_[c, a, b]}


def calendar(d, name):
    day, dow = d.dayofyear.to_numpy(), d.dayofweek.to_numpy()
    h = hp = hn = np.zeros(len(d))
    if name in COUNTRY:
        extra = {"subdiv": "SA"} if name == "AEMO-SA" else {}
        hol = holidays.country_holidays(COUNTRY[name], years=range(d.min().year-1, d.max().year+2), **extra)
        h = np.array([float(v.date() in hol) for v in d])
        hp = np.array([float((v-pd.Timedelta(days=1)).date() in hol) for v in d])
        hn = np.array([float((v+pd.Timedelta(days=1)).date() in hol) for v in d])
    return np.column_stack([np.eye(7)[dow],
        *[f(2*np.pi*k*day/365.25) for k in [1, 2] for f in [np.sin, np.cos]],
        h, hp, hn, dow == 0, dow == 4, (d-d.min()).days.to_numpy()/365.25])


def load_case(root, case):
    raw, raw_dates = curves(root, case)
    y, d, features = inputs(raw, raw_dates)
    keep = d <= pd.Timestamp(case["test_end"])
    y, d = y[keep], d[keep]
    features = {k: v[keep] for k, v in features.items()}
    a, b = pd.Timestamp(case["train_end"]), pd.Timestamp(case["calibration_end"])
    middle = a + (b-a)//2
    masks = {"train": d <= a, "fit": (d > a) & (d <= middle),
             "risk": (d > middle) & (d <= b), "test": (d > b)}
    return y, d, features, masks


def verify_assets(root):
    manifest = json.loads((root / "data" / "manifest.json").read_text())
    errors = []
    for record in manifest["files"]:
        path = root / record["path"]
        if not path.is_file() or digest(path) != record["sha256"]:
            errors.append(record["path"])
    if errors:
        raise ValueError("Missing or modified frozen assets: " + ", ".join(errors))
    return manifest
