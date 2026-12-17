"""Modèles, walk-forward, métriques, backtest, bootstrap.

Walk-forward EXPANSIF avec embargo : à la date s (début d'un bloc de test) on connaît les prix jusqu'à s,
donc une cible y_t = log P(t+h)/P(t) n'est connue que si t + h <= s  ->  entraînement sur t <= s - h.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb
from . import config as C

FEATURE_SETS = {
    "Baseline": ["price", "calendar"],
    "+Macro": ["price", "calendar", "macro"],
    "Full": ["price", "calendar", "macro", "weather"],
}
MODELS = {                       # nom -> (algo, feature set)
    "Ridge | Baseline": ("ridge", "Baseline"),
    "Ridge | Full":     ("ridge", "Full"),
    "LGBM | Baseline":  ("lgbm", "Baseline"),
    "LGBM | +Macro":    ("lgbm", "+Macro"),
    "LGBM | Full":      ("lgbm", "Full"),
}
LGB_PARAMS = dict(n_estimators=150, learning_rate=0.03, num_leaves=7, min_child_samples=60,
                  subsample=0.7, subsample_freq=1, colsample_bytree=0.7, reg_lambda=10.0,
                  verbose=-1, n_jobs=4, random_state=0)


class Fitted:
    def __init__(self, model, ys):
        self.model, self.ys = model, ys

    def predict(self, X):
        return self.model.predict(np.asarray(X)) * self.ys


def fit(kind: str, X: pd.DataFrame, y: pd.Series, quantile: float | None = None) -> Fitted:
    ys = float(y.std()) or 1.0
    yt = y.values / ys
    if kind == "ridge":
        m = make_pipeline(StandardScaler(), Ridge(alpha=300.0))
    elif quantile is not None:
        m = lgb.LGBMRegressor(objective="quantile", alpha=quantile, **LGB_PARAMS)
    else:
        m = lgb.LGBMRegressor(**LGB_PARAMS)
    m.fit(X.values, yt)
    return Fitted(m, ys)


def cols_for(groups: dict, fset: str) -> list[str]:
    allowed = FEATURE_SETS[fset]
    return [c for c, g in groups.items() if g in allowed]


# Validation chronologique à fenêtre expansive. Au bloc débutant en s, une cible
# y_t n'est connue que si t + h <= s : on s'arrête donc à s - h (purge), sinon
# l'apprentissage contiendrait des prix du bloc testé (fuite d'information).
def walk_forward(F: pd.DataFrame, y: pd.Series, groups: dict, h: int = C.HORIZON,
                 min_train: int = C.MIN_TRAIN, step: int = C.RETRAIN_STEP) -> pd.DataFrame:
    n = len(F)
    preds = {k: np.full(n, np.nan) for k in list(MODELS) + ["q10", "q90"]}
    full_cols = cols_for(groups, "Full")
    for s in range(min_train, n, step):
        e = min(s + step, n)
        tr = slice(0, s - h + 1)
        ytr = y.iloc[tr]
        for name, (kind, fset) in MODELS.items():
            cols = cols_for(groups, fset)
            m = fit(kind, F.iloc[tr][cols], ytr)
            preds[name][s:e] = m.predict(F.iloc[s:e][cols])
        for q, key in ((0.1, "q10"), (0.9, "q90")):
            m = fit("lgbm", F.iloc[tr][full_cols], ytr, quantile=q)
            preds[key][s:e] = m.predict(F.iloc[s:e][full_cols])
    return pd.DataFrame(preds, index=F.index).dropna(how="all")


# ----------------------------------------------------------------------------- évaluation
def positions(pred: pd.Series, vol20: pd.Series, target_vol=C.TARGET_VOL, cap=2.0) -> pd.Series:
    scale = ((target_vol / np.sqrt(252)) / vol20).clip(upper=cap)
    return np.sign(pred) * scale


def backtest(pos: pd.Series, ret1d: pd.Series, cost_bps=C.COST_BPS) -> pd.Series:
    """pos_t (décidée à la clôture de t) gagne ret_{t+1}. Coût proportionnel au turnover."""
    r_next = ret1d.shift(-1).reindex(pos.index)
    cost = cost_bps / 1e4 * pos.diff().abs().fillna(pos.abs())
    return (pos * r_next - cost).dropna()


def perf_stats(pnl: pd.Series, pos: pd.Series) -> dict:
    eq = pnl.cumsum()
    sd = pnl.std()
    return dict(Sharpe=float(pnl.mean() / sd * np.sqrt(252)) if sd > 0 else np.nan,
                AnnRet=float(pnl.mean() * 252),
                MaxDD=float((eq - eq.cummax()).min()),
                Turnover=float(pos.diff().abs().mean() * 252))


def pred_metrics(p: pd.Series, y: pd.Series) -> dict:
    d = pd.concat([p, y], axis=1).dropna()
    d.columns = ["p", "y"]
    ic = spearmanr(d.p, d.y)[0]
    dirc = float((np.sign(d.p) == np.sign(d.y)).mean())
    r2 = 1 - ((d.y - d.p) ** 2).sum() / (d.y ** 2).sum()          # R² OOS vs benchmark "rendement nul"
    return dict(IC=float(ic), DirAcc=dirc, R2_oos=float(r2), N=int(len(d)))


# La météo apporte-t-elle un gain ? Bootstrap stationnaire (blocs de longueur
# aléatoire) pour conserver la dépendance temporelle créée par le chevauchement.
def ic_diff_bootstrap(p_full: pd.Series, p_base: pd.Series, y: pd.Series,
                      block: int = 21, B: int = 500, seed: int = 0) -> dict:
    """Bootstrap stationnaire (Politis-Romano) de IC(full) - IC(baseline). H0 : pas de gain incrémental."""
    d = pd.concat([p_full, p_base, y], axis=1).dropna().values
    n = len(d)
    rk = np.column_stack([pd.Series(d[:, i]).rank().values for i in range(3)])
    rng = np.random.default_rng(seed)
    jumps = rng.random((B, n)) < 1.0 / block
    jumps[:, 0] = True
    starts = rng.integers(0, n, (B, n))
    pos = np.broadcast_to(np.arange(n), (B, n))
    seg0 = np.maximum.accumulate(np.where(jumps, pos, 0), axis=1)
    idx = (np.take_along_axis(starts, seg0, axis=1) + (pos - seg0)) % n

    def corr(a, b):
        a = a - a.mean(1, keepdims=True); b = b - b.mean(1, keepdims=True)
        return (a * b).sum(1) / np.sqrt((a ** 2).sum(1) * (b ** 2).sum(1))

    diffs = corr(rk[idx, 0], rk[idx, 2]) - corr(rk[idx, 1], rk[idx, 2])
    ic_f, ic_b = spearmanr(d[:, 0], d[:, 2])[0], spearmanr(d[:, 1], d[:, 2])[0]
    centered = diffs - diffs.mean()
    return dict(ic_full=float(ic_f), ic_base=float(ic_b), diff=float(ic_f - ic_b),
                ci_low=float(np.percentile(diffs, 5)), ci_high=float(np.percentile(diffs, 95)),
                p_value=float((centered >= (ic_f - ic_b)).mean()))


def importance(model: Fitted, cols: list[str], groups: dict) -> pd.DataFrame:
    g = model.model.booster_.feature_importance(importance_type="gain")
    df = pd.DataFrame(dict(feature=cols, gain=g / max(g.sum(), 1e-12)))
    df["group"] = df.feature.map(groups)
    return df.sort_values("gain", ascending=False).reset_index(drop=True)
