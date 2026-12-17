"""Orchestration : données -> features -> walk-forward -> évaluation -> prévision courante -> pickle."""
from __future__ import annotations
import pickle, time
from pathlib import Path
import numpy as np
import pandas as pd
from . import config as C
from .data import load_data
from .features import build_dataset
from . import models as M

OUT = Path(__file__).resolve().parent.parent / "outputs" / "results.pkl"


# Pour une matière : variables, walk-forward, métriques, backtest, test
# incrémental, couverture de l'intervalle q10-q90 et prévision courante.
def run_one(name, spec, data, h=C.HORIZON):
    px, F, y, groups = build_dataset(name, data["prices"][name], data["macro"], data["weather"], spec["regions"], h)
    full_cols = M.cols_for(groups, "Full")
    valid = F[full_cols].notna().all(axis=1)
    lab = valid & y.notna()
    Fl, yl = F[lab], y[lab]

    preds = M.walk_forward(Fl, yl, groups, h)
    ret1d = np.log(px).diff()
    vol20 = F["px_vol_20"]
    yv = yl.reindex(preds.index)

    rows, equity = {}, {}
    for mname in M.MODELS:
        p = preds[mname]
        pos = M.positions(p, vol20.reindex(p.index))
        pnl = M.backtest(pos, ret1d)
        rows[mname] = {**M.pred_metrics(p, yv), **M.perf_stats(pnl, pos)}
        equity[mname] = pnl.cumsum()
    bh_pos = (C.TARGET_VOL / np.sqrt(252) / vol20.reindex(preds.index)).clip(upper=2.0)
    equity["Long (vol-target)"] = M.backtest(bh_pos, ret1d).cumsum()
    metrics = pd.DataFrame(rows).T
    equity = pd.DataFrame(equity)

    boot = {
        "Ridge": M.ic_diff_bootstrap(preds["Ridge | Full"], preds["Ridge | Baseline"], yv),
        "LGBM": M.ic_diff_bootstrap(preds["LGBM | Full"], preds["LGBM | Baseline"], yv),
        "LGBM (météo seule, vs +Macro)": M.ic_diff_bootstrap(preds["LGBM | Full"], preds["LGBM | +Macro"], yv),
    }
    q_cov = float(((yv >= preds["q10"]) & (yv <= preds["q90"])).mean())
    rolling = pd.DataFrame({m: preds[m].rolling(252).corr(yv) for m in ("LGBM | Baseline", "LGBM | Full")})

    # prévision courante : modèles ré-estimés sur toutes les cibles connues
    asof = F.index[-1]
    latest = dict(asof=asof, price=float(px.iloc[-1]), h=h,
                  vol20=float(vol20.iloc[-1]) if pd.notna(vol20.iloc[-1]) else np.nan)
    if F.loc[asof, full_cols].notna().all():
        xl = F.loc[[asof]]
        latest["pred"] = {}
        for mname, (kind, fset) in M.MODELS.items():
            cols = M.cols_for(groups, fset)
            latest["pred"][mname] = float(M.fit(kind, Fl[cols], yl).predict(xl[cols])[0])
        for q, key in ((0.1, "q10"), (0.9, "q90")):
            latest[key] = float(M.fit("lgbm", Fl[full_cols], yl, quantile=q).predict(xl[full_cols])[0])
        fm = M.fit("lgbm", Fl[full_cols], yl)
        imp = M.importance(fm, full_cols, groups)
    else:
        imp = pd.DataFrame(columns=["feature", "gain", "group"])
    wx_cols = [c for c in F.columns if c.startswith("wx_")]
    return dict(price=px, y=y, preds=preds, metrics=metrics, equity=equity, boot=boot,
                q_coverage=q_cov, rolling=rolling, latest=latest, importance=imp,
                wx=F[wx_cols], regions=spec["regions"])


def run(source="real", commodities=None, log=print):
    t0 = time.time()
    commodities = commodities or list(C.COMMODITIES)
    specs = {k: C.COMMODITIES[k] for k in commodities}
    data = load_data(source, specs)
    log(f"[pipeline] source = {data['meta']['source']}")
    res = {"meta": dict(**data["meta"], horizon=C.HORIZON, run_at=pd.Timestamp.now().isoformat(timespec="seconds"),
                        cost_bps=C.COST_BPS, target_vol=C.TARGET_VOL)}
    for name, spec in specs.items():
        t = time.time()
        res[name] = run_one(name, spec, data)
        m = res[name]["metrics"]
        log(f"[pipeline] {name:18s} IC base={m.loc['LGBM | Baseline','IC']:+.3f} full={m.loc['LGBM | Full','IC']:+.3f} ({time.time()-t:.0f}s)")
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "wb") as f:
        pickle.dump(res, f)
    res["meta"]["elapsed_s"] = time.time() - t0
    log(f"[pipeline] terminé en {time.time()-t0:.0f}s -> {OUT}")
    return res
