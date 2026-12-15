import numpy as np
import pandas as pd
from scipy.stats import norm, laplace, t
from scipy.special import gamma, hyp1f1
from .models import QUANTILES

I, J = np.triu_indices(24, 1)


def qr_crps(y, q):
    levels, values = np.r_[0, QUANTILES, 1], np.vstack([q[0], q, q[-1]])
    total = np.zeros(24)
    for k in range(10):
        a, b = levels[k:k+2]; length = b-a
        v, w = values[k:k+2]; slope = (w-v)/length
        first = (y-v)*(b*b-a*a)/2-slope*((b**3-a**3)/3-a*(b*b-a*a)/2)
        lv, rv = v-y, w-y
        positive = length*(np.maximum(lv, 0)+np.maximum(rv, 0))/2
        cross = lv*rv < 0
        positive[cross] = length*np.maximum(lv[cross], rv[cross])**2/(2*abs(rv[cross]-lv[cross]))
        total += 2*(first+positive)
    return float(total.mean())


def fair_crps(y, samples):
    n = len(samples)
    weight = (2*np.arange(n)-(n-1))/(n*(n-1))
    return float((abs(samples-y).mean(0)-(np.sort(samples, axis=0)*weight[:, None]).sum(0)).mean())


def evaluate(model, y, dates, test, factor, sample_count=1024, seed=42):
    u = np.random.default_rng(seed).uniform(1e-9, 1-1e-9, (sample_count, 24))
    noise = None
    if model["kind"] == "mixed":
        parts = []
        for j, (family, loc, scale) in enumerate(model["pars"]):
            distribution = {"normal": norm, "laplace": laplace, "student": t}[family]
            parts.append(distribution.ppf(u[:, j], *([4] if family == "student" else []), loc=loc, scale=scale))
        noise = np.column_stack(parts)@model["U"].T
    elif model["kind"] == "qr":
        template = model["template"]
        rng = np.random.default_rng(seed)
        ids = rng.integers(len(template), size=sample_count)
        value = template[ids]+rng.normal(0, 1e-9, size=(sample_count, 24))
        ranks = np.argsort(np.argsort(value, axis=0, kind="stable"), axis=0, kind="stable")
        u = np.take_along_axis(np.sort(u, axis=0), ranks, axis=0)
    records = []
    for i in np.flatnonzero(test):
        point = model["point"][i]
        kind = model["kind"]
        if kind == "gaussian":
            mean, c = model["mean"][i], model["cov"]*model["scale"][i]**2
            sd = np.sqrt(np.diag(c)); zz = (y[i]-mean)/sd
            crps = float(np.mean(sd*(zz*(2*norm.cdf(zz)-1)+2*norm.pdf(zz)-1/np.sqrt(np.pi))))
            ch = np.linalg.cholesky(model["cov"])
            standardized = np.linalg.solve(ch, (y[i]-mean)/model["scale"][i])
            nll = .5*(24*np.log(2*np.pi)+2*np.log(np.diag(ch)).sum()+standardized@standardized)/24
            nll += np.log(model["scale"][i])+np.log(factor)
            dm = mean[I]-mean[J]
            variance = np.maximum(c[I, I]+c[J, J]-2*c[I, J], 1e-20)
            moment = (2*variance)**.25*gamma(.75)/np.sqrt(np.pi)*hyp1f1(-.25, .5, -dm*dm/(2*variance))
        else:
            if kind == "mixed":
                samples = point+model["scale"][i]*noise
                r = ((y[i]-point)/model["scale"][i])@model["U"]
                values = []
                for j, (family, loc, scale) in enumerate(model["pars"]):
                    distribution = {"normal": norm, "laplace": laplace, "student": t}[family]
                    values.append(-distribution.logpdf(r[j], *([4] if family == "student" else []), loc=loc, scale=scale))
                nll = float(np.mean(values)+np.log(model["scale"][i])+np.log(factor))
                crps = fair_crps(y[i], samples)
            else:
                q = model["quantiles"][i]
                samples = np.column_stack([np.interp(u[:, h], QUANTILES, q[:, h]) for h in range(24)])
                crps, nll = qr_crps(y[i], q), np.nan
            moment = np.mean(abs(samples[:, I]-samples[:, J])**.5, axis=0)
        vs = float(2*np.sum((abs(y[i, I]-y[i, J])**.5-moment)**2))
        records.append({"date": str(dates[i].date()), "mse": float(np.mean((y[i]-point)**2))*factor**2,
                        "crps": crps*factor, "nll": nll, "vs": vs*factor})
    return pd.DataFrame(records)
