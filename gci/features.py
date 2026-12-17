"""Construction des features, groupées par modalité (price / macro / calendar / weather).
Principes anti look-ahead :
  * toute feature à la date t n'utilise que de l'information <= t (rolling/diff/shift vers le passé) ;
  * les anomalies météo sont calculées vs une climatologie *expansive* (années strictement passées) ;
  * les features météo sont décalées de WEATHER_LAG jours ouvrés (délai de publication).
"""
from __future__ import annotations
import re
import numpy as np
import pandas as pd
from . import config as C


def clean_prices(px: pd.Series) -> pd.Series:
    return px.where(px > 0).ffill().dropna()          # prix négatifs (WTI avr. 2020) -> NaN


def price_features(px: pd.Series) -> pd.DataFrame:
    lp = np.log(px)
    r = lp.diff()
    f = {f"px_ret_{k}": lp.diff(k) for k in (1, 5, 10, 20, 60)}
    f["px_vol_20"] = r.rolling(20).std()
    f["px_vol_60"] = r.rolling(60).std()
    f["px_z_50"] = (px / px.rolling(50).mean() - 1) / f["px_vol_20"]
    f["px_dd_120"] = px / px.rolling(120).max() - 1
    return pd.DataFrame(f)


def macro_features(m: pd.DataFrame) -> pd.DataFrame:
    f = {}
    for c in ("DXY", "SPX"):
        if c in m:
            for k in (5, 20):
                f[f"mac_{c}_ret_{k}"] = np.log(m[c]).diff(k)
    if "US10Y" in m:
        for k in (5, 20):
            f[f"mac_US10Y_chg_{k}"] = m["US10Y"].diff(k)
    if "VIX" in m:
        f["mac_VIX_lvl"] = m["VIX"]
        f["mac_VIX_chg_5"] = m["VIX"].diff(5)
    return pd.DataFrame(f)


def calendar_features(idx: pd.DatetimeIndex) -> pd.DataFrame:
    a = 2 * np.pi * idx.dayofyear / 365.25
    return pd.DataFrame({"cal_sin": np.sin(a), "cal_cos": np.cos(a)}, index=idx)


def _key(region: str) -> str:
    return re.sub(r"\W+", "_", region)


def weather_features(wx: dict, regions: list[str], index: pd.DatetimeIndex) -> pd.DataFrame:
    out = {}
    for reg in regions:
        df = wx[reg]
        k = _key(reg)
        for v in C.WEATHER_VARS:
            s = df[v].astype(float)
            # climatologie par jour de l'année, moyenne des années STRICTEMENT passées
            clim = s.groupby(s.index.dayofyear).transform(lambda x: x.shift(1).expanding().mean())
            anom = s - clim
            if v == "precipitation_sum":
                out[f"wx_{k}_precip_anom30"] = anom.rolling(30).sum()      # indicateur de sécheresse
                out[f"wx_{k}_precip_anom90"] = anom.rolling(90).sum()
            elif v == "temperature_2m_mean":
                out[f"wx_{k}_temp_anom7"] = anom.rolling(7).mean()
                out[f"wx_{k}_temp_anom30"] = anom.rolling(30).mean()
            else:
                out[f"wx_{k}_wind_anom7"] = anom.rolling(7).mean()
                out[f"wx_{k}_wind_peak7"] = anom.rolling(7).max()
    wf = pd.DataFrame(out).reindex(index).ffill(limit=7).shift(C.WEATHER_LAG)
    return wf


# Assemble X (variables connues en t) et y = log P(t+h) - log P(t).
# Seule la cible regarde le futur ; les variables sont tournées vers le passé.
def build_dataset(name: str, px: pd.Series, macro: pd.DataFrame, wx: dict, regions: list[str], h: int):
    px = clean_prices(px)
    idx = px.index
    F = pd.concat([price_features(px),
                   calendar_features(idx),
                   macro_features(macro.reindex(idx).ffill()),
                   weather_features(wx, regions, idx)], axis=1)
    y = (np.log(px).shift(-h) - np.log(px)).rename("y")
    groups = {}
    for c in F.columns:
        groups[c] = ("price" if c.startswith("px_") else "calendar" if c.startswith("cal_")
                     else "macro" if c.startswith("mac_") else "weather")
    return px, F, y, groups
