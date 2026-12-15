"""Standalone implementations preserving the archived minimal-study conventions."""
import warnings
import numpy as np
import pandas as pd
from scipy.stats import norm, laplace, t
from scipy.optimize import minimize
from sklearn.linear_model import QuantileRegressor

LAMBDAS = [.01, .1, 1, 10, 100, 1000]
QUANTILES = np.array([.025, .05, .1, .25, .5, .75, .9, .95, .975])


def ridge(x, y, lam):
    mu, sd = x.mean(0), x.std(0)
    sd[sd < 1e-12] = 1
    a = np.column_stack([np.ones(len(x)), (x-mu)/sd])
    p = np.eye(a.shape[1]); p[0, 0] = 0
    coef = np.linalg.solve(a.T@a + lam*p, a.T@y)
    return lambda xx: np.column_stack([np.ones(len(xx)), (xx-mu)/sd])@coef


def choose_lambda(x, y, historical=False):
    n = len(y)
    first = max(180, n//2) if historical else min(max(90, n//2), n-45)
    edges = np.linspace(first, n, 4, dtype=int)
    losses = [sum(((ridge(x[:a], y[:a], l)(x[a:b])-y[a:b])**2).sum()
                  for a, b in zip(edges[:-1], edges[1:])) for l in LAMBDAS]
    return LAMBDAS[int(np.argmin(losses))]


def predict_oof(x, y, train_n):
    prediction = np.full_like(y, np.nan)
    trace = []
    for start in range(180, train_n, 90):
        end = min(start+90, train_n)
        lam = choose_lambda(x[:start], y[:start])
        prediction[start:end] = ridge(x[:start], y[:start], lam)(x[start:end])
        trace.append({"train_days": start, "validation_days": end-start, "lambda": lam})
    lam = choose_lambda(x[:train_n], y[:train_n])
    prediction[train_n:] = ridge(x[:train_n], y[:train_n], lam)(x[train_n:])
    return prediction, {"lambda": lam, "oof": trace}


def basis(y):
    return np.linalg.eigh(np.cov(y, rowvar=False, bias=True))[1][:, ::-1]


def scale_features(x, dates, prediction, residual, cal):
    a, b = x[:, 5:29], x[:, 29:53]
    diff = a-b
    memory = np.c_[np.sqrt(np.mean(diff**2, axis=1)), diff.mean(1),
                   np.max(abs(diff), axis=1), a.mean(1), a.std(1)]
    shape = np.c_[prediction.mean(1), prediction.std(1),
                  prediction.max(1)-prediction.min(1), np.max(abs(np.diff(prediction, axis=1)), axis=1)]
    mse = pd.Series(np.mean(residual*residual, axis=1), index=dates)
    bias = pd.Series(residual.mean(1), index=dates)
    full = pd.date_range(dates.min(), dates.max())
    mse, bias = mse.reindex(full), bias.reindex(full)
    recent = np.c_[mse.shift(1).rolling(7, min_periods=3).mean().reindex(dates),
                   mse.shift(1).rolling(28, min_periods=7).mean().reindex(dates),
                   bias.shift(1).rolling(7, min_periods=3).mean().reindex(dates)]
    recent = np.c_[np.sqrt(np.maximum(recent[:, :2], 0)), recent[:, 2]]
    return np.c_[cal, memory, shape, recent]


def fit_scale(z, residual, train):
    valid = train & np.isfinite(z).all(1) & np.isfinite(residual).all(1)
    if valid.sum() < 70:
        return np.ones(len(residual)), {"fallback": "fewer_than_70_oof_rows"}
    target = np.maximum(np.mean(residual[valid]**2, axis=1), 1e-12)
    x = z[valid]
    edges = np.linspace(max(35, len(x)//2), len(x), 4, dtype=int)
    losses = []
    for lam in [1, 10, 100, 1000]:
        loss, count = 0., 0
        for a, b in zip(edges[:-1], edges[1:]):
            f = ridge(x[:a], np.log(target[:a])[:, None], lam)
            variance = np.exp(np.clip(f(x[a:b]).ravel(), -25, 25))
            loss += np.sum(np.log(variance)+target[a:b]/variance)
            count += b-a
        losses.append(float(loss/count))
    lam = [1, 10, 100, 1000][int(np.argmin(losses))]
    f = ridge(x, np.log(target)[:, None], lam)
    zz = np.where(np.isfinite(z), z, np.nanmedian(x, axis=0))
    raw = np.exp(.5*np.clip(f(zz).ravel(), -25, 25))
    anchor = float(np.median(raw[valid]))
    return np.clip(raw/anchor, .25, 4), {"lambda": lam, "anchor": anchor, "cv_loss": losses}


def parameters(r, mixed):
    pars = []
    for rr in r.T:
        floor = max(rr.std()*1e-6, 1e-8)
        mu, sd = rr.mean(), max(rr.std(), floor)
        candidates = [("normal", mu, sd, -norm.logpdf(rr, mu, sd).mean())]
        if mixed:
            loc = np.median(rr); scale = max(abs(rr-loc).mean(), floor)
            candidates.append(("laplace", loc, scale, -laplace.logpdf(rr, loc, scale).mean()))
            zz = (rr-mu)/sd
            opt = minimize(lambda p: -t.logpdf(zz, 4, loc=p[0], scale=np.exp(p[1])).mean(),
                           [0, 0], method="Nelder-Mead", options={"maxiter": 300})
            if not opt.success:
                raise RuntimeError("Student-t calibration did not converge")
            candidates.append(("student", mu+sd*opt.x[0], sd*np.exp(opt.x[1]), opt.fun+np.log(sd)))
        pars.append(min(candidates, key=lambda v: v[3])[:3])
    return pars


def covariance(c):
    values, vectors = np.linalg.eigh(c)
    floor = max(1e-10*np.trace(c)/24, 1e-14)
    return (vectors*np.maximum(values, floor))@vectors.T


def law(point, residual, fit, rotation, mixed=False, scale=None):
    scale = np.ones(len(point)) if scale is None else scale
    pars = parameters((residual/scale[:, None])[fit]@rotation, mixed)
    model = {"kind": "mixed" if mixed else "gaussian", "point": point,
             "scale": scale, "U": rotation, "pars": pars}
    if not mixed:
        mu = np.array([p[1] for p in pars])@rotation.T
        model["mean"] = point+scale[:, None]*mu
        model["cov"] = covariance((rotation*np.array([p[2]**2 for p in pars]))@rotation.T)
    return model


def quantile_fit(x, y, train):
    mu, sd = x[train].mean(0), x[train].std(0)
    sd[sd < 1e-12] = 1
    xx, center = (x-mu)/sd, y[train].mean(0)
    predictions = []
    for level in QUANTILES:
        columns = []
        for hour in range(24):
            estimator = QuantileRegressor(quantile=level, alpha=.01, solver="highs",
                                          solver_options={"threads": 1})
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                estimator.fit(xx[train], y[train, hour]-center[hour])
            columns.append(estimator.predict(xx)+center[hour])
        predictions.append(np.column_stack(columns))
    return np.sort(np.stack(predictions, axis=1), axis=1)
